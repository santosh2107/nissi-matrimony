import uuid
from datetime import date, datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.auth.schemas import NewPassword, normalize_identifier
from app.modules.users.models import STAFF_ROLES, RoleName, UserStatus

# --- Dashboard ---------------------------------------------------------------------------


class MemberFigures(BaseModel):
    total: int
    active: int
    new: int
    premium: int


class ProfileFigures(BaseModel):
    approved: int
    pending: int


class RevenueFigures(BaseModel):
    currency: str
    recent_paise: int
    total_paise: int
    refunded_paise: int


class AdminDashboard(BaseModel):
    """A section is null when the staff member's role may not see it."""

    window_days: int
    members: MemberFigures
    profiles: ProfileFigures
    pending_verifications: int | None
    open_reports: int | None
    revenue: RevenueFigures | None
    permissions: list[str]


# --- Users -------------------------------------------------------------------------------


class AccountKind(StrEnum):
    MEMBER = "member"
    STAFF = "staff"


class UserQuery(BaseModel):
    q: str | None = Field(default=None, max_length=100)
    status: UserStatus | None = None
    kind: AccountKind | None = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)

    @field_validator("q")
    @classmethod
    def _blank_is_none(cls, value: str | None) -> str | None:
        value = (value or "").strip()
        return value or None


class AdminUserItem(BaseModel):
    id: uuid.UUID
    email: str | None
    phone: str | None
    status: str
    roles: list[str]
    gender: str | None
    profile_id: str | None
    full_name: str | None
    profile_status: str | None
    premium: bool
    id_verified: bool
    last_active_at: datetime | None
    created_at: datetime


class AdminUserDetail(AdminUserItem):
    profile_uuid: uuid.UUID | None
    plan_name: str | None
    plan_ends_at: datetime | None
    open_reports_against: int
    payments: int


# --- Staff -------------------------------------------------------------------------------


def _staff_roles(value: list[RoleName]) -> list[RoleName]:
    roles = sorted(set(value))
    if not roles:
        raise ValueError("Choose at least one role")
    if any(role not in STAFF_ROLES for role in roles):
        raise ValueError("Only staff roles can be given here")
    return roles


class StaffCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(max_length=254)
    password: NewPassword
    roles: list[RoleName] = Field(max_length=4)

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        if "@" not in value:
            raise ValueError("Staff accounts need an email address")
        return normalize_identifier(value)

    @field_validator("roles")
    @classmethod
    def _roles(cls, value: list[RoleName]) -> list[RoleName]:
        return _staff_roles(value)


class StaffRolesUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    roles: list[RoleName] = Field(max_length=4)

    @field_validator("roles")
    @classmethod
    def _roles(cls, value: list[RoleName]) -> list[RoleName]:
        return _staff_roles(value)


class StaffReason(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=3, max_length=500)


class StaffRead(BaseModel):
    id: uuid.UUID
    email: str | None
    roles: list[str]
    status: str
    last_active_at: datetime | None
    created_at: datetime


# --- Exports -----------------------------------------------------------------------------


class ExportKind(StrEnum):
    MEMBERS = "members"
    PAYMENTS = "payments"
    REPORTS = "reports"
    AUDIT = "audit"


class ExportQuery(BaseModel):
    """Rows created on or after `since` and on or before `until` (dates, inclusive)."""

    since: date | None = None
    until: date | None = None

    @field_validator("until")
    @classmethod
    def _ordered(cls, value: date | None, info) -> date | None:
        since = info.data.get("since")
        if value and since and value < since:
            raise ValueError("The end date must not be before the start date")
        return value
