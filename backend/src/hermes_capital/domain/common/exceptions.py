"""Domain-specific errors independent from infrastructure."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


class DomainError(ValueError):
    """Base class for invalid domain values or state transitions."""

    code = "DOMAIN_ERROR"

    def __init__(self, message: str, *, details: Mapping[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = dict(details or {})

    def __str__(self) -> str:
        return self.message


class InvariantViolation(DomainError):
    """A business invariant was violated."""

    code = "INVARIANT_VIOLATION"


class UnknownCurrencyError(DomainError):
    """A currency code is not present in the explicit registry."""

    code = "UNKNOWN_CURRENCY"


class IncompatibleCurrencyError(DomainError):
    """An operation attempted to combine different currencies."""

    code = "INCOMPATIBLE_CURRENCY"


class PrecisionError(DomainError):
    """A numeric value cannot be represented under domain rules."""

    code = "PRECISION_ERROR"


class InvalidIdentifierError(DomainError):
    """A business identifier has an invalid shape."""

    code = "INVALID_IDENTIFIER"


class TemporalDataError(DomainError):
    """A timestamp or availability relationship is invalid."""

    code = "TEMPORAL_DATA_ERROR"


class UnsupportedOperationError(DomainError):
    """An operation is outside the current simulation scope."""

    code = "UNSUPPORTED_OPERATION"
