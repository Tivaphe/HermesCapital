"""Small immutable valuation support types."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from hermes_capital.domain.valuation.enums import DataCategory, ValuationIssueCode


@dataclass(frozen=True, slots=True)
class ValuationIssue:
    """An explicit qualification; missing information is never silently zero."""

    code: ValuationIssueCode
    category: DataCategory
    message: str
    reference: str | None = None
    affects_nav: bool = True
    details: tuple[tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        if not self.message.strip():
            raise ValueError("Valuation issue message is required")
        object.__setattr__(self, "details", tuple(sorted(self.details)))

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code.value,
            "category": self.category.value,
            "message": self.message,
            "reference": self.reference,
            "affects_nav": self.affects_nav,
            "details": {key: value for key, value in self.details},
        }


@dataclass(frozen=True, slots=True)
class DecimalRatio:
    """A ratio retaining its exact Decimal numerator and denominator."""

    numerator: Decimal
    denominator: Decimal

    def __post_init__(self) -> None:
        if self.denominator == 0:
            raise ValueError("A ratio denominator cannot be zero")

    @property
    def value(self) -> Decimal:
        return self.numerator / self.denominator

    def to_dict(self) -> dict[str, str]:
        return {
            "numerator": str(self.numerator),
            "denominator": str(self.denominator),
            "value": str(self.value),
        }
