from datetime import UTC, datetime, timedelta
from decimal import Decimal

from hermes_capital.domain.orders import MarketObservation, MarketSession

NOW = datetime(2026, 1, 2, 15, 0, tzinfo=UTC)


def test_market_session_rejects_future_evidence_and_exposes_exact_spread() -> None:
    market_session = MarketSession(
        "SESSION-TEST",
        NOW - timedelta(hours=1),
        NOW + timedelta(hours=1),
        "Europe/Paris",
    )
    observation = MarketObservation(
        observation_id="OBS-TEST",
        instrument_id="INSTRUMENT-TEST",
        listing_id="LISTING-TEST",
        source="synthetic.test",
        market_event_at=NOW - timedelta(seconds=1),
        available_at=NOW,
        recorded_at=NOW,
        quote_currency="EUR",
        bid=Decimal("99.90"),
        ask=Decimal("100.00"),
        session=market_session,
    )

    assert observation.spread() == Decimal("0.10")
    assert observation.admissible_at(NOW, NOW - timedelta(minutes=1)) is True
    assert observation.admissible_at(NOW + timedelta(hours=2), NOW - timedelta(minutes=1)) is False
