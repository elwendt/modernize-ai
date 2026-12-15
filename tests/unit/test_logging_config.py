"""Tests for structured logging configuration."""

import json
import logging
import sys

import pytest

from app.api.middleware import resolve_request_id
from app.logging_config import JsonFormatter, configure_logging, request_id_var


def _record(message: str = "hello", **extra: object) -> logging.LogRecord:
    record = logging.LogRecord("test.logger", logging.INFO, __file__, 1, message, None, None)
    for key, value in extra.items():
        setattr(record, key, value)
    return record


def test_json_formatter_emits_core_fields_and_context() -> None:
    payload = json.loads(JsonFormatter().format(_record(context={"items": 3})))

    assert payload["level"] == "INFO"
    assert payload["logger"] == "test.logger"
    assert payload["message"] == "hello"
    assert payload["items"] == 3
    assert "timestamp" in payload


def test_json_formatter_includes_request_id_when_set() -> None:
    token = request_id_var.set("abc123")
    try:
        payload = json.loads(JsonFormatter().format(_record()))
    finally:
        request_id_var.reset(token)

    assert payload["request_id"] == "abc123"


def test_json_formatter_includes_exception() -> None:
    try:
        raise RuntimeError("boom")
    except RuntimeError:
        record = logging.LogRecord(
            "t", logging.ERROR, __file__, 1, "failed", None, exc_info=sys.exc_info()
        )

    payload = json.loads(JsonFormatter().format(record))

    assert "RuntimeError: boom" in payload["exception"]


def test_configure_logging_is_idempotent() -> None:
    configure_logging("DEBUG", "json")
    configure_logging("WARNING", "text")

    root = logging.getLogger()
    assert len(root.handlers) == 1
    assert root.level == logging.WARNING
    assert logging.getLogger("uvicorn.access").propagate is False


@pytest.mark.parametrize(
    ("candidate", "accepted"),
    [
        ("trace-123_ABC.1", True),
        ("x" * 64, True),
        ("x" * 65, False),
        ("bad id", False),
        ("line\nbreak", False),
        ("", False),
        (None, False),
    ],
)
def test_resolve_request_id_accepts_only_safe_values(candidate: str | None, accepted: bool) -> None:
    resolved = resolve_request_id(candidate)

    if accepted:
        assert resolved == candidate
    else:
        assert resolved != candidate
        assert len(resolved) == 32
