"""Immutable Decimal money value object."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from hermes_capital.domain.common.exceptions import IncompatibleCurrencyError, InvariantViolation
from hermes_capital.domain.common.precision import (
    RoundingPolicy,
    decimal_add,
    decimal_divide,
    decimal_multiply,
    decimal_subtract,
    ensure_decimal,
    quantize_decimal,
)


@dataclass(frozen=True, slots=True)
class Money:
    """A signed amount associated with a three-letter currency code.

    ``Money`` deliberately does not decide whether a currency is registered;
    that responsibility belongs to ``CurrencyRegistry``. This keeps the value
    object usable for reconstruction and for explicitly named test currencies.
    """

    amount: Decimal
    currency: str

    def __post_init__(self) -> None:
        if isinstance(self.amount, (bool, float)):
            raise TypeError(
                "Money amount must be Decimal, string or integer; float/bool are forbidden"
            )
        amount = ensure_decimal(self.amount, field_name="amount")
        if not isinstance(self.currency, str):
            raise InvariantViolation("currency must be a string")
        currency = self.currency.strip()
        if (
            len(currency) != 3
            or not currency.isascii()
            or not currency.isalpha()
            or not currency.isupper()
        ):
            raise InvariantViolation("currency must be a three-letter alphabetic code")
        object.__setattr__(self, "amount", amount)
        object.__setattr__(self, "currency", currency)

    @classmethod
    def from_string(cls, amount: str, currency: str) -> Money:
        """Create a money value from a decimal string without float conversion."""

        return cls(ensure_decimal(amount, field_name="amount"), currency)

    @classmethod
    def zero(cls, currency: str) -> Money:
        return cls(Decimal("0"), currency)

    def _require_same_currency(self, other: Money) -> None:
        if self.currency != other.currency:
            raise IncompatibleCurrencyError(
                "Explicit currency conversion is required",
                details={"left": self.currency, "right": other.currency},
            )

    def __add__(self, other: Money) -> Money:
        self._require_same_currency(other)
        return Money(decimal_add(self.amount, other.amount), self.currency)

    def __sub__(self, other: Money) -> Money:
        self._require_same_currency(other)
        return Money(decimal_subtract(self.amount, other.amount), self.currency)

    def __neg__(self) -> Money:
        return Money(-self.amount, self.currency)

    def __mul__(self, coefficient: Decimal | int) -> Money:
        value = ensure_decimal(coefficient, field_name="coefficient")
        return Money(decimal_multiply(self.amount, value), self.currency)

    def __rmul__(self, coefficient: Decimal | int) -> Money:
        return self * coefficient

    def __truediv__(self, coefficient: Decimal | int) -> Money:
        value = ensure_decimal(coefficient, field_name="coefficient")
        return Money(decimal_divide(self.amount, value), self.currency)

    def __lt__(self, other: Money) -> bool:
        self._require_same_currency(other)
        return self.amount < other.amount

    def __le__(self, other: Money) -> bool:
        self._require_same_currency(other)
        return self.amount <= other.amount

    def __gt__(self, other: Money) -> bool:
        self._require_same_currency(other)
        return self.amount > other.amount

    def __ge__(self, other: Money) -> bool:
        self._require_same_currency(other)
        return self.amount >= other.amount

    def quantize(
        self,
        quantum: Decimal | str,
        *,
        rounding: RoundingPolicy = RoundingPolicy.HALF_EVEN,
    ) -> Money:
        return Money(quantize_decimal(self.amount, quantum, rounding=rounding), self.currency)

    def to_dict(self) -> dict[str, str]:
        return {"amount": str(self.amount), "currency": self.currency}

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> Money:
        return cls.from_string(str(value["amount"]), str(value["currency"]))

    def __str__(self) -> str:
        return f"{self.amount} {self.currency}"
