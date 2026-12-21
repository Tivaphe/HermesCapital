"""Immutable valuation request."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from hermes_capital.domain.common.time import ensure_aware_utc
from hermes_capital.domain.valuation.enums import AccountingRevisionKind, KnowledgeMode


@dataclass(frozen=True, slots=True)
class ValuationQuery:
    """All temporal and policy inputs required for one deterministic run."""

    request_id: str
    experiment_id: str
    fund_id: str
    valuation_as_of: datetime
    knowledge_cutoff: datetime
    generated_at: datetime
    accounting_revision_kind: AccountingRevisionKind = AccountingRevisionKind.LATEST
    accounting_revision: int | None = None
    base_currency: str = "EUR"
    price_policy_id: str = "valuation-default"
    price_policy_version: int = 1
    fx_policy_id: str = "valuation-default"
    fx_policy_version: int = 1
    quality_scope: str = "STRICT"
    include_liquidation: bool = False
    reporting_timezone: str = "UTC"
    correlation_id: str = "valuation"
    knowledge_mode: KnowledgeMode = KnowledgeMode.AS_KNOWN

    def __post_init__(self) -> None:
        valuation_at = ensure_aware_utc(self.valuation_as_of)
        cutoff = ensure_aware_utc(self.knowledge_cutoff)
        generated = ensure_aware_utc(self.generated_at)
        if not self.request_id.strip() or not self.fund_id.strip():
            raise ValueError("Valuation request and fund identities are required")
        if self.accounting_revision_kind is AccountingRevisionKind.EXPLICIT and (
            self.accounting_revision is None or self.accounting_revision < 0
        ):
            raise ValueError("An explicit non-negative accounting revision is required")
        if self.price_policy_version < 1 or self.fx_policy_version < 1:
            raise ValueError("Policy versions must be positive")
        object.__setattr__(self, "valuation_as_of", valuation_at)
        object.__setattr__(self, "knowledge_cutoff", cutoff)
        object.__setattr__(self, "generated_at", generated)
        object.__setattr__(self, "base_currency", self.base_currency.strip().upper())
        object.__setattr__(self, "reporting_timezone", self.reporting_timezone.strip())

    @property
    def effective_knowledge_mode(self) -> KnowledgeMode:
        return self.knowledge_mode

    def to_dict(self) -> dict[str, Any]:
        return {
            "request_id": self.request_id,
            "experiment_id": self.experiment_id,
            "fund_id": self.fund_id,
            "valuation_as_of": self.valuation_as_of.isoformat().replace("+00:00", "Z"),
            "knowledge_cutoff": self.knowledge_cutoff.isoformat().replace("+00:00", "Z"),
            "generated_at": self.generated_at.isoformat().replace("+00:00", "Z"),
            "accounting_revision_kind": self.accounting_revision_kind.value,
            "accounting_revision": self.accounting_revision,
            "base_currency": self.base_currency,
            "price_policy_id": self.price_policy_id,
            "price_policy_version": self.price_policy_version,
            "fx_policy_id": self.fx_policy_id,
            "fx_policy_version": self.fx_policy_version,
            "quality_scope": self.quality_scope,
            "include_liquidation": self.include_liquidation,
            "reporting_timezone": self.reporting_timezone,
            "correlation_id": self.correlation_id,
            "knowledge_mode": self.knowledge_mode.value,
        }
