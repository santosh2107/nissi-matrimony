"""Admin portal: analytics, account search, staff accounts and CSV exports.

Each staff member sees only what their role allows (`permissions.py`). Every
change to a staff account and every export is written to the audit log in the
same transaction.
"""

import csv
import io
import json
import uuid
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import (
    ConflictException,
    ForbiddenException,
    NotFoundException,
    ValidationException,
)
from app.db.base import utc_now
from app.modules.admin.permissions import Permission, has, permissions_of
from app.modules.admin.repository import AdminRepository
from app.modules.admin.schemas import (
    AccountKind,
    AdminDashboard,
    AdminUserDetail,
    AdminUserItem,
    ExportKind,
    ExportQuery,
    MemberFigures,
    ProfileFigures,
    RevenueFigures,
    StaffCreate,
    StaffRead,
    UserQuery,
)
from app.modules.auth.repository import SessionRepository
from app.modules.auth.security import hash_password
from app.modules.moderation import audit
from app.modules.moderation.audit import AuditAction
from app.modules.profiles.models import Profile
from app.modules.profiles.repository import ProfileRepository
from app.modules.users.models import STAFF_ROLES, RoleName, User, UserRole, UserStatus
from app.modules.users.repository import UserRepository

EXPORT_PERMISSIONS = {
    ExportKind.MEMBERS: Permission.EXPORT_MEMBERS,
    ExportKind.PAYMENTS: Permission.EXPORT_PAYMENTS,
    ExportKind.REPORTS: Permission.EXPORT_REPORTS,
    ExportKind.AUDIT: Permission.EXPORT_AUDIT,
}

# Contact details and names never leave in a file; ids link a row back to the portal.
EXPORT_HEADERS = {
    ExportKind.MEMBERS: (
        "user_id",
        "profile_number",
        "account_status",
        "gender",
        "profile_status",
        "id_verified",
        "premium",
        "joined_at",
        "last_active_on",
    ),
    ExportKind.PAYMENTS: (
        "payment_id",
        "invoice_number",
        "user_id",
        "plan",
        "provider",
        "method",
        "amount_paise",
        "refunded_paise",
        "currency",
        "captured_at",
        "order_id",
    ),
    ExportKind.REPORTS: (
        "kind",
        "report_id",
        "reason",
        "status",
        "resolution",
        "subject_id",
        "assigned_to",
        "handled_by",
        "created_at",
        "handled_at",
    ),
    ExportKind.AUDIT: (
        "created_at",
        "actor_user_id",
        "action",
        "target_type",
        "target_id",
        "details",
        "ip_address",
    ),
}

# A spreadsheet runs a cell that starts with one of these as a formula.
_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def csv_cell(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, datetime):
        return value.astimezone(UTC).isoformat()
    if isinstance(value, dict):
        value = json.dumps(value, sort_keys=True, default=str)
    text = str(value)
    if text.startswith(_FORMULA_START):
        return "'" + text
    return text


def _day_start(day: date | None) -> datetime | None:
    return datetime.combine(day, time.min, tzinfo=UTC) if day else None


class AdminService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = AdminRepository(db)
        self.settings = get_settings()

    # --- Dashboard ------------------------------------------------------------------------

    def dashboard(self, staff: User) -> AdminDashboard:
        now = utc_now()
        days = self.settings.analytics_active_days
        since = now - timedelta(days=days)
        revenue = None
        if has(staff, Permission.REVENUE_VIEW):
            revenue = RevenueFigures(
                currency=self.settings.payment_currency, **self.repo.revenue(since)
            )
        reviews_ids = has(staff, Permission.VERIFICATION_REVIEW)
        return AdminDashboard(
            window_days=days,
            members=MemberFigures(**self.repo.member_figures(now, since)),
            profiles=ProfileFigures(**self.repo.profile_figures()),
            pending_verifications=self.repo.pending_verifications() if reviews_ids else None,
            open_reports=(
                self.repo.open_reports() if has(staff, Permission.REPORTS_MANAGE) else None
            ),
            revenue=revenue,
            permissions=sorted(permissions_of(staff)),
        )

    # --- Accounts -------------------------------------------------------------------------

    def _item(self, user: User, profile: Profile | None, premium: bool) -> dict:
        return {
            "id": user.id,
            "email": user.email,
            "phone": user.phone,
            "status": user.status,
            "roles": sorted(user.roles),
            "gender": user.gender,
            "profile_id": (
                f"{self.settings.profile_id_prefix}{profile.profile_number}" if profile else None
            ),
            "full_name": profile.full_name if profile else None,
            "profile_status": profile.status if profile else None,
            "premium": premium,
            "id_verified": user.id_verified_at is not None,
            "last_active_at": user.last_active_at,
            "created_at": user.created_at,
        }

    def users(self, query: UserQuery) -> tuple[list[AdminUserItem], int]:
        staff = None if query.kind is None else query.kind == AccountKind.STAFF
        rows, total = self.repo.search(
            query.q,
            query.status,
            staff,
            self.settings.profile_id_prefix,
            (query.page - 1) * query.page_size,
            query.page_size,
        )
        premium = self.repo.premium_ids([user.id for user, _ in rows], utc_now())
        items = [
            AdminUserItem(**self._item(user, profile, user.id in premium)) for user, profile in rows
        ]
        return items, total

    def user(self, user_id: uuid.UUID) -> AdminUserDetail:
        user = self.db.get(User, user_id)
        if user is None:
            raise NotFoundException("Account not found")
        profile = ProfileRepository(self.db).get_by_user(user_id)
        membership = self.repo.current_membership(user_id, utc_now())
        return AdminUserDetail(
            **self._item(user, profile, membership is not None),
            profile_uuid=profile.id if profile else None,
            plan_name=membership.plan_name if membership else None,
            plan_ends_at=membership.ends_at if membership else None,
            open_reports_against=self.repo.open_reports_against(user_id),
            payments=self.repo.payment_count(user_id),
        )

    # --- Staff ----------------------------------------------------------------------------

    @staticmethod
    def staff_read(user: User) -> StaffRead:
        return StaffRead(
            id=user.id,
            email=user.email,
            roles=sorted(user.roles),
            status=user.status,
            last_active_at=user.last_active_at,
            created_at=user.created_at,
        )

    def staff_list(self) -> list[StaffRead]:
        return [self.staff_read(user) for user in self.repo.staff()]

    def create_staff(self, actor: User, data: StaffCreate, ip: str | None) -> StaffRead:
        users = UserRepository(self.db)
        if users.get_by_identifier(data.email):
            raise ConflictException("An account with this email already exists")
        user = users.add(
            User(
                email=data.email,
                password_hash=hash_password(data.password),
                role_links=[UserRole(role_name=role) for role in data.roles],
            )
        )
        audit.record(
            self.db,
            actor.id,
            AuditAction.STAFF_CREATED,
            "user",
            user.id,
            {"roles": sorted(data.roles)},
            ip,
        )
        self.db.commit()
        return self.staff_read(user)

    def _staff_for_update(self, actor: User, user_id: uuid.UUID) -> User:
        if user_id == actor.id:
            raise ForbiddenException("You cannot change your own staff account")
        user = self.db.get(User, user_id, with_for_update=True)
        if user is None or not (user.roles & STAFF_ROLES):
            raise NotFoundException("Staff account not found")
        if RoleName.MEMBER in user.roles:
            raise ConflictException("This is a member account")
        return user

    def _keeps_a_super_admin(self, user: User) -> None:
        """Refuse a change that would leave nobody able to manage staff."""
        if RoleName.SUPER_ADMIN in user.roles and self.repo.active_super_admins() <= 1:
            raise ConflictException("At least one active super admin must remain")

    def set_roles(
        self, actor: User, user_id: uuid.UUID, roles: list[RoleName], ip: str | None
    ) -> StaffRead:
        user = self._staff_for_update(actor, user_id)
        before = sorted(user.roles)
        if RoleName.SUPER_ADMIN not in roles and user.status == UserStatus.ACTIVE:
            self._keeps_a_super_admin(user)
        user.role_links = [UserRole(role_name=role) for role in roles]
        self.db.flush()
        audit.record(
            self.db,
            actor.id,
            AuditAction.STAFF_ROLES_CHANGED,
            "user",
            user.id,
            {"before": before, "after": sorted(roles)},
            ip,
        )
        self.db.commit()
        self.db.refresh(user)
        return self.staff_read(user)

    def deactivate(self, actor: User, user_id: uuid.UUID, reason: str, ip: str | None) -> StaffRead:
        user = self._staff_for_update(actor, user_id)
        if user.status != UserStatus.ACTIVE:
            raise ConflictException("This staff account is not active")
        self._keeps_a_super_admin(user)
        user.status = UserStatus.SUSPENDED
        SessionRepository(self.db).revoke_all(user.id)
        audit.record(
            self.db,
            actor.id,
            AuditAction.STAFF_DEACTIVATED,
            "user",
            user.id,
            {"reason": reason},
            ip,
        )
        self.db.commit()
        return self.staff_read(user)

    def activate(self, actor: User, user_id: uuid.UUID, reason: str, ip: str | None) -> StaffRead:
        user = self._staff_for_update(actor, user_id)
        if user.status != UserStatus.SUSPENDED:
            raise ConflictException("This staff account is not deactivated")
        user.status = UserStatus.ACTIVE
        audit.record(
            self.db,
            actor.id,
            AuditAction.STAFF_ACTIVATED,
            "user",
            user.id,
            {"reason": reason},
            ip,
        )
        self.db.commit()
        return self.staff_read(user)

    # --- Exports --------------------------------------------------------------------------

    def export(
        self, staff: User, kind: ExportKind, query: ExportQuery, ip: str | None
    ) -> tuple[str, str]:
        """The CSV text and its file name. Refused above EXPORT_MAX_ROWS rows, so a file
        is never silently cut short."""
        if not has(staff, EXPORT_PERMISSIONS[kind]):
            raise ForbiddenException("You do not have permission to export this")
        since = _day_start(query.since)
        until = _day_start(query.until + timedelta(days=1)) if query.until else None
        now = utc_now()
        select_rows = {
            ExportKind.MEMBERS: lambda: self.repo.members_export(since, until, now),
            ExportKind.PAYMENTS: lambda: self.repo.payments_export(since, until),
            ExportKind.REPORTS: lambda: self.repo.reports_export(since, until),
            ExportKind.AUDIT: lambda: self.repo.audit_export(since, until),
        }[kind]()
        limit = self.settings.export_max_rows
        count = self.repo.count_rows(select_rows)
        if count > limit:
            raise ValidationException(
                f"This export has {count} rows; the limit is {limit}. Choose a shorter date range"
            )

        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(EXPORT_HEADERS[kind])
        for row in self.repo.rows(select_rows, limit):
            writer.writerow([csv_cell(value) for value in row])

        audit.record(
            self.db,
            staff.id,
            AuditAction.EXPORT_CREATED,
            "export",
            kind,
            {
                "since": query.since.isoformat() if query.since else None,
                "until": query.until.isoformat() if query.until else None,
                "rows": count,
            },
            ip,
        )
        self.db.commit()
        return buffer.getvalue(), f"{kind}-{now.strftime('%Y%m%d-%H%M%S')}.csv"
