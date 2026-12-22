"""Membership plans, purchases, webhooks, entitlements, coupons and refunds."""

import hashlib
import hmac
import json
import uuid
from datetime import timedelta

import httpx
import pytest
from sqlalchemy import select, update
from sqlalchemy.exc import DBAPIError

from app.core.config import Settings, get_settings
from app.db.base import utc_now
from app.modules.billing import entitlements
from app.modules.billing.models import (
    Payment,
    PaymentOrder,
    PaymentWebhook,
    UserSubscription,
)
from app.modules.billing.providers import (
    InvalidSignature,
    MockProvider,
    ProviderPayment,
    RazorpayProvider,
)
from app.modules.billing.service import add_months
from app.modules.moderation.models import AuditLog
from app.modules.profiles.models import Audience
from app.modules.users.models import RoleName
from app.modules.users.repository import UserRepository
from tests.test_chat import say, start
from tests.test_connections import connect, fails, man, ok, send, woman
from tests.test_discovery import code, listed
from tests.test_profiles import headers_for, make_user

API = "/api/v1"
GOLD = {"advanced_search": True, "visibility_boost": True, "interests_per_day": 0}


@pytest.fixture
def finance(db_session):
    staff = make_user(db_session, RoleName.FINANCE_STAFF)
    return staff, headers_for(db_session, staff)


@pytest.fixture
def couple(db_session):
    him, her = man(db_session), woman(db_session)
    return (him, headers_for(db_session, him.user)), (her, headers_for(db_session, her.user))


def created(response):
    assert response.status_code == 201, response.text
    return response.json()["data"]


def make_plan(client, headers, features=None, prices=((1, 49_900), (3, 129_900)), code_=None):
    """An active plan with the given prices, made through the staff API."""
    plan = created(
        client.post(
            f"{API}/admin/plans",
            json={
                "code": code_ or f"gold-{uuid.uuid4().hex[:6]}",
                "name": "Gold",
                "features": features or GOLD,
            },
            headers=headers,
        )
    )
    for months, amount in prices:
        plan = ok(
            client.post(
                f"{API}/admin/plans/{plan['id']}/prices",
                json={"duration_months": months, "amount_paise": amount},
                headers=headers,
            )
        )
    return ok(
        client.patch(f"{API}/admin/plans/{plan['id']}", json={"is_active": True}, headers=headers)
    )


def price_id(plan, months=1) -> str:
    return next(
        p["id"] for p in plan["prices"] if p["duration_months"] == months and p["is_active"]
    )


def order(client, headers, plan, months=1, **extra):
    return client.post(
        f"{API}/payments/orders",
        json={"plan_price_id": price_id(plan, months)} | extra,
        headers=headers,
    )


def checkout(client, headers, order_id, succeed=True):
    return ok(
        client.post(
            f"{API}/payments/orders/{order_id}/mock-checkout",
            json={"succeed": succeed},
            headers=headers,
        )
    )


def verify(client, headers, order_id, paid):
    return client.post(
        f"{API}/payments/verify", json={"order_id": order_id, **paid}, headers=headers
    )


def buy(client, headers, plan, months=1, **extra):
    placed = created(order(client, headers, plan, months, **extra))
    return ok(verify(client, headers, placed["id"], checkout(client, headers, placed["id"])))


def mine(client, headers):
    return ok(client.get(f"{API}/subscriptions/me", headers=headers))


def webhook(client, payload: dict, signature: str | None = None):
    body = json.dumps(payload).encode()
    return client.post(
        f"{API}/webhooks/mock",
        content=body,
        headers={
            "X-Mock-Signature": signature or MockProvider().sign_webhook(body),
            "Content-Type": "application/json",
        },
    )


# --- Plans ----------------------------------------------------------------------------------


def test_only_finance_staff_configure_plans_and_every_change_is_audited(
    client, db_session, finance, couple
):
    staff, staff_headers = finance
    (_, his), _ = couple
    support = make_user(db_session, RoleName.SUPPORT_STAFF)
    for headers in (his, headers_for(db_session, support)):
        assert client.get(f"{API}/admin/plans", headers=headers).status_code == 403

    plan = created(
        client.post(
            f"{API}/admin/plans",
            json={"code": "Gold", "name": "Gold", "features": {"chat": True}},
            headers=staff_headers,
        )
    )
    assert plan["code"] == "gold" and plan["is_active"] is False
    fails(
        client.post(
            f"{API}/admin/plans",
            json={"code": "gold", "name": "Again", "features": {}},
            headers=staff_headers,
        ),
        409,
    )
    fails(
        client.post(
            f"{API}/admin/plans/{plan['id']}/prices",
            json={"duration_months": 2, "amount_paise": 10_000},
            headers=staff_headers,
        ),
        422,
    )
    first = ok(
        client.post(
            f"{API}/admin/plans/{plan['id']}/prices",
            json={"duration_months": 1, "amount_paise": 49_900},
            headers=staff_headers,
        )
    )
    # A new price for the same duration replaces the old one, which stays on record.
    second = ok(
        client.post(
            f"{API}/admin/plans/{plan['id']}/prices",
            json={"duration_months": 1, "amount_paise": 59_900},
            headers=staff_headers,
        )
    )
    assert [(p["amount_paise"], p["is_active"]) for p in second["prices"]] == [
        (49_900, False),
        (59_900, True),
    ]
    old = first["prices"][0]["id"]
    fails(
        client.patch(
            f"{API}/admin/plans/prices/{old}", json={"is_active": True}, headers=staff_headers
        ),
        409,
    )

    # Members see a plan only once it is switched on and has a price.
    assert ok(client.get(f"{API}/plans", headers=his))["plans"] == []
    ok(
        client.patch(
            f"{API}/admin/plans/{plan['id']}", json={"is_active": True}, headers=staff_headers
        )
    )
    catalogue = ok(client.get(f"{API}/plans", headers=his))
    assert [p["prices"][0]["amount_paise"] for p in catalogue["plans"]] == [59_900]
    assert catalogue["free"]["interests_per_day"] == get_settings().interest_daily_limit
    assert catalogue["free"]["chat"] is True and catalogue["free"]["advanced_search"] is False

    actions = db_session.scalars(
        select(AuditLog.action)
        .where(AuditLog.actor_user_id == staff.id)
        .order_by(AuditLog.created_at)
    ).all()
    assert actions == [
        "plan.created",
        "plan.price_added",
        "plan.price_added",
        "plan.updated",
    ]


# --- Buying ---------------------------------------------------------------------------------


def test_a_verified_payment_unlocks_the_plan_once(client, db_session, finance, couple):
    _, staff = finance
    (him, his), _ = couple
    plan = make_plan(client, staff)
    assert mine(client, his)["entitlements"]["premium"] is False

    # The member cannot name a price: the server sets it.
    fails(order(client, his, plan, amount_paise=100), 422)
    placed = created(order(client, his, plan))
    assert placed["payable_paise"] == 49_900 and placed["status"] == "created"
    assert placed["provider"] == "mock" and placed["provider_order_id"].startswith("mock_order_")

    paid = checkout(client, his, placed["id"])
    result = ok(verify(client, his, placed["id"], paid))
    assert result["status"] == "paid" and result["order"]["status"] == "paid"
    assert result["subscription"]["state"] == "active"

    # The same result again, or the provider's webhook for it, changes nothing.
    again = ok(verify(client, his, placed["id"], paid))
    assert again["subscription"]["id"] == result["subscription"]["id"]
    event = {
        "event_id": "evt_1",
        "event": "payment.captured",
        "payment_id": paid["provider_payment_id"],
    }
    assert ok(webhook(client, event))["outcome"] == "processed"
    assert ok(webhook(client, event))["outcome"] == "duplicate"
    assert db_session.scalar(select(Payment).where(Payment.user_id == him.user_id)) is not None
    assert len(db_session.scalars(select(UserSubscription)).all()) == 1

    me = mine(client, his)
    assert me["entitlements"]["premium"] and me["entitlements"]["advanced_search"]
    assert me["entitlements"]["interests_per_day"] == 0
    assert [s["plan_name"] for s in me["current"]] == ["Gold"]

    history = ok(client.get(f"{API}/payments/history", headers=his))
    assert len(history) == 1 and history[0]["invoice_number"].startswith("NM-INV-")
    invoice = ok(client.get(f"{API}/payments/{history[0]['id']}/invoice", headers=his))
    assert invoice["total_paise"] == 49_900
    assert invoice["taxable_paise"] + invoice["tax_paise"] == 49_900
    assert invoice["tax_paise"] == 49_900 - round(49_900 * 100 / 118)
    assert invoice["profile_code"] == code(him)


def test_forged_failed_and_foreign_payments_unlock_nothing(client, db_session, finance, couple):
    _, staff = finance
    (_, his), (_, hers) = couple
    plan = make_plan(client, staff)
    placed = created(order(client, his, plan))
    paid = checkout(client, his, placed["id"])

    fails(verify(client, his, placed["id"], paid | {"signature": "0" * 64}), 422)
    # Another member cannot use or even see the order.
    fails(verify(client, hers, placed["id"], paid), 404)
    fails(client.get(f"{API}/payments/orders/{placed['id']}", headers=hers), 404)

    # A payment made for a different order does not pay for this one.
    other = created(order(client, his, plan))
    fails(verify(client, his, other["id"], paid), 422)

    declined = created(order(client, his, plan))
    refused = checkout(client, his, declined["id"], succeed=False)
    result = ok(verify(client, his, declined["id"], refused))
    assert result["status"] == "failed" and result["subscription"] is None
    assert (
        ok(client.get(f"{API}/payments/orders/{declined['id']}", headers=his))["status"] == "failed"
    )

    webhook_paid = {
        "event_id": "evt_forged",
        "event": "payment.captured",
        "payment_id": "mock_pay_x",
    }
    fails(webhook(client, webhook_paid, signature="f" * 64), 422)
    assert mine(client, his)["entitlements"]["premium"] is False
    assert db_session.scalars(select(Payment)).all() == []


def test_a_payment_for_the_wrong_amount_unlocks_nothing(client, finance, couple, monkeypatch):
    _, staff = finance
    (_, his), _ = couple
    plan = make_plan(client, staff)
    placed = created(order(client, his, plan))
    paid = checkout(client, his, placed["id"])
    real = MockProvider.fetch_payment

    def short(self, payment_id):
        found = real(self, payment_id)
        return ProviderPayment(**(found.__dict__ | {"amount_paise": 100}))

    monkeypatch.setattr(MockProvider, "fetch_payment", short)
    result = ok(verify(client, his, placed["id"], paid))
    assert result["status"] == "failed" and result["order"]["failure_reason"] == "amount_mismatch"
    assert mine(client, his)["entitlements"]["premium"] is False


def test_the_webhook_alone_activates_the_plan(client, db_session, finance, couple):
    _, staff = finance
    (_, his), _ = couple
    plan = make_plan(client, staff)
    placed = created(order(client, his, plan))
    paid = checkout(client, his, placed["id"])
    pending = ok(client.get(f"{API}/payments/orders/{placed['id']}", headers=his))
    assert pending["status"] == "pending"

    event = {
        "event_id": "evt_hook",
        "event": "payment.captured",
        "payment_id": paid["provider_payment_id"],
    }
    assert ok(webhook(client, event))["outcome"] == "processed"
    done = ok(client.get(f"{API}/payments/orders/{placed['id']}", headers=his))
    assert done["status"] == "paid" and done["subscription"]["state"] == "active"
    # The app's report afterwards finds it already done.
    assert ok(verify(client, his, placed["id"], paid))["subscription"] == done["subscription"]
    row = db_session.scalar(select(PaymentWebhook).where(PaymentWebhook.event_id == "evt_hook"))
    assert row.outcome == "processed" and row.provider_payment_id == paid["provider_payment_id"]


def test_purchases_are_refused_when_payments_are_off(client, finance, couple, monkeypatch):
    _, staff = finance
    (_, his), _ = couple
    plan = make_plan(client, staff)
    monkeypatch.setattr(get_settings(), "payment_provider", "disabled")
    fails(order(client, his, plan), 503)


def test_orders_per_hour_are_limited(client, finance, couple, monkeypatch):
    _, staff = finance
    (_, his), _ = couple
    plan = make_plan(client, staff)
    monkeypatch.setattr(get_settings(), "payment_orders_per_hour", 1)
    created(order(client, his, plan))
    fails(order(client, his, plan), 429)


# --- Membership periods ----------------------------------------------------------------------


def test_renewal_continues_and_expiry_needs_no_job(client, db_session, finance, couple):
    _, staff = finance
    (him, his), _ = couple
    plan = make_plan(client, staff)
    first = buy(client, his, plan)["subscription"]
    second = buy(client, his, plan, months=3)["subscription"]
    assert second["state"] == "upcoming" and second["starts_at"] == first["ends_at"]

    subscriptions = db_session.scalars(
        select(UserSubscription).order_by(UserSubscription.starts_at)
    ).all()
    for subscription in subscriptions:
        subscription.starts_at -= timedelta(days=400)
        subscription.ends_at -= timedelta(days=400)
    db_session.commit()
    me = mine(client, his)
    assert me["entitlements"]["premium"] is False and me["current"] == []
    assert {s["state"] for s in me["history"]} == {"expired"}
    fails(
        client.get(f"{API}/discovery/profiles", params={"diets": "vegetarian"}, headers=his),
        403,
        "PLAN_REQUIRED",
    )


def test_a_plan_bought_keeps_its_features_when_staff_change_the_plan(
    client, db_session, finance, couple
):
    _, staff = finance
    (him, his), _ = couple
    plan = make_plan(client, staff)
    buy(client, his, plan)
    ok(
        client.patch(
            f"{API}/admin/plans/{plan['id']}",
            json={"features": {"chat": True}},
            headers=staff,
        )
    )
    assert entitlements.for_user(db_session, him.user_id).advanced_search is True


def test_add_months_keeps_the_end_of_the_month():
    start = utc_now().replace(year=2027, month=1, day=31)
    assert add_months(start, 1).date().isoformat() == "2027-02-28"
    assert add_months(start, 12).date().isoformat() == "2028-01-31"


# --- What a plan unlocks --------------------------------------------------------------------


def test_advanced_filters_need_the_plan(client, db_session, finance, couple):
    _, staff = finance
    (_, his), _ = couple
    params = {"income_ranges": "5_to_10_lakh"}
    fails(client.get(f"{API}/discovery/profiles", params=params, headers=his), 403, "PLAN_REQUIRED")
    fails(
        client.post(
            f"{API}/saved-searches",
            json={"name": "Income", "filters": {"diets": ["vegetarian"]}},
            headers=his,
        ),
        403,
        "PLAN_REQUIRED",
    )
    # Ordinary filters stay free.
    ok(client.get(f"{API}/discovery/profiles", params={"religions": "Christian"}, headers=his))
    buy(client, his, make_plan(client, staff))
    ok(client.get(f"{API}/discovery/profiles", params=params, headers=his))


def test_boosted_members_come_first_in_search(client, db_session, finance):
    _, staff = finance
    viewer = man(db_session)
    viewer_headers = headers_for(db_session, viewer.user)
    newer = woman(db_session)
    boosted = listed(db_session, gender="female", approved_days_ago=20)
    boosted_headers = headers_for(db_session, boosted.user)
    found = ok(client.get(f"{API}/discovery/profiles", headers=viewer_headers))
    assert [card["profile_id"] for card in found] == [code(newer), code(boosted)]

    buy(client, boosted_headers, make_plan(client, staff))
    found = ok(client.get(f"{API}/discovery/profiles", headers=viewer_headers))
    assert [card["profile_id"] for card in found] == [code(boosted), code(newer)]


def test_plans_never_override_privacy_or_consent(client, db_session, finance, couple, monkeypatch):
    _, staff = finance
    (him, his), (her, hers) = couple
    monkeypatch.setattr(get_settings(), "free_plan_features_csv", "")
    her.user.phone = "+919800000002"
    db_session.commit()

    # Not connected: no plan helps.
    paid_plan = make_plan(client, staff, features={"chat": True, "contact_access": True})
    fails(client.get(f"{API}/profiles/{her.id}/contact", headers=his), 403, "NOT_CONNECTED")
    connect(client, his, hers, her)

    # Connected, but the free tier has neither chat nor contact access here.
    fails(client.get(f"{API}/profiles/{her.id}/contact", headers=his), 403, "PLAN_REQUIRED")
    fails(start(client, his, her), 403, "PLAN_REQUIRED")
    buy(client, his, paid_plan)
    assert (
        ok(client.get(f"{API}/profiles/{her.id}/contact", headers=his))["phone"] == "+919800000002"
    )
    conversation = ok(start(client, his, her))
    ok(say(client, his, conversation["id"]))
    # She can read what he wrote, but needs a plan to answer.
    messages = ok(client.get(f"{API}/conversations/{conversation['id']}/messages", headers=hers))
    assert [m["body"] for m in messages] == ["Hello"]
    fails(say(client, hers, conversation["id"]), 403, "PLAN_REQUIRED")

    # Her privacy choice wins over his plan.
    her.privacy.contact_visibility = Audience.NOBODY
    db_session.commit()
    fails(client.get(f"{API}/profiles/{her.id}/contact", headers=his), 403, "NOT_SHARED")


def test_the_plan_sets_the_daily_interest_limit(client, db_session, finance, monkeypatch):
    _, staff = finance
    monkeypatch.setattr(get_settings(), "interest_daily_limit", 1)
    sender = man(db_session)
    headers = headers_for(db_session, sender.user)
    first, second, third = woman(db_session), woman(db_session), woman(db_session)
    ok(send(client, headers, first))
    fails(send(client, headers, second), 403, "INTEREST_LIMIT_REACHED")

    buy(client, headers, make_plan(client, staff, features={"interests_per_day": 3}))
    ok(send(client, headers, second))
    ok(send(client, headers, third))
    assert entitlements.for_user(db_session, sender.user_id).interests_per_day == 3


# --- Coupons --------------------------------------------------------------------------------


def coupon(client, headers, **fields):
    body = {"code": "WELCOME10", "kind": "percent", "value": 10} | fields
    return client.post(f"{API}/admin/coupons", json=body, headers=headers)


def test_coupons_discount_once_per_member_and_within_their_limits(
    client, db_session, finance, couple
):
    _, staff = finance
    (_, his), (_, hers) = couple
    plan = make_plan(client, staff)
    made = created(coupon(client, staff, max_redemptions=1))
    fails(coupon(client, staff), 409)
    fails(coupon(client, staff, code="TOOMUCH", value=101), 422)

    placed = created(order(client, his, plan, coupon_code="welcome10"))
    assert (placed["discount_paise"], placed["payable_paise"]) == (4_990, 44_910)
    ok(verify(client, his, placed["id"], checkout(client, his, placed["id"])))
    fails(order(client, his, plan, coupon_code="WELCOME10"), 422)
    # Its one use is taken.
    fails(order(client, hers, plan, coupon_code="WELCOME10"), 422)
    coupons = ok(client.get(f"{API}/admin/coupons", headers=staff))
    assert coupons[0]["id"] == made["id"] and coupons[0]["redemptions"] == 1

    created(coupon(client, staff, code="FREEBIE", kind="amount", value=49_900))
    fails(order(client, hers, plan, coupon_code="FREEBIE"), 422)
    off = created(coupon(client, staff, code="OFF", kind="amount", value=900))
    ok(client.patch(f"{API}/admin/coupons/{off['id']}", json={"is_active": False}, headers=staff))
    fails(order(client, hers, plan, coupon_code="OFF"), 422)


# --- Refunds and cancellation ---------------------------------------------------------------


def refund(client, headers, payment_id, **body):
    return client.post(
        f"{API}/admin/payments/{payment_id}/refunds",
        json={"reason": "Asked within a week"} | body,
        headers=headers,
    )


def test_refunds_are_controlled_and_a_full_refund_ends_the_plan(
    client, db_session, finance, couple
):
    staff_user, staff = finance
    (him, his), _ = couple
    buy(client, his, make_plan(client, staff))
    report = client.get(f"{API}/admin/payments", headers=staff)
    payment = ok(report)[0]
    assert report.json()["meta"]["summary"]["collected_paise"] == 49_900
    fails(refund(client, his, payment["id"]), 403)
    fails(refund(client, staff, payment["id"], amount_paise=50_000), 422)

    partial = ok(refund(client, staff, payment["id"], amount_paise=10_000))
    assert partial["refunded_paise"] == 10_000 and partial["subscription_status"] == "active"
    full = ok(refund(client, staff, payment["id"]))
    assert full["refunded_paise"] == 49_900 and full["subscription_status"] == "refunded"
    fails(refund(client, staff, payment["id"]), 409)
    assert mine(client, his)["entitlements"]["premium"] is False
    summary = client.get(f"{API}/admin/payments", headers=staff).json()["meta"]["summary"]
    assert summary["net_paise"] == 0

    audits = db_session.scalars(
        select(AuditLog).where(AuditLog.action == "payment.refunded").order_by(AuditLog.created_at)
    ).all()
    assert [a.details["amount_paise"] for a in audits] == [10_000, 39_900]
    assert all(a.actor_user_id == staff_user.id for a in audits)


def test_staff_can_end_a_membership_without_a_refund(client, finance, couple):
    _, staff = finance
    (_, his), _ = couple
    subscription = buy(client, his, make_plan(client, staff))["subscription"]
    path = f"{API}/admin/subscriptions/{subscription['id']}/cancel"
    ended = ok(client.post(path, json={"reason": "Misuse of chat"}, headers=staff))
    assert ended["state"] == "cancelled"
    fails(client.post(path, json={"reason": "Again"}, headers=staff), 409)
    assert mine(client, his)["entitlements"]["premium"] is False


def test_payments_cannot_be_changed_but_survive_account_erasure(
    client, db_session, finance, couple
):
    _, staff = finance
    (him, his), _ = couple
    buy(client, his, make_plan(client, staff))
    payment = db_session.scalar(select(Payment))
    with pytest.raises(DBAPIError), db_session.begin_nested():
        db_session.execute(update(Payment).values(amount_paise=1))
    with pytest.raises(DBAPIError), db_session.begin_nested():
        db_session.execute(Payment.__table__.delete())

    payment_id, user_id = payment.id, him.user_id
    db_session.expunge_all()
    UserRepository(db_session).erase(user_id)
    db_session.commit()
    kept = db_session.get(Payment, payment_id)
    assert kept is not None and kept.user_id is None and kept.invoice.user_id is None
    assert db_session.scalar(select(PaymentOrder)).user_id is None
    assert db_session.scalars(select(UserSubscription)).all() == []


# --- Providers and configuration -------------------------------------------------------------


def _settings(**overrides) -> Settings:
    values = {
        "DATABASE_URL": "postgresql://x/y",
        "REDIS_URL": "redis://x",
        "JWT_SECRET": "j" * 40,
        "VERIFICATION_ENCRYPTION_KEY": "v" * 40,
    } | overrides
    return Settings(_env_file=None, **values)


def test_configuration_refuses_unsafe_payment_settings():
    with pytest.raises(ValueError, match="development mock"):
        _settings(
            APP_ENV="production",
            CORS_ALLOW_ORIGINS="https://admin.example.com",
            SMS_PROVIDER="disabled",
            EMAIL_PROVIDER="smtp",
            CHAT_ATTACHMENT_SCANNER="disabled",
            PAYMENT_PROVIDER="mock",
        )
    with pytest.raises(ValueError, match="RAZORPAY_KEY_ID"):
        _settings(PAYMENT_PROVIDER="razorpay", RAZORPAY_KEY_ID="rzp_test_1")
    with pytest.raises(ValueError, match="FREE_PLAN_FEATURES"):
        _settings(FREE_PLAN_FEATURES="chat,interests_per_day")
    with pytest.raises(ValueError, match="PLAN_DURATIONS"):
        _settings(PLAN_DURATIONS="1,three")


@pytest.fixture
def razorpay(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "razorpay_key_id", "rzp_test_key")
    monkeypatch.setattr(settings, "razorpay_key_secret", type(settings.jwt_secret)("key-secret"))
    monkeypatch.setattr(
        settings, "razorpay_webhook_secret", type(settings.jwt_secret)("hook-secret")
    )
    calls: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if request.url.path.endswith("/orders"):
            return httpx.Response(200, json={"id": "order_123"})
        return httpx.Response(
            200,
            json={
                "id": "pay_1",
                "order_id": "order_123",
                "amount": 49_900,
                "currency": "INR",
                "status": "captured",
                "method": "upi",
            },
        )

    return RazorpayProvider(transport=httpx.MockTransport(answer)), calls


def _hmac(secret: str, message: bytes) -> str:
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def test_razorpay_signatures_and_payment_lookup(razorpay):
    provider, calls = razorpay
    assert provider.create_order("receipt-1", 49_900, "INR") == "order_123"
    assert json.loads(calls[0].content) == {
        "amount": 49_900,
        "currency": "INR",
        "receipt": "receipt-1",
    }
    assert calls[0].headers["authorization"].startswith("Basic ")

    provider.check_signature("order_123", "pay_1", _hmac("key-secret", b"order_123|pay_1"))
    with pytest.raises(InvalidSignature):
        provider.check_signature("order_123", "pay_2", _hmac("key-secret", b"order_123|pay_1"))
    assert provider.fetch_payment("pay_1").captured

    body = json.dumps(
        {
            "event": "payment.captured",
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_1",
                        "order_id": "order_123",
                        "amount": 49_900,
                        "currency": "INR",
                        "status": "captured",
                        "email": "payer@example.com",
                    }
                }
            },
        }
    ).encode()
    headers = {"x-razorpay-event-id": "evt_9", "x-razorpay-signature": _hmac("hook-secret", body)}
    event = provider.parse_webhook(body, headers)
    assert (event.event_id, event.payment.provider_order_id) == ("evt_9", "order_123")
    with pytest.raises(InvalidSignature):
        provider.parse_webhook(body + b" ", headers)


def test_unconfigured_razorpay_webhooks_are_refused(client):
    body = b'{"event": "payment.captured"}'
    response = client.post(
        f"{API}/webhooks/razorpay",
        content=body,
        headers={"X-Razorpay-Signature": _hmac("", body), "X-Razorpay-Event-Id": "evt_x"},
    )
    assert response.status_code == 503
    assert client.post(f"{API}/webhooks/paypal", content=b"{}").status_code == 404
