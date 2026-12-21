"""Provider registry with explicit offline defaults."""

from __future__ import annotations

from datetime import UTC, datetime

from hermes_capital.domain.market_data import MarketDataProvider, ProviderHealth
from hermes_capital.infrastructure.market_cache import MarketCache
from hermes_capital.providers.base import MarketDataProviderProtocol
from hermes_capital.providers.http import HttpTransportSettings
from hermes_capital.providers.public import (
    EuropeanCentralBankAdapter,
    FrankfurterAdapter,
    KrakenPublicAdapter,
    YahooFinanceAdapter,
)
from hermes_capital.providers.synthetic import SyntheticMarketProvider


class ProviderRegistry:
    """Immutable-at-call-boundary registry of interchangeable providers."""

    def __init__(
        self,
        providers: tuple[MarketDataProviderProtocol, ...] | None = None,
        *,
        network_enabled: bool = False,
        cache: MarketCache | None = None,
        cache_ttl_seconds: int = 300,
        transport_settings: HttpTransportSettings | None = None,
    ) -> None:
        selected = providers or (
            SyntheticMarketProvider(),
            YahooFinanceAdapter(
                network_enabled=network_enabled,
                cache=cache,
                cache_ttl_seconds=cache_ttl_seconds,
                transport_settings=transport_settings,
            ),
            KrakenPublicAdapter(
                network_enabled=network_enabled,
                cache=cache,
                cache_ttl_seconds=cache_ttl_seconds,
                transport_settings=transport_settings,
            ),
            EuropeanCentralBankAdapter(
                network_enabled=network_enabled,
                cache=cache,
                cache_ttl_seconds=cache_ttl_seconds,
                transport_settings=transport_settings,
            ),
            FrankfurterAdapter(
                network_enabled=network_enabled,
                cache=cache,
                cache_ttl_seconds=cache_ttl_seconds,
                transport_settings=transport_settings,
            ),
        )
        self._providers = {item.provider.provider_id: item for item in selected}

    def provider(self, provider_id: str) -> MarketDataProviderProtocol:
        return self._providers[provider_id]

    def all(self) -> tuple[MarketDataProvider, ...]:
        return tuple(item.provider for item in self._providers.values())

    def health(self, now: datetime | None = None) -> tuple[ProviderHealth, ...]:
        checked = now or datetime.now(UTC)
        return tuple(item.health(checked) for item in self._providers.values())

    def __iter__(self):  # type: ignore[no-untyped-def]
        return iter(self._providers.values())
