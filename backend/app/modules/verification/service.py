"""Identity verification: member submissions, staff review and document retention.

Only this module reads documents, and only for verification staff. Member-facing
responses carry the status and the reason for a rejection, never the files.
"""

import logging
import uuid
from datetime import datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import events
from app.core.config import get_settings
from app.core.events import Event, EventName
from app.core.exceptions import ConflictException, ForbiddenException, NotFoundException
from app.core.storage import MediaStorage, delete_quietly
from app.db.base import utc_now
from app.modules.moderation import audit
from app.modules.moderation.audit import AuditAction
from app.modules.profiles.repository import ProfileRepository
from app.modules.profiles.service import public_profile_id
from app.modules.profiles.visibility import REVIEWER_ROLES
from app.modules.users.models import User, UserStatus
from app.modules.verification import documents
from app.modules.verification.models import (
    DocumentSide,
    DocumentType,
    VerificationDocument,
    VerificationRequest,
    VerificationStatus,
)
from app.modules.verification.repository import (
    VerificationDocumentRepository,
    VerificationRequestRepository,
)
from app.modules.verification.schemas import (
    DocumentLink,
    IdVerificationRead,
    PastRequest,
    VerificationMember,
    VerificationMeRead,
    VerificationQueueItem,
    VerificationReviewRead,
)

logger = logging.getLogger(__name__)

DAY = timedelta(days=1)


class VerificationService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.requests = VerificationRequestRepository(db)

    # --- Member -------------------------------------------------------------------------

    def status_for(self, user: User) -> VerificationMeRead:
        latest = self.requests.latest_for(user.id)
        return VerificationMeRead(
            phone_verified=user.phone is not None,
            email_verified=user.email is not None,
            id_verified=user.id_verified_at is not None,
            id_verification=(
                IdVerificationRead(
                    id=latest.id,
                    document_type=DocumentType(latest.document_type),
                    status=VerificationStatus(latest.status),
                    rejection_reason=latest.rejection_reason,
                    submitted_at=latest.created_at,
                    reviewed_at=latest.reviewed_at,
                )
                if latest is not None
                else None
            ),
            can_submit=self._can_submit(user, latest),
            document_types=list(DocumentType),
        )

    @staticmethod
    def _can_submit(user: User, latest: VerificationRequest | None) -> bool:
        if user.id_verified_at is not None:
            return False
        return latest is None or latest.status != VerificationStatus.PENDING

    def submit(
        self,
        user: User,
        document_type: DocumentType,
        front: bytes,
        back: bytes | None,
        storage: MediaStorage,
    ) -> VerificationRequest:
        if user.id_verified_at is not None:
            raise ConflictException("Your identity is already verified")
        if not self._can_submit(user, self.requests.latest_for(user.id)):
            raise ConflictException("Your document is already waiting for review")
        limit = get_settings().verification_submissions_per_day
        if self.requests.submitted_since(user.id, utc_now() - DAY) >= limit:
            raise ForbiddenException(
                "You have submitted documents several times today. Please try again tomorrow",
                code="VERIFICATION_LIMIT_REACHED",
            )
        files = {DocumentSide.FRONT: documents.prepare(front)}
        if back:
            files[DocumentSide.BACK] = documents.prepare(back)

        request = VerificationRequest(user_id=user.id, document_type=document_type)
        saved: list[str] = []
        try:
            self.requests.add(request)
            for side, prepared in files.items():
                document = VerificationDocument(
                    request_id=request.id,
                    side=side,
                    content_type=prepared.content_type,
                    size_bytes=len(prepared.data),
                )
                VerificationDocumentRepository(self.db).add(document)
                key = documents.storage_key(document)
                storage.save(key, documents.encrypt(prepared.data))
                saved.append(key)
            self.db.commit()
        except IntegrityError as error:
            self.db.rollback()
            delete_quietly(storage, saved)
            raise ConflictException("Your document is already waiting for review") from error
        except Exception:
            self.db.rollback()
            delete_quietly(storage, saved)
            raise
        self.db.refresh(request)
        return request

    # --- Staff --------------------------------------------------------------------------

    def queue(
        self, status: VerificationStatus, page: int, page_size: int
    ) -> tuple[list[VerificationRequest], int]:
        return self.requests.queue(status, (page - 1) * page_size, page_size)

    def get(self, request_id: uuid.UUID) -> VerificationRequest:
        request = self.requests.get(request_id)
        if request is None:
            raise NotFoundException("Verification request not found")
        return request

    def _pending_for_update(self, request_id: uuid.UUID) -> VerificationRequest:
        request = self.requests.get_for_update(request_id)
        if request is None:
            raise NotFoundException("Verification request not found")
        if request.status != VerificationStatus.PENDING:
            raise ConflictException("This request has already been decided")
        return request

    def assign(self, request_id: uuid.UUID, staff: User) -> VerificationRequest:
        request = self._pending_for_update(request_id)
        request.assigned_to_user_id = staff.id
        audit.record(
            self.db, staff.id, AuditAction.VERIFICATION_ASSIGNED, "verification", request.id
        )
        self.db.commit()
        return request

    def approve(self, request_id: uuid.UUID, staff: User, ip: str | None) -> VerificationRequest:
        request = self._pending_for_update(request_id)
        self._decide(request, staff, VerificationStatus.APPROVED, None)
        member = self.db.get(User, request.user_id)
        if member is not None:
            member.id_verified_at = request.reviewed_at
        audit.record(
            self.db,
            staff.id,
            AuditAction.VERIFICATION_APPROVED,
            "verification",
            request.id,
            {"member": str(request.user_id)},
            ip,
        )
        self.db.commit()
        events.publish(
            Event(
                EventName.VERIFICATION_APPROVED,
                staff.id,
                request.user_id,
                {"request_id": request.id},
            )
        )
        return request

    def reject(
        self, request_id: uuid.UUID, staff: User, reason: str, ip: str | None
    ) -> VerificationRequest:
        request = self._pending_for_update(request_id)
        self._decide(request, staff, VerificationStatus.REJECTED, reason)
        audit.record(
            self.db,
            staff.id,
            AuditAction.VERIFICATION_REJECTED,
            "verification",
            request.id,
            {"member": str(request.user_id), "reason": reason},
            ip,
        )
        self.db.commit()
        events.publish(
            Event(
                EventName.VERIFICATION_REJECTED,
                staff.id,
                request.user_id,
                {"request_id": request.id},
            )
        )
        return request

    @staticmethod
    def _decide(
        request: VerificationRequest, staff: User, status: VerificationStatus, reason: str | None
    ) -> None:
        request.status = status
        request.rejection_reason = reason
        request.reviewed_by_user_id = staff.id
        request.reviewed_at = utc_now()

    def document_for(
        self, document_id: uuid.UUID, viewer_id: uuid.UUID, ip: str | None, storage: MediaStorage
    ) -> tuple[VerificationDocument, bytes]:
        """The decrypted file for a staff member's signed link. Every view is logged."""
        not_found = NotFoundException("File not found")
        viewer = self.db.get(User, viewer_id)
        if (
            viewer is None
            or viewer.status != UserStatus.ACTIVE
            or viewer.roles.isdisjoint(REVIEWER_ROLES)
        ):
            raise not_found
        document = VerificationDocumentRepository(self.db).get(document_id)
        if document is None:
            raise not_found
        stored = storage.read(documents.storage_key(document))
        data = documents.decrypt(stored) if stored is not None else None
        if data is None:
            logger.warning("Verification document %s could not be read", document.id)
            raise not_found
        audit.record(
            self.db,
            viewer.id,
            AuditAction.VERIFICATION_DOCUMENT_VIEWED,
            "verification",
            document.request_id,
            {"document": str(document.id), "side": document.side},
            ip,
        )
        self.db.commit()
        return document, data

    # --- Retention ----------------------------------------------------------------------

    def purge_decided_documents(self, storage: MediaStorage, now: datetime | None = None) -> int:
        """Delete documents VERIFICATION_DOCUMENT_RETENTION_DAYS after the decision.
        Returns how many requests were cleared."""
        now = now or utc_now()
        days = get_settings().verification_document_retention_days
        due = self.requests.documents_due_for_purge(now - timedelta(days=days))
        keys: list[str] = []
        for request in due:
            keys += [documents.storage_key(document) for document in request.documents]
            request.documents.clear()
            request.documents_purged_at = now
            audit.record(
                self.db, None, AuditAction.VERIFICATION_DOCUMENTS_PURGED, "verification", request.id
            )
        self.db.commit()
        delete_quietly(storage, keys)
        return len(due)

    # --- Responses ----------------------------------------------------------------------

    def _member(self, user_id: uuid.UUID) -> VerificationMember:
        user = self.db.get(User, user_id)
        profile = ProfileRepository(self.db).get_by_user(user_id)
        return VerificationMember(
            user_id=user_id,
            profile_id=public_profile_id(profile) if profile else None,
            full_name=profile.full_name if profile else None,
            phone_verified=user is not None and user.phone is not None,
            email_verified=user is not None and user.email is not None,
            status=user.status if user else "erased",
        )

    def to_queue_item(self, request: VerificationRequest, staff: User) -> VerificationQueueItem:
        return VerificationQueueItem(
            id=request.id,
            document_type=DocumentType(request.document_type),
            status=VerificationStatus(request.status),
            submitted_at=request.created_at,
            member=self._member(request.user_id),
            assigned_to_me=request.assigned_to_user_id == staff.id,
            assigned=request.assigned_to_user_id is not None,
        )

    def to_review_read(self, request: VerificationRequest, staff: User) -> VerificationReviewRead:
        item = self.to_queue_item(request, staff)
        return VerificationReviewRead(
            **item.model_dump(),
            rejection_reason=request.rejection_reason,
            reviewed_at=request.reviewed_at,
            documents=[
                DocumentLink(
                    id=document.id,
                    side=DocumentSide(document.side),
                    content_type=document.content_type,
                    url=documents.signed_path(document.id, staff.id),
                )
                for document in request.documents
            ],
            documents_purged_at=request.documents_purged_at,
            previous_requests=[
                PastRequest(
                    id=past.id,
                    document_type=DocumentType(past.document_type),
                    status=VerificationStatus(past.status),
                    rejection_reason=past.rejection_reason,
                    submitted_at=past.created_at,
                )
                for past in self.requests.for_user(request.user_id)
                if past.id != request.id
            ],
        )
