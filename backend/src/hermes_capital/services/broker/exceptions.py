"""Expected errors at the M04 broker application boundary."""

from __future__ import annotations

from typing import Any

from hermes_capital.core.exceptions import HermesCapitalError


class BrokerError(HermesCapitalError):
    """Base error for deterministic paper-broker operations."""

    code = "BROKER_ERROR"

    def __init__(
        self, message: str, *, reason_code: str | None = None, details: dict[str, Any] | None = None
    ) -> None:
        super().__init__(message, details=details)
        self.reason_code = reason_code


class BrokerValidationError(BrokerError):
    code = "BROKER_VALIDATION_ERROR"


class BrokerIdempotencyConflictError(BrokerError):
    code = "BROKER_IDEMPOTENCY_CONFLICT"


class BrokerOrderNotFoundError(BrokerError):
    code = "BROKER_ORDER_NOT_FOUND"


class BrokerTerminalOrderError(BrokerError):
    code = "BROKER_ORDER_TERMINAL"


class BrokerMarketDataError(BrokerError):
    code = "BROKER_MARKET_DATA_ERROR"


class BrokerInsufficientResourceError(BrokerError):
    code = "BROKER_INSUFFICIENT_RESOURCE"
