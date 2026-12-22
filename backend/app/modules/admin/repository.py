"""Read-only queries for the admin portal: figures, account search and exports."""

import uuid
from collections.abc import Iterator
from datetime import datetime
from typing import Any

from sqlalchemy import Select, and_, exists, func, literal, or_, select
from sqlalchemy.orm import Session

from app.modules.billing.models import (
    Invoice,
    Payment,
    Refund,
    RefundStatus,
    SubscriptionStatus,
    UserSubscription,
)
from app.modules.billing.repository import membership_running
from app.modules.chat.models import ConversationReport
from app.modules.connections.models import ReportStatus, UserReport
from app.modules.moderation.models import AuditLog
from app.modules.profiles.models import Profile, ProfileStatus
from app.modules.users.models import STAFF_ROLES, RoleName, User, UserRole, UserStatus
from app.modules.verification.models import VerificationRequest, VerificationStatus


def _has_role(*roles: str) -> Any:
    return exists().where(UserRole.user_id == User.id, UserRole.role_name.in_(roles))


def premium_now(now: datetime) -> Any:
    return membership_running(User.id, now)


class AdminRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    # --- Figures --------------------------------------------------------------------------

    def member_figures(self, now: datetime, since: datetime) -> dict[str, int]:
        members = and_(_has_role(RoleName.MEMBER), User.status != UserStatus.DELETION_REQUESTED)
        row = self.db.execute(
            select(
                func.count(),
                func.count().filter(User.last_active_at >= since),
                func.count().filter(User.created_at >= since),
                func.count().filter(premium_now(now)),
            ).where(members)
        ).one()
        return {"total": row[0], "active": row[1], "new": row[2], "premium": row[3]}

    def profile_figures(self) -> dict[str, int]:
        row = self.db.execute(
            select(
                func.count().filter(Profile.status == ProfileStatus.APPROVED),
                func.count().filter(Profile.status == ProfileStatus.PENDING_APPROVAL),
            )
            .select_from(Profile)
            .join(User, User.id == Profile.user_id)
            .where(User.status != UserStatus.DELETION_REQUESTED)
        ).one()
        return {"approved": row[0], "pending": row[1]}

    def pending_verifications(self) -> int:
        return self.db.scalar(
            select(func.count())
            .select_from(VerificationRequest)
            .where(VerificationRequest.status == VerificationStatus.PENDING)
        )

    def open_reports(self) -> int:
        profile = select(func.count()).where(UserReport.status == ReportStatus.OPEN)
        chat = select(func.count()).where(ConversationReport.status == ReportStatus.OPEN)
        return self.db.scalar(profile) + self.db.scalar(chat)

    def revenue(self, since: datetime) -> dict[str, int]:
        row = self.db.execute(
            select(
                func.coalesce(func.sum(Payment.amount_paise), 0),
                func.coalesce(
                    func.sum(Payment.amount_paise).filter(Payment.captured_at >= since), 0
                ),
            )
        ).one()
        refunded = self.db.scalar(
            select(func.coalesce(func.sum(Refund.amount_paise), 0)).where(
                Refund.status == RefundStatus.PROCESSED
            )
        )
        return {"total_paise": row[0], "recent_paise": row[1], "refunded_paise": refunded}

    # --- Accounts -------------------------------------------------------------------------

    def search(
        self,
        q: str | None,
        status: str | None,
        staff: bool | None,
        profile_prefix: str,
        offset: int,
        limit: int,
    ) -> tuple[list[tuple[User, Profile | None]], int]:
        query: Select = select(User, Profile).outerjoin(Profile, Profile.user_id == User.id)
        if status:
            query = query.where(User.status == status)
        if staff is True:
            query = query.where(_has_role(*STAFF_ROLES))
        elif staff is False:
            query = query.where(_has_role(RoleName.MEMBER))
        if q:
            query = query.where(self._matches(q, profile_prefix))
        total = self.db.scalar(select(func.count()).select_from(query.subquery()))
        rows = self.db.execute(
            query.order_by(User.created_at.desc(), User.id).offset(offset).limit(limit)
        )
        return [(user, profile) for user, profile in rows], total

    @staticmethod
    def _matches(q: str, profile_prefix: str) -> Any:
        """Email, phone or name containing `q`, or the exact profile number."""
        pattern = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        conditions = [
            User.email.ilike(pattern, escape="\\"),
            User.phone.ilike(pattern, escape="\\"),
            Profile.full_name.ilike(pattern, escape="\\"),
        ]
        number = q.upper().removeprefix(profile_prefix.upper())
        if number.isdigit() and len(number) <= 12:
            conditions.append(Profile.profile_number == int(number))
        try:
            conditions.append(User.id == uuid.UUID(q))
        except ValueError:
            pass
        return or_(*conditions)

    def premium_ids(self, user_ids: list[uuid.UUID], now: datetime) -> set[uuid.UUID]:
        if not user_ids:
            return set()
        return set(self.db.scalars(select(User.id).where(User.id.in_(user_ids), premium_now(now))))

    def current_membership(self, user_id: uuid.UUID, now: datetime) -> UserSubscription | None:
        return self.db.scalar(
            select(UserSubscription)
            .where(
                UserSubscription.user_id == user_id,
                UserSubscription.status == SubscriptionStatus.ACTIVE,
                UserSubscription.starts_at <= now,
                UserSubscription.ends_at > now,
            )
            .order_by(UserSubscription.ends_at.desc())
            .limit(1)
        )

    def open_reports_against(self, user_id: uuid.UUID) -> int:
        return self.db.scalar(
            select(func.count()).where(
                UserReport.reported_user_id == user_id, UserReport.status == ReportStatus.OPEN
            )
        )

    def payment_count(self, user_id: uuid.UUID) -> int:
        return self.db.scalar(select(func.count()).where(Payment.user_id == user_id))

    def staff(self) -> list[User]:
        return list(
            self.db.scalars(
                select(User).where(_has_role(*STAFF_ROLES)).order_by(User.created_at, User.id)
            )
        )

    def active_super_admins(self) -> int:
        return self.db.scalar(
            select(func.count()).where(
                _has_role(RoleName.SUPER_ADMIN), User.status == UserStatus.ACTIVE
            )
        )

    # --- Exports --------------------------------------------------------------------------

    @staticmethod
    def _between(column: Any, since: datetime | None, until: datetime | None) -> list[Any]:
        conditions = []
        if since:
            conditions.append(column >= since)
        if until:
            conditions.append(column < until)
        return conditions

    def count_rows(self, query: Select) -> int:
        return self.db.scalar(select(func.count()).select_from(query.subquery()))

    def members_export(
        self, since: datetime | None, until: datetime | None, now: datetime
    ) -> Select:
        return (
            select(
                User.id,
                Profile.profile_number,
                User.status,
                User.gender,
                Profile.status,
                User.id_verified_at.is_not(None),
                premium_now(now),
                User.created_at,
                func.date(User.last_active_at),
            )
            .outerjoin(Profile, Profile.user_id == User.id)
            .where(_has_role(RoleName.MEMBER), *self._between(User.created_at, since, until))
            .order_by(User.created_at, User.id)
        )

    def payments_export(self, since: datetime | None, until: datetime | None) -> Select:
        refunded = (
            select(func.coalesce(func.sum(Refund.amount_paise), 0))
            .where(Refund.payment_id == Payment.id, Refund.status == RefundStatus.PROCESSED)
            .scalar_subquery()
        )
        return (
            select(
                Payment.id,
                Invoice.number,
                Payment.user_id,
                Invoice.plan_name,
                Payment.provider,
                Payment.method,
                Payment.amount_paise,
                refunded,
                Payment.currency,
                Payment.captured_at,
                Payment.order_id,
            )
            .outerjoin(Invoice, Invoice.payment_id == Payment.id)
            .where(*self._between(Payment.captured_at, since, until))
            .order_by(Payment.captured_at, Payment.id)
        )

    def reports_export(self, since: datetime | None, until: datetime | None) -> Select:
        profile = select(
            literal("profile"),
            UserReport.id,
            UserReport.reason,
            UserReport.status,
            UserReport.resolution,
            UserReport.reported_user_id,
            UserReport.assigned_to_user_id,
            UserReport.handled_by_user_id,
            UserReport.created_at,
            UserReport.handled_at,
        ).where(*self._between(UserReport.created_at, since, until))
        chat = select(
            literal("conversation"),
            ConversationReport.id,
            ConversationReport.reason,
            ConversationReport.status,
            ConversationReport.resolution,
            ConversationReport.conversation_id,
            ConversationReport.assigned_to_user_id,
            ConversationReport.handled_by_user_id,
            ConversationReport.created_at,
            ConversationReport.handled_at,
        ).where(*self._between(ConversationReport.created_at, since, until))
        union = profile.union_all(chat).subquery()
        return select(union).order_by(union.c[8], union.c[1])

    def audit_export(self, since: datetime | None, until: datetime | None) -> Select:
        return (
            select(
                AuditLog.created_at,
                AuditLog.actor_user_id,
                AuditLog.action,
                AuditLog.target_type,
                AuditLog.target_id,
                AuditLog.details,
                AuditLog.ip_address,
            )
            .where(*self._between(AuditLog.created_at, since, until))
            .order_by(AuditLog.created_at, AuditLog.id)
        )

    def rows(self, query: Select, limit: int) -> Iterator[tuple]:
        yield from self.db.execute(query.limit(limit)).yield_per(1000)
