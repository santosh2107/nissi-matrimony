import threading
import uuid
from contextlib import contextmanager

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session
from starlette.websockets import WebSocketDisconnect

from app.cache.redis import get_sync_redis
from app.core import events
from app.core.config import get_settings
from app.core.events import EventName
from app.db.base import utc_now
from app.modules.auth.models import UserSession
from app.modules.chat import realtime
from app.modules.chat.models import Conversation, Message
from app.modules.chat.schemas import MessageSend
from app.modules.chat.service import ChatService
from app.modules.connections.models import InterestAction
from app.modules.connections.service import ConnectionService
from app.modules.users.models import RoleName, User
from tests.test_connections import connect, fails, in_parallel, man, ok, woman
from tests.test_profiles import headers_for, make_user, photo_bytes

API = "/api/v1"
PDF = b"%PDF-1.4\n1 0 obj << >> endobj\ntrailer << >>\n%%EOF\n"


@pytest.fixture
def couple(db_session):
    him, her = man(db_session), woman(db_session)
    return (him, headers_for(db_session, him.user)), (her, headers_for(db_session, her.user))


@pytest.fixture
def chat(client, couple):
    """A connected couple and their conversation's id."""
    (him, his), (her, hers) = couple
    connect(client, his, hers, her)
    conversation = ok(start(client, his, her))
    return (him, his), (her, hers), conversation["id"]


@pytest.fixture
def published():
    seen: list[events.Event] = []
    for name in EventName:
        events.subscribe(name, seen.append)
    yield seen
    for name in EventName:
        events.unsubscribe(name, seen.append)


def start(client, headers, profile):
    return client.post(
        f"{API}/conversations", json={"profile_id": str(profile.id)}, headers=headers
    )


def say(client, headers, conversation_id: str, body: str | None = "Hello", **extra):
    payload = {"client_message_id": extra.pop("client_message_id", new_id()), "body": body}
    return client.post(
        f"{API}/conversations/{conversation_id}/messages", json=payload | extra, headers=headers
    )


def new_id() -> str:
    return f"m-{uuid.uuid4().hex[:16]}"


def history(client, headers, conversation_id: str, **params) -> list[dict]:
    return ok(
        client.get(
            f"{API}/conversations/{conversation_id}/messages", params=params, headers=headers
        )
    )


def inbox(client, headers) -> tuple[list[dict], dict]:
    response = client.get(f"{API}/conversations", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["data"], response.json()["meta"]


def upload(client, headers, conversation_id: str, data: bytes, name="photo.png", kind="image/png"):
    return client.post(
        f"{API}/attachments",
        data={"conversation_id": conversation_id},
        files={"file": (name, data, kind)},
        headers=headers,
    )


# --- Who may chat ------------------------------------------------------------------------


def test_only_connected_members_can_start_a_conversation(client, couple):
    (him, his), (her, hers) = couple
    fails(start(client, his, her), 403, "NOT_CONNECTED")
    fails(start(client, his, him), 422)
    connect(client, his, hers, her)

    first = ok(start(client, his, her))
    assert ok(start(client, his, her))["id"] == first["id"]
    assert ok(start(client, hers, him))["id"] == first["id"]
    assert first["other_user_id"] == str(her.user_id)
    assert first["unread_count"] == 0 and first["last_message"] is None
    # An empty conversation is not listed until a message is sent.
    assert inbox(client, his)[0] == []


def test_outsiders_cannot_see_or_use_a_conversation(client, db_session, chat):
    (him, his), _, conversation_id = chat
    message = ok(say(client, his, conversation_id))
    outsider = headers_for(db_session, woman(db_session).user)
    staff = headers_for(db_session, make_user(db_session, RoleName.SUPPORT_STAFF))

    fails(client.get(f"{API}/conversations/{conversation_id}", headers=outsider), 404)
    fails(client.get(f"{API}/conversations/{conversation_id}/messages", headers=outsider), 404)
    fails(say(client, outsider, conversation_id), 404)
    fails(client.patch(f"{API}/messages/{message['id']}/read", headers=outsider), 404)
    fails(client.delete(f"{API}/messages/{message['id']}", headers=outsider), 404)
    fails(client.get(f"{API}/conversations", headers=staff), 403)
    fails(client.get(f"{API}/conversations"), 401)
    fails(client.get(f"{API}/conversations/{uuid.uuid4()}", headers=his), 404)


def test_a_block_or_suspension_stops_the_chat(client, db_session, chat):
    (him, his), (her, hers), conversation_id = chat
    ok(say(client, his, conversation_id))
    assert len(inbox(client, hers)[0]) == 1

    ok(client.post(f"{API}/blocks/{him.id}", headers=hers))
    for headers in (his, hers):
        fails(say(client, headers, conversation_id), 403, "MEMBER_UNAVAILABLE")
        fails(client.get(f"{API}/conversations/{conversation_id}/messages", headers=headers), 403)
        assert inbox(client, headers)[0] == []
    # Unblocking does not restore the connection, so the chat stays closed.
    ok(client.delete(f"{API}/blocks/{him.id}", headers=hers))
    fails(say(client, his, conversation_id), 403, "NOT_CONNECTED")

    him.user.status = "suspended"
    db_session.commit()
    fails(say(client, his, conversation_id), 401)


def test_a_suspended_member_cannot_be_written_to(client, db_session, chat):
    (him, his), (her, hers), conversation_id = chat
    her.user.status = "suspended"
    db_session.commit()
    fails(say(client, his, conversation_id), 403, "MEMBER_UNAVAILABLE")


# --- Sending, order and duplicates -------------------------------------------------------


def test_messages_are_ordered_and_duplicates_return_the_saved_message(client, db_session, chat):
    (him, his), (her, hers), conversation_id = chat
    sent = [ok(say(client, his, conversation_id, f"Message {n}")) for n in range(3)]
    assert [item["seq"] for item in sent] == [1, 2, 3]
    assert sent[0]["status"] == "sent" and sent[0]["sender_id"] == str(him.user_id)

    again = say(
        client, his, conversation_id, "Changed", client_message_id=sent[1]["client_message_id"]
    )
    assert again.json()["meta"] == {"created": False}
    assert again.json()["data"]["id"] == sent[1]["id"]
    assert again.json()["data"]["body"] == "Message 1"
    assert db_session.scalar(select(func.count(Message.id))) == 3

    # The same id in another conversation is a mistake, not a repeat.
    other = woman(db_session)
    connect(client, his, headers_for(db_session, other.user), other)
    elsewhere = ok(start(client, his, other))["id"]
    fails(say(client, his, elsewhere, client_message_id=sent[0]["client_message_id"]), 409)

    bodies = [item["body"] for item in history(client, hers, conversation_id)]
    assert bodies == ["Message 0", "Message 1", "Message 2"]


def test_message_content_is_checked(client, chat, monkeypatch):
    (_, his), _, conversation_id = chat
    monkeypatch.setattr(get_settings(), "chat_message_max_length", 10)
    fails(say(client, his, conversation_id, "   "), 422)
    fails(say(client, his, conversation_id, None), 422)
    fails(say(client, his, conversation_id, "x" * 11), 422)
    fails(say(client, his, conversation_id, client_message_id="short"), 422)
    fails(say(client, his, conversation_id, client_message_id="has spaces in it"), 422)
    assert ok(say(client, his, conversation_id, "  trimmed  "))["body"] == "trimmed"


def test_sending_is_rate_limited(client, chat, monkeypatch):
    (_, his), _, conversation_id = chat
    monkeypatch.setattr(get_settings(), "chat_messages_per_minute", 2)
    ok(say(client, his, conversation_id))
    ok(say(client, his, conversation_id))
    fails(say(client, his, conversation_id), 429)


def test_history_pages_back_and_catches_up(client, chat):
    (_, his), (_, hers), conversation_id = chat
    for n in range(1, 6):
        ok(say(client, his, conversation_id, f"#{n}"))

    def seqs(**params):
        return [item["seq"] for item in history(client, hers, conversation_id, **params)]

    assert seqs(limit=2) == [4, 5]
    assert seqs(limit=2, before_seq=4) == [2, 3]
    assert seqs(limit=2, before_seq=2) == [1]
    assert seqs(after_seq=2) == [3, 4, 5]
    assert seqs(after_seq=2, limit=1) == [3]
    assert seqs(after_seq=5) == []
    fails(client.get(f"{API}/conversations/{conversation_id}/messages?limit=0", headers=hers), 422)


# --- Receipts, unread counts and deleting ------------------------------------------------


def test_receipts_and_unread_counts(client, chat):
    (him, his), (her, hers), conversation_id = chat
    first = ok(say(client, his, conversation_id, "One"))
    second = ok(say(client, his, conversation_id, "Two"))

    items, meta = inbox(client, hers)
    assert meta == {"unread_total": 2}
    assert items[0]["unread_count"] == 2 and items[0]["last_message"]["body"] == "Two"
    assert items[0]["last_message"]["status"] is None  # Only the sender sees status.
    assert inbox(client, his)[1] == {"unread_total": 0}

    history(client, hers, conversation_id)  # Fetching delivers.
    assert [item["status"] for item in history(client, his, conversation_id)] == [
        "delivered",
        "delivered",
    ]
    ok(client.patch(f"{API}/messages/{first['id']}/read", headers=hers))
    assert [item["status"] for item in history(client, his, conversation_id)] == [
        "read",
        "delivered",
    ]
    assert inbox(client, hers)[1] == {"unread_total": 1}
    ok(client.patch(f"{API}/messages/{second['id']}/read", headers=hers))
    assert inbox(client, hers)[1] == {"unread_total": 0}
    assert (
        ok(client.get(f"{API}/conversations/{conversation_id}", headers=his))["read_up_to_seq"] == 2
    )
    # Reading your own message changes nothing.
    ok(client.patch(f"{API}/messages/{second['id']}/read", headers=his))
    assert (
        ok(client.get(f"{API}/conversations/{conversation_id}", headers=hers))["read_up_to_seq"]
        == 0
    )


def test_delete_for_me_leaves_the_other_copy(client, chat):
    (_, his), (_, hers), conversation_id = chat
    first = ok(say(client, his, conversation_id, "Keep"))
    second = ok(say(client, his, conversation_id, "Hide"))
    assert inbox(client, hers)[1] == {"unread_total": 2}

    ok(client.delete(f"{API}/messages/{second['id']}", headers=hers))
    ok(client.delete(f"{API}/messages/{second['id']}", headers=hers))  # Again: no change.
    assert [item["id"] for item in history(client, hers, conversation_id)] == [first["id"]]
    assert len(history(client, his, conversation_id)) == 2
    items, meta = inbox(client, hers)
    assert meta == {"unread_total": 1} and items[0]["last_message"]["body"] == "Keep"
    fails(client.delete(f"{API}/messages/{uuid.uuid4()}", headers=hers), 404)


# --- Presence and offline notice ---------------------------------------------------------


def test_presence_respects_the_privacy_setting(client, chat):
    (him, his), (her, hers), conversation_id = chat

    def presence():
        return ok(client.get(f"{API}/conversations/{conversation_id}", headers=his))["presence"]

    assert presence()["online"] is False
    realtime.mark_online(get_sync_redis(), her.user_id, "device-1")
    assert presence()["online"] is True
    realtime.mark_offline(get_sync_redis(), her.user_id, "device-1")
    assert presence()["online"] is False

    privacy = ok(
        client.patch(f"{API}/profiles/me/privacy", json={"show_online_status": False}, headers=hers)
    )
    assert privacy["show_online_status"] is False
    realtime.mark_online(get_sync_redis(), her.user_id, "device-1")
    assert presence() == {"online": None, "last_seen_at": None}


def test_offline_members_get_a_notice_without_the_text(client, chat, published):
    (him, his), (her, hers), conversation_id = chat
    ok(say(client, his, conversation_id, "Secret words"))
    notices = [e for e in published if e.name == EventName.MESSAGE_RECEIVED_OFFLINE]
    assert len(notices) == 1
    assert notices[0].subject_user_id == her.user_id
    assert set(notices[0].ids) == {"conversation_id", "message_id"}
    assert "Secret" not in repr(notices[0])

    realtime.mark_online(get_sync_redis(), her.user_id, "device-1")
    ok(say(client, his, conversation_id))
    assert len([e for e in published if e.name == EventName.MESSAGE_RECEIVED_OFFLINE]) == 1


# --- Reporting ---------------------------------------------------------------------------


def test_report_a_conversation_and_block(client, chat, published):
    (him, his), (her, hers), conversation_id = chat
    ok(say(client, his, conversation_id, "Rude"))
    path = f"{API}/conversations/{conversation_id}/report"
    report = ok(client.post(path, json={"reason": "harassment", "block": True}, headers=hers))
    assert report["status"] == "open" and report["reason"] == "harassment"
    fails(say(client, his, conversation_id), 403)
    # Members may still report after the block, but only once while it is open.
    fails(client.post(path, json={"reason": "scam"}, headers=hers), 409)
    ok(client.post(path, json={"reason": "scam"}, headers=his))
    fails(client.post(path, json={"reason": "made_up"}, headers=his), 422)
    assert EventName.CONVERSATION_REPORTED in [e.name for e in published]


# --- Attachments -------------------------------------------------------------------------


def test_photos_are_reencoded_and_served_only_to_members(client, db_session, chat):
    (him, his), (her, hers), conversation_id = chat
    attachment = ok(upload(client, his, conversation_id, photo_bytes((3000, 2000), fmt="PNG")))
    assert attachment["kind"] == "image" and attachment["content_type"] == "image/jpeg"
    assert attachment["file_name"] == "photo.jpg"
    assert max(attachment["width"], attachment["height"]) == get_settings().chat_image_max_dimension

    # Only the uploader can send it, once, in its own conversation.
    fails(say(client, hers, conversation_id, None, attachment_id=attachment["id"]), 404)
    sent = ok(say(client, his, conversation_id, None, attachment_id=attachment["id"]))
    assert sent["kind"] == "image" and sent["body"] is None
    fails(say(client, his, conversation_id, None, attachment_id=attachment["id"]), 409)

    received = history(client, hers, conversation_id)[0]["attachment"]
    full = client.get(f"{API}{received['url']}")
    assert full.status_code == 200 and full.headers["content-type"] == "image/jpeg"
    assert full.headers["cache-control"].startswith("private")
    assert client.get(f"{API}{received['thumbnail_url']}").status_code == 200
    fails(client.get(f"{API}{received['url'][:-4]}0000"), 404)

    ok(client.post(f"{API}/blocks/{him.id}", headers=hers))
    fails(client.get(f"{API}{received['url']}"), 404)


def test_documents_and_refused_files(client, chat):
    (_, his), (_, hers), conversation_id = chat
    document = ok(upload(client, his, conversation_id, PDF, "Biodata.final.pdf", "application/pdf"))
    assert document["kind"] == "document" and document["thumbnail_url"] is None
    assert document["file_name"] == "Biodata.final.pdf"
    ok(say(client, his, conversation_id, "My biodata", attachment_id=document["id"]))

    received = history(client, hers, conversation_id)[0]
    assert received["kind"] == "document" and received["body"] == "My biodata"
    file = client.get(f"{API}{received['attachment']['url']}")
    assert file.status_code == 200 and file.content == PDF
    assert file.headers["content-disposition"] == 'attachment; filename="Biodata.final.pdf"'
    thumbnail = received["attachment"]["url"].replace("/full?", "/thumbnail?")
    fails(client.get(f"{API}{thumbnail}"), 404)

    fails(upload(client, his, conversation_id, b"MZ\x90\x00 not allowed", "a.exe"), 422)
    fails(upload(client, his, conversation_id, b"<svg/>", "a.svg", "image/svg+xml"), 422)


def test_attachment_limits_and_the_scanner_switch(client, db_session, chat, monkeypatch):
    (_, his), (_, hers), conversation_id = chat
    outsider = headers_for(db_session, woman(db_session).user)
    fails(upload(client, outsider, conversation_id, PDF, "a.pdf"), 404)

    monkeypatch.setattr(get_settings(), "chat_attachment_max_bytes", len(PDF) - 1)
    fails(upload(client, his, conversation_id, PDF, "a.pdf"), 422)
    monkeypatch.setattr(get_settings(), "chat_attachment_max_bytes", 10_000_000)

    monkeypatch.setattr(
        get_settings(), "chat_attachments_per_hour", 2
    )  # The refused upload above counts too.
    ok(upload(client, his, conversation_id, PDF, "a.pdf"))
    fails(upload(client, his, conversation_id, PDF, "a.pdf"), 429)

    monkeypatch.setattr(get_settings(), "chat_attachment_scanner", "disabled")
    fails(upload(client, hers, conversation_id, PDF, "a.pdf"), 403, "ATTACHMENTS_DISABLED")


# --- The real-time socket ----------------------------------------------------------------


class Socket:
    """Reads frames until the one wanted arrives, keeping the others for later."""

    def __init__(self, websocket) -> None:
        self.websocket = websocket
        self.waiting: list[dict] = []

    def send(self, **frame) -> None:
        self.websocket.send_json(frame)

    def expect(self, kind: str, **fields) -> dict:
        def matches(frame: dict) -> bool:
            return frame.get("type") == kind and all(frame.get(k) == v for k, v in fields.items())

        for index, frame in enumerate(self.waiting):
            if matches(frame):
                return self.waiting.pop(index)
        while True:
            frame = self.websocket.receive_json()
            if matches(frame):
                return frame
            self.waiting.append(frame)


def token_of(headers: dict) -> str:
    return headers["Authorization"].removeprefix("Bearer ")


@pytest.fixture
def sockets(client, db_session):
    """Socket actions run in worker threads; here they share the test's session, one
    at a time, so they see the test's data."""
    from app.db.session import get_db, get_session_factory
    from app.main import app

    lock = threading.Lock()

    @contextmanager
    def shared():
        with lock:
            yield db_session

    def locked_db():
        with lock:
            yield db_session

    app.dependency_overrides[get_session_factory] = lambda: shared
    app.dependency_overrides[get_db] = locked_db

    @contextmanager
    def open_socket(headers):
        with client.websocket_connect(f"{API}/ws/chat") as websocket:
            websocket.send_json({"type": "auth", "token": token_of(headers)})
            socket = Socket(websocket)
            socket.expect("ready")
            yield socket

    return open_socket


def refused(websocket) -> None:
    with pytest.raises(WebSocketDisconnect) as closed:
        while True:
            websocket.receive_json()
    assert closed.value.code == 4401


def test_the_socket_needs_a_member_token_first(client, db_session, sockets, monkeypatch):
    member = headers_for(db_session, man(db_session).user)
    staff = headers_for(db_session, make_user(db_session, RoleName.SUPPORT_STAFF))
    for first in (
        {"type": "auth", "token": "not-a-token"},
        {"type": "auth", "token": token_of(staff)},
        {"type": "send", "token": token_of(member)},
    ):
        with client.websocket_connect(f"{API}/ws/chat") as websocket:
            websocket.send_json(first)
            refused(websocket)

    monkeypatch.setattr(get_settings(), "chat_auth_timeout_seconds", 1)
    with client.websocket_connect(f"{API}/ws/chat") as websocket:
        refused(websocket)


def test_live_messages_receipts_and_typing(client, chat, sockets):
    (him, his), (her, hers), conversation_id = chat
    redis = get_sync_redis()
    with sockets(his) as he, sockets(hers) as she:
        assert realtime.is_online(redis, him.user_id)
        assert (
            ok(client.get(f"{API}/conversations/{conversation_id}", headers=his))["presence"][
                "online"
            ]
            is True
        )

        he.send(
            type="send", conversation_id=conversation_id, client_message_id="m-live-0001", body="Hi"
        )
        ack = he.expect("ack", client_message_id="m-live-0001")
        assert ack["message"]["seq"] == 1 and ack["message"]["status"] == "sent"
        echo = he.expect("message")
        assert echo["message"]["id"] == ack["message"]["id"]

        arrived = she.expect("message")["message"]
        assert arrived["body"] == "Hi" and arrived["status"] is None
        delivered = he.expect("receipt", status="delivered")
        assert delivered["up_to_seq"] == 1 and delivered["user_id"] == str(her.user_id)

        she.send(type="typing", conversation_id=conversation_id)
        assert he.expect("typing")["user_id"] == str(her.user_id)

        she.send(type="read", conversation_id=conversation_id, seq=1)
        assert he.expect("receipt", status="read")["up_to_seq"] == 1
        assert she.expect("receipt", status="read")["up_to_seq"] == 1  # Her other devices.

        # A repeat after a lost ack returns the same message.
        he.send(
            type="send", conversation_id=conversation_id, client_message_id="m-live-0001", body="Hi"
        )
        assert he.expect("ack", client_message_id="m-live-0001")["message"]["id"] == arrived["id"]

        he.send(
            type="send", conversation_id=conversation_id, client_message_id="m-live-0002", body=" "
        )
        error = he.expect("error", client_message_id="m-live-0002")
        assert error["code"] == "VALIDATION_ERROR"
        he.send(type="send", conversation_id="not-an-id", client_message_id="m-live-0003")
        assert he.expect("error", client_message_id="m-live-0003")["code"] == "VALIDATION_ERROR"
        he.send(type="dance")
        assert he.expect("error")["code"] == "UNKNOWN_EVENT"
        he.send(type="ping")
        he.expect("pong")

    assert not realtime.is_online(redis, him.user_id)
    assert len(history(client, hers, conversation_id)) == 1


def test_the_socket_checks_every_action(client, db_session, chat, sockets):
    (him, his), (her, hers), conversation_id = chat
    with sockets(his) as he:
        ok(client.post(f"{API}/blocks/{him.id}", headers=hers))
        he.send(
            type="send", conversation_id=conversation_id, client_message_id="m-blocked-01", body="?"
        )
        error = he.expect("error", client_message_id="m-blocked-01")
        assert error["code"] == "MEMBER_UNAVAILABLE"
        he.send(type="typing", conversation_id=conversation_id)
        assert he.expect("error")["code"] == "MEMBER_UNAVAILABLE"

        session = db_session.scalars(
            select(UserSession).where(UserSession.user_id == him.user_id)
        ).one()
        session.revoked_at = utc_now()
        db_session.commit()
        he.send(type="ping")
        assert he.expect("error")["code"] == "UNAUTHORIZED"
        refused(he.websocket)
    assert db_session.scalar(select(func.count(Message.id))) == 0


# --- Concurrency, with real commits in separate sessions ---------------------------------


@pytest.fixture
def connected_pair():
    """Two connected members and their conversation, committed for real."""
    from app.db.session import engine

    with Session(engine) as db:
        him, her = man(db), woman(db)
        service = ConnectionService(db)
        interest = service.send_interest(him.user, her.id)
        service.respond(her.user, interest.id, InterestAction.ACCEPT)
        conversation = ChatService(db, get_sync_redis()).start(him.user, her.id)
        ids = him.user_id, her.user_id, conversation.id
    yield ids
    with Session(engine) as db:
        db.execute(delete(User).where(User.id.in_(ids[:2])))
        db.commit()


def _send(user_id, conversation_id, client_message_id):
    def call(db: Session):
        data = MessageSend(client_message_id=client_message_id, body="Hello")
        return ChatService(db, get_sync_redis()).send(db.get(User, user_id), conversation_id, data)

    return call


def test_parallel_repeats_save_one_message(connected_pair):
    him, _, conversation_id = connected_pair
    results = in_parallel(*[_send(him, conversation_id, "m-same-000001") for _ in range(4)])
    assert all(isinstance(result, tuple) for result in results), results
    assert len({message.id for message, _ in results}) == 1
    assert sum(created for _, created in results) == 1


def test_parallel_sends_get_consecutive_numbers(connected_pair):
    from app.db.session import engine

    him, her, conversation_id = connected_pair
    calls = [_send(him, conversation_id, f"m-him-{n:06}") for n in range(3)]
    calls += [_send(her, conversation_id, f"m-her-{n:06}") for n in range(3)]
    results = in_parallel(*calls)
    assert all(isinstance(result, tuple) for result in results), results
    assert sorted(message.seq for message, _ in results) == [1, 2, 3, 4, 5, 6]
    with Session(engine) as db:
        assert db.get(Conversation, conversation_id).last_seq == 6
