import uuid
from datetime import datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import events
from app.core.config import get_settings
from app.core.events import Event, EventName
from app.core.exceptions import (
    ConflictException,
    ForbiddenException,
    NotFoundException,
    ValidationException,
)
from app.db.base import utc_now
from app.modules.billing import entitlements
from app.modules.connections import eligibility
from app.modules.connections.models import (
    Connection,
    Interest,
    InterestAction,
    InterestStatus,
    ShortlistedProfile,
    UserReport,
)
from app.modules.connections.repository import (
    BlockRepository,
    ConnectionRepository,
    InterestRepository,
    ReportRepository,
    ShortlistRepository,
)
from app.modules.connections.schemas import (
    BlockedItem,
    ConnectionItem,
    ContactRead,
    Direction,
    InterestBlocker,
    InterestItem,
    InterestRead,
    RelationshipRead,
    ReportWrite,
    ShortlistItem,
)
from app.modules.discovery.service import DiscoveryService
from app.modules.moderation.categories import require_category
from app.modules.moderation.models import ReportKind
from app.modules.profiles.models import Profile, ProfileStatus
from app.modules.profiles.repository import ProfileRepository
from app.modules.profiles.service import public_profile_id
from app.modules.profiles.visibility import (
    can_view_profile,
    discoverable_condition,
    forget_relations,
)
from app.modules.users.models import User

DAY = timedelta(hours=24)

# What happens to a pending interest, and the event that tells the other member.
TRANSITIONS = {
    InterestAction.ACCEPT: (InterestStatus.ACCEPTED, EventName.INTEREST_ACCEPTED),
    InterestAction.REJECT: (InterestStatus.REJECTED, EventName.INTEREST_REJECTED),
    InterestAction.WITHDRAW: (InterestStatus.WITHDRAWN, EventName.INTEREST_WITHDRAWN),
}


class ConnectionService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.discovery = DiscoveryService(db)
        self.profiles = ProfileRepository(db)
        self.interests = InterestRepository(db)
        self.connections = ConnectionRepository(db)
        self.shortlist = ShortlistRepository(db)
        self.blocks = BlockRepository(db)
        self.reports = ReportRepository(db)

    # --- Profiles the member acts on ---------------------------------------------------

    def _other(self, viewer: User, profile_id: uuid.UUID) -> Profile:
        """Another member's profile that the viewer may see."""
        profile = self.discovery.get_visible(viewer, profile_id)
        if profile.user_id == viewer.id:
            raise ValidationException("This is your own profile")
        return profile

    def _existing(self, viewer: User, profile_id: uuid.UUID) -> Profile:
        """Another member's profile, even one the viewer can no longer see."""
        profile = self.profiles.get(profile_id)
        if profile is None:
            raise NotFoundException("Profile not found")
        if profile.user_id == viewer.id:
            raise ValidationException("This is your own profile")
        return profile

    # --- Sending interests -------------------------------------------------------------

    def _daily_limit(self, viewer: User) -> int:
        """Interests the member's plan allows in 24 hours; 0 means no limit."""
        return entitlements.for_user(self.db, viewer.id).interests_per_day

    def _left_today(self, viewer: User, now: datetime) -> int | None:
        limit = self._daily_limit(viewer)
        if limit == 0:
            return None
        return max(0, limit - self.interests.sent_since(viewer.id, now - DAY))

    def _blocker(self, viewer: User, target: Profile, now: datetime) -> InterestBlocker | None:
        """Why the viewer cannot send an interest to `target` now, if anything."""
        own = self.profiles.get_by_user(viewer.id)
        if own is None or own.status != ProfileStatus.APPROVED:
            return InterestBlocker.PROFILE_NOT_APPROVED
        settings = get_settings()
        same_gender = viewer.gender is not None and target.user.gender == viewer.gender
        # The receiver must be able to see who sent it.
        if (settings.discovery_opposite_gender_only and same_gender) or not can_view_profile(
            target.user, own
        ):
            return InterestBlocker.NOT_ALLOWED
        if self.connections.between(viewer.id, target.user_id) is not None:
            return InterestBlocker.CONNECTED
        latest = self.interests.latest_between(viewer.id, target.user_id)
        if latest is not None and latest.status == InterestStatus.PENDING:
            return InterestBlocker.PENDING
        wait = timedelta(days=settings.interest_resend_after_days)
        declined = self.interests.last_declined(viewer.id, target.user_id)
        if declined is not None and now < declined + wait:
            return InterestBlocker.DECLINED_RECENTLY
        if self._left_today(viewer, now) == 0:
            return InterestBlocker.DAILY_LIMIT
        return None

    def send_interest(self, viewer: User, profile_id: uuid.UUID) -> Interest:
        target = self._other(viewer, profile_id)
        self.interests.lock_sender(viewer.id)
        self.interests.lock_pair(viewer.id, target.user_id)
        now = utc_now()
        blocker = self._blocker(viewer, target, now)
        if blocker is not None:
            self._refuse(blocker, viewer, target)
        interest = Interest(sender_user_id=viewer.id, receiver_user_id=target.user_id)
        try:
            self.interests.add(interest)
            self.db.commit()
        except IntegrityError as error:
            self.db.rollback()
            raise ConflictException("An interest between you is already pending") from error
        events.publish(
            Event(EventName.INTEREST_SENT, viewer.id, target.user_id, {"interest_id": interest.id})
        )
        return interest

    def _refuse(self, blocker: InterestBlocker, viewer: User, target: Profile) -> None:
        if blocker == InterestBlocker.PENDING:
            latest = self.interests.latest_between(viewer.id, target.user_id)
            if latest is not None and latest.sender_user_id == target.user_id:
                raise ConflictException("This member has already sent you an interest")
            raise ConflictException("You have already sent an interest to this member")
        if blocker == InterestBlocker.CONNECTED:
            raise ConflictException("You are already connected")
        if blocker == InterestBlocker.DECLINED_RECENTLY:
            days = get_settings().interest_resend_after_days
            raise ConflictException(
                f"This member declined your interest. You can send another {days} days after that"
            )
        if blocker == InterestBlocker.DAILY_LIMIT:
            limit = self._daily_limit(viewer)
            raise ForbiddenException(
                f"You can send up to {limit} interests in 24 hours", code="INTEREST_LIMIT_REACHED"
            )
        if blocker == InterestBlocker.PROFILE_NOT_APPROVED:
            raise ForbiddenException(
                "Your profile must be approved before you send interests",
                code="PROFILE_NOT_APPROVED",
            )
        raise ForbiddenException("You cannot send an interest to this profile")

    # --- Answering interests -----------------------------------------------------------

    def respond(self, viewer: User, interest_id: uuid.UUID, action: InterestAction) -> Interest:
        found = self.interests.get(interest_id)
        if found is None or viewer.id not in (found.sender_user_id, found.receiver_user_id):
            raise NotFoundException("Interest not found")
        self.interests.lock_pair(found.sender_user_id, found.receiver_user_id)
        interest = self.interests.get_for_update(interest_id)
        is_receiver = viewer.id == interest.receiver_user_id
        if action == InterestAction.WITHDRAW and is_receiver:
            raise ForbiddenException("Only the member who sent this interest can withdraw it")
        if action != InterestAction.WITHDRAW and not is_receiver:
            raise ForbiddenException("Only the member who received this interest can answer it")
        if interest.status != InterestStatus.PENDING:
            raise ConflictException(f"This interest is already {interest.status}")
        status, event_name = TRANSITIONS[action]
        other_id = interest.sender_user_id if is_receiver else interest.receiver_user_id
        connection: Connection | None = None
        if action == InterestAction.ACCEPT:
            sender_profile = self.profiles.get_by_user(interest.sender_user_id)
            if sender_profile is None or not can_view_profile(viewer, sender_profile):
                raise NotFoundException("This member's profile is no longer available")
            connection = self.connections.connect(
                interest.sender_user_id, interest.receiver_user_id, interest.id
            )
        interest.status = status
        interest.responded_at = utc_now()
        self.db.commit()
        forget_relations(self.db)
        ids = {"interest_id": interest.id}
        if connection is not None:
            ids["connection_id"] = connection.id
        events.publish(Event(event_name, viewer.id, other_id, ids))
        return interest

    # --- Lists -------------------------------------------------------------------------

    def _cards_for(self, viewer: User, profiles: list[Profile]):
        self.discovery.prepare_cards(viewer, profiles)
        return lambda profile: self.discovery.to_card(viewer, profile)

    def interest_list(
        self, viewer: User, direction: Direction, status: InterestStatus, page: int, size: int
    ) -> tuple[list[InterestItem], int]:
        size = DiscoveryService.page_size(size)
        sent = direction == Direction.SENT
        rows, total = self.interests.listed(
            own_column=Interest.sender_user_id if sent else Interest.receiver_user_id,
            other_column=Interest.receiver_user_id if sent else Interest.sender_user_id,
            user_id=viewer.id,
            statuses=[status],
            visible=[discoverable_condition(viewer)],
            offset=(page - 1) * size,
            limit=size,
        )
        card = self._cards_for(viewer, [profile for _, profile in rows])
        items = [
            InterestItem(**self.interest_read(viewer, interest).model_dump(), profile=card(profile))
            for interest, profile in rows
        ]
        return items, total

    def connection_list(
        self, viewer: User, page: int, size: int
    ) -> tuple[list[ConnectionItem], int]:
        size = DiscoveryService.page_size(size)
        rows, total = self.connections.listed(
            viewer.id, [discoverable_condition(viewer)], (page - 1) * size, size
        )
        card = self._cards_for(viewer, [profile for _, profile in rows])
        items = [
            ConnectionItem(
                id=connection.id, connected_at=connection.created_at, profile=card(profile)
            )
            for connection, profile in rows
        ]
        return items, total

    @staticmethod
    def interest_read(viewer: User, interest: Interest) -> InterestRead:
        return InterestRead(
            id=interest.id,
            direction=Direction.SENT
            if interest.sender_user_id == viewer.id
            else Direction.RECEIVED,
            status=interest.status,
            created_at=interest.created_at,
            responded_at=interest.responded_at,
        )

    # --- One profile -------------------------------------------------------------------

    def relationship(self, viewer: User, profile_id: uuid.UUID) -> RelationshipRead:
        target = self._other(viewer, profile_id)
        now = utc_now()
        latest = self.interests.latest_between(viewer.id, target.user_id)
        connection = self.connections.between(viewer.id, target.user_id)
        saved = self.shortlist.get_for(viewer.id, target.id)
        blocker = self._blocker(viewer, target, now)
        return RelationshipRead(
            interest=self.interest_read(viewer, latest) if latest is not None else None,
            connection_id=connection.id if connection is not None else None,
            shortlisted=saved is not None,
            note=saved.note if saved is not None else None,
            can_send_interest=blocker is None,
            interest_blocked_by=blocker,
            interests_left_today=self._left_today(viewer, now),
        )

    def contact(self, viewer: User, profile_id: uuid.UUID) -> ContactRead:
        target = self._other(viewer, profile_id)
        eligibility.require(eligibility.contact_eligibility(self.db, viewer, target))
        return ContactRead(phone=target.user.phone, email=target.user.email)

    # --- Shortlist ---------------------------------------------------------------------

    def shortlist_list(self, viewer: User, page: int, size: int) -> tuple[list[ShortlistItem], int]:
        size = DiscoveryService.page_size(size)
        rows, total = self.shortlist.listed(
            viewer.id, [discoverable_condition(viewer)], (page - 1) * size, size
        )
        card = self._cards_for(viewer, [profile for _, profile in rows])
        items = [
            ShortlistItem(note=saved.note, created_at=saved.created_at, profile=card(profile))
            for saved, profile in rows
        ]
        return items, total

    def save_to_shortlist(self, viewer: User, profile_id: uuid.UUID, note: str | None) -> None:
        target = self._other(viewer, profile_id)
        limit = get_settings().shortlist_max
        if (
            self.shortlist.get_for(viewer.id, target.id) is None
            and self.shortlist.count_for(viewer.id) >= limit
        ):
            raise ValidationException(f"You can shortlist up to {limit} profiles")
        self.shortlist.save(viewer.id, target.id, note or None)
        self.db.commit()

    def update_shortlist_note(
        self, viewer: User, profile_id: uuid.UUID, note: str | None
    ) -> ShortlistedProfile:
        saved = self.shortlist.get_for(viewer.id, profile_id)
        if saved is None:
            raise NotFoundException("This profile is not in your shortlist")
        saved.note = note or None
        self.db.commit()
        return saved

    def remove_from_shortlist(self, viewer: User, profile_id: uuid.UUID) -> None:
        self.shortlist.remove(viewer.id, profile_id)
        self.db.commit()

    # --- Blocks and reports ------------------------------------------------------------

    def _block(self, viewer: User, target: Profile) -> None:
        """Within the caller's transaction: block, and end everything between them."""
        self.interests.lock_pair(viewer.id, target.user_id)
        self.blocks.block(viewer.id, target.user_id)
        self.interests.close_pending_between(viewer.id, target.user_id, utc_now())
        self.connections.remove_between(viewer.id, target.user_id)
        self.shortlist.remove(viewer.id, target.id)

    def block(self, viewer: User, profile_id: uuid.UUID) -> None:
        self._block(viewer, self._existing(viewer, profile_id))
        self.db.commit()
        forget_relations(self.db)

    def unblock(self, viewer: User, profile_id: uuid.UUID) -> None:
        """A connection that the block ended is not restored."""
        target = self._existing(viewer, profile_id)
        self.blocks.unblock(viewer.id, target.user_id)
        self.db.commit()
        forget_relations(self.db)

    def blocked_list(self, viewer: User) -> list[BlockedItem]:
        return [
            BlockedItem(
                id=profile.id if profile is not None else block.blocked_user_id,
                profile_id=public_profile_id(profile) if profile is not None else None,
                full_name=profile.full_name if profile is not None else None,
                blocked_at=block.created_at,
            )
            for block, profile in self.blocks.listed(viewer.id)
        ]

    def report(self, viewer: User, data: ReportWrite) -> UserReport:
        target = self._existing(viewer, data.profile_id)
        require_category(self.db, data.reason, ReportKind.PROFILE)
        now = utc_now()
        if self.reports.filed_since(viewer.id, now - DAY) >= get_settings().report_daily_limit:
            raise ForbiddenException(
                "You have sent many reports today. Please try again tomorrow",
                code="REPORT_LIMIT_REACHED",
            )
        if self.reports.open_report(viewer.id, target.user_id) is not None:
            raise ConflictException(
                "You have already reported this member. Our team will review it"
            )
        report = UserReport(
            reporter_user_id=viewer.id,
            reported_user_id=target.user_id,
            profile_id=target.id,
            reason=data.reason,
            details=data.details or None,
        )
        try:
            self.reports.add(report)
            if data.block:
                self._block(viewer, target)
            self.db.commit()
        except IntegrityError as error:
            self.db.rollback()
            raise ConflictException(
                "You have already reported this member. Our team will review it"
            ) from error
        forget_relations(self.db)
        events.publish(
            Event(EventName.PROFILE_REPORTED, viewer.id, target.user_id, {"report_id": report.id})
        )
        return report
