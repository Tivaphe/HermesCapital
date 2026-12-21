"""Decimal-only precision and rounding utilities for the domain."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from decimal import (
    ROUND_DOWN,
    ROUND_HALF_EVEN,
    ROUND_HALF_UP,
    Decimal,
    InvalidOperation,
    localcontext,
)
from enum import StrEnum

from hermes_capital.domain.common.exceptions import PrecisionError

CALCULATION_PRECISION = 50
MAX_DECIMAL_DIGITS = 50
MAX_ABSOLUTE_EXPONENT = 1_000_000


class RoundingPolicy(StrEnum):
    """Explicit rounding policies available at business boundaries."""

    HALF_EVEN = ROUND_HALF_EVEN
    HALF_UP = ROUND_HALF_UP
    DOWN = ROUND_DOWN


def ensure_decimal(value: Decimal | str | int, *, field_name: str = "value") -> Decimal:
    """Convert exact scalar inputs to finite Decimal and reject floats/bools."""

    if isinstance(value, (bool, float)):
        raise PrecisionError(f"{field_name} must not be a bool or float")
    if not isinstance(value, (Decimal, str, int)):
        raise PrecisionError(f"{field_name} must be Decimal, string or integer")
    try:
        result = value if isinstance(value, Decimal) else Decimal(value)
    except (InvalidOperation, ValueError) as exc:
        raise PrecisionError(f"Invalid decimal for {field_name}: {value!r}") from exc
    if not result.is_finite() or result.is_nan() or result.is_infinite():
        raise PrecisionError(f"{field_name} must be finite")
    digits = len(result.as_tuple().digits)
    exponent = result.as_tuple().exponent
    if not isinstance(exponent, int):
        raise PrecisionError(f"{field_name} has an invalid exponent")
    if digits > MAX_DECIMAL_DIGITS or abs(exponent) > MAX_ABSOLUTE_EXPONENT:
        raise PrecisionError(f"{field_name} exceeds supported precision or exponent limits")
    return result


@contextmanager
def calculation_context() -> Iterator[None]:
    """Run a calculation in a local context without mutating the caller."""

    with localcontext() as context:
        context.prec = CALCULATION_PRECISION
        yield


def decimal_add(left: Decimal, right: Decimal) -> Decimal:
    """Add with the domain calculation context."""

    with calculation_context():
        return +left + right


def decimal_subtract(left: Decimal, right: Decimal) -> Decimal:
    """Subtract with the domain calculation context."""

    with calculation_context():
        return +left - right


def decimal_multiply(left: Decimal, right: Decimal) -> Decimal:
    """Multiply with the domain calculation context."""

    with calculation_context():
        return +left * right


def decimal_divide(left: Decimal, right: Decimal) -> Decimal:
    """Divide with the domain calculation context and explicit zero check."""

    if right == 0:
        raise PrecisionError("Division by zero is not allowed")
    with calculation_context():
        return +left / right


def quantize_decimal(
    value: Decimal,
    quantum: Decimal | str,
    *,
    rounding: RoundingPolicy = RoundingPolicy.HALF_EVEN,
) -> Decimal:
    """Apply explicit quantization without changing the global Decimal context."""

    validated_value = ensure_decimal(value)
    validated_quantum = ensure_decimal(quantum, field_name="quantum")
    if validated_quantum <= 0:
        raise PrecisionError("quantum must be strictly positive")
    try:
        with calculation_context():
            return validated_value.quantize(validated_quantum, rounding=rounding.value)
    except InvalidOperation as exc:
        raise PrecisionError("Value cannot be represented at the requested quantum") from exc


def is_multiple(value: Decimal, step: Decimal) -> bool:
    """Return whether value is an exact multiple of a positive step."""

    validated_value = ensure_decimal(value)
    validated_step = ensure_decimal(step, field_name="step")
    if validated_step <= 0:
        raise PrecisionError("step must be strictly positive")
    with calculation_context():
        return validated_value % validated_step == 0


def decimal_string(value: Decimal) -> str:
    """Serialize a Decimal without converting it through binary floating point."""

    return str(ensure_decimal(value))
