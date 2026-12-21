from hermes_capital.domain.policies import RiskPolicy, RiskProfile

from .conftest import REFERENCE_TIME, business_id


def test_risk_policy_serialization_has_stable_enum_values() -> None:
    policy = RiskPolicy.profile_defaults(
        business_id("POLICY", 1500), 1, REFERENCE_TIME, RiskProfile.BALANCED
    )

    payload = policy.to_dict()
    assert payload["profile"] == "BALANCED"
    assert payload["max_position"]["percent"] == "20.0"
