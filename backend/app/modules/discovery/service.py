import re
import uuid
from datetime import date, datetime, timedelta

from sqlalchemy import ColumnElement, and_, func
from sqlalchemy.orm import Session

from app.core import events
from app.core.config import get_settings
from app.core.events import Event, EventName
from app.core.exceptions import ConflictException, NotFoundException, ValidationException
from app.db.base import utc_now
from app.modules.billing import entitlements
from app.modules.discovery.models import SavedSearch, SearchHistory
from app.modules.discovery.repository import (
    DiscoveryRepository,
    ProfileViewRepository,
    SavedSearchRepository,
    SearchHistoryRepository,
)
from app.modules.discovery.schemas import (
    ProfileCard,
    PublicPhotoRead,
    PublicProfileRead,
    SavedSearchWrite,
    SearchFilters,
    SortOrder,
)
from app.modules.profiles import media
from app.modules.profiles.media import PhotoVariant
from app.modules.profiles.models import (
    EducationDetails,
    LifestyleDetails,
    PrivacySettings,
    ProfessionalDetails,
    Profile,
    ProfilePhoto,
)
from app.modules.profiles.repository import ProfileRepository
from app.modules.profiles.service import age_on, public_profile_id
from app.modules.profiles.visibility import (
    audience_condition,
    can_view_income,
    can_view_photo,
    can_view_profile,
    discoverable_condition,
    photo_listed_condition,
    prime_relations,
    shown_last_active,
    shows_activity,
)
from app.modules.users.models import User


def years_before(day: date, years: int) -> date:
    """The same calendar day `years` earlier; 29 February becomes 28 February."""
    try:
        return day.replace(year=day.year - years)
    except ValueError:
        return day.replace(year=day.year - years, day=28)


def _like(value: str) -> str:
    return "%" + re.sub(r"([\\%_])", r"\\\1", value) + "%"


def _same_text(column, value: str) -> ColumnElement[bool]:
    return func.lower(column) == value.lower()


ORDERS = {
    SortOrder.NEWEST: (Profile.approved_at.desc().nulls_last(),),
    # Members who hide their activity sort as if never active.
    SortOrder.RECENTLY_ACTIVE: (shown_last_active().desc().nulls_last(),),
    # A later date of birth is a younger member.
    SortOrder.AGE_ASCENDING: (User.date_of_birth.desc().nulls_last(),),
    SortOrder.AGE_DESCENDING: (User.date_of_birth.asc().nulls_last(),),
}


class DiscoveryService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.profiles = DiscoveryRepository(db)

    # --- Searching ---------------------------------------------------------------------

    def search(
        self,
        viewer: User,
        filters: SearchFilters,
        sort: SortOrder,
        page: int,
        page_size: int,
        *,
        remember: bool = False,
    ) -> tuple[list[Profile], int]:
        entitlements.require_search_filters(self.db, viewer.id, filters)
        if remember and not filters.is_empty():
            self._remember(viewer, filters)
        conditions = [*self.base_conditions(viewer), *self.filter_conditions(viewer, filters)]
        order = ORDERS[sort]
        if sort == SortOrder.NEWEST:
            # Members whose plan includes a visibility boost come first.
            order = (entitlements.boosted(Profile.user_id).desc(), *order)
        return self._page(conditions, order, page, page_size)

    def new_profiles(self, viewer: User, page: int, page_size: int) -> tuple[list[Profile], int]:
        days = get_settings().discovery_new_profile_days
        conditions = [
            *self.base_conditions(viewer),
            Profile.approved_at >= utc_now() - timedelta(days=days),
        ]
        return self._page(conditions, ORDERS[SortOrder.NEWEST], page, page_size)

    def nearby(
        self, viewer: User, page: int, page_size: int
    ) -> tuple[list[Profile], int, dict | None]:
        """Members in the viewer's state, own city first. Uses the stated places only."""
        own = ProfileRepository(self.db).get_by_user(viewer.id)
        if own is None or not own.state or not own.country:
            return [], 0, None
        conditions = [
            *self.base_conditions(viewer),
            _same_text(Profile.country, own.country),
            _same_text(Profile.state, own.state),
        ]
        same_city = _same_text(Profile.city, own.city) if own.city else None
        order = ((same_city.desc(),) if same_city is not None else ()) + ORDERS[SortOrder.NEWEST]
        items, total = self._page(conditions, order, page, page_size)
        return items, total, {"city": own.city, "state": own.state, "country": own.country}

    def _page(self, conditions, order, page: int, page_size: int):
        size = self.page_size(page_size)
        return self.profiles.search(conditions, order, (page - 1) * size, size)

    def prepare_cards(self, viewer: User, profiles: list[Profile]) -> None:
        """Look up how the viewer stands with a page of profiles before making cards."""
        prime_relations(self.db, viewer.id, [profile.user_id for profile in profiles])

    @staticmethod
    def page_size(requested: int) -> int:
        return min(requested, get_settings().discovery_max_page_size)

    def base_conditions(self, viewer: User) -> list[ColumnElement[bool]]:
        conditions = [discoverable_condition(viewer)]
        if get_settings().discovery_opposite_gender_only and viewer.gender:
            conditions.append(User.gender != viewer.gender)
        return conditions

    def filter_conditions(self, viewer: User, filters: SearchFilters) -> list[ColumnElement[bool]]:
        today = date.today()
        conditions: list[ColumnElement[bool]] = []
        if filters.profile_id:
            conditions.append(self._profile_code(filters.profile_id))
        if filters.age_min is not None:
            conditions.append(User.date_of_birth <= years_before(today, filters.age_min))
        if filters.age_max is not None:
            conditions.append(User.date_of_birth > years_before(today, filters.age_max + 1))
        if filters.height_min_cm is not None:
            conditions.append(Profile.height_cm >= filters.height_min_cm)
        if filters.height_max_cm is not None:
            conditions.append(Profile.height_cm <= filters.height_max_cm)
        if filters.marital_statuses:
            conditions.append(Profile.marital_status.in_(filters.marital_statuses))
        if filters.religions:
            wanted = [value.lower() for value in filters.religions]
            conditions.append(func.lower(Profile.religion).in_(wanted))
        if filters.mother_tongues:
            wanted = [value.lower() for value in filters.mother_tongues]
            conditions.append(func.lower(Profile.mother_tongue).in_(wanted))
        for column, value in (
            (Profile.country, filters.country),
            (Profile.state, filters.state),
            (Profile.city, filters.city),
        ):
            if value:
                conditions.append(_same_text(column, value))
        if filters.education:
            conditions.append(EducationDetails.degree.ilike(_like(filters.education)))
        if filters.occupation:
            conditions.append(ProfessionalDetails.occupation.ilike(_like(filters.occupation)))
        if filters.diets:
            conditions.append(LifestyleDetails.diet.in_(filters.diets))
        if filters.smoking:
            conditions.append(LifestyleDetails.smoking.in_(filters.smoking))
        if filters.drinking:
            conditions.append(LifestyleDetails.drinking.in_(filters.drinking))
        if filters.income_ranges:
            # Searching by a hidden income would reveal it, so only incomes shown to the
            # viewer match.
            conditions.append(
                and_(
                    ProfessionalDetails.income_range.in_(filters.income_ranges),
                    audience_condition(PrivacySettings.income_visibility, viewer),
                )
            )
        if filters.with_photo:
            conditions.append(self.profiles.has_listed_photo(photo_listed_condition(viewer)))
        return conditions

    def _profile_code(self, code: str) -> ColumnElement[bool]:
        prefix = get_settings().profile_id_prefix.upper()
        letters, digits = re.fullmatch(r"([A-Z]*)(\d+)", code).groups()
        if letters and letters != prefix:
            return self.profiles.nothing()
        return Profile.profile_number == int(digits)

    def _remember(self, viewer: User, filters: SearchFilters) -> None:
        history = SearchHistoryRepository(self.db)
        saved = filters.model_dump(mode="json", exclude_defaults=True)
        latest = history.list_for(viewer.id, 1)
        now = utc_now()
        if latest and now <= latest[0].created_at:
            # Clocks can repeat a reading; keep the newest search strictly last.
            now = latest[0].created_at + timedelta(microseconds=1)
        if latest and latest[0].filters == saved:
            latest[0].created_at = now
        else:
            history.add(SearchHistory(user_id=viewer.id, filters=saved, created_at=now))
        self.db.flush()
        history.keep_latest(viewer.id, get_settings().search_history_max)
        self.db.commit()

    def history(self, viewer: User) -> list[SearchHistory]:
        return SearchHistoryRepository(self.db).list_for(
            viewer.id, get_settings().search_history_max
        )

    def clear_history(self, viewer: User) -> None:
        SearchHistoryRepository(self.db).clear(viewer.id)
        self.db.commit()

    # --- One profile -------------------------------------------------------------------

    def get_visible(self, viewer: User, profile_id: uuid.UUID) -> Profile:
        """A profile the viewer may see. Others look exactly like missing ones."""
        profile = ProfileRepository(self.db).get(profile_id)
        if profile is None or not can_view_profile(viewer, profile):
            raise NotFoundException("Profile not found")
        return profile

    def record_view(self, viewer: User, profile_id: uuid.UUID) -> None:
        profile = self.get_visible(viewer, profile_id)
        if profile.user_id != viewer.id:
            ProfileViewRepository(self.db).record(viewer.id, profile.id, utc_now())
            self.db.commit()
            events.publish(
                Event(
                    EventName.PROFILE_VIEWED,
                    viewer.id,
                    profile.user_id,
                    {"profile_id": profile.id},
                )
            )

    # --- Saved searches ----------------------------------------------------------------

    def saved_searches(self, viewer: User) -> list[SavedSearch]:
        return SavedSearchRepository(self.db).list_for(viewer.id)

    def save_search(self, viewer: User, data: SavedSearchWrite) -> SavedSearch:
        repository = SavedSearchRepository(self.db)
        limit = get_settings().saved_searches_max
        if repository.count_for(viewer.id) >= limit:
            raise ValidationException(f"You can keep up to {limit} saved searches")
        entitlements.require_search_filters(self.db, viewer.id, data.filters)
        self._check_name(viewer, data.name, None)
        saved = repository.add(
            SavedSearch(
                user_id=viewer.id,
                name=data.name,
                filters=data.filters.model_dump(mode="json", exclude_defaults=True),
            )
        )
        self.db.commit()
        return saved

    def update_search(
        self, viewer: User, search_id: uuid.UUID, data: SavedSearchWrite
    ) -> SavedSearch:
        saved = self._owned(viewer, search_id)
        entitlements.require_search_filters(self.db, viewer.id, data.filters)
        self._check_name(viewer, data.name, saved.id)
        saved.name = data.name
        saved.filters = data.filters.model_dump(mode="json", exclude_defaults=True)
        self.db.commit()
        return saved

    def delete_search(self, viewer: User, search_id: uuid.UUID) -> None:
        SavedSearchRepository(self.db).delete(self._owned(viewer, search_id))
        self.db.commit()

    def _owned(self, viewer: User, search_id: uuid.UUID) -> SavedSearch:
        saved = SavedSearchRepository(self.db).get_owned(viewer.id, search_id)
        if saved is None:
            raise NotFoundException("Saved search not found")
        return saved

    def _check_name(self, viewer: User, name: str, except_id: uuid.UUID | None) -> None:
        if SavedSearchRepository(self.db).name_taken(viewer.id, name, except_id):
            raise ConflictException("You already have a saved search with this name")

    # --- Reading -----------------------------------------------------------------------

    @staticmethod
    def _active_recently(profile: Profile, now: datetime) -> bool:
        if not shows_activity(profile):
            return False
        last_active = profile.user.last_active_at
        days = get_settings().discovery_active_days
        return last_active is not None and now - last_active <= timedelta(days=days)

    @staticmethod
    def _listed_photos(viewer: User, profile: Profile) -> list[ProfilePhoto]:
        photos = [photo for photo in profile.photos if can_view_photo(viewer, profile, photo)]
        return sorted(photos, key=lambda photo: (not photo.is_primary, photo.position))

    def to_card(self, viewer: User, profile: Profile) -> ProfileCard:
        now = utc_now()
        photos = self._listed_photos(viewer, profile)
        new_since = now - timedelta(days=get_settings().discovery_new_profile_days)
        return ProfileCard(
            id=profile.id,
            profile_id=public_profile_id(profile),
            full_name=profile.full_name,
            age=age_on(date.today(), profile.user.date_of_birth),
            gender=profile.user.gender,
            height_cm=profile.height_cm,
            marital_status=profile.marital_status,
            religion=profile.religion,
            mother_tongue=profile.mother_tongue,
            city=profile.city,
            state=profile.state,
            country=profile.country,
            education=profile.education.degree if profile.education else None,
            occupation=profile.profession.occupation if profile.profession else None,
            photo_url=(
                media.signed_path(photos[0].id, PhotoVariant.THUMBNAIL, viewer.id)
                if photos
                else None
            ),
            active_recently=self._active_recently(profile, now),
            id_verified=profile.user.id_verified_at is not None,
            is_new=profile.approved_at is not None and profile.approved_at >= new_since,
        )

    def to_public(self, viewer: User, profile: Profile) -> PublicProfileRead:
        education, profession = profile.education, profile.profession
        family, lifestyle = profile.family, profile.lifestyle
        shows_income = can_view_income(viewer, profile)
        return PublicProfileRead(
            id=profile.id,
            profile_id=public_profile_id(profile),
            full_name=profile.full_name,
            age=age_on(date.today(), profile.user.date_of_birth),
            gender=profile.user.gender,
            profile_created_by=profile.user.profile_created_by,
            marital_status=profile.marital_status,
            height_cm=profile.height_cm,
            mother_tongue=profile.mother_tongue,
            religion=profile.religion,
            community=profile.community,
            country=profile.country,
            state=profile.state,
            city=profile.city,
            about_me=profile.about_me,
            degree=education.degree if education else None,
            institution=education.institution if education else None,
            occupation=profession.occupation if profession else None,
            company=profession.company if profession else None,
            income_range=profession.income_range if profession and shows_income else None,
            father_occupation=family.father_occupation if family else None,
            mother_occupation=family.mother_occupation if family else None,
            brothers=family.brothers if family else None,
            sisters=family.sisters if family else None,
            family_type=family.family_type if family else None,
            family_values=family.family_values if family else None,
            diet=lifestyle.diet if lifestyle else None,
            smoking=lifestyle.smoking if lifestyle else None,
            drinking=lifestyle.drinking if lifestyle else None,
            hobbies=list(lifestyle.hobbies) if lifestyle else [],
            photos=[
                PublicPhotoRead(
                    id=photo.id,
                    is_primary=photo.is_primary,
                    url=media.signed_path(photo.id, PhotoVariant.FULL, viewer.id),
                    thumbnail_url=media.signed_path(photo.id, PhotoVariant.THUMBNAIL, viewer.id),
                )
                for photo in self._listed_photos(viewer, profile)
            ],
            active_recently=self._active_recently(profile, utc_now()),
            id_verified=profile.user.id_verified_at is not None,
        )
