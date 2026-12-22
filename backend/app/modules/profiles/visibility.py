"""Who may see a profile and its photos. Every module asks here.

Connections arrive in Sprint 6; until then, "connections only" means that no
other member can see the item.
"""

from sqlalchemy import ColumnElement, and_

from app.modules.profiles.models import (
    Audience,
    PhotoStatus,
    PrivacySettings,
    Profile,
    ProfilePhoto,
    ProfileStatus,
)
from app.modules.users.models import RoleName, User, UserStatus

REVIEWER_ROLES = frozenset({RoleName.SUPER_ADMIN, RoleName.VERIFICATION_STAFF})


def is_reviewer(user: User) -> bool:
    return not user.roles.isdisjoint(REVIEWER_ROLES)


def can_view_profile(viewer: User, profile: Profile) -> bool:
    if viewer.status != UserStatus.ACTIVE:
        return False
    if profile.user_id == viewer.id or is_reviewer(viewer):
        return True
    return (
        RoleName.MEMBER in viewer.roles
        and profile.status == ProfileStatus.APPROVED
        and not profile.privacy.hide_profile
        and profile.user.status == UserStatus.ACTIVE
    )


def can_view_photo(viewer: User, profile: Profile, photo: ProfilePhoto) -> bool:
    if photo.profile_id != profile.id or not can_view_profile(viewer, profile):
        return False
    if profile.user_id == viewer.id or is_reviewer(viewer):
        return True
    return (
        photo.status == PhotoStatus.APPROVED
        and profile.privacy.photo_visibility == Audience.ALL_MEMBERS
    )


def discoverable_condition(viewer: User) -> ColumnElement[bool]:
    """SQL form of `can_view_profile` for other members' profiles, for search.

    The query must join Profile.user and Profile.privacy. Blocks (Sprint 6)
    are added here so that every list honours them.
    """
    return and_(
        Profile.status == ProfileStatus.APPROVED,
        Profile.user_id != viewer.id,
        User.status == UserStatus.ACTIVE,
        PrivacySettings.hide_profile.is_(False),
    )


def photo_listed_condition() -> ColumnElement[bool]:
    """SQL form of `can_view_photo` for a member who may see the profile."""
    return and_(
        ProfilePhoto.status == PhotoStatus.APPROVED,
        PrivacySettings.photo_visibility == Audience.ALL_MEMBERS,
    )
