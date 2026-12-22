"""Who may see a profile, its photos, income and contact. Every module asks here.

A block works both ways: neither member can see the other. Items shown to
"connections" are seen by members who accepted each other's interest.
"""

import uuid
from collections.abc import Iterable
from dataclasses import dataclass

from sqlalchemy import ColumnElement, and_, case, event, exists, or_, select
from sqlalchemy.orm import Session, object_session

from app.modules.connections.models import BlockedUser, Connection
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

# Relations already looked up in this session, so a page of cards asks once, not per card.
_RELATIONS = "visibility.relations"


@dataclass(frozen=True)
class Relation:
    """How two members stand: blocked by either one, or connected."""

    blocked: bool = False
    connected: bool = False


def is_reviewer(user: User) -> bool:
    return not user.roles.isdisjoint(REVIEWER_ROLES)


def pair(first: uuid.UUID, second: uuid.UUID) -> tuple[uuid.UUID, uuid.UUID]:
    """Two members' ids in the order connections are stored."""
    return (first, second) if first < second else (second, first)


def prime_relations(db: Session, viewer_id: uuid.UUID, other_ids: Iterable[uuid.UUID]) -> None:
    """Look up the viewer's relation to many members at once."""
    known: dict = db.info.setdefault(_RELATIONS, {})
    wanted = {other for other in other_ids if (viewer_id, other) not in known}
    if not wanted:
        return
    blocked = set(
        db.scalars(
            select(BlockedUser.blocked_user_id).where(
                BlockedUser.blocker_user_id == viewer_id,
                BlockedUser.blocked_user_id.in_(wanted),
            )
        )
    ) | set(
        db.scalars(
            select(BlockedUser.blocker_user_id).where(
                BlockedUser.blocked_user_id == viewer_id,
                BlockedUser.blocker_user_id.in_(wanted),
            )
        )
    )
    connected = set(
        db.scalars(
            select(Connection.user_b_id).where(
                Connection.user_a_id == viewer_id, Connection.user_b_id.in_(wanted)
            )
        )
    ) | set(
        db.scalars(
            select(Connection.user_a_id).where(
                Connection.user_b_id == viewer_id, Connection.user_a_id.in_(wanted)
            )
        )
    )
    for other in wanted:
        known[(viewer_id, other)] = Relation(blocked=other in blocked, connected=other in connected)


def relation_between(db: Session, viewer_id: uuid.UUID, other_id: uuid.UUID) -> Relation:
    if viewer_id == other_id:
        return Relation()
    prime_relations(db, viewer_id, [other_id])
    return db.info[_RELATIONS][(viewer_id, other_id)]


def forget_relations(db: Session) -> None:
    """Call when a block or connection changes, so this session sees the change."""
    db.info.pop(_RELATIONS, None)


def _changes_relations(session: Session, _context) -> None:
    changed = (*session.new, *session.dirty, *session.deleted)
    if any(isinstance(item, BlockedUser | Connection) for item in changed):
        forget_relations(session)


# Looked-up relations last until the transaction ends or a block or connection changes.
event.listen(Session, "after_flush", _changes_relations)
event.listen(Session, "after_commit", forget_relations)
event.listen(Session, "after_rollback", forget_relations)


def _relation(viewer: User, profile: Profile) -> Relation:
    db = object_session(profile)
    if db is None:
        raise RuntimeError("Visibility needs a profile loaded in a session")
    return relation_between(db, viewer.id, profile.user_id)


def _shown_to(audience: str, viewer: User, profile: Profile) -> bool:
    if audience == Audience.ALL_MEMBERS:
        return True
    return audience == Audience.CONNECTIONS and _relation(viewer, profile).connected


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
        and not _relation(viewer, profile).blocked
    )


def can_view_photo(viewer: User, profile: Profile, photo: ProfilePhoto) -> bool:
    if photo.profile_id != profile.id or not can_view_profile(viewer, profile):
        return False
    if profile.user_id == viewer.id or is_reviewer(viewer):
        return True
    return photo.status == PhotoStatus.APPROVED and _shown_to(
        profile.privacy.photo_visibility, viewer, profile
    )


def can_view_income(viewer: User, profile: Profile) -> bool:
    if not can_view_profile(viewer, profile):
        return False
    if profile.user_id == viewer.id:
        return True
    return _shown_to(profile.privacy.income_visibility, viewer, profile)


def can_view_contact(viewer: User, profile: Profile) -> bool:
    """The account's phone and email. Never shown to all members (a database rule)."""
    if not can_view_profile(viewer, profile):
        return False
    if profile.user_id == viewer.id:
        return True
    return RoleName.MEMBER in viewer.roles and _shown_to(
        profile.privacy.contact_visibility, viewer, profile
    )


def shows_activity(profile: Profile) -> bool:
    """Whether others may see when the member was last active (online status, last
    seen, "active recently" and the recently-active order)."""
    return profile.privacy.show_online_status


# --- The same rules in SQL, for lists ---------------------------------------------------


def blocked_condition(viewer_id: uuid.UUID, other_user_id) -> ColumnElement[bool]:
    """True when either member blocked the other. `other_user_id` may be a column."""
    return exists().where(
        or_(
            and_(
                BlockedUser.blocker_user_id == viewer_id,
                BlockedUser.blocked_user_id == other_user_id,
            ),
            and_(
                BlockedUser.blocker_user_id == other_user_id,
                BlockedUser.blocked_user_id == viewer_id,
            ),
        )
    )


def connected_condition(viewer_id: uuid.UUID, other_user_id) -> ColumnElement[bool]:
    return exists().where(
        or_(
            and_(Connection.user_a_id == viewer_id, Connection.user_b_id == other_user_id),
            and_(Connection.user_a_id == other_user_id, Connection.user_b_id == viewer_id),
        )
    )


def discoverable_condition(viewer: User) -> ColumnElement[bool]:
    """SQL form of `can_view_profile` for other members' profiles, for lists.

    The query must join Profile.user and Profile.privacy.
    """
    return and_(
        Profile.status == ProfileStatus.APPROVED,
        Profile.user_id != viewer.id,
        User.status == UserStatus.ACTIVE,
        PrivacySettings.hide_profile.is_(False),
        ~blocked_condition(viewer.id, Profile.user_id),
    )


def audience_condition(column, viewer: User) -> ColumnElement[bool]:
    """SQL form of an audience setting, for profiles the viewer may see."""
    return or_(
        column == Audience.ALL_MEMBERS,
        and_(column == Audience.CONNECTIONS, connected_condition(viewer.id, Profile.user_id)),
    )


def photo_listed_condition(viewer: User) -> ColumnElement[bool]:
    """SQL form of `can_view_photo` for a member who may see the profile."""
    return and_(
        ProfilePhoto.status == PhotoStatus.APPROVED,
        audience_condition(PrivacySettings.photo_visibility, viewer),
    )


def shown_last_active() -> ColumnElement:
    """User.last_active_at where the member shows activity, else null. The query must
    join Profile.user and Profile.privacy."""
    return case((PrivacySettings.show_online_status.is_(True), User.last_active_at), else_=None)
