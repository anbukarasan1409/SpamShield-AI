"""Settings, read from environment variables that start with SPAMSHIELD_."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, IPvAnyNetwork, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPOSITORY_ROOT = Path(__file__).resolve().parents[4]
_DEVELOPMENT_DATABASE_URL = "postgresql+psycopg://spamshield:spamshield@localhost:5432/spamshield"


class Settings(BaseSettings):
    """All configuration. docs/configuration.md describes each value."""

    model_config = SettingsConfigDict(env_prefix="SPAMSHIELD_", env_file=".env", extra="ignore")

    environment: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    log_format: Literal["json", "text"] = "json"

    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)
    trusted_proxies: list[IPvAnyNetwork] = []

    database_url: str = Field(default=_DEVELOPMENT_DATABASE_URL, repr=False)
    redis_url: str = Field(default="redis://localhost:6379/0", repr=False)

    docs_enabled: bool = True
    cors_origins: list[str] = []
    max_request_bytes: int = Field(default=262_144, gt=0)
    detection_requests_per_minute: int = Field(default=30, gt=0)

    model_path: Path = REPOSITORY_ROOT / "models" / "spamshield_model.joblib"

    @field_validator("cors_origins")
    @classmethod
    def _require_exact_origins(cls, origins: list[str]) -> list[str]:
        if any("*" in origin for origin in origins):
            raise ValueError("List each allowed origin in full; wildcards are not supported")
        return origins

    @model_validator(mode="after")
    def _require_explicit_production_database(self) -> Self:
        if self.environment == "production" and self.database_url == _DEVELOPMENT_DATABASE_URL:
            raise ValueError("Set SPAMSHIELD_DATABASE_URL in production")
        return self


@lru_cache
def get_settings() -> Settings:
    """Return the settings for this process."""
    return Settings()
