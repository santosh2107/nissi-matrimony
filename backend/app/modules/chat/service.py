import uuid

from redis import Redis
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import events
from app.core.config import get_settings
from app.core.events import Event, EventName
from app.core.exceptions import (
    ConflictException,
    ForbiddenException,
    NotFoundException,
    ValidationException,
)
from app.core.rate_limit import enforce_rate_limit
from app.core.storage import MediaStorage, delete_quietly
from app.db.base import utc_now
from app.modules.chat import attachments, realtime
from app.modules.chat.attachments import Variant
from app.modules.chat.models import (
    AttachmentKind,
    Conversation,
    ConversationReport,
    Message,
    MessageAttachment,
    MessageKind,
    MessageReceipt,
)
from app.modules.chat.repository import (
    AttachmentRepository,
    ConversationReportRepository,
    ConversationRepository,
    MessageRepository,
    ReceiptRepository,
)
from app.modules.chat.schemas import (
    AttachmentRead,
    ConversationRead,
    ConversationReportWrite,
    MessageRead,
    MessageSend,
    MessageStatus,
    Presence,
)
from app.modules.connections import eligibility
from app.modules.connections.service import ConnectionService
from app.modules.discovery.service import DiscoveryService
from app.modules.moderation.categories import require_category
from app.modules.moderation.models import ReportKind
from app.modules.profiles.repository import ProfileRepository
from app.modules.profiles.visibility import prime_relations
from app.modules.users.models import RoleName, User


class ChatService:
    def __init__(self, db: Session, redis: Redis) -> None:
        self.db = db
        self.redis = redis
        self.conversations = ConversationRepository(db)
        self.messages = MessageRepository(db)
        self.receipts = ReceiptRepository(db)
        self.attachments = AttachmentRepository(db)

    # --- Who may do what ---------------------------------------------------------------

    @staticmethod
    def other_member(conversation: Conversation, user_id: uuid.UUID) -> uuid.UUID:
        return (
            conversation.user_b_id if conversation.user_a_id == user_id else conversation.user_a_id
        )

    def _membership(self, user: User, conversation_id: uuid.UUID) -> Conversation:
        """The conversation, if the user is in it. Others get 404, as if it did not exist."""
        conversation = self.conversations.get(conversation_id)
        if conversation is None or user.id not in (conversation.user_a_id, conversation.user_b_id):
            raise NotFoundException("Conversation not found")
        return conversation

    def conversation_for(
        self, user: User, conversation_id: uuid.UUID, *, sending: bool = False
    ) -> Conversation:
        """A conversation the user may use now: checked on every action, so a block,
        suspension or ended connection stops it at once. `sending` also needs the plan's
        chat feature."""
        conversation = self._membership(user, conversation_id)
        eligibility.require(
            eligibility.communication_eligibility(
                self.db, user, self.other_member(conversation, user.id), sending=sending
            )
        )
        return conversation

    def start(self, user: User, profile_id: uuid.UUID) -> Conversation:
        profile = DiscoveryService(self.db).get_visible(user, profile_id)
        if profile.user_id == user.id:
            raise ValidationException("This is your own profile")
        eligibility.require(
            eligibility.communication_eligibility(self.db, user, profile.user_id, sending=True)
        )
        conversation = self.conversations.open_between(user.id, profile.user_id)
        self.db.commit()
        return conversation

    # --- Sending -----------------------------------------------------------------------

    def send(
        self, user: User, conversation_id: uuid.UUID, data: MessageSend
    ) -> tuple[Message, bool]:
        """Save and publish a message. Sending the same `client_message_id` again returns
        the saved message and publishes nothing; the bool says whether it is new."""
        existing = self.messages.by_client_id(user.id, data.client_message_id)
        if existing is not None:
            return self._repeat(existing, conversation_id), False
        conversation = self.conversation_for(user, conversation_id, sending=True)
        settings = get_settings()
        enforce_rate_limit(
            self.redis,
            f"chat:send:{user.id}",
            limit=settings.chat_messages_per_minute,
            window_seconds=60,
        )
        kind, body, attachment_id = self._content(user, conversation, data)
        now = utc_now()
        recipient = self.other_member(conversation, user.id)
        try:
            seq = self.conversations.next_seq(conversation.id, now)
            message = self.messages.add(
                Message(
                    conversation_id=conversation.id,
                    sender_user_id=user.id,
                    client_message_id=data.client_message_id,
                    seq=seq,
                    kind=kind,
                    body=body,
                    attachment_id=attachment_id,
                    created_at=now,
                )
            )
            self.receipts.add(
                MessageReceipt(
                    message_id=message.id,
                    user_id=recipient,
                    conversation_id=conversation.id,
                    seq=seq,
                )
            )
            self.db.commit()
        except IntegrityError as error:
            # The same message from two requests at once: return the one that won.
            self.db.rollback()
            existing = self.messages.by_client_id(user.id, data.client_message_id)
            if existing is None:
                raise ConflictException("This file was already sent") from error
            return self._repeat(existing, conversation_id), False
        self._announce(message, recipient)
        return message, True

    def _repeat(self, message: Message, conversation_id: uuid.UUID) -> Message:
        if message.conversation_id != conversation_id:
            raise ConflictException("This message id was already used")
        return message

    def _content(self, user: User, conversation: Conversation, data: MessageSend):
        body = (data.body or "").strip() or None
        limit = get_settings().chat_message_max_length
        if body is not None and len(body) > limit:
            raise ValidationException(f"Messages can be up to {limit} characters")
        if data.attachment_id is None:
            if body is None:
                raise ValidationException("Write a message")
            return MessageKind.TEXT, body, None
        attachment = self.attachments.get(data.attachment_id)
        if (
            attachment is None
            or attachment.uploader_user_id != user.id
            or attachment.conversation_id != conversation.id
        ):
            raise NotFoundException("File not found")
        if self.attachments.used(attachment.id):
            raise ConflictException("This file was already sent")
        kind = (
            MessageKind.IMAGE if attachment.kind == AttachmentKind.IMAGE else MessageKind.DOCUMENT
        )
        return kind, body, attachment.id

    def _announce(self, message: Message, recipient: uuid.UUID) -> None:
        """Tell both members' devices. A recipient with no live connection gets a
        push event, which carries ids only, never the text."""
        for user_id in (message.sender_user_id, recipient):
            realtime.publish(
                self.redis,
                user_id,
                {
                    "type": "message",
                    "message": self.to_read(message, user_id).model_dump(mode="json"),
                },
            )
        if not realtime.is_online(self.redis, recipient):
            events.publish(
                Event(
                    EventName.MESSAGE_RECEIVED_OFFLINE,
                    message.sender_user_id,
                    recipient,
                    {"conversation_id": message.conversation_id, "message_id": message.id},
                )
            )

    # --- Receipts and typing -----------------------------------------------------------

    def _receipt(self, column, user: User, conversation: Conversation, up_to_seq: int) -> int:
        marked = self.receipts.mark(column, user.id, conversation.id, up_to_seq, utc_now())
        self.db.commit()
        if marked:
            event = {
                "type": "receipt",
                "conversation_id": str(conversation.id),
                "user_id": str(user.id),
                "status": "read" if column is MessageReceipt.read_at else "delivered",
                "up_to_seq": marked,
            }
            realtime.publish(self.redis, self.other_member(conversation, user.id), event)
            if column is MessageReceipt.read_at:
                # The member's other devices update their unread counts.
                realtime.publish(self.redis, user.id, event)
        return marked

    def mark_delivered(self, user: User, conversation_id: uuid.UUID, up_to_seq: int) -> None:
        conversation = self.conversation_for(user, conversation_id)
        self._receipt(MessageReceipt.delivered_at, user, conversation, up_to_seq)

    def mark_read(self, user: User, message_id: uuid.UUID) -> int:
        """Read everything up to and including this message."""
        message = self.messages.get(message_id)
        if message is None:
            raise NotFoundException("Message not found")
        conversation = self.conversation_for(user, message.conversation_id)
        return self._receipt(MessageReceipt.read_at, user, conversation, message.seq)

    def read_up_to(self, user: User, conversation_id: uuid.UUID, seq: int) -> int:
        conversation = self.conversation_for(user, conversation_id)
        return self._receipt(MessageReceipt.read_at, user, conversation, seq)

    def typing(self, user: User, conversation_id: uuid.UUID) -> None:
        conversation = self.conversation_for(user, conversation_id)
        realtime.publish(
            self.redis,
            self.other_member(conversation, user.id),
            {"type": "typing", "conversation_id": str(conversation.id), "user_id": str(user.id)},
        )

    # --- Reading -----------------------------------------------------------------------

    def history(
        self,
        user: User,
        conversation_id: uuid.UUID,
        *,
        before_seq: int | None,
        after_seq: int | None,
        limit: int,
    ) -> list[Message]:
        conversation = self.conversation_for(user, conversation_id)
        limit = min(limit, get_settings().chat_history_page_max)
        items = self.messages.history(
            conversation.id, user.id, before_seq=before_seq, after_seq=after_seq, limit=limit
        )
        # Fetching messages delivers them, so senders see it after a reconnect too.
        if items and conversation.last_seq:
            self._receipt(MessageReceipt.delivered_at, user, conversation, conversation.last_seq)
        return items

    def conversation_list(self, user: User) -> list[ConversationRead]:
        """Conversations the member may still use, latest first."""
        conversations = self.conversations.for_member(user.id)
        others = [self.other_member(item, user.id) for item in conversations]
        prime_relations(self.db, user.id, others)
        unread = self.receipts.unread_counts(user.id)
        result = []
        for conversation, other in zip(conversations, others, strict=True):
            if not eligibility.communication_eligibility(self.db, user, other).allowed:
                continue
            result.append(self._summary(user, conversation, other, unread.get(conversation.id, 0)))
        return result

    def conversation(self, user: User, conversation_id: uuid.UUID) -> ConversationRead:
        conversation = self.conversation_for(user, conversation_id)
        other = self.other_member(conversation, user.id)
        unread = self.receipts.unread_counts(user.id).get(conversation.id, 0)
        return self._summary(user, conversation, other, unread)

    def _summary(
        self, user: User, conversation: Conversation, other: uuid.UUID, unread: int
    ) -> ConversationRead:
        profile = ProfileRepository(self.db).get_by_user(other)
        discovery = DiscoveryService(self.db)
        latest = self.messages.latest_visible(conversation.id, user.id)
        return ConversationRead(
            id=conversation.id,
            other_user_id=other,
            profile=discovery.to_card(user, profile) if profile is not None else None,
            last_message=self.to_read(latest, user.id) if latest is not None else None,
            unread_count=unread,
            presence=self._presence(other, profile),
            read_up_to_seq=self._read_up_to(conversation, other),
        )

    def _read_up_to(self, conversation: Conversation, reader: uuid.UUID) -> int:
        return (
            self.db.scalar(
                select(func.max(MessageReceipt.seq)).where(
                    MessageReceipt.conversation_id == conversation.id,
                    MessageReceipt.user_id == reader,
                    MessageReceipt.read_at.is_not(None),
                )
            )
            or 0
        )

    def _presence(self, other: uuid.UUID, profile) -> Presence:
        if profile is None or not profile.privacy.show_online_status:
            return Presence(online=None, last_seen_at=None)
        return Presence(
            online=realtime.is_online(self.redis, other),
            last_seen_at=profile.user.last_active_at,
        )

    def unread_total(self, user: User) -> int:
        return sum(item.unread_count for item in self.conversation_list(user))

    def to_read(self, message: Message, viewer_id: uuid.UUID) -> MessageRead:
        status = None
        if message.sender_user_id == viewer_id:
            receipt = self.receipts.state_of([message.id]).get(message.id)
            status = MessageStatus.SENT
            if receipt is not None and receipt.read_at is not None:
                status = MessageStatus.READ
            elif receipt is not None and receipt.delivered_at is not None:
                status = MessageStatus.DELIVERED
        attachment = self.attachments.get(message.attachment_id) if message.attachment_id else None
        return MessageRead(
            id=message.id,
            conversation_id=message.conversation_id,
            sender_id=message.sender_user_id,
            client_message_id=message.client_message_id,
            seq=message.seq,
            kind=message.kind,
            body=message.body,
            attachment=self._attachment_read(attachment, viewer_id) if attachment else None,
            status=status,
            created_at=message.created_at,
        )

    @staticmethod
    def _attachment_read(attachment: MessageAttachment, viewer_id: uuid.UUID) -> AttachmentRead:
        image = attachment.kind == AttachmentKind.IMAGE
        return AttachmentRead(
            id=attachment.id,
            kind=attachment.kind,
            file_name=attachment.file_name,
            content_type=attachment.content_type,
            size_bytes=attachment.size_bytes,
            width=attachment.width,
            height=attachment.height,
            url=attachments.signed_path(attachment.id, Variant.FULL, viewer_id),
            thumbnail_url=(
                attachments.signed_path(attachment.id, Variant.THUMBNAIL, viewer_id)
                if image
                else None
            ),
        )

    # --- Deleting and reporting --------------------------------------------------------

    def delete_for_me(self, user: User, message_id: uuid.UUID) -> None:
        message = self.messages.get(message_id)
        if message is None:
            raise NotFoundException("Message not found")
        self._membership(user, message.conversation_id)
        self.messages.hide_for(message.id, user.id)
        # A deleted message no longer counts as unread.
        self.receipts.dismiss(message.id, user.id, utc_now())
        self.db.commit()

    def report(
        self, user: User, conversation_id: uuid.UUID, data: ConversationReportWrite
    ) -> ConversationReport:
        """Members of a conversation may report it even after a block."""
        conversation = self._membership(user, conversation_id)
        require_category(self.db, data.reason, ReportKind.CONVERSATION)
        reports = ConversationReportRepository(self.db)
        conflict = ConflictException("You have already reported this conversation")
        if reports.open_report(user.id, conversation.id) is not None:
            raise conflict
        report = ConversationReport(
            conversation_id=conversation.id,
            reporter_user_id=user.id,
            reason=data.reason,
            details=data.details or None,
        )
        try:
            reports.add(report)
            self.db.commit()
        except IntegrityError as error:
            self.db.rollback()
            raise conflict from error
        other = self.other_member(conversation, user.id)
        if data.block:
            profile = ProfileRepository(self.db).get_by_user(other)
            if profile is not None:
                ConnectionService(self.db).block(user, profile.id)
        events.publish(
            Event(EventName.CONVERSATION_REPORTED, user.id, other, {"report_id": report.id})
        )
        return report

    # --- Attachments -------------------------------------------------------------------

    def upload(
        self,
        user: User,
        conversation_id: uuid.UUID,
        data: bytes,
        file_name: str | None,
        storage: MediaStorage,
    ) -> MessageAttachment:
        scanner = attachments.get_scanner()
        conversation = self.conversation_for(user, conversation_id, sending=True)
        settings = get_settings()
        enforce_rate_limit(
            self.redis,
            f"chat:upload:{user.id}",
            limit=settings.chat_attachments_per_hour,
            window_seconds=3600 if settings.chat_attachments_per_hour else 0,
        )
        if len(data) > settings.chat_attachment_max_bytes:
            megabytes = settings.chat_attachment_max_bytes // 1_000_000
            raise ValidationException(f"Files can be up to {megabytes} MB")
        prepared = attachments.prepare(data, file_name)
        if not scanner.is_safe(data, prepared.content_type):
            raise ValidationException("This file cannot be sent")
        attachment = MessageAttachment(
            id=uuid.uuid4(),
            conversation_id=conversation.id,
            uploader_user_id=user.id,
            kind=prepared.kind,
            content_type=prepared.content_type,
            file_name=prepared.file_name,
            size_bytes=len(prepared.files[Variant.FULL]),
            width=prepared.width,
            height=prepared.height,
        )
        keys = []
        try:
            for variant, content in prepared.files.items():
                key = attachments.storage_key(attachment, variant)
                storage.save(key, content)
                keys.append(key)
            self.attachments.add(attachment)
            self.db.commit()
        except Exception:
            self.db.rollback()
            delete_quietly(storage, keys)
            raise
        return attachment

    def attachment_for(self, viewer: User, attachment_id: uuid.UUID) -> MessageAttachment:
        """An attachment the viewer may open now. Others look like missing files."""
        attachment = self.attachments.get(attachment_id)
        if attachment is None:
            raise NotFoundException("File not found")
        try:
            self.conversation_for(viewer, attachment.conversation_id)
        except (NotFoundException, ForbiddenException) as error:
            raise NotFoundException("File not found") from error
        return attachment

    @staticmethod
    def require_member(user: User) -> None:
        if RoleName.MEMBER not in user.roles:
            raise ForbiddenException("Only members can chat")
