import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from redis import Redis
from sqlalchemy.orm import Session

from app.cache.redis import get_sync_redis
from app.core.responses import ApiResponse, success_response
from app.db.session import get_db
from app.modules.auth.dependencies import Client, CurrentUser, require_roles
from app.modules.connections.models import ReportStatus
from app.modules.moderation.categories import active_categories
from app.modules.moderation.models import ReportKind
from app.modules.moderation.repository import AuditLogRepository
from app.modules.moderation.schemas import (
    AuditLogRead,
    DeletionRequestRead,
    MemberAction,
    MemberModerationRead,
    ReportCategoryRead,
    ReportedMessage,
    ReportQueueItem,
    ReportRead,
    ReportResolve,
)
from app.modules.moderation.service import ModerationService
from app.modules.users.models import DeletionStatus, RoleName
from app.modules.users.repository import DeletionRequestRepository

Db = Annotated[Session, Depends(get_db)]
Cache = Annotated[Redis, Depends(get_sync_redis)]
Page = Annotated[int, Query(ge=1)]
PageSize = Annotated[int, Query(ge=1, le=100)]

# Reports and suspensions are support work; the audit log is for super admins only.
MODERATOR_ROLES = (RoleName.SUPER_ADMIN, RoleName.SUPPORT_STAFF)
AUDITOR_ROLES = (RoleName.SUPER_ADMIN,)

categories_router = APIRouter()
reports_router = APIRouter(dependencies=[Depends(require_roles(*MODERATOR_ROLES))])
members_router = APIRouter(dependencies=[Depends(require_roles(*MODERATOR_ROLES))])
deletions_router = APIRouter(dependencies=[Depends(require_roles(*MODERATOR_ROLES))])
audit_router = APIRouter(dependencies=[Depends(require_roles(*AUDITOR_ROLES))])


def _category_read(category) -> ReportCategoryRead:
    return ReportCategoryRead(
        code=category.code,
        label=category.label,
        for_profiles=category.for_profiles,
        for_conversations=category.for_conversations,
    )


@categories_router.get("/categories", response_model=ApiResponse[list[ReportCategoryRead]])
def report_categories(_: CurrentUser, db: Db, kind: ReportKind | None = None) -> dict:
    """Reasons a member can choose when reporting a profile or a conversation."""
    return success_response([_category_read(c) for c in active_categories(db, kind)])


# --- Staff: reports ----------------------------------------------------------------------


@reports_router.get("", response_model=ApiResponse[list[ReportQueueItem]])
def report_queue(
    staff: CurrentUser,
    db: Db,
    kind: ReportKind = ReportKind.PROFILE,
    status: ReportStatus = ReportStatus.OPEN,
    page: Page = 1,
    page_size: PageSize = 20,
) -> dict:
    """Open reports oldest first; `flagged` marks members reported by many members."""
    service = ModerationService(db)
    items, total = service.queue(kind, status, page, page_size)
    return success_response(
        service.to_queue_items(kind, items, staff),
        meta={"page": page, "page_size": page_size, "total": total},
    )


@reports_router.get("/{kind}/{report_id}", response_model=ApiResponse[ReportRead])
def report_detail(kind: ReportKind, report_id: uuid.UUID, staff: CurrentUser, db: Db) -> dict:
    service = ModerationService(db)
    return success_response(service.to_read(kind, service.get(kind, report_id), staff))


@reports_router.post("/{kind}/{report_id}/assign", response_model=ApiResponse[ReportRead])
def assign_report(kind: ReportKind, report_id: uuid.UUID, staff: CurrentUser, db: Db) -> dict:
    service = ModerationService(db)
    return success_response(service.to_read(kind, service.assign(kind, report_id, staff), staff))


@reports_router.post("/{kind}/{report_id}/resolve", response_model=ApiResponse[ReportRead])
def resolve_report(
    kind: ReportKind,
    report_id: uuid.UUID,
    data: ReportResolve,
    staff: CurrentUser,
    client: Client,
    db: Db,
    redis: Cache,
) -> dict:
    """Dismiss, close without action, warn the member, or suspend the member."""
    service = ModerationService(db, redis)
    report = service.resolve(kind, report_id, staff, data.resolution, data.note, client.ip_address)
    return success_response(service.to_read(kind, report, staff))


@reports_router.get(
    "/conversation/{report_id}/messages", response_model=ApiResponse[list[ReportedMessage]]
)
def reported_messages(report_id: uuid.UUID, staff: CurrentUser, client: Client, db: Db) -> dict:
    """The conversation's latest messages. Each read is recorded in the audit log."""
    return success_response(ModerationService(db).messages_for(report_id, staff, client.ip_address))


# --- Staff: members ----------------------------------------------------------------------


@members_router.get("/{user_id}/moderation", response_model=ApiResponse[MemberModerationRead])
def member_moderation(user_id: uuid.UUID, db: Db) -> dict:
    return success_response(ModerationService(db).member_moderation(user_id))


@members_router.post("/{user_id}/warn", response_model=ApiResponse[MemberModerationRead])
def warn_member(
    user_id: uuid.UUID, data: MemberAction, staff: CurrentUser, client: Client, db: Db
) -> dict:
    service = ModerationService(db)
    service.warn(user_id, staff, data.reason, client.ip_address)
    return success_response(service.member_moderation(user_id))


@members_router.post("/{user_id}/suspend", response_model=ApiResponse[MemberModerationRead])
def suspend_member(
    user_id: uuid.UUID,
    data: MemberAction,
    staff: CurrentUser,
    client: Client,
    db: Db,
    redis: Cache,
) -> dict:
    """Signs the member out everywhere and hides them from every other member."""
    service = ModerationService(db, redis)
    service.suspend(user_id, staff, data.reason, client.ip_address)
    return success_response(service.member_moderation(user_id))


@members_router.post("/{user_id}/reinstate", response_model=ApiResponse[MemberModerationRead])
def reinstate_member(
    user_id: uuid.UUID, data: MemberAction, staff: CurrentUser, client: Client, db: Db
) -> dict:
    service = ModerationService(db)
    service.reinstate(user_id, staff, data.reason, client.ip_address)
    return success_response(service.member_moderation(user_id))


# --- Staff: deletion requests and audit log ----------------------------------------------


@deletions_router.get("", response_model=ApiResponse[list[DeletionRequestRead]])
def deletion_requests(
    db: Db,
    status: DeletionStatus = DeletionStatus.PENDING,
    page: Page = 1,
    page_size: PageSize = 20,
) -> dict:
    items, total = DeletionRequestRepository(db).listed(status, (page - 1) * page_size, page_size)
    return success_response(
        [DeletionRequestRead.model_validate(item, from_attributes=True) for item in items],
        meta={"page": page, "page_size": page_size, "total": total},
    )


@audit_router.get("", response_model=ApiResponse[list[AuditLogRead]])
def audit_logs(
    db: Db,
    action: Annotated[str | None, Query(max_length=64)] = None,
    target_type: Annotated[str | None, Query(max_length=32)] = None,
    target_id: Annotated[str | None, Query(max_length=64)] = None,
    actor: uuid.UUID | None = None,
    page: Page = 1,
    page_size: PageSize = 50,
) -> dict:
    """Newest first. Entries cannot be changed or deleted."""
    items, total = AuditLogRepository(db).search(
        action=action,
        target_type=target_type,
        target_id=target_id,
        actor_id=actor,
        offset=(page - 1) * page_size,
        limit=page_size,
    )
    return success_response(
        [AuditLogRead.model_validate(item, from_attributes=True) for item in items],
        meta={"page": page, "page_size": page_size, "total": total},
    )
