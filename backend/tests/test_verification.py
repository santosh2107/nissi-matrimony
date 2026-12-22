"""Identity verification: submission, staff review, private documents and retention."""

import uuid
from datetime import timedelta
from io import BytesIO
from urllib.parse import parse_qs, urlsplit

import pytest
from PIL import Image
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from app.core.config import get_settings
from app.core.storage import get_media_storage
from app.db.base import utc_now
from app.modules.moderation.models import AuditLog
from app.modules.users.models import RoleName
from app.modules.verification import documents
from app.modules.verification.models import VerificationDocument, VerificationRequest
from app.modules.verification.service import VerificationService
from tests.test_connections import fails, man, ok, woman
from tests.test_profiles import headers_for, make_user, photo_bytes

API = "/api/v1"
PDF = b"%PDF-1.4\n1 0 obj << >> endobj\ntrailer << >>\n%%EOF\n"


@pytest.fixture
def applicant(db_session):
    profile = woman(db_session)
    return profile, headers_for(db_session, profile.user)


@pytest.fixture
def verifier(db_session):
    staff = make_user(db_session, RoleName.VERIFICATION_STAFF)
    return staff, headers_for(db_session, staff)


def submit(client, headers, front=None, back=None, document_type="passport"):
    files = {"front": ("front.jpg", front or photo_bytes(), "image/jpeg")}
    if back is not None:
        files["back"] = ("back.pdf", back, "application/pdf")
    return client.post(
        f"{API}/verification/requests",
        data={"document_type": document_type},
        files=files,
        headers=headers,
    )


def mine(client, headers) -> dict:
    return ok(client.get(f"{API}/verification/me", headers=headers))


def review(client, headers, request_id: str) -> dict:
    return ok(client.get(f"{API}/admin/verification/{request_id}", headers=headers))


def fetch(client, url: str):
    return client.get(f"{API}{url}")


def test_member_status_shows_identifiers_and_no_documents(client, applicant):
    _, headers = applicant
    status = mine(client, headers)
    assert status["email_verified"] is True and status["phone_verified"] is False
    assert status["id_verified"] is False and status["id_verification"] is None
    assert status["can_submit"] is True
    assert "aadhaar" not in " ".join(status["document_types"])

    created = submit(client, headers, back=PDF)
    assert created.status_code == 201, created.text
    request = created.json()["data"]
    assert request["status"] == "pending" and request["document_type"] == "passport"
    status = mine(client, headers)
    assert status["can_submit"] is False
    # Nothing about the files reaches the member.
    assert "documents" not in str(status) and "url" not in str(status)
    fails(submit(client, headers), 409)


def test_documents_are_encrypted_and_metadata_dropped(client, db_session, applicant):
    _, headers = applicant
    request_id = submit(client, headers, photo_bytes(size=(1200, 900))).json()["data"]["id"]
    document = db_session.scalar(
        select(VerificationDocument).where(VerificationDocument.request_id == uuid.UUID(request_id))
    )
    stored = get_media_storage().read(documents.storage_key(document))
    assert stored is not None and b"JFIF" not in stored and b"PhoneMaker" not in stored
    plain = documents.decrypt(stored)
    assert plain.startswith(b"\xff\xd8") and b"PhoneMaker" not in plain
    assert document.content_type == "image/jpeg"


def test_files_are_checked(client, applicant, monkeypatch):
    _, headers = applicant
    fails(submit(client, headers, front=b"not an image"), 422)
    image = Image.new("RGB", (2000, 2000), (10, 20, 30))
    output = BytesIO()
    image.save(output, format="PNG")
    monkeypatch.setattr(get_settings(), "verification_document_max_bytes", 1000)
    fails(submit(client, headers, front=output.getvalue()), 422)
    fails(submit(client, headers, document_type="aadhaar"), 422)


def test_only_members_submit_and_only_reviewers_review(client, db_session, applicant):
    _, headers = applicant
    request_id = submit(client, headers).json()["data"]["id"]
    support = headers_for(db_session, make_user(db_session, RoleName.SUPPORT_STAFF))
    fails(client.get(f"{API}/admin/verification", headers=support), 403)
    fails(client.get(f"{API}/admin/verification/{request_id}", headers=headers), 403)
    fails(client.get(f"{API}/verification/me", headers=support), 403)
    other = headers_for(db_session, man(db_session).user)
    fails(client.get(f"{API}/admin/verification/{request_id}", headers=other), 403)


def test_staff_links_are_personal_short_lived_and_logged(
    client, db_session, applicant, verifier, monkeypatch
):
    _, headers = applicant
    staff, staff_headers = verifier
    request_id = submit(client, headers, back=PDF).json()["data"]["id"]
    queue = client.get(f"{API}/admin/verification", headers=staff_headers)
    assert queue.json()["meta"]["total"] == 1
    assert queue.json()["data"][0]["member"]["full_name"] == "Asha Thomas"

    detail = review(client, staff_headers, request_id)
    assert [d["side"] for d in detail["documents"]] == ["front", "back"]
    front, back = detail["documents"]
    response = fetch(client, front["url"])
    assert response.status_code == 200 and response.content.startswith(b"\xff\xd8")
    assert response.headers["cache-control"] == "no-store"
    assert fetch(client, back["url"]).content == PDF

    views = db_session.scalars(
        select(AuditLog).where(AuditLog.action == "verification.document_viewed")
    ).all()
    assert len(views) == 2 and {v.actor_user_id for v in views} == {staff.id}

    # Another staff member cannot use this link, nor anyone once it expires.
    query = parse_qs(urlsplit(front["url"]).query)
    forged = front["url"].replace(query["viewer"][0], str(uuid.uuid4()))
    fails(fetch(client, forged), 404)
    monkeypatch.setattr(documents.time, "time", lambda: 10**12)
    fails(fetch(client, front["url"]), 404)


def test_a_link_stops_working_when_staff_lose_the_role(client, db_session, applicant, verifier):
    _, headers = applicant
    staff, staff_headers = verifier
    request_id = submit(client, headers).json()["data"]["id"]
    url = review(client, staff_headers, request_id)["documents"][0]["url"]
    staff.role_links[0].role_name = RoleName.SUPPORT_STAFF
    db_session.commit()
    db_session.expire_all()
    fails(fetch(client, url), 404)


def test_reject_with_reason_then_resubmit_and_approve(client, db_session, applicant, verifier):
    profile, headers = applicant
    _, staff_headers = verifier
    first = submit(client, headers).json()["data"]["id"]
    path = f"{API}/admin/verification/{first}"
    fails(client.post(f"{path}/reject", json={"reason": "no"}, headers=staff_headers), 422)
    ok(client.post(f"{path}/assign", headers=staff_headers))
    rejected = ok(
        client.post(
            f"{path}/reject", json={"reason": "The photo is blurred"}, headers=staff_headers
        )
    )
    assert rejected["status"] == "rejected" and rejected["assigned_to_me"] is True
    fails(client.post(f"{path}/approve", headers=staff_headers), 409)

    status = mine(client, headers)
    assert status["id_verification"]["rejection_reason"] == "The photo is blurred"
    assert status["can_submit"] is True

    second = submit(client, headers).json()["data"]["id"]
    detail = review(client, staff_headers, second)
    assert [past["id"] for past in detail["previous_requests"]] == [first]
    ok(client.post(f"{API}/admin/verification/{second}/approve", headers=staff_headers))

    status = mine(client, headers)
    assert status["id_verified"] is True and status["can_submit"] is False
    fails(submit(client, headers), 409)

    # The badge shows on the profile for other members.
    viewer = headers_for(db_session, man(db_session).user)
    card = ok(client.get(f"{API}/profiles/{profile.id}", headers=viewer))
    assert card["id_verified"] is True
    actions = db_session.scalars(
        select(AuditLog.action).where(AuditLog.target_type == "verification")
    ).all()
    assert {"verification.assigned", "verification.rejected", "verification.approved"} <= set(
        actions
    )


def test_daily_submission_limit(client, db_session, applicant, verifier, monkeypatch):
    _, headers = applicant
    _, staff_headers = verifier
    monkeypatch.setattr(get_settings(), "verification_submissions_per_day", 1)
    request_id = submit(client, headers).json()["data"]["id"]
    ok(
        client.post(
            f"{API}/admin/verification/{request_id}/reject",
            json={"reason": "Wrong document"},
            headers=staff_headers,
        )
    )
    fails(submit(client, headers), 403, "VERIFICATION_LIMIT_REACHED")


def test_documents_are_deleted_after_the_retention_period(client, db_session, applicant, verifier):
    _, headers = applicant
    _, staff_headers = verifier
    request_id = submit(client, headers).json()["data"]["id"]
    url = review(client, staff_headers, request_id)["documents"][0]["url"]
    ok(client.post(f"{API}/admin/verification/{request_id}/approve", headers=staff_headers))
    request = db_session.get(VerificationRequest, uuid.UUID(request_id))
    key = documents.storage_key(request.documents[0])
    storage = get_media_storage()

    service = VerificationService(db_session)
    assert service.purge_decided_documents(storage) == 0
    days = get_settings().verification_document_retention_days
    later = utc_now() + timedelta(days=days, hours=1)
    assert service.purge_decided_documents(storage, later) == 1
    assert storage.read(key) is None
    db_session.expire_all()
    request = db_session.get(VerificationRequest, uuid.UUID(request_id))
    assert request.documents == [] and request.documents_purged_at is not None
    assert request.status == "approved"
    fails(fetch(client, url), 404)
    assert review(client, staff_headers, request_id)["documents_purged_at"] is not None


def test_audit_log_cannot_be_changed(db_session):
    db_session.add(AuditLog(action="test", target_type="test", target_id="1"))
    db_session.flush()
    with pytest.raises(DBAPIError, match="append-only"):
        with db_session.begin_nested():
            db_session.execute(text("UPDATE audit_logs SET action = 'changed'"))
    with pytest.raises(DBAPIError, match="append-only"):
        with db_session.begin_nested():
            db_session.execute(text("DELETE FROM audit_logs"))
