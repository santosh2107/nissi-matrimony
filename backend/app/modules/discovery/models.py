import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, utc_now


def _user_fk() -> Mapped[uuid.UUID]:
    return mapped_column(ForeignKey("users.id", ondelete="CASCADE"))


class ProfileView(Base):
    """A member opening another member's profile: one row per viewer, profile and day."""

    __tablename__ = "profile_views"
    __table_args__ = (
        UniqueConstraint(
            "viewer_user_id", "profile_id", "viewed_on", name="uq_profile_views_daily"
        ),
        Index("ix_profile_views_profile_recent", "profile_id", "last_viewed_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    viewer_user_id: Mapped[uuid.UUID] = _user_fk()
    profile_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("profiles.id", ondelete="CASCADE"))
    viewed_on: Mapped[date]
    view_count: Mapped[int] = mapped_column(default=1)
    first_viewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    last_viewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class SavedSearch(Base):
    """A named set of filters a member can run again."""

    __tablename__ = "saved_searches"
    __table_args__ = (UniqueConstraint("user_id", "name", name="uq_saved_searches_name"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = _user_fk()
    name: Mapped[str] = mapped_column(String(60))
    filters: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


class SearchHistory(Base):
    """Filters a member searched with recently; only the latest few are kept."""

    __tablename__ = "search_history"
    __table_args__ = (Index("ix_search_history_user_recent", "user_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = _user_fk()
    filters: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
