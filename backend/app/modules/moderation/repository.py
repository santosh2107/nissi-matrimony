import uuid

from sqlalchemy import Select, func, or_, select, union
from sqlalchemy.orm import Session

from app.db.repository import BaseRepository
from app.modules.chat.models import Conversation, ConversationReport, Message
from app.modules.connections.models import ReportStatus, UserReport
from app.modules.moderation.models import AuditLog, ModerationAction, ReportKind

Report = UserReport | ConversationReport
REPORT_MODELS: dict[ReportKind, type[UserReport] | type[ConversationReport]] = {
    ReportKind.PROFILE: UserReport,
    ReportKind.CONVERSATION: ConversationReport,
}


class ReportQueueRepository:
    """Profile and conversation reports, read together for staff."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, kind: ReportKind, report_id: uuid.UUID, *, for_update: bool = False):
        model = REPORT_MODELS[kind]
        query = select(model).where(model.id == report_id)
        if for_update:
            query = query.with_for_update()
        return self.db.scalar(query)

    def queue(
        self, kind: ReportKind, status: ReportStatus, offset: int, limit: int
    ) -> tuple[list[Report], int]:
        model = REPORT_MODELS[kind]
        condition = model.status == status
        total = self.db.scalar(select(func.count()).select_from(model).where(condition))
        order = model.created_at.asc() if status == ReportStatus.OPEN else model.handled_at.desc()
        items = self.db.scalars(
            select(model).where(condition).order_by(order, model.id).offset(offset).limit(limit)
        )
        return list(items), total

    def _open_reporters(self, user_ids: list[uuid.UUID]) -> Select:
        """(reported user, reporter) pairs for open reports against these members."""
        profile = select(
            UserReport.reported_user_id.label("reported"),
            UserReport.reporter_user_id.label("reporter"),
        ).where(UserReport.status == ReportStatus.OPEN, UserReport.reported_user_id.in_(user_ids))
        other = func.coalesce(
            func.nullif(Conversation.user_a_id, ConversationReport.reporter_user_id),
            Conversation.user_b_id,
        )
        conversation = (
            select(other.label("reported"), ConversationReport.reporter_user_id.label("reporter"))
            .join(Conversation, Conversation.id == ConversationReport.conversation_id)
            .where(
                ConversationReport.status == ReportStatus.OPEN,
                or_(Conversation.user_a_id.in_(user_ids), Conversation.user_b_id.in_(user_ids)),
            )
        )
        return union(profile, conversation).subquery()

    def open_reporter_counts(self, user_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
        if not user_ids:
            return {}
        pairs = self._open_reporters(user_ids)
        rows = self.db.execute(
            select(pairs.c.reported, func.count(func.distinct(pairs.c.reporter)))
            .where(pairs.c.reported.in_(user_ids))
            .group_by(pairs.c.reported)
        )
        return {reported: count for reported, count in rows}

    def recent_messages(self, conversation_id: uuid.UUID, limit: int) -> list[Message]:
        rows = self.db.scalars(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.seq.desc())
            .limit(limit)
        )
        return list(reversed(list(rows)))


class ModerationActionRepository(BaseRepository[ModerationAction]):
    model = ModerationAction

    def for_member(self, user_id: uuid.UUID) -> list[ModerationAction]:
        return list(
            self.db.scalars(
                select(ModerationAction)
                .where(ModerationAction.target_user_id == user_id)
                .order_by(ModerationAction.created_at.desc())
            )
        )


class AuditLogRepository(BaseRepository[AuditLog]):
    model = AuditLog

    def search(
        self,
        *,
        action: str | None,
        target_type: str | None,
        target_id: str | None,
        actor_id: uuid.UUID | None,
        offset: int,
        limit: int,
    ) -> tuple[list[AuditLog], int]:
        conditions = []
        if action:
            conditions.append(AuditLog.action == action)
        if target_type:
            conditions.append(AuditLog.target_type == target_type)
        if target_id:
            conditions.append(AuditLog.target_id == target_id)
        if actor_id:
            conditions.append(AuditLog.actor_user_id == actor_id)
        total = self.db.scalar(select(func.count()).select_from(AuditLog).where(*conditions))
        items = self.db.scalars(
            select(AuditLog)
            .where(*conditions)
            .order_by(AuditLog.created_at.desc(), AuditLog.id)
            .offset(offset)
            .limit(limit)
        )
        return list(items), total
