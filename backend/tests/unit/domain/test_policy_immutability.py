from dataclasses import FrozenInstanceError

import pytest

from hermes_capital.domain.policies import SustainabilityMode, SustainabilityPolicy

from .conftest import business_id


def test_nested_policy_collections_are_immutable() -> None:
    policy = SustainabilityPolicy(
        business_id("POLICY", 800),
        1,
        SustainabilityMode.NEUTRAL,
        sector_preferences=(("renewables", 10),),
        strict_exclusions=frozenset({"fossil_fuels"}),
    )

    with pytest.raises(FrozenInstanceError):
        policy.version = 2  # type: ignore[misc]
    assert isinstance(policy.sector_preferences, tuple)
    assert isinstance(policy.strict_exclusions, frozenset)
