"""What a member's membership lets them do: the one place that decides it.

A member has the free tier's features plus those of every paid subscription that is
valid now. A subscription is valid from `starts_at` until `ends_at` while it is
active; nothing has to run for it to expire. Entitlements are separate from roles,
and they never override another member's privacy settings or consent: callers check
those first (see connections.eligibility).
"""

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import ColumnElement, exists, false, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ForbiddenException
from app.db.base import utc_now
from app.modules.billing.models import (
    LIMIT_FEATURES,
    Feature,
    SubscriptionStatus,
    UserSubscription,
)

PLAN_REQUIRED = "PLAN_REQUIRED"


@dataclass(frozen=True)
class Entitlements:
    advanced_search: bool
    visibility_boost: bool
    chat: bool
    contact_access: bool
    # Interests in any 24 hours; 0 means no limit.
    interests_per_day: int
    premium: bool

    def has(self, feature: Feature) -> bool:
        return bool(getattr(self, feature.value))

    def as_features(self) -> dict[str, Any]:
        return {feature.value: getattr(self, feature.value) for feature in Feature}


def free_tier() -> Entitlements:
    settings = get_settings()
    free = set(settings.free_plan_features)
    return Entitlements(
        advanced_search=Feature.ADVANCED_SEARCH in free,
        visibility_boost=Feature.VISIBILITY_BOOST in free,
        chat=Feature.CHAT in free,
        contact_access=Feature.CONTACT_ACCESS in free,
        interests_per_day=settings.interest_daily_limit,
        premium=False,
    )


def _higher_limit(first: int, second: int) -> int:
    return 0 if 0 in (first, second) else max(first, second)


def merge(base: Entitlements, features: dict[str, Any]) -> Entitlements:
    """`base` widened by a plan's features; a plan never takes anything away."""
    values: dict[str, Any] = {}
    for feature in Feature:
        current = getattr(base, feature.value)
        given = features.get(feature.value)
        if given is None:
            values[feature.value] = current
        elif feature in LIMIT_FEATURES:
            values[feature.value] = _higher_limit(current, int(given))
        else:
            values[feature.value] = current or bool(given)
    return Entitlements(**values, premium=True)


def _valid_at(now: datetime) -> list[ColumnElement[bool]]:
    return [
        UserSubscription.status == SubscriptionStatus.ACTIVE,
        UserSubscription.starts_at <= now,
        UserSubscription.ends_at > now,
    ]


def valid_subscriptions(
    db: Session, user_id: uuid.UUID, now: datetime | None = None
) -> list[UserSubscription]:
    now = now or utc_now()
    return list(
        db.scalars(
            select(UserSubscription)
            .where(UserSubscription.user_id == user_id, *_valid_at(now))
            .order_by(UserSubscription.ends_at)
        )
    )


def for_user(db: Session, user_id: uuid.UUID, now: datetime | None = None) -> Entitlements:
    result = free_tier()
    for subscription in valid_subscriptions(db, user_id, now):
        result = merge(result, subscription.features)
    return result


def require(db: Session, user_id: uuid.UUID, feature: Feature, message: str) -> None:
    if not for_user(db, user_id).has(feature):
        raise ForbiddenException(message, code=PLAN_REQUIRED)


def boosted(user_id_column, now: datetime | None = None) -> ColumnElement[bool]:
    """Whether the member owning `user_id_column` has a valid plan with a visibility
    boost. Used to order search results."""
    now = now or utc_now()
    if Feature.VISIBILITY_BOOST in get_settings().free_plan_features:
        # Everyone has it, so it changes nothing.
        return false()
    return exists(
        select(1).where(
            UserSubscription.user_id == user_id_column,
            *_valid_at(now),
            UserSubscription.features[Feature.VISIBILITY_BOOST.value].as_boolean(),
        )
    )


def advanced_filters_used(filters) -> list[str]:
    """The advanced search filters that `filters` (discovery.SearchFilters) sets."""
    defaults = type(filters).model_fields
    used = []
    for name in get_settings().advanced_search_filters:
        if name not in defaults:
            raise ValueError(f"ADVANCED_SEARCH_FILTERS names an unknown filter: {name}")
        if getattr(filters, name) != defaults[name].default:
            used.append(name)
    return used


def require_search_filters(db: Session, user_id: uuid.UUID, filters) -> None:
    if advanced_filters_used(filters):
        require(
            db,
            user_id,
            Feature.ADVANCED_SEARCH,
            "Upgrade your membership to use these search filters",
        )
