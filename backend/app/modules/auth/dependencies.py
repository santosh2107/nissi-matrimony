from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenException, UnauthorizedException
from app.db.base import utc_now
from app.db.session import get_db
from app.modules.auth.models import UserSession
from app.modules.auth.security import read_access_token
from app.modules.users.models import RoleName, User, UserStatus

_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthContext:
    user: User
    session: UserSession


def get_auth_context(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    db: Annotated[Session, Depends(get_db)],
) -> AuthContext:
    """Authenticate the request.

    The session and account are read from the database every time, so sign-out,
    suspension and role changes take effect at once, not when the token expires.
    """
    if credentials is None:
        raise UnauthorizedException("Sign in to continue")
    return authenticate_token(db, credentials.credentials)


def authenticate_token(db: Session, token: str) -> AuthContext:
    """Check an access token against its session and account. Also used by the chat
    socket, which checks again before every action."""
    user_id, session_id = read_access_token(token)
    session = db.get(UserSession, session_id)
    if (
        session is None
        or session.user_id != user_id
        or session.revoked_at is not None
        or session.expires_at <= utc_now()
    ):
        raise UnauthorizedException("Your session has ended. Sign in again")

    user = db.get(User, user_id)
    if user is None or user.status != UserStatus.ACTIVE:
        raise UnauthorizedException("Your session has ended. Sign in again")
    return AuthContext(user=user, session=session)


CurrentAuth = Annotated[AuthContext, Depends(get_auth_context)]


def get_current_user(auth: CurrentAuth) -> User:
    return auth.user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*allowed: RoleName) -> Callable[[User], User]:
    """Dependency that admits only users holding at least one of `allowed`."""

    def check(user: CurrentUser) -> User:
        if user.roles.isdisjoint(allowed):
            raise ForbiddenException("You do not have permission to do this")
        return user

    return check


@dataclass(frozen=True)
class ClientInfo:
    ip_address: str | None
    user_agent: str | None


def get_client_info(request: Request) -> ClientInfo:
    """Behind a proxy, uvicorn needs --proxy-headers for this to be the real client IP."""
    user_agent = request.headers.get("user-agent")
    return ClientInfo(
        ip_address=request.client.host if request.client else None,
        user_agent=user_agent[:255] if user_agent else None,
    )


Client = Annotated[ClientInfo, Depends(get_client_info)]
