"""Helpers for durable HTTP idempotency keys."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from hermes_capital.api.errors import StateConflict
from hermes_capital.api.security.service import SecurityService


def payload_hash(payload: Any) -> str:
    return hashlib.sha256(
        json.dumps(
            payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str
        ).encode()
    ).hexdigest()


def require_key(value: str | None) -> str:
    if value is None or not value.strip() or len(value) > 220:
        raise StateConflict(
            "IDEMPOTENCY_KEY_REQUIRED", "A bounded Idempotency-Key header is required."
        )
    if any(ord(char) < 33 or ord(char) > 126 for char in value):
        raise StateConflict(
            "INVALID_IDEMPOTENCY_KEY", "The Idempotency-Key header contains invalid characters."
        )
    return value.strip()


def replay_or_none(
    security: SecurityService,
    *,
    principal_id: str,
    fund_id: str,
    operation: str,
    key: str,
    body_hash: str,
) -> dict[str, Any] | None:
    record = security.get_idempotency(principal_id, fund_id, operation, key)
    if record is None:
        return None
    if record.payload_hash != body_hash:
        raise StateConflict(
            "IDEMPOTENCY_CONFLICT",
            "The same key was used with a materially different payload.",
        )
    return record.response
