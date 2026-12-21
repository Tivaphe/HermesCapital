"""Read-only M06 to M05 value-object adapter.

The adapter converts a selected, immutable observation into the existing M05
objects. It never calls a provider and never writes capital.sqlite3.
"""

from __future__ import annotations

from hermes_capital.domain.common.identifiers import ListingId
from hermes_capital.domain.common.provenance import DataQuality, Provenance
from hermes_capital.domain.instruments import Price, PriceType, QuoteUnit
from hermes_capital.domain.market_data import (
    FXRateObservation,
    MarketDataSelection,
    MarketObservation,
    ObservationType,
)
from hermes_capital.domain.valuation import FxObservation


class M05MarketDataAdapter:
    """Convert only an already-qualified M06 selection into M05 inputs."""

    def price(self, selection: MarketDataSelection) -> Price:
        if not selection.eligible or selection.observation is None:
            raise ValueError("An eligible M06 selection is required for M05 price conversion")
        observation = selection.observation
        if (
            observation.listing_id is None
            or observation.value is None
            or observation.currency is None
        ):
            raise ValueError("M05 price conversion requires listing, value and currency")
        return Price(
            listing_id=ListingId(observation.listing_id),
            amount=observation.value,
            quote_unit=QuoteUnit.standard(observation.currency),
            market_event_at=observation.market_event_at,
            market_data_available_at=observation.available_at,
            provenance=Provenance(
                source=f"m06:{observation.provider_id}",
                observed_at=observation.market_event_at,
                available_at=observation.available_at,
                reference=f"{observation.observation_id}:r{observation.revision}",
                quality=_quality(observation),
            ),
            price_type=_price_type(observation.observation_type),
        )

    def fx(self, selection: MarketDataSelection) -> FxObservation:
        if not selection.eligible or not isinstance(selection.observation, FXRateObservation):
            raise ValueError("An eligible M06 FX selection is required for M05 FX conversion")
        observation = selection.observation
        assert observation.base_currency is not None
        assert observation.quote_currency is not None
        assert observation.rate is not None
        return FxObservation(
            base_currency=observation.base_currency,
            quote_currency=observation.quote_currency,
            rate=observation.rate,
            observed_at=observation.market_event_at,
            available_at=observation.available_at,
            source=f"m06:{observation.provider_id}",
            reference=f"{observation.observation_id}:r{observation.revision}",
            quality=_quality(observation),
        )


def _quality(observation: MarketObservation) -> DataQuality:
    value = observation.quality.freshness.value
    return {
        "FRESH": DataQuality.FRESH,
        "AGING": DataQuality.DELAYED,
        "STALE": DataQuality.STALE,
    }.get(value, DataQuality.UNKNOWN)


def _price_type(value: ObservationType) -> PriceType:
    return {
        ObservationType.CLOSE: PriceType.CLOSE,
        ObservationType.OFFICIAL_CLOSE: PriceType.CLOSE,
        ObservationType.LAST_TRADE: PriceType.LAST,
        ObservationType.BID: PriceType.BID,
        ObservationType.ASK: PriceType.ASK,
        ObservationType.MID: PriceType.MID,
        ObservationType.REFERENCE_PRICE: PriceType.REFERENCE,
    }.get(value, PriceType.REFERENCE)
