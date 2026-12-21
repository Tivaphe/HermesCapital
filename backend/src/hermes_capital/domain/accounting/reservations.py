"""Pure reservation state machines for cash and instrument quantities."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from hermes_capital.domain.accounting.exceptions import (
    InvalidReservationError,
    ReservationClosedError,
)
from hermes_capital.domain.common.precision import decimal_subtract, ensure_decimal
from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.money import Money


class ReservationEventType(StrEnum):
    """Auditable lifecycle events for one reservation."""

    CREATED = "RESERVATION_CREATED"
    PARTIALLY_CONSUMED = "RESERVATION_PARTIALLY_CONSUMED"
    CONSUMED = "RESERVATION_CONSUMED"
    PARTIALLY_RELEASED = "RESERVATION_PARTIALLY_RELEASED"
    RELEASED = "RESERVATION_RELEASED"
    EXPIRED = "RESERVATION_EXPIRED"


class ReservationStatus(StrEnum):
    """Derived reservation state."""

    OPEN = "OPEN"
    CONSUMED = "CONSUMED"
    RELEASED = "RELEASED"
    EXPIRED = "EXPIRED"


@dataclass(frozen=True, slots=True)
class CashReservationState:
    """Derived cash reservation state from its append-only events."""

    currency: str
    initial_amount: Money
    remaining_amount: Money
    status: ReservationStatus = ReservationStatus.OPEN

    def __post_init__(self) -> None:
        if (
            self.initial_amount.currency != self.currency
            or self.remaining_amount.currency != self.currency
        ):
            raise InvalidReservationError("Cash reservation currencies must match")
        if self.initial_amount.amount <= 0 or self.remaining_amount.amount < 0:
            raise InvalidReservationError("Cash reservation amounts must be positive and bounded")
        if self.remaining_amount.amount > self.initial_amount.amount:
            raise InvalidReservationError("Remaining cash reservation exceeds its initial amount")

    @classmethod
    def create(cls, amount: Money) -> CashReservationState:
        if amount.amount <= 0:
            raise InvalidReservationError("Cash reservation amount must be positive")
        return cls(amount.currency, amount, amount)

    def consume(self, amount: Money) -> CashReservationState:
        return self._decrease(amount, ReservationStatus.CONSUMED)

    def release(self, amount: Money) -> CashReservationState:
        return self._decrease(amount, ReservationStatus.RELEASED)

    def expire(self) -> CashReservationState:
        if self.status is not ReservationStatus.OPEN or self.remaining_amount.amount == 0:
            raise ReservationClosedError("Cash reservation is already closed")
        return CashReservationState(
            self.currency,
            self.initial_amount,
            Money.zero(self.currency),
            ReservationStatus.EXPIRED,
        )

    def _decrease(self, amount: Money, terminal: ReservationStatus) -> CashReservationState:
        if self.status is not ReservationStatus.OPEN:
            raise ReservationClosedError("Cash reservation is closed")
        if amount.currency != self.currency or amount.amount <= 0:
            raise InvalidReservationError("Cash reservation event has an incompatible amount")
        if amount.amount > self.remaining_amount.amount:
            raise InvalidReservationError("Cash reservation event exceeds the remaining amount")
        remaining = Money(
            decimal_subtract(self.remaining_amount.amount, amount.amount),
            self.currency,
        )
        status = terminal if remaining.amount == 0 else ReservationStatus.OPEN
        return CashReservationState(self.currency, self.initial_amount, remaining, status)


@dataclass(frozen=True, slots=True)
class PositionReservationState:
    """Derived instrument-quantity reservation state."""

    initial_quantity: Quantity
    remaining_quantity: Quantity
    status: ReservationStatus = ReservationStatus.OPEN

    def __post_init__(self) -> None:
        if self.initial_quantity.value <= 0 or self.remaining_quantity.value < 0:
            raise InvalidReservationError(
                "Position reservation quantities must be positive and bounded"
            )
        if self.remaining_quantity.value > self.initial_quantity.value:
            raise InvalidReservationError(
                "Remaining position reservation exceeds its initial quantity"
            )

    @classmethod
    def create(cls, quantity: Quantity) -> PositionReservationState:
        quantity.require_positive()
        return cls(quantity, quantity)

    def consume(self, quantity: Quantity) -> PositionReservationState:
        return self._decrease(quantity, ReservationStatus.CONSUMED)

    def release(self, quantity: Quantity) -> PositionReservationState:
        return self._decrease(quantity, ReservationStatus.RELEASED)

    def expire(self) -> PositionReservationState:
        if self.status is not ReservationStatus.OPEN or self.remaining_quantity.is_zero:
            raise ReservationClosedError("Position reservation is already closed")
        return PositionReservationState(
            self.initial_quantity,
            Quantity.zero(),
            ReservationStatus.EXPIRED,
        )

    def _decrease(
        self, quantity: Quantity, terminal: ReservationStatus
    ) -> PositionReservationState:
        if self.status is not ReservationStatus.OPEN:
            raise ReservationClosedError("Position reservation is closed")
        quantity.require_positive()
        if quantity.value > self.remaining_quantity.value:
            raise InvalidReservationError(
                "Position reservation event exceeds the remaining quantity"
            )
        remaining = Quantity(decimal_subtract(self.remaining_quantity.value, quantity.value))
        status = terminal if remaining.is_zero else ReservationStatus.OPEN
        return PositionReservationState(self.initial_quantity, remaining, status)


def reservation_delta(event: ReservationEventType, amount: Decimal) -> Decimal:
    """Return the signed effect of one reservation event for replay."""

    value = ensure_decimal(amount, field_name="reservation_amount")
    if value <= 0:
        raise InvalidReservationError("Reservation event amount must be positive")
    if event is ReservationEventType.CREATED:
        return value
    if event in {
        ReservationEventType.PARTIALLY_CONSUMED,
        ReservationEventType.CONSUMED,
        ReservationEventType.PARTIALLY_RELEASED,
        ReservationEventType.RELEASED,
        ReservationEventType.EXPIRED,
    }:
        return -value
    raise InvalidReservationError(f"Unsupported reservation event: {event}")
