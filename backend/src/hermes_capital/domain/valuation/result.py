"""Immutable valuation result types."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from hermes_capital.domain.instruments.price import Price
from hermes_capital.domain.money import Money
from hermes_capital.domain.valuation.allocation import AllocationResult
from hermes_capital.domain.valuation.enums import CompletenessStatus, QualityStatus, SelectionStatus
from hermes_capital.domain.valuation.liquidation import LiquidationEstimate
from hermes_capital.domain.valuation.policy import PriceSelectionRule, ValuationPolicy
from hermes_capital.domain.valuation.query import ValuationQuery
from hermes_capital.domain.valuation.snapshot import (
    AccountingSnapshot,
    PortfolioSnapshot,
    PositionSnapshotInput,
)
from hermes_capital.domain.valuation.types import ValuationIssue


@dataclass(frozen=True, slots=True)
class PriceSelection:
    """Selected or rejected observation retained for audit."""

    status: SelectionStatus
    rule: PriceSelectionRule | None
    price: Price | None
    issue: ValuationIssue | None = None

    @property
    def reference(self) -> str | None:
        return None if self.price is None else self.price.provenance.reference

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status.value,
            "rule": None if self.rule is None else self.rule.value,
            "price": None if self.price is None else self.price.to_dict(),
            "issue": None if self.issue is None else self.issue.to_dict(),
        }


@dataclass(frozen=True, slots=True)
class CashValuation:
    """Native cash plus optional base-currency value."""

    cash: Any
    base_value: Money | None
    fx_reference: str | None
    issue: ValuationIssue | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "cash": self.cash.to_dict(),
            "base_value": None if self.base_value is None else self.base_value.to_dict(),
            "fx_reference": self.fx_reference,
            "issue": None if self.issue is None else self.issue.to_dict(),
        }


@dataclass(frozen=True, slots=True)
class PositionValuation:
    """Market and carrying values for one position without mutating the position."""

    position: PositionSnapshotInput
    price_selection: PriceSelection
    native_market_value: Money | None
    base_market_value: Money | None
    carrying_value: Money | None
    unrealized_gain: Money | None
    fx_reference: str | None
    issue: ValuationIssue | None = None

    @property
    def quality(self) -> str:
        if self.issue is not None:
            return "UNKNOWN"
        return "KNOWN"

    def to_dict(self) -> dict[str, Any]:
        return {
            "position": self.position.to_dict(),
            "price_selection": self.price_selection.to_dict(),
            "native_market_value": None
            if self.native_market_value is None
            else self.native_market_value.to_dict(),
            "base_market_value": None
            if self.base_market_value is None
            else self.base_market_value.to_dict(),
            "carrying_value": None
            if self.carrying_value is None
            else self.carrying_value.to_dict(),
            "unrealized_gain": None
            if self.unrealized_gain is None
            else self.unrealized_gain.to_dict(),
            "fx_reference": self.fx_reference,
            "quality": self.quality,
            "issue": None if self.issue is None else self.issue.to_dict(),
        }


@dataclass(frozen=True, slots=True)
class ValuationResult:
    """Complete or explicitly partial NAV result."""

    query: ValuationQuery
    policy: ValuationPolicy
    snapshot: PortfolioSnapshot
    accounting: AccountingSnapshot
    status: QualityStatus
    completeness: CompletenessStatus
    cash: tuple[CashValuation, ...]
    positions: tuple[PositionValuation, ...]
    cash_settled: Money | None
    cash_reserved: Money | None
    cash_available: Money | None
    market_value: Money | None
    receivables: Money | None
    gross_assets: Money | None
    liabilities: Money | None
    nav: Money | None
    carrying_value: Money | None
    realized_result: Money | None
    unrealized_result: Money | None
    total_result: Money | None
    simple_return: Decimal | None
    allocations: AllocationResult
    liquidation: LiquidationEstimate | None
    issues: tuple[ValuationIssue, ...] = ()
    generated_snapshot_id: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "cash", tuple(self.cash))
        object.__setattr__(self, "positions", tuple(self.positions))
        object.__setattr__(self, "issues", tuple(self.issues))

    def to_dict(self) -> dict[str, Any]:
        money_fields = {
            name: None if value is None else value.to_dict()
            for name, value in (
                ("cash_settled", self.cash_settled),
                ("cash_reserved", self.cash_reserved),
                ("cash_available", self.cash_available),
                ("market_value", self.market_value),
                ("receivables", self.receivables),
                ("gross_assets", self.gross_assets),
                ("liabilities", self.liabilities),
                ("nav", self.nav),
                ("carrying_value", self.carrying_value),
                ("realized_result", self.realized_result),
                ("unrealized_result", self.unrealized_result),
                ("total_result", self.total_result),
            )
        }
        return {
            "contract_version": "m05.valuation-result.v1",
            "query": self.query.to_dict(),
            "policy": self.policy.to_dict(),
            "snapshot": self.snapshot.to_dict(),
            "accounting": self.accounting.to_dict(),
            "status": self.status.value,
            "completeness": self.completeness.value,
            "cash": [item.to_dict() for item in self.cash],
            "positions": [item.to_dict() for item in self.positions],
            **money_fields,
            "simple_return": None if self.simple_return is None else str(self.simple_return),
            "allocations": self.allocations.to_dict(),
            "liquidation": None if self.liquidation is None else self.liquidation.to_dict(),
            "issues": [issue.to_dict() for issue in self.issues],
            "generated_snapshot_id": self.generated_snapshot_id,
        }
