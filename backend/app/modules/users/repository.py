from sqlalchemy import Select, select

from app.db.repository import BaseRepository
from app.modules.users.models import User, UserStatus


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
