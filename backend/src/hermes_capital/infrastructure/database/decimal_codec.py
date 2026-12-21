"""Exact Decimal TEXT codecs for SQLite accounting persistence."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from hermes_capital.domain.common.exceptions import PrecisionError
from hermes_capital.domain.common.precision import ensure_decimal


def decimal_to_storage(value: Decimal | str | int) -> str:
    """Return a finite fixed-point Decimal string without binary conversion."""

    validated = ensure_decimal(value, field_name="stored_decimal")
    return format(validated, "f")


def decimal_from_storage(value: str, *, field_name: str = "stored_decimal") -> Decimal:
    """Read and validate a Decimal TEXT value from SQLite."""

    if not isinstance(value, str) or not value.strip():
        raise PrecisionError(f"{field_name} must be a non-empty Decimal string")
    try:
        parsed = Decimal(value)
    except (InvalidOperation, ValueError) as exc:
        raise PrecisionError(f"Invalid stored Decimal for {field_name}") from exc
    return ensure_decimal(parsed, field_name=field_name)
