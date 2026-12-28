"""Settings must be safe by default and fail loudly in production."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from spamshield.core.config import Settings


def test_production_refuses_the_development_database_password(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SPAMSHIELD_DATABASE_URL")
    monkeypatch.setenv("SPAMSHIELD_ENVIRONMENT", "production")
    with pytest.raises(ValidationError, match="SPAMSHIELD_DATABASE_URL"):
        Settings(_env_file=None)


def test_production_accepts_an_explicit_database(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SPAMSHIELD_ENVIRONMENT", "production")
    monkeypatch.setenv("SPAMSHIELD_DATABASE_URL", "postgresql+psycopg://app:s3cret-value@db/app")
    assert Settings(_env_file=None).environment == "production"


def test_connection_strings_are_not_shown_when_settings_are_printed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SPAMSHIELD_DATABASE_URL", "postgresql+psycopg://app:s3cret-value@db/app")
    monkeypatch.setenv("SPAMSHIELD_REDIS_URL", "redis://:s3cret-value@cache/0")
    assert "s3cret-value" not in repr(Settings(_env_file=None))


def test_a_wildcard_origin_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SPAMSHIELD_CORS_ORIGINS", '["*"]')
    with pytest.raises(ValidationError, match="origin"):
        Settings(_env_file=None)


@pytest.mark.parametrize("value", ['["*"]', '["not-an-address"]', '["10.0.0.0/99"]'])
def test_trusted_proxies_must_be_addresses(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setenv("SPAMSHIELD_TRUSTED_PROXIES", value)
    with pytest.raises(ValidationError, match="trusted_proxies"):
        Settings(_env_file=None)
