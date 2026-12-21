from sqlalchemy.orm import Session

from app.db.base import utc_now
from app.modules.auth.repository import SessionRepository
from app.modules.users.models import User, UserStatus
from app.modules.users.schemas import DeletionRequestRead


class UserService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def request_deletion(self, user: User) -> DeletionRequestRead:
        """Close the account for good and sign it out everywhere.

        The same contact details can register a new, separate account. Erasing the
        stored data depends on the retention policy (SRS Sprint 8).
        """
        user.status = UserStatus.DELETION_REQUESTED
        user.deletion_requested_at = utc_now()
        SessionRepository(self.db).revoke_all(user.id)
        self.db.commit()
        return DeletionRequestRead(
            status=UserStatus.DELETION_REQUESTED,
            deletion_requested_at=user.deletion_requested_at,
        )
