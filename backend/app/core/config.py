from functools import lru_cache
from typing import Literal, Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Marks the example secret in .env.example, which must never reach a deployment.
# Partner preferences that can be made strict (matchmaking.scoring.MustHave).
MATCH_MUST_HAVE_CHOICES = (
    "age",
    "height",
    "marital_status",
    "religion",
    "mother_tongue",
    "location",
    "diet",
)
EXAMPLE_SECRET_PREFIX = "local-only-"
# Yes/no plan features the free tier may be given (billing.models.Feature).
FREE_FEATURE_CHOICES = ("advanced_search", "visibility_boost", "chat", "contact_access")


def _csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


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

    # Matchmaking (Sprint 5). Weights are relative: a score divides by the weights of
    # the factors that could be compared, so they need not add up to 100.
    match_weight_age: int = Field(default=15, ge=0, alias="MATCH_WEIGHT_AGE")
    match_weight_basics: int = Field(default=10, ge=0, alias="MATCH_WEIGHT_BASICS")
    match_weight_location: int = Field(default=15, ge=0, alias="MATCH_WEIGHT_LOCATION")
    match_weight_education: int = Field(default=10, ge=0, alias="MATCH_WEIGHT_EDUCATION")
    match_weight_profession: int = Field(default=10, ge=0, alias="MATCH_WEIGHT_PROFESSION")
    match_weight_lifestyle: int = Field(default=15, ge=0, alias="MATCH_WEIGHT_LIFESTYLE")
    match_weight_hobbies: int = Field(default=10, ge=0, alias="MATCH_WEIGHT_HOBBIES")
    match_weight_mutual: int = Field(default=15, ge=0, alias="MATCH_WEIGHT_MUTUAL")
    # Ages this many years outside the preferred range still count half.
    match_age_tolerance_years: int = Field(default=2, ge=0, alias="MATCH_AGE_TOLERANCE_YEARS")
    # Preferences that exclude a profile outright, unless the member chooses otherwise.
    # Comma-separated; see match_default_must_have below.
    match_default_must_have_csv: str = Field(
        default="marital_status,religion", alias="MATCH_DEFAULT_MUST_HAVE"
    )
    # Also leave out profiles whose own must-haves the member does not meet.
    match_respect_their_must_have: bool = Field(default=True, alias="MATCH_RESPECT_THEIR_MUST_HAVE")
    match_candidate_pool: int = Field(default=1000, ge=1, alias="MATCH_CANDIDATE_POOL")
    match_recommendation_count: int = Field(default=100, ge=1, alias="MATCH_RECOMMENDATION_COUNT")
    match_refresh_minutes: int = Field(default=60, ge=1, alias="MATCH_REFRESH_MINUTES")
    match_daily_count: int = Field(default=10, ge=1, alias="MATCH_DAILY_COUNT")
    match_daily_repeat_days: int = Field(default=14, ge=0, alias="MATCH_DAILY_REPEAT_DAYS")
    # Daily matches change at midnight in this offset from UTC (India: 330).
    match_day_utc_offset_minutes: int = Field(default=330, alias="MATCH_DAY_UTC_OFFSET_MINUTES")

    # --- Interests and connections ---
    # Interests a member may send in any 24 hours; 0 means no limit. Plans (Sprint 9)
    # will give paying members their own limit.
    interest_daily_limit: int = Field(default=10, ge=0, alias="INTEREST_DAILY_LIMIT")
    # After an interest is declined, the sender waits this long to send another.
    interest_resend_after_days: int = Field(default=30, ge=0, alias="INTEREST_RESEND_AFTER_DAYS")
    shortlist_max: int = Field(default=200, ge=1, alias="SHORTLIST_MAX")
    # Reports a member may file in any 24 hours, against misuse of reporting.
    report_daily_limit: int = Field(default=10, ge=1, alias="REPORT_DAILY_LIMIT")

    # --- Chat ---
    chat_message_max_length: int = Field(default=2000, ge=1, alias="CHAT_MESSAGE_MAX_LENGTH")
    chat_messages_per_minute: int = Field(default=30, ge=1, alias="CHAT_MESSAGES_PER_MINUTE")
    chat_history_page_max: int = Field(default=100, ge=1, alias="CHAT_HISTORY_PAGE_MAX")
    # Attachments are checked by a scanner before they are kept. `none` is a
    # development mock that accepts everything and is refused when deployed;
    # `disabled` turns attachments off.
    chat_attachment_scanner: Literal["none", "disabled"] = Field(
        default="none", alias="CHAT_ATTACHMENT_SCANNER"
    )
    chat_attachment_max_bytes: int = Field(
        default=10_000_000, ge=1, alias="CHAT_ATTACHMENT_MAX_BYTES"
    )
    chat_attachments_per_hour: int = Field(default=20, ge=0, alias="CHAT_ATTACHMENTS_PER_HOUR")
    chat_image_max_dimension: int = Field(default=1600, ge=64, alias="CHAT_IMAGE_MAX_DIMENSION")
    # A member counts as online while a device keeps its chat connection alive.
    chat_presence_ttl_seconds: int = Field(default=70, ge=10, alias="CHAT_PRESENCE_TTL_SECONDS")
    # A chat connection must sign in within this many seconds.
    chat_auth_timeout_seconds: int = Field(default=10, ge=1, alias="CHAT_AUTH_TIMEOUT_SECONDS")

    # --- Verification, moderation and retention ---
    # Encrypts identity documents at rest. Any long random string; keep it apart from
    # JWT_SECRET and back it up: documents cannot be read without it.
    verification_encryption_key: SecretStr = Field(
        alias="VERIFICATION_ENCRYPTION_KEY", min_length=32
    )
    verification_document_max_bytes: int = Field(
        default=8_000_000, ge=1, alias="VERIFICATION_DOCUMENT_MAX_BYTES"
    )
    verification_image_max_dimension: int = Field(
        default=2400, ge=300, alias="VERIFICATION_IMAGE_MAX_DIMENSION"
    )
    verification_submissions_per_day: int = Field(
        default=3, ge=1, alias="VERIFICATION_SUBMISSIONS_PER_DAY"
    )
    # Staff links to a document stop working after this many seconds.
    verification_url_ttl_seconds: int = Field(
        default=120, ge=10, alias="VERIFICATION_URL_TTL_SECONDS"
    )
    # Documents are deleted this many days after staff decide; the decision is kept.
    verification_document_retention_days: int = Field(
        default=30, ge=0, alias="VERIFICATION_DOCUMENT_RETENTION_DAYS"
    )
    # A member reported by this many different members is flagged for staff.
    report_flag_threshold: int = Field(default=3, ge=1, alias="REPORT_FLAG_THRESHOLD")
    # Messages staff may read when handling a conversation report (every read is logged).
    moderation_conversation_messages: int = Field(
        default=50, ge=0, alias="MODERATION_CONVERSATION_MESSAGES"
    )
    # A closed account's data is erased this many days after the request.
    account_erasure_after_days: int = Field(default=30, ge=0, alias="ACCOUNT_ERASURE_AFTER_DAYS")

    # --- Membership plans and payments (Sprint 9) ---
    # Paid plans and their prices are set by staff in the admin panel. The free tier is
    # configured here: its daily interests are INTEREST_DAILY_LIMIT, and it gets the
    # yes/no features listed in FREE_PLAN_FEATURES.
    free_plan_features_csv: str = Field(default="chat,contact_access", alias="FREE_PLAN_FEATURES")
    # Search filters that need the advanced_search feature.
    advanced_search_filters_csv: str = Field(
        default="income_ranges,diets,smoking,drinking", alias="ADVANCED_SEARCH_FILTERS"
    )
    # Durations, in months, that staff may price a plan for.
    plan_durations_csv: str = Field(default="1,3,12", alias="PLAN_DURATIONS")
    # "mock" is a development mock that pretends to take payments and is refused when
    # deployed; "disabled" turns purchases off.
    payment_provider: Literal["mock", "razorpay", "disabled"] = Field(
        default="mock", alias="PAYMENT_PROVIDER"
    )
    payment_currency: str = Field(
        default="INR", min_length=3, max_length=3, alias="PAYMENT_CURRENCY"
    )
    # The provider's smallest charge (Razorpay: 100 paise). A coupon cannot go below it.
    payment_min_amount_paise: int = Field(default=100, ge=1, alias="PAYMENT_MIN_AMOUNT_PAISE")
    payment_order_ttl_minutes: int = Field(default=30, ge=1, alias="PAYMENT_ORDER_TTL_MINUTES")
    payment_orders_per_hour: int = Field(default=10, ge=1, alias="PAYMENT_ORDERS_PER_HOUR")
    razorpay_key_id: str = Field(default="", alias="RAZORPAY_KEY_ID")
    razorpay_key_secret: SecretStr = Field(default=SecretStr(""), alias="RAZORPAY_KEY_SECRET")
    razorpay_webhook_secret: SecretStr = Field(
        default=SecretStr(""), alias="RAZORPAY_WEBHOOK_SECRET"
    )
    razorpay_api_base: str = Field(default="https://api.razorpay.com/v1", alias="RAZORPAY_API_BASE")
    payment_provider_timeout_seconds: int = Field(
        default=15, ge=1, alias="PAYMENT_PROVIDER_TIMEOUT_SECONDS"
    )
    invoice_prefix: str = Field(default="NM-INV", alias="INVOICE_PREFIX")
    # Prices include this tax; invoices show the tax part.
    invoice_tax_percent: int = Field(default=18, ge=0, le=100, alias="INVOICE_TAX_PERCENT")

    # --- Dashboard and notifications (Sprint 10) ---
    # "console" is a development mock that logs that a push was sent (never its text)
    # and is refused when deployed; "fcm" sends through Firebase Cloud Messaging;
    # "disabled" sends no pushes. In-app notices work whatever is chosen.
    push_provider: Literal["console", "fcm", "disabled"] = Field(
        default="console", alias="PUSH_PROVIDER"
    )
    fcm_project_id: str = Field(default="", alias="FCM_PROJECT_ID")
    # Path to the Firebase service-account JSON file; keep it out of the repository.
    fcm_service_account_file: str = Field(default="", alias="FCM_SERVICE_ACCOUNT_FILE")
    push_timeout_seconds: int = Field(default=10, ge=1, alias="PUSH_TIMEOUT_SECONDS")
    # Kinds that send an email unless the member turns it off; others start with email off.
    notify_email_default_kinds_csv: str = Field(
        default="verification_approved,verification_rejected,payment_received,"
        "subscription_expiring",
        alias="NOTIFY_EMAIL_DEFAULT_KINDS",
    )
    # Minutes to wait before each retry of a push or email; then it is marked failed.
    notify_retry_minutes_csv: str = Field(default="1,5,30", alias="NOTIFY_RETRY_MINUTES")
    notify_delivery_batch: int = Field(default=100, ge=1, alias="NOTIFY_DELIVERY_BATCH")
    # Members are reminded this many days before a paid plan ends.
    notify_expiry_reminder_days: int = Field(default=3, ge=1, alias="NOTIFY_EXPIRY_REMINDER_DAYS")
    notifications_page_max: int = Field(default=50, ge=1, alias="NOTIFICATIONS_PAGE_MAX")
    devices_per_member_max: int = Field(default=10, ge=1, alias="DEVICES_PER_MEMBER_MAX")
    # The dashboard counts profile views over this many days.
    dashboard_views_days: int = Field(default=30, ge=1, alias="DASHBOARD_VIEWS_DAYS")

    # --- Admin portal (Sprint 11) ---
    # "Active members" on the staff dashboard: signed in within this many days.
    analytics_active_days: int = Field(default=30, ge=1, alias="ANALYTICS_ACTIVE_DAYS")
    # A CSV export stops at this many rows; narrow the dates for more.
    export_max_rows: int = Field(default=50_000, ge=1, alias="EXPORT_MAX_ROWS")
    # Members told per transaction when a push campaign is sent.
    campaign_send_batch: int = Field(default=500, ge=1, alias="CAMPAIGN_SEND_BATCH")

    @property
    def notify_email_default_kinds(self) -> list[str]:
        return _csv(self.notify_email_default_kinds_csv)

    @property
    def notify_retry_minutes(self) -> list[int]:
        return [int(item) for item in _csv(self.notify_retry_minutes_csv)]

    @property
    def free_plan_features(self) -> list[str]:
        return _csv(self.free_plan_features_csv)

    @property
    def advanced_search_filters(self) -> list[str]:
        return _csv(self.advanced_search_filters_csv)

    @property
    def plan_durations(self) -> list[int]:
        return [int(item) for item in _csv(self.plan_durations_csv)]

    @property
    def match_default_must_have(self) -> list[str]:
        return [
            item.strip() for item in self.match_default_must_have_csv.split(",") if item.strip()
        ]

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
        unknown = set(self.match_default_must_have) - set(MATCH_MUST_HAVE_CHOICES)
        if unknown:
            raise ValueError(
                f"MATCH_DEFAULT_MUST_HAVE has unknown entries: {', '.join(sorted(unknown))}"
            )
        unknown = set(self.free_plan_features) - set(FREE_FEATURE_CHOICES)
        if unknown:
            raise ValueError(
                f"FREE_PLAN_FEATURES has unknown entries: {', '.join(sorted(unknown))}"
            )
        if not self.plan_durations_csv.replace(",", "").replace(" ", "").isdigit() or any(
            months < 1 for months in self.plan_durations
        ):
            raise ValueError("PLAN_DURATIONS must list whole months, such as 1,3,12")
        if not self.notify_retry_minutes_csv.replace(",", "").replace(" ", "").isdigit():
            raise ValueError("NOTIFY_RETRY_MINUTES must list whole minutes, such as 1,5,30")
        if self.push_provider == "fcm" and not (
            self.fcm_project_id and self.fcm_service_account_file
        ):
            raise ValueError("PUSH_PROVIDER=fcm needs FCM_PROJECT_ID and FCM_SERVICE_ACCOUNT_FILE")
        if self.payment_provider == "razorpay" and not (
            self.razorpay_key_id
            and self.razorpay_key_secret.get_secret_value()
            and self.razorpay_webhook_secret.get_secret_value()
        ):
            raise ValueError(
                "PAYMENT_PROVIDER=razorpay needs RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET and "
                "RAZORPAY_WEBHOOK_SECRET"
            )
        if self.is_deployed:
            if self.payment_provider == "mock":
                raise ValueError(
                    "PAYMENT_PROVIDER=mock is a development mock; configure a real provider "
                    "or set it to disabled in staging and production"
                )
            if self.push_provider == "console":
                raise ValueError(
                    "PUSH_PROVIDER=console is a development mock; configure fcm or set it "
                    "to disabled in staging and production"
                )
            if self.debug:
                raise ValueError("APP_DEBUG must be false in staging and production")
            if not self.cors_allow_origins or "*" in self.cors_allow_origins:
                raise ValueError(
                    "CORS_ALLOW_ORIGINS must list explicit origins in staging and production"
                )
            if self.jwt_secret.get_secret_value().startswith(EXAMPLE_SECRET_PREFIX):
                raise ValueError("JWT_SECRET must not be the example value")
            if self.verification_encryption_key.get_secret_value().startswith(
                EXAMPLE_SECRET_PREFIX
            ):
                raise ValueError("VERIFICATION_ENCRYPTION_KEY must not be the example value")
            if (
                self.verification_encryption_key.get_secret_value()
                == self.jwt_secret.get_secret_value()
            ):
                raise ValueError("VERIFICATION_ENCRYPTION_KEY must differ from JWT_SECRET")
            if self.chat_attachment_scanner == "none":
                raise ValueError(
                    "CHAT_ATTACHMENT_SCANNER=none is a development mock; configure a "
                    "scanner or set it to disabled in staging and production"
                )
            if "console" in (self.sms_provider, self.email_provider):
                raise ValueError(
                    "SMS_PROVIDER and EMAIL_PROVIDER must be real providers in staging and "
                    "production; console is a development mock"
                )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
