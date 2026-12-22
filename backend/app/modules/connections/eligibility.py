"""Whether two members may talk, and whether one may see the other's contact.

Chat (Sprint 7) calls `communication_eligibility` before every read and send.
Membership plans (Sprint 9) add their entitlement here, in one place.
"""

import uuid
from dataclasses import dataclass
from enum import StrEnum

from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenException
from app.modules.profiles.models import Audience, Profile
from app.modules.profiles.visibility import can_view_contact, relation_between
from app.modules.users.models import RoleName, User, UserStatus


class Ineligible(StrEnum):
    ACCOUNT_INACTIVE = "account_inactive"
    NOT_A_MEMBER = "not_a_member"
    MEMBER_UNAVAILABLE = "member_unavailable"
    BLOCKED = "blocked"
    NOT_CONNECTED = "not_connected"
    NOT_SHARED = "not_shared"


@dataclass(frozen=True)
class Eligibility:
    reason: Ineligible | None = None

    @property
    def allowed(self) -> bool:
        return self.reason is None


ALLOWED = Eligibility()


def _member_available(user: User | None) -> bool:
    return user is not None and user.status == UserStatus.ACTIVE and RoleName.MEMBER in user.roles


def communication_eligibility(db: Session, user: User, other_user_id: uuid.UUID) -> Eligibility:
    """Both active members, neither has blocked the other, and they are connected."""
    if user.status != UserStatus.ACTIVE:
        return Eligibility(Ineligible.ACCOUNT_INACTIVE)
    if RoleName.MEMBER not in user.roles:
        return Eligibility(Ineligible.NOT_A_MEMBER)
    if other_user_id == user.id or not _member_available(db.get(User, other_user_id)):
        return Eligibility(Ineligible.MEMBER_UNAVAILABLE)
    relation = relation_between(db, user.id, other_user_id)
    if relation.blocked:
        return Eligibility(Ineligible.BLOCKED)
    if not relation.connected:
        return Eligibility(Ineligible.NOT_CONNECTED)
    return ALLOWED


def contact_eligibility(viewer: User, profile: Profile) -> Eligibility:
    """The account's phone and email, as the profile's privacy settings allow."""
    if can_view_contact(viewer, profile):
        return ALLOWED
    if profile.privacy.contact_visibility == Audience.NOBODY:
        return Eligibility(Ineligible.NOT_SHARED)
    return Eligibility(Ineligible.NOT_CONNECTED)


MESSAGES = {
    Ineligible.ACCOUNT_INACTIVE: "Your account is not active",
    Ineligible.NOT_A_MEMBER: "Only members can do this",
    Ineligible.MEMBER_UNAVAILABLE: "This member is not available",
    Ineligible.BLOCKED: "This member is not available",
    Ineligible.NOT_CONNECTED: "You can do this once you are connected",
    Ineligible.NOT_SHARED: "This member does not share contact details",
}


def require(eligibility: Eligibility) -> None:
    if not eligibility.allowed:
        # A block reads the same as an unavailable member, so it is not revealed.
        reason = (
            Ineligible.MEMBER_UNAVAILABLE
            if eligibility.reason == Ineligible.BLOCKED
            else eligibility.reason
        )
        raise ForbiddenException(MESSAGES[reason], code=reason.upper())
