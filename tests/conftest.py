"""Keep the test suite away from the developer's own model, dataset and history."""

from __future__ import annotations

import os
import tempfile

# Must be set before any application module is imported, because config.py reads it once.
_STATE_DIR = tempfile.TemporaryDirectory(prefix="spamshield-tests-")
os.environ["SPAMSHIELD_STATE_DIR"] = _STATE_DIR.name

from collections.abc import Iterator  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def demo_model() -> None:
    """Train the demo model once, without using the network."""
    from ml_engine.train import train_default_model

    train_default_model(allow_download=False)


@pytest.fixture
def api_client() -> Iterator[TestClient]:
    """Send real HTTP requests to the legacy API."""
    from api.main import app

    with TestClient(app, raise_server_exceptions=False) as client:
        yield client
