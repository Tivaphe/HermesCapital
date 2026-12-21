from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from hermes_capital.domain.market_data import (
    AdjustmentBasis,
    EligibilityScope,
    Granularity,
    MarketDataProvenance,
    MarketDataQuality,
    ObservationType,
    OHLCVBar,
    QuoteObservation,
    SessionState,
    ValidationStatus,
)
from hermes_capital.providers.synthetic import SyntheticMarketProvider

NOW = datetime(2026, 1, 2, 16, tzinfo=UTC)


def test_quote_rejects_crossed_market() -> None:
    provider = SyntheticMarketProvider()
    price = provider.fixture_price(
        observation_id="quote",
        instrument_id="instrument",
        listing_id="listing",
        value="10",
    )
    with pytest.raises(ValueError):
        QuoteObservation(
            observation_id="quote",
            instrument_id="instrument",
            listing_id="listing",
            provider_id=price.provider_id,
            observation_type=ObservationType.BID_ASK,
            market_event_at=price.market_event_at,
            available_at=price.available_at,
            received_at=price.received_at,
            ingested_at=price.ingested_at,
            value=Decimal("10"),
            currency="EUR",
            quote_unit="STANDARD",
            provenance=price.provenance,
            bid=Decimal("10.10"),
            ask=Decimal("10.00"),
        )


def test_ohlcv_bounds_and_incomplete_bar_are_explicit() -> None:
    provider = SyntheticMarketProvider()
    base = provider.fixture_price(
        observation_id="bar",
        instrument_id="instrument",
        listing_id="listing",
        value="10",
    )
    quality = MarketDataQuality(
        validation=ValidationStatus.VALID,
        freshness="FRESH",  # type: ignore[arg-type]
        display_eligible=True,
        research_eligible=True,
        valuation_eligible=False,
        execution_eligible=False,
        session_state=SessionState.OPEN,
    )
    bar = OHLCVBar(
        observation_id="bar",
        instrument_id="instrument",
        listing_id="listing",
        provider_id=base.provider_id,
        observation_type=ObservationType.OHLCV_BAR,
        market_event_at=base.market_event_at,
        available_at=base.available_at,
        received_at=base.received_at,
        ingested_at=base.ingested_at,
        value=Decimal("10"),
        currency="EUR",
        quote_unit="STANDARD",
        provenance=base.provenance,
        quality=quality,
        open=Decimal("9"),
        high=Decimal("11"),
        low=Decimal("9"),
        close=Decimal("10"),
        volume=Decimal("100"),
        granularity=Granularity.ONE_DAY,
        is_complete=False,
    )
    assert not bar.is_complete
    assert bar.quality.valuation_eligible is False


def test_market_data_quality_scopes_are_separate() -> None:
    quality = MarketDataQuality.valid()
    assert quality.eligible_for(EligibilityScope.DISPLAY)
    assert quality.eligible_for(EligibilityScope.RESEARCH)
    assert quality.eligible_for(EligibilityScope.VALUATION)
    assert not quality.eligible_for(EligibilityScope.EXECUTION)


def test_provenance_rejects_received_before_availability() -> None:
    with pytest.raises(ValueError):
        MarketDataProvenance(
            provider_id="synthetic",
            source="synthetic",
            source_reference="x",
            observed_at=NOW,
            available_at=NOW + timedelta(minutes=1),
            received_at=NOW,
            ingested_at=NOW,
        )


def test_adjustment_and_decimal_are_preserved() -> None:
    observation = SyntheticMarketProvider().fixture_price(
        observation_id="adjustment",
        instrument_id="instrument",
        listing_id="listing",
        value="10.125",
    )
    assert observation.value == Decimal("10.125")
    assert observation.adjustment is AdjustmentBasis.RAW_UNADJUSTED
    assert observation.to_dict()["value"] == "10.125"
