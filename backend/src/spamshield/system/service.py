"""Component checks and worker heartbeats."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

import redis
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from spamshield.core.database import get_engine
from spamshield.core.health import Component, ComponentStatus
from spamshield.core.rate_limit import get_redis
from spamshield.system.models import WorkerHeartbeat

HEARTBEAT_INTERVAL = timedelta(seconds=30)
_HEARTBEAT_TIMEOUT = HEARTBEAT_INTERVAL * 3
_HEARTBEAT_RETENTION = timedelta(days=1)

logger = logging.getLogger(__name__)


def check_database() -> Component:
    try:
        with get_engine().connect() as connection:
            connection.execute(select(1))
        status = ComponentStatus.OK
    except SQLAlchemyError:
        logger.warning("Database check failed", exc_info=True)
        status = ComponentStatus.UNAVAILABLE
    return Component(name="database", status=status, required=True)


def check_redis() -> Component:
    """Redis is not required: rate limits fall back to counting in each process."""
    try:
        get_redis().ping()
        status = ComponentStatus.OK
    except redis.RedisError:
        logger.warning("Redis check failed", exc_info=True)
        status = ComponentStatus.UNAVAILABLE
    return Component(name="redis", status=status, required=False)


def check_worker() -> Component:
    try:
        with Session(get_engine()) as session:
            status = worker_status(session, datetime.now(UTC))
    except SQLAlchemyError:
        status = ComponentStatus.UNAVAILABLE
    return Component(name="worker", status=status, required=False)


def worker_status(session: Session, now: datetime) -> ComponentStatus:
    last_seen = session.scalar(select(func.max(WorkerHeartbeat.last_seen_at)))
    if last_seen is None or now - last_seen > _HEARTBEAT_TIMEOUT:
        return ComponentStatus.UNAVAILABLE
    return ComponentStatus.OK


def record_heartbeat(session: Session, worker_name: str, now: datetime) -> None:
    """Note that a worker is running, and forget workers that have been gone for a day."""
    statement = insert(WorkerHeartbeat).values(worker_name=worker_name, last_seen_at=now)
    session.execute(
        statement.on_conflict_do_update(
            index_elements=[WorkerHeartbeat.worker_name],
            set_={"last_seen_at": statement.excluded.last_seen_at},
        )
    )
    session.execute(delete(WorkerHeartbeat).where(WorkerHeartbeat.last_seen_at < now - _HEARTBEAT_RETENTION))
