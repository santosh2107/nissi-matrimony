import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.responses import ApiResponse, success_response
from app.db.session import get_db
from app.modules.auth.dependencies import CurrentUser, require_roles
from app.modules.discovery.schemas import (
    Page,
    ProfileCard,
    PublicProfileRead,
    SavedSearchRead,
    SavedSearchWrite,
    SearchFilters,
    SearchHistoryRead,
    SearchQuery,
)
from app.modules.discovery.service import DiscoveryService
from app.modules.users.models import RoleName

Db = Annotated[Session, Depends(get_db)]
members_only = [Depends(require_roles(RoleName.MEMBER))]

router = APIRouter(dependencies=members_only)
# Served under /profiles, next to the member's own profile.
profile_router = APIRouter(dependencies=members_only)
saved_router = APIRouter(dependencies=members_only)


def _cards(service: DiscoveryService, user, items, total, page: int, page_size: int, **meta):
    service.prepare_cards(user, items)
    return success_response(
        [service.to_card(user, profile) for profile in items],
        meta={
            "page": page,
            "page_size": DiscoveryService.page_size(page_size),
            "total": total,
            **meta,
        },
    )


@router.get("/profiles", response_model=ApiResponse[list[ProfileCard]])
def search_profiles(query: Annotated[SearchQuery, Query()], user: CurrentUser, db: Db) -> dict:
    """Search approved profiles. Filters combine; lists match any of their values."""
    service = DiscoveryService(db)
    filters = SearchFilters.model_validate(query.model_dump(exclude={"sort", "page", "page_size"}))
    items, total = service.search(
        user,
        filters,
        query.sort,
        query.page,
        query.page_size,
        remember=query.page == 1,
    )
    return _cards(service, user, items, total, query.page, query.page_size)


@router.get("/new", response_model=ApiResponse[list[ProfileCard]])
def new_profiles(page: Annotated[Page, Query()], user: CurrentUser, db: Db) -> dict:
    """Profiles approved recently, newest first."""
    service = DiscoveryService(db)
    items, total = service.new_profiles(user, page.page, page.page_size)
    return _cards(service, user, items, total, page.page, page.page_size)


@router.get("/nearby", response_model=ApiResponse[list[ProfileCard]])
def nearby_profiles(page: Annotated[Page, Query()], user: CurrentUser, db: Db) -> dict:
    """Members in the same state as the viewer's profile, same city first.

    Uses the places members wrote in their profiles; no device location.
    `meta.near` is null when the viewer's profile has no state yet.
    """
    service = DiscoveryService(db)
    items, total, near = service.nearby(user, page.page, page.page_size)
    return _cards(service, user, items, total, page.page, page.page_size, near=near)


@router.get("/history", response_model=ApiResponse[list[SearchHistoryRead]])
def search_history(user: CurrentUser, db: Db) -> dict:
    """The member's recent searches, latest first."""
    items = DiscoveryService(db).history(user)
    return success_response([SearchHistoryRead.model_validate(item) for item in items])


@router.delete("/history", response_model=ApiResponse[None])
def clear_search_history(user: CurrentUser, db: Db) -> dict:
    DiscoveryService(db).clear_history(user)
    return success_response(None)


@profile_router.get("/{profile_id}", response_model=ApiResponse[PublicProfileRead])
def read_profile(profile_id: uuid.UUID, user: CurrentUser, db: Db) -> dict:
    """Another member's profile, as their privacy settings allow."""
    service = DiscoveryService(db)
    return success_response(service.to_public(user, service.get_visible(user, profile_id)))


@profile_router.post("/{profile_id}/view", response_model=ApiResponse[None])
def record_profile_view(profile_id: uuid.UUID, user: CurrentUser, db: Db) -> dict:
    """Count that the member opened this profile. Counted once a day per viewer."""
    DiscoveryService(db).record_view(user, profile_id)
    return success_response(None)


@saved_router.get("", response_model=ApiResponse[list[SavedSearchRead]])
def list_saved_searches(user: CurrentUser, db: Db) -> dict:
    items = DiscoveryService(db).saved_searches(user)
    return success_response([SavedSearchRead.model_validate(item) for item in items])


@saved_router.post("", response_model=ApiResponse[SavedSearchRead])
def create_saved_search(data: SavedSearchWrite, user: CurrentUser, db: Db) -> dict:
    saved = DiscoveryService(db).save_search(user, data)
    return success_response(SavedSearchRead.model_validate(saved))


@saved_router.put("/{search_id}", response_model=ApiResponse[SavedSearchRead])
def update_saved_search(
    search_id: uuid.UUID, data: SavedSearchWrite, user: CurrentUser, db: Db
) -> dict:
    saved = DiscoveryService(db).update_search(user, search_id, data)
    return success_response(SavedSearchRead.model_validate(saved))


@saved_router.delete("/{search_id}", response_model=ApiResponse[None])
def delete_saved_search(search_id: uuid.UUID, user: CurrentUser, db: Db) -> dict:
    DiscoveryService(db).delete_search(user, search_id)
    return success_response(None)
