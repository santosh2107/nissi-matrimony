import uuid
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import ColumnElement, Select, delete, exists, false, func, select
from sqlalchemy.dialects.postgresql import insert

from app.db.repository import BaseRepository
from app.modules.discovery.models import ProfileView, SavedSearch, SearchHistory
from app.modules.profiles.models import (
    EducationDetails,
    LifestyleDetails,
    PrivacySettings,
    ProfessionalDetails,
    Profile,
    ProfilePhoto,
)
from app.modules.users.models import User


class DiscoveryRepository(BaseRepository[Profile]):
    """Searches other members' profiles. Callers pass the visibility condition."""

    model = Profile

    @staticmethod
    def with_sections(query: Select) -> Select:
        return (
            query.select_from(Profile)
            .join(User, User.id == Profile.user_id)
            .join(PrivacySettings, PrivacySettings.profile_id == Profile.id)
            .outerjoin(EducationDetails, EducationDetails.profile_id == Profile.id)
            .outerjoin(ProfessionalDetails, ProfessionalDetails.profile_id == Profile.id)
            .outerjoin(LifestyleDetails, LifestyleDetails.profile_id == Profile.id)
        )

    def search(
        self,
        conditions: Sequence[ColumnElement[bool]],
        order_by: Sequence[ColumnElement],
        offset: int,
        limit: int,
    ) -> tuple[list[Profile], int]:
        total = self.db.scalar(
            self.with_sections(select(func.count(Profile.id))).where(*conditions)
        )
        ids = self.db.scalars(
            self.with_sections(select(Profile.id))
            .where(*conditions)
            .order_by(*order_by, Profile.id)
            .offset(offset)
            .limit(limit)
        ).all()
        if not ids:
            return [], total or 0
        # Load the page with its sections, keeping the search order.
        loaded = {p.id: p for p in self.db.scalars(select(Profile).where(Profile.id.in_(ids)))}
        return [loaded[profile_id] for profile_id in ids], total or 0

    @staticmethod
    def has_listed_photo(photo_condition: ColumnElement[bool]) -> ColumnElement[bool]:
        return exists(
            select(ProfilePhoto.id).where(ProfilePhoto.profile_id == Profile.id, photo_condition)
        )

    @staticmethod
    def nothing() -> ColumnElement[bool]:
        return false()


class ProfileViewRepository(BaseRepository[ProfileView]):
    model = ProfileView

    def record(self, viewer_id: uuid.UUID, profile_id: uuid.UUID, now: datetime) -> None:
        """Count a view, once per viewer, profile and day, safely under concurrency."""
        statement = insert(ProfileView).values(
            id=uuid.uuid4(),
            viewer_user_id=viewer_id,
            profile_id=profile_id,
            viewed_on=now.date(),
            view_count=1,
            first_viewed_at=now,
            last_viewed_at=now,
        )
        self.db.execute(
            statement.on_conflict_do_update(
                constraint="uq_profile_views_daily",
                set_={
                    "view_count": ProfileView.view_count + 1,
                    "last_viewed_at": statement.excluded.last_viewed_at,
                },
            )
        )


class SavedSearchRepository(BaseRepository[SavedSearch]):
    model = SavedSearch

    def list_for(self, user_id: uuid.UUID) -> list[SavedSearch]:
        query = (
            select(SavedSearch)
            .where(SavedSearch.user_id == user_id)
            .order_by(SavedSearch.updated_at.desc(), SavedSearch.id)
        )
        return list(self.db.scalars(query))

    def count_for(self, user_id: uuid.UUID) -> int:
        query = select(func.count(SavedSearch.id)).where(SavedSearch.user_id == user_id)
        return self.db.scalar(query) or 0

    def get_owned(self, user_id: uuid.UUID, search_id: uuid.UUID) -> SavedSearch | None:
        query = select(SavedSearch).where(
            SavedSearch.id == search_id, SavedSearch.user_id == user_id
        )
        return self.db.scalar(query)

    def name_taken(self, user_id: uuid.UUID, name: str, except_id: uuid.UUID | None) -> bool:
        query = select(SavedSearch.id).where(
            SavedSearch.user_id == user_id, func.lower(SavedSearch.name) == name.lower()
        )
        if except_id is not None:
            query = query.where(SavedSearch.id != except_id)
        return self.db.scalar(query) is not None


class SearchHistoryRepository(BaseRepository[SearchHistory]):
    model = SearchHistory

    def list_for(self, user_id: uuid.UUID, limit: int) -> list[SearchHistory]:
        query = (
            select(SearchHistory)
            .where(SearchHistory.user_id == user_id)
            .order_by(SearchHistory.created_at.desc(), SearchHistory.id)
            .limit(limit)
        )
        return list(self.db.scalars(query))

    def keep_latest(self, user_id: uuid.UUID, keep: int) -> None:
        latest = (
            select(SearchHistory.id)
            .where(SearchHistory.user_id == user_id)
            .order_by(SearchHistory.created_at.desc(), SearchHistory.id)
            .limit(keep)
        )
        self.db.execute(
            delete(SearchHistory).where(
                SearchHistory.user_id == user_id, SearchHistory.id.not_in(latest)
            )
        )

    def clear(self, user_id: uuid.UUID) -> None:
        self.db.execute(delete(SearchHistory).where(SearchHistory.user_id == user_id))
