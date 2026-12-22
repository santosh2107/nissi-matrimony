"""Staff moderation: report categories, actions taken on members, and the audit log.

Moderation actions and audit entries keep member and staff ids without foreign keys,
so the record of what was done outlives an erased account.
"""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, DateTime, Index, SmallInteger, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, utc_now


class ReportKind(StrEnum):
    PROFILE = "profile"
    CONVERSATION = "conversation"


class ReportResolution(StrEnum):
    """What staff did about a report. Dismissing closes it as unfounded."""

    DISMISS = "dismiss"
    NO_ACTION = "no_action"
    WARN = "warn"
    SUSPEND = "suspend"


class ModerationActionType(StrEnum):
    WARN = "warn"
    SUSPEND = "suspend"
    REINSTATE = "reinstate"


def _one_of(column: str, enum: type[StrEnum]) -> CheckConstraint:
    values = ", ".join(f"'{member}'" for member in enum)
    return CheckConstraint(f"{column} IN ({values})", name=f"{column}_valid")


class ReportCategory(Base):
    """Reasons a member can give for a report: reference data, seeded by migration."""

    __tablename__ = "report_categories"

    code: Mapped[str] = mapped_column(String(32), primary_key=True)
    label: Mapped[str] = mapped_column(String(80))
    for_profiles: Mapped[bool] = mapped_column(Boolean, default=True)
    for_conversations: Mapped[bool] = mapped_column(Boolean, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    position: Mapped[int] = mapped_column(SmallInteger, default=0)


class ModerationAction(Base):
    __tablename__ = "moderation_actions"
    __table_args__ = (
        _one_of("action", ModerationActionType),
        CheckConstraint(
            "report_kind IS NULL OR report_kind IN ('profile', 'conversation')",
            name="report_kind_valid",
        ),
        CheckConstraint("(report_kind IS NULL) = (report_id IS NULL)", name="report_complete"),
        Index("ix_moderation_actions_target", "target_user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    target_user_id: Mapped[uuid.UUID]
    actor_user_id: Mapped[uuid.UUID]
    action: Mapped[str] = mapped_column(String(16))
    reason: Mapped[str] = mapped_column(Text)
    report_kind: Mapped[str | None] = mapped_column(String(16))
    report_id: Mapped[uuid.UUID | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class AuditLog(Base):
    """Append-only: a database trigger refuses updates and deletes. `details` holds
    ids and decisions, never documents, messages or contact details."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_created", "created_at"),
        Index("ix_audit_logs_target", "target_type", "target_id"),
        Index("ix_audit_logs_actor", "actor_user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # Null for work the system does on its own, such as erasing an account.
    actor_user_id: Mapped[uuid.UUID | None]
    action: Mapped[str] = mapped_column(String(64))
    target_type: Mapped[str] = mapped_column(String(32))
    target_id: Mapped[str] = mapped_column(String(64))
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    ip_address: Mapped[str | None] = mapped_column(String(45))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
