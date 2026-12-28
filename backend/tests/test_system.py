"""Health reporting, and the heartbeat that proves queue, worker and database work together."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from spamshield.core.health import Component, ComponentStatus, summarise
from spamshield.core.rate_limit import connect_redis
from spamshield.system import service
from spamshield.system.models import WorkerHeartbeat

pytestmark = pytest.mark.services
NOW = datetime(2026, 1, 2, 12, 0, tzinfo=UTC)


def test_liveness_does_not_depend_on_other_services(client: TestClient) -> None:
    response = client.get("/api/v1/system/health")
    assert response.status_code == 200
    assert response.json()["data"]["status"] == "ok"


def test_readiness_reports_each_component(client: TestClient) -> None:
    response = client.get("/api/v1/system/ready")
    components = {c["name"]: c["status"] for c in response.json()["data"]["components"]}
    assert response.status_code == 200
    assert components["database"] == "ok"
    assert components["redis"] == "ok"
    assert set(components) == {"database", "redis", "worker", "model"}


def test_readiness_fails_without_the_database_and_hides_why(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    broken = create_engine("postgresql+psycopg://nobody:hunter2@127.0.0.1:1/none")
    monkeypatch.setattr(service, "get_engine", lambda: broken)
    response = client.get("/api/v1/system/ready")
    broken.dispose()
    components = {c["name"]: c["status"] for c in response.json()["data"]["components"]}
    assert response.status_code == 503
    assert response.json()["data"]["status"] == "unavailable"
    assert components["database"] == "unavailable"
    assert "hunter2" not in response.text
    assert "127.0.0.1" not in response.text


def test_readiness_survives_without_redis(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    unreachable = connect_redis("redis://127.0.0.1:1/0")
    monkeypatch.setattr(service, "get_redis", lambda: unreachable)
    response = client.get("/api/v1/system/ready")
    unreachable.close()
    assert response.status_code == 200
    assert response.json()["data"]["status"] == "degraded"


@pytest.mark.parametrize(
    ("database", "worker", "expected"),
    [
        (ComponentStatus.OK, ComponentStatus.OK, "ok"),
        (ComponentStatus.OK, ComponentStatus.UNAVAILABLE, "degraded"),
        (ComponentStatus.UNAVAILABLE, ComponentStatus.OK, "unavailable"),
    ],
)
def test_only_required_components_decide_availability(
    database: ComponentStatus, worker: ComponentStatus, expected: str
) -> None:
    components = [
        Component(name="database", status=database, required=True),
        Component(name="worker", status=worker, required=False),
    ]
    assert summarise(components) == expected


def test_a_heartbeat_updates_one_row_per_worker(session: Session) -> None:
    service.record_heartbeat(session, "worker-a", NOW)
    service.record_heartbeat(session, "worker-a", NOW + timedelta(seconds=30))
    service.record_heartbeat(session, "worker-b", NOW)
    rows = {row.worker_name: row.last_seen_at for row in session.scalars(select(WorkerHeartbeat))}
    assert rows == {"worker-a": NOW + timedelta(seconds=30), "worker-b": NOW}


def test_workers_not_seen_for_a_day_are_forgotten(session: Session) -> None:
    service.record_heartbeat(session, "old", NOW - timedelta(days=1, seconds=1))
    service.record_heartbeat(session, "recent", NOW - timedelta(hours=23))
    service.record_heartbeat(session, "current", NOW)
    assert set(session.scalars(select(WorkerHeartbeat.worker_name))) == {"recent", "current"}


@pytest.mark.parametrize(
    ("age_seconds", "expected"),
    [(None, ComponentStatus.UNAVAILABLE), (10, ComponentStatus.OK), (91, ComponentStatus.UNAVAILABLE)],
)
def test_the_worker_counts_as_running_only_while_heartbeats_are_recent(
    session: Session, age_seconds: int | None, expected: ComponentStatus
) -> None:
    if age_seconds is not None:
        service.record_heartbeat(session, "worker", NOW - timedelta(seconds=age_seconds))
    assert service.worker_status(session, NOW) is expected
