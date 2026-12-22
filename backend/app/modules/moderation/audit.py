"""The audit log: who did what to whom, for staff actions and system erasure.

`record` only adds the entry to the caller's transaction, so the entry is saved
with the change it describes or not at all. Never put documents, message text or
contact details in `details`: ids, decisions and reasons only.
"""

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.modules.moderation.models import AuditLog


class AuditAction:
    PROFILE_APPROVED = "profile.approved"
    PROFILE_REJECTED = "profile.rejected"
    VERIFICATION_ASSIGNED = "verification.assigned"
    VERIFICATION_APPROVED = "verification.approved"
    VERIFICATION_REJECTED = "verification.rejected"
    VERIFICATION_DOCUMENT_VIEWED = "verification.document_viewed"
    VERIFICATION_DOCUMENTS_PURGED = "verification.documents_purged"
    REPORT_ASSIGNED = "report.assigned"
    REPORT_RESOLVED = "report.resolved"
    REPORT_MESSAGES_VIEWED = "report.messages_viewed"
    MEMBER_WARNED = "member.warned"
    MEMBER_SUSPENDED = "member.suspended"
    MEMBER_REINSTATED = "member.reinstated"
    ACCOUNT_ERASED = "account.erased"
    PLAN_CREATED = "plan.created"
    PLAN_UPDATED = "plan.updated"
    PLAN_PRICE_ADDED = "plan.price_added"
    PLAN_PRICE_UPDATED = "plan.price_updated"
    COUPON_CREATED = "coupon.created"
    COUPON_UPDATED = "coupon.updated"
    PAYMENT_REFUNDED = "payment.refunded"
    SUBSCRIPTION_CANCELLED = "subscription.cancelled"
    SETTINGS_UPDATED = "settings.updated"
    BANNER_CREATED = "banner.created"
    BANNER_UPDATED = "banner.updated"
    BANNER_DELETED = "banner.deleted"
    PAGE_UPDATED = "page.updated"
    MASTER_DATA_CREATED = "master_data.created"
    MASTER_DATA_UPDATED = "master_data.updated"
    CAMPAIGN_CREATED = "campaign.created"
    CAMPAIGN_CANCELLED = "campaign.cancelled"
    TEMPLATE_UPDATED = "template.updated"
    STAFF_CREATED = "staff.created"
    STAFF_ROLES_CHANGED = "staff.roles_changed"
    STAFF_DEACTIVATED = "staff.deactivated"
    STAFF_ACTIVATED = "staff.activated"
    EXPORT_CREATED = "export.created"


def record(
    db: Session,
    actor_id: uuid.UUID | None,
    action: str,
    target_type: str,
    target_id: uuid.UUID | str,
    details: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        actor_user_id=actor_id,
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        details=details or {},
        ip_address=ip_address,
    )
    db.add(entry)
    db.flush()
    return entry
