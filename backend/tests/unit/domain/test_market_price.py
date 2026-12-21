from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from hermes_capital.domain.common.provenance import Provenance
from hermes_capital.domain.instruments import Price, QuoteUnit


def test_price_with_future_availability_is_not_admissible() -> None:
    event = datetime(2026, 1, 2, 9, tzinfo=UTC)
    available = event + timedelta(hours=1)
    price = Price(
        "LISTING-00000001-0000-4000-8000-000000000001",
        Decimal("10"),
        QuoteUnit.standard("EUR"),
        event,
        available,
        Provenance("synthetic", event, available),
    )

    assert price.is_admissible_at(event) is False


def test_zero_price_is_not_used_as_missing_data() -> None:
    moment = datetime(2026, 1, 2, 9, tzinfo=UTC)
    with pytest.raises(ValueError):
        Price(
            "LISTING-00000002-0000-4000-8000-000000000002",
            Decimal("0"),
            QuoteUnit.standard("EUR"),
            moment,
            moment,
            Provenance("synthetic", moment, moment),
        )
