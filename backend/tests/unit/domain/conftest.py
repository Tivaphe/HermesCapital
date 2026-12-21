from datetime import UTC, datetime
from decimal import Decimal

REFERENCE_TIME = datetime(2026, 1, 2, 15, 0, tzinfo=UTC)


def business_id(prefix: str, number: int) -> str:
    """Return a deterministic prefixed UUID-shaped fixture identifier."""

    return f"{prefix}-{number:08d}-0000-4000-8000-{number:012d}"


def dec(value: str) -> Decimal:
    return Decimal(value)
