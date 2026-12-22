import uuid

from sqlalchemy import func, select

from app.db.repository import BaseRepository
from app.modules.profiles.models import Profile, ProfilePhoto, ProfileStatusHistory
from app.modules.users.models import User, UserStatus


class ProfileRepository(BaseRepository[Profile]):
    model = Profile

    def get_by_user(self, user_id: uuid.UUID, *, for_update: bool = False) -> Profile | None:
        query = select(Profile).where(Profile.user_id == user_id)
        if for_update:
            # Serializes changes to one profile, e.g. two photo uploads at once.
            query = query.with_for_update(of=Profile)
        return self.db.scalar(query)

    def get_for_update(self, profile_id: uuid.UUID) -> Profile | None:
        query = select(Profile).where(Profile.id == profile_id).with_for_update(of=Profile)
        return self.db.scalar(query)

    def review_queue(self, status: str, offset: int, limit: int) -> tuple[list[Profile], int]:
        """Profiles of active accounts in `status`, longest waiting first."""
        condition = (Profile.status == status) & (User.status == UserStatus.ACTIVE)
        base = select(Profile).join(Profile.user).where(condition)
        total = self.db.scalar(
            select(func.count()).select_from(Profile).join(Profile.user).where(condition)
        )
        items = self.db.scalars(
            base.order_by(Profile.submitted_at.asc().nulls_last(), Profile.id)
            .offset(offset)
            .limit(limit)
        ).all()
        return list(items), total or 0


class PhotoRepository(BaseRepository[ProfilePhoto]):
    model = ProfilePhoto


class StatusHistoryRepository(BaseRepository[ProfileStatusHistory]):
    model = ProfileStatusHistory

    def list_for(self, profile_id: uuid.UUID) -> list[ProfileStatusHistory]:
        query = (
            select(ProfileStatusHistory)
            .where(ProfileStatusHistory.profile_id == profile_id)
            .order_by(ProfileStatusHistory.created_at.desc())
        )
        return list(self.db.scalars(query).all())
