import re
import uuid
from datetime import date, datetime
from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from app.modules.profiles.models import (
    Audience,
    Diet,
    FamilyType,
    FamilyValues,
    Habit,
    IncomeRange,
    MaritalStatus,
    PhotoStatus,
    ProfileStatus,
)
from app.modules.users.models import Gender, ProfileCreator


def _text(max_length: int, min_length: int = 1):
    return Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=min_length, max_length=max_length),
    ]


def _check_name(value: str) -> str:
    value = re.sub(r"\s+", " ", value)
    if not re.fullmatch(r"[^\W\d_]+(?:[ .'-]+[^\W\d_]+)*\.?", value):
        raise ValueError("Use letters only, with spaces, dots, hyphens or apostrophes")
    return value


def _unique(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result = []
    for value in values:
        if value.casefold() not in seen:
            seen.add(value.casefold())
            result.append(value)
    return result


Name = Annotated[_text(80, 2), AfterValidator(_check_name)]
Label = _text(60)
Detail = _text(100)
Place = _text(120)
LongText = _text(1000)
Height = Annotated[int, Field(ge=120, le=230)]
Age = Annotated[int, Field(ge=18, le=80)]
Siblings = Annotated[int, Field(ge=0, le=20)]


def _list_of(item, max_items: int):
    return Annotated[list[item], Field(max_length=max_items), AfterValidator(_unique)]


class _Partial(BaseModel):
    """Fields left out are unchanged; null clears a field."""

    model_config = ConfigDict(extra="forbid")


class EducationFields(_Partial):
    degree: Detail | None = None
    institution: Place | None = None


class ProfessionFields(_Partial):
    occupation: Detail | None = None
    company: Place | None = None
    income_range: IncomeRange | None = None


class FamilyFields(_Partial):
    father_occupation: Detail | None = None
    mother_occupation: Detail | None = None
    brothers: Siblings | None = None
    sisters: Siblings | None = None
    family_type: FamilyType | None = None
    family_values: FamilyValues | None = None


class LifestyleFields(_Partial):
    diet: Diet | None = None
    smoking: Habit | None = None
    drinking: Habit | None = None
    hobbies: _list_of(_text(40), 15) | None = None


class ProfileUpdate(_Partial):
    full_name: Name | None = None
    marital_status: MaritalStatus | None = None
    height_cm: Height | None = None
    mother_tongue: Label | None = None
    religion: Label | None = None
    community: Label | None = None
    country: Label | None = None
    state: Label | None = None
    city: Label | None = None
    about_me: LongText | None = None
    education: EducationFields | None = None
    profession: ProfessionFields | None = None
    family: FamilyFields | None = None
    lifestyle: LifestyleFields | None = None


class PreferencesUpdate(_Partial):
    age_min: Age | None = None
    age_max: Age | None = None
    height_min_cm: Height | None = None
    height_max_cm: Height | None = None
    marital_statuses: _list_of(MaritalStatus, len(MaritalStatus)) | None = None
    religions: _list_of(Label, 20) | None = None
    mother_tongues: _list_of(Label, 20) | None = None
    locations: _list_of(Label, 20) | None = None
    diets: _list_of(Diet, len(Diet)) | None = None
    educations: _list_of(Detail, 10) | None = None
    occupations: _list_of(Detail, 10) | None = None
    smoking: _list_of(Habit, len(Habit)) | None = None
    drinking: _list_of(Habit, len(Habit)) | None = None
    about_partner: LongText | None = None


class PrivacyUpdate(_Partial):
    photo_visibility: Audience | None = None
    contact_visibility: Audience | None = None
    income_visibility: Audience | None = None
    hide_profile: bool | None = None
    show_online_status: bool | None = None

    @model_validator(mode="after")
    def check_audiences(self) -> "PrivacyUpdate":
        if self.photo_visibility == Audience.NOBODY:
            raise ValueError("Photos can be shown to all members or to connections")
        if self.contact_visibility == Audience.ALL_MEMBERS:
            raise ValueError("Contact details can be shown only to connections, or to nobody")
        return self


class PhotoOrderUpdate(BaseModel):
    photo_ids: list[uuid.UUID] = Field(min_length=1, max_length=50)


class RejectRequest(BaseModel):
    reason: _text(500, 5)


# --- Responses -------------------------------------------------------------------


class _Read(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class EducationRead(_Read):
    degree: str | None
    institution: str | None


class ProfessionRead(_Read):
    occupation: str | None
    company: str | None
    income_range: IncomeRange | None


class FamilyRead(_Read):
    father_occupation: str | None
    mother_occupation: str | None
    brothers: int | None
    sisters: int | None
    family_type: FamilyType | None
    family_values: FamilyValues | None


class LifestyleRead(_Read):
    diet: Diet | None
    smoking: Habit | None
    drinking: Habit | None
    hobbies: list[str]


class PreferencesRead(_Read):
    age_min: int | None
    age_max: int | None
    height_min_cm: int | None
    height_max_cm: int | None
    marital_statuses: list[MaritalStatus]
    religions: list[str]
    mother_tongues: list[str]
    locations: list[str]
    diets: list[Diet]
    educations: list[str]
    occupations: list[str]
    smoking: list[Habit]
    drinking: list[Habit]
    about_partner: str | None


class PrivacyRead(_Read):
    photo_visibility: Audience
    contact_visibility: Audience
    income_visibility: Audience
    hide_profile: bool
    show_online_status: bool


class PhotoRead(BaseModel):
    id: uuid.UUID
    position: int
    is_primary: bool
    status: PhotoStatus
    width: int
    height: int
    # Short-lived links, relative to the API base URL.
    url: str
    thumbnail_url: str


class ProfileRead(BaseModel):
    id: uuid.UUID
    profile_id: str = Field(description="Public profile ID, e.g. NM100001")
    status: ProfileStatus
    rejection_reason: str | None
    completion: int = Field(description="Percentage, 0 to 100")
    missing_for_submission: list[str]
    full_name: str | None
    date_of_birth: date | None
    age: int | None
    gender: Gender | None
    profile_created_by: ProfileCreator | None
    marital_status: MaritalStatus | None
    height_cm: int | None
    mother_tongue: str | None
    religion: str | None
    community: str | None
    country: str | None
    state: str | None
    city: str | None
    about_me: str | None
    education: EducationRead
    profession: ProfessionRead
    family: FamilyRead
    lifestyle: LifestyleRead
    preferences: PreferencesRead
    privacy: PrivacyRead
    photos: list[PhotoRead]
    submitted_at: datetime | None
    approved_at: datetime | None
    updated_at: datetime


class StatusChangeRead(_Read):
    from_status: ProfileStatus | None
    to_status: ProfileStatus
    reason: str | None
    created_at: datetime


class ReviewProfileRead(ProfileRead):
    status_history: list[StatusChangeRead]


class ReviewQueueItem(BaseModel):
    id: uuid.UUID
    profile_id: str
    status: ProfileStatus
    full_name: str | None
    age: int | None
    gender: Gender | None
    city: str | None
    thumbnail_url: str | None
    submitted_at: datetime | None
