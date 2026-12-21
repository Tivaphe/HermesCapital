"""Deterministic offline provider used by M06 tests and demonstrations."""

# ruff: noqa: E501

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from hermes_capital.domain.market_data import (
    AdjustmentBasis,
    AssetClass,
    EligibilityScope,
    FXRateObservation,
    Granularity,
    MarketDataErrorCode,
    MarketDataIssue,
    MarketDataProvenance,
    MarketDataProvider,
    MarketDataQuality,
    MarketDataRequest,
    MarketObservation,
    ObservationType,
    PriceObservation,
    ProviderHealth,
    ProviderMode,
    QuoteObservation,
    SessionState,
    TradeObservation,
)
from hermes_capital.providers.base import ProviderResponse


class SyntheticMarketProvider:
    """Stable provider with no network, credentials or mutable global state."""

    def __init__(self, provider_id: str = "synthetic.m06") -> None:
        self._provider = MarketDataProvider(
            provider_id=provider_id,
            display_name="M06 Synthetic Market Data",
            mode=ProviderMode.OFFLINE,
            endpoint=None,
            asset_classes=(AssetClass.EQUITY, AssetClass.ETF, AssetClass.CRYPTO, AssetClass.FX),
            supported_granularities=(Granularity.ONE_DAY, Granularity.ONE_HOUR, Granularity.TICK),
            supports_history=True,
            supports_quotes=True,
            supports_fx=True,
            requires_credentials=False,
            live_verified=False,
            terms_verified=True,
            offline_verified=True,
            network_required=False,
            notes="Deterministic fixture provider; never represents live market data.",
        )

    @property
    def provider(self) -> MarketDataProvider:
        return self._provider

    def health(self, now: datetime | None = None) -> ProviderHealth:
        checked = now or datetime.now(UTC)
        return ProviderHealth(
            self._provider.provider_id,
            "READY",
            checked,
            ProviderMode.OFFLINE,
            "Deterministic offline provider available",
        )

    def fetch(self, request: MarketDataRequest) -> ProviderResponse:
        event = request.end_at or request.valuation_as_of or datetime(2026, 1, 2, 16, tzinfo=UTC)
        if event.tzinfo is None or event.utcoffset() is None:
            raise ValueError("Synthetic provider request timestamp must be timezone-aware")
        event = event.astimezone(UTC)
        received = event + timedelta(seconds=2)
        observations: list[MarketObservation] = []
        for index, observation_type in enumerate(request.observation_types):
            observations.append(
                self._observation(request, observation_type, event, received, index)
            )
        if not observations:
            return ProviderResponse(
                self._provider.provider_id,
                issues=(
                    MarketDataIssue(
                        MarketDataErrorCode.EMPTY_RESPONSE,
                        "La requête synthétique ne demande aucune observation.",
                    ),
                ),
                request_id=request.request_id,
            )
        return ProviderResponse(
            provider_id=self._provider.provider_id,
            observations=tuple(observations),
            request_id=request.request_id,
            received_at=received,
            mode=ProviderMode.OFFLINE,
        )

    def fixture_price(
        self,
        *,
        observation_id: str,
        instrument_id: str,
        listing_id: str,
        value: Decimal | str,
        currency: str = "EUR",
        observed_at: datetime = datetime(2026, 1, 2, 16, tzinfo=UTC),
        available_at: datetime | None = datetime(2026, 1, 2, 16, tzinfo=UTC),
        observation_type: ObservationType = ObservationType.CLOSE,
        scope: EligibilityScope = EligibilityScope.VALUATION,
    ) -> PriceObservation:
        received = (available_at or observed_at) + timedelta(seconds=1)
        quality = MarketDataQuality(
            validation="VALID",  # type: ignore[arg-type]
            freshness="FRESH",  # type: ignore[arg-type]
            display_eligible=True,
            research_eligible=True,
            valuation_eligible=scope is EligibilityScope.VALUATION,
            execution_eligible=False,
            session_state=SessionState.CLOSED,
        )
        return PriceObservation(
            observation_id=observation_id,
            instrument_id=instrument_id,
            listing_id=listing_id,
            provider_id=self._provider.provider_id,
            observation_type=observation_type,
            market_event_at=observed_at,
            available_at=available_at,
            received_at=received,
            ingested_at=received + timedelta(seconds=1),
            value=Decimal(str(value)),
            currency=currency,
            quote_unit="STANDARD",
            provenance=MarketDataProvenance(
                provider_id=self._provider.provider_id,
                source=self._provider.provider_id,
                source_reference=observation_id,
                observed_at=observed_at,
                available_at=available_at,
                received_at=received,
                ingested_at=received + timedelta(seconds=1),
            ),
            quality=quality,
            adjustment=AdjustmentBasis.RAW_UNADJUSTED,
        )

    def fixture_fx(
        self,
        *,
        observation_id: str,
        base_currency: str,
        quote_currency: str,
        rate: Decimal | str,
        observed_at: datetime = datetime(2026, 1, 2, 16, tzinfo=UTC),
    ) -> FXRateObservation:
        received = observed_at + timedelta(seconds=1)
        return FXRateObservation(
            observation_id=observation_id,
            instrument_id=f"FX-{base_currency.upper()}-{quote_currency.upper()}",
            listing_id=None,
            provider_id=self._provider.provider_id,
            observation_type=ObservationType.FX_REFERENCE,
            market_event_at=observed_at,
            available_at=observed_at,
            received_at=received,
            ingested_at=received + timedelta(seconds=1),
            value=Decimal(str(rate)),
            currency=quote_currency,
            quote_unit="STANDARD",
            provenance=MarketDataProvenance(
                provider_id=self._provider.provider_id,
                source=self._provider.provider_id,
                source_reference=observation_id,
                observed_at=observed_at,
                available_at=observed_at,
                received_at=received,
                ingested_at=received + timedelta(seconds=1),
            ),
            quality=MarketDataQuality(
                validation="VALID",  # type: ignore[arg-type]
                freshness="FRESH",  # type: ignore[arg-type]
                display_eligible=True,
                research_eligible=True,
                valuation_eligible=True,
                execution_eligible=False,
                session_state=SessionState.CONTINUOUS,
            ),
            adjustment=AdjustmentBasis.NOT_APPLICABLE,
            base_currency=base_currency,
            quote_currency=quote_currency,
            rate=Decimal(str(rate)),
        )

    def _observation(
        self,
        request: MarketDataRequest,
        observation_type: ObservationType,
        event: datetime,
        received: datetime,
        index: int,
    ) -> MarketObservation:
        key = f"{request.instrument_id or request.listing_id}|{request.granularity.value}|{event.date().isoformat()}|{observation_type.value}"
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
        base = Decimal(int(digest[:8], 16) % 9000 + 1000) / Decimal("100")
        instrument = request.instrument_id or f"INSTRUMENT:{request.listing_id}"
        listing = request.listing_id
        observation_id = f"{self._provider.provider_id}:{digest[:20]}:{index}"
        provenance = MarketDataProvenance(
            provider_id=self._provider.provider_id,
            source=self._provider.provider_id,
            source_reference=observation_id,
            observed_at=event,
            available_at=event,
            received_at=received,
            ingested_at=received + timedelta(seconds=1),
        )
        quality = MarketDataQuality(
            validation="VALID",  # type: ignore[arg-type]
            freshness="FRESH",  # type: ignore[arg-type]
            display_eligible=True,
            research_eligible=True,
            valuation_eligible=True,
            execution_eligible=False,
            session_state=SessionState.CONTINUOUS,
        )
        common: dict[str, Any] = {
            "observation_id": observation_id,
            "instrument_id": instrument,
            "listing_id": listing,
            "provider_id": self._provider.provider_id,
            "observation_type": observation_type,
            "market_event_at": event,
            "available_at": event,
            "received_at": received,
            "ingested_at": received + timedelta(seconds=1),
            "value": base,
            "currency": "EUR",
            "quote_unit": "STANDARD",
            "provenance": provenance,
            "quality": quality,
            "adjustment": AdjustmentBasis.RAW_UNADJUSTED,
        }
        if observation_type is ObservationType.BID_ASK:
            return QuoteObservation(
                bid=base - Decimal("0.05"), ask=base + Decimal("0.05"), **common
            )
        if observation_type is ObservationType.LAST_TRADE:
            return TradeObservation(trade_quantity=Decimal("1"), **common)
        if observation_type is ObservationType.FX_REFERENCE:
            return FXRateObservation(
                base_currency="EUR",
                quote_currency="USD",
                rate=Decimal("1.10"),
                **common,
            )
        return PriceObservation(**common)
