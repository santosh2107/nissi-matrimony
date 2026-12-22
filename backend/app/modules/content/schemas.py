import uuid
from datetime import datetime
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.modules.content.models import (
    BannerAudience,
    BannerPlacement,
    BannerTone,
    MasterCategory,
    PageSlug,
)

Text80 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
# A path inside the app, such as "premium" or "matches"; never an outside address.
AppLink = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=120, pattern=r"^[a-z][a-z0-9/_-]*$")
]


class BannerRead(BaseModel):
    """What the app shows."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    body: str
    link: str | None
    link_label: str | None
    tone: BannerTone


class AdminBannerRead(BannerRead):
    placement: BannerPlacement
    audience: BannerAudience
    starts_at: datetime
    ends_at: datetime | None
    is_active: bool
    sort_order: int
    # live, scheduled, ended or off, at the time of the request.
    state: str
    updated_at: datetime


class BannerWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Text80
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]
    link: AppLink | None = None
    link_label: Annotated[str, StringConstraints(strip_whitespace=True, max_length=30)] | None = (
        None
    )
    placement: BannerPlacement = BannerPlacement.HOME
    audience: BannerAudience = BannerAudience.ALL
    tone: BannerTone = BannerTone.INFO
    starts_at: datetime
    ends_at: datetime | None = None
    is_active: bool = True
    sort_order: int = Field(default=0, ge=0, le=1000)

    @model_validator(mode="after")
    def check(self) -> Self:
        if self.ends_at is not None and self.ends_at <= self.starts_at:
            raise ValueError("The end must be after the start")
        if bool(self.link) != bool(self.link_label):
            raise ValueError("A link needs a label, and a label needs a link")
        return self


class PageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    slug: PageSlug
    title: str
    body: str
    version: int
    updated_at: datetime


class AdminPageRead(PageRead):
    is_published: bool


class PageWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50_000)]
    is_published: bool


class MasterItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    category: MasterCategory
    label: str
    parent_id: uuid.UUID | None


class AdminMasterItemRead(MasterItemRead):
    sort_order: int
    is_active: bool


class MasterItemCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: MasterCategory
    label: Text80
    parent_id: uuid.UUID | None = None
    sort_order: int = Field(default=0, ge=0, le=10_000)


class MasterItemUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: Text80 | None = None
    sort_order: int | None = Field(default=None, ge=0, le=10_000)
    is_active: bool | None = None


class MasterQuery(BaseModel):
    category: MasterCategory
    parent_id: uuid.UUID | None = None
