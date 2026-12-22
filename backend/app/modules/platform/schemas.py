from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class SettingRead(BaseModel):
    key: str
    group: str
    label: str
    type: str
    value: Any
    default: Any
    minimum: int | None
    maximum: int | None
    max_length: int | None
    # True when staff set a value; otherwise the default applies.
    changed: bool
    # Sent to the app without sign-in.
    public: bool


class SettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    values: dict[str, Any] = Field(min_length=1, max_length=50)


class AppConfig(BaseModel):
    """What the app needs before sign-in. Nothing here is secret."""

    banners_enabled: bool
    maintenance_message: str
    support_email: str
    support_phone: str
    min_app_version: str
