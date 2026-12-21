"""Structured local logging with sensitive-field redaction."""

from __future__ import annotations

import json
import logging
import logging.handlers
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SENSITIVE_FIELD_NAMES = frozenset(
    {
        "api_key",
        "authorization",
        "cookie",
        "password",
        "secret",
        "token",
        "access_token",
        "refresh_token",
    }
)


def redact(value: Any, *, field_name: str | None = None) -> Any:
    """Recursively redact values whose field names are sensitive."""

    if field_name is not None and field_name.lower() in SENSITIVE_FIELD_NAMES:
        return "[REDACTED]"
    if isinstance(value, Mapping):
        return {str(key): redact(item, field_name=str(key)) for key, item in value.items()}
    if isinstance(value, list):
        return [redact(item) for item in value]
    if isinstance(value, tuple):
        return tuple(redact(item) for item in value)
    return value


class JsonLineFormatter(logging.Formatter):
    """Formatter suitable for local JSON Lines logs."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for name in ("correlation_id", "fund_id", "environment"):
            value = getattr(record, name, None)
            if value is not None:
                payload[name] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(redact(payload), ensure_ascii=False, default=str)


class RedactionFilter(logging.Filter):
    """Redact structured extras before a record reaches a handler."""

    def filter(self, record: logging.LogRecord) -> bool:
        for key in list(record.__dict__):
            if key.lower() in SENSITIVE_FIELD_NAMES:
                setattr(record, key, "[REDACTED]")
        return True


def configure_logging(
    log_directory: Path | None = None,
    *,
    level: str = "INFO",
    logger_name: str = "hermes_capital",
) -> logging.Logger:
    """Configure console logging and an optional rotating JSONL file."""

    logger = logging.getLogger(logger_name)
    logger.setLevel(level.upper())
    logger.propagate = False

    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()

    redaction_filter = RedactionFilter()

    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
    console.addFilter(redaction_filter)
    logger.addHandler(console)

    if log_directory is not None:
        log_directory.mkdir(parents=True, exist_ok=True)
        file_handler = logging.handlers.RotatingFileHandler(
            log_directory / "application.jsonl",
            maxBytes=2_000_000,
            backupCount=5,
            encoding="utf-8",
        )
        file_handler.setFormatter(JsonLineFormatter())
        file_handler.addFilter(redaction_filter)
        logger.addHandler(file_handler)

    return logger
