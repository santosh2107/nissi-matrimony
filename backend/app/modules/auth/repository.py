import uuid
from datetime import datetime

from sqlalchemy import delete, func, select, update

from app.db.base import utc_now
from app.db.repository import BaseRepository
from app.modules.auth.models import LoginAttempt, OtpVerification, RefreshToken, UserSession


class OtpRepository(BaseRepository[OtpVerification]):
    model = OtpVerification

    def get_for_update(self, challenge_id: uuid.UUID) -> OtpVerification | None:
        """Lock the row, so parallel guesses cannot exceed the attempt limit."""
        return self.db.get(
            OtpVerification, challenge_id, with_for_update=True, populate_existing=True
        )

    def purge_expired_before(self, cutoff: datetime) -> None:
        """Old challenges hold contact and registration details; do not keep them."""
        self.db.execute(delete(OtpVerification).where(OtpVerification.expires_at < cutoff))


class SessionRepository(BaseRepository[UserSession]):
    model = UserSession

    def get_refresh_token_for_update(self, token_hash: str) -> RefreshToken | None:
        return self.db.scalar(
            select(RefreshToken)
            .where(RefreshToken.token_hash == token_hash)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

    def revoke_all(self, user_id: uuid.UUID) -> None:
        self.db.execute(
            update(UserSession)
            .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
            .values(revoked_at=utc_now())
        )


class LoginAttemptRepository(BaseRepository[LoginAttempt]):
    model = LoginAttempt

    def count_failures(
        self, identifier_hash: str, since: datetime, ip_address: str | None = None
    ) -> int:
        """Failures since `since` or the last success, whichever is later."""
        in_scope = [LoginAttempt.identifier_hash == identifier_hash]
        if ip_address is not None:
            in_scope.append(LoginAttempt.ip_address == ip_address)
        last_success = self.db.scalar(
            select(func.max(LoginAttempt.created_at)).where(*in_scope, LoginAttempt.succeeded)
        )
        return self.db.scalar(
            select(func.count())
            .select_from(LoginAttempt)
            .where(
                *in_scope,
                LoginAttempt.succeeded.is_(False),
                LoginAttempt.created_at > max(since, last_success or since),
            )
        )
