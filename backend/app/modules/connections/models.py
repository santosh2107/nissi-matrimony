import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, utc_now


class InterestStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


class InterestAction(StrEnum):
    """What a member does to a pending interest; see InterestService.respond."""

    ACCEPT = "accept"
    REJECT = "reject"
    WITHDRAW = "withdraw"


class ReportReason(StrEnum):
    """The report categories first seeded by migration; the report_categories table
    is the list members choose from."""

    FAKE_PROFILE = "fake_profile"
    INAPPROPRIATE_CONTENT = "inappropriate_content"
    HARASSMENT = "harassment"
    SCAM = "scam"
    ALREADY_MARRIED = "already_married"
    OTHER = "other"


class ReportStatus(StrEnum):
    OPEN = "open"
    RESOLVED = "resolved"
    DISMISSED = "dismissed"


def _one_of(column: str, enum: type[StrEnum]) -> CheckConstraint:
    values = ", ".join(f"'{member}'" for member in enum)
    return CheckConstraint(f"{column} IN ({values})", name=f"{column}_valid")


def _user_fk() -> Mapped[uuid.UUID]:
    return mapped_column(ForeignKey("users.id", ondelete="CASCADE"))


class Interest(Base):
    """One member's interest in another. Only a pending interest can change state."""

    __tablename__ = "interests"
    __table_args__ = (
        CheckConstraint("sender_user_id <> receiver_user_id", name="not_to_self"),
        _one_of("status", InterestStatus),
        # At most one pending interest between two members, whichever way it was sent.
        Index(
            "uq_interests_pending_pair",
            func.least(text("sender_user_id"), text("receiver_user_id")),
            func.greatest(text("sender_user_id"), text("receiver_user_id")),
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
        Index("ix_interests_received", "receiver_user_id", "status", "created_at"),
        Index("ix_interests_sent", "sender_user_id", "status", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    sender_user_id: Mapped[uuid.UUID] = _user_fk()
    receiver_user_id: Mapped[uuid.UUID] = _user_fk()
    status: Mapped[str] = mapped_column(String(16), default=InterestStatus.PENDING)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


class Connection(Base):
    """Two members who accepted each other. Stored once, lower user id first."""

    __tablename__ = "connections"
    __table_args__ = (
        UniqueConstraint("user_a_id", "user_b_id", name="uq_connections_pair"),
        CheckConstraint("user_a_id < user_b_id", name="ordered_pair"),
        Index("ix_connections_user_b", "user_b_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_a_id: Mapped[uuid.UUID] = _user_fk()
    user_b_id: Mapped[uuid.UUID] = _user_fk()
    interest_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("interests.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ShortlistedProfile(Base):
    """A profile a member saved for later. Only that member ever sees it."""

    __tablename__ = "shortlisted_profiles"
    __table_args__ = (
        UniqueConstraint("user_id", "profile_id", name="uq_shortlisted_profiles_pair"),
        Index("ix_shortlisted_profiles_recent", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = _user_fk()
    profile_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"))
    note: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


class BlockedUser(Base):
    """A block works both ways: neither member sees or reaches the other."""

    __tablename__ = "blocked_users"
    __table_args__ = (
        UniqueConstraint("blocker_user_id", "blocked_user_id", name="uq_blocked_users_pair"),
        CheckConstraint("blocker_user_id <> blocked_user_id", name="not_self"),
        Index("ix_blocked_users_blocked", "blocked_user_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    blocker_user_id: Mapped[uuid.UUID] = _user_fk()
    blocked_user_id: Mapped[uuid.UUID] = _user_fk()
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class UserReport(Base):
    """A member reporting another member's profile, for staff to review."""

    __tablename__ = "user_reports"
    __table_args__ = (
        CheckConstraint("reporter_user_id <> reported_user_id", name="not_self"),
        _one_of("status", ReportStatus),
        # One open report per reporter and member; staff close it before another.
        Index(
            "uq_user_reports_open",
            "reporter_user_id",
            "reported_user_id",
            unique=True,
            postgresql_where=text("status = 'open'"),
        ),
        Index("ix_user_reports_queue", "status", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    reporter_user_id: Mapped[uuid.UUID] = _user_fk()
    reported_user_id: Mapped[uuid.UUID] = _user_fk()
    profile_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("profiles.id", ondelete="SET NULL")
    )
    reason: Mapped[str] = mapped_column(
        String(32), ForeignKey("report_categories.code", ondelete="RESTRICT")
    )
    details: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default=ReportStatus.OPEN)
    assigned_to_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    handled_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    handled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolution: Mapped[str | None] = mapped_column(String(16))
    resolution_note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )
