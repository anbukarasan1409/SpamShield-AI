"""The real server process must not let visitors choose the address they are counted by."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
from collections.abc import Callable, Iterator

import httpx2
import pytest
import redis

pytestmark = pytest.mark.services
type StartServer = Callable[..., str]


@pytest.fixture
def start_server(clean_redis: redis.Redis) -> Iterator[StartServer]:
    processes: list[subprocess.Popen[bytes]] = []

    def start(**settings: str) -> str:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = str(probe.getsockname()[1])
        environment = os.environ | {"SPAMSHIELD_PORT": port} | settings
        processes.append(subprocess.Popen([sys.executable, "-m", "spamshield"], env=environment))
        url = f"http://127.0.0.1:{port}/api/v1"
        for _ in range(100):
            try:
                httpx2.get(f"{url}/system/health")
                return url
            except httpx2.TransportError:
                time.sleep(0.1)
        pytest.fail("The server did not start")

    yield start
    for process in processes:
        process.terminate()
        process.wait(timeout=10)


def _remaining(url: str, forwarded_for: str) -> str:
    response = httpx2.post(
        f"{url}/detections", json={"text": "hi"}, headers={"X-Forwarded-For": forwarded_for}
    )
    return response.headers["ratelimit-remaining"]


def test_a_forwarded_address_is_ignored_unless_the_proxy_is_trusted(start_server: StartServer) -> None:
    url = start_server()
    assert [_remaining(url, f"203.0.113.{i}") for i in range(3)] == ["29", "28", "27"]


def test_a_trusted_proxy_can_report_the_address(start_server: StartServer) -> None:
    url = start_server(SPAMSHIELD_TRUSTED_PROXIES='["127.0.0.1"]')
    assert _remaining(url, "203.0.113.1") == "29"
    assert _remaining(url, "203.0.113.2") == "29"
    # A visitor can only add entries on the left; the trusted proxy adds the last one.
    assert _remaining(url, "198.51.100.7, 203.0.113.1") == "28"
