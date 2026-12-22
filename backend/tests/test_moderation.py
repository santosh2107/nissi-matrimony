"""Reports, suspension, audit log, account erasure, and privacy rules across modules."""

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.core.storage import get_media_storage
from app.db.base import utc_now
from app.modules.chat import attachments
from app.modules.chat.models import Conversation, MessageAttachment
from app.modules.moderation import retention
from app.modules.moderation import service as moderation_service
from app.modules.moderation.models import AuditLog, ModerationAction, ReportCategory
from app.modules.profiles import media
from app.modules.profiles.models import Profile, ProfilePhoto
from app.modules.users.models import AccountDeletionRequest, RoleName, User, UserStatus
from tests.test_chat import say, start, upload
from tests.test_connections import connect, fails, man, ok, search_codes, send, woman
from tests.test_discovery import code
from tests.test_profiles import headers_for, make_user, photo_bytes

API = "/api/v1"


@pytest.fixture
def support(db_session):
    staff = make_user(db_session, RoleName.SUPPORT_STAFF)
    return staff, headers_for(db_session, staff)


@pytest.fixture
def couple(db_session):
    him, her = man(db_session), woman(db_session)
    return (him, headers_for(db_session, him.user)), (her, headers_for(db_session, her.user))


@pytest.fixture
def ended(monkeypatch):
    """Members whose live chat connections were told to close."""
    seen: list[uuid.UUID] = []
    monkeypatch.setattr(
        moderation_service.realtime, "end_sessions", lambda _redis, user_id: seen.append(user_id)
    )
    return seen


def report(client, headers, profile, reason="fake_profile"):
    return client.post(
        f"{API}/reports", json={"profile_id": str(profile.id), "reason": reason}, headers=headers
    )


def queue(client, headers, **params):
    response = client.get(f"{API}/admin/reports", params=params, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["data"]


def resolve(client, headers, kind, report_id, resolution, note="Checked the profile"):
    return client.post(
        f"{API}/admin/reports/{kind}/{report_id}/resolve",
        json={"resolution": resolution, "note": note},
        headers=headers,
    )


# --- Report categories ---------------------------------------------------------------


def test_categories_come_from_the_table(client, db_session, couple):
    (_, his), (her, _) = couple
    categories = ok(client.get(f"{API}/reports/categories", headers=his))
    assert [c["code"] for c in categories][:2] == ["fake_profile", "inappropriate_content"]
    assert categories[0]["label"] == "Fake profile"

    db_session.get(ReportCategory, "scam").is_active = False
    db_session.add(ReportCategory(code="spam_messages", label="Spam messages", for_profiles=False))
    db_session.commit()
    profile_codes = [
        c["code"] for c in ok(client.get(f"{API}/reports/categories?kind=profile", headers=his))
    ]
    assert "scam" not in profile_codes and "spam_messages" not in profile_codes
    fails(report(client, his, her, "scam"), 422)
    fails(report(client, his, her, "spam_messages"), 422)
    ok(report(client, his, her, "other"))


# --- Staff report handling -----------------------------------------------------------


def test_only_support_staff_and_admins_handle_reports(client, db_session, couple, support):
    (_, his), (her, hers) = couple
    ok(report(client, his, her))
    reviewer = headers_for(db_session, make_user(db_session, RoleName.VERIFICATION_STAFF))
    for headers in (his, hers, reviewer):
        fails(client.get(f"{API}/admin/reports", headers=headers), 403)
    admin = headers_for(db_session, make_user(db_session, RoleName.SUPER_ADMIN))
    for headers in (support[1], admin):
        assert len(queue(client, headers)) == 1


def test_many_reporters_flag_a_member(client, db_session, couple, support, monkeypatch):
    (_, his), (her, _) = couple
    _, staff = support
    monkeypatch.setattr(get_settings(), "report_flag_threshold", 2)
    ok(report(client, his, her))
    item = queue(client, staff)[0]
    assert item["open_reporters"] == 1 and item["flagged"] is False
    assert (
        item["reported"]["profile_id"] == code(her) and item["category"]["code"] == "fake_profile"
    )

    other = man(db_session)
    ok(report(client, headers_for(db_session, other.user), her, "scam"))
    assert {i["flagged"] for i in queue(client, staff)} == {True}


def test_suspending_from_a_report_hides_the_member_everywhere(
    client, db_session, couple, support, ended
):
    (him, his), (her, hers) = couple
    _, staff = support
    connect(client, his, hers, her)
    conversation_id = ok(start(client, his, her))["id"]
    report_id = ok(report(client, his, her))["id"]

    ok(client.post(f"{API}/admin/reports/profile/{report_id}/assign", headers=staff))
    fails(resolve(client, staff, "profile", report_id, "suspend", note="bad"), 422)
    handled = ok(resolve(client, staff, "profile", report_id, "suspend", "Fake photos"))
    assert handled["status"] == "resolved" and handled["resolution"] == "suspend"
    assert handled["reported"]["status"] == "suspended"
    assert [a["action"] for a in handled["member_history"]] == ["suspend"]
    assert ended == [her.user_id]
    fails(resolve(client, staff, "profile", report_id, "dismiss"), 409)

    # Her session is revoked; she is gone from search, profile, interests and chat.
    fails(client.get(f"{API}/users/me", headers=hers), 401)
    assert code(her) not in search_codes(client, his)
    fails(client.get(f"{API}/profiles/{her.id}", headers=his), 404)
    assert send(client, his, her).status_code in (403, 404, 409)
    fails(say(client, his, conversation_id), 403, "MEMBER_UNAVAILABLE")
    recommended = ok(client.get(f"{API}/matches/recommended", headers=his))
    assert code(her) not in [card["profile_id"] for card in recommended]

    actions = set(db_session.scalars(select(AuditLog.action)).all())
    assert {"report.assigned", "report.resolved", "member.suspended"} <= actions

    # Reinstating brings her back; she signs in again.
    ok(
        client.post(
            f"{API}/admin/members/{her.user_id}/reinstate",
            json={"reason": "Identity confirmed by phone"},
            headers=staff,
        )
    )
    assert code(her) in search_codes(client, his)
    history = ok(client.get(f"{API}/admin/members/{her.user_id}/moderation", headers=staff))
    assert [a["action"] for a in history["actions"]] == ["reinstate", "suspend"]


def test_warn_dismiss_and_direct_suspension(client, db_session, couple, support, ended):
    (him, his), (her, hers) = couple
    _, staff = support
    first = ok(report(client, his, her))["id"]
    assert ok(resolve(client, staff, "profile", first, "dismiss"))["status"] == "dismissed"
    second = ok(report(client, his, her, "scam"))["id"]
    ok(resolve(client, staff, "profile", second, "warn", "Do not ask members for money"))
    warning = db_session.scalar(select(ModerationAction))
    assert warning.action == "warn" and warning.report_id == uuid.UUID(second)
    assert db_session.get(User, her.user_id).status == UserStatus.ACTIVE

    path = f"{API}/admin/members/{him.user_id}"
    ok(client.post(f"{path}/suspend", json={"reason": "Abusive messages"}, headers=staff))
    fails(client.post(f"{path}/suspend", json={"reason": "Again please"}, headers=staff), 409)
    assert ended == [him.user_id]
    # Staff accounts are not suspended here.
    other_staff = make_user(db_session, RoleName.SUPPORT_STAFF)
    fails(
        client.post(
            f"{API}/admin/members/{other_staff.id}/suspend",
            json={"reason": "Not allowed"},
            headers=staff,
        ),
        404,
    )


def test_conversation_reports_and_logged_message_reads(client, db_session, couple, support):
    (him, his), (her, hers) = couple
    staff_user, staff = support
    connect(client, his, hers, her)
    conversation_id = ok(start(client, his, her))["id"]
    ok(say(client, his, conversation_id, "Send me money"))
    ok(say(client, hers, conversation_id, "No"))
    ok(
        client.post(
            f"{API}/conversations/{conversation_id}/report",
            json={"reason": "scam"},
            headers=hers,
        )
    )
    item = queue(client, staff, kind="conversation")[0]
    assert item["reported"]["user_id"] == str(him.user_id)
    assert item["reporter"]["user_id"] == str(her.user_id)
    assert item["open_reporters"] == 1

    detail = ok(client.get(f"{API}/admin/reports/conversation/{item['id']}", headers=staff))
    assert detail["conversation_id"] == conversation_id
    assert not db_session.scalars(
        select(AuditLog).where(AuditLog.action == "report.messages_viewed")
    ).all()
    messages = ok(
        client.get(f"{API}/admin/reports/conversation/{item['id']}/messages", headers=staff)
    )
    assert [(m["body"], m["from_reporter"]) for m in messages] == [
        ("Send me money", False),
        ("No", True),
    ]
    read = db_session.scalar(select(AuditLog).where(AuditLog.action == "report.messages_viewed"))
    assert read.actor_user_id == staff_user.id and "Send me money" not in str(read.details)
    ok(resolve(client, staff, "conversation", item["id"], "no_action"))


def test_audit_log_is_for_super_admins(client, db_session, couple, support):
    (_, his), (her, _) = couple
    _, staff = support
    report_id = ok(report(client, his, her))["id"]
    ok(resolve(client, staff, "profile", report_id, "dismiss"))
    fails(client.get(f"{API}/admin/audit-logs", headers=staff), 403)
    admin = headers_for(db_session, make_user(db_session, RoleName.SUPER_ADMIN))
    response = client.get(
        f"{API}/admin/audit-logs", params={"action": "report.resolved"}, headers=admin
    )
    entries = response.json()["data"]
    assert response.json()["meta"]["total"] == 1
    assert entries[0]["target_id"] == report_id and entries[0]["details"]["resolution"] == "dismiss"


def test_profile_decisions_are_audited(client, db_session, manual_approval_member):
    profile, reviewer = manual_approval_member
    ok(
        client.post(
            f"{API}/admin/profiles/{profile.id}/reject",
            json={"reason": "Add a clear photo"},
            headers=reviewer,
        )
    )
    entry = db_session.scalar(select(AuditLog).where(AuditLog.action == "profile.rejected"))
    assert entry.target_id == str(profile.id) and entry.details == {"reason": "Add a clear photo"}


@pytest.fixture
def manual_approval_member(db_session):
    profile = woman(db_session, status="pending_approval")
    reviewer = headers_for(db_session, make_user(db_session, RoleName.VERIFICATION_STAFF))
    return profile, reviewer


# --- Account deletion and erasure ----------------------------------------------------


def test_closed_accounts_are_erased_after_the_waiting_period(client, db_session, couple, support):
    (him, his), (her, hers) = couple
    _, staff = support
    connect(client, his, hers, her)
    conversation_id = ok(start(client, his, her))["id"]
    ok(upload(client, hers, conversation_id, photo_bytes()))
    ok(
        client.post(
            f"{API}/profiles/me/photos",
            files={"file": ("p.jpg", photo_bytes(), "image/jpeg")},
            headers=hers,
        )
    )
    ok(report(client, his, her))
    photo = db_session.scalar(select(ProfilePhoto).where(ProfilePhoto.profile_id == her.id))
    attachment = db_session.scalar(select(MessageAttachment))
    keys = media.all_storage_keys(photo) + [
        attachments.storage_key(attachment, variant) for variant in attachments.Variant
    ]
    storage = get_media_storage()
    assert all(storage.read(key) for key in keys)

    closed = ok(client.delete(f"{API}/users/me", headers=hers))
    days = get_settings().account_erasure_after_days
    request = db_session.scalar(
        select(AccountDeletionRequest).where(AccountDeletionRequest.user_id == her.user_id)
    )
    assert request.status == "pending" and closed["erase_after"]
    pending = ok(client.get(f"{API}/admin/deletion-requests", headers=staff))
    assert [item["user_id"] for item in pending] == [str(her.user_id)]

    user_id, profile_id, request_id = her.user_id, her.id, request.id
    assert retention.erase_due_accounts(db_session, storage) == 0
    later = utc_now() + timedelta(days=days, hours=1)
    assert retention.erase_due_accounts(db_session, storage, later) == 1
    # The rows went in one SQL delete, so forget the objects this session loaded.
    db_session.expunge_all()
    assert db_session.get(User, user_id) is None
    assert db_session.get(Profile, profile_id) is None
    assert db_session.get(Conversation, uuid.UUID(conversation_id)) is None
    assert not any(storage.read(key) for key in keys)
    request = db_session.get(AccountDeletionRequest, request_id)
    assert request.status == "erased" and request.erased_at is not None
    erased = db_session.scalar(select(AuditLog).where(AuditLog.action == "account.erased"))
    assert erased.target_id == str(user_id) and erased.actor_user_id is None
    # Running again does nothing.
    assert retention.erase_due_accounts(db_session, storage, later) == 0


# --- Privacy across modules ----------------------------------------------------------


def test_hidden_activity_is_not_shown_or_used_for_ordering(client, db_session, couple):
    (him, his), (her, _) = couple
    her.user.last_active_at = utc_now()
    db_session.commit()
    cards = ok(client.get(f"{API}/discovery/profiles", headers=his))
    assert [c["active_recently"] for c in cards if c["profile_id"] == code(her)] == [True]

    her.privacy.show_online_status = False
    db_session.commit()
    cards = ok(client.get(f"{API}/discovery/profiles", headers=his))
    assert [c["active_recently"] for c in cards if c["profile_id"] == code(her)] == [False]
    assert ok(client.get(f"{API}/profiles/{her.id}", headers=his))["active_recently"] is False

    active_but_shown = woman(db_session, full_name="Bina")
    active_but_shown.user.last_active_at = utc_now() - timedelta(days=2)
    db_session.commit()
    ordered = ok(
        client.get(f"{API}/discovery/profiles", params={"sort": "recently_active"}, headers=his)
    )
    assert [c["profile_id"] for c in ordered][0] == code(active_but_shown)


def test_privacy_settings_at_their_own_path(client, couple):
    _, (_, hers) = couple
    assert ok(client.get(f"{API}/privacy", headers=hers))["show_online_status"] is True
    changed = ok(client.patch(f"{API}/privacy", json={"show_online_status": False}, headers=hers))
    assert changed["show_online_status"] is False
    assert ok(client.get(f"{API}/profiles/me/privacy", headers=hers))["show_online_status"] is False


def test_member_apis_never_carry_verification_documents(client, db_session, couple):
    (him, his), (her, hers) = couple
    from tests.test_verification import submit

    assert submit(client, hers).status_code == 201
    for path in (
        f"/profiles/{her.id}",
        "/discovery/profiles",
        "/matches/recommended",
        "/verification/me",
        "/users/me",
    ):
        for headers in (his, hers):
            body = client.get(f"{API}{path}", headers=headers).text
            assert "/admin/verification/documents" not in body and "storage" not in body
