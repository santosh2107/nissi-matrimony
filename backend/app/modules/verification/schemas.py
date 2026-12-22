import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, StringConstraints

from app.modules.verification.models import DocumentSide, DocumentType, VerificationStatus

Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=500)]


# --- Member -----------------------------------------------------------------------------


class IdVerificationRead(BaseModel):
    """The member's latest identity request. Never includes the documents."""

    id: uuid.UUID
    document_type: DocumentType
    status: VerificationStatus
    rejection_reason: str | None
    submitted_at: datetime
    reviewed_at: datetime | None


class VerificationMeRead(BaseModel):
    phone_verified: bool
    email_verified: bool
    id_verified: bool
    id_verification: IdVerificationRead | None
    # False while a request waits for staff, or once the member is verified.
    can_submit: bool
    document_types: list[DocumentType]


# --- Staff ------------------------------------------------------------------------------


class VerificationMember(BaseModel):
    user_id: uuid.UUID
    profile_id: str | None
    full_name: str | None
    phone_verified: bool
    email_verified: bool
    status: str


class VerificationQueueItem(BaseModel):
    id: uuid.UUID
    document_type: DocumentType
    status: VerificationStatus
    submitted_at: datetime
    member: VerificationMember
    assigned_to_me: bool
    assigned: bool


class DocumentLink(BaseModel):
    id: uuid.UUID
    side: DocumentSide
    content_type: str
    # Signed for the staff member who asked; stops working after a short time.
    url: str


class PastRequest(BaseModel):
    id: uuid.UUID
    document_type: DocumentType
    status: VerificationStatus
    rejection_reason: str | None
    submitted_at: datetime


class VerificationReviewRead(VerificationQueueItem):
    rejection_reason: str | None
    reviewed_at: datetime | None
    documents: list[DocumentLink]
    documents_purged_at: datetime | None
    previous_requests: list[PastRequest]


class VerificationRejectRequest(BaseModel):
    # Shown to the member, who can submit again.
    reason: Reason
