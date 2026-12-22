"""Push providers.

`console` is a development mock: it logs that a push went out (kind and device
count, never the text or the token) and `Settings` refuses it when deployed. `fcm`
sends through Firebase Cloud Messaging's HTTP v1 API with a service account.
"""

import json
import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import httpx
import jwt

from app.core.config import get_settings

logger = logging.getLogger(__name__)

FCM_SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
FCM_SEND_URL = "https://fcm.googleapis.com/v1/projects/{project}/messages:send"
# FCM error codes meaning the token will never work again.
DEAD_TOKEN_CODES = frozenset({"UNREGISTERED", "INVALID_ARGUMENT"})


class InvalidToken(Exception):
    """The device token is no longer valid; forget it."""


class PushUnavailable(Exception):
    """Pushes are turned off: nothing to retry."""


@dataclass(frozen=True)
class PushMessage:
    title: str
    body: str
    # Strings only (FCM's rule): the notice id, kind and deep link. Never member data.
    data: dict[str, str]


class PushProvider(Protocol):
    name: str

    def send(self, token: str, message: PushMessage) -> None: ...


class ConsolePush:
    """DEVELOPMENT ONLY."""

    name = "console"

    def send(self, token: str, message: PushMessage) -> None:
        logger.warning("[DEV PUSH] kind=%s", message.data.get("kind"))


class DisabledPush:
    name = "disabled"

    def send(self, token: str, message: PushMessage) -> None:
        raise PushUnavailable()


class FcmPush:
    def __init__(self, transport: httpx.BaseTransport | None = None) -> None:
        settings = get_settings()
        self.project = settings.fcm_project_id
        self.account = json.loads(
            Path(settings.fcm_service_account_file).read_text(encoding="utf-8")
        )
        self.client = httpx.Client(timeout=settings.push_timeout_seconds, transport=transport)
        self._token: str | None = None
        self._token_expires = 0.0

    name = "fcm"

    def _access_token(self) -> str:
        now = time.time()
        if self._token and now < self._token_expires - 60:
            return self._token
        token_uri = self.account.get("token_uri", "https://oauth2.googleapis.com/token")
        assertion = jwt.encode(
            {
                "iss": self.account["client_email"],
                "scope": FCM_SCOPE,
                "aud": token_uri,
                "iat": int(now),
                "exp": int(now) + 3600,
            },
            self.account["private_key"],
            algorithm="RS256",
        )
        response = self.client.post(
            token_uri,
            data={
                "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                "assertion": assertion,
            },
        )
        response.raise_for_status()
        body = response.json()
        self._token = body["access_token"]
        self._token_expires = now + int(body.get("expires_in", 3600))
        return self._token

    def send(self, token: str, message: PushMessage) -> None:
        response = self.client.post(
            FCM_SEND_URL.format(project=self.project),
            headers={"Authorization": f"Bearer {self._access_token()}"},
            json={
                "message": {
                    "token": token,
                    "notification": {"title": message.title, "body": message.body},
                    "data": message.data,
                    "android": {"priority": "high"},
                }
            },
        )
        if response.status_code in (400, 404) and _error_code(response) in DEAD_TOKEN_CODES:
            raise InvalidToken()
        response.raise_for_status()


def _error_code(response: httpx.Response) -> str | None:
    try:
        details = response.json().get("error", {}).get("details", [])
    except ValueError:
        return None
    for detail in details:
        if "errorCode" in detail:
            return detail["errorCode"]
    return response.json().get("error", {}).get("status")


_provider: PushProvider | None = None
_override: PushProvider | None = None


def current_push() -> PushProvider:
    """One provider per process, so FCM's access token is reused."""
    global _provider
    if _override is not None:
        return _override
    name = get_settings().push_provider
    if _provider is None or _provider.name != name:
        _provider = {"console": ConsolePush, "fcm": FcmPush, "disabled": DisabledPush}[name]()
    return _provider


def use_push(provider: PushProvider | None) -> None:
    """For tests: send through this provider; None goes back to the configured one."""
    global _override
    _override = provider
