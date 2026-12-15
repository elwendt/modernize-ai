"""Structured logging configuration built on the standard library.

Log records are emitted as single-line JSON (or plain text for local debugging).
Structured fields are passed with ``logger.info("msg", extra={"context": {...}})``.
The current request ID, when set by the request middleware, is attached
automatically.
"""

import json
import logging
import sys
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

from app.config import LogFormat, LogLevel

request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)

# Uvicorn installs its own handlers; route them through the root logger instead so
# every record shares one format. The access logger is silenced because the
# request middleware already logs each request with richer, structured fields.
_UVICORN_LOGGERS = ("uvicorn", "uvicorn.error")
_SILENCED_LOGGERS = ("uvicorn.access",)


class JsonFormatter(logging.Formatter):
    """Format log records as single-line JSON objects."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        request_id = request_id_var.get()
        if request_id:
            payload["request_id"] = request_id
        context = getattr(record, "context", None)
        if isinstance(context, dict):
            payload.update(context)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


class TextFormatter(logging.Formatter):
    """Human-readable formatter for local development."""

    def __init__(self) -> None:
        super().__init__("%(asctime)s %(levelname)-8s %(name)s: %(message)s")

    def format(self, record: logging.LogRecord) -> str:
        message = super().format(record)
        context = getattr(record, "context", None)
        if isinstance(context, dict) and context:
            message = f"{message} {json.dumps(context, default=str)}"
        return message


def configure_logging(level: LogLevel = "INFO", log_format: LogFormat = "json") -> None:
    """Configure the root logger. Safe to call more than once."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter() if log_format == "json" else TextFormatter())

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)

    for name in _UVICORN_LOGGERS:
        uvicorn_logger = logging.getLogger(name)
        uvicorn_logger.handlers.clear()
        uvicorn_logger.propagate = True
    for name in _SILENCED_LOGGERS:
        silenced = logging.getLogger(name)
        silenced.handlers.clear()
        silenced.propagate = False
