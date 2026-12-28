"""A real worker process must take the scheduled task from Redis and write to PostgreSQL."""

from __future__ import annotations

import time
from datetime import UTC, datetime

import pytest
from celery.contrib.testing.worker import start_worker
from sqlalchemy import delete, func, select

from spamshield.core.database import session_scope
from spamshield.system.models import WorkerHeartbeat
from spamshield.worker import celery_app

pytestmark = pytest.mark.services


def test_the_scheduled_heartbeat_is_a_registered_task_that_expires() -> None:
    celery_app.loader.import_default_modules()
    (entry,) = celery_app.conf.beat_schedule.values()
    assert entry["task"] in celery_app.tasks
    assert entry["options"]["expires"] <= entry["schedule"]


def test_a_queued_heartbeat_reaches_the_database(migrated_database: None) -> None:
    with session_scope() as session:
        session.execute(delete(WorkerHeartbeat))
    started = datetime.now(UTC)
    (entry,) = celery_app.conf.beat_schedule.values()

    with start_worker(celery_app, pool="solo", perform_ping_check=False, shutdown_timeout=20):
        celery_app.send_task(entry["task"])
        for _ in range(100):
            with session_scope() as session:
                seen = session.scalar(select(func.max(WorkerHeartbeat.last_seen_at)))
            if seen:
                break
            time.sleep(0.1)

    with session_scope() as session:
        session.execute(delete(WorkerHeartbeat))
    assert seen is not None
    assert seen >= started
