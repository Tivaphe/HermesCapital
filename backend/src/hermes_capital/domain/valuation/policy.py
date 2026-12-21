"""Versioned deterministic valuation policy."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum
from typing import Any

from hermes_capital.domain.common.exceptions import InvariantViolation
from hermes_capital.domain.common.precision import ensure_decimal
from hermes_capital.domain.valuation.enums import DataCategory, KnowledgeMode


class PriceSelectionRule(StrEnum):
    """Ordered observation preference."""

    CLOSE = "CLOSE"
    LAST = "LAST"
    MID = "MID"
    BID = "BID"
    REFERENCE = "REFERENCE"


class StaleHandling(StrEnum):
    """Explicit stale-data treatment."""

    WARN = "WARN"
    REJECT = "REJECT"


@dataclass(frozen=True, slots=True)
class FreshnessRule:
    """Maximum age in seconds for one data category."""

    category: DataCategory
    max_age_seconds: int | None
    stale_handling: StaleHandling = StaleHandling.WARN

    def __post_init__(self) -> None:
        if self.max_age_seconds is not None and self.max_age_seconds < 0:
            raise InvariantViolation("Freshness maximum age cannot be negative")

    def to_dict(self) -> dict[str, Any]:
        return {
            "category": self.category.value,
            "max_age_seconds": self.max_age_seconds,
            "stale_handling": self.stale_handling.value,
        }


@dataclass(frozen=True, slots=True)
class LiquidationPolicy:
    """Strictly hypothetical sale assumptions."""

    enabled: bool = False
    price_rule: PriceSelectionRule = PriceSelectionRule.BID
    slippage_rate: Decimal = Decimal("0")
    commission_rate: Decimal = Decimal("0")
    fx_spread_rate: Decimal = Decimal("0")

    def __post_init__(self) -> None:
        for name in ("slippage_rate", "commission_rate", "fx_spread_rate"):
            value = ensure_decimal(getattr(self, name), field_name=name)
            if value < 0 or value >= 1:
                raise InvariantViolation(f"{name} must be between zero and one")
            object.__setattr__(self, name, value)

    def to_dict(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "price_rule": self.price_rule.value,
            "slippage_rate": str(self.slippage_rate),
            "commission_rate": str(self.commission_rate),
            "fx_spread_rate": str(self.fx_spread_rate),
        }


@dataclass(frozen=True, slots=True)
class ValuationPolicy:
    """Versioned policy captured by every valuation result."""

    policy_id: str = "valuation-default"
    version: int = 1
    base_currency: str = "EUR"
    knowledge_mode: KnowledgeMode = KnowledgeMode.AS_KNOWN
    price_priority: tuple[PriceSelectionRule, ...] = (
        PriceSelectionRule.CLOSE,
        PriceSelectionRule.LAST,
        PriceSelectionRule.MID,
        PriceSelectionRule.REFERENCE,
    )
    freshness_rules: tuple[FreshnessRule, ...] = (
        FreshnessRule(DataCategory.EQUITY, 86400),
        FreshnessRule(DataCategory.ETF, 86400),
        FreshnessRule(DataCategory.CRYPTO, 3600),
        FreshnessRule(DataCategory.FX, 86400),
        FreshnessRule(DataCategory.ACCOUNTING, None),
    )
    stale_handling: StaleHandling = StaleHandling.WARN
    require_price_for_nav: bool = True
    require_fx_for_nav: bool = True
    include_reserved_cash: bool = True
    liquidation: LiquidationPolicy = field(default_factory=LiquidationPolicy)
    allocation_denominator: str = "NAV"
    algorithm_version: str = "m05-deterministic-1"

    def __post_init__(self) -> None:
        currency = self.base_currency.strip().upper()
        if len(currency) != 3 or not currency.isascii() or not currency.isalpha():
            raise InvariantViolation("Valuation base currency must be a three-letter code")
        if self.version < 1 or not self.policy_id.strip() or not self.algorithm_version.strip():
            raise InvariantViolation("Valuation policy identity and version are required")
        if not self.price_priority:
            raise InvariantViolation("At least one price-selection rule is required")
        if len({rule for rule in self.price_priority}) != len(self.price_priority):
            raise InvariantViolation("Price-selection rules must be unique")
        if self.allocation_denominator not in {"NAV", "GROSS_ASSETS"}:
            raise InvariantViolation("Unsupported allocation denominator")
        object.__setattr__(self, "base_currency", currency)
        object.__setattr__(self, "policy_id", self.policy_id.strip())
        object.__setattr__(self, "algorithm_version", self.algorithm_version.strip())
        object.__setattr__(self, "freshness_rules", tuple(self.freshness_rules))

    def freshness_for(self, category: DataCategory) -> FreshnessRule:
        for rule in self.freshness_rules:
            if rule.category is category:
                return rule
        return FreshnessRule(category, None, self.stale_handling)

    def to_dict(self) -> dict[str, Any]:
        return {
            "policy_id": self.policy_id,
            "version": self.version,
            "base_currency": self.base_currency,
            "knowledge_mode": self.knowledge_mode.value,
            "price_priority": [rule.value for rule in self.price_priority],
            "freshness_rules": [rule.to_dict() for rule in self.freshness_rules],
            "stale_handling": self.stale_handling.value,
            "require_price_for_nav": self.require_price_for_nav,
            "require_fx_for_nav": self.require_fx_for_nav,
            "include_reserved_cash": self.include_reserved_cash,
            "liquidation": self.liquidation.to_dict(),
            "allocation_denominator": self.allocation_denominator,
            "algorithm_version": self.algorithm_version,
        }
