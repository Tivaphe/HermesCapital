from hermes_capital.domain.portfolio import Experiment

from .conftest import REFERENCE_TIME, business_id


def test_experiment_is_not_a_fund_or_session() -> None:
    experiment = Experiment(
        business_id("EXPERIMENT", 1400), "Protocol", "1", "engine", created_at=REFERENCE_TIME
    )

    assert experiment.experiment_id.startswith("EXPERIMENT-")
    assert experiment.protocol_version == "1"
