"""The member's dashboard.

Every count comes from the same service call that serves its list, so a count never
includes a member the list would hide (blocked, hidden, removed or unapproved).
"""

from datetime import timedelta

from redis import Redis
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.base import utc_now
from app.modules.billing.service import BillingService
from app.modules.chat.service import ChatService
from app.modules.connections.models import InterestStatus
from app.modules.connections.schemas import Direction
from app.modules.connections.service import ConnectionService
from app.modules.dashboard.repository import DashboardRepository
from app.modules.dashboard.schemas import (
    DashboardInterests,
    DashboardMatches,
    DashboardMembership,
    DashboardProfile,
    DashboardRead,
    DashboardVerification,
)
from app.modules.matchmaking.service import MatchService
from app.modules.notifications.service import NotificationService
from app.modules.profiles.models import ProfileStatus
from app.modules.profiles.repository import ProfileRepository
from app.modules.profiles.service import completion, public_profile_id
from app.modules.profiles.visibility import discoverable_condition
from app.modules.users.models import User
from app.modules.verification.service import VerificationService


class DashboardService:
    def __init__(self, db: Session, redis: Redis) -> None:
        self.db = db
        self.redis = redis

    def summary(self, user: User) -> DashboardRead:
        settings = get_settings()
        profile = ProfileRepository(self.db).get_by_user(user.id)
        connections = ConnectionService(self.db)

        recommended = new = views = 0
        if profile is not None and profile.status == ProfileStatus.APPROVED:
            matches = MatchService(self.db, self.redis)
            _, recommended = matches.recommended(user, 1, 1, only_new=False)
            _, new = matches.recommended(user, 1, 1, only_new=True)
        if profile is not None:
            views = DashboardRepository(self.db).profile_viewers(
                profile.id,
                utc_now() - timedelta(days=settings.dashboard_views_days),
                discoverable_condition(user),
            )

        _, received = connections.interest_list(
            user, Direction.RECEIVED, InterestStatus.PENDING, 1, 1
        )
        _, sent = connections.interest_list(user, Direction.SENT, InterestStatus.PENDING, 1, 1)
        _, connected = connections.connection_list(user, 1, 1)
        _, shortlisted = connections.shortlist_list(user, 1, 1)
        unread_messages = sum(
            item.unread_count for item in ChatService(self.db, self.redis).conversation_list(user)
        )

        membership = BillingService(self.db).my_subscription(user)
        verification = VerificationService(self.db).status_for(user)
        return DashboardRead(
            profile=DashboardProfile(
                has_profile=profile is not None,
                profile_id=public_profile_id(profile) if profile else None,
                status=profile.status if profile else None,
                completion=completion(profile) if profile else 0,
            ),
            matches=DashboardMatches(recommended=recommended, new=new),
            interests=DashboardInterests(received_pending=received, sent_pending=sent),
            connections=connected,
            shortlisted=shortlisted,
            profile_views=views,
            profile_views_days=settings.dashboard_views_days,
            unread_messages=unread_messages,
            unread_notifications=NotificationService(self.db).unread_count(user),
            membership=DashboardMembership(
                entitlements=membership.entitlements, current=membership.current
            ),
            verification=DashboardVerification(
                phone_verified=verification.phone_verified,
                email_verified=verification.email_verified,
                id_verified=verification.id_verified,
                id_status=(
                    verification.id_verification.status if verification.id_verification else None
                ),
            ),
        )
