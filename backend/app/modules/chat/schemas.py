import uuid
from datetime import datetime
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.modules.chat.models import AttachmentKind, MessageKind
from app.modules.discovery.schemas import ProfileCard

ClientMessageId = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=8, max_length=64, pattern=r"^[\w.-]+$")
]


class MessageStatus(StrEnum):
    """How far the sender's message got. Only the sender sees it."""

    SENT = "sent"
    DELIVERED = "delivered"
    READ = "read"


class AttachmentRead(BaseModel):
    id: uuid.UUID
    kind: AttachmentKind
    file_name: str
    content_type: str
    size_bytes: int
    width: int | None
    height: int | None
    # Short-lived links for this viewer, relative to the API base URL.
    url: str
    thumbnail_url: str | None


class MessageRead(BaseModel):
    id: uuid.UUID
    conversation_id: uuid.UUID
    sender_id: uuid.UUID
    client_message_id: str
    seq: int
    kind: MessageKind
    body: str | None
    attachment: AttachmentRead | None
    status: MessageStatus | None
    created_at: datetime


class Presence(BaseModel):
    """Null when the member hides their online status."""

    online: bool | None
    last_seen_at: datetime | None


class ConversationRead(BaseModel):
    id: uuid.UUID
    other_user_id: uuid.UUID
    profile: ProfileCard | None
    last_message: MessageRead | None
    unread_count: int
    presence: Presence
    # The latest message the other member has read, for read ticks.
    read_up_to_seq: int


class ConversationStart(BaseModel):
    profile_id: uuid.UUID


class MessageSend(BaseModel):
    client_message_id: ClientMessageId
    body: str | None = Field(default=None, max_length=20_000)
    attachment_id: uuid.UUID | None = None


class HistoryQuery(BaseModel):
    before_seq: Annotated[int | None, Field(ge=1)] = None
    after_seq: Annotated[int | None, Field(ge=0)] = None
    limit: Annotated[int, Field(ge=1, le=500)] = 50


class ConversationReportWrite(BaseModel):
    # A code from GET /reports/categories.
    reason: Annotated[str, StringConstraints(strip_whitespace=True, max_length=32)]
    details: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] | None = None
    block: bool = False


class ConversationReportRead(BaseModel):
    id: uuid.UUID
    reason: str
    status: str
    created_at: datetime
