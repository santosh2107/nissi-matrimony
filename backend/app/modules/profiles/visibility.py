"""Who may see a profile and its photos. Every module asks here.

Connections arrive in Sprint 6; until then, "connections only" means that no
other member can see the item.
"""

from app.modules.profiles.models import Audience, PhotoStatus, Profile, ProfilePhoto, ProfileStatus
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
