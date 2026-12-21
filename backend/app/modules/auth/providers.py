"""Adapters for external services: SMS, email and Google identity.

The `console` providers are development mocks that print messages to the server
log. `Settings` refuses to start staging or production with them.
"""

import logging
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage
from functools import lru_cache
from typing import Protocol

import jwt

from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailableException, UnauthorizedException

logger = logging.getLogger(__name__)

GOOGLE_CERTS_URL = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = ["https://accounts.google.com", "accounts.google.com"]


class MessageSender(Protocol):
    def send(self, recipient: str, subject: str, body: str) -> None: ...


class ConsoleSender:
    """DEVELOPMENT ONLY: writes the message, including any code, to the log."""

    def send(self, recipient: str, subject: str, body: str) -> None:
        logger.warning("[DEV MESSAGE] to=%s | %s", recipient, body)


class SmtpSender:
    """Any SMTP service, including SendGrid's SMTP relay."""

    def send(self, recipient: str, subject: str, body: str) -> None:
        settings = get_settings()
        message = EmailMessage()
        message["From"] = settings.email_from
        message["To"] = recipient
        message["Subject"] = subject
        message.set_content(body)
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
            smtp.starttls()
            if settings.smtp_username:
                smtp.login(settings.smtp_username, settings.smtp_password.get_secret_value())
            smtp.send_message(message)


def get_sender(recipient: str) -> MessageSender:
    settings = get_settings()
    if "@" in recipient:
        return SmtpSender() if settings.email_provider == "smtp" else ConsoleSender()
    # A real SMS adapter is added here once the client has chosen a provider.
    return ConsoleSender()


def deliver(recipient: str, subject: str, body: str) -> None:
    """Send in the background. Failures are logged without the message, which holds a code."""
    try:
        get_sender(recipient).send(recipient, subject, body)
    except Exception as exc:
        logger.error("Message delivery failed: %s", type(exc).__name__)


@dataclass(frozen=True)
class GoogleIdentity:
    subject: str
    email: str


class GoogleVerifier:
    """Verifies a Google ID token's signature, audience, issuer and expiry."""

    def __init__(self) -> None:
        self._keys = jwt.PyJWKClient(GOOGLE_CERTS_URL)

    def verify(self, id_token: str) -> GoogleIdentity:
        client_id = get_settings().google_client_id
        if not client_id:
            raise ServiceUnavailableException("Google sign-in is not configured")
        try:
            claims = jwt.decode(
                id_token,
                self._keys.get_signing_key_from_jwt(id_token).key,
                algorithms=["RS256"],
                audience=client_id,
                issuer=GOOGLE_ISSUERS,
                options={"require": ["exp", "iat", "iss", "aud", "sub"]},
            )
        except jwt.PyJWKClientConnectionError as exc:
            raise ServiceUnavailableException("Google sign-in is unavailable") from exc
        except jwt.PyJWTError as exc:
            raise UnauthorizedException("Google sign-in failed") from exc
        if not claims.get("email") or claims.get("email_verified") is not True:
            raise UnauthorizedException("Your Google email address is not verified")
        return GoogleIdentity(subject=claims["sub"], email=claims["email"].lower())


@lru_cache
def get_google_verifier() -> GoogleVerifier:
    return GoogleVerifier()
