from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.base import utc_now
from app.modules.auth.repository import SessionRepository
from app.modules.users.models import AccountDeletionRequest, User, UserStatus
from app.modules.users.repository import DeletionRequestRepository
from app.modules.users.schemas import DeletionRequestRead


class UserService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def request_deletion(self, user: User) -> DeletionRequestRead:
        """Close the account for good and sign it out everywhere.

        The same contact details can register a new, separate account. The data is
        erased ACCOUNT_ERASURE_AFTER_DAYS later by the retention job
        (app.modules.moderation.retention).
        """
        now = utc_now()
        user.status = UserStatus.DELETION_REQUESTED
        user.deletion_requested_at = now
        SessionRepository(self.db).revoke_all(user.id)
        request = DeletionRequestRepository(self.db).add(
            AccountDeletionRequest(
                user_id=user.id,
                requested_at=now,
                erase_after=now + timedelta(days=get_settings().account_erasure_after_days),
            )
        )
        self.db.commit()
        return DeletionRequestRead(
            status=UserStatus.DELETION_REQUESTED,
            deletion_requested_at=now,
            erase_after=request.erase_after,
        )
