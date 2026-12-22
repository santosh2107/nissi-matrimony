import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import NotFoundException
from app.core.responses import ApiResponse, success_response
from app.core.storage import MediaStorage, get_media_storage
from app.db.session import get_db
from app.modules.auth.dependencies import Client, CurrentUser, require_roles
from app.modules.profiles.visibility import REVIEWER_ROLES
from app.modules.users.models import RoleName
from app.modules.verification import documents
from app.modules.verification.models import DocumentType, VerificationStatus
from app.modules.verification.schemas import (
    IdVerificationRead,
    VerificationMeRead,
    VerificationQueueItem,
    VerificationRejectRequest,
    VerificationReviewRead,
)
from app.modules.verification.service import VerificationService

Db = Annotated[Session, Depends(get_db)]
Storage = Annotated[MediaStorage, Depends(get_media_storage)]

router = APIRouter(dependencies=[Depends(require_roles(RoleName.MEMBER))])
admin_router = APIRouter(dependencies=[Depends(require_roles(*REVIEWER_ROLES))])
# Opened by an <img> or a new tab, which cannot send the staff token: the signed
# link names the staff member, whose account and role are checked again here.
document_router = APIRouter()


def _read_upload(upload: UploadFile | None) -> bytes | None:
    if upload is None:
        return None
    return upload.file.read(get_settings().verification_document_max_bytes + 1)


# --- Member -----------------------------------------------------------------------------


@router.get("/me", response_model=ApiResponse[VerificationMeRead])
def my_verification(user: CurrentUser, db: Db) -> dict:
    """Phone, email and identity verification, with the reason if staff rejected it."""
    return success_response(VerificationService(db).status_for(user))


@router.post("/requests", response_model=ApiResponse[IdVerificationRead], status_code=201)
def submit_verification(
    document_type: Annotated[DocumentType, Form()],
    front: Annotated[UploadFile, File(description="Photo (JPEG, PNG, WebP) or PDF")],
    user: CurrentUser,
    db: Db,
    storage: Storage,
    back: Annotated[UploadFile | None, File()] = None,
) -> dict:
    """Optional. Staff review the document; it is deleted some time after their decision."""
    service = VerificationService(db)
    service.submit(user, document_type, _read_upload(front) or b"", _read_upload(back), storage)
    return success_response(service.status_for(user).id_verification)


# --- Staff ------------------------------------------------------------------------------


@admin_router.get("", response_model=ApiResponse[list[VerificationQueueItem]])
def verification_queue(
    staff: CurrentUser,
    db: Db,
    status: VerificationStatus = VerificationStatus.PENDING,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> dict:
    service = VerificationService(db)
    items, total = service.queue(status, page, page_size)
    return success_response(
        [service.to_queue_item(item, staff) for item in items],
        meta={"page": page, "page_size": page_size, "total": total},
    )


@admin_router.get("/{request_id}", response_model=ApiResponse[VerificationReviewRead])
def verification_request(request_id: uuid.UUID, staff: CurrentUser, db: Db) -> dict:
    """Document links in the response are signed for this staff member and expire soon."""
    service = VerificationService(db)
    return success_response(service.to_review_read(service.get(request_id), staff))


@admin_router.post("/{request_id}/assign", response_model=ApiResponse[VerificationReviewRead])
def assign_verification(request_id: uuid.UUID, staff: CurrentUser, db: Db) -> dict:
    service = VerificationService(db)
    return success_response(service.to_review_read(service.assign(request_id, staff), staff))


@admin_router.post("/{request_id}/approve", response_model=ApiResponse[VerificationReviewRead])
def approve_verification(request_id: uuid.UUID, staff: CurrentUser, client: Client, db: Db) -> dict:
    service = VerificationService(db)
    request = service.approve(request_id, staff, client.ip_address)
    return success_response(service.to_review_read(request, staff))


@admin_router.post("/{request_id}/reject", response_model=ApiResponse[VerificationReviewRead])
def reject_verification(
    request_id: uuid.UUID,
    data: VerificationRejectRequest,
    staff: CurrentUser,
    client: Client,
    db: Db,
) -> dict:
    """The reason is shown to the member, who may submit another document."""
    service = VerificationService(db)
    request = service.reject(request_id, staff, data.reason, client.ip_address)
    return success_response(service.to_review_read(request, staff))


@document_router.get("/documents/{document_id}", include_in_schema=False)
def verification_document(
    document_id: uuid.UUID,
    viewer: uuid.UUID,
    expires: int,
    signature: Annotated[str, Query(max_length=64)],
    client: Client,
    db: Db,
    storage: Storage,
) -> Response:
    if not documents.check_signature(document_id, viewer, expires, signature):
        raise NotFoundException("File not found")
    document, data = VerificationService(db).document_for(
        document_id, viewer, client.ip_address, storage
    )
    headers = {
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
        "Content-Disposition": "inline",
        "Referrer-Policy": "no-referrer",
    }
    return Response(content=data, media_type=document.content_type, headers=headers)
