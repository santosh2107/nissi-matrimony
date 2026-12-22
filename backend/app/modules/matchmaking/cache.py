"""Which members' recommendations are fresh.

Recommendations are stored in PostgreSQL. Redis only remembers, per member, that their
list is fresh; the key expires after MATCH_REFRESH_MINUTES. Any committed change to a
member's own profile, preferences or privacy deletes the key, so their next request
rebuilds the list. Visibility is checked again whenever a list is read, so a profile
that is hidden, suspended or no longer approved drops out at once, without a rebuild.

If Redis cannot be reached, lists count as stale and are rebuilt on each request:
slower, but never wrong.
"""

import logging
import uuid

from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import event
from sqlalchemy.orm import Session

from app.modules.matchmaking.models import MatchPreferences
from app.modules.profiles.models import (
    EducationDetails,
    FamilyDetails,
    LifestyleDetails,
    PartnerPreferences,
    PrivacySettings,
    ProfessionalDetails,
    Profile,
)

logger = logging.getLogger(__name__)

_SECTIONS = (
    EducationDetails,
    FamilyDetails,
    LifestyleDetails,
    PartnerPreferences,
    PrivacySettings,
    ProfessionalDetails,
    MatchPreferences,
)
_PENDING = "matchmaking_changed_profiles"
_installed = False


def fresh_key(profile_id: uuid.UUID) -> str:
    return f"matches:fresh:{profile_id}"


def is_fresh(redis: Redis, profile_id: uuid.UUID) -> bool:
    try:
        return bool(redis.exists(fresh_key(profile_id)))
    except RedisError:
        logger.warning("Redis unavailable; rebuilding recommendations")
        return False


def mark_fresh(redis: Redis, profile_id: uuid.UUID, seconds: int) -> None:
    try:
        redis.set(fresh_key(profile_id), "1", ex=seconds)
    except RedisError:
        logger.warning("Redis unavailable; recommendations will be rebuilt next time")


def forget(redis: Redis, profile_ids: set[uuid.UUID]) -> None:
    try:
        redis.delete(*(fresh_key(profile_id) for profile_id in profile_ids))
    except RedisError:
        # The key still expires on its own, so a list is at most one refresh late.
        logger.warning("Redis unavailable; could not mark recommendations stale")


def _changed_profiles(session: Session) -> set[uuid.UUID]:
    found: set[uuid.UUID] = set()
    for item in (*session.new, *session.dirty, *session.deleted):
        if isinstance(item, Profile) and item.id is not None:
            found.add(item.id)
        elif isinstance(item, _SECTIONS) and item.profile_id is not None:
            found.add(item.profile_id)
    return found


def install(get_redis) -> None:
    """Forget fresh lists after commits that change a member's matching details."""
    global _installed
    if _installed:
        return
    _installed = True

    @event.listens_for(Session, "after_flush")
    def _collect(session: Session, _context) -> None:
        changed = _changed_profiles(session)
        if changed:
            session.info.setdefault(_PENDING, set()).update(changed)

    @event.listens_for(Session, "after_commit")
    def _forget(session: Session) -> None:
        changed = session.info.pop(_PENDING, None)
        if changed:
            forget(get_redis(), changed)

    @event.listens_for(Session, "after_rollback")
    def _discard(session: Session) -> None:
        session.info.pop(_PENDING, None)


def forget_all(redis: Redis) -> None:
    """Every member's list counts as stale, for example after the weights change."""
    try:
        keys = list(redis.scan_iter("matches:fresh:*"))
        if keys:
            redis.delete(*keys)
    except RedisError:
        logger.warning("Redis unavailable; lists refresh within MATCH_REFRESH_MINUTES")
