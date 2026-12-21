from decimal import Decimal

import pytest

from hermes_capital.domain.common.percentages import Percentage
from hermes_capital.domain.instruments.classifications import InstrumentType
from hermes_capital.domain.policies import (
    AbsoluteRestrictions,
    CostPolicy,
    InvestmentMandate,
    InvestmentStyle,
    InvestmentUniverse,
    RiskPolicy,
    RiskProfile,
    StrategicPermissions,
    SustainabilityMode,
    SustainabilityPolicy,
)

from .conftest import REFERENCE_TIME, business_id


def test_default_mandate_is_immutable_and_paper_only() -> None:
    mandate = InvestmentMandate(
        mandate_id=business_id("MANDATE", 1),
        version=1,
        effective_from=REFERENCE_TIME,
        owner_authority="owner",
        objective="Study a local agent",
        philosophy=InvestmentStyle.OPPORTUNISTIC_LONG_TERM,
        universe=InvestmentUniverse.default(),
    )

    assert mandate.restrictions.paper_only is True
    assert mandate.universe.allows(InstrumentType.ETF) is True
    with pytest.raises(AttributeError):
        mandate.constraints += ("new",)  # type: ignore[misc]


def test_later_mandate_requires_previous_version_reference() -> None:
    with pytest.raises(ValueError):
        InvestmentMandate(
            business_id("MANDATE", 2),
            2,
            REFERENCE_TIME,
            "owner",
            "objective",
        )

    mandate_v2 = InvestmentMandate(
        business_id("MANDATE", 2),
        2,
        REFERENCE_TIME,
        "owner",
        "objective",
        previous_mandate_id=business_id("MANDATE", 1),
        change_reason="review",
    )
    assert mandate_v2.previous_mandate_id == business_id("MANDATE", 1)


def test_risk_profiles_use_configurable_bounded_percentages() -> None:
    policy = RiskPolicy.profile_defaults(
        business_id("POLICY", 1),
        1,
        REFERENCE_TIME,
        RiskProfile.AUTONOMOUS,
    )

    assert policy.max_position == Percentage.from_percent(100)
    assert policy.max_crypto == Percentage.from_percent(100)
    assert [item.percent for item in policy.drawdown_review_thresholds] == [10, 20, 35, 50, 75, 90]
    with pytest.raises(ValueError):
        RiskPolicy(
            business_id("POLICY", 2),
            1,
            REFERENCE_TIME,
            RiskProfile.CUSTOM,
            Percentage.from_percent(100),
            Percentage.from_percent(100),
            Percentage.from_percent(100),
            Percentage.from_percent(100),
            Percentage.from_percent(0),
            True,
            True,
            (Percentage.from_percent(20), Percentage.from_percent(10)),
        )


def test_esg_exclusion_is_not_the_same_as_preference() -> None:
    policy = SustainabilityPolicy(
        business_id("POLICY", 3),
        1,
        SustainabilityMode.PREFERENCE,
        environment=80,
        sector_preferences=(("renewables", 100),),
        strict_exclusions=frozenset({"fossil_fuels"}),
    )

    assert policy.sector_score("renewables") == 100
    assert policy.is_excluded("fossil_fuels") is True
    assert policy.is_excluded("renewables") is False


def test_cost_assumptions_match_reference_ratios() -> None:
    policy = CostPolicy.defaults(business_id("POLICY", 4))

    assert policy.stocks_rate.ratio == Decimal("0.0010")
    assert policy.crypto_slippage.ratio == Decimal("0.0010")
    with pytest.raises(ValueError):
        AbsoluteRestrictions(margin=True)
    with pytest.raises(ValueError):
        StrategicPermissions(modify_source_code=True)
