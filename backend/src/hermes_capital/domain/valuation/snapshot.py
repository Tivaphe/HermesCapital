"""Immutable read-only accounting input snapshots."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from hermes_capital.domain.common.exceptions import InvariantViolation
from hermes_capital.domain.common.precision import decimal_subtract
from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.money import Money


@dataclass(frozen=True, slots=True)
class CashSnapshot:
    """Native settled cash and its reservation state."""

    account_id: str
    currency: str
    settled: Money
    reserved: Money

    def __post_init__(self) -> None:
        currency = self.currency.strip().upper()
        if self.settled.currency != currency or self.reserved.currency != currency:
            raise InvariantViolation("Cash snapshot currencies must match")
        if self.settled.amount < 0 or self.reserved.amount < 0:
            raise InvariantViolation("Cash snapshot amounts cannot be negative")
        if self.reserved.amount > self.settled.amount:
            raise InvariantViolation("Reserved cash cannot exceed settled cash")
        if not self.account_id.strip():
            raise InvariantViolation("Cash snapshot account is required")
        object.__setattr__(self, "currency", currency)

    @property
    def available(self) -> Money:
        return Money(decimal_subtract(self.settled.amount, self.reserved.amount), self.currency)

    def to_dict(self) -> dict[str, Any]:
        return {
            "account_id": self.account_id,
            "currency": self.currency,
            "settled": self.settled.to_dict(),
            "reserved": self.reserved.to_dict(),
            "available": self.available.to_dict(),
        }


@dataclass(frozen=True, slots=True)
class PositionSnapshotInput:
    """A held position read from the authoritative M03 projection."""

    position_id: str
    account_id: str
    instrument_id: str
    listing_id: str | None
    quantity: Quantity
    reserved_quantity: Quantity
    cost: Money | None
    native_currency: str | None = None
    instrument_class: str = "UNKNOWN"
    exposure_class: str = "UNKNOWN"
    closed: bool = False

    def __post_init__(self) -> None:
        if (
            not self.position_id.strip()
            or not self.account_id.strip()
            or not self.instrument_id.strip()
        ):
            raise InvariantViolation("Position snapshot identities are required")
        if self.reserved_quantity.value > self.quantity.value:
            raise InvariantViolation("Reserved position quantity cannot exceed held quantity")
        if self.cost is not None and self.cost.amount < 0:
            raise InvariantViolation("Position cost cannot be negative")
        if self.closed and not self.quantity.is_zero:
            raise InvariantViolation("A closed snapshot position must have zero quantity")
        if self.native_currency is not None:
            currency = self.native_currency.strip().upper()
            if len(currency) != 3 or not currency.isascii() or not currency.isalpha():
                raise InvariantViolation("Position native currency must be a three-letter code")
            object.__setattr__(self, "native_currency", currency)

    @property
    def available_quantity(self) -> Quantity:
        return self.quantity - self.reserved_quantity

    def to_dict(self) -> dict[str, Any]:
        return {
            "position_id": self.position_id,
            "account_id": self.account_id,
            "instrument_id": self.instrument_id,
            "listing_id": self.listing_id,
            "quantity": self.quantity.to_dict(),
            "reserved_quantity": self.reserved_quantity.to_dict(),
            "available_quantity": self.available_quantity.to_dict(),
            "cost": None if self.cost is None else self.cost.to_dict(),
            "native_currency": self.native_currency,
            "instrument_class": self.instrument_class,
            "exposure_class": self.exposure_class,
            "closed": self.closed,
        }


@dataclass(frozen=True, slots=True)
class AccountingSnapshot:
    """Coherent M03-derived state used by one valuation."""

    experiment_id: str
    fund_id: str
    accounting_revision: int
    base_currency: str
    initial_capital: Money
    cash: tuple[CashSnapshot, ...] = ()
    positions: tuple[PositionSnapshotInput, ...] = ()
    realized_gain: Money | None = None
    realized_loss: Money | None = None
    expenses: Money | None = None
    liabilities: tuple[Money, ...] = ()
    receivables: tuple[Money, ...] = ()
    integrity_ok: bool = True
    integrity_reference: str | None = None

    def __post_init__(self) -> None:
        currency = self.base_currency.strip().upper()
        if len(currency) != 3 or not currency.isascii() or not currency.isalpha():
            raise InvariantViolation("Accounting snapshot base currency is invalid")
        if self.accounting_revision < 0:
            raise InvariantViolation("Accounting revision cannot be negative")
        if self.initial_capital.currency != currency:
            raise InvariantViolation("Initial capital must use the base currency")
        for name, value in (
            ("realized_gain", self.realized_gain),
            ("realized_loss", self.realized_loss),
            ("expenses", self.expenses),
        ):
            if value is not None and value.currency != currency:
                raise InvariantViolation(f"{name} must use the base currency")
        if any(value.currency != currency for value in self.liabilities):
            raise InvariantViolation("Liabilities must use the base currency")
        if any(value.currency != currency for value in self.receivables):
            raise InvariantViolation("Receivables must use the base currency")
        if any(value.amount < 0 for value in self.liabilities):
            raise InvariantViolation("Liabilities cannot be negative")
        if any(value.amount < 0 for value in self.receivables):
            raise InvariantViolation("Receivables cannot be negative")
        object.__setattr__(self, "base_currency", currency)
        object.__setattr__(self, "cash", tuple(self.cash))
        object.__setattr__(self, "positions", tuple(self.positions))
        object.__setattr__(self, "liabilities", tuple(self.liabilities))
        object.__setattr__(self, "receivables", tuple(self.receivables))

    @property
    def total_liabilities(self) -> Money:
        total = Decimal("0")
        for value in self.liabilities:
            total += value.amount
        return Money(total, self.base_currency)

    @property
    def total_receivables(self) -> Money:
        total = Decimal("0")
        for value in self.receivables:
            total += value.amount
        return Money(total, self.base_currency)

    def to_dict(self) -> dict[str, Any]:
        return {
            "experiment_id": self.experiment_id,
            "fund_id": self.fund_id,
            "accounting_revision": self.accounting_revision,
            "base_currency": self.base_currency,
            "initial_capital": self.initial_capital.to_dict(),
            "cash": [item.to_dict() for item in self.cash],
            "positions": [item.to_dict() for item in self.positions],
            "realized_gain": None if self.realized_gain is None else self.realized_gain.to_dict(),
            "realized_loss": None if self.realized_loss is None else self.realized_loss.to_dict(),
            "expenses": None if self.expenses is None else self.expenses.to_dict(),
            "liabilities": [item.to_dict() for item in self.liabilities],
            "receivables": [item.to_dict() for item in self.receivables],
            "integrity_ok": self.integrity_ok,
            "integrity_reference": self.integrity_reference,
        }


@dataclass(frozen=True, slots=True)
class PortfolioSnapshot:
    """Immutable input envelope retained for audit and replay."""

    snapshot_id: str
    accounting: AccountingSnapshot
    query_reference: str
    price_references: tuple[str, ...] = ()
    fx_references: tuple[str, ...] = ()
    source_kind: str = "SYNTHETIC"

    def __post_init__(self) -> None:
        if not self.snapshot_id.strip() or not self.query_reference.strip():
            raise InvariantViolation("Portfolio snapshot identity and query reference are required")
        object.__setattr__(self, "price_references", tuple(sorted(set(self.price_references))))
        object.__setattr__(self, "fx_references", tuple(sorted(set(self.fx_references))))

    def to_dict(self) -> dict[str, Any]:
        return {
            "snapshot_id": self.snapshot_id,
            "query_reference": self.query_reference,
            "source_kind": self.source_kind,
            "accounting": self.accounting.to_dict(),
            "price_references": list(self.price_references),
            "fx_references": list(self.fx_references),
        }
