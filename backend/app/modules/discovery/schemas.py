import uuid
from datetime import datetime
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.modules.profiles.models import (
    Diet,
    FamilyType,
    FamilyValues,
    Habit,
    IncomeRange,
    MaritalStatus,
)
from app.modules.profiles.schemas import Age, Detail, Height, Label, _list_of

ProfileCode = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[A-Za-z]{0,8}\d{1,12}$"),
]


class SortOrder(StrEnum):
    NEWEST = "newest"
    RECENTLY_ACTIVE = "recently_active"
    AGE_ASCENDING = "age_ascending"
    AGE_DESCENDING = "age_descending"


class SearchFilters(BaseModel):
    """Search filters. Every filter is optional; an empty list means any."""

    model_config = ConfigDict(extra="forbid")

    profile_id: ProfileCode | None = None
    age_min: Age | None = None
    age_max: Age | None = None
    height_min_cm: Height | None = None
    height_max_cm: Height | None = None
    marital_statuses: _list_of(MaritalStatus, 4) = []
    religions: _list_of(Label, 10) = []
    mother_tongues: _list_of(Label, 10) = []
    country: Label | None = None
    state: Label | None = None
    city: Label | None = None
    education: Detail | None = None
    occupation: Detail | None = None
    diets: _list_of(Diet, 4) = []
    smoking: _list_of(Habit, 3) = []
    drinking: _list_of(Habit, 3) = []
    # Matches only members who show their income to all members.
    income_ranges: _list_of(IncomeRange, 7) = []
    with_photo: bool = False

    @model_validator(mode="after")
    def _ranges(self):
        for low, high, what in (
            ("age_min", "age_max", "age"),
            ("height_min_cm", "height_max_cm", "height"),
        ):
            lower, upper = getattr(self, low), getattr(self, high)
            if lower is not None and upper is not None and lower > upper:
                raise ValueError(f"The highest {what} cannot be below the lowest {what}")
        return self

    def is_empty(self) -> bool:
        return self == SearchFilters()


class SearchQuery(SearchFilters):
    sort: SortOrder = SortOrder.NEWEST
    page: Annotated[int, Field(ge=1)] = 1
    page_size: Annotated[int, Field(ge=1, le=100)] = 20


class Page(BaseModel):
    page: Annotated[int, Field(ge=1)] = 1
    page_size: Annotated[int, Field(ge=1, le=100)] = 20


class ProfileCard(BaseModel):
    """What a search result shows. Never contact details or exact activity times."""

    id: uuid.UUID
    profile_id: str
    full_name: str | None
    age: int | None
    gender: str | None
    height_cm: int | None
    marital_status: MaritalStatus | None
    religion: str | None
    mother_tongue: str | None
    city: str | None
    state: str | None
    country: str | None
    education: str | None
    occupation: str | None
    photo_url: str | None
    active_recently: bool
    # Verification staff approved an identity document.
    id_verified: bool
    is_new: bool


class PublicPhotoRead(BaseModel):
    id: uuid.UUID
    is_primary: bool
    url: str
    thumbnail_url: str


class PublicProfileRead(BaseModel):
    """Another member's profile, as privacy settings allow."""

    id: uuid.UUID
    profile_id: str
    full_name: str | None
    age: int | None
    gender: str | None
    profile_created_by: str | None
    marital_status: MaritalStatus | None
    height_cm: int | None
    mother_tongue: str | None
    religion: str | None
    community: str | None
    country: str | None
    state: str | None
    city: str | None
    about_me: str | None
    degree: str | None
    institution: str | None
    occupation: str | None
    company: str | None
    # Null unless the member shows income to all members.
    income_range: IncomeRange | None
    father_occupation: str | None
    mother_occupation: str | None
    brothers: int | None
    sisters: int | None
    family_type: FamilyType | None
    family_values: FamilyValues | None
    diet: Diet | None
    smoking: Habit | None
    drinking: Habit | None
    hobbies: list[str]
    photos: list[PublicPhotoRead]
    active_recently: bool
    # Verification staff approved an identity document.
    id_verified: bool


class SavedSearchWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Label
    filters: SearchFilters


class SavedSearchRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    filters: SearchFilters
    created_at: datetime
    updated_at: datetime


class SearchHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    filters: SearchFilters
    created_at: datetime
