from datetime import UTC, datetime

from hermes_capital.domain.common.provenance import DataQuality, Provenance


def test_quality_state_is_serialized_explicitly() -> None:
    moment = datetime(2026, 1, 2, tzinfo=UTC)
    payload = Provenance("synthetic", moment, moment, quality=DataQuality.DELAYED).to_dict()

    assert payload["quality"] == "DELAYED"
