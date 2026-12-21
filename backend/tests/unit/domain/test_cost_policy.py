from decimal import Decimal

from hermes_capital.domain.policies import CostPolicy


def test_cost_policy_marks_rates_as_simulation_assumptions() -> None:
    policy = CostPolicy.defaults("POLICY-00001900-0000-4000-8000-000000001900")

    assert policy.stocks_rate.ratio == Decimal("0.0010")
    assert policy.etfs_slippage.ratio == Decimal("0.0005")
