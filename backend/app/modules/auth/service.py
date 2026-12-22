import hmac
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta

from redis import Redis
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import (
    AppException,
    ConflictException,
    ForbiddenException,
    RateLimitException,
    ServiceUnavailableException,
    UnauthorizedException,
)
from app.core.rate_limit import enforce_rate_limit
from app.db.base import utc_now
from app.modules.auth import security
from app.modules.auth.dependencies import ClientInfo
from app.modules.auth.models import (
    LoginAttempt,
    OtpPurpose,
    OtpVerification,
    RefreshToken,
    SessionChannel,
    UserConsent,
    UserSession,
)
from app.modules.auth.providers import GoogleIdentity
from app.modules.auth.repository import LoginAttemptRepository, OtpRepository, SessionRepository
from app.modules.auth.schemas import (
    OtpChallengeRead,
    RegisterRequest,
    RegistrationDetails,
    TokenPairRead,
)
from app.modules.users.models import STAFF_ROLES, RoleName, User, UserRole, UserStatus
from app.modules.users.repository import UserRepository
from app.modules.users.schemas import UserRead

# Queues a message for delivery after the response, so response time does not
# reveal whether anything was sent.
Notify = Callable[[str, str, str], None]


class InvalidOtpException(AppException):
    status_code = 400
    code = "INVALID_OTP"

    def __init__(self) -> None:
        super().__init__("The code is incorrect or has expired")


class RegistrationRequiredException(AppException):
    status_code = 409
    code = "REGISTRATION_REQUIRED"

    def __init__(self) -> None:
        super().__init__("Complete your registration to continue")


@dataclass(frozen=True)
class AuthService:
    db: Session
    redis: Redis
    client: ClientInfo
    notify: Notify

    # --- One-time codes ---------------------------------------------------

    def register(self, request: RegisterRequest) -> OtpChallengeRead:
        """Send a code. The account is created only when the code is verified."""
        exists = UserRepository(self.db).get_by_identifier(request.identifier) is not None
        # Hash even when unused: skipping it would reveal an existing account by timing.
        password_hash = security.hash_password(request.password) if request.password else None
        registration = {
            **request.model_dump(mode="json", include=set(RegistrationDetails.model_fields)),
            "password_hash": password_hash,
        }
        challenge = self._create_challenge(
            OtpPurpose.REGISTER,
            request.identifier,
            deliverable=not exists,
            registration=None if exists else registration,
        )
        if exists:
            self.notify(
                request.identifier,
                "You already have an account",
                "Someone tried to register with these contact details, but you already "
                "have a Nissi Matrimony account. Sign in instead.",
            )
        return challenge

    def send_login_otp(self, identifier: str) -> OtpChallengeRead:
        user = UserRepository(self.db).get_by_identifier(identifier)
        # Staff must use their password; an OTP would bypass it.
        is_member = user is not None and RoleName.MEMBER in user.roles
        return self._create_challenge(OtpPurpose.LOGIN, identifier, deliverable=is_member)

    def forgot_password(self, identifier: str) -> OtpChallengeRead:
        exists = UserRepository(self.db).get_by_identifier(identifier) is not None
        return self._create_challenge(OtpPurpose.RESET_PASSWORD, identifier, deliverable=exists)

    def resend_otp(self, challenge_id: uuid.UUID) -> OtpChallengeRead:
        settings = get_settings()
        challenge = OtpRepository(self.db).get_for_update(challenge_id)
        if challenge is None or challenge.consumed_at is not None:
            raise InvalidOtpException()

        now = utc_now()
        available_at = challenge.last_sent_at + timedelta(
            seconds=settings.otp_resend_cooldown_seconds
        )
        if now < available_at:
            raise RateLimitException(retry_after=int((available_at - now).total_seconds()) + 1)
        if challenge.send_count >= settings.otp_max_sends:
            raise RateLimitException(retry_after=settings.otp_ttl_seconds)
        self._limit_sends(challenge.identifier)

        code = security.generate_otp()
        challenge.code_hash = self._hash_code(challenge.id, code)
        challenge.attempts = 0
        challenge.send_count += 1
        challenge.last_sent_at = now
        challenge.expires_at = now + timedelta(seconds=settings.otp_ttl_seconds)
        self.db.commit()
        self._send_code(challenge, code)
        return self._describe(challenge)

    def verify_otp(self, challenge_id: uuid.UUID, code: str) -> TokenPairRead:
        """Complete a registration or an OTP sign-in."""
        challenge = self._consume_challenge(
            challenge_id, code, {OtpPurpose.REGISTER, OtpPurpose.LOGIN}
        )
        users = UserRepository(self.db)
        user = users.get_by_identifier(challenge.identifier)

        if challenge.purpose == OtpPurpose.REGISTER:
            registration = challenge.registration or {}
            challenge.registration = None
            if user is not None:
                self.db.commit()
                raise ConflictException("An account already exists. Sign in instead")
            user = self._create_member(
                challenge.identifier,
                RegistrationDetails.model_validate(registration),
                password_hash=registration.get("password_hash"),
            )
        if user is None:
            raise InvalidOtpException()
        return self._sign_in(user, SessionChannel.MEMBER)

    def reset_password(self, challenge_id: uuid.UUID, code: str, new_password: str) -> None:
        challenge = self._consume_challenge(challenge_id, code, {OtpPurpose.RESET_PASSWORD})
        user = UserRepository(self.db).get_by_identifier(challenge.identifier)
        if user is None:
            raise InvalidOtpException()
        user.password_hash = security.hash_password(new_password)
        # Whoever knew the old password loses access.
        SessionRepository(self.db).revoke_all(user.id)
        self.db.commit()

    def _create_challenge(
        self,
        purpose: OtpPurpose,
        identifier: str,
        *,
        deliverable: bool,
        registration: dict | None = None,
    ) -> OtpChallengeRead:
        settings = get_settings()
        if "@" not in identifier and settings.sms_provider == "disabled":
            raise ServiceUnavailableException("Phone sign-in is not available. Use your email")
        enforce_rate_limit(
            self.redis,
            f"otp-cooldown:{purpose}:{security.keyed_hash('limit', identifier)}",
            limit=1,
            window_seconds=settings.otp_resend_cooldown_seconds,
        )
        self._limit_sends(identifier)

        code = security.generate_otp()
        challenge_id = uuid.uuid4()
        challenges = OtpRepository(self.db)
        challenges.purge_expired_before(utc_now() - timedelta(days=1))
        challenge = challenges.add(
            OtpVerification(
                id=challenge_id,
                purpose=purpose,
                identifier=identifier,
                deliverable=deliverable,
                code_hash=self._hash_code(challenge_id, code),
                registration=registration,
                expires_at=utc_now() + timedelta(seconds=settings.otp_ttl_seconds),
            )
        )
        self.db.commit()
        self._send_code(challenge, code)
        return self._describe(challenge)

    def _consume_challenge(
        self, challenge_id: uuid.UUID, code: str, purposes: set[OtpPurpose]
    ) -> OtpVerification:
        """Check a code and mark it used, or count the failure and raise.

        The caller commits, so a code is spent only together with its effect.
        """
        settings = get_settings()
        self._limit_ip("otp-verify", settings.otp_verifications_per_ip_per_hour)
        challenge = OtpRepository(self.db).get_for_update(challenge_id)
        if (
            challenge is None
            or challenge.purpose not in purposes
            or challenge.consumed_at is not None
            or challenge.expires_at <= utc_now()
            or challenge.attempts >= settings.otp_max_attempts
        ):
            raise InvalidOtpException()

        matches = hmac.compare_digest(challenge.code_hash, self._hash_code(challenge.id, code))
        if not matches or not challenge.deliverable:
            challenge.attempts += 1
            self.db.commit()
            raise InvalidOtpException()
        challenge.consumed_at = utc_now()
        return challenge

    def _send_code(self, challenge: OtpVerification, code: str) -> None:
        if not challenge.deliverable:
            return
        minutes = get_settings().otp_ttl_seconds // 60
        self.notify(
            challenge.identifier,
            "Your Nissi Matrimony code",
            f"{code} is your Nissi Matrimony code. It is valid for {minutes} minutes. "
            "Do not share it with anyone.",
        )

    def _limit_sends(self, identifier: str) -> None:
        settings = get_settings()
        self._limit_ip("otp-send", settings.otp_sends_per_ip_per_hour)
        enforce_rate_limit(
            self.redis,
            f"otp-send:{security.keyed_hash('limit', identifier)}",
            limit=settings.otp_sends_per_identifier_per_hour,
            window_seconds=3600,
        )

    def _limit_ip(self, action: str, limit: int) -> None:
        enforce_rate_limit(
            self.redis, f"{action}-ip:{self.client.ip_address}", limit=limit, window_seconds=3600
        )

    @staticmethod
    def _hash_code(challenge_id: uuid.UUID, code: str) -> str:
        return security.keyed_hash(f"otp:{challenge_id}", code)

    @staticmethod
    def _describe(challenge: OtpVerification) -> OtpChallengeRead:
        settings = get_settings()
        return OtpChallengeRead(
            challenge_id=challenge.id,
            purpose=OtpPurpose(challenge.purpose),
            expires_in=settings.otp_ttl_seconds,
            resend_in=settings.otp_resend_cooldown_seconds,
        )

    # --- Password and Google sign-in ----------------------------------------

    def login(self, identifier: str, password: str, channel: SessionChannel) -> TokenPairRead:
        settings = get_settings()
        attempts = LoginAttemptRepository(self.db)
        identifier_hash = security.keyed_hash("login", identifier)
        since = utc_now() - timedelta(seconds=settings.login_lockout_seconds)
        # The tighter limit is per address, so an attacker elsewhere cannot easily
        # lock the real owner out; the wider one stops distributed guessing.
        if (
            attempts.count_failures(identifier_hash, since, self.client.ip_address)
            >= settings.login_max_failures
            or attempts.count_failures(identifier_hash, since)
            >= settings.login_max_failures_all_addresses
        ):
            raise RateLimitException(retry_after=settings.login_lockout_seconds)

        user = UserRepository(self.db).get_by_identifier(identifier)
        password_ok = security.verify_password(password, user.password_hash if user else None)
        succeeded = user is not None and password_ok and self._may_use(user, channel)
        attempts.add(
            LoginAttempt(
                identifier_hash=identifier_hash,
                ip_address=self.client.ip_address,
                succeeded=succeeded,
            )
        )
        if user is None or not succeeded:
            self.db.commit()
            raise UnauthorizedException("Incorrect sign-in details")
        if security.password_needs_rehash(user.password_hash):
            user.password_hash = security.hash_password(password)
        return self._sign_in(user, channel)

    def google_login(
        self, identity: GoogleIdentity, registration: RegistrationDetails | None
    ) -> TokenPairRead:
        users = UserRepository(self.db)
        user = users.get_by_google_subject(identity.subject)
        if user is None:
            # Both sides have proven the same address: we by OTP, Google by its claim.
            user = users.get_by_identifier(identity.email)
        if user is None:
            if registration is None:
                raise RegistrationRequiredException()
            user = self._create_member(identity.email, registration, password_hash=None)
        elif not self._may_use(user, SessionChannel.MEMBER):
            raise UnauthorizedException("Google sign-in failed")
        if user.google_subject not in (None, identity.subject):
            raise ConflictException("This account is linked to a different Google account")
        user.google_subject = identity.subject
        return self._sign_in(user, SessionChannel.MEMBER)

    # --- Sessions -----------------------------------------------------------

    def refresh(self, refresh_token: str, channel: SessionChannel) -> TokenPairRead:
        """Exchange a refresh token for a new pair.

        Presenting a token again later means it leaked, so the whole session is
        revoked. A short grace period covers a client that lost the response or
        refreshed twice at once.
        """
        settings = get_settings()
        sessions = SessionRepository(self.db)
        token = sessions.get_refresh_token_for_update(security.hash_refresh_token(refresh_token))
        ended = UnauthorizedException("Your session has ended. Sign in again")
        if token is None:
            raise ended

        now = utc_now()
        session = sessions.get(token.session_id)
        user = UserRepository(self.db).get(session.user_id)
        if (
            session.channel != channel
            or session.revoked_at is not None
            or session.expires_at <= now
            or user.status != UserStatus.ACTIVE
        ):
            raise ended
        if token.used_at is None:
            token.used_at = now
        elif now - token.used_at > timedelta(seconds=settings.refresh_reuse_grace_seconds):
            session.revoked_at = now
            self.db.commit()
            raise ended

        if channel == SessionChannel.MEMBER:  # Staff sessions have a fixed length.
            session.expires_at = now + timedelta(days=settings.refresh_token_ttl_days)
        return self._issue_tokens(user, session)

    def logout(self, session: UserSession, all_devices: bool) -> None:
        if all_devices:
            SessionRepository(self.db).revoke_all(session.user_id)
        else:
            session.revoked_at = utc_now()
        self.db.commit()

    def _sign_in(self, user: User, channel: SessionChannel) -> TokenPairRead:
        """Open a session for a user whose identity has been proven."""
        settings = get_settings()
        if user.status == UserStatus.SUSPENDED:
            self.db.commit()
            raise ForbiddenException("This account is suspended", code="ACCOUNT_SUSPENDED")

        lifetime = (
            timedelta(hours=settings.staff_session_ttl_hours)
            if channel == SessionChannel.STAFF
            else timedelta(days=settings.refresh_token_ttl_days)
        )
        session = SessionRepository(self.db).add(
            UserSession(
                user_id=user.id,
                channel=channel,
                ip_address=self.client.ip_address,
                user_agent=self.client.user_agent,
                expires_at=utc_now() + lifetime,
            )
        )
        return self._issue_tokens(user, session)

    def _issue_tokens(self, user: User, session: UserSession) -> TokenPairRead:
        now = utc_now()
        interval = timedelta(minutes=get_settings().last_active_interval_minutes)
        if user.last_active_at is None or now - user.last_active_at >= interval:
            user.last_active_at = now
        refresh_token = security.generate_refresh_token()
        self.db.add(
            RefreshToken(
                session_id=session.id, token_hash=security.hash_refresh_token(refresh_token)
            )
        )
        self.db.commit()
        return TokenPairRead(
            access_token=security.create_access_token(user.id, session.id),
            expires_in=get_settings().access_token_ttl_seconds,
            refresh_token=refresh_token,
            user=UserRead.model_validate(user),
        )

    def _create_member(
        self, identifier: str, details: RegistrationDetails, password_hash: str | None
    ) -> User:
        settings = get_settings()
        is_email = "@" in identifier
        user = User(
            email=identifier if is_email else None,
            phone=None if is_email else identifier,
            password_hash=password_hash,
            date_of_birth=details.date_of_birth,
            gender=details.gender,
            profile_created_by=details.profile_created_by,
            role_links=[UserRole(role_name=RoleName.MEMBER)],
        )
        try:
            UserRepository(self.db).add(user)
        except IntegrityError as exc:  # Two verified registrations at the same moment.
            self.db.rollback()
            raise ConflictException("An account already exists. Sign in instead") from exc
        self.db.add_all(
            UserConsent(
                user_id=user.id,
                document=document,
                version=version,
                ip_address=self.client.ip_address,
            )
            for document, version in (
                ("terms", settings.terms_version),
                ("privacy", settings.privacy_version),
            )
        )
        return user

    @staticmethod
    def _may_use(user: User, channel: SessionChannel) -> bool:
        if channel == SessionChannel.STAFF:
            return not user.roles.isdisjoint(STAFF_ROLES)
        return RoleName.MEMBER in user.roles
