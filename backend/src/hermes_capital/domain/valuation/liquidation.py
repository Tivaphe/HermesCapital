"""Hypothetical liquidation estimate types."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from hermes_capital.domain.money import Money
from hermes_capital.domain.valuation.types import ValuationIssue


@dataclass(frozen=True, slots=True)
class LiquidationEstimate:
    """Read-only estimate, never an order or an accounting movement."""

    enabled: bool
    gross_proceeds: Money | None
    slippage_cost: Money | None
    commission_cost: Money | None
    fx_cost: Money | None
    net_proceeds: Money | None
    complete: bool
    issues: tuple[ValuationIssue, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "issues", tuple(self.issues))

    def to_dict(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "gross_proceeds": None
            if self.gross_proceeds is None
            else self.gross_proceeds.to_dict(),
            "slippage_cost": None if self.slippage_cost is None else self.slippage_cost.to_dict(),
            "commission_cost": None
            if self.commission_cost is None
            else self.commission_cost.to_dict(),
            "fx_cost": None if self.fx_cost is None else self.fx_cost.to_dict(),
            "net_proceeds": None if self.net_proceeds is None else self.net_proceeds.to_dict(),
            "complete": self.complete,
            "issues": [issue.to_dict() for issue in self.issues],
        }
