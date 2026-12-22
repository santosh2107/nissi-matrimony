import uuid
from datetime import datetime

from sqlalchemy import Select, delete, func, select

from app.db.repository import BaseRepository
from app.modules.users.models import (
    AccountDeletionRequest,
    DeletionStatus,
    User,
    UserStatus,
)


class UserRepository(BaseRepository[User]):
    """Sign-in lookups never return a deleted account: deletion is final."""

    model = User

    def get_by_identifier(self, identifier: str) -> User | None:
        """Look up by a normalized email address or E.164 phone number."""
        column = User.email if "@" in identifier else User.phone
        return self.db.scalar(self._not_deleted().where(column == identifier))

    def get_by_google_subject(self, subject: str) -> User | None:
        return self.db.scalar(self._not_deleted().where(User.google_subject == subject))

    @staticmethod
    def _not_deleted() -> Select[tuple[User]]:
        return select(User).where(User.status != UserStatus.DELETION_REQUESTED)

    def erase(self, user_id: uuid.UUID) -> None:
        """Delete the account row; the database removes everything that belongs to it."""
        self.db.execute(delete(User).where(User.id == user_id))
        self.db.flush()


class DeletionRequestRepository(BaseRepository[AccountDeletionRequest]):
    model = AccountDeletionRequest

    def due(self, now: datetime) -> list[AccountDeletionRequest]:
        return list(
            self.db.scalars(
                select(AccountDeletionRequest)
                .where(
                    AccountDeletionRequest.status == DeletionStatus.PENDING,
                    AccountDeletionRequest.erase_after <= now,
                )
                .order_by(AccountDeletionRequest.erase_after)
                .with_for_update(skip_locked=True)
            )
        )

    def listed(
        self, status: DeletionStatus, offset: int, limit: int
    ) -> tuple[list[AccountDeletionRequest], int]:
        condition = AccountDeletionRequest.status == status
        total = self.db.scalar(
            select(func.count()).select_from(AccountDeletionRequest).where(condition)
        )
        items = self.db.scalars(
            select(AccountDeletionRequest)
            .where(condition)
            .order_by(AccountDeletionRequest.requested_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(items), total
