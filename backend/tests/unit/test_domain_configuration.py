from datetime import UTC, datetime
from pathlib import Path

from hermes_capital.core.settings import load_project_settings
from hermes_capital.services.domain_configuration import build_draft_domain_configuration


def test_configuration_adapter_builds_only_a_draft_in_memory_graph() -> None:
    root = Path(__file__).parents[3]
    settings = load_project_settings(root)
    now = datetime(2026, 1, 2, 15, tzinfo=UTC)
    bundle = build_draft_domain_configuration(
        settings,
        now=now,
        identifiers={
            "fund_id": "FUND-00000001-0000-4000-8000-000000000001",
            "experiment_id": "EXPERIMENT-00000001-0000-4000-8000-000000000001",
            "mandate_id": "MANDATE-00000001-0000-4000-8000-000000000001",
            "risk_policy_id": "POLICY-00000001-0000-4000-8000-000000000001",
            "sustainability_policy_id": "POLICY-00000002-0000-4000-8000-000000000002",
            "cost_policy_id": "POLICY-00000003-0000-4000-8000-000000000003",
        },
    )

    assert bundle.fund.initial_capital.amount == 10000
    assert bundle.fund.status.value == "DRAFT"
    assert bundle.experiment.status.value == "DRAFT"
    assert bundle.risk_policy.profile.value == "AUTONOMOUS"
