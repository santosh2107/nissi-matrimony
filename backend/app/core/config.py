from functools import lru_cache
from typing import Literal, Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Marks the example secret in .env.example, which must never reach a deployment.
EXAMPLE_SECRET_PREFIX = "local-only-"


class Settings(BaseSettings):
    """All runtime configuration, sourced from environment variables / .env.

    Nothing here is hardcoded: every value has an explicit env var and no
    secret defaults to a usable value in a non-local environment.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = Field(default="Nissi Matrimony API", alias="APP_NAME")
    environment: Literal["local", "test", "staging", "production"] = Field(
        default="local", alias="APP_ENV"
    )
    debug: bool = Field(default=False, alias="APP_DEBUG")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    api_v1_prefix: str = Field(default="/api/v1", alias="API_V1_PREFIX")
    # Raw comma-separated string from the env; see cors_allow_origins below.
    # pydantic-settings would otherwise try to JSON-decode a list-typed field.
    cors_allow_origins_csv: str = Field(default="", alias="CORS_ALLOW_ORIGINS")

    database_url: str = Field(alias="DATABASE_URL")
    redis_url: str = Field(alias="REDIS_URL")

    # Signs access tokens and keys the hashes of OTPs and login identifiers.
    jwt_secret: SecretStr = Field(alias="JWT_SECRET", min_length=32)
    access_token_ttl_seconds: int = Field(default=900, alias="ACCESS_TOKEN_TTL_SECONDS")
    refresh_token_ttl_days: int = Field(default=30, alias="REFRESH_TOKEN_TTL_DAYS")
    refresh_reuse_grace_seconds: int = Field(default=10, alias="REFRESH_REUSE_GRACE_SECONDS")
    staff_session_ttl_hours: int = Field(default=12, alias="STAFF_SESSION_TTL_HOURS")

    otp_ttl_seconds: int = Field(default=300, alias="OTP_TTL_SECONDS")
    otp_max_attempts: int = Field(default=5, alias="OTP_MAX_ATTEMPTS")
    otp_max_sends: int = Field(default=4, alias="OTP_MAX_SENDS")
    otp_resend_cooldown_seconds: int = Field(default=30, alias="OTP_RESEND_COOLDOWN_SECONDS")
    otp_sends_per_identifier_per_hour: int = Field(
        default=8, alias="OTP_SENDS_PER_IDENTIFIER_PER_HOUR"
    )
    # Generous, because many Indian mobile users share one carrier address.
    otp_sends_per_ip_per_hour: int = Field(default=60, alias="OTP_SENDS_PER_IP_PER_HOUR")
    otp_verifications_per_ip_per_hour: int = Field(
        default=200, alias="OTP_VERIFICATIONS_PER_IP_PER_HOUR"
    )

    login_max_failures: int = Field(default=5, alias="LOGIN_MAX_FAILURES")
    login_max_failures_all_addresses: int = Field(
        default=20, alias="LOGIN_MAX_FAILURES_ALL_ADDRESSES"
    )
    login_lockout_seconds: int = Field(default=900, alias="LOGIN_LOCKOUT_SECONDS")

    # Business rules; client decisions are recorded in docs/sprint-tracker.md.
    min_age_male: int = Field(default=21, alias="MIN_AGE_MALE")
    min_age_female: int = Field(default=18, alias="MIN_AGE_FEMALE")
    default_phone_region: str = Field(default="IN", alias="DEFAULT_PHONE_REGION")
    terms_version: str = Field(default="draft-1", alias="TERMS_VERSION")
    privacy_version: str = Field(default="draft-1", alias="PRIVACY_VERSION")

    # "console" is a development mock that prints codes to the server log.
    # "disabled" turns phone sign-in off until a real SMS provider is chosen.
    sms_provider: Literal["console", "disabled"] = Field(default="console", alias="SMS_PROVIDER")
    email_provider: Literal["console", "smtp"] = Field(default="console", alias="EMAIL_PROVIDER")
    email_from: str = Field(default="no-reply@localhost", alias="EMAIL_FROM")
    smtp_host: str = Field(default="", alias="SMTP_HOST")
    smtp_port: int = Field(default=587, alias="SMTP_PORT")
    smtp_username: str = Field(default="", alias="SMTP_USERNAME")
    smtp_password: SecretStr = Field(default=SecretStr(""), alias="SMTP_PASSWORD")
    google_client_id: str = Field(default="", alias="GOOGLE_CLIENT_ID")

    # Profiles. "manual" holds new and edited profiles for staff approval.
    profile_approval_mode: Literal["manual", "automatic"] = Field(
        default="manual", alias="PROFILE_APPROVAL_MODE"
    )
    profile_id_prefix: str = Field(default="NM", alias="PROFILE_ID_PREFIX")

    # Media. "local" keeps files on this server's disk, outside any public folder:
    # it needs a persistent, backed-up volume and suits a single API server.
    media_storage: Literal["local"] = Field(default="local", alias="MEDIA_STORAGE")
    media_root: str = Field(default="media", alias="MEDIA_ROOT")
    media_url_ttl_seconds: int = Field(default=600, alias="MEDIA_URL_TTL_SECONDS")
    photo_max_bytes: int = Field(default=8_000_000, alias="PHOTO_MAX_BYTES")
    photo_max_count: int = Field(default=6, alias="PHOTO_MAX_COUNT")
    photo_min_dimension: int = Field(default=300, alias="PHOTO_MIN_DIMENSION")
    photo_max_dimension: int = Field(default=1600, alias="PHOTO_MAX_DIMENSION")
    photo_thumbnail_dimension: int = Field(default=400, alias="PHOTO_THUMBNAIL_DIMENSION")
    photo_uploads_per_hour: int = Field(default=30, alias="PHOTO_UPLOADS_PER_HOUR")

    # Discovery (Sprint 4)
    discovery_opposite_gender_only: bool = Field(
        default=True, alias="DISCOVERY_OPPOSITE_GENDER_ONLY"
    )
    discovery_new_profile_days: int = Field(default=30, alias="DISCOVERY_NEW_PROFILE_DAYS")
    discovery_active_days: int = Field(default=7, alias="DISCOVERY_ACTIVE_DAYS")
    discovery_max_page_size: int = Field(default=50, alias="DISCOVERY_MAX_PAGE_SIZE")
    saved_searches_max: int = Field(default=10, alias="SAVED_SEARCHES_MAX")
    search_history_max: int = Field(default=20, alias="SEARCH_HISTORY_MAX")
    # How often signing in or refreshing a session updates "last active".
    last_active_interval_minutes: int = Field(default=10, alias="LAST_ACTIVE_INTERVAL_MINUTES")

    @property
    def cors_allow_origins(self) -> list[str]:
        origins = self.cors_allow_origins_csv.split(",")
        return [origin.strip() for origin in origins if origin.strip()]

    @property
    def is_deployed(self) -> bool:
        return self.environment in ("staging", "production")

    @model_validator(mode="after")
    def reject_unsafe_deployment(self) -> Self:
        """Fail at startup rather than run a deployed environment with local defaults."""
        if self.is_deployed:
            if self.debug:
                raise ValueError("APP_DEBUG must be false in staging and production")
            if not self.cors_allow_origins or "*" in self.cors_allow_origins:
                raise ValueError(
                    "CORS_ALLOW_ORIGINS must list explicit origins in staging and production"
                )
            if self.jwt_secret.get_secret_value().startswith(EXAMPLE_SECRET_PREFIX):
                raise ValueError("JWT_SECRET must not be the example value")
            if "console" in (self.sms_provider, self.email_provider):
                raise ValueError(
                    "SMS_PROVIDER and EMAIL_PROVIDER must be real providers in staging and "
                    "production; console is a development mock"
                )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
