import uuid
from dataclasses import asdict
from datetime import UTC, date, datetime, timedelta

from redis import Redis
from sqlalchemy import ColumnElement, func, or_
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import NotFoundException
from app.db.base import utc_now
from app.modules.discovery.service import DiscoveryService, years_before
from app.modules.matchmaking import cache
from app.modules.matchmaking.models import (
    FeedbackAction,
    MatchPreferences,
    MatchRecommendation,
    RecommendationKind,
)
from app.modules.matchmaking.repository import MatchRepository
from app.modules.matchmaking.schemas import (
    FactorRead,
    FeedbackChoice,
    MatchCard,
    MatchScoreRead,
)
from app.modules.matchmaking.scoring import (
    FACTOR_LABELS,
    Compatibility,
    Factor,
    MustHave,
    Person,
    Ranker,
    RuleBasedRanker,
    Wants,
    passes_must_haves,
    stated,
)
from app.modules.platform import service as platform
from app.modules.profiles.models import LifestyleDetails, Profile
from app.modules.profiles.service import ProfileService, age_on
from app.modules.users.models import User


def ranker_from(settings: Settings) -> Ranker:
    return RuleBasedRanker(
        {
            Factor.AGE: settings.match_weight_age,
            Factor.BASICS: settings.match_weight_basics,
            Factor.LOCATION: settings.match_weight_location,
            Factor.EDUCATION: settings.match_weight_education,
            Factor.PROFESSION: settings.match_weight_profession,
            Factor.LIFESTYLE: settings.match_weight_lifestyle,
            Factor.HOBBIES: settings.match_weight_hobbies,
            Factor.MUTUAL: settings.match_weight_mutual,
        },
        settings.match_age_tolerance_years,
    )


def match_day(now: datetime, settings: Settings) -> date:
    """The day daily matches belong to, in the platform's time zone."""
    offset = timedelta(minutes=settings.match_day_utc_offset_minutes)
    return (now.astimezone(UTC) + offset).date()


def person_from(profile: Profile, must_have: list[str], today: date) -> Person:
    education, profession, lifestyle = profile.education, profile.profession, profile.lifestyle
    p = profile.preferences
    wants = (
        Wants(
            age_min=p.age_min,
            age_max=p.age_max,
            height_min_cm=p.height_min_cm,
            height_max_cm=p.height_max_cm,
            marital_statuses=tuple(p.marital_statuses),
            religions=tuple(p.religions),
            mother_tongues=tuple(p.mother_tongues),
            locations=tuple(p.locations),
            diets=tuple(p.diets),
            educations=tuple(p.educations),
            occupations=tuple(p.occupations),
            smoking=tuple(p.smoking),
            drinking=tuple(p.drinking),
            must_have=frozenset(must_have),
        )
        if p is not None
        else Wants()
    )
    return Person(
        age=age_on(today, profile.user.date_of_birth),
        height_cm=profile.height_cm,
        marital_status=profile.marital_status,
        religion=profile.religion,
        mother_tongue=profile.mother_tongue,
        city=profile.city,
        state=profile.state,
        country=profile.country,
        education=education.degree if education else None,
        occupation=profession.occupation if profession else None,
        diet=lifestyle.diet if lifestyle else None,
        smoking=lifestyle.smoking if lifestyle else None,
        drinking=lifestyle.drinking if lifestyle else None,
        hobbies=tuple(lifestyle.hobbies) if lifestyle else (),
        wants=wants,
    )


def _factors_json(compatibility: Compatibility) -> list[dict]:
    return [
        {**asdict(factor), "factor": str(factor.factor), "outcome": str(factor.outcome)}
        for factor in compatibility.factors
    ]


class MatchService:
    def __init__(self, db: Session, redis: Redis) -> None:
        self.db = db
        self.redis = redis
        # Staff may change the weights and counts in the admin portal.
        self.settings = platform.with_overrides(db)
        self.matches = MatchRepository(db)
        self.discovery = DiscoveryService(db)
        self.ranker = ranker_from(self.settings)

    # --- Settings ----------------------------------------------------------------------

    def must_have(self, viewer: User) -> list[str]:
        own = ProfileService(self.db).get_own(viewer)
        return self._must_have_of(own.id)

    def _must_have_of(self, profile_id: uuid.UUID, known: dict | None = None) -> list[str]:
        if known is not None:
            found = known.get(profile_id)
        else:
            saved = self.matches.preferences(profile_id)
            found = saved.must_have if saved else None
        return list(found) if found is not None else self.settings.match_default_must_have

    def set_must_have(self, viewer: User, must_have: list[MustHave]) -> list[str]:
        own = ProfileService(self.db).get_own(viewer)
        saved = self.matches.preferences(own.id)
        values = [str(item) for item in must_have]
        if saved is None:
            self.db.add(MatchPreferences(profile_id=own.id, must_have=values))
        else:
            saved.must_have = values
        self.db.commit()
        return values

    # --- Lists -------------------------------------------------------------------------

    def recommended(
        self, viewer: User, page: int, page_size: int, only_new: bool
    ) -> tuple[list[tuple[Profile, MatchRecommendation]], int]:
        self._ensure_fresh(viewer)
        conditions = self._still_visible(viewer)
        if only_new:
            days = self.settings.discovery_new_profile_days
            conditions.append(Profile.approved_at >= utc_now() - timedelta(days=days))
        size = DiscoveryService.page_size(page_size)
        return self.matches.listed(
            viewer.id, RecommendationKind.RECOMMENDED, conditions, (page - 1) * size, size
        )

    def daily(self, viewer: User) -> tuple[list[tuple[Profile, MatchRecommendation]], date]:
        today = match_day(utc_now(), self.settings)
        if not self.matches.has_batch(viewer.id, RecommendationKind.DAILY, today):
            self._choose_daily(viewer, today)
        items, _ = self.matches.listed(
            viewer.id,
            RecommendationKind.DAILY,
            self._still_visible(viewer),
            0,
            self.settings.match_daily_count,
            batch_date=today,
        )
        return items, today

    def _still_visible(self, viewer: User) -> list[ColumnElement[bool]]:
        """Checked on every read, so hidden or blocked profiles drop out at once."""
        return [*self.discovery.base_conditions(viewer), self.matches.not_dismissed(viewer.id)]

    def _ensure_fresh(self, viewer: User) -> None:
        own = ProfileService(self.db).get_own(viewer)
        if not cache.is_fresh(self.redis, own.id):
            self.refresh(viewer)

    def refresh(self, viewer: User) -> int:
        """Rebuild the member's ranked list. Returns how many profiles it holds."""
        own = ProfileService(self.db).get_own(viewer)
        self.matches.lock_member(viewer.id)
        today = date.today()
        me = person_from(own, self._must_have_of(own.id), today)
        conditions = [
            *self._still_visible(viewer),
            *self._must_have_conditions(me.wants, today),
        ]
        pool = self.matches.candidates(conditions, self.settings.match_candidate_pool)
        their_must_haves = self.matches.must_haves([profile.id for profile in pool])

        scored: list[tuple[Profile, Compatibility]] = []
        for profile in pool:
            them = person_from(profile, self._must_have_of(profile.id, their_must_haves), today)
            if not passes_must_haves(them, me.wants):
                continue
            if self.settings.match_respect_their_must_have and not passes_must_haves(
                me, them.wants
            ):
                continue
            scored.append((profile, self.ranker.score(me, them)))
        # Highest score first; then the most recently approved; the ID settles ties.
        scored.sort(
            key=lambda item: (
                -(item[1].score if item[1].score is not None else -1),
                -(item[0].approved_at.timestamp() if item[0].approved_at else 0),
                str(item[0].id),
            )
        )
        top = scored[: self.settings.match_recommendation_count]

        batch = match_day(utc_now(), self.settings)
        self.matches.replace_recommended(
            viewer.id,
            [
                MatchRecommendation(
                    user_id=viewer.id,
                    profile_id=profile.id,
                    kind=RecommendationKind.RECOMMENDED,
                    batch_date=batch,
                    rank=rank,
                    score=compatibility.score,
                    highlights=compatibility.highlights(),
                )
                for rank, (profile, compatibility) in enumerate(top, start=1)
            ],
        )
        self.matches.save_scores(
            viewer.id,
            [(p.id, c.score, _factors_json(c)) for p, c in top],
            utc_now(),
        )
        self.db.commit()
        cache.mark_fresh(self.redis, own.id, self.settings.match_refresh_minutes * 60)
        return len(top)

    def _choose_daily(self, viewer: User, today: date) -> None:
        self._ensure_fresh(viewer)
        self.matches.lock_member(viewer.id)
        # Another request may have chosen them while this one waited for the lock.
        if self.matches.has_batch(viewer.id, RecommendationKind.DAILY, today):
            self.db.commit()
            return
        ranked, _ = self.matches.listed(
            viewer.id,
            RecommendationKind.RECOMMENDED,
            self._still_visible(viewer),
            0,
            self.settings.match_recommendation_count,
        )
        since = today - timedelta(days=self.settings.match_daily_repeat_days)
        shown = self.matches.recently_shown(viewer.id, since)
        # Profiles not shown recently come first; repeats fill any gap.
        fresh = [item for item in ranked if item[0].id not in shown]
        repeats = [item for item in ranked if item[0].id in shown]
        chosen = (fresh + repeats)[: self.settings.match_daily_count]
        self.matches.add_all(
            [
                MatchRecommendation(
                    user_id=viewer.id,
                    profile_id=profile.id,
                    kind=RecommendationKind.DAILY,
                    batch_date=today,
                    rank=rank,
                    score=row.score,
                    highlights=row.highlights,
                )
                for rank, (profile, row) in enumerate(chosen, start=1)
            ]
        )
        self.db.commit()

    @staticmethod
    def _must_have_conditions(wants: Wants, today: date) -> list[ColumnElement[bool]]:
        """The member's must-haves as SQL, so the candidate pool only holds possible
        matches. The same rules are checked again in Python on every candidate."""

        def lower_in(column, values):
            return func.lower(column).in_([" ".join(v.split()).casefold() for v in values])

        conditions: list[ColumnElement[bool]] = []
        must = {item for item in wants.must_have if stated(wants, item)}
        if MustHave.AGE in must:
            if wants.age_min is not None:
                conditions.append(User.date_of_birth <= years_before(today, wants.age_min))
            if wants.age_max is not None:
                conditions.append(User.date_of_birth > years_before(today, wants.age_max + 1))
        if MustHave.HEIGHT in must:
            if wants.height_min_cm is not None:
                conditions.append(Profile.height_cm >= wants.height_min_cm)
            if wants.height_max_cm is not None:
                conditions.append(Profile.height_cm <= wants.height_max_cm)
        if MustHave.MARITAL_STATUS in must:
            conditions.append(Profile.marital_status.in_(wants.marital_statuses))
        if MustHave.RELIGION in must:
            conditions.append(lower_in(Profile.religion, wants.religions))
        if MustHave.MOTHER_TONGUE in must:
            conditions.append(lower_in(Profile.mother_tongue, wants.mother_tongues))
        if MustHave.DIET in must:
            conditions.append(LifestyleDetails.diet.in_(wants.diets))
        if MustHave.LOCATION in must:
            conditions.append(
                or_(
                    lower_in(Profile.city, wants.locations),
                    lower_in(Profile.state, wants.locations),
                    lower_in(Profile.country, wants.locations),
                )
            )
        return conditions

    # --- One profile -------------------------------------------------------------------

    def score(self, viewer: User, profile_id: uuid.UUID) -> MatchScoreRead:
        profile = self.discovery.get_visible(viewer, profile_id)
        if profile.user_id == viewer.id:
            raise NotFoundException("Profile not found")
        own = ProfileService(self.db).get_own(viewer)
        today = date.today()
        me = person_from(own, self._must_have_of(own.id), today)
        them = person_from(profile, self._must_have_of(profile.id), today)
        compatibility = self.ranker.score(me, them)
        self.matches.save_scores(
            viewer.id, [(profile.id, compatibility.score, _factors_json(compatibility))], utc_now()
        )
        feedback = self.matches.feedback(viewer.id, profile.id)
        self.db.commit()
        return MatchScoreRead(
            profile_id=profile.id,
            score=compatibility.score,
            meets_your_must_haves=passes_must_haves(them, me.wants),
            factors=[
                FactorRead(
                    factor=factor.factor,
                    label=FACTOR_LABELS[factor.factor],
                    weight=factor.weight,
                    outcome=factor.outcome,
                    reason=factor.reason,
                )
                for factor in compatibility.factors
                if factor.weight > 0
            ],
            feedback=FeedbackAction(feedback.action) if feedback else None,
        )

    def give_feedback(self, viewer: User, profile_id: uuid.UUID, choice: FeedbackChoice) -> None:
        profile = self.discovery.get_visible(viewer, profile_id)
        if profile.user_id == viewer.id:
            raise NotFoundException("Profile not found")
        if choice == FeedbackChoice.CLEAR:
            self.matches.clear_feedback(viewer.id, profile.id)
        else:
            self.matches.set_feedback(viewer.id, profile.id, str(choice))
        self.db.commit()

    def to_card(self, viewer: User, profile: Profile, row: MatchRecommendation) -> MatchCard:
        card = self.discovery.to_card(viewer, profile)
        return MatchCard(**card.model_dump(), score=row.score, highlights=row.highlights)
