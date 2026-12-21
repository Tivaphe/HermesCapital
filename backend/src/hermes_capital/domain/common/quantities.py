"""Non-negative financial quantities and trading-step validation."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from hermes_capital.domain.common.exceptions import InvariantViolation
from hermes_capital.domain.common.precision import (
    decimal_add,
    decimal_subtract,
    ensure_decimal,
    is_multiple,
)


@dataclass(frozen=True, slots=True)
class Quantity:
    """A non-negative quantity; signed changes are not holdings."""

    value: Decimal

    def __post_init__(self) -> None:
        value = ensure_decimal(self.value, field_name="quantity")
        if value < 0:
            raise InvariantViolation("A held quantity cannot be negative")
        object.__setattr__(self, "value", value)

    @classmethod
    def from_value(cls, value: Decimal | str | int) -> Quantity:
        return cls(ensure_decimal(value, field_name="quantity"))

    @classmethod
    def zero(cls) -> Quantity:
        return cls(Decimal("0"))

    @property
    def is_zero(self) -> bool:
        return self.value == 0

    def require_positive(self) -> Quantity:
        if self.value <= 0:
            raise InvariantViolation("An order quantity must be strictly positive")
        return self

    def validate_constraints(
        self,
        *,
        minimum: Quantity | None = None,
        step: Decimal | str | None = None,
        allow_fractional: bool = True,
    ) -> None:
        """Validate an explicit minimum, step and fractional policy."""

        if minimum is not None and self.value < minimum.value:
            raise InvariantViolation("Quantity is below the minimum quantity")
        if not allow_fractional and self.value != self.value.to_integral_value():
            raise InvariantViolation("Fractional quantity is not allowed")
        if step is not None and not is_multiple(
            self.value, ensure_decimal(step, field_name="step")
        ):
            raise InvariantViolation("Quantity is not an exact multiple of the allowed step")

    def reserve(self, amount: Quantity) -> Quantity:
        if amount.value > self.value:
            raise InvariantViolation("Reserved quantity cannot exceed held quantity")
        return amount

    def __add__(self, other: Quantity) -> Quantity:
        return Quantity(decimal_add(self.value, other.value))

    def __sub__(self, other: Quantity) -> Quantity:
        result = decimal_subtract(self.value, other.value)
        if result < 0:
            raise InvariantViolation("Quantity subtraction would become negative")
        return Quantity(result)

    def to_dict(self) -> dict[str, str]:
        return {"value": str(self.value)}
