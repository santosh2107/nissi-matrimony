"""Platform settings: staff-set values over the configured defaults.

Read through `effective(db)`; never read `platform_settings` directly. Values are
checked against `registry.REGISTRY` on the way in, so a stored value is always one
the app can use.
"""

from typing import Any

from redis import Redis
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import ValidationException
from app.modules.matchmaking import cache
from app.modules.moderation import audit
from app.modules.moderation.audit import AuditAction
from app.modules.platform.models import PlatformSetting
from app.modules.platform.registry import MATCH_WEIGHTS, REGISTRY, SettingDef
from app.modules.platform.repository import SettingRepository
from app.modules.platform.schemas import AppConfig, SettingRead
from app.modules.users.models import User


def _stored(db: Session) -> dict[str, Any]:
    return SettingRepository(db).stored()


def effective(db: Session) -> dict[str, Any]:
    settings = get_settings()
    stored = _stored(db)
    return {
        key: stored[key] if key in stored else definition.default(settings)
        for key, definition in REGISTRY.items()
    }


def with_overrides(db: Session) -> Settings:
    """The configured settings with the staff-set matching values applied."""
    stored = _stored(db)
    overrides = {
        key: value
        for key, value in stored.items()
        if key in REGISTRY and REGISTRY[key].group == "matching"
    }
    settings = get_settings()
    return settings.model_copy(update=overrides) if overrides else settings


def _check(key: str, definition: SettingDef, value: Any) -> Any:
    if definition.kind is bool:
        if not isinstance(value, bool):
            raise ValidationException(f"{key} must be true or false")
        return value
    if definition.kind is int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValidationException(f"{key} must be a whole number")
        if definition.minimum is not None and value < definition.minimum:
            raise ValidationException(f"{key} must be at least {definition.minimum}")
        if definition.maximum is not None and value > definition.maximum:
            raise ValidationException(f"{key} must be at most {definition.maximum}")
        return value
    if not isinstance(value, str):
        raise ValidationException(f"{key} must be text")
    value = value.strip()
    if definition.max_length is not None and len(value) > definition.max_length:
        raise ValidationException(f"{key} must be at most {definition.max_length} characters")
    return value


class PlatformService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def listed(self) -> list[SettingRead]:
        settings = get_settings()
        stored = _stored(self.db)
        values = effective(self.db)
        return [
            SettingRead(
                key=key,
                group=definition.group,
                label=definition.label,
                type=definition.kind.__name__,
                value=values[key],
                default=definition.default(settings),
                minimum=definition.minimum,
                maximum=definition.maximum,
                max_length=definition.max_length,
                changed=key in stored,
                public=definition.public,
            )
            for key, definition in REGISTRY.items()
        ]

    def update(
        self, staff: User, changes: dict[str, Any], redis: Redis | None, ip: str | None
    ) -> list[SettingRead]:
        unknown = sorted(set(changes) - set(REGISTRY))
        if unknown:
            raise ValidationException(f"Unknown settings: {', '.join(unknown)}")
        checked = {key: _check(key, REGISTRY[key], value) for key, value in changes.items()}
        matching = checked.keys() & {k for k, d in REGISTRY.items() if d.group == "matching"}
        if matching:
            values = effective(self.db) | checked
            if not any(values[f"match_weight_{f}"] for f in MATCH_WEIGHTS):
                raise ValidationException("At least one match weight must be above 0")
        for key, value in checked.items():
            row = SettingRepository(self.db).get_for_update(key)
            if row is None:
                SettingRepository(self.db).add(
                    PlatformSetting(key=key, value=value, updated_by_user_id=staff.id)
                )
            else:
                row.value = value
                row.updated_by_user_id = staff.id
        audit.record(
            self.db,
            staff.id,
            AuditAction.SETTINGS_UPDATED,
            "settings",
            "platform",
            {"changed": checked},
            ip,
        )
        self.db.commit()
        if matching and redis is not None:
            cache.forget_all(redis)
        return self.listed()

    def app_config(self) -> AppConfig:
        values = effective(self.db)
        return AppConfig(
            **{key: values[key] for key, definition in REGISTRY.items() if definition.public}
        )
