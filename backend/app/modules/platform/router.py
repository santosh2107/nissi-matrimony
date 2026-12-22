from typing import Annotated

from fastapi import APIRouter, Depends
from redis import Redis
from sqlalchemy.orm import Session

from app.cache.redis import get_sync_redis
from app.core.responses import ApiResponse, success_response
from app.db.session import get_db
from app.modules.admin.permissions import Permission, require_permission
from app.modules.auth.dependencies import ClientInfo, get_client_info
from app.modules.platform.schemas import AppConfig, SettingRead, SettingsUpdate
from app.modules.platform.service import PlatformService
from app.modules.users.models import User

Db = Annotated[Session, Depends(get_db)]
Client = Annotated[ClientInfo, Depends(get_client_info)]
SettingsStaff = Annotated[User, Depends(require_permission(Permission.SETTINGS_MANAGE))]

# Public: the app reads it before sign-in.
app_config_router = APIRouter()
admin_settings_router = APIRouter()


@app_config_router.get("", response_model=ApiResponse[AppConfig])
def app_config(db: Db) -> dict:
    """Feature switches and notices for the app. Nothing secret or member-specific."""
    return success_response(PlatformService(db).app_config())


@admin_settings_router.get("", response_model=ApiResponse[list[SettingRead]])
def settings_list(staff: SettingsStaff, db: Db) -> dict:
    """Every setting staff may change, with its value, default and limits."""
    return success_response(PlatformService(db).listed())


@admin_settings_router.patch("", response_model=ApiResponse[list[SettingRead]])
def settings_update(
    data: SettingsUpdate,
    staff: SettingsStaff,
    db: Db,
    client: Client,
    redis: Annotated[Redis, Depends(get_sync_redis)],
) -> dict:
    """Change settings; each change is audited. Changing match settings marks every
    member's recommendations stale."""
    return success_response(
        PlatformService(db).update(staff, data.values, redis, client.ip_address)
    )
