"""Log lines are one JSON object each and carry the request ID."""

from __future__ import annotations

import json
import logging

from spamshield.core.logging import JsonFormatter, request_id_var


def _record(message: str, *args: object, **extra: object) -> logging.LogRecord:
    record = logging.LogRecord("spamshield.test", logging.INFO, __file__, 1, message, args, None)
    record.__dict__.update(extra)
    return record


def test_a_record_becomes_one_json_object_with_its_extra_fields() -> None:
    line = JsonFormatter().format(_record("Analysed %s", "text\nwith newline", duration_ms=12))
    payload = json.loads(line)
    assert "\n" not in line
    assert payload["message"] == "Analysed text\nwith newline"
    assert payload["level"] == "info"
    assert payload["logger"] == "spamshield.test"
    assert payload["duration_ms"] == 12
    assert payload["timestamp"].endswith("+00:00")


def test_the_current_request_id_is_included() -> None:
    token = request_id_var.set("req-12345678")
    try:
        assert json.loads(JsonFormatter().format(_record("hello")))["request_id"] == "req-12345678"
    finally:
        request_id_var.reset(token)


def test_values_that_are_not_json_are_still_logged() -> None:
    payload = json.loads(JsonFormatter().format(_record("hello", path=object)))
    assert "object" in payload["path"]
