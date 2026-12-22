"""What staff publish in the app: banners, information pages and the lists members
choose from (master data)."""

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, utc_now


class BannerPlacement(StrEnum):
    HOME = "home"


class BannerAudience(StrEnum):
    ALL = "all"
    FREE = "free"
    PREMIUM = "premium"


class BannerTone(StrEnum):
    INFO = "info"
    PROMO = "promo"


class PageSlug(StrEnum):
    ABOUT = "about"
    FAQ = "faq"
    TERMS = "terms"
    PRIVACY = "privacy"
    CONTACT = "contact"


class MasterCategory(StrEnum):
    EDUCATION = "education"
    PROFESSION = "profession"
    RELIGION = "religion"
    MOTHER_TONGUE = "mother_tongue"
    STATE = "state"
    CITY = "city"


def _one_of(column: str, enum: type[StrEnum]) -> CheckConstraint:
    values = ", ".join(f"'{member}'" for member in enum)
    return CheckConstraint(f"{column} IN ({values})", name=f"{column}_valid")


class Banner(Base):
    """A short message shown in the app between `starts_at` and `ends_at`. Text only:
    no third-party images, so showing a banner tells no one about the member."""

    __tablename__ = "banners"
    __table_args__ = (
        _one_of("placement", BannerPlacement),
        _one_of("audience", BannerAudience),
        _one_of("tone", BannerTone),
        CheckConstraint("ends_at IS NULL OR ends_at > starts_at", name="dates_in_order"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(80))
    body: Mapped[str] = mapped_column(String(240))
    # A path inside the app (see the deep links of notifications), or empty.
    link: Mapped[str | None] = mapped_column(String(120))
    link_label: Mapped[str | None] = mapped_column(String(30))
    placement: Mapped[str] = mapped_column(String(16), default=BannerPlacement.HOME)
    audience: Mapped[str] = mapped_column(String(16), default=BannerAudience.ALL)
    tone: Mapped[str] = mapped_column(String(16), default=BannerTone.INFO)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


class CmsPage(Base):
    """An information page. Members see the published text; each save adds a version."""

    __tablename__ = "cms_pages"
    __table_args__ = (_one_of("slug", PageSlug),)

    slug: Mapped[str] = mapped_column(String(16), primary_key=True)
    title: Mapped[str] = mapped_column(String(120))
    body: Mapped[str] = mapped_column(Text)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False)
    version: Mapped[int] = mapped_column(Integer, default=1)
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


class MasterDataItem(Base):
    """One choice in a list, such as a religion or a state. A city has its state as
    parent. Items are switched off, never deleted, so profiles keep their value."""

    __tablename__ = "master_data"
    __table_args__ = (
        _one_of("category", MasterCategory),
        UniqueConstraint(
            "category",
            "parent_id",
            "label",
            name="uq_master_data_label",
            postgresql_nulls_not_distinct=True,
        ),
        Index("ix_master_data_category", "category", "sort_order"),
        CheckConstraint("(category = 'city') = (parent_id IS NOT NULL)", name="city_has_state"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    category: Mapped[str] = mapped_column(String(16))
    label: Mapped[str] = mapped_column(String(80))
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("master_data.id", ondelete="RESTRICT")
    )
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )
