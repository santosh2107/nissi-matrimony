import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.notifications.models import NotificationKind, Platform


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
