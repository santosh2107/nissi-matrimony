"""Report categories, shared by profile and conversation reports."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ValidationException
from app.modules.moderation.models import ReportCategory, ReportKind


def active_categories(db: Session, kind: ReportKind | None = None) -> list[ReportCategory]:
    query = select(ReportCategory).where(ReportCategory.is_active.is_(True))
    if kind == ReportKind.PROFILE:
        query = query.where(ReportCategory.for_profiles.is_(True))
    elif kind == ReportKind.CONVERSATION:
        query = query.where(ReportCategory.for_conversations.is_(True))
    return list(db.scalars(query.order_by(ReportCategory.position, ReportCategory.code)))


def require_category(db: Session, code: str, kind: ReportKind) -> ReportCategory:
    """The category a member chose, if it is offered for this kind of report."""
    category = db.get(ReportCategory, code)
    allowed = category is not None and category.is_active
    if allowed and kind == ReportKind.PROFILE:
        allowed = category.for_profiles
    if allowed and kind == ReportKind.CONVERSATION:
        allowed = category.for_conversations
    if not allowed:
        raise ValidationException("Choose a reason from the list")
    return category
