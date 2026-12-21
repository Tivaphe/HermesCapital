from datetime import UTC, datetime, timedelta

import pytest

from hermes_capital.domain.common.provenance import DataQuality, Provenance, ValidityWindow
from hermes_capital.domain.common.time import ensure_aware_utc


def test_future_available_data_is_not_admissible() -> None:
    decision = datetime(2026, 1, 2, 10, tzinfo=UTC)
    provenance = Provenance(
        "synthetic.news",
        observed_at=decision - timedelta(minutes=15),
        available_at=decision + timedelta(minutes=15),
        quality=DataQuality.FRESH,
    )

    assert provenance.was_available_at(decision) is False
    assert provenance.is_admissible_at(decision) is False


def test_unknown_availability_is_explicit() -> None:
    moment = datetime(2026, 1, 2, 10, tzinfo=UTC)
    provenance = Provenance("synthetic.news", observed_at=moment)

    assert provenance.was_available_at(moment) is None
    assert provenance.is_admissible_at(moment) is None


def test_validity_window() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    end = datetime(2026, 1, 3, tzinfo=UTC)
    window = ValidityWindow(start, end)

    assert window.contains(datetime(2026, 1, 2, tzinfo=UTC)) is True
    assert window.contains(end) is False


def test_naive_timestamp_is_rejected() -> None:
    with pytest.raises(ValueError):
        ensure_aware_utc(datetime(2026, 1, 2))
