"""Typed internal accounting commands accepted by M03 services."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any

from hermes_capital.domain.common.identifiers import AccountId, ExperimentId, FundId
from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.common.time import ensure_aware_utc
from hermes_capital.domain.currencies import ExchangeRate
from hermes_capital.domain.money import Money


@dataclass(frozen=True, slots=True)
class AccountingContext:
    """Explicit synthetic context; no service selects an official fund implicitly."""

    experiment_id: ExperimentId
    fund_id: FundId
    account_id: AccountId
    experiment_name: str
    fund_name: str
    account_name: str
    base_currency: str = "EUR"
    protocol_version: str = "0.7.1-dev"
    experiment_status: str = "DRAFT"
    fund_status: str = "DRAFT"
    initial_capital: Money = field(default_factory=lambda: Money(Decimal("10000.00"), "EUR"))

    def __post_init__(self) -> None:
        if (
            not self.experiment_name.strip()
            or not self.fund_name.strip()
            or not self.account_name.strip()
        ):
            raise ValueError("Accounting context names are required")
        if self.base_currency.strip().upper() != "EUR":
            raise ValueError("M03 accounting contexts use EUR as accounting currency")
        if self.fund_status.upper() not in {"DRAFT", "READY", "ACTIVE"}:
            raise ValueError("Unsupported fund status for accounting context")
        if self.experiment_status.upper() not in {"DRAFT", "SCHEDULED", "ACTIVE"}:
            raise ValueError("Unsupported experiment status for accounting context")


@dataclass(frozen=True, slots=True)
class InitialCapitalCommand:
    """One authorized synthetic initial-capital request."""

    context: AccountingContext
    amount: Money
    effective_at: datetime
    idempotency_key: str
    source_reference: str = "initial-capital"
    correlation_id: str = "initial-capital"
    authorization_context: str = "owner-synthetic-development"

    def __post_init__(self) -> None:
        object.__setattr__(self, "effective_at", ensure_aware_utc(self.effective_at))


@dataclass(frozen=True, slots=True)
class CreateCashReservationCommand:
    """Create a persistent reservation without changing economic cash."""

    context: AccountingContext
    amount: Money
    effective_at: datetime
    idempotency_key: str
    source_reference: str
    reservation_id: str | None = None
    order_reference: str | None = None
    expiry_at: datetime | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "effective_at", ensure_aware_utc(self.effective_at))
        if self.expiry_at is not None:
            object.__setattr__(self, "expiry_at", ensure_aware_utc(self.expiry_at))


@dataclass(frozen=True, slots=True)
class AdjustCashReservationCommand:
    """Consume, release or expire an existing cash reservation."""

    context: AccountingContext
    reservation_id: str
    amount: Money
    event_kind: str
    effective_at: datetime
    idempotency_key: str
    source_reference: str
    order_reference: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "effective_at", ensure_aware_utc(self.effective_at))


@dataclass(frozen=True, slots=True)
class CreatePositionReservationCommand:
    """Create a persistent reservation for instrument quantity."""

    context: AccountingContext
    instrument_id: str
    listing_id: str | None
    quantity: Quantity
    effective_at: datetime
    idempotency_key: str
    source_reference: str
    reservation_id: str | None = None
    order_reference: str | None = None
    expiry_at: datetime | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "effective_at", ensure_aware_utc(self.effective_at))


@dataclass(frozen=True, slots=True)
class AdjustPositionReservationCommand:
    """Consume, release or expire an instrument reservation."""

    context: AccountingContext
    reservation_id: str
    quantity: Quantity
    event_kind: str
    effective_at: datetime
    idempotency_key: str
    source_reference: str
    order_reference: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "effective_at", ensure_aware_utc(self.effective_at))


@dataclass(frozen=True, slots=True)
class AcquisitionCommand:
    """Normalized internal acquisition event; it is not an order."""

    context: AccountingContext
    execution_id: str
    instrument_id: str
    listing_id: str | None
    instrument_class: str
    quantity: Quantity
    execution_price: Money
    gross_consideration: Money
    commission: Money
    effective_at: datetime
    idempotency_key: str
    source_reference: str
    accounting_consideration: Money | None = None
    reservation_id: str | None = None
    correlation_id: str = "synthetic-acquisition"
    order_reference: str | None = None
    fx_observation_reference: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "effective_at", ensure_aware_utc(self.effective_at))


@dataclass(frozen=True, slots=True)
class DisposalCommand:
    """Normalized internal disposal event; it is not an order."""

    context: AccountingContext
    execution_id: str
    instrument_id: str
    listing_id: str | None
    instrument_class: str
    quantity: Quantity
    execution_price: Money
    gross_consideration: Money
    commission: Money
    effective_at: datetime
    idempotency_key: str
    source_reference: str
    accounting_consideration: Money | None = None
    reservation_id: str | None = None
    correlation_id: str = "synthetic-disposal"
    order_reference: str | None = None
    fx_observation_reference: str | None = None
    cost_basis_allocation_numerator: Decimal | None = None
    cost_basis_allocation_denominator: Decimal | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "effective_at", ensure_aware_utc(self.effective_at))


@dataclass(frozen=True, slots=True)
class IncomeAccrualCommand:
    """Authorized M03 posting requested by M07 for an investment-income right.

    M07 computes the historical right; M03 remains the only service allowed to
    create the receivable, explicit withholding and income journal lines.
    """

    context: AccountingContext
    instrument_id: str
    listing_id: str | None
    instrument_class: str
    holding_quantity: Quantity
    gross_amount: Money
    withholding_amount: Money
    accounting_gross: Money
    accounting_withholding: Money
    effective_at: datetime
    idempotency_key: str
    source_reference: str
    income_kind: str
    fx_observation_reference: str | None = None
    correlation_id: str = "m07-income-accrual"

    def __post_init__(self) -> None:
        object.__setattr__(self, "effective_at", ensure_aware_utc(self.effective_at))


@dataclass(frozen=True, slots=True)
class IncomePaymentCommand:
    """Authorized M03 settlement of an already accrued income receivable."""

    context: AccountingContext
    settlement_amount: Money
    accounting_amount: Money
    effective_at: datetime
    idempotency_key: str
    source_reference: str
    fx_observation_reference: str | None = None
    correlation_id: str = "m07-income-payment"

    def __post_init__(self) -> None:
        object.__setattr__(self, "effective_at", ensure_aware_utc(self.effective_at))


@dataclass(frozen=True, slots=True)
class QuantityAdjustmentCommand:
    """Non-trade quantity transformation used for a verified split."""

    context: AccountingContext
    instrument_id: str
    listing_id: str | None
    instrument_class: str
    quantity_before: Quantity
    quantity_after: Quantity
    effective_at: datetime
    idempotency_key: str
    source_reference: str
    ratio_numerator: Decimal
    ratio_denominator: Decimal
    correlation_id: str = "m07-quantity-adjustment"

    def __post_init__(self) -> None:
        object.__setattr__(self, "effective_at", ensure_aware_utc(self.effective_at))


@dataclass(frozen=True, slots=True)
class FxConversionCommand:
    """Normalized internal fiat-currency conversion event."""

    context: AccountingContext
    source_amount: Money
    target_amount: Money
    rate: ExchangeRate
    fee: Money
    effective_at: datetime
    idempotency_key: str
    source_reference: str
    fx_observation_reference: str
    correlation_id: str = "synthetic-fx-conversion"

    def __post_init__(self) -> None:
        object.__setattr__(self, "effective_at", ensure_aware_utc(self.effective_at))


@dataclass(frozen=True, slots=True)
class ReversalCommand:
    """Authorized internal correction request for one eligible transaction."""

    context: AccountingContext
    original_transaction_id: str
    reason: str
    authorization_context: str
    effective_at: datetime
    idempotency_key: str
    source_reference: str
    correlation_id: str = "synthetic-reversal"

    def __post_init__(self) -> None:
        object.__setattr__(self, "effective_at", ensure_aware_utc(self.effective_at))


@dataclass(frozen=True, slots=True)
class OperationResult:
    """Stable service result persisted by idempotency records."""

    operation_type: str
    result_reference: str
    ledger_sequence: int
    transaction_id: str | None = None
    event_id: str | None = None
    idempotent_replay: bool = False
    details: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "operation_type": self.operation_type,
            "result_reference": self.result_reference,
            "ledger_sequence": self.ledger_sequence,
            "transaction_id": self.transaction_id,
            "event_id": self.event_id,
            "idempotent_replay": self.idempotent_replay,
            "details": self.details or {},
        }
