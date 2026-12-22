"""What each staff role may do in the admin portal.

Every admin endpoint added from Sprint 11 checks one permission here, on the
server. Earlier endpoints check the same role sets with `require_roles` (profiles,
verification, moderation, billing); the matching permissions below list the same
roles, so the portal can ask one place. Permissions live in code, not a table:
changing what a role may do is a reviewed code change, never a click.
"""

from collections.abc import Callable
from enum import StrEnum

from app.core.exceptions import ForbiddenException
from app.modules.auth.dependencies import CurrentUser
from app.modules.users.models import RoleName, User


class Permission(StrEnum):
    DASHBOARD_VIEW = "dashboard.view"
    REVENUE_VIEW = "revenue.view"
    USERS_READ = "users.read"
    PROFILES_REVIEW = "profiles.review"
    VERIFICATION_REVIEW = "verification.review"
    REPORTS_MANAGE = "reports.manage"
    MEMBERS_MODERATE = "members.moderate"
    BILLING_MANAGE = "billing.manage"
    CONTENT_MANAGE = "content.manage"
    MASTER_DATA_MANAGE = "master_data.manage"
    CAMPAIGNS_MANAGE = "campaigns.manage"
    SETTINGS_MANAGE = "settings.manage"
    STAFF_MANAGE = "staff.manage"
    AUDIT_READ = "audit.read"
    EXPORT_MEMBERS = "export.members"
    EXPORT_PAYMENTS = "export.payments"
    EXPORT_REPORTS = "export.reports"
    EXPORT_AUDIT = "export.audit"


ROLE_PERMISSIONS: dict[RoleName, frozenset[Permission]] = {
    RoleName.SUPER_ADMIN: frozenset(Permission),
    RoleName.VERIFICATION_STAFF: frozenset(
        {
            Permission.DASHBOARD_VIEW,
            Permission.USERS_READ,
            Permission.PROFILES_REVIEW,
            Permission.VERIFICATION_REVIEW,
        }
    ),
    RoleName.SUPPORT_STAFF: frozenset(
        {
            Permission.DASHBOARD_VIEW,
            Permission.USERS_READ,
            Permission.REPORTS_MANAGE,
            Permission.MEMBERS_MODERATE,
            Permission.CONTENT_MANAGE,
            Permission.CAMPAIGNS_MANAGE,
            Permission.EXPORT_MEMBERS,
            Permission.EXPORT_REPORTS,
        }
    ),
    RoleName.FINANCE_STAFF: frozenset(
        {
            Permission.DASHBOARD_VIEW,
            Permission.REVENUE_VIEW,
            Permission.USERS_READ,
            Permission.BILLING_MANAGE,
            Permission.EXPORT_PAYMENTS,
        }
    ),
}


def permissions_of(user: User) -> frozenset[Permission]:
    granted: set[Permission] = set()
    for role in user.roles:
        granted |= ROLE_PERMISSIONS.get(role, frozenset())
    return frozenset(granted)


def has(user: User, permission: Permission) -> bool:
    return permission in permissions_of(user)


def require_permission(permission: Permission) -> Callable[[User], User]:
    """Dependency that admits only staff holding `permission`."""

    def check(user: CurrentUser) -> User:
        if not has(user, permission):
            raise ForbiddenException("You do not have permission to do this")
        return user

    return check
