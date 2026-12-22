import re
import uuid
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.base import utc_now
from app.modules.auth.models import SessionChannel, UserSession
from app.modules.auth.security import create_access_token
from app.modules.profiles import media
from app.modules.profiles.media import PhotoVariant
from app.modules.profiles.models import (
    Audience,
    Profile,
    ProfilePhoto,
    ProfileStatus,
    ProfileStatusHistory,
)
from app.modules.profiles.visibility import can_view_photo, can_view_profile
from app.modules.users.models import RoleName, User, UserRole, UserStatus

API = "/api/v1"
ME = f"{API}/profiles/me"
ADMIN = f"{API}/admin/profiles"

COMPLETE = {
    "full_name": "Asha Thomas",
    "marital_status": "never_married",
    "height_cm": 162,
    "mother_tongue": "Malayalam",
    "religion": "Christian",
    "country": "India",
    "state": "Kerala",
    "city": "Kochi",
    "about_me": "I teach mathematics and love music.",
    "education": {"degree": "M.Sc. Mathematics", "institution": "St. Teresa's College"},
    "profession": {"occupation": "Teacher", "income_range": "5_to_10_lakh"},
}


def make_user(db: Session, role: RoleName = RoleName.MEMBER, **fields) -> User:
    user = User(
        email=fields.pop("email", f"{uuid.uuid4().hex[:10]}@example.com"),
        date_of_birth=date(1998, 4, 12) if role == RoleName.MEMBER else None,
        gender="female" if role == RoleName.MEMBER else None,
        profile_created_by="self" if role == RoleName.MEMBER else None,
        role_links=[UserRole(role_name=role)],
        **fields,
    )
    db.add(user)
    db.flush()
    return user


def headers_for(db: Session, user: User) -> dict[str, str]:
    channel = SessionChannel.MEMBER if RoleName.MEMBER in user.roles else SessionChannel.STAFF
    session = UserSession(
        user_id=user.id, channel=channel, expires_at=utc_now() + timedelta(days=1)
    )
    db.add(session)
    db.commit()
    return {"Authorization": f"Bearer {create_access_token(user.id, session.id)}"}


@pytest.fixture
def member(db_session: Session) -> tuple[User, dict]:
    user = make_user(db_session)
    return user, headers_for(db_session, user)


@pytest.fixture
def reviewer(db_session: Session) -> dict:
    return headers_for(db_session, make_user(db_session, RoleName.VERIFICATION_STAFF))


@pytest.fixture
def manual_approval(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "profile_approval_mode", "manual")


def photo_bytes(size=(800, 600), fmt="JPEG", orientation: int | None = None) -> bytes:
    image = Image.new("RGB", size, (200, 120, 90))
    exif = Image.Exif()
    exif[0x010F] = "PhoneMaker"  # Make: any metadata must be removed.
    if orientation:
        exif[0x0112] = orientation
    output = BytesIO()
    if fmt == "JPEG":
        image.save(output, format=fmt, exif=exif.tobytes())
    else:
        image.save(output, format=fmt)
    return output.getvalue()


def upload(client: TestClient, headers: dict, data: bytes | None = None, name="photo.jpg"):
    files = {"file": (name, data if data is not None else photo_bytes(), "image/jpeg")}
    return client.post(f"{ME}/photos", files=files, headers=headers)


def data(response) -> dict:
    assert response.status_code == 200, response.text
    return response.json()["data"]


def error(response) -> tuple[int, str]:
    return response.status_code, response.json()["error"]["code"]


def submitted(client: TestClient, headers: dict) -> dict:
    data(client.patch(ME, json=COMPLETE, headers=headers))
    return data(client.post(f"{ME}/submit", headers=headers))


# --- Own profile -------------------------------------------------------------------------


def test_first_read_creates_an_empty_draft_once(client, member) -> None:
    _, headers = member
    first = data(client.get(ME, headers=headers))
    second = data(client.get(ME, headers=headers))

    assert first["id"] == second["id"]
    assert re.fullmatch(r"NM\d{6,}", first["profile_id"])
    assert first["status"] == "draft"
    assert first["completion"] == 0
    assert "full_name" in first["missing_for_submission"]
    assert first["gender"] == "female" and first["age"] is not None
    assert first["privacy"] == {
        "photo_visibility": "all_members",
        "contact_visibility": "connections",
        "income_visibility": "connections",
        "hide_profile": False,
        "show_online_status": True,
    }


def test_profile_ids_are_unique(client, db_session) -> None:
    ids = {
        data(client.get(ME, headers=headers_for(db_session, make_user(db_session))))["profile_id"]
        for _ in range(3)
    }
    assert len(ids) == 3


def test_partial_updates_save_a_draft(client, member) -> None:
    _, headers = member
    named = {"full_name": "  Asha   Thomas ", "height_cm": 162}
    data(client.patch(ME, json=named, headers=headers))
    profile = data(
        client.patch(
            ME,
            json={"lifestyle": {"diet": "vegetarian", "hobbies": ["Music", "music", "Reading"]}},
            headers=headers,
        )
    )
    assert profile["full_name"] == "Asha Thomas"
    assert profile["height_cm"] == 162
    assert profile["lifestyle"]["hobbies"] == ["Music", "Reading"]
    assert profile["status"] == "draft"

    cleared = data(
        client.patch(ME, json={"height_cm": None, "lifestyle": {"hobbies": None}}, headers=headers)
    )
    assert cleared["height_cm"] is None
    assert cleared["full_name"] == "Asha Thomas"
    assert cleared["lifestyle"] == {
        "diet": "vegetarian",
        "smoking": None,
        "drinking": None,
        "hobbies": [],
    }


@pytest.mark.parametrize(
    "change",
    [
        {"full_name": "Asha 123"},
        {"full_name": "A"},
        {"height_cm": 300},
        {"marital_status": "single"},
        {"profession": {"income_range": "a lot"}},
        {"family": {"brothers": -1}},
        {"lifestyle": {"hobbies": ["x" * 41]}},
        {"about_me": "x" * 1001},
        {"status": "approved"},  # Members cannot set their own status.
        {"user_id": str(uuid.uuid4())},
    ],
)
def test_invalid_profile_changes_are_rejected(client, member, change) -> None:
    _, headers = member
    assert error(client.patch(ME, json=change, headers=headers)) == (422, "VALIDATION_ERROR")
    assert data(client.get(ME, headers=headers))["status"] == "draft"


def test_members_change_only_their_own_profile(client, db_session, member) -> None:
    _, headers = member
    other = headers_for(db_session, make_user(db_session))
    data(client.patch(ME, json={"full_name": "Asha Thomas"}, headers=headers))
    assert data(client.get(ME, headers=other))["full_name"] is None


def test_staff_and_anonymous_users_have_no_member_profile(client, reviewer) -> None:
    assert client.get(ME).status_code == 401
    assert error(client.get(ME, headers=reviewer)) == (403, "FORBIDDEN")


def test_preferences_and_privacy(client, member) -> None:
    _, headers = member
    preferences = data(
        client.patch(
            f"{ME}/preferences",
            json={"age_min": 25, "age_max": 32, "marital_statuses": ["never_married"]},
            headers=headers,
        )
    )
    assert preferences["age_min"] == 25 and preferences["marital_statuses"] == ["never_married"]
    rejected = client.patch(f"{ME}/preferences", json={"age_max": 20}, headers=headers)
    assert error(rejected) == (422, "VALIDATION_ERROR")
    assert rejected.json()["error"]["details"] == [
        {"loc": ["body", "age_max"], "msg": "The highest age cannot be below the lowest age"}
    ]
    assert data(client.get(f"{ME}/preferences", headers=headers))["age_max"] == 32

    privacy = data(client.patch(f"{ME}/privacy", json={"hide_profile": True}, headers=headers))
    assert privacy["hide_profile"] is True
    for change in (
        {"contact_visibility": "all_members"},
        {"photo_visibility": "nobody"},
        {"hide_profile": None},
    ):
        assert error(client.patch(f"{ME}/privacy", json=change, headers=headers))[0] == 422
    assert data(client.get(f"{ME}/privacy", headers=headers))["hide_profile"] is True


def test_completion_rises_as_sections_are_filled(client, member) -> None:
    _, headers = member
    partial = data(client.patch(ME, json={"full_name": "Asha Thomas"}, headers=headers))
    complete = data(client.patch(ME, json=COMPLETE, headers=headers))
    assert 0 < partial["completion"] < complete["completion"] < 100
    assert complete["missing_for_submission"] == []


# --- Submission and approval ---------------------------------------------------------


def test_incomplete_profile_cannot_be_submitted(client, member, manual_approval) -> None:
    _, headers = member
    response = client.post(f"{ME}/submit", headers=headers)
    assert error(response) == (422, "VALIDATION_ERROR")
    assert "city" in response.json()["error"]["details"]["missing"]


def test_submit_approve_and_history(client, db_session, member, reviewer, manual_approval):
    _, headers = member
    profile = submitted(client, headers)
    assert profile["status"] == "pending_approval"
    assert error(client.post(f"{ME}/submit", headers=headers)) == (409, "CONFLICT")

    queue = client.get(ADMIN, headers=reviewer).json()
    assert [item["id"] for item in queue["data"]] == [profile["id"]]
    assert queue["meta"] == {"page": 1, "page_size": 20, "total": 1}

    approved = data(client.post(f"{ADMIN}/{profile['id']}/approve", headers=reviewer))
    assert approved["status"] == "approved"
    assert [(h["from_status"], h["to_status"]) for h in approved["status_history"]] == [
        ("pending_approval", "approved"),
        ("draft", "pending_approval"),
    ]
    assert error(client.post(f"{ADMIN}/{profile['id']}/approve", headers=reviewer)) == (
        409,
        "CONFLICT",
    )
    actors = db_session.scalars(select(ProfileStatusHistory.actor_user_id)).all()
    assert None not in actors


def test_rejection_reason_reaches_the_member_who_can_resubmit(
    client, member, reviewer, manual_approval
) -> None:
    _, headers = member
    profile = submitted(client, headers)
    reject = f"{ADMIN}/{profile['id']}/reject"
    assert client.post(reject, json={"reason": "no"}, headers=reviewer).status_code == 422
    data(client.post(reject, json={"reason": "Please remove the phone number"}, headers=reviewer))

    own = data(client.get(ME, headers=headers))
    assert own["status"] == "rejected"
    assert own["rejection_reason"] == "Please remove the phone number"

    data(client.patch(ME, json={"about_me": "I teach mathematics."}, headers=headers))
    again = data(client.post(f"{ME}/submit", headers=headers))
    assert again["status"] == "pending_approval" and again["rejection_reason"] is None


def test_changing_an_approved_profile_sends_it_back_for_review(
    client, member, reviewer, manual_approval
) -> None:
    _, headers = member
    profile = submitted(client, headers)
    data(client.post(f"{ADMIN}/{profile['id']}/approve", headers=reviewer))

    data(client.patch(f"{ME}/preferences", json={"age_min": 25}, headers=headers))
    data(client.patch(f"{ME}/privacy", json={"hide_profile": True}, headers=headers))
    assert data(client.get(ME, headers=headers))["status"] == "approved"

    edited = data(client.patch(ME, json={"city": "Thrissur"}, headers=headers))
    assert edited["status"] == "pending_approval"


def test_automatic_approval_mode(client, member, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "profile_approval_mode", "automatic")
    _, headers = member
    data(upload(client, headers))
    profile = submitted(client, headers)
    assert profile["status"] == "approved"
    assert profile["photos"][0]["status"] == "approved"


def test_only_reviewers_can_approve(client, db_session, member, manual_approval) -> None:
    _, headers = member
    profile = submitted(client, headers)
    support = headers_for(db_session, make_user(db_session, RoleName.SUPPORT_STAFF))
    approve = f"{ADMIN}/{profile['id']}/approve"
    assert error(client.post(approve, headers=headers)) == (403, "FORBIDDEN")
    assert error(client.post(approve, headers=support)) == (403, "FORBIDDEN")
    assert client.get(ADMIN, headers=headers).status_code == 403
    admin = headers_for(db_session, make_user(db_session, RoleName.SUPER_ADMIN))
    assert data(client.post(approve, headers=admin))["status"] == "approved"


def test_review_queue_skips_closed_accounts(client, db_session, member, reviewer, manual_approval):
    user, headers = member
    submitted(client, headers)
    user.status = UserStatus.DELETION_REQUESTED
    db_session.commit()
    assert client.get(ADMIN, headers=reviewer).json()["meta"]["total"] == 0


# --- Photos ----------------------------------------------------------------------------


def stored_files() -> set[Path]:
    return {path for path in Path(get_settings().media_root).rglob("*") if path.is_file()}


def fetch(client: TestClient, path: str):
    return client.get(f"{API}{path}")


def test_photo_is_checked_resized_and_stripped(client, member) -> None:
    _, headers = member
    profile = data(upload(client, headers, photo_bytes((3000, 2000), orientation=6)))
    photo = profile["photos"][0]
    assert photo["is_primary"] is True and photo["status"] == "pending"
    # Rotated as the camera intended, then fitted within 1600 pixels.
    assert (photo["width"], photo["height"]) == (1067, 1600)

    full = fetch(client, photo["url"])
    assert full.status_code == 200
    assert full.headers["content-type"] == "image/jpeg"
    assert "private" in full.headers["cache-control"]
    image = Image.open(BytesIO(full.content))
    assert image.size == (1067, 1600)
    assert len(image.getexif()) == 0

    thumbnail = Image.open(BytesIO(fetch(client, photo["thumbnail_url"]).content))
    assert max(thumbnail.size) == 400


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (b"not an image at all", "JPEG, PNG or WebP"),
        (b"<svg xmlns='http://www.w3.org/2000/svg'></svg>", "JPEG, PNG or WebP"),
        (photo_bytes((100, 100)), "at least"),
        (photo_bytes(fmt="GIF"), "JPEG, PNG or WebP"),
    ],
)
def test_unsupported_uploads_are_refused(client, member, content, message) -> None:
    _, headers = member
    before = stored_files()
    response = upload(client, headers, content)
    assert error(response) == (422, "VALIDATION_ERROR")
    assert message in response.json()["error"]["message"]
    assert stored_files() == before


def test_upload_size_and_count_limits(client, member, monkeypatch) -> None:
    _, headers = member
    monkeypatch.setattr(get_settings(), "photo_max_bytes", 1000)
    assert error(upload(client, headers)) == (422, "VALIDATION_ERROR")

    monkeypatch.setattr(get_settings(), "photo_max_bytes", 8_000_000)
    monkeypatch.setattr(get_settings(), "photo_max_count", 2)
    data(upload(client, headers))
    data(upload(client, headers))
    assert error(upload(client, headers)) == (422, "VALIDATION_ERROR")


def test_png_with_transparency_is_accepted(client, member) -> None:
    _, headers = member
    image = Image.new("RGBA", (500, 500), (0, 0, 0, 0))
    output = BytesIO()
    image.save(output, format="PNG")
    assert data(upload(client, headers, output.getvalue(), "photo.png"))["photos"]


def test_reorder_primary_and_delete(client, member) -> None:
    _, headers = member
    for _ in range(3):
        profile = data(upload(client, headers))
    first, second, third = (photo["id"] for photo in profile["photos"])

    order = f"{ME}/photos/order"
    reordered = data(client.put(order, json={"photo_ids": [third, first, second]}, headers=headers))
    assert [photo["id"] for photo in reordered["photos"]] == [third, first, second]
    unknown = str(uuid.uuid4())
    for wrong in ([first, second], [first, second, third, third], [first, second, unknown]):
        assert client.put(order, json={"photo_ids": wrong}, headers=headers).status_code == 422

    primary = data(client.post(f"{ME}/photos/{second}/primary", headers=headers))
    assert [photo["id"] for photo in primary["photos"] if photo["is_primary"]] == [second]

    before = stored_files()
    remaining = data(client.delete(f"{ME}/photos/{second}", headers=headers))["photos"]
    assert [photo["id"] for photo in remaining] == [third, first]
    assert [photo["position"] for photo in remaining] == [0, 1]
    assert remaining[0]["is_primary"] is True
    assert len(before - stored_files()) == 2


def test_members_cannot_touch_other_members_photos(client, db_session, member) -> None:
    _, headers = member
    photo_id = data(upload(client, headers))["photos"][0]["id"]
    other = headers_for(db_session, make_user(db_session))
    assert client.delete(f"{ME}/photos/{photo_id}", headers=other).status_code == 404
    assert client.post(f"{ME}/photos/{photo_id}/primary", headers=other).status_code == 404
    assert len(data(client.get(ME, headers=headers))["photos"]) == 1


def test_uploads_are_rate_limited(client, member, monkeypatch) -> None:
    _, headers = member
    monkeypatch.setattr(get_settings(), "photo_uploads_per_hour", 1)
    data(upload(client, headers))
    assert error(upload(client, headers)) == (429, "RATE_LIMITED")


# --- Who can see what ------------------------------------------------------------------


def test_photo_links_cannot_be_altered_or_reused(client, db_session, member) -> None:
    _, headers = member
    url = data(upload(client, headers))["photos"][0]["url"]
    assert fetch(client, url).status_code == 200

    other = make_user(db_session)
    as_other = re.sub(r"viewer=[^&]+", f"viewer={other.id}", url)
    tampered = re.sub(r"signature=\w", "signature=0", url)
    later = re.sub(r"expires=\d+", "expires=9999999999", url)
    thumbnail = url.replace("/full?", "/thumbnail?")
    for altered in (as_other, tampered, later, thumbnail):
        assert error(fetch(client, altered)) == (404, "NOT_FOUND")


def test_expired_link_is_refused(client, member, monkeypatch) -> None:
    _, headers = member
    photo_id = data(upload(client, headers))["photos"][0]["id"]
    user, _ = member
    monkeypatch.setattr(get_settings(), "media_url_ttl_seconds", 2)
    monkeypatch.setattr(media.time, "time", lambda: 1_000_000)
    old_link = media.signed_path(uuid.UUID(photo_id), PhotoVariant.FULL, user.id)
    monkeypatch.undo()
    assert error(fetch(client, old_link)) == (404, "NOT_FOUND")


def test_other_members_see_only_approved_visible_photos(
    client, db_session, member, reviewer, manual_approval
) -> None:
    """Discovery (Sprint 4) will give out links like this; the file endpoint
    checks access again on every request."""
    owner, headers = member
    profile = submitted(client, headers)
    photo_id = data(upload(client, headers))["photos"][0]["id"]
    viewer = make_user(db_session)
    db_session.commit()
    link = media.signed_path(uuid.UUID(photo_id), PhotoVariant.FULL, viewer.id)

    assert fetch(client, link).status_code == 404  # Pending.
    data(client.post(f"{ADMIN}/{profile['id']}/approve", headers=reviewer))
    assert fetch(client, link).status_code == 200

    data(client.patch(f"{ME}/privacy", json={"photo_visibility": "connections"}, headers=headers))
    assert fetch(client, link).status_code == 404
    data(client.patch(f"{ME}/privacy", json={"photo_visibility": "all_members"}, headers=headers))
    data(client.patch(f"{ME}/privacy", json={"hide_profile": True}, headers=headers))
    assert fetch(client, link).status_code == 404
    data(client.patch(f"{ME}/privacy", json={"hide_profile": False}, headers=headers))
    assert fetch(client, link).status_code == 200

    owner.status = UserStatus.DELETION_REQUESTED
    db_session.commit()
    assert fetch(client, link).status_code == 404


def test_visibility_rules(db_session) -> None:
    owner, viewer = make_user(db_session), make_user(db_session)
    reviewer = make_user(db_session, RoleName.VERIFICATION_STAFF)
    support = make_user(db_session, RoleName.SUPPORT_STAFF)
    from app.modules.profiles.service import ProfileService

    profile = ProfileService(db_session).get_own(owner)
    photo = ProfilePhoto(profile_id=profile.id, position=0, width=1, height=1, status="pending")
    db_session.add(photo)
    db_session.flush()

    assert can_view_profile(owner, profile) and can_view_photo(owner, profile, photo)
    assert can_view_profile(reviewer, profile) and can_view_photo(reviewer, profile, photo)
    for status in (ProfileStatus.DRAFT, ProfileStatus.PENDING_APPROVAL, ProfileStatus.REJECTED):
        profile.status = status
        assert not can_view_profile(viewer, profile)

    profile.status = ProfileStatus.APPROVED
    assert can_view_profile(viewer, profile)
    assert not can_view_profile(support, profile)
    assert not can_view_photo(viewer, profile, photo)  # Photo still pending.
    photo.status = "approved"
    assert can_view_photo(viewer, profile, photo)
    profile.privacy.photo_visibility = Audience.CONNECTIONS
    assert not can_view_photo(viewer, profile, photo)
    assert can_view_photo(owner, profile, photo)

    viewer.status = UserStatus.SUSPENDED
    assert not can_view_profile(viewer, profile)


def test_profile_table_holds_one_profile_per_account(db_session) -> None:
    from sqlalchemy.exc import IntegrityError

    user = make_user(db_session)
    db_session.add(Profile(user_id=user.id))
    db_session.flush()
    db_session.add(Profile(user_id=user.id))
    with pytest.raises(IntegrityError):
        db_session.flush()
