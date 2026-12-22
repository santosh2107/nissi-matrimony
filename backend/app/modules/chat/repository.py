import uuid
from datetime import datetime

from sqlalchemy import exists, func, select, update
from sqlalchemy.dialects.postgresql import insert

from app.db.repository import BaseRepository
from app.modules.chat.models import (
    Conversation,
    ConversationMember,
    ConversationReport,
    Message,
    MessageAttachment,
    MessageDeletion,
    MessageReceipt,
)
from app.modules.connections.models import ReportStatus
from app.modules.profiles.visibility import pair


def _not_deleted_for(user_id: uuid.UUID):
    return ~exists().where(
        MessageDeletion.message_id == Message.id, MessageDeletion.user_id == user_id
    )


class ConversationRepository(BaseRepository[Conversation]):
    model = Conversation

    def between(self, first: uuid.UUID, second: uuid.UUID) -> Conversation | None:
        user_a, user_b = pair(first, second)
        return self.db.scalar(
            select(Conversation).where(
                Conversation.user_a_id == user_a, Conversation.user_b_id == user_b
            )
        )

    def open_between(self, first: uuid.UUID, second: uuid.UUID) -> Conversation:
        """The pair's conversation, created with both members if it is new."""
        user_a, user_b = pair(first, second)
        conversation_id = uuid.uuid4()
        created = self.db.scalar(
            insert(Conversation)
            .values(id=conversation_id, user_a_id=user_a, user_b_id=user_b, last_seq=0)
            .on_conflict_do_nothing(constraint="uq_conversations_pair")
            .returning(Conversation.id)
        )
        if created is not None:
            self.db.execute(
                insert(ConversationMember),
                [
                    {"conversation_id": created, "user_id": user_a},
                    {"conversation_id": created, "user_id": user_b},
                ],
            )
        return self.between(first, second)

    def next_seq(self, conversation_id: uuid.UUID, now: datetime) -> int:
        """Take the next message number. The row lock orders concurrent senders."""
        return self.db.scalar(
            update(Conversation)
            .where(Conversation.id == conversation_id)
            .values(last_seq=Conversation.last_seq + 1, last_message_at=now)
            .returning(Conversation.last_seq)
        )

    def for_member(self, user_id: uuid.UUID) -> list[Conversation]:
        """The member's conversations that have messages, latest first."""
        return list(
            self.db.scalars(
                select(Conversation)
                .join(ConversationMember, ConversationMember.conversation_id == Conversation.id)
                .where(ConversationMember.user_id == user_id, Conversation.last_seq > 0)
                .order_by(Conversation.last_message_at.desc(), Conversation.id)
            )
        )


class MessageRepository(BaseRepository[Message]):
    model = Message

    def by_client_id(self, sender: uuid.UUID, client_message_id: str) -> Message | None:
        return self.db.scalar(
            select(Message).where(
                Message.sender_user_id == sender, Message.client_message_id == client_message_id
            )
        )

    def history(
        self,
        conversation_id: uuid.UUID,
        viewer: uuid.UUID,
        *,
        before_seq: int | None,
        after_seq: int | None,
        limit: int,
    ) -> list[Message]:
        """Messages in order. `before_seq` pages back; `after_seq` catches up after
        a reconnect. Messages the viewer deleted are left out."""
        query = select(Message).where(
            Message.conversation_id == conversation_id, _not_deleted_for(viewer)
        )
        if after_seq is not None:
            query = query.where(Message.seq > after_seq).order_by(Message.seq).limit(limit)
            return list(self.db.scalars(query))
        if before_seq is not None:
            query = query.where(Message.seq < before_seq)
        rows = list(self.db.scalars(query.order_by(Message.seq.desc()).limit(limit)))
        return rows[::-1]

    def latest_visible(self, conversation_id: uuid.UUID, viewer: uuid.UUID) -> Message | None:
        return self.db.scalar(
            select(Message)
            .where(Message.conversation_id == conversation_id, _not_deleted_for(viewer))
            .order_by(Message.seq.desc())
            .limit(1)
        )

    def hide_for(self, message_id: uuid.UUID, user_id: uuid.UUID) -> None:
        self.db.execute(
            insert(MessageDeletion)
            .values(message_id=message_id, user_id=user_id)
            .on_conflict_do_nothing()
        )


class ReceiptRepository(BaseRepository[MessageReceipt]):
    model = MessageReceipt

    def unread_counts(self, user_id: uuid.UUID) -> dict[uuid.UUID, int]:
        rows = self.db.execute(
            select(MessageReceipt.conversation_id, func.count())
            .join(Message, Message.id == MessageReceipt.message_id)
            .where(
                MessageReceipt.user_id == user_id,
                MessageReceipt.read_at.is_(None),
                _not_deleted_for(user_id),
            )
            .group_by(MessageReceipt.conversation_id)
        ).all()
        return {conversation_id: count for conversation_id, count in rows}

    def mark(
        self,
        column,
        user_id: uuid.UUID,
        conversation_id: uuid.UUID,
        up_to_seq: int,
        now: datetime,
    ) -> int:
        """Set `column` (delivered_at or read_at) on the member's receipts up to a
        message; returns the highest message newly marked, or 0."""
        values = {column.key: now}
        if column is MessageReceipt.read_at:
            # Reading a message also delivers it.
            values["delivered_at"] = func.coalesce(MessageReceipt.delivered_at, now)
        marked = self.db.scalars(
            update(MessageReceipt)
            .where(
                MessageReceipt.user_id == user_id,
                MessageReceipt.conversation_id == conversation_id,
                MessageReceipt.seq <= up_to_seq,
                column.is_(None),
            )
            .values(**values)
            .returning(MessageReceipt.seq)
        ).all()
        return max(marked, default=0)

    def dismiss(self, message_id: uuid.UUID, user_id: uuid.UUID, now: datetime) -> None:
        self.db.execute(
            update(MessageReceipt)
            .where(
                MessageReceipt.message_id == message_id,
                MessageReceipt.user_id == user_id,
                MessageReceipt.read_at.is_(None),
            )
            .values(read_at=now)
        )

    def state_of(self, message_ids: list[uuid.UUID]) -> dict[uuid.UUID, MessageReceipt]:
        if not message_ids:
            return {}
        return {
            receipt.message_id: receipt
            for receipt in self.db.scalars(
                select(MessageReceipt).where(MessageReceipt.message_id.in_(message_ids))
            )
        }


class AttachmentRepository(BaseRepository[MessageAttachment]):
    model = MessageAttachment

    def used(self, attachment_id: uuid.UUID) -> bool:
        return (
            self.db.scalar(select(Message.id).where(Message.attachment_id == attachment_id))
            is not None
        )


class ConversationReportRepository(BaseRepository[ConversationReport]):
    model = ConversationReport

    def open_report(
        self, reporter: uuid.UUID, conversation_id: uuid.UUID
    ) -> ConversationReport | None:
        return self.db.scalar(
            select(ConversationReport).where(
                ConversationReport.reporter_user_id == reporter,
                ConversationReport.conversation_id == conversation_id,
                ConversationReport.status == ReportStatus.OPEN,
            )
        )
