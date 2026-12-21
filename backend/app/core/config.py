from functools import lru_cache
from typing import Literal, Self

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All runtime configuration, sourced from environment variables / .env.

    Nothing here is hardcoded: every value has an explicit env var and no
    secret defaults to a usable value in a non-local environment.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = Field(default="Nissi Matrimonial API", alias="APP_NAME")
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

    @property
    def cors_allow_origins(self) -> list[str]:
        origins = self.cors_allow_origins_csv.split(",")
        return [origin.strip() for origin in origins if origin.strip()]

    @model_validator(mode="after")
    def reject_unsafe_deployment(self) -> Self:
        """Fail at startup rather than run a deployed environment with local defaults."""
        if self.environment in ("staging", "production"):
            if self.debug:
                raise ValueError("APP_DEBUG must be false in staging and production")
            if not self.cors_allow_origins or "*" in self.cors_allow_origins:
                raise ValueError(
                    "CORS_ALLOW_ORIGINS must list explicit origins in staging and production"
                )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
