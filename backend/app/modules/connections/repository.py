import hashlib
import uuid
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import ColumnElement, and_, delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert

from app.db.repository import BaseRepository
from app.modules.connections.models import (
    BlockedUser,
    Connection,
    Interest,
    InterestStatus,
    ReportStatus,
    ShortlistedProfile,
    UserReport,
)
from app.modules.discovery.repository import DiscoveryRepository
from app.modules.profiles.models import Profile
from app.modules.profiles.visibility import pair

# Namespaces for advisory locks, so these never share a key with other modules' locks.
_SENDER_LOCK = 6001
_PAIR_LOCK = 6002


def _lock_key(*ids: uuid.UUID) -> int:
    digest = hashlib.blake2b(b"".join(item.bytes for item in ids), digest_size=4).digest()
    return int.from_bytes(digest, "big", signed=True)


def _between(first: uuid.UUID, second: uuid.UUID) -> ColumnElement[bool]:
    return or_(
        and_(Interest.sender_user_id == first, Interest.receiver_user_id == second),
        and_(Interest.sender_user_id == second, Interest.receiver_user_id == first),
    )


class InterestRepository(BaseRepository[Interest]):
    model = Interest

    def lock_sender(self, user_id: uuid.UUID) -> None:
        """Serialise one member's sending, so the daily limit holds under concurrency."""
        self.db.execute(select(func.pg_advisory_xact_lock(_SENDER_LOCK, _lock_key(user_id))))

    def lock_pair(self, first: uuid.UUID, second: uuid.UUID) -> None:
        """Serialise every change between two members until the transaction ends."""
        key = _lock_key(*pair(first, second))
        self.db.execute(select(func.pg_advisory_xact_lock(_PAIR_LOCK, key)))

    def get_for_update(self, interest_id: uuid.UUID) -> Interest | None:
        return self.db.scalar(
            select(Interest)
            .where(Interest.id == interest_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

    def sent_since(self, user_id: uuid.UUID, since: datetime) -> int:
        return self.db.scalar(
            select(func.count(Interest.id)).where(
                Interest.sender_user_id == user_id, Interest.created_at >= since
            )
        )

    def latest_between(self, first: uuid.UUID, second: uuid.UUID) -> Interest | None:
        return self.db.scalar(
            select(Interest)
            .where(_between(first, second))
            .order_by(Interest.created_at.desc(), Interest.id)
            .limit(1)
        )

    def last_declined(self, sender: uuid.UUID, receiver: uuid.UUID) -> datetime | None:
        """When the receiver last declined an interest from the sender."""
        return self.db.scalar(
            select(func.max(Interest.responded_at)).where(
                Interest.sender_user_id == sender,
                Interest.receiver_user_id == receiver,
                Interest.status == InterestStatus.REJECTED,
            )
        )

    def pending_between(self, first: uuid.UUID, second: uuid.UUID) -> list[Interest]:
        return list(
            self.db.scalars(
                select(Interest).where(
                    _between(first, second), Interest.status == InterestStatus.PENDING
                )
            )
        )

    def listed(
        self,
        *,
        own_column,
        other_column,
        user_id: uuid.UUID,
        statuses: Sequence[str],
        visible: Sequence[ColumnElement[bool]],
        offset: int,
        limit: int,
    ) -> tuple[list[tuple[Interest, Profile]], int]:
        """A member's sent or received interests whose other member they may still see."""
        query = DiscoveryRepository.with_sections(select(Interest, Profile)).join(
            Interest, other_column == Profile.user_id
        )
        conditions = [own_column == user_id, Interest.status.in_(statuses), *visible]
        total = self.db.scalar(
            DiscoveryRepository.with_sections(select(func.count(Interest.id)))
            .join(Interest, other_column == Profile.user_id)
            .where(*conditions)
        )
        rows = self.db.execute(
            query.where(*conditions)
            .order_by(func.coalesce(Interest.responded_at, Interest.created_at).desc(), Interest.id)
            .offset(offset)
            .limit(limit)
        ).all()
        return [(row[0], row[1]) for row in rows], total or 0

    def close_pending_between(
        self, actor: uuid.UUID, other: uuid.UUID, now: datetime
    ) -> list[Interest]:
        """Close pending interests between two members: the actor's own are withdrawn,
        those sent to the actor are declined."""
        closed = self.pending_between(actor, other)
        for interest in closed:
            interest.status = (
                InterestStatus.WITHDRAWN
                if interest.sender_user_id == actor
                else InterestStatus.REJECTED
            )
            interest.responded_at = now
        self.db.flush()
        return closed


class ConnectionRepository(BaseRepository[Connection]):
    model = Connection

    def between(self, first: uuid.UUID, second: uuid.UUID) -> Connection | None:
        user_a, user_b = pair(first, second)
        return self.db.scalar(
            select(Connection).where(Connection.user_a_id == user_a, Connection.user_b_id == user_b)
        )

    def connect(self, first: uuid.UUID, second: uuid.UUID, interest_id: uuid.UUID) -> Connection:
        """Create the connection, or return the one that already exists."""
        user_a, user_b = pair(first, second)
        self.db.execute(
            insert(Connection)
            .values(id=uuid.uuid4(), user_a_id=user_a, user_b_id=user_b, interest_id=interest_id)
            .on_conflict_do_nothing(constraint="uq_connections_pair")
        )
        return self.between(first, second)

    def remove_between(self, first: uuid.UUID, second: uuid.UUID) -> None:
        user_a, user_b = pair(first, second)
        self.db.execute(
            delete(Connection).where(Connection.user_a_id == user_a, Connection.user_b_id == user_b)
        )

    def listed(
        self,
        user_id: uuid.UUID,
        visible: Sequence[ColumnElement[bool]],
        offset: int,
        limit: int,
    ) -> tuple[list[tuple[Connection, Profile]], int]:
        """The member's connections whose profile they may still see, newest first."""
        other = or_(
            and_(Connection.user_a_id == user_id, Connection.user_b_id == Profile.user_id),
            and_(Connection.user_b_id == user_id, Connection.user_a_id == Profile.user_id),
        )
        total = self.db.scalar(
            DiscoveryRepository.with_sections(select(func.count(Connection.id)))
            .join(Connection, other)
            .where(*visible)
        )
        rows = self.db.execute(
            DiscoveryRepository.with_sections(select(Connection, Profile))
            .join(Connection, other)
            .where(*visible)
            .order_by(Connection.created_at.desc(), Connection.id)
            .offset(offset)
            .limit(limit)
        ).all()
        return [(row[0], row[1]) for row in rows], total or 0


class ShortlistRepository(BaseRepository[ShortlistedProfile]):
    model = ShortlistedProfile

    def get_for(self, user_id: uuid.UUID, profile_id: uuid.UUID) -> ShortlistedProfile | None:
        return self.db.scalar(
            select(ShortlistedProfile).where(
                ShortlistedProfile.user_id == user_id,
                ShortlistedProfile.profile_id == profile_id,
            )
        )

    def count_for(self, user_id: uuid.UUID) -> int:
        return self.db.scalar(
            select(func.count(ShortlistedProfile.id)).where(ShortlistedProfile.user_id == user_id)
        )

    def save(self, user_id: uuid.UUID, profile_id: uuid.UUID, note: str | None) -> None:
        """Add the profile, or update its note when it is already there."""
        self.db.execute(
            insert(ShortlistedProfile)
            .values(id=uuid.uuid4(), user_id=user_id, profile_id=profile_id, note=note)
            .on_conflict_do_update(
                constraint="uq_shortlisted_profiles_pair",
                set_={"note": note, "updated_at": func.now()},
            )
        )

    def remove(self, user_id: uuid.UUID, profile_id: uuid.UUID) -> None:
        self.db.execute(
            delete(ShortlistedProfile).where(
                ShortlistedProfile.user_id == user_id,
                ShortlistedProfile.profile_id == profile_id,
            )
        )

    def listed(
        self,
        user_id: uuid.UUID,
        visible: Sequence[ColumnElement[bool]],
        offset: int,
        limit: int,
    ) -> tuple[list[tuple[ShortlistedProfile, Profile]], int]:
        join = ShortlistedProfile.profile_id == Profile.id
        conditions = [ShortlistedProfile.user_id == user_id, *visible]
        total = self.db.scalar(
            DiscoveryRepository.with_sections(select(func.count(ShortlistedProfile.id)))
            .join(ShortlistedProfile, join)
            .where(*conditions)
        )
        rows = self.db.execute(
            DiscoveryRepository.with_sections(select(ShortlistedProfile, Profile))
            .join(ShortlistedProfile, join)
            .where(*conditions)
            .order_by(ShortlistedProfile.created_at.desc(), ShortlistedProfile.id)
            .offset(offset)
            .limit(limit)
        ).all()
        return [(row[0], row[1]) for row in rows], total or 0


class BlockRepository(BaseRepository[BlockedUser]):
    model = BlockedUser

    def block(self, blocker: uuid.UUID, blocked: uuid.UUID) -> None:
        self.db.execute(
            insert(BlockedUser)
            .values(id=uuid.uuid4(), blocker_user_id=blocker, blocked_user_id=blocked)
            .on_conflict_do_nothing(constraint="uq_blocked_users_pair")
        )

    def unblock(self, blocker: uuid.UUID, blocked: uuid.UUID) -> None:
        self.db.execute(
            delete(BlockedUser).where(
                BlockedUser.blocker_user_id == blocker, BlockedUser.blocked_user_id == blocked
            )
        )

    def blocked_by(self, blocker: uuid.UUID, blocked: uuid.UUID) -> bool:
        return (
            self.db.scalar(
                select(BlockedUser.id).where(
                    BlockedUser.blocker_user_id == blocker,
                    BlockedUser.blocked_user_id == blocked,
                )
            )
            is not None
        )

    def listed(self, blocker: uuid.UUID) -> list[tuple[BlockedUser, Profile | None]]:
        rows = self.db.execute(
            select(BlockedUser, Profile)
            .outerjoin(Profile, Profile.user_id == BlockedUser.blocked_user_id)
            .where(BlockedUser.blocker_user_id == blocker)
            .order_by(BlockedUser.created_at.desc(), BlockedUser.id)
        ).all()
        return [(row[0], row[1]) for row in rows]


class ReportRepository(BaseRepository[UserReport]):
    model = UserReport

    def filed_since(self, reporter: uuid.UUID, since: datetime) -> int:
        return self.db.scalar(
            select(func.count(UserReport.id)).where(
                UserReport.reporter_user_id == reporter, UserReport.created_at >= since
            )
        )

    def open_report(self, reporter: uuid.UUID, reported: uuid.UUID) -> UserReport | None:
        return self.db.scalar(
            select(UserReport).where(
                UserReport.reporter_user_id == reporter,
                UserReport.reported_user_id == reported,
                UserReport.status == ReportStatus.OPEN,
            )
        )
