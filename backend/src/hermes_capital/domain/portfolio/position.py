"""Held-position snapshots and reservation invariants."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from hermes_capital.domain.common.exceptions import InvariantViolation
from hermes_capital.domain.common.identifiers import (
    AccountId,
    FundId,
    InstrumentId,
    ListingId,
    PositionId,
)
from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.common.time import ensure_aware_utc
from hermes_capital.domain.money import Money


@dataclass(frozen=True, slots=True)
class Position:
    """A non-negative holding snapshot; it is not an execution ledger."""

    position_id: PositionId
    fund_id: FundId
    account_id: AccountId
    instrument_id: InstrumentId
    quantity: Quantity
    listing_id: ListingId | None = None
    reserved_quantity: Quantity = field(default_factory=Quantity.zero)
    cost_currency: str | None = None
    acquisition_cost: Money | None = None
    opened_at: datetime | None = None
    closed_at: datetime | None = None
    snapshot_at: datetime | None = None

    def __post_init__(self) -> None:
        if self.reserved_quantity.value > self.quantity.value:
            raise InvariantViolation("Reserved quantity cannot exceed held quantity")
        if self.cost_currency is not None:
            currency = self.cost_currency.strip().upper()
            if len(currency) != 3 or not currency.isascii() or not currency.isalpha():
                raise InvariantViolation("Position cost_currency must be a three-letter code")
            object.__setattr__(self, "cost_currency", currency)
        if (
            self.acquisition_cost is not None
            and self.cost_currency is not None
            and self.acquisition_cost.currency != self.cost_currency
        ):
            raise InvariantViolation("Acquisition cost currency must match cost_currency")
        opened = None if self.opened_at is None else ensure_aware_utc(self.opened_at)
        closed = None if self.closed_at is None else ensure_aware_utc(self.closed_at)
        snapshot = None if self.snapshot_at is None else ensure_aware_utc(self.snapshot_at)
        if opened is not None and closed is not None and closed < opened:
            raise InvariantViolation("Position closure cannot precede opening")
        if closed is not None and self.quantity.value != 0:
            raise InvariantViolation("A closed position must have zero quantity")
        object.__setattr__(self, "opened_at", opened)
        object.__setattr__(self, "closed_at", closed)
        object.__setattr__(self, "snapshot_at", snapshot)

    @property
    def available_quantity(self) -> Quantity:
        return self.quantity - self.reserved_quantity

    @property
    def is_closed(self) -> bool:
        return self.closed_at is not None or self.quantity.is_zero

    def with_reservation(self, reserved_quantity: Quantity) -> Position:
        return Position(
            position_id=self.position_id,
            fund_id=self.fund_id,
            account_id=self.account_id,
            instrument_id=self.instrument_id,
            listing_id=self.listing_id,
            quantity=self.quantity,
            reserved_quantity=reserved_quantity,
            cost_currency=self.cost_currency,
            acquisition_cost=self.acquisition_cost,
            opened_at=self.opened_at,
            closed_at=self.closed_at,
            snapshot_at=self.snapshot_at,
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "position_id": str(self.position_id),
            "fund_id": str(self.fund_id),
            "account_id": str(self.account_id),
            "instrument_id": str(self.instrument_id),
            "listing_id": None if self.listing_id is None else str(self.listing_id),
            "quantity": self.quantity.to_dict(),
            "reserved_quantity": self.reserved_quantity.to_dict(),
            "available_quantity": self.available_quantity.to_dict(),
            "cost_currency": self.cost_currency,
            "acquisition_cost": None
            if self.acquisition_cost is None
            else self.acquisition_cost.to_dict(),
            "opened_at": None if self.opened_at is None else self.opened_at.isoformat(),
            "closed_at": None if self.closed_at is None else self.closed_at.isoformat(),
            "snapshot_at": None if self.snapshot_at is None else self.snapshot_at.isoformat(),
        }


PositionSnapshot = Position
