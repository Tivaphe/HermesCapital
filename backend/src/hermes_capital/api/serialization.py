"""Common JSON response and safe serialization helpers."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any


def generated_at() -> datetime:
    return datetime.now(UTC)


def meta(*, request_id: str, environment: str, quality: str | None = None) -> dict[str, Any]:
    return {
        "api_version": "v1",
        "request_id": request_id,
        "generated_at": generated_at().isoformat().replace("+00:00", "Z"),
        "quality": quality,
        "environment": environment,
        "simulation": True,
    }


def envelope(
    data: Any,
    *,
    request_id: str,
    environment: str,
    quality: str | None = None,
    issues: list[Any] | tuple[Any, ...] = (),
    page: dict[str, Any] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "data": data,
        "meta": meta(request_id=request_id, environment=environment, quality=quality),
        "issues": list(issues),
    }
    if page is not None:
        payload["page"] = page
    return payload


def safe_value(value: Any) -> Any:
    """Convert Decimal and datetimes to financial-safe JSON values."""

    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, datetime):
        return value.astimezone(UTC).isoformat().replace("+00:00", "Z")
    if isinstance(value, dict):
        return {str(key): safe_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [safe_value(item) for item in value]
    return value
