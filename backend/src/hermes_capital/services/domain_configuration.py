"""Adapters from M01 configuration to in-memory M02 domain objects.

This module is deliberately outside the domain: YAML and Pydantic remain
configuration concerns, while the returned objects are pure immutable values.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from hermes_capital.core.settings import ProjectSettings
from hermes_capital.domain.common.identifiers import (
    ExperimentId,
    FundId,
    MandateId,
    PolicyId,
    new_business_id,
)
from hermes_capital.domain.common.percentages import Rate
from hermes_capital.domain.currencies import CurrencyRegistry
from hermes_capital.domain.money import Money
from hermes_capital.domain.policies import (
    CostPolicy,
    InvestmentMandate,
    InvestmentStyle,
    RiskPolicy,
    RiskProfile,
    SustainabilityMode,
    SustainabilityPolicy,
)
from hermes_capital.domain.portfolio import Experiment, Fund, FundStatus


@dataclass(frozen=True, slots=True)
class DomainConfigurationBundle:
    """A draft in-memory configuration; it does not create an official fund."""

    currencies: CurrencyRegistry
    experiment: Experiment
    fund: Fund
    mandate: InvestmentMandate
    risk_policy: RiskPolicy
    sustainability_policy: SustainabilityPolicy
    cost_policy: CostPolicy


def _identifier(values: dict[str, str], key: str, prefix: str) -> str:
    return values.get(key, new_business_id(prefix))


def _style(value: str) -> InvestmentStyle:
    normalized = value.strip().upper()
    if normalized == "OPPORTUNISTIC_LONG_TERM":
        return InvestmentStyle.OPPORTUNISTIC_LONG_TERM
    for style in InvestmentStyle:
        if style.value == normalized:
            return style
    return InvestmentStyle.CUSTOM


def _risk_profile(value: str) -> RiskProfile:
    normalized = value.strip().upper()
    return next(
        (profile for profile in RiskProfile if profile.value == normalized),
        RiskProfile.AUTONOMOUS,
    )


def build_draft_domain_configuration(
    settings: ProjectSettings,
    *,
    now: datetime,
    identifiers: dict[str, str] | None = None,
) -> DomainConfigurationBundle:
    """Adapt validated M01 settings to a draft, non-persistent domain graph."""

    values = identifiers or {}
    fund_id = FundId(_identifier(values, "fund_id", "FUND"))
    experiment_id = ExperimentId(_identifier(values, "experiment_id", "EXPERIMENT"))
    mandate_id = MandateId(_identifier(values, "mandate_id", "MANDATE"))
    risk_policy_id = PolicyId(_identifier(values, "risk_policy_id", "POLICY"))
    sustainability_policy_id = PolicyId(_identifier(values, "sustainability_policy_id", "POLICY"))
    cost_policy_id = PolicyId(_identifier(values, "cost_policy_id", "POLICY"))

    fund_data = settings.fund.fund
    fund_extra = settings.fund.model_extra or {}
    risk_data: dict[str, Any] = dict(fund_extra.get("risk") or {})
    risk_profile = _risk_profile(str(risk_data.get("profile", "AUTONOMOUS")))
    risk_policy = RiskPolicy.profile_defaults(risk_policy_id, 1, now, risk_profile)

    fees: dict[str, Any] = dict(fund_extra.get("fees") or {})
    slippage: dict[str, Any] = dict(fund_extra.get("slippage") or {})
    cost_policy = CostPolicy(
        policy_id=cost_policy_id,
        version=1,
        stocks_rate=Rate.from_ratio(str(fees.get("stocks_rate", "0.0010"))),
        etfs_rate=Rate.from_ratio(str(fees.get("etfs_rate", "0.0010"))),
        crypto_rate=Rate.from_ratio(str(fees.get("crypto_rate", "0.0020"))),
        forex_rate=Rate.from_ratio(str(fees.get("forex_rate", "0.0015"))),
        stocks_slippage=Rate.from_ratio(str(slippage.get("stocks_rate", "0.0005"))),
        etfs_slippage=Rate.from_ratio(str(slippage.get("etfs_rate", "0.0005"))),
        crypto_slippage=Rate.from_ratio(str(slippage.get("crypto_rate", "0.0010"))),
    )

    sustainability = SustainabilityPolicy(
        sustainability_policy_id,
        1,
        SustainabilityMode.NEUTRAL,
    )
    investment_data: dict[str, Any] = dict(fund_extra.get("investment") or {})
    mandate = InvestmentMandate(
        mandate_id=mandate_id,
        version=1,
        effective_from=now,
        owner_authority="owner",
        objective="Study autonomous management of a fictitious portfolio",
        philosophy=_style(str(investment_data.get("philosophy", "CUSTOM"))),
        risk_policy_id=risk_policy_id,
        sustainability_policy_id=sustainability_policy_id,
        cost_policy_id=cost_policy_id,
    )
    experiment = Experiment(
        experiment_id=experiment_id,
        name="Hermes Capital draft experiment",
        description="Draft graph created from validated configuration; not official.",
        protocol_version="0.7.1-dev",
        engine_version="0.7.1-dev",
        created_at=now,
        configuration_reference="config/defaults/fund.yaml",
    )
    fund = Fund(
        fund_id=fund_id,
        experiment_id=experiment_id,
        name=fund_data.name,
        base_currency=fund_data.base_currency,
        initial_capital=Money(fund_data.initial_capital, fund_data.base_currency),
        status=FundStatus.DRAFT,
        created_at=now,
        active_mandate_id=mandate_id,
        mandate_version=1,
    )

    return DomainConfigurationBundle(
        currencies=CurrencyRegistry.default(),
        experiment=experiment,
        fund=fund,
        mandate=mandate,
        risk_policy=risk_policy,
        sustainability_policy=sustainability,
        cost_policy=cost_policy,
    )
