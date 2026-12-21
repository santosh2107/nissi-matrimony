from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.responses import ApiResponse, success_response
from app.db.session import get_db
from app.modules.auth.dependencies import CurrentUser, require_roles
from app.modules.users.models import RoleName
from app.modules.users.schemas import DeletionRequestRead, UserRead
from app.modules.users.service import UserService

router = APIRouter()


@router.get("/me", response_model=ApiResponse[UserRead])
def read_me(user: CurrentUser) -> dict:
    return success_response(UserRead.model_validate(user))


@router.delete(
    "/me",
    response_model=ApiResponse[DeletionRequestRead],
    dependencies=[Depends(require_roles(RoleName.MEMBER))],
)
def request_deletion(user: CurrentUser, db: Session = Depends(get_db)) -> dict:
    """Delete the account. This cannot be undone."""
    return success_response(UserService(db).request_deletion(user))
