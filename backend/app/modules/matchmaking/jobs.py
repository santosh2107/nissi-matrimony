"""Scheduled matchmaking work. Run once a day, shortly after midnight in the
MATCH_DAY_UTC_OFFSET_MINUTES time zone:

    python -m app.modules.matchmaking.jobs daily

It prepares today's daily matches for members active in the last
DISCOVERY_ACTIVE_DAYS days, so their first request of the day is quick, and tells each member
whose matches are ready (once a day). Members
not covered still get theirs on first request. Running it twice does no harm.
"""

import logging
import sys
from datetime import timedelta

from sqlalchemy import select

from app.cache.redis import get_sync_redis
from app.core.config import get_settings
from app.db.base import utc_now
from app.db.session import SessionLocal
from app.modules.matchmaking import cache
from app.modules.matchmaking.service import MatchService
from app.modules.notifications.models import NotificationKind
from app.modules.notifications.service import NotificationService
from app.modules.users.models import RoleName, User, UserRole, UserStatus

logger = logging.getLogger(__name__)


def prepare_daily() -> tuple[int, int]:
    """Returns (members prepared, members that failed)."""
    cache.install(get_sync_redis)
    since = utc_now() - timedelta(days=get_settings().discovery_active_days)
    with SessionLocal() as db:
        member_ids = list(
            db.scalars(
                select(User.id)
                .join(UserRole, UserRole.user_id == User.id)
                .where(
                    UserRole.role_name == RoleName.MEMBER,
                    User.status == UserStatus.ACTIVE,
                    User.last_active_at >= since,
                )
            )
        )
    done = failed = 0
    for member_id in member_ids:
        with SessionLocal() as db:
            try:
                items, today = MatchService(db, get_sync_redis()).daily(db.get(User, member_id))
                db.commit()
                if items:
                    NotificationService(db).notify(
                        member_id, NotificationKind.NEW_MATCHES, f"matches:{today.isoformat()}"
                    )
                done += 1
            except Exception:
                db.rollback()
                failed += 1
                logger.exception("Daily matches failed for one member")
    return done, failed


if __name__ == "__main__":
    if sys.argv[1:] != ["daily"]:
        sys.exit("usage: python -m app.modules.matchmaking.jobs daily")
    logging.basicConfig(level=logging.INFO)
    prepared, errors = prepare_daily()
    print(f"daily matches prepared for {prepared} members; {errors} failed")
    sys.exit(1 if errors else 0)
