"""Payment providers behind one interface.

The server never takes the app's word that a payment succeeded. A checkout result is
accepted only when its signature checks out with our secret *and* the provider, asked
directly, reports the payment as captured for the right order and amount. Webhooks
are accepted only with a valid signature over the exact body received.

`mock` is a development mock, refused when deployed (see core.config). It plays the
provider's part locally: `checkout` stands in for the provider's payment page.
"""

import hashlib
import hmac
import json
import secrets
from dataclasses import dataclass
from typing import Protocol

import httpx

from app.cache.redis import get_sync_redis
from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailableException, ValidationException
from app.modules.billing.models import PaymentProviderName


@dataclass(frozen=True)
class ProviderPayment:
    provider_payment_id: str
    provider_order_id: str
    amount_paise: int
    currency: str
    # "captured" means the money was collected; "failed" that it will not be.
    status: str
    method: str | None = None
    failure_reason: str | None = None

    @property
    def captured(self) -> bool:
        return self.status == "captured"

    @property
    def failed(self) -> bool:
        return self.status == "failed"


@dataclass(frozen=True)
class WebhookEvent:
    event_id: str
    event_type: str
    payment: ProviderPayment | None = None
    provider_refund_id: str | None = None
    refund_status: str | None = None


class InvalidSignature(ValidationException):
    def __init__(self) -> None:
        super().__init__("The payment could not be verified")


class PaymentProvider(Protocol):
    name: PaymentProviderName

    @property
    def public_key(self) -> str | None: ...

    def create_order(self, receipt: str, amount_paise: int, currency: str) -> str: ...

    def check_signature(self, provider_order_id: str, provider_payment_id: str, signature: str):
        """Raises InvalidSignature unless the checkout result was signed by the provider."""

    def fetch_payment(self, provider_payment_id: str) -> ProviderPayment: ...

    def parse_webhook(self, body: bytes, headers: dict[str, str]) -> WebhookEvent:
        """Raises InvalidSignature unless the body was signed by the provider."""

    def refund(self, provider_payment_id: str, amount_paise: int, receipt: str) -> tuple[str, str]:
        """Asks for a refund; returns the provider's refund id and its status."""


def _sign(secret: str, message: bytes) -> str:
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def _same(expected: str, given: str) -> bool:
    return hmac.compare_digest(expected.encode(), given.encode())


# --- Razorpay -----------------------------------------------------------------------------


class RazorpayProvider:
    name = PaymentProviderName.RAZORPAY

    def __init__(self, transport: httpx.BaseTransport | None = None) -> None:
        settings = get_settings()
        self.key_id = settings.razorpay_key_id
        self._key_secret = settings.razorpay_key_secret.get_secret_value()
        self._webhook_secret = settings.razorpay_webhook_secret.get_secret_value()
        self._client = httpx.Client(
            base_url=settings.razorpay_api_base,
            auth=(self.key_id, self._key_secret),
            timeout=settings.payment_provider_timeout_seconds,
            transport=transport,
        )

    @property
    def public_key(self) -> str | None:
        return self.key_id

    def _call(self, method: str, path: str, payload: dict | None = None) -> dict:
        try:
            response = self._client.request(method, path, json=payload)
        except httpx.HTTPError as error:
            raise ServiceUnavailableException("The payment service is not reachable") from error
        if response.status_code >= 500:
            raise ServiceUnavailableException("The payment service is not available")
        if response.status_code >= 400:
            raise ValidationException("The payment service refused the request")
        return response.json()

    def create_order(self, receipt: str, amount_paise: int, currency: str) -> str:
        body = self._call(
            "POST", "/orders", {"amount": amount_paise, "currency": currency, "receipt": receipt}
        )
        return body["id"]

    def check_signature(self, provider_order_id: str, provider_payment_id: str, signature: str):
        expected = _sign(self._key_secret, f"{provider_order_id}|{provider_payment_id}".encode())
        if not _same(expected, signature):
            raise InvalidSignature()

    @staticmethod
    def _payment(entity: dict) -> ProviderPayment:
        return ProviderPayment(
            provider_payment_id=entity["id"],
            provider_order_id=entity.get("order_id") or "",
            amount_paise=int(entity["amount"]),
            currency=entity["currency"],
            status=entity["status"],
            method=entity.get("method"),
            failure_reason=entity.get("error_reason"),
        )

    def fetch_payment(self, provider_payment_id: str) -> ProviderPayment:
        return self._payment(self._call("GET", f"/payments/{provider_payment_id}"))

    def parse_webhook(self, body: bytes, headers: dict[str, str]) -> WebhookEvent:
        signature = headers.get("x-razorpay-signature", "")
        event_id = headers.get("x-razorpay-event-id", "")
        if not signature or not _same(_sign(self._webhook_secret, body), signature):
            raise InvalidSignature()
        data = json.loads(body)
        if not event_id:
            raise ValidationException("The event has no id")
        entities = data.get("payload", {})
        payment = entities.get("payment", {}).get("entity")
        refund = entities.get("refund", {}).get("entity")
        return WebhookEvent(
            event_id=event_id,
            event_type=data.get("event", ""),
            payment=self._payment(payment) if payment else None,
            provider_refund_id=refund.get("id") if refund else None,
            refund_status=refund.get("status") if refund else None,
        )

    def refund(self, provider_payment_id: str, amount_paise: int, receipt: str) -> tuple[str, str]:
        body = self._call(
            "POST",
            f"/payments/{provider_payment_id}/refund",
            {"amount": amount_paise, "receipt": receipt},
        )
        return body["id"], body.get("status", "pending")


# --- Development mock ---------------------------------------------------------------------

_MOCK_KEY = "billing:mock:payment:"
_MOCK_TTL_SECONDS = 86_400


class MockProvider:
    """Pretends to be a provider, keeping its 'payments' in Redis for a day."""

    name = PaymentProviderName.MOCK

    def __init__(self) -> None:
        # Derived from the server secret, so only this server can make a valid signature.
        self._secret = _sign(get_settings().jwt_secret.get_secret_value(), b"mock-payments")

    @property
    def public_key(self) -> str | None:
        return None

    def create_order(self, receipt: str, amount_paise: int, currency: str) -> str:
        return f"mock_order_{secrets.token_hex(8)}"

    def checkout(
        self, provider_order_id: str, amount_paise: int, currency: str, succeed: bool
    ) -> tuple[str, str]:
        """What the provider's payment page would hand back to the app."""
        payment_id = f"mock_pay_{secrets.token_hex(8)}"
        record = {
            "order": provider_order_id,
            "amount": amount_paise,
            "currency": currency,
            "status": "captured" if succeed else "failed",
        }
        get_sync_redis().set(_MOCK_KEY + payment_id, json.dumps(record), ex=_MOCK_TTL_SECONDS)
        return payment_id, self.sign_checkout(provider_order_id, payment_id)

    def sign_checkout(self, provider_order_id: str, provider_payment_id: str) -> str:
        return _sign(self._secret, f"{provider_order_id}|{provider_payment_id}".encode())

    def sign_webhook(self, body: bytes) -> str:
        return _sign(self._secret, body)

    def check_signature(self, provider_order_id: str, provider_payment_id: str, signature: str):
        if not _same(self.sign_checkout(provider_order_id, provider_payment_id), signature):
            raise InvalidSignature()

    def fetch_payment(self, provider_payment_id: str) -> ProviderPayment:
        raw = get_sync_redis().get(_MOCK_KEY + provider_payment_id)
        if raw is None:
            raise ValidationException("The payment service does not know this payment")
        record = json.loads(raw)
        return ProviderPayment(
            provider_payment_id=provider_payment_id,
            provider_order_id=record["order"],
            amount_paise=record["amount"],
            currency=record["currency"],
            status=record["status"],
            method="mock",
            failure_reason=None if record["status"] == "captured" else "mock_declined",
        )

    def parse_webhook(self, body: bytes, headers: dict[str, str]) -> WebhookEvent:
        signature = headers.get("x-mock-signature", "")
        if not signature or not _same(self.sign_webhook(body), signature):
            raise InvalidSignature()
        data = json.loads(body)
        payment_id = data.get("payment_id")
        return WebhookEvent(
            event_id=data["event_id"],
            event_type=data["event"],
            payment=self.fetch_payment(payment_id) if payment_id else None,
        )

    def refund(self, provider_payment_id: str, amount_paise: int, receipt: str) -> tuple[str, str]:
        return f"mock_refund_{secrets.token_hex(8)}", "processed"


def provider_named(name: str) -> PaymentProvider:
    settings = get_settings()
    if name == PaymentProviderName.RAZORPAY:
        # Without the secrets a signature could be forged with an empty key.
        if not (
            settings.razorpay_key_id
            and settings.razorpay_key_secret.get_secret_value()
            and settings.razorpay_webhook_secret.get_secret_value()
        ):
            raise ServiceUnavailableException("Payments are not available")
        return RazorpayProvider()
    if name == PaymentProviderName.MOCK:
        if settings.is_deployed:
            raise ServiceUnavailableException("Payments are not available")
        return MockProvider()
    raise ServiceUnavailableException("Payments are not available")


def current_provider() -> PaymentProvider:
    """The provider new purchases use."""
    return provider_named(get_settings().payment_provider)
