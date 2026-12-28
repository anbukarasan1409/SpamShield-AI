"""Background worker. Start it with `celery -A spamshield.worker worker --beat`."""

from __future__ import annotations

from typing import Any

from celery import Celery
from celery.signals import setup_logging

from spamshield.core.config import get_settings
from spamshield.core.logging import configure_logging
from spamshield.system.service import HEARTBEAT_INTERVAL

_HEARTBEAT_SECONDS = HEARTBEAT_INTERVAL.total_seconds()

celery_app = Celery("spamshield", broker=get_settings().redis_url, include=["spamshield.system.tasks"])
celery_app.conf.update(
    accept_content=["json"],
    broker_connection_retry_on_startup=True,
    task_acks_late=True,
    task_default_queue="spamshield",
    task_ignore_result=True,
    task_soft_time_limit=60,
    task_time_limit=90,
    timezone="UTC",
    beat_schedule={
        "heartbeat": {
            "task": "system.heartbeat",
            "schedule": _HEARTBEAT_SECONDS,
            # Without this, heartbeats would pile up in the queue while no worker is running.
            "options": {"expires": _HEARTBEAT_SECONDS},
        }
    },
)


@setup_logging.connect  # type: ignore[untyped-decorator]
def _use_application_logging(**_: Any) -> None:
    configure_logging(get_settings())
