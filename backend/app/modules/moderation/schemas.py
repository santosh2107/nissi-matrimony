import uuid
from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, StringConstraints

from app.modules.moderation.models import ModerationActionType, ReportKind, ReportResolution

Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=1000)]


class ReportCategoryRead(BaseModel):
    code: str
    label: str
    for_profiles: bool
    for_conversations: bool


class MemberRef(BaseModel):
    user_id: uuid.UUID
    profile_id: str | None
    full_name: str | None
    # active, suspended, deletion_requested, or erased once the account is gone.
    status: str


class ReportQueueItem(BaseModel):
    id: uuid.UUID
    kind: ReportKind
    category: ReportCategoryRead
    details: str | None
    status: str
    created_at: datetime
    reporter: MemberRef
    reported: MemberRef
    assigned: bool
    assigned_to_me: bool
    # Different members with an open report against the reported member.
    open_reporters: int
    flagged: bool


class ModerationActionRead(BaseModel):
    id: uuid.UUID
    action: ModerationActionType
    reason: str
    report_kind: ReportKind | None
    report_id: uuid.UUID | None
    actor_user_id: uuid.UUID
    created_at: datetime


class ReportRead(ReportQueueItem):
    conversation_id: uuid.UUID | None
    resolution: ReportResolution | None
    resolution_note: str | None
    handled_at: datetime | None
    member_history: list[ModerationActionRead]


class ReportResolve(BaseModel):
    resolution: ReportResolution
    # Kept for staff; for a warning or suspension it is also the recorded reason.
    note: Reason


class ReportedMessage(BaseModel):
    seq: int
    from_reporter: bool
    kind: str
    body: str | None
    has_attachment: bool
    created_at: datetime


class MemberAction(BaseModel):
    reason: Reason


class MemberModerationRead(BaseModel):
    member: MemberRef
    open_reporters: int
    flagged: bool
    actions: list[ModerationActionRead]


class AuditLogRead(BaseModel):
    id: uuid.UUID
    actor_user_id: uuid.UUID | None
    action: str
    target_type: str
    target_id: str
    details: dict[str, Any]
    ip_address: str | None
    created_at: datetime


class DeletionRequestRead(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    status: str
    requested_at: datetime
    erase_after: datetime
    erased_at: datetime | None
