"""Shared fixtures. The suite uses its own database, Redis database and model directory."""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator
from pathlib import Path

# Set before the application is imported, because settings are read once per process.
_STATE = tempfile.TemporaryDirectory(prefix="spamshield-backend-tests-")
os.environ.setdefault(
    "SPAMSHIELD_DATABASE_URL",
    "postgresql+psycopg://spamshield:spamshield@localhost:5432/spamshield_test",
)
os.environ.setdefault("SPAMSHIELD_REDIS_URL", "redis://localhost:6379/15")
os.environ["SPAMSHIELD_ENVIRONMENT"] = "test"
os.environ["SPAMSHIELD_STATE_DIR"] = _STATE.name
os.environ["SPAMSHIELD_MODEL_PATH"] = str(Path(_STATE.name) / "absent.joblib")

import pytest
import redis
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import make_url
from sqlalchemy.orm import Session

from spamshield.core.config import Settings, get_settings
from spamshield.core.database import get_engine
from spamshield.main import create_app

BACKEND_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    database = make_url(get_settings().database_url).database or ""
    if not database.endswith("_test"):
        pytest.exit(f"Refusing to migrate {database!r}: the test database name must end in _test")
    return Config(BACKEND_ROOT / "alembic.ini")


@pytest.fixture(scope="session")
def migrated_database(alembic_config: Config) -> None:
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")


@pytest.fixture
def session(migrated_database: None) -> Iterator[Session]:
    """A session whose changes are rolled back after the test."""
    with get_engine().connect() as connection:
        transaction = connection.begin()
        with Session(connection, join_transaction_mode="create_savepoint") as active:
            yield active
        transaction.rollback()


@pytest.fixture
def clean_redis() -> Iterator[redis.Redis]:
    client = redis.Redis.from_url(get_settings().redis_url)
    for key in client.scan_iter("spamshield:*"):
        client.delete(key)
    yield client
    client.close()


@pytest.fixture
def settings() -> Settings:
    return get_settings()


@pytest.fixture
def client(migrated_database: None, clean_redis: redis.Redis) -> Iterator[TestClient]:
    with TestClient(create_app(), raise_server_exceptions=False) as active:
        yield active
