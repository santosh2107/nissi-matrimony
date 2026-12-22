"""Notices, preferences, devices, delivery, reminders and the member dashboard."""

import json
import uuid
from datetime import timedelta

import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from sqlalchemy import select, update

from app.core import events
from app.core.config import get_settings
from app.core.events import Event, EventName
from app.db.base import utc_now
from app.modules.billing.models import UserSubscription
from app.modules.notifications import handlers, providers
from app.modules.notifications.models import (
    DeliveryStatus,
    DeviceToken,
    Notification,
    NotificationDeliveryLog,
    NotificationKind,
)
from app.modules.notifications.service import NotificationService
from app.modules.users.models import RoleName
from tests.test_billing import buy, make_plan, webhook
from tests.test_chat import say, start
from tests.test_connections import answer, connect, fails, man, ok, send, woman
from tests.test_profiles import headers_for, make_user
from tests.test_verification import submit

API = "/api/v1"


@pytest.fixture
def couple(db_session):
    him, her = man(db_session), woman(db_session)
    return (him, headers_for(db_session, him.user)), (her, headers_for(db_session, her.user))


@pytest.fixture
def push():
    """A push provider that records what it sends; `fail` makes it fail."""

    class Recorder:
        name = "recorder"

        def __init__(self) -> None:
            self.sent: list[tuple[str, providers.PushMessage]] = []
            self.fail: Exception | None = None
            self.dead: set[str] = set()

        def send(self, token, message):
            if token in self.dead:
                raise providers.InvalidToken()
            if self.fail is not None:
                raise self.fail
            self.sent.append((token, message))

    recorder = Recorder()
    providers.use_push(recorder)
    yield recorder
    providers.use_push(None)


def notices(client, headers, **params) -> tuple[list[dict], dict]:
    response = client.get(f"{API}/notifications", params=params, headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    return body["data"], body["meta"]


def kinds(client, headers) -> list[str]:
    return [item["kind"] for item in notices(client, headers)[0]]


def register(client, headers, token="device-token-1"):
    return client.post(
        f"{API}/devices", json={"token": token, "platform": "android"}, headers=headers
    )


def deliver(db_session) -> dict[str, int]:
    return NotificationService(db_session).deliver_due()


def make_due(db_session) -> None:
    db_session.execute(
        update(NotificationDeliveryLog)
        .where(NotificationDeliveryLog.status == DeliveryStatus.QUEUED)
        .values(next_attempt_at=utc_now() - timedelta(seconds=1))
    )
    db_session.commit()


# --- Notices --------------------------------------------------------------------------------


def test_interests_and_acceptance_notify_without_names(client, couple):
    (him, his), (her, hers) = couple
    interest = ok(send(client, his, her))
    items, meta = notices(client, hers)
    assert [item["kind"] for item in items] == ["interest_received"]
    assert meta["unread"] == 1 and items[0]["read"] is False
    assert items[0]["deep_link"] == "interests/received"
    assert "Rahul" not in json.dumps(items) and "actor" not in items[0]
    assert kinds(client, his) == []

    ok(answer(client, hers, interest["id"], "accept"))
    accepted = notices(client, his)[0]
    assert [item["kind"] for item in accepted] == ["interest_accepted"]
    assert accepted[0]["deep_link"] == "connections"


def test_a_repeated_event_adds_one_notice(client, db_session, couple):
    (him, his), (her, hers) = couple
    interest = ok(send(client, his, her))
    event = Event(
        EventName.INTEREST_SENT,
        him.user_id,
        her.user_id,
        {"interest_id": uuid.UUID(interest["id"])},
    )
    events.publish(event)
    handlers.interest_sent(event)
    assert len(db_session.scalars(select(Notification)).all()) == 1
    assert (
        NotificationService(db_session).notify(
            her.user_id, NotificationKind.INTEREST_RECEIVED, f"interest:{interest['id']}"
        )
        is None
    )


def test_messages_in_one_chat_make_one_notice_until_read(client, couple):
    (him, his), (her, hers) = couple
    connect(client, his, hers, her)
    conversation = ok(start(client, his, her))["id"]
    for _ in range(3):
        ok(say(client, his, conversation))
    items = [item for item in notices(client, hers)[0] if item["kind"] == "message_received"]
    assert len(items) == 1 and items[0]["deep_link"] == f"chat/{conversation}"
    assert items[0]["body"] == "You have a new message." and "Hello" not in items[0]["body"]

    ok(client.patch(f"{API}/notifications/{items[0]['id']}/read", headers=hers))
    ok(say(client, his, conversation))
    again = [item for item in notices(client, hers)[0] if item["kind"] == "message_received"]
    assert len(again) == 2 and again[0]["read"] is False


def test_read_one_and_read_all(client, db_session, couple):
    (him, his), (her, hers) = couple
    other = man(db_session)
    ok(send(client, his, her))
    ok(send(client, headers_for(db_session, other.user), her))
    items, meta = notices(client, hers)
    assert meta["unread"] == 2 and meta["total"] == 2

    fails(client.patch(f"{API}/notifications/{items[0]['id']}/read", headers=his), 404)
    fails(client.patch(f"{API}/notifications/{uuid.uuid4()}/read", headers=hers), 404)
    read = ok(client.patch(f"{API}/notifications/{items[0]['id']}/read", headers=hers))
    assert read["read"] is True
    assert [item["id"] for item in notices(client, hers, unread_only=True)[0]] == [items[1]["id"]]

    assert ok(client.post(f"{API}/notifications/read-all", headers=hers))["marked"] == 1
    assert notices(client, hers)[1]["unread"] == 0


def test_notices_from_a_blocked_member_disappear(client, db_session, couple, push):
    (him, his), (her, hers) = couple
    ok(register(client, hers))
    ok(send(client, his, her))
    assert kinds(client, hers) == ["interest_received"]
    ok(client.post(f"{API}/blocks/{him.id}", headers=hers))
    items, meta = notices(client, hers)
    assert items == [] and meta["unread"] == 0
    assert deliver(db_session)[DeliveryStatus.SKIPPED] == 1
    log = db_session.scalar(select(NotificationDeliveryLog))
    assert log.last_error == "blocked" and push.sent == []


def test_profile_views_are_anonymous_and_once_a_day(client, db_session, couple):
    (him, his), (her, hers) = couple
    other = man(db_session)
    for headers in (his, his, headers_for(db_session, other.user)):
        ok(client.post(f"{API}/profiles/{her.id}/view", headers=headers))
    views = db_session.scalars(
        select(Notification).where(Notification.kind == NotificationKind.PROFILE_VIEWED)
    ).all()
    assert len(views) == 1 and views[0].actor_user_id is None
    assert views[0].user_id == her.user_id and kinds(client, his) == []


def test_verification_and_payment_notices(client, db_session, couple):
    (him, his), (her, hers) = couple
    staff = make_user(db_session, RoleName.VERIFICATION_STAFF)
    staff_headers = headers_for(db_session, staff)
    request_id = submit(client, hers).json()["data"]["id"]
    ok(client.post(f"{API}/admin/verification/{request_id}/approve", headers=staff_headers))
    assert kinds(client, hers) == ["verification_approved"]

    finance = headers_for(db_session, make_user(db_session, RoleName.FINANCE_STAFF))
    plan = make_plan(client, finance)
    result = buy(client, his, plan)
    payment = db_session.scalar(select(Notification).where(Notification.user_id == him.user_id))
    assert payment.kind == "payment_received" and payment.deep_link == "payments"
    # The provider's webhook for the same payment adds nothing.
    paid_id = db_session.scalars(select(UserSubscription)).one().payment_id
    assert payment.dedupe_key == f"payment:{paid_id}"
    order_id = result["order"]["id"]
    assert order_id
    assert len(kinds(client, his)) == 1
    # Payment and verification notices email by default; interests do not.
    channels = db_session.scalars(
        select(NotificationDeliveryLog.channel).where(
            NotificationDeliveryLog.notification_id == payment.id
        )
    ).all()
    assert sorted(channels) == ["email", "push"]


def test_a_payment_webhook_repeat_adds_no_notice(client, db_session, couple):
    (him, his), _ = couple
    finance = headers_for(db_session, make_user(db_session, RoleName.FINANCE_STAFF))
    plan = make_plan(client, finance)
    from tests.test_billing import checkout, created, order

    placed = created(order(client, his, plan))
    paid = checkout(client, his, placed["id"])
    event = {
        "event_id": "evt_n1",
        "event": "payment.captured",
        "payment_id": paid["provider_payment_id"],
    }
    assert ok(webhook(client, event))["outcome"] == "processed"
    ok(client.post(f"{API}/payments/verify", json={"order_id": placed["id"], **paid}, headers=his))
    assert kinds(client, his) == ["payment_received"]


def test_expiry_reminder_once_per_subscription(client, db_session, couple):
    (him, his), _ = couple
    finance = headers_for(db_session, make_user(db_session, RoleName.FINANCE_STAFF))
    buy(client, his, make_plan(client, finance))
    service = NotificationService(db_session)
    assert service.remind_expiring() == 0
    db_session.execute(update(UserSubscription).values(ends_at=utc_now() + timedelta(days=2)))
    db_session.commit()
    assert service.remind_expiring() == 1
    assert service.remind_expiring() == 0
    reminder = notices(client, his)[0][0]
    assert reminder["kind"] == "subscription_expiring" and "2 day" in reminder["body"]


# --- Preferences ----------------------------------------------------------------------------


def test_preferences_defaults_and_changes(client, db_session, couple):
    (him, his), (her, hers) = couple
    defaults = {
        item["kind"]: item
        for item in ok(client.get(f"{API}/notification-preferences", headers=hers))
    }
    assert len(defaults) == len(NotificationKind)
    assert defaults["interest_received"] == {
        "kind": "interest_received",
        "in_app": True,
        "push": True,
        "email": False,
    }
    assert defaults["payment_received"]["email"] is True

    path = f"{API}/notification-preferences"
    off = {"kind": "interest_received", "in_app": False, "push": False}
    fails(client.put(path, json={"preferences": [off, off]}, headers=hers), 422)
    fails(client.put(path, json={"preferences": [{"kind": "nope"}]}, headers=hers), 422)
    changed = {
        item["kind"]: item
        for item in ok(client.put(path, json={"preferences": [off]}, headers=hers))
    }
    assert changed["interest_received"] == {
        "kind": "interest_received",
        "in_app": False,
        "push": False,
        "email": False,
    }
    ok(send(client, his, her))
    assert db_session.scalars(select(Notification)).all() == []

    # In-app off but push on: the push is queued, the notice is not listed.
    ok(
        client.put(
            path, json={"preferences": [{"kind": "interest_received", "push": True}]}, headers=hers
        )
    )
    other = man(db_session)
    ok(send(client, headers_for(db_session, other.user), her))
    assert notices(client, hers)[0] == []
    log = db_session.scalar(select(NotificationDeliveryLog))
    assert log.channel == "push" and log.status == "queued"


# --- Devices --------------------------------------------------------------------------------


def test_devices_register_move_and_remove(client, db_session, couple):
    (him, his), (her, hers) = couple
    fails(register(client, hers, token="bad token!"), 422)
    device = ok(register(client, hers))
    assert "token" not in device and device["platform"] == "android"
    assert ok(register(client, hers))["id"] == device["id"]
    assert len(ok(client.get(f"{API}/devices", headers=hers))) == 1

    # The same phone signed in on another account no longer belongs to the first.
    moved = ok(register(client, his))
    assert moved["id"] == device["id"]
    assert ok(client.get(f"{API}/devices", headers=hers)) == []
    fails(client.delete(f"{API}/devices/{device['id']}", headers=hers), 404)
    ok(client.delete(f"{API}/devices/{device['id']}", headers=his))
    assert db_session.scalars(select(DeviceToken)).all() == []


def test_device_count_is_limited(client, couple, monkeypatch):
    _, (her, hers) = couple
    monkeypatch.setattr(get_settings(), "devices_per_member_max", 2)
    for number in range(3):
        ok(register(client, hers, token=f"device-token-{number}"))
    assert len(ok(client.get(f"{API}/devices", headers=hers))) == 2


def test_only_members_use_notifications_and_dashboard(client, db_session):
    staff = headers_for(db_session, make_user(db_session, RoleName.SUPPORT_STAFF))
    for path in ("/notifications", "/dashboard", "/devices", "/notification-preferences"):
        fails(client.get(f"{API}{path}", headers=staff), 403)
        assert client.get(f"{API}{path}").status_code == 401


# --- Delivery -------------------------------------------------------------------------------


def test_push_is_sent_once_with_ids_only(client, db_session, couple, push):
    (him, his), (her, hers) = couple
    ok(register(client, hers))
    ok(send(client, his, her))
    assert deliver(db_session)[DeliveryStatus.SENT] == 1
    assert deliver(db_session)[DeliveryStatus.SENT] == 0
    token, message = push.sent[0]
    assert token == "device-token-1" and len(push.sent) == 1
    assert set(message.data) == {"notification_id", "kind", "deep_link"}
    assert "Rahul" not in message.body


def test_failed_push_is_retried_then_marked_failed(client, db_session, couple, push, monkeypatch):
    (him, his), (her, hers) = couple
    monkeypatch.setattr(get_settings(), "notify_retry_minutes_csv", "1,5")
    ok(register(client, hers))
    ok(send(client, his, her))
    push.fail = httpx.ConnectError("down")
    deliver(db_session)
    log = db_session.scalar(select(NotificationDeliveryLog))
    assert log.status == "queued" and log.attempts == 1 and log.last_error == "ConnectError"
    assert log.next_attempt_at > utc_now()
    assert deliver(db_session)[DeliveryStatus.QUEUED] == 0  # Not due yet.
    for attempts in (2, 3):
        make_due(db_session)
        deliver(db_session)
        db_session.refresh(log)
        assert log.attempts == attempts
    assert log.status == "failed"


def test_dead_tokens_are_forgotten_and_missing_devices_skip(client, db_session, couple, push):
    (him, his), (her, hers) = couple
    ok(send(client, his, her))
    assert deliver(db_session)[DeliveryStatus.SKIPPED] == 1
    assert db_session.scalar(select(NotificationDeliveryLog)).last_error == "no_address"

    other = man(db_session)
    ok(register(client, headers_for(db_session, other.user), token="dead-token-1"))
    push.dead.add("dead-token-1")
    ok(send(client, hers, other))
    deliver(db_session)
    assert db_session.scalars(select(DeviceToken)).all() == []


def test_email_is_sent_when_chosen(client, db_session, couple, monkeypatch):
    (him, his), (her, hers) = couple
    sent = []

    class Sender:
        def send(self, recipient, subject, body):
            sent.append((recipient, subject, body))

    monkeypatch.setattr("app.modules.notifications.service.get_sender", lambda _: Sender())
    ok(
        client.put(
            f"{API}/notification-preferences",
            json={"preferences": [{"kind": "interest_received", "email": True, "push": False}]},
            headers=hers,
        )
    )
    ok(send(client, his, her))
    assert deliver(db_session)[DeliveryStatus.SENT] == 1
    assert sent == [(her.user.email, "New interest", sent[0][2])]
    assert "Rahul" not in sent[0][2]


def test_fcm_provider_signs_in_and_reports_dead_tokens(tmp_path, monkeypatch):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    account = tmp_path / "service-account.json"
    account.write_text(
        json.dumps(
            {
                "client_email": "push@example.iam.gserviceaccount.com",
                "private_key": pem,
                "token_uri": "https://oauth2.example/token",
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(get_settings(), "fcm_project_id", "nissi-test")
    monkeypatch.setattr(get_settings(), "fcm_service_account_file", str(account))
    calls = []

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if request.url.host == "oauth2.example":
            return httpx.Response(200, json={"access_token": "at-1", "expires_in": 3600})
        sent = json.loads(request.content)["message"]
        if sent["token"] == "gone":
            return httpx.Response(
                404,
                json={"error": {"status": "NOT_FOUND", "details": [{"errorCode": "UNREGISTERED"}]}},
            )
        return httpx.Response(200, json={"name": "projects/nissi-test/messages/1"})

    fcm = providers.FcmPush(transport=httpx.MockTransport(handle))
    message = providers.PushMessage("New interest", "A member…", {"kind": "interest_received"})
    fcm.send("good", message)
    fcm.send("good", message)
    with pytest.raises(providers.InvalidToken):
        fcm.send("gone", message)
    token_calls = [call for call in calls if call.url.host == "oauth2.example"]
    assert len(token_calls) == 1  # The access token is reused.
    send_call = calls[1]
    assert send_call.headers["Authorization"] == "Bearer at-1"
    assert "/projects/nissi-test/messages:send" in str(send_call.url)


# --- Dashboard ------------------------------------------------------------------------------


def dashboard(client, headers) -> dict:
    return ok(client.get(f"{API}/dashboard", headers=headers))


def test_dashboard_counts_match_the_lists(client, db_session, couple):
    (him, his), (her, hers) = couple
    other = man(db_session)
    others = headers_for(db_session, other.user)

    empty = dashboard(client, hers)
    assert empty["profile"]["has_profile"] is True and empty["profile"]["status"] == "approved"
    assert empty["interests"] == {"received_pending": 0, "sent_pending": 0}
    assert empty["membership"]["entitlements"]["premium"] is False
    assert empty["verification"]["email_verified"] is True

    ok(send(client, others, her))
    connect(client, his, hers, her)
    ok(client.post(f"{API}/shortlist", json={"profile_id": str(him.id)}, headers=hers))
    for headers in (his, others):
        ok(client.post(f"{API}/profiles/{her.id}/view", headers=headers))
    conversation = ok(start(client, his, her))["id"]
    ok(say(client, his, conversation))
    ok(say(client, his, conversation))

    counts = dashboard(client, hers)
    assert counts["interests"]["received_pending"] == 1
    assert counts["connections"] == 1 and counts["shortlisted"] == 1
    assert counts["profile_views"] == 2 and counts["unread_messages"] == 2
    assert counts["unread_notifications"] == notices(client, hers)[1]["unread"]
    total = client.get(f"{API}/matches/recommended", headers=hers).json()["meta"]["total"]
    assert counts["matches"]["recommended"] == total

    # Blocking takes the member out of every count at once.
    ok(client.post(f"{API}/blocks/{other.id}", headers=hers))
    ok(client.post(f"{API}/blocks/{him.id}", headers=hers))
    after = dashboard(client, hers)
    assert after["interests"]["received_pending"] == 0
    assert after["connections"] == 0 and after["shortlisted"] == 0
    assert after["profile_views"] == 0 and after["unread_messages"] == 0
    assert after["unread_notifications"] == notices(client, hers)[1]["unread"]


def test_dashboard_without_a_profile(client, db_session):
    member = make_user(db_session)
    summary = dashboard(client, headers_for(db_session, member))
    assert summary["profile"] == {
        "has_profile": False,
        "profile_id": None,
        "status": None,
        "completion": 0,
    }
    assert summary["matches"] == {"recommended": 0, "new": 0}
