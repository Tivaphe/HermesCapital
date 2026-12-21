from datetime import UTC, datetime

from hermes_capital.domain.common.provenance import DataQuality, Provenance


def test_missing_quality_is_not_zero_or_fresh() -> None:
    metadata = Provenance(
        "synthetic", datetime(2026, 1, 2, tzinfo=UTC), quality=DataQuality.MISSING
    )

    assert metadata.quality is DataQuality.MISSING
    assert metadata.available_at is None
