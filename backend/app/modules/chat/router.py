import asyncio
import contextlib
import json
import logging
import uuid
from typing import Annotated, Any

import anyio
from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Query,
    Response,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.concurrency import run_in_threadpool
from pydantic import ValidationError
from redis import Redis
from sqlalchemy.orm import Session

from app.cache.redis import get_redis, get_sync_redis
from app.core.config import get_settings
from app.core.exceptions import AppException, NotFoundException, UnauthorizedException
from app.core.responses import ApiResponse, success_response
from app.core.storage import MediaStorage, get_media_storage
from app.db.base import utc_now
from app.db.session import SessionFactory, get_db, get_session_factory
from app.modules.auth.dependencies import CurrentUser, authenticate_token, require_roles
from app.modules.chat import attachments, realtime
from app.modules.chat.attachments import Variant
from app.modules.chat.models import AttachmentKind
from app.modules.chat.schemas import (
    AttachmentRead,
    ConversationRead,
    ConversationReportRead,
    ConversationReportWrite,
    ConversationStart,
    HistoryQuery,
    MessageRead,
    MessageSend,
)
from app.modules.chat.service import ChatService
from app.modules.users.models import RoleName, User, UserStatus

logger = logging.getLogger(__name__)

Db = Annotated[Session, Depends(get_db)]
Cache = Annotated[Redis, Depends(get_sync_redis)]
Storage = Annotated[MediaStorage, Depends(get_media_storage)]
members_only = [Depends(require_roles(RoleName.MEMBER))]

conversations_router = APIRouter(dependencies=members_only)
messages_router = APIRouter(dependencies=members_only)
attachments_router = APIRouter()
socket_router = APIRouter()


# --- Conversations -----------------------------------------------------------------------


@conversations_router.get("", response_model=ApiResponse[list[ConversationRead]])
def list_conversations(user: CurrentUser, db: Db, redis: Cache) -> dict:
    """Conversations the member can still use, latest first; `meta.unread_total`."""
    items = ChatService(db, redis).conversation_list(user)
    return success_response(items, meta={"unread_total": sum(i.unread_count for i in items)})


@conversations_router.post("", response_model=ApiResponse[ConversationRead])
def start_conversation(data: ConversationStart, user: CurrentUser, db: Db, redis: Cache) -> dict:
    """Open the conversation with a connected member, creating it the first time."""
    service = ChatService(db, redis)
    conversation = service.start(user, data.profile_id)
    return success_response(service.conversation(user, conversation.id))


@conversations_router.get("/{conversation_id}", response_model=ApiResponse[ConversationRead])
def read_conversation(conversation_id: uuid.UUID, user: CurrentUser, db: Db, redis: Cache) -> dict:
    return success_response(ChatService(db, redis).conversation(user, conversation_id))


@conversations_router.get(
    "/{conversation_id}/messages", response_model=ApiResponse[list[MessageRead]]
)
def history(
    conversation_id: uuid.UUID,
    query: Annotated[HistoryQuery, Query()],
    user: CurrentUser,
    db: Db,
    redis: Cache,
) -> dict:
    """Messages oldest first. `before_seq` pages back through history; `after_seq`
    returns what arrived since, to catch up after reconnecting."""
    service = ChatService(db, redis)
    items = service.history(
        user,
        conversation_id,
        before_seq=query.before_seq,
        after_seq=query.after_seq,
        limit=query.limit,
    )
    return success_response([service.to_read(item, user.id) for item in items])


@conversations_router.post("/{conversation_id}/messages", response_model=ApiResponse[MessageRead])
def send_message(
    conversation_id: uuid.UUID, data: MessageSend, user: CurrentUser, db: Db, redis: Cache
) -> dict:
    """Send without the socket. Repeating a `client_message_id` returns the saved message."""
    service = ChatService(db, redis)
    message, created = service.send(user, conversation_id, data)
    return success_response(service.to_read(message, user.id), meta={"created": created})


@conversations_router.post(
    "/{conversation_id}/report", response_model=ApiResponse[ConversationReportRead]
)
def report_conversation(
    conversation_id: uuid.UUID,
    data: ConversationReportWrite,
    user: CurrentUser,
    db: Db,
    redis: Cache,
) -> dict:
    report = ChatService(db, redis).report(user, conversation_id, data)
    return success_response(ConversationReportRead.model_validate(report, from_attributes=True))


# --- Messages ----------------------------------------------------------------------------


@messages_router.patch("/{message_id}/read", response_model=ApiResponse[dict])
def read_message(message_id: uuid.UUID, user: CurrentUser, db: Db, redis: Cache) -> dict:
    """Mark this message, and every earlier one, read."""
    ChatService(db, redis).mark_read(user, message_id)
    return success_response({"read": True})


@messages_router.delete("/{message_id}", response_model=ApiResponse[None])
def delete_message(message_id: uuid.UUID, user: CurrentUser, db: Db, redis: Cache) -> dict:
    """Delete for yourself; the other member still has it."""
    ChatService(db, redis).delete_for_me(user, message_id)
    return success_response(None)


# --- Attachments -------------------------------------------------------------------------


@attachments_router.post("", response_model=ApiResponse[AttachmentRead], dependencies=members_only)
def upload_attachment(
    conversation_id: Annotated[uuid.UUID, Form()],
    file: Annotated[UploadFile, File(description="JPEG, PNG or WebP photo, or a PDF")],
    user: CurrentUser,
    db: Db,
    redis: Cache,
    storage: Storage,
) -> dict:
    """Upload a file, then send it with `attachment_id`."""
    limit = get_settings().chat_attachment_max_bytes
    data = file.file.read(limit + 1)
    service = ChatService(db, redis)
    attachment = service.upload(user, conversation_id, data, file.filename, storage)
    return success_response(service._attachment_read(attachment, user.id))


@attachments_router.get("/{attachment_id}/{variant}", include_in_schema=False)
def download_attachment(
    attachment_id: uuid.UUID,
    variant: Variant,
    viewer: uuid.UUID,
    expires: int,
    signature: Annotated[str, Query(max_length=64)],
    db: Db,
    redis: Cache,
    storage: Storage,
) -> Response:
    """The file, through a signed link. Access is checked again here, so a block
    or an ended connection takes effect at once."""
    not_found = NotFoundException("File not found")
    if not attachments.check_signature(attachment_id, variant, viewer, expires, signature):
        raise not_found
    viewer_user = db.get(User, viewer)
    if viewer_user is None or viewer_user.status != UserStatus.ACTIVE:
        raise not_found
    attachment = ChatService(db, redis).attachment_for(viewer_user, attachment_id)
    if variant == Variant.THUMBNAIL and attachment.kind != AttachmentKind.IMAGE:
        raise not_found
    data = storage.read(attachments.storage_key(attachment, variant))
    if data is None:
        raise not_found
    headers = {"Cache-Control": "private, max-age=300", "X-Content-Type-Options": "nosniff"}
    if attachment.kind == AttachmentKind.DOCUMENT:
        headers["Content-Disposition"] = f'attachment; filename="{attachment.file_name}"'
    return Response(content=data, media_type=attachment.content_type, headers=headers)


# --- Real-time socket --------------------------------------------------------------------

CLOSE_UNAUTHORIZED = 4401


class _Closed(Exception):
    pass


class ChatConnection:
    """One device's socket. Every action signs in again with the token and checks the
    member may still use the conversation, so sign-out, suspension and blocks stop it."""

    def __init__(self, websocket: WebSocket, factory: SessionFactory, token: str, user_id):
        self.websocket = websocket
        self.factory = factory
        self.token = token
        self.user_id = user_id
        self.connection_id = uuid.uuid4().hex
        self.redis = get_sync_redis()
        self.send_lock = asyncio.Lock()

    async def send(self, payload: dict[str, Any]) -> None:
        async with self.send_lock:
            await self.websocket.send_json(payload)

    def _in_session(self, action):
        with self.factory() as db:
            auth = authenticate_token(db, self.token)
            if RoleName.MEMBER not in auth.user.roles:
                raise UnauthorizedException("Only members can chat")
            return action(ChatService(db, self.redis), auth.user)

    async def act(self, action):
        return await run_in_threadpool(self._in_session, action)

    async def run(self) -> None:
        await run_in_threadpool(realtime.mark_online, self.redis, self.user_id, self.connection_id)
        pubsub = (await get_redis()).pubsub()
        await pubsub.subscribe(realtime.channel(self.user_id))
        reader = asyncio.create_task(self._forward(pubsub))
        try:
            await self.send({"type": "ready", "user_id": str(self.user_id)})
            while True:
                event = await self.websocket.receive_json()
                await self._handle(event if isinstance(event, dict) else {})
        except (WebSocketDisconnect, _Closed):
            pass
        except (json.JSONDecodeError, ValueError):
            await self._close()
        finally:
            reader.cancel()
            # Shielded, so a cancelled connection still goes offline and lets go of Redis.
            with anyio.CancelScope(shield=True):
                with contextlib.suppress(Exception):
                    await pubsub.unsubscribe()
                    await pubsub.aclose()
                await run_in_threadpool(self._leave)

    def _leave(self) -> None:
        realtime.mark_offline(self.redis, self.user_id, self.connection_id)
        with contextlib.suppress(Exception), self.factory() as db:
            user = db.get(User, self.user_id)
            if user is not None:
                user.last_active_at = utc_now()
                db.commit()

    async def _forward(self, pubsub) -> None:
        """Pass events from the member's channel to this device."""
        async for item in pubsub.listen():
            if item.get("type") != "message":
                continue
            try:
                payload = json.loads(item["data"])
            except (TypeError, ValueError):
                continue
            if payload.get("type") == "session_ended":
                # Suspended or closed: the device must sign in again, and cannot.
                with contextlib.suppress(Exception):
                    await self.websocket.close(code=CLOSE_UNAUTHORIZED)
                return
            message = payload.get("message") if payload.get("type") == "message" else None
            if message and message.get("sender_id") != str(self.user_id):
                conversation_id = uuid.UUID(message["conversation_id"])
                seq = int(message["seq"])
                with contextlib.suppress(AppException):
                    await self.act(
                        lambda service, user, c=conversation_id, s=seq: service.mark_delivered(
                            user, c, s
                        )
                    )
            with contextlib.suppress(Exception):
                await self.send(payload)

    async def _close(self) -> None:
        with contextlib.suppress(Exception):
            await self.websocket.close(code=CLOSE_UNAUTHORIZED)
        raise _Closed

    async def _handle(self, event: dict[str, Any]) -> None:
        kind = event.get("type")
        client_message_id = event.get("client_message_id")
        try:
            if kind == "ping":
                await self.act(lambda service, user: None)
                await run_in_threadpool(
                    realtime.mark_online, self.redis, self.user_id, self.connection_id
                )
                await self.send({"type": "pong"})
            elif kind == "send":
                conversation_id = uuid.UUID(str(event.get("conversation_id")))
                data = MessageSend.model_validate(event)

                def send(service: ChatService, user: User):
                    message, _ = service.send(user, conversation_id, data)
                    return service.to_read(message, user.id).model_dump(mode="json")

                message = await self.act(send)
                await self.send(
                    {"type": "ack", "client_message_id": data.client_message_id, "message": message}
                )
            elif kind == "typing":
                conversation_id = uuid.UUID(str(event.get("conversation_id")))
                await self.act(lambda service, user: service.typing(user, conversation_id))
            elif kind == "read":
                conversation_id = uuid.UUID(str(event.get("conversation_id")))
                seq = int(event.get("seq", 0))
                await self.act(lambda service, user: service.read_up_to(user, conversation_id, seq))
            else:
                await self.send(
                    {"type": "error", "code": "UNKNOWN_EVENT", "message": "Unknown event"}
                )
        except UnauthorizedException as error:
            await self.send({"type": "error", "code": error.code, "message": error.message})
            await self._close()
        except AppException as error:
            await self.send(
                {
                    "type": "error",
                    "code": error.code,
                    "message": error.message,
                    "client_message_id": client_message_id,
                }
            )
        except (ValidationError, ValueError, TypeError):
            await self.send(
                {
                    "type": "error",
                    "code": "VALIDATION_ERROR",
                    "message": "The event is not valid",
                    "client_message_id": client_message_id,
                }
            )


def _sign_in(factory: SessionFactory, token: object) -> uuid.UUID | None:
    if not isinstance(token, str) or not token:
        return None
    with factory() as db:
        try:
            auth = authenticate_token(db, token)
        except AppException:
            return None
        return auth.user.id if RoleName.MEMBER in auth.user.roles else None


@socket_router.websocket("/ws/chat")
async def chat_socket(
    websocket: WebSocket, factory: Annotated[SessionFactory, Depends(get_session_factory)]
) -> None:
    """Send `{"type": "auth", "token": "<access token>"}` first; the token never goes in
    the URL, where logs would keep it. Then `send`, `typing`, `read` and `ping`."""
    await websocket.accept()
    try:
        first = await asyncio.wait_for(
            websocket.receive_json(), get_settings().chat_auth_timeout_seconds
        )
    except (TimeoutError, WebSocketDisconnect, ValueError):
        with contextlib.suppress(Exception):
            await websocket.close(code=CLOSE_UNAUTHORIZED)
        return
    token = first.get("token") if isinstance(first, dict) and first.get("type") == "auth" else None
    user_id = await run_in_threadpool(_sign_in, factory, token)
    if user_id is None:
        with contextlib.suppress(Exception):
            await websocket.send_json(
                {"type": "error", "code": "UNAUTHORIZED", "message": "Sign in to chat"}
            )
            await websocket.close(code=CLOSE_UNAUTHORIZED)
        return
    await ChatConnection(websocket, factory, token, user_id).run()
