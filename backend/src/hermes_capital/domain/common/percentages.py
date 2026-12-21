"""Explicit ratio, percentage and basis-point value objects."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from hermes_capital.domain.common.exceptions import InvariantViolation
from hermes_capital.domain.common.precision import decimal_divide, decimal_multiply, ensure_decimal


@dataclass(frozen=True, slots=True)
class Percentage:
    """A bounded percentage stored internally as a ratio from 0 to 1."""

    ratio: Decimal

    def __post_init__(self) -> None:
        value = ensure_decimal(self.ratio, field_name="percentage")
        if value < 0 or value > 1:
            raise InvariantViolation("Percentage ratio must be between 0 and 1")
        object.__setattr__(self, "ratio", value)

    @classmethod
    def from_ratio(cls, ratio: Decimal | str | int) -> Percentage:
        return cls(ensure_decimal(ratio, field_name="ratio"))

    @classmethod
    def from_percent(cls, percent: Decimal | str | int) -> Percentage:
        value = ensure_decimal(percent, field_name="percent")
        return cls(decimal_divide(value, Decimal("100")))

    @property
    def percent(self) -> Decimal:
        return decimal_multiply(self.ratio, Decimal("100"))

    def to_dict(self) -> dict[str, str]:
        return {"ratio": str(self.ratio), "percent": str(self.percent)}


@dataclass(frozen=True, slots=True)
class Rate:
    """A non-negative ratio used for costs, slippage or other rates."""

    ratio: Decimal

    def __post_init__(self) -> None:
        value = ensure_decimal(self.ratio, field_name="rate")
        if value < 0:
            raise InvariantViolation("Rate cannot be negative")
        object.__setattr__(self, "ratio", value)

    @classmethod
    def from_ratio(cls, ratio: Decimal | str | int) -> Rate:
        return cls(ensure_decimal(ratio, field_name="rate"))

    @classmethod
    def from_percent(cls, percent: Decimal | str | int) -> Rate:
        return cls(decimal_divide(ensure_decimal(percent), Decimal("100")))

    def to_dict(self) -> dict[str, str]:
        return {"ratio": str(self.ratio), "percent": str(self.ratio * Decimal("100"))}


@dataclass(frozen=True, slots=True)
class BasisPoints:
    """A non-negative number of basis points, where 10,000 bp equals 1."""

    value: Decimal

    def __post_init__(self) -> None:
        value = ensure_decimal(self.value, field_name="basis_points")
        if value < 0:
            raise InvariantViolation("Basis points cannot be negative")
        object.__setattr__(self, "value", value)

    @classmethod
    def from_ratio(cls, ratio: Decimal | str | int) -> BasisPoints:
        return cls(decimal_multiply(ensure_decimal(ratio), Decimal("10000")))

    @property
    def ratio(self) -> Decimal:
        return decimal_divide(self.value, Decimal("10000"))

    def to_dict(self) -> dict[str, str]:
        return {"basis_points": str(self.value), "ratio": str(self.ratio)}
