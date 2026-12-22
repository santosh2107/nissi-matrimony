import uuid
from datetime import datetime

from sqlalchemy import or_, select

from app.db.repository import BaseRepository
from app.modules.content.models import Banner, CmsPage, MasterDataItem


class BannerRepository(BaseRepository[Banner]):
    model = Banner

    def all(self) -> list[Banner]:
        return list(
            self.db.scalars(select(Banner).order_by(Banner.starts_at.desc(), Banner.sort_order))
        )

    def live(self, placement: str, audiences: list[str], now: datetime) -> list[Banner]:
        return list(
            self.db.scalars(
                select(Banner)
                .where(
                    Banner.is_active.is_(True),
                    Banner.placement == placement,
                    Banner.audience.in_(audiences),
                    Banner.starts_at <= now,
                    or_(Banner.ends_at.is_(None), Banner.ends_at > now),
                )
                .order_by(Banner.sort_order, Banner.starts_at.desc())
            )
        )


class PageRepository(BaseRepository[CmsPage]):
    model = CmsPage

    def all(self) -> list[CmsPage]:
        return list(self.db.scalars(select(CmsPage).order_by(CmsPage.slug)))

    def get_for_update(self, slug: str) -> CmsPage | None:
        return self.db.get(CmsPage, slug, with_for_update=True)


class MasterDataRepository(BaseRepository[MasterDataItem]):
    model = MasterDataItem

    def listed(
        self, category: str, parent_id: uuid.UUID | None, active_only: bool
    ) -> list[MasterDataItem]:
        query = select(MasterDataItem).where(MasterDataItem.category == category)
        if parent_id is not None:
            query = query.where(MasterDataItem.parent_id == parent_id)
        if active_only:
            query = query.where(MasterDataItem.is_active.is_(True))
        return list(
            self.db.scalars(query.order_by(MasterDataItem.sort_order, MasterDataItem.label))
        )
