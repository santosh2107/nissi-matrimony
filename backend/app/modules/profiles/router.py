import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile
from redis import Redis
from sqlalchemy.orm import Session

from app.cache.redis import get_sync_redis
from app.core.config import get_settings
from app.core.exceptions import NotFoundException, ValidationException
from app.core.responses import ApiResponse, success_response
from app.core.storage import MediaStorage, get_media_storage
from app.db.session import get_db
from app.modules.auth.dependencies import CurrentUser, require_roles
from app.modules.profiles.media import PhotoVariant, check_signature, storage_key
from app.modules.profiles.models import Profile, ProfilePhoto, ProfileStatus
from app.modules.profiles.schemas import (
    PhotoOrderUpdate,
    PreferencesRead,
    PreferencesUpdate,
    PrivacyRead,
    PrivacyUpdate,
    ProfileRead,
    ProfileUpdate,
    RejectRequest,
    ReviewProfileRead,
    ReviewQueueItem,
)
from app.modules.profiles.service import ProfileService
from app.modules.profiles.visibility import REVIEWER_ROLES, can_view_photo
from app.modules.users.models import RoleName, User

Db = Annotated[Session, Depends(get_db)]
Storage = Annotated[MediaStorage, Depends(get_media_storage)]

router = APIRouter(dependencies=[Depends(require_roles(RoleName.MEMBER))])
admin_router = APIRouter(dependencies=[Depends(require_roles(*REVIEWER_ROLES))])
# /privacy: the same settings as /profiles/me/privacy, at the path the SRS names.
privacy_router = APIRouter(dependencies=[Depends(require_roles(RoleName.MEMBER))])
media_router = APIRouter()


def _own(user: User, profile: Profile, service: ProfileService) -> dict:
    return success_response(service.to_read(profile, user))


# --- Member: own profile ----------------------------------------------------------------


@router.get("/me", response_model=ApiResponse[ProfileRead])
def read_own_profile(user: CurrentUser, db: Db) -> dict:
    """The signed-in member's profile, created as an empty draft on first use."""
    service = ProfileService(db)
    return _own(user, service.get_own(user), service)


@router.patch("/me", response_model=ApiResponse[ProfileRead])
def update_own_profile(changes: ProfileUpdate, user: CurrentUser, db: Db) -> dict:
    """Save any part of the profile. Saving an approved profile sends it back for review."""
    service = ProfileService(db)
    return _own(user, service.update(user, changes), service)


@router.post("/me/submit", response_model=ApiResponse[ProfileRead])
def submit_own_profile(user: CurrentUser, db: Db) -> dict:
    """Submit for approval. Fails with the list of missing fields if incomplete."""
    service = ProfileService(db)
    return _own(user, service.submit(user), service)


@router.get("/me/preferences", response_model=ApiResponse[PreferencesRead])
def read_preferences(user: CurrentUser, db: Db) -> dict:
    profile = ProfileService(db).get_own(user)
    return success_response(PreferencesRead.model_validate(profile.preferences))


@router.patch("/me/preferences", response_model=ApiResponse[PreferencesRead])
def update_preferences(changes: PreferencesUpdate, user: CurrentUser, db: Db) -> dict:
    profile = ProfileService(db).update_preferences(user, changes)
    return success_response(PreferencesRead.model_validate(profile.preferences))


@router.get("/me/privacy", response_model=ApiResponse[PrivacyRead])
def read_privacy(user: CurrentUser, db: Db) -> dict:
    profile = ProfileService(db).get_own(user)
    return success_response(PrivacyRead.model_validate(profile.privacy))


@router.patch("/me/privacy", response_model=ApiResponse[PrivacyRead])
def update_privacy(changes: PrivacyUpdate, user: CurrentUser, db: Db) -> dict:
    """Includes `hide_profile`, which takes the profile out of discovery."""
    profile = ProfileService(db).update_privacy(user, changes)
    return success_response(PrivacyRead.model_validate(profile.privacy))


privacy_router.add_api_route(
    "", read_privacy, methods=["GET"], response_model=ApiResponse[PrivacyRead]
)
privacy_router.add_api_route(
    "", update_privacy, methods=["PATCH"], response_model=ApiResponse[PrivacyRead]
)


# --- Member: photos ----------------------------------------------------------------------


@router.post("/me/photos", response_model=ApiResponse[ProfileRead])
def upload_photo(
    user: CurrentUser,
    db: Db,
    storage: Storage,
    redis: Annotated[Redis, Depends(get_sync_redis)],
    file: Annotated[UploadFile, File(description="JPEG, PNG or WebP")],
) -> dict:
    """Add a photo. It is checked, stripped of metadata and resized on the server."""
    limit = get_settings().photo_max_bytes
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise ValidationException(f"The photo must be smaller than {limit // 1_000_000} MB")
    service = ProfileService(db)
    return _own(user, service.add_photo(user, data, redis, storage), service)


@router.put("/me/photos/order", response_model=ApiResponse[ProfileRead])
def reorder_photos(order: PhotoOrderUpdate, user: CurrentUser, db: Db) -> dict:
    service = ProfileService(db)
    return _own(user, service.reorder_photos(user, order.photo_ids), service)


@router.post("/me/photos/{photo_id}/primary", response_model=ApiResponse[ProfileRead])
def set_primary_photo(photo_id: uuid.UUID, user: CurrentUser, db: Db) -> dict:
    service = ProfileService(db)
    return _own(user, service.set_primary(user, photo_id), service)


@router.delete("/me/photos/{photo_id}", response_model=ApiResponse[ProfileRead])
def delete_photo(photo_id: uuid.UUID, user: CurrentUser, db: Db, storage: Storage) -> dict:
    service = ProfileService(db)
    return _own(user, service.delete_photo(user, photo_id, storage), service)


# --- Staff: approval ---------------------------------------------------------------------


@admin_router.get("", response_model=ApiResponse[list[ReviewQueueItem]])
def review_queue(
    staff: CurrentUser,
    db: Db,
    status: ProfileStatus = ProfileStatus.PENDING_APPROVAL,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> dict:
    """Profiles in a status, longest waiting first."""
    service = ProfileService(db)
    items, total = service.review_queue(status, page, page_size)
    return success_response(
        [service.to_queue_item(profile, staff) for profile in items],
        meta={"page": page, "page_size": page_size, "total": total},
    )


@admin_router.get("/{profile_id}", response_model=ApiResponse[ReviewProfileRead])
def review_profile(profile_id: uuid.UUID, staff: CurrentUser, db: Db) -> dict:
    service = ProfileService(db)
    return success_response(service.to_review_read(service.get_for_review(profile_id), staff))


@admin_router.post("/{profile_id}/approve", response_model=ApiResponse[ReviewProfileRead])
def approve_profile(profile_id: uuid.UUID, staff: CurrentUser, db: Db) -> dict:
    service = ProfileService(db)
    return success_response(service.to_review_read(service.approve(profile_id, staff), staff))


@admin_router.post("/{profile_id}/reject", response_model=ApiResponse[ReviewProfileRead])
def reject_profile(
    profile_id: uuid.UUID, request: RejectRequest, staff: CurrentUser, db: Db
) -> dict:
    """The reason is shown to the member, who can edit and submit again."""
    service = ProfileService(db)
    profile = service.reject(profile_id, staff, request.reason)
    return success_response(service.to_review_read(profile, staff))


# --- Photo files -------------------------------------------------------------------------


@media_router.get(
    "/photos/{photo_id}/{variant}",
    response_class=Response,
    responses={200: {"content": {"image/jpeg": {}}}},
)
def read_photo(
    photo_id: uuid.UUID,
    variant: PhotoVariant,
    viewer: uuid.UUID,
    expires: int,
    signature: Annotated[str, Query(max_length=64)],
    db: Db,
    storage: Storage,
) -> Response:
    """Serve a photo through a link from the API. Access is checked again here,
    so hiding a profile or a photo takes effect at once."""
    not_found = NotFoundException("Photo not found")
    if not check_signature(photo_id, variant, viewer, expires, signature):
        raise not_found
    photo = db.get(ProfilePhoto, photo_id)
    viewer_user = db.get(User, viewer)
    if photo is None or viewer_user is None:
        raise not_found
    profile = db.get(Profile, photo.profile_id)
    if not can_view_photo(viewer_user, profile, photo):
        raise not_found
    data = storage.read(storage_key(photo, variant))
    if data is None:
        raise not_found
    return Response(
        content=data,
        media_type="image/jpeg",
        headers={
            "Cache-Control": "private, max-age=300",
            "X-Content-Type-Options": "nosniff",
        },
    )
