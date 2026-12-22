import uuid
from datetime import datetime

from sqlalchemy import ColumnElement, distinct, func, select
from sqlalchemy.orm import Session

from app.modules.discovery.models import ProfileView
from app.modules.discovery.repository import DiscoveryRepository
from app.modules.profiles.models import Profile


class DashboardRepository:
    """Read-only counts that no other module already lists."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def profile_viewers(
        self, profile_id: uuid.UUID, since: datetime, visible: ColumnElement[bool]
    ) -> int:
        """Different members who opened the profile since then, counting only members
        whose own profile the owner may see (`visible` is joined on the viewer)."""
        return (
            self.db.scalar(
                DiscoveryRepository.with_sections(
                    select(func.count(distinct(ProfileView.viewer_user_id)))
                )
                .join(ProfileView, ProfileView.viewer_user_id == Profile.user_id)
                .where(
                    ProfileView.profile_id == profile_id,
                    ProfileView.last_viewed_at >= since,
                    visible,
                )
            )
            or 0
        )
