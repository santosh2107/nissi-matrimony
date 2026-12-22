import uuid
from datetime import datetime, timedelta

from sqlalchemy import exists, func, select, update
from sqlalchemy.dialects.postgresql import insert

from app.db.repository import BaseRepository
from app.modules.billing.repository import membership_running
from app.modules.notifications.models import (
    CampaignStatus,
    DeliveryStatus,
    DeviceToken,
    Notification,
    NotificationCampaign,
    NotificationDeliveryLog,
    NotificationPreference,
    NotificationTemplate,
)
from app.modules.profiles.models import Profile
from app.modules.profiles.visibility import blocked_condition
from app.modules.users.models import RoleName, User, UserRole, UserStatus


def _shown_to(user_id: uuid.UUID):
    """A member's visible notices: shown in the app, and not from a member either one
    has blocked since."""
    return (
        Notification.user_id == user_id,
        Notification.shown.is_(True),
        (Notification.actor_user_id.is_(None))
        | ~blocked_condition(user_id, Notification.actor_user_id),
    )


class NotificationRepository(BaseRepository[Notification]):
    model = Notification

    def insert_once(self, values: dict) -> uuid.UUID | None:
        """Adds the notice unless one with the same key exists. Returns its id if added."""
        statement = (
            insert(Notification)
            .values(id=uuid.uuid4(), **values)
            .on_conflict_do_nothing(index_elements=["user_id", "dedupe_key"])
            .returning(Notification.id)
        )
        return self.db.scalar(statement)

    def unread_with_prefix(self, user_id: uuid.UUID, prefix: str) -> bool:
        return (
            self.db.scalar(
                select(Notification.id)
                .where(
                    Notification.user_id == user_id,
                    Notification.read_at.is_(None),
                    Notification.dedupe_key.startswith(prefix, autoescape=True),
                )
                .limit(1)
            )
            is not None
        )

    def listed(
        self, user_id: uuid.UUID, unread_only: bool, offset: int, limit: int
    ) -> tuple[list[Notification], int]:
        conditions = list(_shown_to(user_id))
        if unread_only:
            conditions.append(Notification.read_at.is_(None))
        total = self.db.scalar(select(func.count()).select_from(Notification).where(*conditions))
        rows = self.db.scalars(
            select(Notification)
            .where(*conditions)
            .order_by(Notification.created_at.desc(), Notification.id.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(rows), total or 0

    def unread_count(self, user_id: uuid.UUID) -> int:
        return (
            self.db.scalar(
                select(func.count())
                .select_from(Notification)
                .where(*_shown_to(user_id), Notification.read_at.is_(None))
            )
            or 0
        )

    def own(self, user_id: uuid.UUID, notification_id: uuid.UUID) -> Notification | None:
        return self.db.scalar(
            select(Notification).where(Notification.id == notification_id, *_shown_to(user_id))
        )

    def mark_all_read(self, user_id: uuid.UUID, now: datetime) -> int:
        result = self.db.execute(
            update(Notification)
            .where(Notification.user_id == user_id, Notification.read_at.is_(None))
            .values(read_at=now)
        )
        self.db.flush()
        return result.rowcount


class TemplateRepository(BaseRepository[NotificationTemplate]):
    model = NotificationTemplate

    def all(self) -> list[NotificationTemplate]:
        return list(self.db.scalars(select(NotificationTemplate)))

    def get_for_update(self, kind: str) -> NotificationTemplate | None:
        return self.db.get(NotificationTemplate, kind, with_for_update=True)


class PreferenceRepository(BaseRepository[NotificationPreference]):
    model = NotificationPreference

    def for_user(self, user_id: uuid.UUID) -> dict[str, NotificationPreference]:
        rows = self.db.scalars(
            select(NotificationPreference).where(NotificationPreference.user_id == user_id)
        )
        return {row.kind: row for row in rows}

    def get_for(self, user_id: uuid.UUID, kind: str) -> NotificationPreference | None:
        return self.db.scalar(
            select(NotificationPreference).where(
                NotificationPreference.user_id == user_id, NotificationPreference.kind == kind
            )
        )


class DeviceRepository(BaseRepository[DeviceToken]):
    model = DeviceToken

    def by_token(self, token: str) -> DeviceToken | None:
        return self.db.scalar(select(DeviceToken).where(DeviceToken.token == token))

    def for_user(self, user_id: uuid.UUID) -> list[DeviceToken]:
        return list(
            self.db.scalars(
                select(DeviceToken)
                .where(DeviceToken.user_id == user_id)
                .order_by(DeviceToken.last_seen_at.desc())
            )
        )

    def tokens_for(self, user_id: uuid.UUID) -> list[str]:
        return list(
            self.db.scalars(select(DeviceToken.token).where(DeviceToken.user_id == user_id))
        )

    def remove_token(self, token: str) -> None:
        found = self.by_token(token)
        if found is not None:
            self.delete(found)


class DeliveryRepository(BaseRepository[NotificationDeliveryLog]):
    model = NotificationDeliveryLog

    def due_ids(self, now: datetime, limit: int) -> list[uuid.UUID]:
        return list(
            self.db.scalars(
                select(NotificationDeliveryLog.id)
                .where(
                    NotificationDeliveryLog.status == DeliveryStatus.QUEUED,
                    NotificationDeliveryLog.next_attempt_at <= now,
                )
                .order_by(NotificationDeliveryLog.next_attempt_at)
                .limit(limit)
            )
        )

    def claim(self, log_id: uuid.UUID) -> NotificationDeliveryLog | None:
        """Locks a queued log, skipping one another worker is sending."""
        return self.db.scalar(
            select(NotificationDeliveryLog)
            .where(
                NotificationDeliveryLog.id == log_id,
                NotificationDeliveryLog.status == DeliveryStatus.QUEUED,
            )
            .with_for_update(skip_locked=True)
        )

    def for_notification(self, notification_id: uuid.UUID) -> list[NotificationDeliveryLog]:
        return list(
            self.db.scalars(
                select(NotificationDeliveryLog).where(
                    NotificationDeliveryLog.notification_id == notification_id
                )
            )
        )


def audience_condition(segment: dict, now: datetime) -> list:
    """Active members matching a campaign's segment (see schemas.Segment)."""
    conditions = [
        User.status == UserStatus.ACTIVE,
        exists().where(UserRole.user_id == User.id, UserRole.role_name == RoleName.MEMBER),
    ]
    if segment.get("gender"):
        conditions.append(User.gender == segment["gender"])
    if segment.get("active_within_days"):
        conditions.append(
            User.last_active_at >= now - timedelta(days=segment["active_within_days"])
        )
    membership = segment.get("membership", "any")
    if membership == "premium":
        conditions.append(membership_running(User.id, now))
    elif membership == "free":
        conditions.append(~membership_running(User.id, now))
    if segment.get("states"):
        states = [state.lower() for state in segment["states"]]
        conditions.append(
            exists().where(Profile.user_id == User.id, func.lower(Profile.state).in_(states))
        )
    return conditions


class CampaignRepository(BaseRepository[NotificationCampaign]):
    model = NotificationCampaign

    def listed(self, offset: int, limit: int) -> tuple[list[NotificationCampaign], int]:
        total = self.db.scalar(select(func.count()).select_from(NotificationCampaign))
        items = self.db.scalars(
            select(NotificationCampaign)
            .order_by(NotificationCampaign.scheduled_at.desc(), NotificationCampaign.id)
            .offset(offset)
            .limit(limit)
        )
        return list(items), total

    def get_for_update(self, campaign_id: uuid.UUID) -> NotificationCampaign | None:
        return self.db.get(NotificationCampaign, campaign_id, with_for_update=True)

    def claim_due(self, now: datetime) -> NotificationCampaign | None:
        """The next campaign to send, locked; another worker skips it."""
        return self.db.scalar(
            select(NotificationCampaign)
            .where(
                NotificationCampaign.status.in_((CampaignStatus.SCHEDULED, CampaignStatus.SENDING)),
                NotificationCampaign.scheduled_at <= now,
            )
            .order_by(NotificationCampaign.scheduled_at)
            .limit(1)
            .with_for_update(skip_locked=True)
        )

    def audience_size(self, segment: dict, now: datetime) -> int:
        return self.db.scalar(select(func.count()).where(*audience_condition(segment, now)))

    def next_members(
        self, segment: dict, now: datetime, after: uuid.UUID | None, limit: int
    ) -> list[uuid.UUID]:
        query = select(User.id).where(*audience_condition(segment, now))
        if after is not None:
            query = query.where(User.id > after)
        return list(self.db.scalars(query.order_by(User.id).limit(limit)))
