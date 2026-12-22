"""Staff handling of reports, warnings, suspensions and the audit log."""

import uuid

from redis import Redis
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ConflictException, NotFoundException, ValidationException
from app.db.base import utc_now
from app.modules.auth.repository import SessionRepository
from app.modules.chat import realtime
from app.modules.chat.models import Conversation, ConversationReport
from app.modules.connections.models import ReportStatus
from app.modules.moderation import audit
from app.modules.moderation.audit import AuditAction
from app.modules.moderation.models import (
    ModerationAction,
    ModerationActionType,
    ReportCategory,
    ReportKind,
    ReportResolution,
)
from app.modules.moderation.repository import (
    ModerationActionRepository,
    Report,
    ReportQueueRepository,
)
from app.modules.moderation.schemas import (
    MemberModerationRead,
    MemberRef,
    ModerationActionRead,
    ReportCategoryRead,
    ReportedMessage,
    ReportQueueItem,
    ReportRead,
)
from app.modules.profiles.repository import ProfileRepository
from app.modules.profiles.service import public_profile_id
from app.modules.users.models import STAFF_ROLES, RoleName, User, UserStatus


class ModerationService:
    def __init__(self, db: Session, redis: Redis | None = None) -> None:
        self.db = db
        self.redis = redis
        self.reports = ReportQueueRepository(db)
        self.actions = ModerationActionRepository(db)

    # --- Reports ------------------------------------------------------------------------

    def queue(
        self, kind: ReportKind, status: ReportStatus, page: int, page_size: int
    ) -> tuple[list[Report], int]:
        return self.reports.queue(kind, status, (page - 1) * page_size, page_size)

    def get(self, kind: ReportKind, report_id: uuid.UUID) -> Report:
        report = self.reports.get(kind, report_id)
        if report is None:
            raise NotFoundException("Report not found")
        return report

    def _open_for_update(self, kind: ReportKind, report_id: uuid.UUID) -> Report:
        report = self.reports.get(kind, report_id, for_update=True)
        if report is None:
            raise NotFoundException("Report not found")
        if report.status != ReportStatus.OPEN:
            raise ConflictException("This report has already been handled")
        return report

    def reported_user_id(self, report: Report) -> uuid.UUID:
        if isinstance(report, ConversationReport):
            conversation = self.db.get(Conversation, report.conversation_id)
            return (
                conversation.user_b_id
                if conversation.user_a_id == report.reporter_user_id
                else conversation.user_a_id
            )
        return report.reported_user_id

    def assign(self, kind: ReportKind, report_id: uuid.UUID, staff: User) -> Report:
        report = self._open_for_update(kind, report_id)
        report.assigned_to_user_id = staff.id
        audit.record(self.db, staff.id, AuditAction.REPORT_ASSIGNED, f"{kind}_report", report.id)
        self.db.commit()
        return report

    def resolve(
        self,
        kind: ReportKind,
        report_id: uuid.UUID,
        staff: User,
        resolution: ReportResolution,
        note: str,
        ip: str | None,
    ) -> Report:
        report = self._open_for_update(kind, report_id)
        target_id = self.reported_user_id(report)
        report.status = (
            ReportStatus.DISMISSED
            if resolution == ReportResolution.DISMISS
            else ReportStatus.RESOLVED
        )
        report.resolution = resolution
        report.resolution_note = note
        report.handled_by_user_id = staff.id
        report.handled_at = utc_now()
        audit.record(
            self.db,
            staff.id,
            AuditAction.REPORT_RESOLVED,
            f"{kind}_report",
            report.id,
            {"resolution": resolution, "member": str(target_id)},
            ip,
        )
        if resolution == ReportResolution.WARN:
            self._warn(target_id, staff, note, (kind, report.id), ip)
        elif resolution == ReportResolution.SUSPEND:
            member = self._member_for_update(target_id)
            if member.status == UserStatus.ACTIVE:
                self._suspend(member, staff, note, (kind, report.id), ip)
        self.db.commit()
        if resolution == ReportResolution.SUSPEND:
            self._end_live_sessions(target_id)
        return report

    def messages_for(
        self, report_id: uuid.UUID, staff: User, ip: str | None
    ) -> list[ReportedMessage]:
        """Recent messages of a reported conversation. Every read is in the audit log."""
        report = self.get(ReportKind.CONVERSATION, report_id)
        limit = get_settings().moderation_conversation_messages
        messages = self.reports.recent_messages(report.conversation_id, limit) if limit else []
        audit.record(
            self.db,
            staff.id,
            AuditAction.REPORT_MESSAGES_VIEWED,
            "conversation_report",
            report.id,
            {"conversation": str(report.conversation_id), "messages": len(messages)},
            ip,
        )
        self.db.commit()
        return [
            ReportedMessage(
                seq=message.seq,
                from_reporter=message.sender_user_id == report.reporter_user_id,
                kind=message.kind,
                body=message.body,
                has_attachment=message.attachment_id is not None,
                created_at=message.created_at,
            )
            for message in messages
        ]

    # --- Members ------------------------------------------------------------------------

    def _member_for_update(self, user_id: uuid.UUID) -> User:
        member = self.db.get(User, user_id, with_for_update=True)
        if member is None or RoleName.MEMBER not in member.roles:
            raise NotFoundException("Member not found")
        if not member.roles.isdisjoint(STAFF_ROLES):
            raise ValidationException("Staff accounts are managed separately")
        return member

    def _record_action(
        self,
        target_id: uuid.UUID,
        staff: User,
        action: ModerationActionType,
        reason: str,
        report: tuple[ReportKind, uuid.UUID] | None,
    ) -> None:
        self.actions.add(
            ModerationAction(
                target_user_id=target_id,
                actor_user_id=staff.id,
                action=action,
                reason=reason,
                report_kind=report[0] if report else None,
                report_id=report[1] if report else None,
            )
        )

    def _warn(self, target_id, staff, reason, report, ip) -> None:
        self._record_action(target_id, staff, ModerationActionType.WARN, reason, report)
        audit.record(self.db, staff.id, AuditAction.MEMBER_WARNED, "user", target_id, None, ip)

    def _suspend(self, member: User, staff: User, reason, report, ip) -> None:
        member.status = UserStatus.SUSPENDED
        SessionRepository(self.db).revoke_all(member.id)
        self._record_action(member.id, staff, ModerationActionType.SUSPEND, reason, report)
        audit.record(
            self.db,
            staff.id,
            AuditAction.MEMBER_SUSPENDED,
            "user",
            member.id,
            {"reason": reason},
            ip,
        )

    def _end_live_sessions(self, user_id: uuid.UUID) -> None:
        if self.redis is not None:
            realtime.end_sessions(self.redis, user_id)

    def warn(self, user_id: uuid.UUID, staff: User, reason: str, ip: str | None) -> User:
        member = self._member_for_update(user_id)
        self._warn(member.id, staff, reason, None, ip)
        self.db.commit()
        return member

    def suspend(self, user_id: uuid.UUID, staff: User, reason: str, ip: str | None) -> User:
        member = self._member_for_update(user_id)
        if member.status != UserStatus.ACTIVE:
            raise ConflictException("Only an active account can be suspended")
        self._suspend(member, staff, reason, None, ip)
        self.db.commit()
        self._end_live_sessions(member.id)
        return member

    def reinstate(self, user_id: uuid.UUID, staff: User, reason: str, ip: str | None) -> User:
        member = self._member_for_update(user_id)
        if member.status != UserStatus.SUSPENDED:
            raise ConflictException("This account is not suspended")
        member.status = UserStatus.ACTIVE
        self._record_action(member.id, staff, ModerationActionType.REINSTATE, reason, None)
        audit.record(
            self.db,
            staff.id,
            AuditAction.MEMBER_REINSTATED,
            "user",
            member.id,
            {"reason": reason},
            ip,
        )
        self.db.commit()
        return member

    # --- Responses ----------------------------------------------------------------------

    def member_ref(self, user_id: uuid.UUID) -> MemberRef:
        user = self.db.get(User, user_id)
        profile = ProfileRepository(self.db).get_by_user(user_id) if user else None
        return MemberRef(
            user_id=user_id,
            profile_id=public_profile_id(profile) if profile else None,
            full_name=profile.full_name if profile else None,
            status=user.status if user else "erased",
        )

    def member_moderation(self, user_id: uuid.UUID) -> MemberModerationRead:
        user = self.db.get(User, user_id)
        if user is None or RoleName.MEMBER not in user.roles:
            raise NotFoundException("Member not found")
        reporters = self.reports.open_reporter_counts([user_id]).get(user_id, 0)
        return MemberModerationRead(
            member=self.member_ref(user_id),
            open_reporters=reporters,
            flagged=reporters >= get_settings().report_flag_threshold,
            actions=[self._action_read(a) for a in self.actions.for_member(user_id)],
        )

    @staticmethod
    def _action_read(action: ModerationAction) -> ModerationActionRead:
        return ModerationActionRead(
            id=action.id,
            action=ModerationActionType(action.action),
            reason=action.reason,
            report_kind=ReportKind(action.report_kind) if action.report_kind else None,
            report_id=action.report_id,
            actor_user_id=action.actor_user_id,
            created_at=action.created_at,
        )

    def to_queue_items(
        self, kind: ReportKind, reports: list[Report], staff: User
    ) -> list[ReportQueueItem]:
        targets = {report.id: self.reported_user_id(report) for report in reports}
        counts = self.reports.open_reporter_counts(list(set(targets.values())))
        return [
            self._queue_item(kind, report, targets[report.id], counts, staff) for report in reports
        ]

    def _queue_item(
        self,
        kind: ReportKind,
        report: Report,
        target_id: uuid.UUID,
        counts: dict[uuid.UUID, int],
        staff: User,
    ) -> ReportQueueItem:
        category = self.db.get(ReportCategory, report.reason)
        reporters = counts.get(target_id, 0)
        return ReportQueueItem(
            id=report.id,
            kind=kind,
            category=ReportCategoryRead(
                code=category.code,
                label=category.label,
                for_profiles=category.for_profiles,
                for_conversations=category.for_conversations,
            ),
            details=report.details,
            status=report.status,
            created_at=report.created_at,
            reporter=self.member_ref(report.reporter_user_id),
            reported=self.member_ref(target_id),
            assigned=report.assigned_to_user_id is not None,
            assigned_to_me=report.assigned_to_user_id == staff.id,
            open_reporters=reporters,
            flagged=reporters >= get_settings().report_flag_threshold,
        )

    def to_read(self, kind: ReportKind, report: Report, staff: User) -> ReportRead:
        target_id = self.reported_user_id(report)
        counts = self.reports.open_reporter_counts([target_id])
        item = self._queue_item(kind, report, target_id, counts, staff)
        return ReportRead(
            **item.model_dump(),
            conversation_id=getattr(report, "conversation_id", None),
            resolution=ReportResolution(report.resolution) if report.resolution else None,
            resolution_note=report.resolution_note,
            handled_at=report.handled_at,
            member_history=[self._action_read(a) for a in self.actions.for_member(target_id)],
        )
