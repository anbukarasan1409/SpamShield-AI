"""Alembic environment. The database address comes from the application settings."""

from __future__ import annotations

from alembic import context

from spamshield.core.database import Base, get_engine
from spamshield.system import models as _system_models  # noqa: F401  (registers its tables)


def run_migrations() -> None:
    if context.is_offline_mode():
        context.configure(
            url=get_engine().url,
            target_metadata=Base.metadata,
            literal_binds=True,
            dialect_opts={"paramstyle": "named"},
        )
        with context.begin_transaction():
            context.run_migrations()
        return

    with get_engine().connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata, compare_server_default=True)
        with context.begin_transaction():
            context.run_migrations()


run_migrations()
