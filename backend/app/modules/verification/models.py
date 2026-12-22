"""Optional identity verification. Documents are encrypted at rest, seen only by
verification staff through short-lived links, and deleted after the decision."""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utc_now


class DocumentType(StrEnum):
    """Accepted identity documents. Aadhaar is deliberately neither required nor offered."""

    PASSPORT = "passport"
    DRIVING_LICENCE = "driving_licence"
    VOTER_ID = "voter_id"
    PAN_CARD = "pan_card"
    OTHER_GOVERNMENT_ID = "other_government_id"


class VerificationStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class DocumentSide(StrEnum):
    FRONT = "front"
    BACK = "back"


def _one_of(column: str, enum: type[StrEnum]) -> CheckConstraint:
    values = ", ".join(f"'{member}'" for member in enum)
    return CheckConstraint(f"{column} IN ({values})", name=f"{column}_valid")


class VerificationRequest(Base):
    __tablename__ = "verification_requests"
    __table_args__ = (
        _one_of("document_type", DocumentType),
        _one_of("status", VerificationStatus),
        CheckConstraint(
            "status <> 'rejected' OR rejection_reason IS NOT NULL", name="rejection_has_reason"
        ),
        # One request waiting for staff per member.
        Index(
            "uq_verification_requests_pending",
            "user_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
        Index("ix_verification_requests_queue", "status", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    document_type: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16), default=VerificationStatus.PENDING)
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    assigned_to_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Set when the retention job deletes the documents; the decision stays.
    documents_purged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )

    documents: Mapped[list["VerificationDocument"]] = relationship(
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="VerificationDocument.side.desc()",
        lazy="selectin",
    )


class VerificationDocument(Base):
    """One side of the document. The file itself is stored encrypted, under a key
    derived from this row's id (see verification.documents)."""

    __tablename__ = "verification_documents"
    __table_args__ = (
        _one_of("side", DocumentSide),
        Index("uq_verification_documents_side", "request_id", "side", unique=True),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    request_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("verification_requests.id", ondelete="CASCADE")
    )
    side: Mapped[str] = mapped_column(String(8))
    content_type: Mapped[str] = mapped_column(String(32))
    size_bytes: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
