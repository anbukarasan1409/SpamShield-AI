"""Behaviour every endpoint shares: request IDs, error format, limits and headers."""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Iterator

import pytest
from fastapi import APIRouter, FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from spamshield.core.config import Settings
from spamshield.core.http import install_http_behaviour
from spamshield.core.responses import Envelope, ok


class _Body(BaseModel):
    name: str


@pytest.fixture
def http() -> Iterator[TestClient]:
    app = FastAPI()
    install_http_behaviour(
        app, Settings(_env_file=None, max_request_bytes=100, cors_origins=["https://app.example"])
    )
    router = APIRouter()

    @router.get("/crash")
    def crash() -> None:
        raise RuntimeError("password=hunter2")

    @router.post("/echo")
    def echo(body: _Body) -> Envelope[_Body]:
        return ok(body)

    app.include_router(router)
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client


def test_success_and_error_share_the_same_request_id_in_header_and_body(http: TestClient) -> None:
    for response in (http.post("/echo", json={"name": "a"}), http.get("/missing")):
        request_id = response.headers["x-request-id"]
        assert re.fullmatch(r"[0-9a-f]{32}", request_id)
        assert response.json()["meta"] == {"request_id": request_id}


def test_a_well_formed_incoming_request_id_is_kept(http: TestClient) -> None:
    response = http.get("/missing", headers={"X-Request-ID": "trace-0123_ABC"})
    assert response.headers["x-request-id"] == "trace-0123_ABC"


@pytest.mark.parametrize("value", ["short", "x" * 65, 'a"b\\c{evil}', "has space in it"])
def test_an_unsafe_incoming_request_id_is_replaced(http: TestClient, value: str) -> None:
    assert http.get("/missing", headers={"X-Request-ID": value}).headers["x-request-id"] != value


def test_an_unexpected_error_is_logged_but_not_shown(
    http: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.ERROR):
        response = http.get("/crash")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "hunter2" not in response.text
    assert "hunter2" in caplog.text
    assert response.headers["x-content-type-options"] == "nosniff"


def test_validation_errors_name_the_field_without_echoing_the_input(http: TestClient) -> None:
    response = http.post("/echo", json={"name": {"secret": "hunter2"}})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert response.json()["error"]["details"][0]["field"] == "name"
    assert "hunter2" not in response.text


@pytest.mark.parametrize(
    ("method", "path", "status", "code"),
    [("GET", "/missing", 404, "not_found"), ("GET", "/echo", 405, "method_not_allowed")],
)
def test_framework_errors_use_the_same_format(
    http: TestClient, method: str, path: str, status: int, code: str
) -> None:
    response = http.request(method, path)
    assert response.status_code == status
    assert response.json()["error"]["code"] == code


def test_a_declared_oversized_body_is_refused(http: TestClient) -> None:
    response = http.post("/echo", content=json.dumps({"name": "a" * 200}))
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "payload_too_large"


def test_a_streamed_oversized_body_is_refused(http: TestClient) -> None:
    def chunks() -> Iterator[bytes]:
        yield b'{"name": "'
        for _ in range(20):
            yield b"a" * 10
        yield b'"}'

    response = http.post("/echo", content=chunks(), headers={"content-type": "application/json"})
    assert response.status_code == 413


def test_a_body_at_the_limit_is_accepted(http: TestClient) -> None:
    body = json.dumps({"name": "a" * 88})
    assert len(body) == 100
    assert http.post("/echo", content=body, headers={"content-type": "application/json"}).status_code == 200


def test_only_configured_origins_are_allowed(http: TestClient) -> None:
    allowed = http.get("/missing", headers={"Origin": "https://app.example"})
    other = http.get("/missing", headers={"Origin": "https://other.example"})
    assert allowed.headers["access-control-allow-origin"] == "https://app.example"
    assert "access-control-allow-origin" not in other.headers


def test_requests_are_logged_without_query_strings_or_addresses(
    http: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="spamshield.http"):
        http.get("/missing?token=hunter2")
    record = next(r for r in caplog.records if r.name == "spamshield.http")
    assert record.__dict__["path"] == "/missing"
    assert record.__dict__["status"] == 404
    assert "hunter2" not in str(record.__dict__)
    assert "testclient" not in str(record.__dict__)
