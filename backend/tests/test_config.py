import pytest
from pydantic import ValidationError

from app.core.config import Settings


def make_settings(**overrides: str) -> Settings:
    values = {
        "APP_ENV": "production",
        "APP_DEBUG": "false",
        "CORS_ALLOW_ORIGINS": "https://admin.example.com",
        "DATABASE_URL": "postgresql+psycopg://u:p@db/app",
        "REDIS_URL": "redis://cache:6379/0",
        "JWT_SECRET": "x" * 40,
        "VERIFICATION_ENCRYPTION_KEY": "y" * 40,
        "EMAIL_PROVIDER": "smtp",
        "SMS_PROVIDER": "disabled",
        "CHAT_ATTACHMENT_SCANNER": "disabled",
        "PAYMENT_PROVIDER": "disabled",
        "PUSH_PROVIDER": "disabled",
    }
    return Settings(_env_file=None, **(values | overrides))


def test_valid_production_settings_are_accepted() -> None:
    assert make_settings().cors_allow_origins == ["https://admin.example.com"]


@pytest.mark.parametrize(
    "overrides",
    [
        {"APP_DEBUG": "true"},
        {"CORS_ALLOW_ORIGINS": ""},
        {"CORS_ALLOW_ORIGINS": "*"},
        {"APP_ENV": "prod"},
        {"JWT_SECRET": "too-short"},
        {"JWT_SECRET": "local-only-example-secret-change-me-0123456789"},
        {"SMS_PROVIDER": "console"},
        {"EMAIL_PROVIDER": "console"},
        {"CHAT_ATTACHMENT_SCANNER": "none"},
        {"PAYMENT_PROVIDER": "mock"},
        {"PUSH_PROVIDER": "console"},
        {"PUSH_PROVIDER": "fcm"},
        {"NOTIFY_RETRY_MINUTES": "1,soon"},
        {"VERIFICATION_ENCRYPTION_KEY": "short"},
        {"VERIFICATION_ENCRYPTION_KEY": "local-only-example-document-key-change-me-0123456789"},
        {"VERIFICATION_ENCRYPTION_KEY": "x" * 40},
    ],
)
def test_unsafe_or_unknown_environment_is_rejected(overrides: dict[str, str]) -> None:
    with pytest.raises(ValidationError):
        make_settings(**overrides)


def test_local_allows_debug_and_open_cors() -> None:
    settings = make_settings(APP_ENV="local", APP_DEBUG="true", CORS_ALLOW_ORIGINS="")
    assert settings.debug is True
