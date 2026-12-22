import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.responses import ApiResponse, success_response
from app.db.session import get_db
from app.modules.admin.permissions import Permission, require_permission
from app.modules.auth.dependencies import ClientInfo, CurrentUser, get_client_info, require_roles
from app.modules.content.models import BannerPlacement, PageSlug
from app.modules.content.schemas import (
    AdminBannerRead,
    AdminMasterItemRead,
    AdminPageRead,
    BannerRead,
    BannerWrite,
    MasterItemCreate,
    MasterItemRead,
    MasterItemUpdate,
    MasterQuery,
    PageRead,
    PageWrite,
)
from app.modules.content.service import ContentService
from app.modules.users.models import RoleName, User

Db = Annotated[Session, Depends(get_db)]
Client = Annotated[ClientInfo, Depends(get_client_info)]
ContentStaff = Annotated[User, Depends(require_permission(Permission.CONTENT_MANAGE))]
MasterStaff = Annotated[User, Depends(require_permission(Permission.MASTER_DATA_MANAGE))]

banners_router = APIRouter(dependencies=[Depends(require_roles(RoleName.MEMBER))])
# Information pages and master data are public: the app shows them before sign-in.
pages_router = APIRouter()
master_router = APIRouter()
admin_banners_router = APIRouter()
admin_pages_router = APIRouter()
admin_master_router = APIRouter()


# --- Member and public -------------------------------------------------------------------


@banners_router.get("", response_model=ApiResponse[list[BannerRead]])
def banners(user: CurrentUser, db: Db, placement: BannerPlacement = BannerPlacement.HOME) -> dict:
    """Banners live now for this member's membership (free or premium)."""
    items = ContentService(db).banners_for(user, placement)
    return success_response([BannerRead.model_validate(item) for item in items])


@pages_router.get("/{slug}", response_model=ApiResponse[PageRead])
def page(slug: PageSlug, db: Db) -> dict:
    """A published information page: about, faq, terms, privacy or contact."""
    return success_response(PageRead.model_validate(ContentService(db).published_page(slug)))


@master_router.get("", response_model=ApiResponse[list[MasterItemRead]])
def master_data(query: Annotated[MasterQuery, Query()], db: Db) -> dict:
    """Active choices in a list; cities need `parent_id` (their state) to narrow them."""
    items = ContentService(db).master_list(query.category, query.parent_id, active_only=True)
    return success_response([MasterItemRead.model_validate(item) for item in items])


# --- Staff -------------------------------------------------------------------------------


@admin_banners_router.get("", response_model=ApiResponse[list[AdminBannerRead]])
def admin_banners(staff: ContentStaff, db: Db) -> dict:
    return success_response(ContentService(db).banner_list())


@admin_banners_router.post("", response_model=ApiResponse[AdminBannerRead], status_code=201)
def create_banner(data: BannerWrite, staff: ContentStaff, db: Db, client: Client) -> dict:
    service = ContentService(db)
    return success_response(
        service.admin_banner(service.create_banner(staff, data, client.ip_address))
    )


@admin_banners_router.put("/{banner_id}", response_model=ApiResponse[AdminBannerRead])
def update_banner(
    banner_id: uuid.UUID, data: BannerWrite, staff: ContentStaff, db: Db, client: Client
) -> dict:
    service = ContentService(db)
    return success_response(
        service.admin_banner(service.update_banner(staff, banner_id, data, client.ip_address))
    )


@admin_banners_router.delete("/{banner_id}", response_model=ApiResponse[None])
def delete_banner(banner_id: uuid.UUID, staff: ContentStaff, db: Db, client: Client) -> dict:
    ContentService(db).delete_banner(staff, banner_id, client.ip_address)
    return success_response(None)


@admin_pages_router.get("", response_model=ApiResponse[list[AdminPageRead]])
def admin_pages(staff: ContentStaff, db: Db) -> dict:
    """Every page, published or not; a page never saved comes back empty."""
    return success_response(ContentService(db).page_list())


@admin_pages_router.put("/{slug}", response_model=ApiResponse[AdminPageRead])
def save_page(slug: PageSlug, data: PageWrite, staff: ContentStaff, db: Db, client: Client) -> dict:
    """Save a page; each save adds a version."""
    page = ContentService(db).save_page(staff, slug, data, client.ip_address)
    return success_response(AdminPageRead.model_validate(page))


@admin_master_router.get("", response_model=ApiResponse[list[AdminMasterItemRead]])
def admin_master(query: Annotated[MasterQuery, Query()], staff: MasterStaff, db: Db) -> dict:
    items = ContentService(db).master_list(query.category, query.parent_id, active_only=False)
    return success_response([AdminMasterItemRead.model_validate(item) for item in items])


@admin_master_router.post("", response_model=ApiResponse[AdminMasterItemRead], status_code=201)
def create_master(data: MasterItemCreate, staff: MasterStaff, db: Db, client: Client) -> dict:
    item = ContentService(db).create_master(staff, data, client.ip_address)
    return success_response(AdminMasterItemRead.model_validate(item))


@admin_master_router.patch("/{item_id}", response_model=ApiResponse[AdminMasterItemRead])
def update_master(
    item_id: uuid.UUID, data: MasterItemUpdate, staff: MasterStaff, db: Db, client: Client
) -> dict:
    """Rename, reorder or switch an item off. Items are never deleted."""
    item = ContentService(db).update_master(staff, item_id, data, client.ip_address)
    return success_response(AdminMasterItemRead.model_validate(item))
