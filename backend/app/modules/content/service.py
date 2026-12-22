"""Banners, information pages and master data. Every staff change is audited."""

import uuid
from datetime import datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictException, NotFoundException, ValidationException
from app.db.base import utc_now
from app.modules.billing import entitlements
from app.modules.content.models import (
    Banner,
    BannerAudience,
    CmsPage,
    MasterCategory,
    MasterDataItem,
    PageSlug,
)
from app.modules.content.repository import (
    BannerRepository,
    MasterDataRepository,
    PageRepository,
)
from app.modules.content.schemas import (
    AdminBannerRead,
    AdminPageRead,
    BannerWrite,
    MasterItemCreate,
    MasterItemUpdate,
    PageWrite,
)
from app.modules.moderation import audit
from app.modules.moderation.audit import AuditAction
from app.modules.platform import service as platform
from app.modules.users.models import User


def banner_state(banner: Banner, now: datetime) -> str:
    if not banner.is_active:
        return "off"
    if banner.starts_at > now:
        return "scheduled"
    if banner.ends_at is not None and banner.ends_at <= now:
        return "ended"
    return "live"


class ContentService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.banners = BannerRepository(db)
        self.pages = PageRepository(db)
        self.master = MasterDataRepository(db)

    # --- Banners ------------------------------------------------------------------------

    def banners_for(self, member: User, placement: str) -> list[Banner]:
        if not platform.effective(self.db)["banners_enabled"]:
            return []
        premium = entitlements.for_user(self.db, member.id).premium
        audience = BannerAudience.PREMIUM if premium else BannerAudience.FREE
        return self.banners.live(placement, [BannerAudience.ALL, audience], utc_now())

    def admin_banner(self, banner: Banner) -> AdminBannerRead:
        return AdminBannerRead.model_validate(
            {
                **{c: getattr(banner, c) for c in AdminBannerRead.model_fields if c != "state"},
                "state": banner_state(banner, utc_now()),
            }
        )

    def banner_list(self) -> list[AdminBannerRead]:
        return [self.admin_banner(banner) for banner in self.banners.all()]

    def create_banner(self, staff: User, data: BannerWrite, ip: str | None) -> Banner:
        banner = self.banners.add(Banner(**data.model_dump(), created_by_user_id=staff.id))
        audit.record(self.db, staff.id, AuditAction.BANNER_CREATED, "banner", banner.id, {}, ip)
        self.db.commit()
        return banner

    def _banner(self, banner_id: uuid.UUID) -> Banner:
        banner = self.banners.get(banner_id)
        if banner is None:
            raise NotFoundException("Banner not found")
        return banner

    def update_banner(
        self, staff: User, banner_id: uuid.UUID, data: BannerWrite, ip: str | None
    ) -> Banner:
        banner = self._banner(banner_id)
        for key, value in data.model_dump().items():
            setattr(banner, key, value)
        audit.record(self.db, staff.id, AuditAction.BANNER_UPDATED, "banner", banner.id, {}, ip)
        self.db.commit()
        return banner

    def delete_banner(self, staff: User, banner_id: uuid.UUID, ip: str | None) -> None:
        banner = self._banner(banner_id)
        self.banners.delete(banner)
        audit.record(self.db, staff.id, AuditAction.BANNER_DELETED, "banner", banner_id, {}, ip)
        self.db.commit()

    # --- Pages --------------------------------------------------------------------------

    def published_page(self, slug: PageSlug) -> CmsPage:
        page = self.pages.get(str(slug))
        if page is None or not page.is_published:
            raise NotFoundException("This page is not available yet")
        return page

    def page_list(self) -> list[AdminPageRead]:
        saved = {page.slug: page for page in self.pages.all()}
        result = []
        for slug in PageSlug:
            page = saved.get(slug)
            if page is None:
                result.append(
                    AdminPageRead(
                        slug=slug,
                        title="",
                        body="",
                        version=0,
                        updated_at=utc_now(),
                        is_published=False,
                    )
                )
            else:
                result.append(AdminPageRead.model_validate(page))
        return result

    def save_page(self, staff: User, slug: PageSlug, data: PageWrite, ip: str | None) -> CmsPage:
        page = self.pages.get_for_update(str(slug))
        if page is None:
            page = self.pages.add(
                CmsPage(slug=str(slug), **data.model_dump(), updated_by_user_id=staff.id)
            )
        else:
            page.title, page.body, page.is_published = data.title, data.body, data.is_published
            page.version += 1
            page.updated_by_user_id = staff.id
        audit.record(
            self.db,
            staff.id,
            AuditAction.PAGE_UPDATED,
            "page",
            str(slug),
            {"version": page.version, "published": data.is_published},
            ip,
        )
        self.db.commit()
        return page

    # --- Master data --------------------------------------------------------------------

    def master_list(
        self, category: MasterCategory, parent_id: uuid.UUID | None, active_only: bool
    ) -> list[MasterDataItem]:
        return self.master.listed(str(category), parent_id, active_only)

    def _check_parent(self, category: str, parent_id: uuid.UUID | None) -> None:
        if category == MasterCategory.CITY:
            parent = self.master.get(parent_id) if parent_id else None
            if parent is None or parent.category != MasterCategory.STATE:
                raise ValidationException("A city needs its state as parent")
        elif parent_id is not None:
            raise ValidationException("Only cities have a parent")

    def create_master(self, staff: User, data: MasterItemCreate, ip: str | None) -> MasterDataItem:
        self._check_parent(data.category, data.parent_id)
        item = MasterDataItem(**data.model_dump())
        try:
            with self.db.begin_nested():
                self.master.add(item)
        except IntegrityError as error:
            raise ConflictException("This item is already in the list") from error
        audit.record(
            self.db,
            staff.id,
            AuditAction.MASTER_DATA_CREATED,
            "master_data",
            item.id,
            {"category": data.category},
            ip,
        )
        self.db.commit()
        return item

    def update_master(
        self, staff: User, item_id: uuid.UUID, data: MasterItemUpdate, ip: str | None
    ) -> MasterDataItem:
        item = self.master.get(item_id)
        if item is None:
            raise NotFoundException("Item not found")
        changes = data.model_dump(exclude_none=True)
        for key, value in changes.items():
            setattr(item, key, value)
        try:
            with self.db.begin_nested():
                self.db.flush()
        except IntegrityError as error:
            raise ConflictException("This item is already in the list") from error
        audit.record(
            self.db,
            staff.id,
            AuditAction.MASTER_DATA_UPDATED,
            "master_data",
            item.id,
            {"changed": sorted(changes)},
            ip,
        )
        self.db.commit()
        return item
