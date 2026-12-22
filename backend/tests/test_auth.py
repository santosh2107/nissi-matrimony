import re
import uuid
from datetime import date, timedelta

import jwt
import pytest
from fastapi import APIRouter, Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import UnauthorizedException
from app.db.base import utc_now
from app.main import app
from app.modules.auth import providers
from app.modules.auth import router as auth_router_module
from app.modules.auth.dependencies import require_roles
from app.modules.auth.models import OtpVerification, RefreshToken, UserConsent, UserSession
from app.modules.auth.providers import GoogleIdentity, GoogleVerifier, get_google_verifier
from app.modules.auth.security import hash_password
from app.modules.users.models import RoleName, User, UserRole, UserStatus

AUTH = "/api/v1/auth"
ME = "/api/v1/users/me"
PHONE = "+919876543210"
EMAIL = "asha@example.com"
PASSWORD = "Sunrise2026"
DETAILS = {
    "date_of_birth": "1998-04-12",
    "gender": "female",
    "profile_created_by": "self",
    "accept_terms": True,
    "accept_privacy": True,
}


@pytest.fixture(autouse=True)
def outbox(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    """Captures delivered messages as (recipient, body)."""
    messages: list[tuple[str, str]] = []
    monkeypatch.setattr(
        auth_router_module,
        "deliver",
        lambda recipient, subject, body: messages.append((recipient, body)),
    )
    return messages


@pytest.fixture(autouse=True)
def no_cooldown(monkeypatch: pytest.MonkeyPatch) -> None:
    """Most tests request several codes in a row; the cooldown has its own test."""
    monkeypatch.setattr(get_settings(), "otp_resend_cooldown_seconds", 0)


def latest_code(outbox: list[tuple[str, str]]) -> str:
    return re.search(r"\b\d{6}\b", outbox[-1][1]).group()


def wrong(code: str) -> str:
    return f"{(int(code) + 1) % 1_000_000:06d}"


def bearer(tokens: dict) -> dict[str, str]:
    return {"Authorization": f"Bearer {tokens['access_token']}"}


def register(client: TestClient, outbox: list, identifier: str = EMAIL, **extra) -> dict:
    body = {"identifier": identifier, "password": PASSWORD, **DETAILS, **extra}
    challenge = client.post(f"{AUTH}/register", json=body).json()["data"]
    response = client.post(
        f"{AUTH}/verify-otp",
        json={"challenge_id": challenge["challenge_id"], "code": latest_code(outbox)},
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


def login(client: TestClient, password: str = PASSWORD, identifier: str = EMAIL, path="login"):
    return client.post(f"{AUTH}/{path}", json={"identifier": identifier, "password": password})


def error_code(response) -> str:
    return response.json()["error"]["code"]


# --- Registration -----------------------------------------------------------


@pytest.mark.parametrize("identifier", [EMAIL, "98765 43210"])
def test_register_verify_and_read_own_account(client, outbox, db_session, identifier) -> None:
    tokens = register(client, outbox, identifier)

    me = client.get(ME, headers=bearer(tokens)).json()["data"]
    assert (me["email"] or me["phone"]) in (EMAIL, PHONE)
    assert me["roles"] == ["member"]
    assert "password_hash" not in me
    consents = db_session.scalars(select(UserConsent.document)).all()
    assert sorted(consents) == ["privacy", "terms"]


def test_no_account_exists_until_the_code_is_verified(client, outbox, db_session) -> None:
    client.post(f"{AUTH}/register", json={"identifier": EMAIL, "password": PASSWORD, **DETAILS})
    assert db_session.scalar(select(func.count()).select_from(User)) == 0
    assert error_code(login(client)) == "UNAUTHORIZED"


def test_registering_an_existing_account_looks_the_same(client, outbox) -> None:
    body = {"identifier": EMAIL, "password": PASSWORD, **DETAILS}
    fresh = client.post(f"{AUTH}/register", json=body)
    client.post(
        f"{AUTH}/verify-otp",
        json={
            "challenge_id": fresh.json()["data"]["challenge_id"],
            "code": latest_code(outbox),
        },
    )
    repeat = client.post(f"{AUTH}/register", json=body)

    assert repeat.status_code == fresh.status_code == 200
    assert repeat.json()["data"].keys() == fresh.json()["data"].keys()
    assert "you already have a Nissi Matrimony account" in outbox[-1][1]
    assert not re.search(r"\b\d{6}\b", outbox[-1][1])


def test_an_attackers_pending_registration_cannot_set_the_owners_password(client, outbox) -> None:
    owner = client.post(
        f"{AUTH}/register", json={"identifier": EMAIL, "password": PASSWORD, **DETAILS}
    ).json()["data"]
    owner_code = latest_code(outbox)
    client.post(
        f"{AUTH}/register", json={"identifier": EMAIL, "password": "Attacker123", **DETAILS}
    )
    client.post(
        f"{AUTH}/verify-otp",
        json={"challenge_id": owner["challenge_id"], "code": owner_code},
    )
    assert login(client, "Attacker123").status_code == 401
    assert login(client).status_code == 200


def years_ago(years: int, days: int = 0) -> str:
    today = date.today()
    # 28 February avoids a missing 29 February in the target year.
    day = today if (today.month, today.day) != (2, 29) else today.replace(day=28)
    return (day.replace(year=day.year - years) + timedelta(days=days)).isoformat()


@pytest.mark.parametrize(
    ("gender", "born", "status"),
    [
        ("female", years_ago(18), 200),
        ("female", years_ago(18, days=1), 422),
        ("male", years_ago(21), 200),
        ("male", years_ago(21, days=1), 422),
    ],
)
def test_minimum_age(client, gender, born, status) -> None:
    body = {
        "identifier": EMAIL,
        "password": PASSWORD,
        **DETAILS,
        "gender": gender,
        "date_of_birth": born,
    }
    assert client.post(f"{AUTH}/register", json=body).status_code == status


@pytest.mark.parametrize(
    "change",
    [
        {"accept_terms": False},
        {"accept_privacy": False},
        {"password": "short1"},
        {"password": "onlyletters"},
        {"password": None},
        {"identifier": "not-an-email@"},
        {"identifier": "12345"},
        {"date_of_birth": "2999-01-01"},
    ],
)
def test_invalid_registration_is_rejected_without_echoing_input(client, change) -> None:
    body = {"identifier": EMAIL, "password": PASSWORD, **DETAILS} | change
    response = client.post(f"{AUTH}/register", json=body)
    assert response.status_code == 422
    assert error_code(response) == "VALIDATION_ERROR"
    assert body["password"] is None or body["password"] not in response.text


# --- One-time codes -----------------------------------------------------------


def test_otp_login_and_code_reuse(client, outbox) -> None:
    register(client, outbox, PHONE)
    challenge = client.post(f"{AUTH}/send-otp", json={"identifier": PHONE}).json()["data"]
    body = {"challenge_id": challenge["challenge_id"], "code": latest_code(outbox)}

    assert client.post(f"{AUTH}/verify-otp", json=body).status_code == 200
    assert error_code(client.post(f"{AUTH}/verify-otp", json=body)) == "INVALID_OTP"


def test_expired_code_fails(client, outbox, db_session) -> None:
    register(client, outbox, PHONE)
    challenge = client.post(f"{AUTH}/send-otp", json={"identifier": PHONE}).json()["data"]
    row = db_session.get(OtpVerification, uuid.UUID(challenge["challenge_id"]))
    row.expires_at = utc_now() - timedelta(seconds=1)
    db_session.commit()

    body = {"challenge_id": challenge["challenge_id"], "code": latest_code(outbox)}
    assert error_code(client.post(f"{AUTH}/verify-otp", json=body)) == "INVALID_OTP"


def test_correct_code_is_refused_after_too_many_guesses(client, outbox) -> None:
    register(client, outbox, PHONE)
    challenge = client.post(f"{AUTH}/send-otp", json={"identifier": PHONE}).json()["data"]
    code = latest_code(outbox)
    body = {"challenge_id": challenge["challenge_id"], "code": wrong(code)}
    for _ in range(get_settings().otp_max_attempts):
        assert client.post(f"{AUTH}/verify-otp", json=body).status_code == 400

    assert client.post(f"{AUTH}/verify-otp", json=body | {"code": code}).status_code == 400


def test_resend_replaces_the_code_and_is_limited(client, outbox) -> None:
    register(client, outbox, PHONE)
    challenge = client.post(f"{AUTH}/send-otp", json={"identifier": PHONE}).json()["data"]
    resend = {"challenge_id": challenge["challenge_id"]}
    for _ in range(get_settings().otp_max_sends - 1):
        assert client.post(f"{AUTH}/resend-otp", json=resend).status_code == 200
    assert client.post(f"{AUTH}/resend-otp", json=resend).status_code == 429

    body = {**resend, "code": latest_code(outbox)}
    assert client.post(f"{AUTH}/verify-otp", json=body).status_code == 200


def test_cooldown_between_codes(client, outbox, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "otp_resend_cooldown_seconds", 30)
    first = client.post(f"{AUTH}/send-otp", json={"identifier": PHONE})
    again = client.post(f"{AUTH}/send-otp", json={"identifier": PHONE})
    resend = client.post(
        f"{AUTH}/resend-otp", json={"challenge_id": first.json()["data"]["challenge_id"]}
    )
    for response in (again, resend):
        assert response.status_code == 429
        assert 0 < response.json()["error"]["details"]["retry_after"] <= 31


def test_unknown_phone_gets_the_same_answer_but_no_message(client, outbox) -> None:
    response = client.post(f"{AUTH}/send-otp", json={"identifier": PHONE})
    assert response.status_code == 200
    assert outbox == []


def test_code_hash_is_stored_instead_of_the_code(client, outbox, db_session) -> None:
    client.post(f"{AUTH}/register", json={"identifier": PHONE, **DETAILS})
    assert latest_code(outbox) not in db_session.scalar(select(OtpVerification.code_hash))


def test_phone_sign_in_can_be_disabled(client, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "sms_provider", "disabled")
    response = client.post(f"{AUTH}/send-otp", json={"identifier": PHONE})
    assert response.status_code == 503


# --- Password -------------------------------------------------------------------


def test_password_login_and_lockout(client, outbox) -> None:
    register(client, outbox)
    assert login(client, identifier="ASHA@Example.com ").status_code == 200
    for _ in range(get_settings().login_max_failures):
        assert login(client, "Wrong12345").status_code == 401
    assert login(client).status_code == 429


def test_unknown_account_and_wrong_password_are_indistinguishable(client, outbox) -> None:
    register(client, outbox)
    known = login(client, "Wrong12345")
    unknown = login(client, "Wrong12345", identifier="nobody@example.com")
    assert known.status_code == unknown.status_code == 401
    assert known.json() == unknown.json()


def test_reset_password_ends_all_sessions(client, outbox) -> None:
    tokens = register(client, outbox)
    challenge = client.post(f"{AUTH}/forgot-password", json={"identifier": EMAIL}).json()["data"]
    body = {"challenge_id": challenge["challenge_id"], "code": latest_code(outbox)}

    # A reset code must not double as a sign-in code.
    assert client.post(f"{AUTH}/verify-otp", json=body).status_code == 400
    reset = client.post(f"{AUTH}/reset-password", json=body | {"new_password": "Monsoon2027"})
    assert reset.status_code == 200

    assert client.get(ME, headers=bearer(tokens)).status_code == 401
    assert login(client).status_code == 401
    assert login(client, "Monsoon2027").status_code == 200


# --- Sessions ---------------------------------------------------------------------


def refresh(client: TestClient, tokens: dict):
    return client.post(f"{AUTH}/refresh", json={"refresh_token": tokens["refresh_token"]})


def test_refresh_rotates_and_late_reuse_revokes_the_session(client, outbox, db_session) -> None:
    first = register(client, outbox)
    second = refresh(client, first).json()["data"]
    assert second["refresh_token"] != first["refresh_token"]
    assert refresh(client, first).status_code == 200  # Within the grace period.

    for token in db_session.scalars(select(RefreshToken).where(RefreshToken.used_at.is_not(None))):
        token.used_at -= timedelta(minutes=1)
    db_session.commit()

    assert refresh(client, first).status_code == 401
    assert refresh(client, second).status_code == 401
    assert client.get(ME, headers=bearer(second)).status_code == 401


def test_logout_ends_one_session_or_all(client, outbox) -> None:
    phone = register(client, outbox)
    tablet = login(client).json()["data"]
    laptop = login(client).json()["data"]

    assert client.post(f"{AUTH}/logout", json={}, headers=bearer(phone)).status_code == 200
    assert refresh(client, phone).status_code == 401
    assert client.get(ME, headers=bearer(phone)).status_code == 401
    assert client.get(ME, headers=bearer(tablet)).status_code == 200

    client.post(f"{AUTH}/logout", json={"all_devices": True}, headers=bearer(tablet))
    assert client.get(ME, headers=bearer(laptop)).status_code == 401


def test_expired_session_cannot_refresh(client, outbox, db_session) -> None:
    tokens = register(client, outbox)
    db_session.scalar(select(UserSession)).expires_at = utc_now() - timedelta(seconds=1)
    db_session.commit()
    assert refresh(client, tokens).status_code == 401


def forged(**changes) -> str:
    claims = {
        "iss": "nissi-matrimonial",
        "sub": str(uuid.uuid4()),
        "sid": str(uuid.uuid4()),
        "iat": utc_now(),
        "exp": utc_now() + timedelta(minutes=5),
    } | changes
    return jwt.encode(claims, get_settings().jwt_secret.get_secret_value(), algorithm="HS256")


def test_protected_endpoint_rejects_bad_tokens(client) -> None:
    unsigned = jwt.encode({"sub": str(uuid.uuid4())}, key="", algorithm="none")
    expired = forged(exp=utc_now() - timedelta(seconds=1))
    assert client.get(ME).status_code == 401
    for token in ("garbage", unsigned, expired, forged(), forged(iss="someone-else")):
        response = client.get(ME, headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 401, token


# --- Account status -----------------------------------------------------------------


def test_suspension_applies_at_once_and_is_shown_only_to_the_owner(
    client, outbox, db_session
) -> None:
    tokens = register(client, outbox)
    db_session.scalar(select(User)).status = UserStatus.SUSPENDED
    db_session.commit()

    assert client.get(ME, headers=bearer(tokens)).status_code == 401
    assert refresh(client, tokens).status_code == 401
    assert error_code(login(client)) == "ACCOUNT_SUSPENDED"
    assert error_code(login(client, "Wrong12345")) == "UNAUTHORIZED"


def test_deletion_is_final_but_releases_the_contact_details(
    client, outbox, db_session, google
) -> None:
    tokens = register(client, outbox)
    client.post(f"{AUTH}/google", json={"id_token": "good"})  # Links the Google account.
    response = client.delete(ME, headers=bearer(tokens))
    assert response.json()["data"]["status"] == "deletion_requested"

    assert client.get(ME, headers=bearer(tokens)).status_code == 401
    assert refresh(client, tokens).status_code == 401
    assert error_code(login(client)) == "UNAUTHORIZED"
    google_again = client.post(f"{AUTH}/google", json={"id_token": "good"})
    assert error_code(google_again) == "REGISTRATION_REQUIRED"
    delivered = len(outbox)
    for path in ("send-otp", "forgot-password"):
        assert client.post(f"{AUTH}/{path}", json={"identifier": EMAIL}).status_code == 200
    assert len(outbox) == delivered

    renewed = register(client, outbox)
    assert renewed["user"]["id"] != tokens["user"]["id"]
    assert client.post(f"{AUTH}/google", json={"id_token": "good"}).status_code == 200
    statuses = db_session.scalars(select(User.status)).all()
    assert sorted(statuses) == ["active", "deletion_requested"]


def test_code_sent_before_deletion_cannot_sign_in(client, outbox) -> None:
    tokens = register(client, outbox)
    challenge = client.post(f"{AUTH}/send-otp", json={"identifier": EMAIL}).json()["data"]
    client.delete(ME, headers=bearer(tokens))
    response = client.post(
        f"{AUTH}/verify-otp",
        json={"challenge_id": challenge["challenge_id"], "code": latest_code(outbox)},
    )
    assert error_code(response) == "INVALID_OTP"


# --- Staff and roles ------------------------------------------------------------------


@pytest.fixture
def staff(db_session: Session) -> User:
    user = User(
        email="admin@example.com",
        password_hash=hash_password(PASSWORD),
        role_links=[UserRole(role_name=RoleName.SUPPORT_STAFF)],
    )
    db_session.add(user)
    db_session.commit()
    return user


def test_staff_and_members_cannot_use_each_others_sign_in(client, outbox, staff) -> None:
    register(client, outbox)
    outbox.clear()

    assert login(client, path="staff/login").status_code == 401
    assert login(client, identifier=staff.email).status_code == 401
    client.post(f"{AUTH}/send-otp", json={"identifier": staff.email})
    assert outbox == []


def test_staff_refresh_token_stays_in_an_http_only_cookie(client, staff) -> None:
    response = login(client, identifier=staff.email, path="staff/login")
    assert response.status_code == 200
    assert "refresh_token" not in response.json()["data"]
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie

    refreshed = client.post(f"{AUTH}/staff/refresh")
    assert refreshed.status_code == 200
    # The cookie's token is useless on the member endpoint.
    stolen = {"refresh_token": client.cookies["nissi_staff_refresh"]}
    assert refresh(client, stolen).status_code == 401

    headers = bearer(refreshed.json()["data"])
    client.post(f"{AUTH}/logout", json={}, headers=headers)
    assert client.post(f"{AUTH}/staff/refresh").status_code == 401


def test_role_guard(client, outbox, staff) -> None:
    router = APIRouter()

    @router.get("/support", dependencies=[Depends(require_roles(RoleName.SUPPORT_STAFF))])
    def support() -> dict:
        return {}

    @router.get("/finance", dependencies=[Depends(require_roles(RoleName.FINANCE_STAFF))])
    def finance() -> dict:
        return {}

    guarded = FastAPI(exception_handlers=app.exception_handlers)
    guarded.include_router(router)
    guarded.dependency_overrides = app.dependency_overrides
    guarded_client = TestClient(guarded)

    member = bearer(register(client, outbox))
    support_staff = bearer(login(client, identifier=staff.email, path="staff/login").json()["data"])
    assert guarded_client.get("/support").status_code == 401
    assert guarded_client.get("/support", headers=member).status_code == 403
    assert guarded_client.get("/finance", headers=support_staff).status_code == 403
    assert guarded_client.get("/support", headers=support_staff).status_code == 200


# --- Google -----------------------------------------------------------------------------


@pytest.fixture
def google(client: TestClient) -> None:
    class FakeVerifier:
        def verify(self, id_token: str) -> GoogleIdentity:
            if id_token != "good":
                raise UnauthorizedException("Google sign-in failed")
            return GoogleIdentity(subject="google-1", email=EMAIL)

    app.dependency_overrides[get_google_verifier] = FakeVerifier


def test_google_registers_then_signs_in(client, google, db_session) -> None:
    first = client.post(f"{AUTH}/google", json={"id_token": "good"})
    assert error_code(first) == "REGISTRATION_REQUIRED"

    registered = client.post(f"{AUTH}/google", json={"id_token": "good", "registration": DETAILS})
    assert registered.json()["data"]["user"]["email"] == EMAIL
    assert client.post(f"{AUTH}/google", json={"id_token": "good"}).status_code == 200
    assert db_session.scalar(select(func.count()).select_from(User)) == 1


def test_google_links_to_the_account_with_the_same_verified_email(client, outbox, google) -> None:
    member = register(client, outbox)
    linked = client.post(f"{AUTH}/google", json={"id_token": "good"}).json()["data"]
    assert linked["user"]["id"] == member["user"]["id"]


def test_google_rejects_a_bad_token(client, google) -> None:
    assert client.post(f"{AUTH}/google", json={"id_token": "bad"}).status_code == 401


def test_google_verifier_checks_signature_audience_and_expiry(monkeypatch) -> None:
    from cryptography.hazmat.primitives.asymmetric import rsa

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    monkeypatch.setattr(get_settings(), "google_client_id", "our-app")

    class Keys:
        def get_signing_key_from_jwt(self, token: str):
            return type("Key", (), {"key": key.public_key()})

    verifier = GoogleVerifier()
    verifier._keys = Keys()

    def token(signing_key=key, **changes) -> str:
        claims = {
            "iss": "https://accounts.google.com",
            "aud": "our-app",
            "sub": "google-1",
            "email": "Asha@Example.com",
            "email_verified": True,
            "iat": utc_now(),
            "exp": utc_now() + timedelta(minutes=5),
        } | changes
        return jwt.encode(claims, signing_key, algorithm="RS256")

    assert verifier.verify(token()) == GoogleIdentity(subject="google-1", email=EMAIL)
    for bad in (
        token(signing_key=other_key),
        token(aud="another-app"),
        token(iss="https://evil.example"),
        token(exp=utc_now() - timedelta(minutes=1)),
        token(email_verified=False),
    ):
        with pytest.raises(UnauthorizedException):
            verifier.verify(bad)


def test_failed_delivery_never_logs_the_code(monkeypatch, caplog) -> None:
    class Broken:
        def send(self, recipient: str, subject: str, body: str) -> None:
            raise OSError(body)

    monkeypatch.setattr(providers, "get_sender", lambda recipient: Broken())
    providers.deliver(EMAIL, "Code", "123456 is your code")
    assert "Message delivery failed" in caplog.text
    assert "123456" not in caplog.text


def test_signing_in_and_refreshing_update_last_active(client, outbox, db_session) -> None:
    tokens = register(client, outbox)
    user = db_session.scalar(select(User).where(User.email == EMAIL))
    first = user.last_active_at
    assert first is not None

    # Within the interval nothing is written; after it, a refresh moves it on.
    tokens = refresh(client, tokens).json()["data"]
    db_session.refresh(user)
    assert user.last_active_at == first
    interval = timedelta(minutes=get_settings().last_active_interval_minutes)
    user.last_active_at = first - interval
    db_session.commit()
    refresh(client, tokens)
    db_session.refresh(user)
    assert user.last_active_at >= first
