import uuid
from datetime import date, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, utc_now


class RecommendationKind(StrEnum):
    # The member's current ranked list, replaced on every refresh.
    RECOMMENDED = "recommended"
    # A small set chosen once a day.
    DAILY = "daily"


class FeedbackAction(StrEnum):
    GOOD_MATCH = "good_match"
    # Also keeps the profile out of the member's recommendations.
    NOT_INTERESTED = "not_interested"


def _one_of(column: str, enum: type[StrEnum]) -> CheckConstraint:
    values = ", ".join(f"'{member}'" for member in enum)
    return CheckConstraint(f"{column} IN ({values})", name=f"{column}_valid")


def _user_fk() -> Mapped[uuid.UUID]:
    return mapped_column(ForeignKey("users.id", ondelete="CASCADE"))


def _profile_ref() -> Mapped[uuid.UUID]:
    return mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"))


class MatchPreferences(Base):
    """How a member wants matching to treat their partner preferences."""

    __tablename__ = "match_preferences"

    profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("profiles.id", ondelete="CASCADE"), primary_key=True
    )
    # Preferences that leave out profiles not meeting them (see scoring.MustHave).
    must_have: Mapped[list[str]] = mapped_column(ARRAY(String(24)))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


class MatchScore(Base):
    """The latest compatibility worked out between a member and a profile."""

    __tablename__ = "match_scores"
    __table_args__ = (
        UniqueConstraint("viewer_user_id", "profile_id", name="uq_match_scores_pair"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    viewer_user_id: Mapped[uuid.UUID] = _user_fk()
    profile_id: Mapped[uuid.UUID] = _profile_ref()
    score: Mapped[int | None] = mapped_column(SmallInteger)
    factors: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class MatchRecommendation(Base):
    """A profile recommended to a member, in rank order within its batch."""

    __tablename__ = "match_recommendations"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "kind", "batch_date", "profile_id", name="uq_match_recommendations_batch"
        ),
        Index("ix_match_recommendations_list", "user_id", "kind", "batch_date", "rank"),
        _one_of("kind", RecommendationKind),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = _user_fk()
    profile_id: Mapped[uuid.UUID] = _profile_ref()
    kind: Mapped[str] = mapped_column(String(16))
    batch_date: Mapped[date]
    rank: Mapped[int] = mapped_column(SmallInteger)
    score: Mapped[int | None] = mapped_column(SmallInteger)
    highlights: Mapped[list[str]] = mapped_column(ARRAY(String(120)), default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class RecommendationFeedback(Base):
    """What a member said about a recommended profile, kept for future ranking."""

    __tablename__ = "recommendation_feedback"
    __table_args__ = (
        UniqueConstraint("user_id", "profile_id", name="uq_recommendation_feedback_pair"),
        _one_of("action", FeedbackAction),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = _user_fk()
    profile_id: Mapped[uuid.UUID] = _profile_ref()
    action: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )
