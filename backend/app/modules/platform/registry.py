"""The settings staff may change in the admin portal, and their limits.

Only keys listed here can be stored. A key without a stored value uses its default,
which for the matching settings is the environment's value, so a fresh install
behaves exactly as configured.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app.core.config import Settings


@dataclass(frozen=True)
class SettingDef:
    group: str
    label: str
    kind: type
    default: Callable[[Settings], Any]
    minimum: int | None = None
    maximum: int | None = None
    max_length: int | None = None
    # Sent to the mobile app without sign-in (GET /app-config).
    public: bool = False


def _env(name: str) -> Callable[[Settings], Any]:
    return lambda settings: getattr(settings, name)


def _const(value: Any) -> Callable[[Settings], Any]:
    return lambda _settings: value


MATCH_WEIGHTS = (
    "age",
    "basics",
    "location",
    "education",
    "profession",
    "lifestyle",
    "hobbies",
    "mutual",
)

REGISTRY: dict[str, SettingDef] = {
    **{
        f"match_weight_{factor}": SettingDef(
            "matching", f"Weight: {factor}", int, _env(f"match_weight_{factor}"), 0, 100
        )
        for factor in MATCH_WEIGHTS
    },
    "match_age_tolerance_years": SettingDef(
        "matching", "Age tolerance (years)", int, _env("match_age_tolerance_years"), 0, 10
    ),
    "match_daily_count": SettingDef(
        "matching", "Daily matches", int, _env("match_daily_count"), 1, 50
    ),
    "match_recommendation_count": SettingDef(
        "matching", "Recommendations kept", int, _env("match_recommendation_count"), 10, 500
    ),
    "banners_enabled": SettingDef(
        "features", "Show banners in the app", bool, _const(True), public=True
    ),
    "campaigns_enabled": SettingDef("features", "Allow push campaigns", bool, _const(True)),
    "maintenance_message": SettingDef(
        "app",
        "Notice shown at the top of the app (empty for none)",
        str,
        _const(""),
        max_length=200,
        public=True,
    ),
    "support_email": SettingDef(
        "app", "Support email", str, _const(""), max_length=254, public=True
    ),
    "support_phone": SettingDef(
        "app", "Support phone", str, _const(""), max_length=20, public=True
    ),
    "min_app_version": SettingDef(
        "app",
        "Oldest app version allowed (e.g. 1.2.0; empty for any)",
        str,
        _const(""),
        max_length=20,
        public=True,
    ),
}
