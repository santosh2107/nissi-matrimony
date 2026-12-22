import uuid
from datetime import datetime
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.modules.connections.models import InterestAction, InterestStatus
from app.modules.discovery.schemas import Page, ProfileCard

Note = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
ReportDetails = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]


class Direction(StrEnum):
    SENT = "sent"
    RECEIVED = "received"


class InterestWrite(BaseModel):
    profile_id: uuid.UUID


class InterestUpdate(BaseModel):
    """`accept` and `reject` are for the receiver; `withdraw` is for the sender."""

    action: InterestAction


class InterestQuery(Page):
    status: InterestStatus = InterestStatus.PENDING


class InterestRead(BaseModel):
    id: uuid.UUID
    direction: Direction
    status: InterestStatus
    created_at: datetime
    responded_at: datetime | None


class InterestItem(InterestRead):
    """An interest with the other member's card."""

    profile: ProfileCard


class ConnectionItem(BaseModel):
    id: uuid.UUID
    connected_at: datetime
    profile: ProfileCard


class ShortlistWrite(BaseModel):
    profile_id: uuid.UUID
    note: Note | None = None


class ShortlistUpdate(BaseModel):
    note: Note | None = None


class ShortlistItem(BaseModel):
    note: str | None
    created_at: datetime
    profile: ProfileCard


class BlockedItem(BaseModel):
    """Who the member blocked. Only the name and profile id, never photos or details."""

    id: uuid.UUID
    profile_id: str | None
    full_name: str | None
    blocked_at: datetime


class ReportWrite(BaseModel):
    profile_id: uuid.UUID
    # A code from GET /reports/categories.
    reason: Annotated[str, StringConstraints(strip_whitespace=True, max_length=32)]
    details: ReportDetails | None = None
    # Also block the member, in the same step.
    block: bool = False


class ReportRead(BaseModel):
    id: uuid.UUID
    reason: str
    status: str
    created_at: datetime


class InterestBlocker(StrEnum):
    """Why the member cannot send an interest to this profile now."""

    PENDING = "pending"
    CONNECTED = "connected"
    DECLINED_RECENTLY = "declined_recently"
    DAILY_LIMIT = "daily_limit"
    PROFILE_NOT_APPROVED = "profile_not_approved"
    NOT_ALLOWED = "not_allowed"


class RelationshipRead(BaseModel):
    """How the member stands with one profile, for its actions."""

    interest: InterestRead | None
    connection_id: uuid.UUID | None
    shortlisted: bool
    note: str | None
    can_send_interest: bool
    interest_blocked_by: InterestBlocker | None
    interests_left_today: int | None = Field(
        description="Interests the member can still send in the last 24 hours; null if no limit"
    )


class ContactRead(BaseModel):
    phone: str | None
    email: str | None
