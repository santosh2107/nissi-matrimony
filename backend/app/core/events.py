"""In-process domain events, published after the change is committed.

Modules publish what happened; others subscribe. Notifications
(`app.modules.notifications.handlers`) subscribe here to tell members. A failing
handler is logged and never undoes the change that was already committed.
"""

import logging
import uuid
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum

logger = logging.getLogger(__name__)


class EventName(StrEnum):
    INTEREST_SENT = "interest.sent"
    INTEREST_ACCEPTED = "interest.accepted"
    INTEREST_REJECTED = "interest.rejected"
    INTEREST_WITHDRAWN = "interest.withdrawn"
    PROFILE_REPORTED = "profile.reported"
    # A message for a member with no live chat connection: a push may follow.
    MESSAGE_RECEIVED_OFFLINE = "message.received_offline"
    CONVERSATION_REPORTED = "conversation.reported"
    # The viewer is the actor; notices about views never name them.
    PROFILE_VIEWED = "profile.viewed"
    # Staff decisions: the actor is the staff member, the subject the member.
    VERIFICATION_APPROVED = "verification.approved"
    VERIFICATION_REJECTED = "verification.rejected"
    # The member is both actor and subject.
    PAYMENT_RECEIVED = "payment.received"


@dataclass(frozen=True)
class Event:
    """Only ids: handlers load what they need, so no member data travels in events."""

    name: EventName
    actor_user_id: uuid.UUID
    subject_user_id: uuid.UUID
    ids: dict[str, uuid.UUID] = field(default_factory=dict)


Handler = Callable[[Event], None]
_handlers: dict[EventName, list[Handler]] = defaultdict(list)


def subscribe(name: EventName, handler: Handler) -> None:
    if handler not in _handlers[name]:
        _handlers[name].append(handler)


def unsubscribe(name: EventName, handler: Handler) -> None:
    if handler in _handlers[name]:
        _handlers[name].remove(handler)


def publish(event: Event) -> None:
    logger.info("event %s", event.name)
    for handler in list(_handlers[event.name]):
        try:
            handler(event)
        except Exception:
            logger.exception("Handler for %s failed", event.name)
