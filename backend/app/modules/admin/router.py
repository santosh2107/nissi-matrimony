import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.responses import ApiResponse, success_response
from app.db.session import get_db
from app.modules.admin.permissions import Permission, require_permission
from app.modules.admin.schemas import (
    AdminDashboard,
    AdminUserDetail,
    AdminUserItem,
    ExportKind,
    ExportQuery,
    StaffCreate,
    StaffRead,
    StaffReason,
    StaffRolesUpdate,
    UserQuery,
)
from app.modules.admin.service import AdminService
from app.modules.auth.dependencies import ClientInfo, CurrentUser, get_client_info
from app.modules.users.models import User

Db = Annotated[Session, Depends(get_db)]
Client = Annotated[ClientInfo, Depends(get_client_info)]
Viewer = Annotated[User, Depends(require_permission(Permission.DASHBOARD_VIEW))]
StaffManager = Annotated[User, Depends(require_permission(Permission.STAFF_MANAGE))]

dashboard_router = APIRouter()
users_router = APIRouter(dependencies=[Depends(require_permission(Permission.USERS_READ))])
staff_router = APIRouter()
exports_router = APIRouter()


@dashboard_router.get("", response_model=ApiResponse[AdminDashboard])
def admin_dashboard(staff: Viewer, db: Db) -> dict:
    """Figures from live data; sections the role may not see are null."""
    return success_response(AdminService(db).dashboard(staff))


@users_router.get("", response_model=ApiResponse[list[AdminUserItem]])
def user_search(query: Annotated[UserQuery, Query()], db: Db) -> dict:
    """Search by email, phone, name, profile number or account id; newest first."""
    items, total = AdminService(db).users(query)
    return success_response(
        items, meta={"page": query.page, "page_size": query.page_size, "total": total}
    )


@users_router.get("/{user_id}", response_model=ApiResponse[AdminUserDetail])
def user_detail(user_id: uuid.UUID, db: Db) -> dict:
    return success_response(AdminService(db).user(user_id))


@staff_router.get("", response_model=ApiResponse[list[StaffRead]])
def staff_list(staff: StaffManager, db: Db) -> dict:
    return success_response(AdminService(db).staff_list())


@staff_router.post("", response_model=ApiResponse[StaffRead], status_code=201)
def staff_create(data: StaffCreate, staff: StaffManager, db: Db, client: Client) -> dict:
    """Create a staff account with a first password, which is never logged or returned."""
    return success_response(AdminService(db).create_staff(staff, data, client.ip_address))


@staff_router.put("/{user_id}/roles", response_model=ApiResponse[StaffRead])
def staff_roles(
    user_id: uuid.UUID, data: StaffRolesUpdate, staff: StaffManager, db: Db, client: Client
) -> dict:
    return success_response(
        AdminService(db).set_roles(staff, user_id, data.roles, client.ip_address)
    )


@staff_router.post("/{user_id}/deactivate", response_model=ApiResponse[StaffRead])
def staff_deactivate(
    user_id: uuid.UUID, data: StaffReason, staff: StaffManager, db: Db, client: Client
) -> dict:
    """Sign the account out everywhere and refuse its sign-ins until activated."""
    return success_response(
        AdminService(db).deactivate(staff, user_id, data.reason, client.ip_address)
    )


@staff_router.post("/{user_id}/activate", response_model=ApiResponse[StaffRead])
def staff_activate(
    user_id: uuid.UUID, data: StaffReason, staff: StaffManager, db: Db, client: Client
) -> dict:
    return success_response(
        AdminService(db).activate(staff, user_id, data.reason, client.ip_address)
    )


@exports_router.get(
    "/{kind}",
    response_class=Response,
    responses={200: {"content": {"text/csv": {}}}},
)
def export_csv(
    kind: ExportKind,
    query: Annotated[ExportQuery, Query()],
    staff: CurrentUser,
    db: Db,
    client: Client,
) -> Response:
    """A CSV file, so outside the envelope. Each kind needs its own export permission;
    every export is audited."""
    content, filename = AdminService(db).export(staff, kind, query, client.ip_address)
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )
