"""Notifications: the in-app notice, the member's choices, their devices, the wording,
and a log of every push and email attempt.

Notices never carry message text, contact details or names: the wording comes from
`notification_templates`, and the member opens the app to see more.
"""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, utc_now


class NotificationKind(StrEnum):
    INTEREST_RECEIVED = "interest_received"
    INTEREST_ACCEPTED = "interest_accepted"
    MESSAGE_RECEIVED = "message_received"
    PROFILE_VIEWED = "profile_viewed"
    NEW_MATCHES = "new_matches"
    VERIFICATION_APPROVED = "verification_approved"
    VERIFICATION_REJECTED = "verification_rejected"
    PAYMENT_RECEIVED = "payment_received"
    SUBSCRIPTION_EXPIRING = "subscription_expiring"
    # Staff news sent to a group of members (a campaign); members may turn it off.
    ANNOUNCEMENT = "announcement"


class Channel(StrEnum):
    PUSH = "push"
    EMAIL = "email"


class DeliveryStatus(StrEnum):
    QUEUED = "queued"
    SENT = "sent"
    FAILED = "failed"
    # Nothing to send to, or the member turned the channel off before it went out.
    SKIPPED = "skipped"


class CampaignStatus(StrEnum):
    SCHEDULED = "scheduled"
    SENDING = "sending"
    SENT = "sent"
    CANCELLED = "cancelled"


class Platform(StrEnum):
    ANDROID = "android"
    IOS = "ios"


def _one_of(column: str, enum: type[StrEnum]) -> CheckConstraint:
    values = ", ".join(f"'{member}'" for member in enum)
    return CheckConstraint(f"{column} IN ({values})", name=f"{column}_valid")


class NotificationTemplate(Base):
    """The wording of each kind. `{name}` placeholders are filled from the notice's ids
    (for example `{profile_id}` in a deep link), never from member details."""

    __tablename__ = "notification_templates"
    __table_args__ = (_one_of("kind", NotificationKind),)

    kind: Mapped[str] = mapped_column(String(32), primary_key=True)
    title: Mapped[str] = mapped_column(String(80))
    body: Mapped[str] = mapped_column(String(240))
    # A path inside the app, such as "chat/{conversation_id}".
    deep_link: Mapped[str] = mapped_column(String(120))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        _one_of("kind", NotificationKind),
        # The same happening is told once, however often it is reported.
        UniqueConstraint("user_id", "dedupe_key"),
        Index("ix_notifications_user_created", "user_id", "created_at"),
        Index(
            "ix_notifications_user_unread",
            "user_id",
            postgresql_where=text("read_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(32))
    title: Mapped[str] = mapped_column(String(80))
    body: Mapped[str] = mapped_column(String(240))
    deep_link: Mapped[str] = mapped_column(String(120))
    # The member whose action caused it, if any; their notices hide if either blocks.
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    dedupe_key: Mapped[str] = mapped_column(String(120))
    # False when the member turned in-app notices of this kind off: the row is kept
    # only so its push or email can be sent and logged.
    shown: Mapped[bool] = mapped_column(Boolean, default=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class NotificationPreference(Base):
    """A member's choice for one kind. Without a row the defaults apply (see service)."""

    __tablename__ = "notification_preferences"
    __table_args__ = (
        _one_of("kind", NotificationKind),
        UniqueConstraint("user_id", "kind"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(32))
    in_app: Mapped[bool] = mapped_column(Boolean)
    push: Mapped[bool] = mapped_column(Boolean)
    email: Mapped[bool] = mapped_column(Boolean)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


class DeviceToken(Base):
    """A device that receives pushes. A token belongs to one account at a time."""

    __tablename__ = "device_tokens"
    __table_args__ = (_one_of("platform", Platform),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token: Mapped[str] = mapped_column(String(512), unique=True)
    platform: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class NotificationDeliveryLog(Base):
    """One push or email for one notice: queued, then sent, failed or skipped."""

    __tablename__ = "notification_delivery_logs"
    __table_args__ = (
        _one_of("channel", Channel),
        _one_of("status", DeliveryStatus),
        UniqueConstraint("notification_id", "channel"),
        Index(
            "ix_notification_delivery_logs_due",
            "next_attempt_at",
            postgresql_where=text("status = 'queued'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    notification_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("notifications.id", ondelete="CASCADE")
    )
    channel: Mapped[str] = mapped_column(String(8))
    status: Mapped[str] = mapped_column(String(8), default=DeliveryStatus.QUEUED)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    # A short reason, never the payload.
    last_error: Mapped[str | None] = mapped_column(String(200))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class NotificationCampaign(Base):
    """An announcement for a group of members, sent from `scheduled_at` in batches.
    Each member gets it once (dedupe key `campaign:<id>`); `cursor` is the last
    account id reached, so a stopped worker carries on where it left off."""

    __tablename__ = "notification_campaigns"
    __table_args__ = (
        _one_of("status", CampaignStatus),
        Index(
            "ix_notification_campaigns_due",
            "scheduled_at",
            postgresql_where=text("status IN ('scheduled', 'sending')"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(80))
    body: Mapped[str] = mapped_column(String(240))
    # A path inside the app, such as "premium"; empty opens nothing.
    link: Mapped[str] = mapped_column(String(120), default="")
    # Who receives it: gender, membership, active_within_days, states.
    segment: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    status: Mapped[str] = mapped_column(String(16), default=CampaignStatus.SCHEDULED)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    cursor: Mapped[uuid.UUID | None]
    recipients: Mapped[int] = mapped_column(Integer, default=0)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
