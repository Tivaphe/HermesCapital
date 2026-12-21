"""Typed application commands for the offline M04 paper broker."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal
from typing import Any

from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.money import Money
from hermes_capital.domain.orders import (
    ListingRule,
    MarketObservation,
    OrderIntent,
    OrderStatus,
)
from hermes_capital.services.accounting import AccountingContext


@dataclass(frozen=True, slots=True)
class BrokerContext:
    """Explicit paper-broker context bound to one M03 accounting fund."""

    accounting: AccountingContext
    mode: str = "PAPER"
    broker_policy_version: str = "m04-paper-v1"
    execution_policy_version: str = "synthetic-quote-v1"
    fee_policy_version: str = "fees-v1"

    def __post_init__(self) -> None:
        if self.mode.upper() != "PAPER":
            raise ValueError("M04 supports PAPER mode only")


@dataclass(frozen=True, slots=True)
class BrokerPolicy:
    """Versioned deterministic assumptions for the synthetic broker."""

    stocks_fee_rate: Decimal = Decimal("0.0010")
    etf_fee_rate: Decimal = Decimal("0.0010")
    crypto_fee_rate: Decimal = Decimal("0.0020")
    forex_fee_rate: Decimal = Decimal("0.0015")
    minimum_commission: Decimal = Decimal("0")
    slippage_ratio: Decimal = Decimal("0")
    reservation_buffer: Decimal = Decimal("0")
    execution_latency: timedelta = timedelta(0)
    maximum_gtc_lifetime: timedelta = timedelta(days=30)
    maximum_observation_age: timedelta = timedelta(days=1)

    def __post_init__(self) -> None:
        for name in (
            "stocks_fee_rate",
            "etf_fee_rate",
            "crypto_fee_rate",
            "forex_fee_rate",
            "minimum_commission",
            "slippage_ratio",
            "reservation_buffer",
        ):
            value = getattr(self, name)
            if not isinstance(value, Decimal):
                raise TypeError(f"{name} must be Decimal")
            if value < 0:
                raise ValueError(f"{name} cannot be negative")
        if self.execution_latency < timedelta(0):
            raise ValueError("execution_latency cannot be negative")
        if self.maximum_gtc_lifetime <= timedelta(0):
            raise ValueError("maximum_gtc_lifetime must be positive")
        if self.maximum_observation_age <= timedelta(0):
            raise ValueError("maximum_observation_age must be positive")

    def fee_rate(self, instrument_class: str) -> Decimal:
        normalized = instrument_class.upper()
        if "CRYPTO" in normalized:
            return self.crypto_fee_rate
        if normalized in {"ETF", "ETP"}:
            return self.etf_fee_rate
        if normalized in {"FX", "FOREX"}:
            return self.forex_fee_rate
        return self.stocks_fee_rate

    def commission(self, gross: Money, instrument_class: str) -> Money:
        amount = gross.amount * self.fee_rate(instrument_class)
        if amount < self.minimum_commission and gross.amount > 0:
            amount = self.minimum_commission
        return Money(amount, "EUR")


@dataclass(frozen=True, slots=True)
class SubmitOrderCommand:
    context: BrokerContext
    intent: OrderIntent
    listing: ListingRule


@dataclass(frozen=True, slots=True)
class ProcessObservationCommand:
    context: BrokerContext
    order_id: str
    observation: MarketObservation
    fill_quantity: Quantity | None = None
    idempotency_key: str | None = None


@dataclass(frozen=True, slots=True)
class CancelOrderCommand:
    context: BrokerContext
    order_id: str
    idempotency_key: str
    reason: str = "owner-requested synthetic cancellation"


@dataclass(frozen=True, slots=True)
class ExpireOrderCommand:
    context: BrokerContext
    order_id: str
    idempotency_key: str
    reason: str = "synthetic order expiration"


@dataclass(frozen=True, slots=True)
class BrokerResult:
    """Stable result returned by broker mutations."""

    operation_type: str
    order_id: str
    status: OrderStatus
    idempotent_replay: bool = False
    execution_id: str | None = None
    reason_code: str | None = None
    accounting_transaction_id: str | None = None
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "operation_type": self.operation_type,
            "order_id": self.order_id,
            "status": self.status.value,
            "idempotent_replay": self.idempotent_replay,
            "execution_id": self.execution_id,
            "reason_code": self.reason_code,
            "accounting_transaction_id": self.accounting_transaction_id,
            "details": self.details,
        }
