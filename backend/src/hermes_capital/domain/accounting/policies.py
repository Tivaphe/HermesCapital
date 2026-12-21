"""Versioned accounting policies used by the M03 service."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from hermes_capital.domain.accounting.exceptions import AccountingPolicyError
from hermes_capital.domain.common.identifiers import AccountingPolicyId


class SettlementPolicy(StrEnum):
    """Settlement convention currently supported by the simulation."""

    IMMEDIATE_SIMULATED_SETTLEMENT = "IMMEDIATE_SIMULATED_SETTLEMENT"


class CostBasisMethod(StrEnum):
    """Economic cost method for fungible holdings."""

    WEIGHTED_AVERAGE = "WEIGHTED_AVERAGE"


@dataclass(frozen=True, slots=True)
class AccountingPolicy:
    """An immutable policy version referenced by every journal transaction."""

    policy_id: AccountingPolicyId
    version: int
    accounting_currency: str = "EUR"
    settlement_policy: SettlementPolicy = SettlementPolicy.IMMEDIATE_SIMULATED_SETTLEMENT
    cost_basis_method: CostBasisMethod = CostBasisMethod.WEIGHTED_AVERAGE
    allow_external_capital: bool = False
    allow_margin: bool = False
    allow_short: bool = False

    def __post_init__(self) -> None:
        if self.version < 1:
            raise AccountingPolicyError("Accounting policy version must be positive")
        currency = self.accounting_currency.strip().upper()
        if currency != "EUR":
            raise AccountingPolicyError("M03 accounting currency is EUR")
        if self.allow_external_capital or self.allow_margin or self.allow_short:
            raise AccountingPolicyError(
                "M03 policy cannot enable external capital, margin or shorting"
            )
        object.__setattr__(self, "accounting_currency", currency)
