import uuid
from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utc_now


class UserStatus(StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    DELETION_REQUESTED = "deletion_requested"


class Gender(StrEnum):
    MALE = "male"
    FEMALE = "female"


class ProfileCreator(StrEnum):
    """Who manages the account on behalf of the person seeking a match."""

    SELF = "self"
    PARENT = "parent"
    SIBLING = "sibling"
    RELATIVE = "relative"
    GUARDIAN = "guardian"


class RoleName(StrEnum):
    MEMBER = "member"
    SUPER_ADMIN = "super_admin"
    VERIFICATION_STAFF = "verification_staff"
    SUPPORT_STAFF = "support_staff"
    FINANCE_STAFF = "finance_staff"


STAFF_ROLES = frozenset(RoleName) - {RoleName.MEMBER}


class Role(Base):
    """Reference data, seeded by migration."""

    __tablename__ = "roles"

    name: Mapped[str] = mapped_column(String(32), primary_key=True)


class UserRole(Base):
    __tablename__ = "user_roles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    role_name: Mapped[str] = mapped_column(ForeignKey("roles.name"), primary_key=True)


def _unique_unless_deleted(column: str) -> Index:
    """A deleted account keeps its row until erasure but releases its identifiers."""
    return Index(
        f"uq_users_{column}",
        column,
        unique=True,
        postgresql_where=text(f"status <> '{UserStatus.DELETION_REQUESTED}'"),
    )


class User(Base):
    """An account. An identifier is stored only after its owner has proven control of it."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("phone IS NOT NULL OR email IS NOT NULL", name="has_identifier"),
        CheckConstraint("email = lower(email)", name="email_lowercase"),
        CheckConstraint(
            "status IN ('active', 'suspended', 'deletion_requested')", name="status_valid"
        ),
        _unique_unless_deleted("phone"),
        _unique_unless_deleted("email"),
        _unique_unless_deleted("google_subject"),
        # Discovery filters members by gender and age.
        Index("ix_users_gender_date_of_birth", "gender", "date_of_birth"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    phone: Mapped[str | None] = mapped_column(String(16))
    email: Mapped[str | None] = mapped_column(String(254))
    google_subject: Mapped[str | None] = mapped_column(String(255))
    password_hash: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(24), default=UserStatus.ACTIVE)

    # Details of the person seeking a match; empty for staff accounts.
    date_of_birth: Mapped[date | None]
    gender: Mapped[str | None] = mapped_column(String(16))
    profile_created_by: Mapped[str | None] = mapped_column(String(16))

    deletion_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Set when verification staff approve an identity document; shown as a badge.
    id_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Set when the member signs in or refreshes a session; never shown exactly.
    last_active_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )

    role_links: Mapped[list[UserRole]] = relationship(cascade="all, delete-orphan", lazy="selectin")

    @property
    def roles(self) -> set[RoleName]:
        return {RoleName(link.role_name) for link in self.role_links}


class DeletionStatus(StrEnum):
    PENDING = "pending"
    ERASED = "erased"


class AccountDeletionRequest(Base):
    """A closed account waiting for erasure. Kept after erasure, without a foreign key,
    as the record that the data was erased and when."""

    __tablename__ = "account_deletion_requests"
    __table_args__ = (
        CheckConstraint("status IN ('pending', 'erased')", name="status_valid"),
        CheckConstraint("(status = 'erased') = (erased_at IS NOT NULL)", name="erased_has_time"),
        Index("ix_account_deletion_requests_due", "status", "erase_after"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(unique=True)
    status: Mapped[str] = mapped_column(String(16), default=DeletionStatus.PENDING)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    erase_after: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    erased_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
