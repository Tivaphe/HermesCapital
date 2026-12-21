"""Deterministic allocation output types."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from hermes_capital.domain.money import Money


@dataclass(frozen=True, slots=True)
class AllocationLine:
    """One allocation bucket; unknown amounts retain an unknown weight."""

    key: str
    label: str
    amount: Money | None
    weight: Decimal | None
    category: str
    reference: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "label": self.label,
            "amount": None if self.amount is None else self.amount.to_dict(),
            "weight": None if self.weight is None else str(self.weight),
            "category": self.category,
            "reference": self.reference,
        }


@dataclass(frozen=True, slots=True)
class AllocationResult:
    """Allocation grouped by a documented denominator."""

    denominator_name: str
    denominator: Money | None
    lines: tuple[AllocationLine, ...]
    complete: bool

    def __post_init__(self) -> None:
        object.__setattr__(self, "lines", tuple(self.lines))

    def to_dict(self) -> dict[str, Any]:
        return {
            "denominator_name": self.denominator_name,
            "denominator": None if self.denominator is None else self.denominator.to_dict(),
            "complete": self.complete,
            "lines": [line.to_dict() for line in self.lines],
        }
