import uuid
from collections.abc import Sequence
from datetime import date, datetime

from sqlalchemy import ColumnElement, delete, exists, func, select
from sqlalchemy.dialects.postgresql import insert

from app.db.repository import BaseRepository
from app.modules.discovery.repository import DiscoveryRepository
from app.modules.matchmaking.models import (
    FeedbackAction,
    MatchPreferences,
    MatchRecommendation,
    MatchScore,
    RecommendationFeedback,
    RecommendationKind,
)
from app.modules.profiles.models import Profile
from app.modules.users.models import User


def _in_order(profiles: Sequence[Profile], ids: Sequence[uuid.UUID]) -> list[Profile]:
    loaded = {profile.id: profile for profile in profiles}
    return [loaded[profile_id] for profile_id in ids if profile_id in loaded]


class MatchRepository(BaseRepository[MatchRecommendation]):
    model = MatchRecommendation

    # --- Candidates --------------------------------------------------------------------

    def candidates(self, conditions: Sequence[ColumnElement[bool]], limit: int) -> list[Profile]:
        """Profiles passing the mandatory conditions, recently active members first."""
        ids = self.db.scalars(
            DiscoveryRepository.with_sections(select(Profile.id))
            .where(*conditions)
            .order_by(
                User.last_active_at.desc().nulls_last(),
                Profile.approved_at.desc().nulls_last(),
                Profile.id,
            )
            .limit(limit)
        ).all()
        return self.load(ids)

    def load(self, ids: Sequence[uuid.UUID]) -> list[Profile]:
        if not ids:
            return []
        return _in_order(list(self.db.scalars(select(Profile).where(Profile.id.in_(ids)))), ids)

    def must_haves(self, profile_ids: Sequence[uuid.UUID]) -> dict[uuid.UUID, list[str]]:
        if not profile_ids:
            return {}
        rows = self.db.execute(
            select(MatchPreferences.profile_id, MatchPreferences.must_have).where(
                MatchPreferences.profile_id.in_(profile_ids)
            )
        )
        return {profile_id: must_have for profile_id, must_have in rows}

    def preferences(self, profile_id: uuid.UUID) -> MatchPreferences | None:
        return self.db.get(MatchPreferences, profile_id)

    @staticmethod
    def not_dismissed(viewer_id: uuid.UUID) -> ColumnElement[bool]:
        return ~exists(
            select(RecommendationFeedback.id).where(
                RecommendationFeedback.user_id == viewer_id,
                RecommendationFeedback.profile_id == Profile.id,
                RecommendationFeedback.action == FeedbackAction.NOT_INTERESTED,
            )
        )

    # --- Recommendations ---------------------------------------------------------------

    def replace_recommended(self, user_id: uuid.UUID, rows: Sequence[MatchRecommendation]) -> None:
        self.db.execute(
            delete(MatchRecommendation).where(
                MatchRecommendation.user_id == user_id,
                MatchRecommendation.kind == RecommendationKind.RECOMMENDED,
            )
        )
        self.db.add_all(rows)
        self.db.flush()

    def add_all(self, rows: Sequence[MatchRecommendation]) -> None:
        self.db.add_all(rows)
        self.db.flush()

    def listed(
        self,
        user_id: uuid.UUID,
        kind: RecommendationKind,
        conditions: Sequence[ColumnElement[bool]],
        offset: int,
        limit: int,
        batch_date: date | None = None,
    ) -> tuple[list[tuple[Profile, MatchRecommendation]], int]:
        """A member's recommendations that they may still see, in rank order."""
        where = [
            MatchRecommendation.user_id == user_id,
            MatchRecommendation.kind == kind,
            *conditions,
        ]
        if batch_date is not None:
            where.append(MatchRecommendation.batch_date == batch_date)

        def joined(query):
            return DiscoveryRepository.with_sections(query).join(
                MatchRecommendation, MatchRecommendation.profile_id == Profile.id
            )

        total = self.db.scalar(joined(select(func.count(MatchRecommendation.id))).where(*where))
        rows = list(
            self.db.scalars(
                joined(select(MatchRecommendation))
                .where(*where)
                .order_by(MatchRecommendation.rank, MatchRecommendation.id)
                .offset(offset)
                .limit(limit)
            )
        )
        profiles = {p.id: p for p in self.load([row.profile_id for row in rows])}
        return [(profiles[row.profile_id], row) for row in rows], total or 0

    def has_batch(self, user_id: uuid.UUID, kind: RecommendationKind, batch_date: date) -> bool:
        return (
            self.db.scalar(
                select(MatchRecommendation.id)
                .where(
                    MatchRecommendation.user_id == user_id,
                    MatchRecommendation.kind == kind,
                    MatchRecommendation.batch_date == batch_date,
                )
                .limit(1)
            )
            is not None
        )

    def recently_shown(self, user_id: uuid.UUID, since: date) -> set[uuid.UUID]:
        return set(
            self.db.scalars(
                select(MatchRecommendation.profile_id).where(
                    MatchRecommendation.user_id == user_id,
                    MatchRecommendation.kind == RecommendationKind.DAILY,
                    MatchRecommendation.batch_date >= since,
                )
            )
        )

    def lock_member(self, user_id: uuid.UUID) -> None:
        """Serialise rebuilding one member's lists until the transaction ends."""
        key = int.from_bytes(user_id.bytes[:8], "big", signed=True)
        self.db.execute(select(func.pg_advisory_xact_lock(key)))

    # --- Scores and feedback -----------------------------------------------------------

    def save_scores(
        self,
        viewer_id: uuid.UUID,
        scores: Sequence[tuple[uuid.UUID, int | None, list[dict]]],
        now: datetime,
    ) -> None:
        if not scores:
            return
        statement = insert(MatchScore).values(
            [
                {
                    "id": uuid.uuid4(),
                    "viewer_user_id": viewer_id,
                    "profile_id": profile_id,
                    "score": score,
                    "factors": factors,
                    "computed_at": now,
                }
                for profile_id, score, factors in scores
            ]
        )
        self.db.execute(
            statement.on_conflict_do_update(
                constraint="uq_match_scores_pair",
                set_={
                    "score": statement.excluded.score,
                    "factors": statement.excluded.factors,
                    "computed_at": statement.excluded.computed_at,
                },
            )
        )

    def feedback(self, user_id: uuid.UUID, profile_id: uuid.UUID) -> RecommendationFeedback | None:
        return self.db.scalar(
            select(RecommendationFeedback).where(
                RecommendationFeedback.user_id == user_id,
                RecommendationFeedback.profile_id == profile_id,
            )
        )

    def set_feedback(self, user_id: uuid.UUID, profile_id: uuid.UUID, action: str) -> None:
        statement = insert(RecommendationFeedback).values(
            id=uuid.uuid4(), user_id=user_id, profile_id=profile_id, action=action
        )
        self.db.execute(
            statement.on_conflict_do_update(
                constraint="uq_recommendation_feedback_pair",
                set_={"action": statement.excluded.action, "updated_at": func.now()},
            )
        )

    def clear_feedback(self, user_id: uuid.UUID, profile_id: uuid.UUID) -> None:
        self.db.execute(
            delete(RecommendationFeedback).where(
                RecommendationFeedback.user_id == user_id,
                RecommendationFeedback.profile_id == profile_id,
            )
        )
