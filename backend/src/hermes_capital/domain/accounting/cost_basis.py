"""Weighted-average economic cost basis helpers."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from hermes_capital.domain.accounting.exceptions import CostBasisError
from hermes_capital.domain.common.precision import (
    decimal_add,
    decimal_divide,
    decimal_multiply,
    decimal_subtract,
    ensure_decimal,
)
from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.money import Money


@dataclass(frozen=True, slots=True)
class CostBasisPool:
    """Remaining quantity and exact economic cost for one fungibility pool."""

    quantity: Quantity
    cost: Money

    def __post_init__(self) -> None:
        if self.cost.amount < 0:
            raise CostBasisError("Economic cost basis cannot be negative")
        if self.quantity.is_zero and self.cost.amount != 0:
            raise CostBasisError("A closed quantity cannot retain economic cost")

    @classmethod
    def empty(cls, currency: str) -> CostBasisPool:
        return cls(Quantity.zero(), Money.zero(currency))

    def acquire(self, quantity: Quantity, cost: Money) -> CostBasisPool:
        quantity.require_positive()
        if cost.amount < 0 or cost.currency != self.cost.currency:
            raise CostBasisError("Acquisition cost is incompatible with the cost pool")
        return CostBasisPool(
            self.quantity + quantity,
            Money(decimal_add(self.cost.amount, cost.amount), self.cost.currency),
        )

    def allocate_disposal(
        self,
        quantity: Quantity,
        *,
        ratio_numerator: Decimal | None = None,
        ratio_denominator: Decimal | None = None,
    ) -> tuple[Money, CostBasisPool]:
        quantity.require_positive()
        if quantity.value > self.quantity.value:
            raise CostBasisError("Disposal quantity exceeds the cost-basis pool")
        if (ratio_numerator is None) != (ratio_denominator is None):
            raise CostBasisError("Cost-basis ratio requires numerator and denominator")
        if quantity.value == self.quantity.value and ratio_numerator is None:
            allocated = self.cost
        else:
            if ratio_numerator is not None and ratio_denominator is not None:
                if ratio_numerator <= 0 or ratio_denominator <= 0:
                    raise CostBasisError("Cost-basis ratio must be positive")
                ratio = decimal_divide(ratio_numerator, ratio_denominator)
            else:
                # Preserve rational cancellation such as (1/3) / (10/3) = 1/10
                # before converting back to the domain's Decimal convention.
                ratio_fraction = Fraction(quantity.value) / Fraction(self.quantity.value)
                ratio = decimal_divide(
                    Decimal(ratio_fraction.numerator), Decimal(ratio_fraction.denominator)
                )
            if ratio > 1:
                raise CostBasisError("Cost-basis ratio cannot exceed one")
            allocated = Money(decimal_multiply(self.cost.amount, ratio), self.cost.currency)
        remaining_quantity = self.quantity - quantity
        remaining_cost = Money(
            decimal_subtract(self.cost.amount, allocated.amount),
            self.cost.currency,
        )
        if remaining_quantity.is_zero:
            remaining_cost = Money.zero(self.cost.currency)
        if remaining_cost.amount < 0:
            raise CostBasisError("Cost-basis allocation would become negative")
        return allocated, CostBasisPool(remaining_quantity, remaining_cost)

    def to_dict(self) -> dict[str, str]:
        return {
            "quantity": str(self.quantity.value),
            "cost": str(self.cost.amount),
            "currency": self.cost.currency,
        }


def weighted_average_cost(quantity: Decimal, cost: Decimal) -> Decimal:
    """Return an exact bounded-context unit cost for diagnostics."""

    q = ensure_decimal(quantity, field_name="quantity")
    c = ensure_decimal(cost, field_name="cost")
    if q <= 0 or c < 0:
        raise CostBasisError("Weighted-average inputs are outside the supported range")
    return decimal_divide(c, q)
