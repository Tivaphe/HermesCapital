from hermes_capital.domain.policies import SustainabilityMode, SustainabilityPolicy


def test_unknown_esg_data_can_require_review_without_inventing_score() -> None:
    policy = SustainabilityPolicy(
        "POLICY-00002100-0000-4000-8000-000000002100", 1, SustainabilityMode.NEUTRAL
    )

    assert policy.unknown_data_requires_review is True
    assert policy.sector_score("unknown") is None
