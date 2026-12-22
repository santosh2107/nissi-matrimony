"""Retention: delete what the platform no longer needs to keep. Run once a day:

    python -m app.modules.moderation.retention

- Identity documents, VERIFICATION_DOCUMENT_RETENTION_DAYS after staff decided.
- Closed accounts, ACCOUNT_ERASURE_AFTER_DAYS after the member asked: their files
  (photos, chat attachments, documents) and every row that belongs to the account.
  The deletion request, moderation actions and audit entries stay, keeping only ids.

Running it twice does no harm.
"""

import logging
import sys
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.storage import MediaStorage, delete_quietly, get_media_storage
from app.db.base import utc_now
from app.db.session import SessionLocal
from app.modules.chat import attachments
from app.modules.chat.models import AttachmentKind, MessageAttachment
from app.modules.moderation import audit
from app.modules.moderation.audit import AuditAction
from app.modules.profiles import media
from app.modules.profiles.repository import ProfileRepository
from app.modules.users.models import DeletionStatus, User, UserStatus
from app.modules.users.repository import DeletionRequestRepository, UserRepository
from app.modules.verification import documents
from app.modules.verification.repository import VerificationDocumentRepository
from app.modules.verification.service import VerificationService

logger = logging.getLogger(__name__)


def _stored_files(db: Session, user: User) -> list[str]:
    keys: list[str] = []
    profile = ProfileRepository(db).get_by_user(user.id)
    if profile is not None:
        for photo in profile.photos:
            keys += media.all_storage_keys(photo)
    for attachment in db.scalars(
        select(MessageAttachment).where(MessageAttachment.uploader_user_id == user.id)
    ):
        keys.append(attachments.storage_key(attachment, attachments.Variant.FULL))
        if attachment.kind == AttachmentKind.IMAGE:
            keys.append(attachments.storage_key(attachment, attachments.Variant.THUMBNAIL))
    keys += [documents.storage_key(d) for d in VerificationDocumentRepository(db).for_user(user.id)]
    return keys


def erase_due_accounts(db: Session, storage: MediaStorage, now: datetime | None = None) -> int:
    """Erase closed accounts whose waiting period is over. Returns how many."""
    now = now or utc_now()
    requests = DeletionRequestRepository(db)
    users = UserRepository(db)
    erased = 0
    for request in requests.due(now):
        user = users.get(request.user_id)
        if user is not None and user.status != UserStatus.DELETION_REQUESTED:
            logger.warning("Deletion request %s is for an account that is not closed", request.id)
            continue
        keys = _stored_files(db, user) if user is not None else []
        if user is not None:
            users.erase(user.id)
        request.status = DeletionStatus.ERASED
        request.erased_at = now
        audit.record(db, None, AuditAction.ACCOUNT_ERASED, "user", request.user_id)
        db.commit()
        # After the commit: a failed file delete leaves an orphan, never a broken row.
        delete_quietly(storage, keys)
        erased += 1
    return erased


def run() -> tuple[int, int]:
    storage = get_media_storage()
    with SessionLocal() as db:
        purged = VerificationService(db).purge_decided_documents(storage)
        erased = erase_due_accounts(db, storage)
    return purged, erased


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    purged, erased = run()
    logger.info("Cleared documents of %d requests; erased %d accounts", purged, erased)
    sys.exit(0)
