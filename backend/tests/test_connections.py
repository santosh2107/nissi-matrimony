import threading
import uuid
from datetime import date, timedelta

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core import events
from app.core.config import get_settings
from app.core.events import EventName
from app.core.exceptions import AppException
from app.db.base import utc_now
from app.modules.connections import eligibility
from app.modules.connections.eligibility import Ineligible
from app.modules.connections.models import (
    Connection,
    Interest,
    InterestAction,
    InterestStatus,
    UserReport,
)
from app.modules.connections.service import ConnectionService
from app.modules.matchmaking.models import MatchRecommendation
from app.modules.profiles.models import Audience, PhotoStatus, Profile, ProfilePhoto
from app.modules.users.models import RoleName, User
from tests.test_discovery import code, listed
from tests.test_profiles import headers_for, make_user

API = "/api/v1"


def man(db: Session, **details) -> Profile:
    return listed(db, gender="male", born=date(1993, 3, 3), full_name="Rahul Mathew", **details)


def woman(db: Session, **details) -> Profile:
    return listed(db, gender="female", **details)


@pytest.fixture
def couple(db_session):
    """Two approved members of opposite genders, with their API headers."""
    him, her = man(db_session), woman(db_session)
    return (him, headers_for(db_session, him.user)), (her, headers_for(db_session, her.user))


@pytest.fixture
def published():
    seen: list[events.Event] = []
    handler = seen.append
    for name in EventName:
        events.subscribe(name, handler)
    yield seen
    for name in EventName:
        events.unsubscribe(name, handler)


def ok(response):
    assert response.status_code == 200, response.text
    return response.json()["data"]


def fails(response, status: int, code_: str | None = None) -> str:
    assert response.status_code == status, response.text
    body = response.json()["error"]
    if code_ is not None:
        assert body["code"] == code_, body
    return body["message"]


def send(client, headers, profile: Profile):
    return client.post(f"{API}/interests", json={"profile_id": str(profile.id)}, headers=headers)


def answer(client, headers, interest_id: str, action: str):
    return client.patch(f"{API}/interests/{interest_id}", json={"action": action}, headers=headers)


def listing(client, headers, path: str, **params) -> list[dict]:
    return ok(client.get(f"{API}/{path}", params=params, headers=headers))


def relation(client, headers, profile: Profile) -> dict:
    return ok(client.get(f"{API}/profiles/{profile.id}/relationship", headers=headers))


def search_codes(client, headers) -> list[str]:
    return [card["profile_id"] for card in listing(client, headers, "discovery/profiles")]


# --- The interest state machine ---------------------------------------------------------


def test_send_accept_and_connect(client, couple, published):
    (him, his), (her, hers) = couple
    sent = ok(send(client, his, her))
    assert sent["status"] == "pending" and sent["direction"] == "sent"

    received = listing(client, hers, "interests/received")
    assert [item["profile"]["profile_id"] for item in received] == [code(him)]
    assert received[0]["direction"] == "received"
    assert [item["id"] for item in listing(client, his, "interests/sent")] == [sent["id"]]
    assert relation(client, his, her)["interest_blocked_by"] == "pending"

    accepted = ok(answer(client, hers, sent["id"], "accept"))
    assert accepted["status"] == "accepted" and accepted["responded_at"]

    for headers, other in ((his, her), (hers, him)):
        connections = listing(client, headers, "connections")
        assert [item["profile"]["profile_id"] for item in connections] == [code(other)]
        state = relation(client, headers, other)
        assert state["connection_id"] and state["interest_blocked_by"] == "connected"
    assert listing(client, hers, "interests/received") == []
    assert len(listing(client, hers, "interests/received", status="accepted")) == 1
    assert [event.name for event in published] == [
        EventName.INTEREST_SENT,
        EventName.INTEREST_ACCEPTED,
    ]
    assert published[1].actor_user_id == her.user_id
    assert published[1].subject_user_id == him.user_id
    assert "connection_id" in published[1].ids


def test_only_the_right_member_moves_an_interest(client, db_session, couple):
    (him, his), (her, hers) = couple
    outsider = headers_for(db_session, woman(db_session).user)
    interest = ok(send(client, his, her))["id"]

    fails(answer(client, his, interest, "accept"), 403)
    fails(answer(client, his, interest, "reject"), 403)
    fails(answer(client, hers, interest, "withdraw"), 403)
    for action in ("accept", "reject", "withdraw"):
        fails(answer(client, outsider, interest, action), 404)
    fails(answer(client, his, str(uuid.uuid4()), "withdraw"), 404)
    fails(answer(client, his, interest, "maybe"), 422)

    assert ok(answer(client, his, interest, "withdraw"))["status"] == "withdrawn"
    # Withdrawn is final, like every answered state.
    for headers, action in ((hers, "accept"), (hers, "reject"), (his, "withdraw")):
        assert "already withdrawn" in fails(answer(client, headers, interest, action), 409)


@pytest.mark.parametrize("first", ["accept", "reject"])
def test_answered_interests_cannot_change_again(client, couple, first):
    (_, his), (her, hers) = couple
    interest = ok(send(client, his, her))["id"]
    ok(answer(client, hers, interest, first))
    for headers, action in ((hers, "accept"), (hers, "reject"), (his, "withdraw")):
        fails(answer(client, headers, interest, action), 409)


def test_duplicate_and_self_interests_are_refused(client, db_session, couple):
    (him, his), (her, hers) = couple
    fails(send(client, his, him), 422)
    ok(send(client, his, her))
    assert "already sent" in fails(send(client, his, her), 409)
    # Sending back while one is pending points at the waiting interest.
    assert "already sent you" in fails(send(client, hers, him), 409)
    count = db_session.scalar(select(func.count(Interest.id)))
    assert count == 1


def test_declined_sender_waits_before_sending_again(client, db_session, couple, monkeypatch):
    (him, his), (her, hers) = couple
    interest = ok(send(client, his, her))["id"]
    ok(answer(client, hers, interest, "reject"))
    assert relation(client, his, her)["interest_blocked_by"] == "declined_recently"
    fails(send(client, his, her), 409)
    # The member who declined may still send one themselves; that does not end his wait.
    ok(send(client, hers, him))
    ok(answer(client, his, listing(client, his, "interests/received")[0]["id"], "reject"))
    fails(send(client, his, her), 409)

    row = db_session.get(Interest, uuid.UUID(interest))
    row.responded_at = utc_now() - timedelta(days=31)
    db_session.commit()
    ok(send(client, his, her))

    monkeypatch.setattr(get_settings(), "interest_resend_after_days", 0)
    ok(answer(client, hers, listing(client, hers, "interests/received")[0]["id"], "reject"))
    ok(send(client, his, her))


def test_a_withdrawn_interest_can_be_sent_again(client, couple):
    (_, his), (her, _) = couple
    ok(answer(client, his, ok(send(client, his, her))["id"], "withdraw"))
    ok(send(client, his, her))


def test_daily_limit(client, db_session, couple, monkeypatch):
    (him, his), (her, _) = couple
    monkeypatch.setattr(get_settings(), "interest_daily_limit", 2)
    others = [woman(db_session) for _ in range(2)]
    assert relation(client, his, her)["interests_left_today"] == 2
    ok(send(client, his, her))
    ok(send(client, his, others[0]))
    assert relation(client, his, others[1])["interest_blocked_by"] == "daily_limit"
    fails(send(client, his, others[1]), 403, "INTEREST_LIMIT_REACHED")

    # Withdrawing does not give one back; the limit counts what was sent.
    first = db_session.scalars(select(Interest).order_by(Interest.created_at)).first()
    first.created_at = utc_now() - timedelta(hours=25)
    db_session.commit()
    ok(send(client, his, others[1]))

    monkeypatch.setattr(get_settings(), "interest_daily_limit", 0)
    assert relation(client, his, woman(db_session))["interests_left_today"] is None


def test_who_can_send(client, db_session, couple, monkeypatch):
    (him, his), (her, hers) = couple
    draft = man(db_session, status="draft")
    fails(send(client, headers_for(db_session, draft.user), her), 403, "PROFILE_NOT_APPROVED")
    # A hidden sender could not be seen by the receiver.
    him.privacy.hide_profile = True
    db_session.commit()
    fails(send(client, his, her), 403, "FORBIDDEN")
    him.privacy.hide_profile = False
    db_session.commit()
    fails(send(client, his, man(db_session)), 403, "FORBIDDEN")
    for hidden in (woman(db_session, hide_profile=True), woman(db_session, status="draft")):
        fails(send(client, his, hidden), 404)
    staff = headers_for(db_session, make_user(db_session, RoleName.SUPER_ADMIN))
    fails(send(client, staff, her), 403)
    fails(client.get(f"{API}/interests/sent"), 401)


def test_accepting_needs_the_sender_still_visible(client, db_session, couple):
    (him, his), (her, hers) = couple
    interest = ok(send(client, his, her))["id"]
    him.privacy.hide_profile = True
    db_session.commit()
    assert listing(client, hers, "interests/received") == []
    fails(answer(client, hers, interest, "accept"), 404)
    assert db_session.scalar(select(func.count(Connection.id))) == 0


# --- Connections and privacy ------------------------------------------------------------


def connect(client, his, hers, her: Profile) -> None:
    ok(answer(client, hers, ok(send(client, his, her))["id"], "accept"))


def test_connections_see_what_is_shared_with_connections(client, db_session, couple, monkeypatch):
    monkeypatch.setattr(get_settings(), "advanced_search_filters_csv", "")
    (him, his), (her, hers) = couple
    her.user.phone = "+919800000001"
    her.privacy.photo_visibility = Audience.CONNECTIONS
    db_session.add(
        ProfilePhoto(
            profile_id=her.id,
            position=0,
            is_primary=True,
            status=PhotoStatus.APPROVED,
            width=800,
            height=600,
        )
    )
    db_session.commit()

    detail = ok(client.get(f"{API}/profiles/{her.id}", headers=his))
    assert detail["photos"] == [] and detail["income_range"] is None
    assert listing(client, his, "discovery/profiles", with_photo=True) == []
    assert listing(client, his, "discovery/profiles", income_ranges="5_to_10_lakh") == []
    fails(client.get(f"{API}/profiles/{her.id}/contact", headers=his), 403, "NOT_CONNECTED")

    connect(client, his, hers, her)
    detail = ok(client.get(f"{API}/profiles/{her.id}", headers=his))
    assert len(detail["photos"]) == 1 and detail["income_range"] == "5_to_10_lakh"
    assert len(listing(client, his, "discovery/profiles", with_photo=True)) == 1
    assert len(listing(client, his, "discovery/profiles", income_ranges="5_to_10_lakh")) == 1
    assert listing(client, his, "connections")[0]["profile"]["photo_url"]
    contact = ok(client.get(f"{API}/profiles/{her.id}/contact", headers=his))
    assert contact == {"phone": "+919800000001", "email": her.user.email}

    her.privacy.contact_visibility = Audience.NOBODY
    db_session.commit()
    fails(client.get(f"{API}/profiles/{her.id}/contact", headers=his), 403, "NOT_SHARED")


def test_communication_eligibility(client, db_session, couple):
    (him, his), (her, hers) = couple
    check = eligibility.communication_eligibility
    assert check(db_session, him.user, her.user_id).reason == Ineligible.NOT_CONNECTED
    assert check(db_session, him.user, him.user_id).reason == Ineligible.MEMBER_UNAVAILABLE
    assert check(db_session, him.user, uuid.uuid4()).reason == Ineligible.MEMBER_UNAVAILABLE
    connect(client, his, hers, her)
    assert check(db_session, him.user, her.user_id).allowed
    assert check(db_session, her.user, him.user_id).allowed

    her.user.status = "suspended"
    db_session.commit()
    assert check(db_session, him.user, her.user_id).reason == Ineligible.MEMBER_UNAVAILABLE
    assert check(db_session, her.user, him.user_id).reason == Ineligible.ACCOUNT_INACTIVE
    her.user.status = "active"
    db_session.commit()

    ok(client.post(f"{API}/blocks/{her.id}", headers=his))
    assert check(db_session, her.user, him.user_id).reason == Ineligible.BLOCKED
    with pytest.raises(AppException) as refused:
        eligibility.require(check(db_session, her.user, him.user_id))
    # The blocked member is not told about the block.
    assert refused.value.code == "MEMBER_UNAVAILABLE"


# --- Blocks -----------------------------------------------------------------------------


def test_block_hides_both_ways_and_ends_everything(client, db_session, couple):
    (him, his), (her, hers) = couple
    connect(client, his, hers, her)
    pending = ok(send(client, his, other := woman(db_session)))["id"]
    ok(client.post(f"{API}/shortlist", json={"profile_id": str(her.id)}, headers=his))
    ok(client.post(f"{API}/shortlist", json={"profile_id": str(him.id)}, headers=hers))
    db_session.add(
        MatchRecommendation(
            user_id=him.user_id,
            profile_id=her.id,
            kind="recommended",
            batch_date=date.today(),
            rank=1,
            score=90,
        )
    )
    db_session.commit()
    assert code(her) in search_codes(client, his)

    ok(client.post(f"{API}/blocks/{her.id}", headers=his))
    ok(client.post(f"{API}/blocks/{her.id}", headers=his))  # Again: no change, no error.

    for headers, profile in ((his, her), (hers, him)):
        assert code(profile) not in search_codes(client, headers)
        fails(client.get(f"{API}/profiles/{profile.id}", headers=headers), 404)
        fails(client.get(f"{API}/matches/{profile.id}/score", headers=headers), 404)
        fails(send(client, headers, profile), 404)
        assert listing(client, headers, "connections") == []
        assert listing(client, headers, "shortlist") == []
    recommended = listing(client, his, "matches/recommended")
    assert [card["profile_id"] for card in recommended] == [code(other)]
    assert db_session.scalar(select(func.count(Connection.id))) == 0
    # Interests with others are untouched.
    assert db_session.get(Interest, uuid.UUID(pending)).status == InterestStatus.PENDING

    blocked = listing(client, his, "blocks")
    assert [item["profile_id"] for item in blocked] == [code(her)]
    assert listing(client, hers, "blocks") == []
    # Being blocked does not stop the other member blocking or reporting too.
    ok(client.post(f"{API}/blocks/{him.id}", headers=hers))

    ok(client.delete(f"{API}/blocks/{her.id}", headers=his))
    ok(client.delete(f"{API}/blocks/{her.id}", headers=his))
    assert code(her) not in search_codes(client, his)  # She still blocks him.
    ok(client.delete(f"{API}/blocks/{him.id}", headers=hers))
    assert code(her) in search_codes(client, his)
    # The ended connection is not restored.
    assert listing(client, his, "connections") == []


def test_block_closes_pending_interests_both_ways(client, db_session, couple):
    (him, his), (her, hers) = couple
    mine = ok(send(client, his, her))["id"]
    ok(client.post(f"{API}/blocks/{him.id}", headers=hers))
    # She received it, so it reads as declined; he can no longer reach her.
    assert db_session.get(Interest, uuid.UUID(mine)).status == InterestStatus.REJECTED
    fails(answer(client, hers, mine, "accept"), 409)

    ok(client.delete(f"{API}/blocks/{him.id}", headers=hers))
    theirs = ok(send(client, hers, him))["id"]
    ok(client.post(f"{API}/blocks/{him.id}", headers=hers))
    assert db_session.get(Interest, uuid.UUID(theirs)).status == InterestStatus.WITHDRAWN


def test_blocking_needs_an_existing_other_profile(client, couple):
    (him, his), _ = couple
    fails(client.post(f"{API}/blocks/{uuid.uuid4()}", headers=his), 404)
    fails(client.post(f"{API}/blocks/{him.id}", headers=his), 422)


# --- Shortlist --------------------------------------------------------------------------


def test_shortlist_is_private_and_limited(client, db_session, couple, monkeypatch):
    (him, his), (her, hers) = couple
    path = f"{API}/shortlist"
    ok(client.post(path, json={"profile_id": str(her.id), "note": "  Kind  "}, headers=his))
    ok(client.post(path, json={"profile_id": str(her.id), "note": "Call family"}, headers=his))
    items = listing(client, his, "shortlist")
    assert [(item["profile"]["profile_id"], item["note"]) for item in items] == [
        (code(her), "Call family")
    ]
    state = relation(client, his, her)
    assert state["shortlisted"] and state["note"] == "Call family"
    # Nothing tells her she was shortlisted.
    assert not relation(client, hers, him)["shortlisted"]
    assert listing(client, hers, "shortlist") == []

    ok(client.patch(f"{path}/{her.id}", json={"note": ""}, headers=his))
    assert listing(client, his, "shortlist")[0]["note"] is None
    fails(client.patch(f"{path}/{uuid.uuid4()}", json={"note": "x"}, headers=his), 404)
    fails(client.post(path, json={"profile_id": str(him.id)}, headers=his), 422)
    fails(client.post(path, json={"profile_id": str(her.id), "note": "x" * 201}, headers=his), 422)

    monkeypatch.setattr(get_settings(), "shortlist_max", 1)
    fails(client.post(path, json={"profile_id": str(woman(db_session).id)}, headers=his), 422)
    # Updating one already there is fine at the limit.
    ok(client.post(path, json={"profile_id": str(her.id)}, headers=his))

    # A profile that becomes hidden drops out of the list but can still be removed.
    her.privacy.hide_profile = True
    db_session.commit()
    assert listing(client, his, "shortlist") == []
    ok(client.delete(f"{path}/{her.id}", headers=his))
    ok(client.delete(f"{path}/{her.id}", headers=his))
    her.privacy.hide_profile = False
    db_session.commit()
    assert listing(client, his, "shortlist") == []


# --- Reports ----------------------------------------------------------------------------


def test_report_once_while_open_and_optionally_block(client, db_session, couple, published):
    (him, his), (her, hers) = couple
    path = f"{API}/reports"
    report = ok(
        client.post(
            path,
            json={"profile_id": str(her.id), "reason": "fake_profile", "details": " Fake photos "},
            headers=his,
        )
    )
    assert report["status"] == "open" and report["reason"] == "fake_profile"
    stored = db_session.get(UserReport, uuid.UUID(report["id"]))
    assert stored.details == "Fake photos" and stored.reported_user_id == her.user_id
    fails(client.post(path, json={"profile_id": str(her.id), "reason": "scam"}, headers=his), 409)
    fails(client.post(path, json={"profile_id": str(her.id), "reason": "bad"}, headers=his), 422)
    fails(client.post(path, json={"profile_id": str(him.id), "reason": "scam"}, headers=his), 422)

    ok(
        client.post(
            path,
            json={"profile_id": str(him.id), "reason": "harassment", "block": True},
            headers=hers,
        )
    )
    assert code(him) not in search_codes(client, hers)
    assert [event.name for event in published] == [EventName.PROFILE_REPORTED] * 2


def test_report_daily_limit(client, db_session, couple, monkeypatch):
    (_, his), _ = couple
    monkeypatch.setattr(get_settings(), "report_daily_limit", 1)
    for index, expected in enumerate((200, 403)):
        response = client.post(
            f"{API}/reports",
            json={"profile_id": str(woman(db_session).id), "reason": "other"},
            headers=his,
        )
        assert response.status_code == expected, (index, response.text)


# --- Concurrency, with real commits in separate sessions --------------------------------


@pytest.fixture
def committed():
    """Members committed for real, so that parallel sessions see them; removed after."""
    from app.db.session import engine

    made: list[uuid.UUID] = []

    def make(gender: str) -> tuple[uuid.UUID, uuid.UUID]:
        with Session(engine) as db:
            profile = man(db) if gender == "male" else woman(db)
            made.append(profile.user_id)
            return profile.user_id, profile.id

    yield make
    with Session(engine) as db:
        db.execute(delete(User).where(User.id.in_(made)))
        db.commit()


def in_parallel(*calls) -> list[object]:
    """Run each call in its own thread and session, all starting together."""
    from app.db.session import engine

    barrier = threading.Barrier(len(calls))
    results: list[object] = [None] * len(calls)

    def run(index: int, call) -> None:
        with Session(engine) as db:
            barrier.wait()
            try:
                results[index] = call(db)
            except AppException as error:
                results[index] = error

    threads = [threading.Thread(target=run, args=item) for item in enumerate(calls)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    return results


def _service_call(user_id: uuid.UUID, method: str, *args):
    def call(db: Session):
        return getattr(ConnectionService(db), method)(db.get(User, user_id), *args)

    return call


def _count(model, *conditions) -> int:
    from app.db.session import engine

    with Session(engine) as db:
        return db.scalar(select(func.count(model.id)).where(*conditions))


def test_crossing_interests_leave_one_pending(committed):
    him, his_profile = committed("male")
    her, her_profile = committed("female")
    results = in_parallel(
        _service_call(him, "send_interest", her_profile),
        _service_call(her, "send_interest", his_profile),
    )
    assert sum(isinstance(result, Interest) for result in results) == 1
    assert sum(isinstance(result, AppException) for result in results) == 1
    assert _count(Interest, Interest.sender_user_id.in_([him, her])) == 1


def test_parallel_accepts_make_one_connection(committed):
    him, _ = committed("male")
    her, her_profile = committed("female")
    from app.db.session import engine

    with Session(engine) as db:
        interest = ConnectionService(db).send_interest(db.get(User, him), her_profile).id
    results = in_parallel(
        *[_service_call(her, "respond", interest, InterestAction.ACCEPT) for _ in range(3)]
    )
    assert sum(isinstance(result, Interest) for result in results) == 1
    assert all(isinstance(result, Interest) or result.status_code == 409 for result in results), (
        results
    )
    assert _count(Connection, Connection.interest_id == interest) == 1


def test_accept_racing_withdraw_has_one_winner(committed):
    him, _ = committed("male")
    her, her_profile = committed("female")
    from app.db.session import engine

    with Session(engine) as db:
        interest = ConnectionService(db).send_interest(db.get(User, him), her_profile).id
    results = in_parallel(
        _service_call(her, "respond", interest, InterestAction.ACCEPT),
        _service_call(him, "respond", interest, InterestAction.WITHDRAW),
    )
    winners = [result for result in results if isinstance(result, Interest)]
    assert len(winners) == 1
    with Session(engine) as db:
        status = db.get(Interest, interest).status
    connections = _count(Connection, Connection.interest_id == interest)
    assert (status, connections) in ((InterestStatus.ACCEPTED, 1), (InterestStatus.WITHDRAWN, 0))


def test_parallel_sends_respect_the_daily_limit(committed, monkeypatch):
    monkeypatch.setattr(get_settings(), "interest_daily_limit", 2)
    him, _ = committed("male")
    targets = [committed("female")[1] for _ in range(4)]
    results = in_parallel(*[_service_call(him, "send_interest", target) for target in targets])
    assert sum(isinstance(result, Interest) for result in results) == 2
    assert _count(Interest, Interest.sender_user_id == him) == 2
