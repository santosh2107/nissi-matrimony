"""Turns domain events into notices. Registered once by `app.main`.

Events arrive after the change is committed and carry ids only. Each handler works in
its own short session, so a failure here never touches the request that published it
(`app.core.events` logs it).
"""

import logging
from collections.abc import Callable
from contextlib import AbstractContextManager

from sqlalchemy.orm import Session

from app.core import events
from app.core.events import Event, EventName
from app.db.base import utc_now
from app.db.session import session_scope
from app.modules.notifications.models import NotificationKind
from app.modules.notifications.service import NotificationService

logger = logging.getLogger(__name__)

# Replaced in tests, so handlers see the test's own transaction.
open_session: Callable[[], AbstractContextManager[Session]] = session_scope


def _notify(
    event: Event, kind: NotificationKind, key: str, *, anonymous: bool = False, **options
) -> None:
    with open_session() as db:
        try:
            NotificationService(db).notify(
                event.subject_user_id,
                kind,
                key,
                actor_id=None if anonymous else event.actor_user_id,
                **options,
            )
        except Exception:
            db.rollback()
            raise


def interest_sent(event: Event) -> None:
    _notify(event, NotificationKind.INTEREST_RECEIVED, f"interest:{event.ids['interest_id']}")


def interest_accepted(event: Event) -> None:
    _notify(event, NotificationKind.INTEREST_ACCEPTED, f"accepted:{event.ids['interest_id']}")


def message_received(event: Event) -> None:
    conversation = event.ids["conversation_id"]
    _notify(
        event,
        NotificationKind.MESSAGE_RECEIVED,
        f"message:{conversation}:{event.ids['message_id']}",
        values={"conversation_id": conversation},
        unread_group=f"message:{conversation}:",
    )


def profile_viewed(event: Event) -> None:
    # One anonymous notice a day, whoever looked: views are never attributed.
    _notify(
        event,
        NotificationKind.PROFILE_VIEWED,
        f"views:{utc_now().date().isoformat()}",
        anonymous=True,
    )


def verification_decided(event: Event) -> None:
    kind = (
        NotificationKind.VERIFICATION_APPROVED
        if event.name == EventName.VERIFICATION_APPROVED
        else NotificationKind.VERIFICATION_REJECTED
    )
    # The actor is staff: their blocks do not apply, and they are never named.
    _notify(event, kind, f"verification:{event.ids['request_id']}", anonymous=True)


def payment_received(event: Event) -> None:
    _notify(
        event,
        NotificationKind.PAYMENT_RECEIVED,
        f"payment:{event.ids['payment_id']}",
        anonymous=True,
        values={"payment_id": event.ids["payment_id"]},
    )


SUBSCRIPTIONS = {
    EventName.INTEREST_SENT: interest_sent,
    EventName.INTEREST_ACCEPTED: interest_accepted,
    EventName.MESSAGE_RECEIVED_OFFLINE: message_received,
    EventName.PROFILE_VIEWED: profile_viewed,
    EventName.VERIFICATION_APPROVED: verification_decided,
    EventName.VERIFICATION_REJECTED: verification_decided,
    EventName.PAYMENT_RECEIVED: payment_received,
}


def register() -> None:
    for name, handler in SUBSCRIPTIONS.items():
        events.subscribe(name, handler)
