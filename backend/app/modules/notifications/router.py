import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.responses import ApiResponse, success_response
from app.db.session import get_db
from app.modules.admin.permissions import Permission, require_permission
from app.modules.auth.dependencies import ClientInfo, CurrentUser, get_client_info, require_roles
from app.modules.notifications.campaigns import CampaignService
from app.modules.notifications.models import NotificationKind
from app.modules.notifications.schemas import (
    AudienceRead,
    CampaignCreate,
    CampaignRead,
    DeviceRead,
    DeviceWrite,
    NotificationQuery,
    NotificationRead,
    PreferenceRead,
    PreferencesUpdate,
    ReadAllResult,
    Segment,
    TemplateRead,
    TemplateUpdate,
)
from app.modules.notifications.service import NotificationService
from app.modules.users.models import RoleName, User

Db = Annotated[Session, Depends(get_db)]
members_only = [Depends(require_roles(RoleName.MEMBER))]

notifications_router = APIRouter(dependencies=members_only)
preferences_router = APIRouter(dependencies=members_only)
devices_router = APIRouter(dependencies=members_only)


# --- Notices -----------------------------------------------------------------------------


@notifications_router.get("", response_model=ApiResponse[list[NotificationRead]])
def notification_list(
    user: CurrentUser, db: Db, query: Annotated[NotificationQuery, Query()]
) -> dict:
    """The member's notices, newest first. `meta.unread` counts all unread notices."""
    service = NotificationService(db)
    items, total = service.listed(user, query.page, query.page_size, query.unread_only)
    return success_response(
        items,
        meta={
            "page": query.page,
            "page_size": min(query.page_size, get_settings().notifications_page_max),
            "total": total,
            "unread": service.unread_count(user),
        },
    )


@notifications_router.patch("/{notification_id}/read", response_model=ApiResponse[NotificationRead])
def mark_read(notification_id: uuid.UUID, user: CurrentUser, db: Db) -> dict:
    return success_response(NotificationService(db).mark_read(user, notification_id))


@notifications_router.post("/read-all", response_model=ApiResponse[ReadAllResult])
def mark_all_read(user: CurrentUser, db: Db) -> dict:
    return success_response(ReadAllResult(marked=NotificationService(db).mark_all_read(user)))


# --- Preferences -------------------------------------------------------------------------


@preferences_router.get("", response_model=ApiResponse[list[PreferenceRead]])
def preference_list(user: CurrentUser, db: Db) -> dict:
    """Every kind, with the member's choice or the default."""
    return success_response(NotificationService(db).preference_list(user))


@preferences_router.put("", response_model=ApiResponse[list[PreferenceRead]])
def update_preferences(data: PreferencesUpdate, user: CurrentUser, db: Db) -> dict:
    """Changes only the channels given; the rest keep their value."""
    return success_response(NotificationService(db).update_preferences(user, data))


# --- Devices -----------------------------------------------------------------------------


@devices_router.get("", response_model=ApiResponse[list[DeviceRead]])
def device_list(user: CurrentUser, db: Db) -> dict:
    devices = NotificationService(db).device_list(user)
    return success_response([DeviceRead.model_validate(device) for device in devices])


@devices_router.post("", response_model=ApiResponse[DeviceRead])
def register_device(data: DeviceWrite, user: CurrentUser, db: Db) -> dict:
    """Registers this device for pushes, or refreshes it. Call after each sign-in."""
    device = NotificationService(db).register_device(user, data)
    return success_response(DeviceRead.model_validate(device))


@devices_router.delete("/{device_id}", response_model=ApiResponse[None])
def remove_device(device_id: uuid.UUID, user: CurrentUser, db: Db) -> dict:
    """Stops pushes to a device, for example on sign-out."""
    NotificationService(db).remove_device(user, device_id)
    return success_response(None)


# --- Staff: campaigns and wording ---------------------------------------------------------

CampaignStaff = Annotated[User, Depends(require_permission(Permission.CAMPAIGNS_MANAGE))]
Client = Annotated[ClientInfo, Depends(get_client_info)]

admin_campaigns_router = APIRouter()
admin_templates_router = APIRouter()


@admin_campaigns_router.get("", response_model=ApiResponse[list[CampaignRead]])
def campaign_list(
    staff: CampaignStaff,
    db: Db,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> dict:
    items, total = CampaignService(db).listed(page, page_size)
    return success_response(items, meta={"page": page, "page_size": page_size, "total": total})


@admin_campaigns_router.post("/audience", response_model=ApiResponse[AudienceRead])
def campaign_audience(segment: Segment, staff: CampaignStaff, db: Db) -> dict:
    """How many members a segment reaches now, to confirm before sending."""
    return success_response(AudienceRead(members=CampaignService(db).audience(segment)))


@admin_campaigns_router.post("", response_model=ApiResponse[CampaignRead], status_code=201)
def campaign_create(data: CampaignCreate, staff: CampaignStaff, db: Db, client: Client) -> dict:
    return success_response(CampaignService(db).create(staff, data, client.ip_address))


@admin_campaigns_router.post("/{campaign_id}/cancel", response_model=ApiResponse[CampaignRead])
def campaign_cancel(campaign_id: uuid.UUID, staff: CampaignStaff, db: Db, client: Client) -> dict:
    return success_response(CampaignService(db).cancel(staff, campaign_id, client.ip_address))


@admin_templates_router.get("", response_model=ApiResponse[list[TemplateRead]])
def template_list(staff: CampaignStaff, db: Db) -> dict:
    return success_response(CampaignService(db).template_list())


@admin_templates_router.patch("/{kind}", response_model=ApiResponse[TemplateRead])
def template_update(
    kind: NotificationKind, data: TemplateUpdate, staff: CampaignStaff, db: Db, client: Client
) -> dict:
    """Reword a notice. Only the kind's own placeholders are allowed."""
    return success_response(
        CampaignService(db).update_template(staff, kind, data, client.ip_address)
    )
