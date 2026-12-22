import uuid
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.base import utc_now
from app.modules.discovery.models import ProfileView, SearchHistory
from app.modules.discovery.service import years_before
from app.modules.profiles.models import (
    Audience,
    PhotoStatus,
    Profile,
    ProfilePhoto,
    ProfileStatus,
)
from app.modules.profiles.service import ProfileService
from app.modules.users.models import RoleName, User, UserRole, UserStatus
from tests.test_profiles import headers_for, make_user

API = "/api/v1"
SEARCH = f"{API}/discovery/profiles"
SAVED = f"{API}/saved-searches"


def member(db: Session, gender: str = "female", born: date = date(1996, 5, 20), **fields) -> User:
    user = User(
        email=f"{uuid.uuid4().hex[:10]}@example.com",
        date_of_birth=born,
        gender=gender,
        profile_created_by="self",
        role_links=[UserRole(role_name=RoleName.MEMBER)],
        **fields,
    )
    db.add(user)
    db.flush()
    return user


def listed(
    db: Session,
    *,
    gender: str = "female",
    born: date = date(1996, 5, 20),
    status: str = ProfileStatus.APPROVED,
    approved_days_ago: int = 1,
    **details,
) -> Profile:
    """A member with a profile in `status`, built directly for speed."""
    user = member(db, gender, born)
    profile = ProfileService(db).get_own(user)
    profile.full_name = details.pop("full_name", "Asha Thomas")
    profile.marital_status = details.pop("marital_status", "never_married")
    profile.height_cm = details.pop("height_cm", 160)
    profile.mother_tongue = details.pop("mother_tongue", "Malayalam")
    profile.religion = details.pop("religion", "Christian")
    profile.country = details.pop("country", "India")
    profile.state = details.pop("state", "Kerala")
    profile.city = details.pop("city", "Kochi")
    profile.education.degree = details.pop("degree", "B.Sc. Nursing")
    profile.profession.occupation = details.pop("occupation", "Nurse")
    profile.profession.income_range = details.pop("income_range", "5_to_10_lakh")
    profile.lifestyle.diet = details.pop("diet", "vegetarian")
    profile.privacy.income_visibility = details.pop("income_visibility", Audience.CONNECTIONS)
    profile.privacy.hide_profile = details.pop("hide_profile", False)
    assert not details, details
    profile.status = status
    if status == ProfileStatus.APPROVED:
        profile.approved_at = utc_now() - timedelta(days=approved_days_ago)
    db.commit()
    return profile


@pytest.fixture
def viewer(db_session: Session) -> tuple[User, dict]:
    user = member(db_session, gender="male", born=date(1994, 1, 1))
    return user, headers_for(db_session, user)


def results(client: TestClient, headers: dict, **params) -> list[str]:
    response = client.get(SEARCH, params=params, headers=headers)
    assert response.status_code == 200, response.text
    return [card["profile_id"] for card in response.json()["data"]]


def code(profile: Profile) -> str:
    return f"{get_settings().profile_id_prefix}{profile.profile_number}"


def test_only_visible_profiles_of_the_other_gender_are_listed(client, db_session, viewer):
    user, headers = viewer
    shown = listed(db_session)
    hidden = [
        listed(db_session, status=ProfileStatus.DRAFT),
        listed(db_session, status=ProfileStatus.PENDING_APPROVAL),
        listed(db_session, status=ProfileStatus.REJECTED),
        listed(db_session, hide_profile=True),
        listed(db_session, gender="male"),
    ]
    suspended = listed(db_session)
    suspended.user.status = UserStatus.SUSPENDED
    deleted = listed(db_session)
    deleted.user.status = UserStatus.DELETION_REQUESTED
    own = ProfileService(db_session).get_own(user)
    own.status = ProfileStatus.APPROVED
    db_session.commit()

    found = results(client, headers)
    assert found == [code(shown)]
    for profile in [*hidden, suspended, deleted, own]:
        assert code(profile) not in found


def test_gender_rule_can_be_turned_off(client, db_session, viewer, monkeypatch):
    _, headers = viewer
    monkeypatch.setattr(get_settings(), "discovery_opposite_gender_only", False)
    man = listed(db_session, gender="male")
    assert results(client, headers) == [code(man)]


def test_filters_combine(client, db_session, viewer):
    _, headers = viewer
    today = date.today()
    match = listed(
        db_session,
        born=years_before(today, 27),
        height_cm=165,
        religion="Christian",
        city="Kochi",
        degree="M.Sc. Physics",
        occupation="Lecturer",
    )
    listed(db_session, born=years_before(today, 33), city="Kochi")  # too old
    listed(db_session, born=years_before(today, 27), height_cm=150)  # too short
    listed(db_session, born=years_before(today, 27), religion="Hindu")
    listed(db_session, born=years_before(today, 27), city="Chennai", state="Tamil Nadu")

    found = results(
        client,
        headers,
        age_min=25,
        age_max=30,
        height_min_cm=160,
        religions=["christian", "Catholic"],
        city="KOCHI",
        education="m.sc",
        occupation="lect",
    )
    assert found == [code(match)]


def test_age_boundaries_use_birthdays(client, db_session, viewer):
    _, headers = viewer
    today = date.today()
    turns_30_today = listed(db_session, born=years_before(today, 30))
    turns_31_tomorrow = listed(db_session, born=years_before(today, 31) + timedelta(days=1))
    turned_31 = listed(db_session, born=years_before(today, 31))
    found = results(client, headers, age_min=30, age_max=30)
    assert sorted(found) == sorted([code(turns_30_today), code(turns_31_tomorrow)])
    assert code(turned_31) not in found


def test_search_by_profile_id(client, db_session, viewer):
    _, headers = viewer
    profile = listed(db_session)
    listed(db_session)
    assert results(client, headers, profile_id=code(profile).lower()) == [code(profile)]
    assert results(client, headers, profile_id=str(profile.profile_number)) == [code(profile)]
    assert results(client, headers, profile_id=f"XX{profile.profile_number}") == []
    hidden = listed(db_session, hide_profile=True)
    assert results(client, headers, profile_id=code(hidden)) == []


def test_like_wildcards_are_literal(client, db_session, viewer):
    _, headers = viewer
    listed(db_session, degree="B.Com")
    assert results(client, headers, education="%") == []
    assert results(client, headers, education="_") == []


def test_income_filter_only_matches_incomes_shown_to_members(
    client, db_session, viewer, monkeypatch
):
    # Membership plans can make this filter premium (see test_billing).
    monkeypatch.setattr(get_settings(), "advanced_search_filters_csv", "")
    user, headers = viewer
    shown = listed(db_session, income_range="10_to_20_lakh", income_visibility=Audience.ALL_MEMBERS)
    secret = listed(db_session, income_range="10_to_20_lakh")
    assert results(client, headers, income_ranges=["10_to_20_lakh"]) == [code(shown)]

    detail = client.get(f"{API}/profiles/{secret.id}", headers=headers).json()["data"]
    assert detail["income_range"] is None
    detail = client.get(f"{API}/profiles/{shown.id}", headers=headers).json()["data"]
    assert detail["income_range"] == "10_to_20_lakh"


def test_with_photo_counts_only_photos_members_may_see(client, db_session, viewer):
    _, headers = viewer
    approved = listed(db_session)
    pending = listed(db_session)
    private = listed(db_session)
    private.privacy.photo_visibility = Audience.CONNECTIONS
    for profile, status in ((approved, PhotoStatus.APPROVED), (pending, PhotoStatus.PENDING)):
        db_session.add(_photo(profile, status))
    db_session.add(_photo(private, PhotoStatus.APPROVED))
    db_session.commit()

    assert results(client, headers, with_photo=True) == [code(approved)]
    cards = client.get(SEARCH, headers=headers).json()["data"]
    photos = {card["profile_id"]: card["photo_url"] for card in cards}
    assert photos[code(approved)] is not None
    assert photos[code(pending)] is None and photos[code(private)] is None


def _photo(profile: Profile, status: str) -> ProfilePhoto:
    return ProfilePhoto(
        profile_id=profile.id, position=0, is_primary=True, status=status, width=800, height=600
    )


def test_invalid_filters_are_rejected(client, viewer):
    _, headers = viewer
    for params in (
        {"age_min": 30, "age_max": 25},
        {"age_min": 10},
        {"marital_statuses": ["single"]},
        {"unknown": "x"},
        {"profile_id": "NM-1"},
        {"sort": "random"},
    ):
        response = client.get(SEARCH, params=params, headers=headers)
        assert response.status_code == 422, params


def test_pages_are_stable_and_cover_every_result(client, db_session, viewer, monkeypatch):
    _, headers = viewer
    # Same approval time for all: the order must still be fixed.
    profiles = [listed(db_session, approved_days_ago=2) for _ in range(7)]
    same_time = profiles[0].approved_at
    for profile in profiles:
        profile.approved_at = same_time
    db_session.commit()

    seen = []
    for page in (1, 2, 3):
        response = client.get(SEARCH, params={"page": page, "page_size": 3}, headers=headers)
        body = response.json()
        assert body["meta"]["total"] == 7
        seen += [card["profile_id"] for card in body["data"]]
    assert sorted(seen) == sorted(code(p) for p in profiles)
    assert len(seen) == len(set(seen))

    monkeypatch.setattr(get_settings(), "discovery_max_page_size", 2)
    body = client.get(SEARCH, params={"page_size": 50}, headers=headers).json()
    assert len(body["data"]) == 2 and body["meta"]["page_size"] == 2


def test_sorting(client, db_session, viewer):
    _, headers = viewer
    today = date.today()
    young = listed(db_session, born=years_before(today, 24), approved_days_ago=5)
    old = listed(db_session, born=years_before(today, 34), approved_days_ago=1)
    young.user.last_active_at = utc_now()
    old.user.last_active_at = utc_now() - timedelta(days=3)
    db_session.commit()

    assert results(client, headers) == [code(old), code(young)]
    assert results(client, headers, sort="recently_active") == [code(young), code(old)]
    assert results(client, headers, sort="age_ascending") == [code(young), code(old)]
    assert results(client, headers, sort="age_descending") == [code(old), code(young)]


def test_cards_hide_exact_activity_and_contact(client, db_session, viewer):
    _, headers = viewer
    profile = listed(db_session)
    profile.user.last_active_at = utc_now()
    db_session.commit()
    card = client.get(SEARCH, headers=headers).json()["data"][0]
    assert card["active_recently"] is True and card["is_new"] is True
    for private in ("email", "phone", "date_of_birth", "last_active_at", "user_id"):
        assert private not in card


def test_new_profiles(client, db_session, viewer):
    _, headers = viewer
    recent = listed(db_session, approved_days_ago=2)
    listed(db_session, approved_days_ago=get_settings().discovery_new_profile_days + 1)
    body = client.get(f"{API}/discovery/new", headers=headers).json()
    assert [card["profile_id"] for card in body["data"]] == [code(recent)]


def test_nearby_uses_the_viewers_stated_place(client, db_session, viewer):
    user, headers = viewer
    nearby = f"{API}/discovery/nearby"
    body = client.get(nearby, headers=headers).json()
    assert body["data"] == [] and body["meta"]["near"] is None

    own = ProfileService(db_session).get_own(user)
    own.country, own.state, own.city = "India", "Kerala", "Kochi"
    same_state = listed(db_session, city="Thrissur", approved_days_ago=1)
    same_city = listed(db_session, city="kochi", approved_days_ago=5)
    listed(db_session, state="Goa", city="Panaji")
    db_session.commit()

    body = client.get(nearby, headers=headers).json()
    assert [card["profile_id"] for card in body["data"]] == [code(same_city), code(same_state)]
    assert body["meta"]["near"] == {"city": "Kochi", "state": "Kerala", "country": "India"}


def test_profile_detail_respects_visibility(client, db_session, viewer):
    _, headers = viewer
    profile = listed(db_session)
    db_session.add(_photo(profile, PhotoStatus.APPROVED))
    db_session.add(
        ProfilePhoto(
            profile_id=profile.id, position=1, status=PhotoStatus.PENDING, width=800, height=600
        )
    )
    db_session.commit()

    detail = client.get(f"{API}/profiles/{profile.id}", headers=headers).json()["data"]
    assert detail["profile_id"] == code(profile)
    assert len(detail["photos"]) == 1
    for private in ("email", "phone", "date_of_birth", "privacy", "preferences", "status"):
        assert private not in detail

    for unseen in (
        listed(db_session, hide_profile=True).id,
        listed(db_session, status=ProfileStatus.PENDING_APPROVAL).id,
        uuid.uuid4(),
    ):
        response = client.get(f"{API}/profiles/{unseen}", headers=headers)
        assert response.status_code == 404
    # The member's own profile still comes from /profiles/me.
    assert client.get(f"{API}/profiles/me", headers=headers).status_code == 200


def test_views_are_counted_once_a_day_and_only_when_visible(client, db_session, viewer):
    user, headers = viewer
    profile = listed(db_session)
    for _ in range(3):
        assert client.post(f"{API}/profiles/{profile.id}/view", headers=headers).status_code == 200
    views = db_session.scalars(select(ProfileView)).all()
    assert len(views) == 1
    assert views[0].viewer_user_id == user.id and views[0].view_count == 3

    hidden = listed(db_session, hide_profile=True)
    response = client.post(f"{API}/profiles/{hidden.id}/view", headers=headers)
    assert response.status_code == 404

    own = ProfileService(db_session).get_own(user)
    db_session.commit()
    assert client.post(f"{API}/profiles/{own.id}/view", headers=headers).status_code == 200
    assert db_session.scalar(select(ProfileView).where(ProfileView.profile_id == own.id)) is None


def test_saved_searches(client, db_session, viewer, monkeypatch):
    user, headers = viewer
    body = {"name": "Kochi nurses", "filters": {"city": "Kochi", "age_min": 25}}
    saved = client.post(SAVED, json=body, headers=headers).json()["data"]
    assert saved["filters"]["city"] == "Kochi" and saved["filters"]["age_max"] is None

    again = client.post(SAVED, json={**body, "name": "kochi NURSES"}, headers=headers)
    assert again.status_code == 409
    bad = client.post(
        SAVED, json={"name": "x", "filters": {"age_min": 40, "age_max": 30}}, headers=headers
    )
    assert bad.status_code == 422

    updated = client.put(
        f"{SAVED}/{saved['id']}",
        json={"name": "Kochi", "filters": {"city": "Kochi"}},
        headers=headers,
    ).json()["data"]
    assert updated["name"] == "Kochi" and updated["filters"]["age_min"] is None

    # Another member cannot see, change or delete it.
    other = headers_for(db_session, member(db_session))
    assert client.get(SAVED, headers=other).json()["data"] == []
    assert client.delete(f"{SAVED}/{saved['id']}", headers=other).status_code == 404
    assert client.put(f"{SAVED}/{saved['id']}", json=body, headers=other).status_code == 404

    monkeypatch.setattr(get_settings(), "saved_searches_max", 1)
    full = client.post(SAVED, json={**body, "name": "Second"}, headers=headers)
    assert full.status_code == 422

    assert client.delete(f"{SAVED}/{saved['id']}", headers=headers).status_code == 200
    assert client.get(SAVED, headers=headers).json()["data"] == []


def test_search_history(client, db_session, viewer, monkeypatch):
    user, headers = viewer
    monkeypatch.setattr(get_settings(), "search_history_max", 2)
    history = f"{API}/discovery/history"
    results(client, headers)  # no filters: not remembered
    results(client, headers, city="Kochi")
    results(client, headers, city="Kochi")  # same search: not repeated
    results(client, headers, city="Kochi", page=2)  # later pages: not remembered
    results(client, headers, religions=["Christian"])
    results(client, headers, age_min=25)

    items = client.get(history, headers=headers).json()["data"]
    assert [item["filters"]["age_min"] for item in items] == [25, None]
    assert items[1]["filters"]["religions"] == ["Christian"]
    assert db_session.query(SearchHistory).filter_by(user_id=user.id).count() == 2

    client.delete(history, headers=headers)
    assert client.get(history, headers=headers).json()["data"] == []


def test_staff_and_anonymous_cannot_search(client, db_session):
    staff = headers_for(db_session, make_user(db_session, RoleName.VERIFICATION_STAFF))
    assert client.get(SEARCH, headers=staff).status_code == 403
    assert client.get(SEARCH).status_code == 401
    assert client.get(SAVED).status_code == 401


def _statements_for_page(client, headers, size: int) -> int:
    from sqlalchemy import event

    from app.db.session import engine

    statements: list[str] = []

    def count(conn, cursor, statement, *args) -> None:
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", count)
    try:
        response = client.get(SEARCH, params={"page_size": size}, headers=headers)
    finally:
        event.remove(engine, "before_cursor_execute", count)
    assert len(response.json()["data"]) == size
    return len(statements)


def test_a_page_takes_the_same_queries_however_many_results(client, db_session, viewer):
    _, headers = viewer
    for _ in range(12):
        profile = listed(db_session)
        db_session.add(_photo(profile, PhotoStatus.APPROVED))
    db_session.commit()
    _statements_for_page(client, headers, 1)  # warm up one-off work
    small, large = (
        _statements_for_page(client, headers, 2),
        _statements_for_page(client, headers, 12),
    )
    assert small == large, (small, large)
