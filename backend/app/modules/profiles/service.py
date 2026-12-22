import uuid
from collections.abc import Callable
from datetime import date

from redis import Redis
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ConflictException, NotFoundException, ValidationException
from app.core.rate_limit import enforce_rate_limit
from app.core.storage import MediaStorage, delete_quietly
from app.db.base import utc_now
from app.modules.moderation import audit
from app.modules.moderation.audit import AuditAction
from app.modules.profiles import media
from app.modules.profiles.images import process_photo
from app.modules.profiles.media import PhotoVariant
from app.modules.profiles.models import (
    EducationDetails,
    FamilyDetails,
    LifestyleDetails,
    PartnerPreferences,
    PhotoStatus,
    PrivacySettings,
    ProfessionalDetails,
    Profile,
    ProfilePhoto,
    ProfileStatus,
    ProfileStatusHistory,
)
from app.modules.profiles.repository import (
    PhotoRepository,
    ProfileRepository,
    StatusHistoryRepository,
)
from app.modules.profiles.schemas import (
    PhotoRead,
    PreferencesUpdate,
    PrivacyUpdate,
    ProfileRead,
    ProfileUpdate,
    ReviewProfileRead,
    ReviewQueueItem,
    StatusChangeRead,
)
from app.modules.profiles.visibility import can_view_photo
from app.modules.users.models import User

# What a profile needs before it can be submitted, with a label for the app.
REQUIRED_FOR_SUBMISSION: dict[str, Callable[[Profile], object]] = {
    "full_name": lambda p: p.full_name,
    "marital_status": lambda p: p.marital_status,
    "height_cm": lambda p: p.height_cm,
    "mother_tongue": lambda p: p.mother_tongue,
    "country": lambda p: p.country,
    "state": lambda p: p.state,
    "city": lambda p: p.city,
    "education.degree": lambda p: p.education.degree,
    "profession.occupation": lambda p: p.profession.occupation,
    "about_me": lambda p: p.about_me,
}

# Completion: each section's weight, earned in proportion to its filled fields.
COMPLETION_SECTIONS: list[tuple[int, Callable[[Profile], list[object]]]] = [
    (20, lambda p: [p.full_name, p.marital_status, p.height_cm, p.mother_tongue]),
    (10, lambda p: [p.country, p.state, p.city]),
    (10, lambda p: [p.education.degree, p.education.institution]),
    (10, lambda p: [p.profession.occupation, p.profession.income_range]),
    (10, lambda p: [p.family.family_type, p.family.family_values]),
    (10, lambda p: [p.lifestyle.diet, p.lifestyle.smoking, p.lifestyle.drinking]),
    (10, lambda p: [p.about_me]),
    (10, lambda p: [p.photos or None]),
    (10, lambda p: [p.preferences.age_min, p.preferences.age_max]),
]


# Lists are cleared to empty, never to null.
LIST_FIELDS = frozenset(
    {
        "hobbies",
        "marital_statuses",
        "religions",
        "mother_tongues",
        "locations",
        "diets",
        "educations",
        "occupations",
        "smoking",
        "drinking",
    }
)


def age_on(today: date, born: date | None) -> int | None:
    if born is None:
        return None
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def completion(profile: Profile) -> int:
    earned = 0.0
    for weight, fields in COMPLETION_SECTIONS:
        values = fields(profile)
        earned += weight * sum(value is not None for value in values) / len(values)
    return round(earned)


def missing_for_submission(profile: Profile) -> list[str]:
    return [name for name, value in REQUIRED_FOR_SUBMISSION.items() if value(profile) is None]


def public_profile_id(profile: Profile) -> str:
    return f"{get_settings().profile_id_prefix}{profile.profile_number}"


# Preference ranges: (lower field, upper field, what the range measures).
RANGES = (("age_min", "age_max", "age"), ("height_min_cm", "height_max_cm", "height"))


class ProfileService:
    """Members manage only their own profile: it is found from the signed-in user,
    never from an ID the client sends."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.profiles = ProfileRepository(db)

    # --- Own profile ------------------------------------------------------------------

    def get_own(self, user: User, *, for_update: bool = False) -> Profile:
        profile = self.profiles.get_by_user(user.id, for_update=for_update)
        if profile is not None:
            return profile
        try:
            self.profiles.add(
                Profile(
                    user_id=user.id,
                    education=EducationDetails(),
                    profession=ProfessionalDetails(),
                    family=FamilyDetails(),
                    lifestyle=LifestyleDetails(),
                    preferences=PartnerPreferences(),
                    privacy=PrivacySettings(),
                )
            )
            self.db.commit()
        except IntegrityError:  # Created by a parallel request.
            self.db.rollback()
        return self.profiles.get_by_user(user.id, for_update=for_update)

    def update(self, user: User, changes: ProfileUpdate) -> Profile:
        profile = self.get_own(user, for_update=True)
        values = changes.model_dump(exclude_unset=True)
        sections = {"education", "profession", "family", "lifestyle"}
        for field, value in values.items():
            if field in sections:
                section = getattr(profile, field)
                for name, item in (value or {}).items():
                    setattr(section, name, [] if item is None and name in LIST_FIELDS else item)
            else:
                setattr(profile, field, value)
        if values:
            self._content_changed(profile, user)
        self.db.commit()
        return profile

    def update_preferences(self, user: User, changes: PreferencesUpdate) -> Profile:
        profile = self.get_own(user, for_update=True)
        preferences = profile.preferences
        for name, value in changes.model_dump(exclude_unset=True).items():
            setattr(preferences, name, [] if value is None and name in LIST_FIELDS else value)
        for low, high, what in RANGES:
            lower, upper = getattr(preferences, low), getattr(preferences, high)
            if lower is not None and upper is not None and lower > upper:
                self.db.rollback()
                message = f"The highest {what} cannot be below the lowest {what}"
                # Reported against the upper field, in the same shape as
                # request validation errors, so a form can show it in place.
                raise ValidationException(
                    message, details=[{"loc": ["body", high], "msg": message}]
                )
        self.db.commit()
        return profile

    def update_privacy(self, user: User, changes: PrivacyUpdate) -> Profile:
        profile = self.get_own(user, for_update=True)
        for name, value in changes.model_dump(exclude_unset=True).items():
            if value is None:
                self.db.rollback()
                raise ValidationException(f"{name} cannot be empty")
            setattr(profile.privacy, name, value)
        self.db.commit()
        return profile

    def submit(self, user: User) -> Profile:
        profile = self.get_own(user, for_update=True)
        if profile.status == ProfileStatus.PENDING_APPROVAL:
            raise ConflictException("Your profile is already waiting for approval")
        if profile.status == ProfileStatus.APPROVED:
            raise ConflictException("Your profile is already approved")
        missing = missing_for_submission(profile)
        if missing:
            raise ValidationException(
                "Complete your profile before submitting it", details={"missing": missing}
            )
        profile.submitted_at = utc_now()
        profile.rejection_reason = None
        if get_settings().profile_approval_mode == "automatic":
            self._approve(profile, actor=None, reason="Approved automatically")
        else:
            self._set_status(profile, ProfileStatus.PENDING_APPROVAL, actor=user)
        self.db.commit()
        return profile

    # --- Photos ---------------------------------------------------------------------

    def add_photo(self, user: User, data: bytes, redis: Redis, storage: MediaStorage) -> Profile:
        settings = get_settings()
        enforce_rate_limit(
            redis,
            f"photo-upload:{user.id}",
            limit=settings.photo_uploads_per_hour,
            window_seconds=3600,
        )
        processed = process_photo(data)  # Before taking the lock: it is slow.
        profile = self.get_own(user, for_update=True)
        if len(profile.photos) >= settings.photo_max_count:
            raise ValidationException(f"You can add up to {settings.photo_max_count} photos")

        automatic = settings.profile_approval_mode == "automatic"
        photo = ProfilePhoto(
            profile_id=profile.id,
            position=max((p.position for p in profile.photos), default=-1) + 1,
            is_primary=not profile.photos,
            status=PhotoStatus.APPROVED if automatic else PhotoStatus.PENDING,
            width=processed.width,
            height=processed.height,
        )
        PhotoRepository(self.db).add(photo)
        keys = media.all_storage_keys(photo)
        try:
            storage.save(media.storage_key(photo, PhotoVariant.FULL), processed.full)
            storage.save(media.storage_key(photo, PhotoVariant.THUMBNAIL), processed.thumbnail)
            self._content_changed(profile, user)
            self.db.commit()
        except Exception:
            self.db.rollback()
            delete_quietly(storage, keys)
            raise
        self.db.refresh(profile)
        return profile

    def delete_photo(self, user: User, photo_id: uuid.UUID, storage: MediaStorage) -> Profile:
        profile = self.get_own(user, for_update=True)
        photo = self._own_photo(profile, photo_id)
        keys = media.all_storage_keys(photo)
        was_primary = photo.is_primary
        profile.photos.remove(photo)
        self.db.flush()  # The old primary must be gone before a new one is chosen.
        for position, remaining in enumerate(profile.photos):
            remaining.position = position
        if was_primary and profile.photos:
            profile.photos[0].is_primary = True
        self.db.commit()
        delete_quietly(storage, keys)
        return profile

    def set_primary(self, user: User, photo_id: uuid.UUID) -> Profile:
        profile = self.get_own(user, for_update=True)
        photo = self._own_photo(profile, photo_id)
        for other in profile.photos:
            other.is_primary = False
        self.db.flush()
        photo.is_primary = True
        self.db.commit()
        return profile

    def reorder_photos(self, user: User, photo_ids: list[uuid.UUID]) -> Profile:
        profile = self.get_own(user, for_update=True)
        current = {photo.id: photo for photo in profile.photos}
        if len(photo_ids) != len(current) or set(photo_ids) != set(current):
            raise ValidationException("List each of your photos exactly once")
        for position, photo_id in enumerate(photo_ids):
            current[photo_id].position = position
        self.db.commit()
        self.db.refresh(profile)
        return profile

    @staticmethod
    def _own_photo(profile: Profile, photo_id: uuid.UUID) -> ProfilePhoto:
        for photo in profile.photos:
            if photo.id == photo_id:
                return photo
        raise NotFoundException("Photo not found")

    # --- Review ---------------------------------------------------------------------

    def review_queue(self, status: ProfileStatus, page: int, page_size: int):
        return self.profiles.review_queue(status, (page - 1) * page_size, page_size)

    def get_for_review(self, profile_id: uuid.UUID) -> Profile:
        profile = self.profiles.get(profile_id)
        if profile is None:
            raise NotFoundException("Profile not found")
        return profile

    def approve(self, profile_id: uuid.UUID, staff: User) -> Profile:
        profile = self._pending_for_update(profile_id)
        self._approve(profile, actor=staff, reason=None)
        audit.record(self.db, staff.id, AuditAction.PROFILE_APPROVED, "profile", profile.id)
        self.db.commit()
        return profile

    def reject(self, profile_id: uuid.UUID, staff: User, reason: str) -> Profile:
        profile = self._pending_for_update(profile_id)
        profile.rejection_reason = reason
        self._set_status(profile, ProfileStatus.REJECTED, actor=staff, reason=reason)
        audit.record(
            self.db,
            staff.id,
            AuditAction.PROFILE_REJECTED,
            "profile",
            profile.id,
            {"reason": reason},
        )
        self.db.commit()
        return profile

    def _pending_for_update(self, profile_id: uuid.UUID) -> Profile:
        profile = self.profiles.get_for_update(profile_id)
        if profile is None:
            raise NotFoundException("Profile not found")
        if profile.status != ProfileStatus.PENDING_APPROVAL:
            raise ConflictException("This profile is not waiting for approval")
        return profile

    # --- Status changes -------------------------------------------------------------

    def _content_changed(self, profile: Profile, user: User) -> None:
        """Approved content that changes goes back for review in manual mode."""
        if (
            profile.status == ProfileStatus.APPROVED
            and get_settings().profile_approval_mode == "manual"
        ):
            profile.submitted_at = utc_now()
            self._set_status(
                profile,
                ProfileStatus.PENDING_APPROVAL,
                actor=user,
                reason="Changed after approval",
            )

    def _approve(self, profile: Profile, actor: User | None, reason: str | None) -> None:
        profile.approved_at = utc_now()
        profile.rejection_reason = None
        for photo in profile.photos:
            photo.status = PhotoStatus.APPROVED
        self._set_status(profile, ProfileStatus.APPROVED, actor=actor, reason=reason)

    def _set_status(
        self,
        profile: Profile,
        status: ProfileStatus,
        actor: User | None,
        reason: str | None = None,
    ) -> None:
        StatusHistoryRepository(self.db).add(
            ProfileStatusHistory(
                profile_id=profile.id,
                from_status=profile.status,
                to_status=status,
                actor_user_id=actor.id if actor else None,
                reason=reason,
            )
        )
        profile.status = status

    # --- Responses ------------------------------------------------------------------

    def to_read(self, profile: Profile, viewer: User) -> ProfileRead:
        """The full profile. Callers must have checked `viewer` may see all of it."""
        user = profile.user
        return ProfileRead(
            id=profile.id,
            profile_id=public_profile_id(profile),
            status=profile.status,
            rejection_reason=profile.rejection_reason,
            completion=completion(profile),
            missing_for_submission=missing_for_submission(profile),
            full_name=profile.full_name,
            date_of_birth=user.date_of_birth,
            age=age_on(date.today(), user.date_of_birth),
            gender=user.gender,
            profile_created_by=user.profile_created_by,
            marital_status=profile.marital_status,
            height_cm=profile.height_cm,
            mother_tongue=profile.mother_tongue,
            religion=profile.religion,
            community=profile.community,
            country=profile.country,
            state=profile.state,
            city=profile.city,
            about_me=profile.about_me,
            education=profile.education,
            profession=profile.profession,
            family=profile.family,
            lifestyle=profile.lifestyle,
            preferences=profile.preferences,
            privacy=profile.privacy,
            photos=[
                self._photo_read(photo, viewer)
                for photo in profile.photos
                if can_view_photo(viewer, profile, photo)
            ],
            submitted_at=profile.submitted_at,
            approved_at=profile.approved_at,
            updated_at=profile.updated_at,
        )

    def to_review_read(self, profile: Profile, staff: User) -> ReviewProfileRead:
        history = StatusHistoryRepository(self.db).list_for(profile.id)
        return ReviewProfileRead(
            **self.to_read(profile, staff).model_dump(),
            status_history=[StatusChangeRead.model_validate(item) for item in history],
        )

    def to_queue_item(self, profile: Profile, staff: User) -> ReviewQueueItem:
        primary = next((photo for photo in profile.photos if photo.is_primary), None)
        return ReviewQueueItem(
            id=profile.id,
            profile_id=public_profile_id(profile),
            status=profile.status,
            full_name=profile.full_name,
            age=age_on(date.today(), profile.user.date_of_birth),
            gender=profile.user.gender,
            city=profile.city,
            thumbnail_url=(
                media.signed_path(primary.id, PhotoVariant.THUMBNAIL, staff.id) if primary else None
            ),
            submitted_at=profile.submitted_at,
        )

    @staticmethod
    def _photo_read(photo: ProfilePhoto, viewer: User) -> PhotoRead:
        return PhotoRead(
            id=photo.id,
            position=photo.position,
            is_primary=photo.is_primary,
            status=photo.status,
            width=photo.width,
            height=photo.height,
            url=media.signed_path(photo.id, PhotoVariant.FULL, viewer.id),
            thumbnail_url=media.signed_path(photo.id, PhotoVariant.THUMBNAIL, viewer.id),
        )
