import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from app.modules.users.models import Gender, ProfileCreator, RoleName, UserStatus


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    phone: str | None
    email: str | None
    status: UserStatus
    roles: list[RoleName]
    date_of_birth: date | None
    gender: Gender | None
    profile_created_by: ProfileCreator | None
    created_at: datetime


class DeletionRequestRead(BaseModel):
    status: UserStatus
    deletion_requested_at: datetime
    # When the account's data will be erased (ACCOUNT_ERASURE_AFTER_DAYS later).
    erase_after: datetime
