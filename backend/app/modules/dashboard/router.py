from typing import Annotated

from fastapi import APIRouter, Depends
from redis import Redis
from sqlalchemy.orm import Session

from app.cache.redis import get_sync_redis
from app.core.responses import ApiResponse, success_response
from app.db.session import get_db
from app.modules.auth.dependencies import CurrentUser, require_roles
from app.modules.dashboard.schemas import DashboardRead
from app.modules.dashboard.service import DashboardService
from app.modules.users.models import RoleName

router = APIRouter(dependencies=[Depends(require_roles(RoleName.MEMBER))])


@router.get("", response_model=ApiResponse[DashboardRead])
def dashboard(
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    redis: Annotated[Redis, Depends(get_sync_redis)],
) -> dict:
    """Counts for the member's home screen, each matching the list it summarises."""
    return success_response(DashboardService(db, redis).summary(user))
