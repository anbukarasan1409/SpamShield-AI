"""Background tasks owned by the system module."""

from __future__ import annotations

from datetime import UTC, datetime

from celery import Task, shared_task

from spamshield.core.database import session_scope
from spamshield.system.service import record_heartbeat


@shared_task(name="system.heartbeat", bind=True)  # type: ignore[untyped-decorator]
def heartbeat(self: Task) -> None:
    """Record that this worker can receive tasks and reach the database."""
    with session_scope() as session:
        record_heartbeat(session, self.request.hostname, datetime.now(UTC))
