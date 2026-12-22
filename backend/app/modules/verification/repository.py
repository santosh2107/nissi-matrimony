import uuid
from datetime import datetime

from sqlalchemy import func, select

from app.db.repository import BaseRepository
from app.modules.verification.models import (
    VerificationDocument,
    VerificationRequest,
    VerificationStatus,
)


class VerificationRequestRepository(BaseRepository[VerificationRequest]):
    model = VerificationRequest

    def get_for_update(self, request_id: uuid.UUID) -> VerificationRequest | None:
        return self.db.scalar(
            select(VerificationRequest)
            .where(VerificationRequest.id == request_id)
            .with_for_update()
        )

    def latest_for(self, user_id: uuid.UUID) -> VerificationRequest | None:
        return self.db.scalar(
            select(VerificationRequest)
            .where(VerificationRequest.user_id == user_id)
            .order_by(VerificationRequest.created_at.desc())
            .limit(1)
        )

    def for_user(self, user_id: uuid.UUID) -> list[VerificationRequest]:
        return list(
            self.db.scalars(
                select(VerificationRequest)
                .where(VerificationRequest.user_id == user_id)
                .order_by(VerificationRequest.created_at.desc())
            )
        )

    def submitted_since(self, user_id: uuid.UUID, since: datetime) -> int:
        return self.db.scalar(
            select(func.count())
            .select_from(VerificationRequest)
            .where(VerificationRequest.user_id == user_id, VerificationRequest.created_at >= since)
        )

    def queue(
        self, status: VerificationStatus, offset: int, limit: int
    ) -> tuple[list[VerificationRequest], int]:
        condition = VerificationRequest.status == status
        total = self.db.scalar(
            select(func.count()).select_from(VerificationRequest).where(condition)
        )
        # Waiting requests oldest first; decided ones newest first.
        order = (
            VerificationRequest.created_at.asc()
            if status == VerificationStatus.PENDING
            else VerificationRequest.reviewed_at.desc()
        )
        items = self.db.scalars(
            select(VerificationRequest)
            .where(condition)
            .order_by(order, VerificationRequest.id)
            .offset(offset)
            .limit(limit)
        )
        return list(items), total

    def documents_due_for_purge(self, decided_before: datetime) -> list[VerificationRequest]:
        return list(
            self.db.scalars(
                select(VerificationRequest).where(
                    VerificationRequest.status != VerificationStatus.PENDING,
                    VerificationRequest.reviewed_at < decided_before,
                    VerificationRequest.documents_purged_at.is_(None),
                )
            )
        )


class VerificationDocumentRepository(BaseRepository[VerificationDocument]):
    model = VerificationDocument

    def for_user(self, user_id: uuid.UUID) -> list[VerificationDocument]:
        return list(
            self.db.scalars(
                select(VerificationDocument)
                .join(VerificationRequest)
                .where(VerificationRequest.user_id == user_id)
            )
        )
