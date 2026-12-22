import uuid
from datetime import datetime
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.modules.notifications.models import CampaignStatus, NotificationKind, Platform
from app.modules.users.models import Gender


class NotificationRead(BaseModel):
    """What the app shows. The member who caused it is never named."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: NotificationKind
    title: str
    body: str
    deep_link: str
    read: bool
    created_at: datetime


class NotificationQuery(BaseModel):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)
    unread_only: bool = False


class ReadAllResult(BaseModel):
    marked: int


class PreferenceRead(BaseModel):
    kind: NotificationKind
    in_app: bool
    push: bool
    email: bool


class PreferenceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: NotificationKind
    in_app: bool | None = None
    push: bool | None = None
    email: bool | None = None


class PreferencesUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    preferences: list[PreferenceUpdate] = Field(min_length=1, max_length=len(NotificationKind))


class DeviceWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=8, max_length=512, pattern=r"^[A-Za-z0-9_:\-.]+$")
    platform: Platform


class DeviceRead(BaseModel):
    """The token itself is never sent back."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    platform: Platform
    created_at: datetime
    last_seen_at: datetime


# --- Staff: campaigns and wording -------------------------------------------------------

Text80 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Text240 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]
# A path inside the app, such as "premium"; never an outside address.
AppLink = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=120, pattern=r"^([a-z][a-z0-9/_-]*)?$")
]
StateName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]


class Membership(StrEnum):
    ANY = "any"
    FREE = "free"
    PREMIUM = "premium"


class Segment(BaseModel):
    """Who receives a campaign. Empty fields mean everyone; always active members only."""

    model_config = ConfigDict(extra="forbid")

    gender: Gender | None = None
    membership: Membership = Membership.ANY
    active_within_days: int | None = Field(default=None, ge=1, le=365)
    states: list[StateName] = Field(default_factory=list, max_length=40)


class CampaignCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Text80
    body: Text240
    link: AppLink = ""
    segment: Segment = Field(default_factory=Segment)
    # Empty sends at the next worker round.
    scheduled_at: datetime | None = None


class CampaignRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    body: str
    link: str
    segment: Segment
    status: CampaignStatus
    scheduled_at: datetime
    recipients: int
    created_by_user_id: uuid.UUID | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class AudienceRead(BaseModel):
    members: int


class TemplateRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    kind: NotificationKind
    title: str
    body: str
    deep_link: str
    is_active: bool
    placeholders: list[str]
    updated_at: datetime


class TemplateUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Text80 | None = None
    body: Text240 | None = None
    deep_link: (
        Annotated[
            str,
            StringConstraints(
                strip_whitespace=True, max_length=120, pattern=r"^[a-z{][a-z0-9/_{}-]*$"
            ),
        ]
        | None
    ) = None
    is_active: bool | None = None
