from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, Response
from redis import Redis
from sqlalchemy.orm import Session

from app.cache.redis import get_sync_redis
from app.core.config import get_settings
from app.core.exceptions import UnauthorizedException
from app.core.responses import ApiResponse, success_response
from app.db.session import get_db
from app.modules.auth.dependencies import Client, CurrentAuth
from app.modules.auth.models import SessionChannel
from app.modules.auth.providers import GoogleVerifier, deliver, get_google_verifier
from app.modules.auth.schemas import (
    AccessTokenRead,
    ForgotPasswordRequest,
    GoogleLoginRequest,
    LoginRequest,
    LogoutRequest,
    OtpChallengeRead,
    RefreshRequest,
    RegisterRequest,
    ResendOtpRequest,
    ResetPasswordRequest,
    SendOtpRequest,
    TokenPairRead,
    VerifyOtpRequest,
)
from app.modules.auth.service import AuthService

STAFF_COOKIE = "nissi_staff_refresh"

router = APIRouter()


def get_auth_service(
    background: BackgroundTasks,
    client: Client,
    db: Annotated[Session, Depends(get_db)],
    redis: Annotated[Redis, Depends(get_sync_redis)],
) -> AuthService:
    def notify(recipient: str, subject: str, body: str) -> None:
        background.add_task(deliver, recipient, subject, body)

    return AuthService(db=db, redis=redis, client=client, notify=notify)


Service = Annotated[AuthService, Depends(get_auth_service)]


@router.post("/register", response_model=ApiResponse[OtpChallengeRead])
def register(request: RegisterRequest, service: Service) -> dict:
    """Start registration by phone or email. Finish with `/verify-otp`."""
    return success_response(service.register(request))


@router.post("/send-otp", response_model=ApiResponse[OtpChallengeRead])
def send_otp(request: SendOtpRequest, service: Service) -> dict:
    """Send a sign-in code. The response is the same for unknown accounts."""
    return success_response(service.send_login_otp(request.identifier))


@router.post("/resend-otp", response_model=ApiResponse[OtpChallengeRead])
def resend_otp(request: ResendOtpRequest, service: Service) -> dict:
    """Replace the code of an open challenge, whatever its purpose."""
    return success_response(service.resend_otp(request.challenge_id))


@router.post("/verify-otp", response_model=ApiResponse[TokenPairRead])
def verify_otp(request: VerifyOtpRequest, service: Service) -> dict:
    """Finish registration or OTP sign-in and open a session."""
    return success_response(service.verify_otp(request.challenge_id, request.code))


@router.post("/login", response_model=ApiResponse[TokenPairRead])
def login(request: LoginRequest, service: Service) -> dict:
    return success_response(
        service.login(request.identifier, request.password, SessionChannel.MEMBER)
    )


@router.post("/google", response_model=ApiResponse[TokenPairRead])
def google_login(
    request: GoogleLoginRequest,
    service: Service,
    verifier: Annotated[GoogleVerifier, Depends(get_google_verifier)],
) -> dict:
    """Sign in with a Google ID token.

    Answers `REGISTRATION_REQUIRED` for a new member; repeat with `registration`.
    """
    return success_response(
        service.google_login(verifier.verify(request.id_token), request.registration)
    )


@router.post("/refresh", response_model=ApiResponse[TokenPairRead])
def refresh(request: RefreshRequest, service: Service) -> dict:
    return success_response(service.refresh(request.refresh_token, SessionChannel.MEMBER))


@router.post("/forgot-password", response_model=ApiResponse[OtpChallengeRead])
def forgot_password(request: ForgotPasswordRequest, service: Service) -> dict:
    return success_response(service.forgot_password(request.identifier))


@router.post("/reset-password", response_model=ApiResponse[None])
def reset_password(request: ResetPasswordRequest, service: Service) -> dict:
    """Set a new password with a reset code. Signs the account out everywhere."""
    service.reset_password(request.challenge_id, request.code, request.new_password)
    return success_response()


@router.post("/logout", response_model=ApiResponse[None])
def logout(
    request: LogoutRequest, auth: CurrentAuth, service: Service, response: Response
) -> dict:
    service.logout(auth.session, request.all_devices)
    response.delete_cookie(STAFF_COOKIE, path=_staff_cookie_path())
    return success_response()


# The admin portal runs in a browser, where script-readable storage is exposed to
# XSS. Its refresh token therefore travels only in an HttpOnly, same-site cookie.


@router.post("/staff/login", response_model=ApiResponse[AccessTokenRead])
def staff_login(request: LoginRequest, service: Service, response: Response) -> dict:
    tokens = service.login(request.identifier, request.password, SessionChannel.STAFF)
    return _staff_response(tokens, response)


@router.post("/staff/refresh", response_model=ApiResponse[AccessTokenRead])
def staff_refresh(
    service: Service,
    response: Response,
    refresh_token: Annotated[str | None, Cookie(alias=STAFF_COOKIE)] = None,
) -> dict:
    if refresh_token is None:
        raise UnauthorizedException("Sign in to continue")
    return _staff_response(service.refresh(refresh_token, SessionChannel.STAFF), response)


def _staff_response(tokens: TokenPairRead, response: Response) -> dict:
    settings = get_settings()
    response.set_cookie(
        STAFF_COOKIE,
        tokens.refresh_token,
        max_age=settings.staff_session_ttl_hours * 3600,
        path=_staff_cookie_path(),
        httponly=True,
        samesite="strict",
        secure=settings.is_deployed,
    )
    return success_response(AccessTokenRead(**tokens.model_dump(exclude={"refresh_token"})))


def _staff_cookie_path() -> str:
    return f"{get_settings().api_v1_prefix}/auth/staff"
