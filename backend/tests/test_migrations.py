"""The migrations, not the models, define the database. They must agree and be reversible."""

from __future__ import annotations

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from spamshield.core.database import get_engine

pytestmark = pytest.mark.services


def test_models_and_migrations_agree(migrated_database: None, alembic_config: Config) -> None:
    command.check(alembic_config)


def test_every_migration_can_be_undone(migrated_database: None, alembic_config: Config) -> None:
    command.downgrade(alembic_config, "base")
    assert set(inspect(get_engine()).get_table_names()) == {"alembic_version"}
    command.upgrade(alembic_config, "head")
    assert "worker_heartbeats" in inspect(get_engine()).get_table_names()
