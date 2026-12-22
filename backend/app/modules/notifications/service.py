"""Telling members what happened, in the app and by push or email.

`notify` writes the in-app notice and queues its push and email in one transaction.
The same happening reported twice (a retried request, a repeated webhook) carries the
same key, and the database keeps one notice. A worker (`jobs.py deliver`) sends what
is queued, checking the member's choices and blocks again just before sending, and
retries failures on the NOTIFY_RETRY_MINUTES schedule.
"""

import logging
import math
import string
import uuid
from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import NotFoundException, ValidationException
from app.db.base import utc_now
from app.modules.auth.providers import get_sender
from app.modules.billing.repository import SubscriptionRepository
from app.modules.notifications import providers
from app.modules.notifications.models import (
    Channel,
    DeliveryStatus,
    DeviceToken,
    Notification,
    NotificationDeliveryLog,
    NotificationKind,
    NotificationPreference,
)
from app.modules.notifications.repository import (
    DeliveryRepository,
    DeviceRepository,
    NotificationRepository,
    PreferenceRepository,
    TemplateRepository,
)
from app.modules.notifications.schemas import (
    DeviceWrite,
    NotificationRead,
    PreferenceRead,
    PreferencesUpdate,
)
from app.modules.profiles.visibility import relation_between
from app.modules.users.models import RoleName, User, UserStatus

logger = logging.getLogger(__name__)


class _Fill(string.Formatter):
    """Fills `{name}` from the given values; an unknown name is left out, so a template
    edited by staff can never fail or show something it should not."""

    def get_value(self, key, args, kwargs):
        return kwargs.get(key, "")


_fill = _Fill()


def default_preference(kind: str) -> PreferenceRead:
    return PreferenceRead(
        kind=kind,
        in_app=True,
        push=True,
        email=kind in get_settings().notify_email_default_kinds,
    )


def preference_read(row: NotificationPreference | None, kind: str) -> PreferenceRead:
    if row is None:
        return default_preference(kind)
    return PreferenceRead(kind=kind, in_app=row.in_app, push=row.push, email=row.email)


def notification_read(notification: Notification) -> NotificationRead:
    return NotificationRead(
        id=notification.id,
        kind=notification.kind,
        title=notification.title,
        body=notification.body,
        deep_link=notification.deep_link,
        read=notification.read_at is not None,
        created_at=notification.created_at,
    )


def _can_receive(user: User | None) -> bool:
    return user is not None and user.status == UserStatus.ACTIVE and RoleName.MEMBER in user.roles


class NotificationService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.notifications = NotificationRepository(db)
        self.templates = TemplateRepository(db)
        self.preferences = PreferenceRepository(db)
        self.devices = DeviceRepository(db)
        self.deliveries = DeliveryRepository(db)

    # --- Creating notices ---------------------------------------------------------------

    def notify(
        self,
        user_id: uuid.UUID,
        kind: NotificationKind,
        dedupe_key: str,
        *,
        actor_id: uuid.UUID | None = None,
        values: dict[str, object] | None = None,
        unread_group: str | None = None,
    ) -> uuid.UUID | None:
        """Adds a notice and queues its push and email. Commits. Returns the notice's id,
        or None when nothing was added (a repeat, a block, or every channel turned off).

        `values` fill the template and must be ids or counts, never member details.
        `unread_group` skips the notice while an unread one with that key prefix exists,
        so ten messages in one chat make one notice.
        """
        user = self.db.get(User, user_id)
        if not _can_receive(user):
            return None
        if actor_id is not None and relation_between(self.db, user_id, actor_id).blocked:
            return None
        template = self.templates.get(str(kind))
        if template is None or not template.is_active:
            return None
        choice = preference_read(self.preferences.get_for(user_id, kind), kind)
        if not (choice.in_app or choice.push or choice.email):
            return None
        if unread_group and self.notifications.unread_with_prefix(user_id, unread_group):
            return None
        filled = {key: str(value) for key, value in (values or {}).items()}
        notification_id = self.notifications.insert_once(
            {
                "user_id": user_id,
                "kind": str(kind),
                "title": _fill.format(template.title, **filled)[:80],
                "body": _fill.format(template.body, **filled)[:240],
                "deep_link": _fill.format(template.deep_link, **filled)[:120],
                "actor_user_id": actor_id,
                "dedupe_key": dedupe_key[:120],
                "shown": choice.in_app,
            }
        )
        if notification_id is None:
            return None
        for channel, wanted in ((Channel.PUSH, choice.push), (Channel.EMAIL, choice.email)):
            if wanted:
                self.db.add(
                    NotificationDeliveryLog(notification_id=notification_id, channel=channel)
                )
        self.db.commit()
        return notification_id

    def remind_expiring(self) -> int:
        """Tells members whose paid membership ends within NOTIFY_EXPIRY_REMINDER_DAYS.
        Once per subscription, however often it runs."""
        now = utc_now()
        days = get_settings().notify_expiry_reminder_days
        sent = 0
        ending = SubscriptionRepository(self.db).memberships_ending(now, now + timedelta(days=days))
        for subscription in ending:
            left = max(1, math.ceil((subscription.ends_at - now) / timedelta(days=1)))
            if self.notify(
                subscription.user_id,
                NotificationKind.SUBSCRIPTION_EXPIRING,
                f"expiry:{subscription.id}",
                values={"days": left},
            ):
                sent += 1
        return sent

    # --- The member's notices -----------------------------------------------------------

    def listed(
        self, user: User, page: int, size: int, unread_only: bool
    ) -> tuple[list[NotificationRead], int]:
        size = min(size, get_settings().notifications_page_max)
        rows, total = self.notifications.listed(user.id, unread_only, (page - 1) * size, size)
        return [notification_read(row) for row in rows], total

    def unread_count(self, user: User) -> int:
        return self.notifications.unread_count(user.id)

    def mark_read(self, user: User, notification_id: uuid.UUID) -> NotificationRead:
        notification = self.notifications.own(user.id, notification_id)
        if notification is None:
            raise NotFoundException("Notification not found")
        if notification.read_at is None:
            notification.read_at = utc_now()
            self.db.commit()
        return notification_read(notification)

    def mark_all_read(self, user: User) -> int:
        marked = self.notifications.mark_all_read(user.id, utc_now())
        self.db.commit()
        return marked

    # --- Preferences --------------------------------------------------------------------

    def preference_list(self, user: User) -> list[PreferenceRead]:
        saved = self.preferences.for_user(user.id)
        return [preference_read(saved.get(kind), kind) for kind in NotificationKind]

    def update_preferences(self, user: User, data: PreferencesUpdate) -> list[PreferenceRead]:
        kinds = [item.kind for item in data.preferences]
        if len(set(kinds)) != len(kinds):
            raise ValidationException("Each kind may appear once")
        saved = self.preferences.for_user(user.id)
        for item in data.preferences:
            current = preference_read(saved.get(item.kind), item.kind)
            row = saved.get(item.kind)
            if row is None:
                row = self.preferences.add(
                    NotificationPreference(
                        user_id=user.id,
                        kind=str(item.kind),
                        in_app=current.in_app,
                        push=current.push,
                        email=current.email,
                    )
                )
            for channel in ("in_app", "push", "email"):
                value = getattr(item, channel)
                if value is not None:
                    setattr(row, channel, value)
        self.db.commit()
        return self.preference_list(user)

    # --- Devices ------------------------------------------------------------------------

    def device_list(self, user: User) -> list[DeviceToken]:
        return self.devices.for_user(user.id)

    def register_device(self, user: User, data: DeviceWrite) -> DeviceToken:
        """Registering a token again refreshes it. A token signed in on another account
        moves to this one, so a shared phone never gets the previous member's pushes."""
        now = utc_now()
        device = self.devices.by_token(data.token)
        if device is None:
            owned = self.devices.for_user(user.id)
            limit = get_settings().devices_per_member_max
            for stale in owned[limit - 1 :]:
                self.devices.delete(stale)
            device = self.devices.add(
                DeviceToken(user_id=user.id, token=data.token, platform=str(data.platform))
            )
        else:
            device.user_id = user.id
            device.platform = str(data.platform)
            device.last_seen_at = now
        self.db.commit()
        return device

    def remove_device(self, user: User, device_id: uuid.UUID) -> None:
        device = self.devices.get(device_id)
        if device is None or device.user_id != user.id:
            raise NotFoundException("Device not found")
        self.devices.delete(device)
        self.db.commit()

    # --- Delivery (the worker) ----------------------------------------------------------

    def deliver_due(self, limit: int | None = None) -> dict[str, int]:
        """Sends what is due, one log at a time, each in its own transaction."""
        counts = {status: 0 for status in DeliveryStatus}
        limit = limit or get_settings().notify_delivery_batch
        for log_id in self.deliveries.due_ids(utc_now(), limit):
            log = self.deliveries.claim(log_id)
            if log is None:
                continue
            self._attempt(log)
            counts[log.status] += 1
            self.db.commit()
        return counts

    def _skip(self, log: NotificationDeliveryLog, reason: str) -> None:
        log.status = DeliveryStatus.SKIPPED
        log.last_error = reason

    def _attempt(self, log: NotificationDeliveryLog) -> None:
        notification = self.notifications.get(log.notification_id)
        user = self.db.get(User, notification.user_id)
        if not _can_receive(user):
            return self._skip(log, "member_unavailable")
        choice = preference_read(
            self.preferences.get_for(user.id, notification.kind), notification.kind
        )
        if not getattr(choice, log.channel):
            return self._skip(log, "turned_off")
        actor = notification.actor_user_id
        if actor is not None and relation_between(self.db, user.id, actor).blocked:
            return self._skip(log, "blocked")
        if notification.read_at is not None:
            return self._skip(log, "already_read")
        log.attempts += 1
        try:
            sent = (
                self._send_push(user, notification)
                if log.channel == Channel.PUSH
                else (self._send_email(user, notification))
            )
        except providers.PushUnavailable:
            return self._skip(log, "push_disabled")
        except Exception as error:
            # The reason is the error's type only: messages can echo the payload.
            log.last_error = type(error).__name__[:200]
            retries = get_settings().notify_retry_minutes
            if log.attempts <= len(retries):
                log.next_attempt_at = utc_now() + timedelta(minutes=retries[log.attempts - 1])
            else:
                log.status = DeliveryStatus.FAILED
            logger.warning("Notification %s %s attempt failed", log.channel, log.id)
            return None
        if not sent:
            return self._skip(log, "no_address")
        log.status = DeliveryStatus.SENT
        log.sent_at = utc_now()
        log.last_error = None
        return None

    def _send_push(self, user: User, notification: Notification) -> bool:
        tokens = self.devices.tokens_for(user.id)
        if not tokens:
            return False
        provider = providers.current_push()
        message = providers.PushMessage(
            title=notification.title,
            body=notification.body,
            data={
                "notification_id": str(notification.id),
                "kind": notification.kind,
                "deep_link": notification.deep_link,
            },
        )
        delivered = 0
        failure: Exception | None = None
        for token in tokens:
            try:
                provider.send(token, message)
                delivered += 1
            except providers.InvalidToken:
                self.devices.remove_token(token)
            except providers.PushUnavailable:
                raise
            except Exception as error:
                failure = error
        if delivered:
            return True
        if failure is not None:
            raise failure
        return False

    def _send_email(self, user: User, notification: Notification) -> bool:
        if not user.email:
            return False
        body = f"{notification.body}\n\nOpen the Nissi Matrimony app to see more."
        get_sender(user.email).send(user.email, notification.title, body)
        return True
