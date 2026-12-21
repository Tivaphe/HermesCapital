"""Operational public-provider adapters with injectable parsing boundaries.

The adapters are safe offline by default.  A real HTTPS transport is created
only when both the explicit provider setting and ``HC_ENABLE_NETWORK_PROVIDERS``
allow it.  Tests may inject a raw-response transport without opening a socket;
that path still exercises provider-specific URL construction and parsing.
"""

# ruff: noqa: E501

from __future__ import annotations

import base64
import csv
import hashlib
import io
import os
from collections.abc import Mapping
from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.parse import quote

from hermes_capital.domain.market_data import (
    AdjustmentBasis,
    AssetClass,
    FreshnessStatus,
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
    OHLCVBar,
    PriceObservation,
    ProviderHealth,
    ProviderMode,
    QuoteObservation,
    SessionState,
    TradeObservation,
    ValidationStatus,
)
from hermes_capital.infrastructure.market_cache import MarketCache
from hermes_capital.providers.base import ProviderError, ProviderResponse
from hermes_capital.providers.http import (
    HttpResponse,
    HttpsTransport,
    HttpTransportError,
    HttpTransportSettings,
)

RawTransport = Any


class PublicProviderAdapter:
    """Shared transport, cache and safety policy for public adapters."""

    def __init__(
        self,
        provider: MarketDataProvider,
        *,
        network_enabled: bool = False,
        transport: RawTransport = None,
        cache: MarketCache | None = None,
        cache_ttl_seconds: int = 300,
        transport_settings: HttpTransportSettings | None = None,
    ) -> None:
        self._provider = provider
        self._transport = transport
        self._cache = cache
        self._cache_ttl_seconds = max(0, cache_ttl_seconds)
        global_lock = os.environ.get("HC_ENABLE_NETWORK_PROVIDERS", "false").strip().lower()
        lock_allows_network = global_lock in {"1", "true", "yes", "on"}
        self._network_enabled = network_enabled and lock_allows_network
        if transport is not None:
            self._http = None
        else:
            base_settings = transport_settings or HttpTransportSettings(
                allowed_hosts=frozenset({_host_for(provider.endpoint)})
            )
            self._http = HttpsTransport(
                replace(
                    base_settings,
                    allowed_hosts=frozenset({_host_for(provider.endpoint)}),
                )
            )

    @property
    def provider(self) -> MarketDataProvider:
        return self._provider

    @property
    def network_enabled(self) -> bool:
        return self._network_enabled

    def health(self, now: datetime | None = None) -> ProviderHealth:
        checked = now or datetime.now(UTC)
        if self._transport is None and not self._network_enabled:
            return ProviderHealth(
                self._provider.provider_id,
                "DISABLED",
                checked,
                ProviderMode.NOT_VERIFIED,
                "Réseau désactivé par HC_ENABLE_NETWORK_PROVIDERS=false",
                error_code=MarketDataErrorCode.NETWORK_DISABLED,
            )
        last_success_at = None if self._http is None else self._http.last_success_at
        if self._http is not None and self._http.circuit.state.value == "OPEN":
            return ProviderHealth(
                self._provider.provider_id,
                "ERROR",
                checked,
                ProviderMode.NOT_VERIFIED,
                "Circuit ouvert après des échecs réseau bornés",
                last_success_at=last_success_at,
                error_code=MarketDataErrorCode.PROVIDER_UNAVAILABLE,
            )
        if not self._provider.live_verified:
            return ProviderHealth(
                self._provider.provider_id,
                "NOT_VERIFIED",
                checked,
                ProviderMode.NOT_VERIFIED,
                "Transport et parseur disponibles; vérification live/conditions non acquise",
                last_success_at=last_success_at,
                error_code=MarketDataErrorCode.TERMS_UNVERIFIED,
            )
        return ProviderHealth(
            self._provider.provider_id,
            "READY",
            checked,
            ProviderMode.LIVE,
            "Transport HTTPS explicitement autorisé",
        )

    def fetch(self, request: MarketDataRequest) -> ProviderResponse:
        """Acquire one provider-neutral response through the real parser chain."""

        if self._transport is not None and not hasattr(self._transport, "get"):
            result = self._transport(request)
            if isinstance(result, ProviderResponse):
                return result
            if isinstance(result, HttpResponse):
                return self._parse_http(request, result, ProviderMode.NOT_VERIFIED, ())
            raise ProviderError(
                MarketDataErrorCode.INVALID_RESPONSE,
                "Le transport injecté doit renvoyer ProviderResponse ou HttpResponse.",
            )
        if self._transport is None and not self._network_enabled:
            cached = self._cached_response(request)
            if cached is not None:
                response, system_available_at, stale = cached
                cache_issues = [
                    MarketDataIssue(
                        MarketDataErrorCode.NETWORK_DISABLED,
                        "Réponse servie depuis le cache; le réseau reste désactivé.",
                        severity="WARNING",
                        affects_execution=True,
                    )
                ]
                if stale:
                    cache_issues.append(
                        MarketDataIssue(
                            MarketDataErrorCode.STALE_RESPONSE,
                            "La réponse cache a dépassé son TTL; elle est conservée explicitement comme fallback.",
                            severity="WARNING",
                            affects_valuation=True,
                            affects_execution=True,
                        )
                    )
                return self._parse_http(
                    request,
                    response,
                    ProviderMode.CACHE_ONLY,
                    tuple(cache_issues),
                    system_available_at=system_available_at,
                )
            raise ProviderError(
                MarketDataErrorCode.NETWORK_DISABLED,
                "Les fournisseurs réseau sont désactivés par défaut.",
                details={"provider_id": self._provider.provider_id},
            )

        url, params = self._request_spec(request)
        cache_key = self._cache_key(url, params)
        cached_entry = None if self._cache is None else self._cache.get(cache_key)
        try:
            response = self._raw_get(url, params)
        except ProviderError as error:
            if cached_entry is None:
                raise
            cached_response = _response_from_cache(cached_entry.payload)
            system_available_at = _optional_timestamp(
                cached_entry.payload.get("system_available_at")
            )
            fallback_issues = [
                MarketDataIssue(
                    error.code,
                    "Fournisseur indisponible; ancienne réponse conservée depuis le cache.",
                    severity="WARNING",
                    affects_execution=True,
                    details=(
                        ("cache_key", cache_key),
                        ("fallback_error", error.code.value),
                    ),
                )
            ]
            if cached_entry.stale:
                fallback_issues.append(
                    MarketDataIssue(
                        MarketDataErrorCode.STALE_RESPONSE,
                        "Le fallback cache est expiré mais conservé sans inventer une nouvelle observation.",
                        severity="WARNING",
                        affects_valuation=True,
                        affects_execution=True,
                    )
                )
            return self._parse_http(
                request,
                cached_response,
                ProviderMode.CACHE_ONLY,
                tuple(fallback_issues),
                system_available_at=system_available_at,
            )

        system_available_at = response.received_at
        response_payload = _response_payload(response, system_available_at)
        if self._cache is not None and response.status_code == 200:
            self._cache.put(
                cache_key,
                self._provider.provider_id,
                response_payload,
                received_at=response.received_at,
                expires_at=response.received_at + timedelta(seconds=self._cache_ttl_seconds),
            )
        result = self._parse_http(
            request,
            response,
            ProviderMode.LIVE,
            (),
            system_available_at=system_available_at,
        )
        if self._cache is not None and response.status_code == 200 and result.observations:
            # Preserve the actual post-validation availability for cache replay;
            # cache replay never creates a new economic timestamp.
            available = min(
                item.available_at for item in result.observations if item.available_at is not None
            )
            response_payload["system_available_at"] = _timestamp(available)
            self._cache.put(
                cache_key,
                self._provider.provider_id,
                response_payload,
                received_at=response.received_at,
                expires_at=response.received_at + timedelta(seconds=self._cache_ttl_seconds),
            )
        return result

    def _raw_get(self, url: str, params: Mapping[str, str | int | float]) -> HttpResponse:
        if self._transport is not None:
            result = self._transport.get(url, params=params, headers={})
            if not isinstance(result, HttpResponse):
                raise ProviderError(
                    MarketDataErrorCode.INVALID_RESPONSE,
                    "Le transport injecté n'a pas renvoyé HttpResponse.",
                )
            return result
        if self._http is None:
            raise ProviderError(
                MarketDataErrorCode.PROVIDER_UNAVAILABLE,
                "Aucun transport HTTPS n'est configuré.",
            )
        try:
            return self._http.get(url, params=params)
        except HttpTransportError as error:
            raise ProviderError(error.code, str(error), details=error.details) from error

    def _cached_response(
        self, request: MarketDataRequest
    ) -> tuple[HttpResponse, datetime | None, bool] | None:
        if self._cache is None:
            return None
        url, params = self._request_spec(request)
        entry = self._cache.get(self._cache_key(url, params))
        if entry is None:
            return None
        return (
            _response_from_cache(entry.payload),
            _optional_timestamp(entry.payload.get("system_available_at")),
            entry.stale,
        )

    def _parse_http(
        self,
        request: MarketDataRequest,
        response: HttpResponse,
        mode: ProviderMode,
        issues: tuple[MarketDataIssue, ...],
        *,
        system_available_at: datetime | None = None,
    ) -> ProviderResponse:
        if response.status_code != 200:
            raise _provider_http_error(self._provider.provider_id, response)
        available = system_available_at or response.received_at
        try:
            observations = self._parse_payload(request, response, available)
        except ProviderError:
            raise
        except (KeyError, TypeError, ValueError, InvalidOperation, IndexError) as exc:
            raise ProviderError(
                MarketDataErrorCode.SCHEMA_CHANGED,
                "Le parseur fournisseur n'a pas reconnu la réponse.",
                details={
                    "provider_id": self._provider.provider_id,
                    "error_type": type(exc).__name__,
                },
            ) from exc
        if not observations and not issues:
            raise ProviderError(
                MarketDataErrorCode.EMPTY_RESPONSE,
                "La réponse fournisseur ne contient aucune observation admissible.",
                details={"provider_id": self._provider.provider_id},
            )
        return ProviderResponse(
            provider_id=self._provider.provider_id,
            observations=tuple(observations),
            issues=issues,
            request_id=request.request_id,
            received_at=response.received_at,
            mode=mode,
            raw_payload_hash=_body_hash(response.body),
        )

    def _cache_key(self, url: str, params: Mapping[str, str | int | float]) -> str:
        encoded = "|".join(
            [self._provider.provider_id, url] + [f"{key}={params[key]}" for key in sorted(params)]
        )
        return f"provider-response:{hashlib.sha256(encoded.encode('utf-8')).hexdigest()}"

    def _request_spec(
        self, request: MarketDataRequest
    ) -> tuple[str, Mapping[str, str | int | float]]:
        raise ProviderError(
            MarketDataErrorCode.UNSUPPORTED_INSTRUMENT,
            f"Le provider {self._provider.provider_id} n'a pas de requête définie.",
        )

    def _parse_payload(
        self, request: MarketDataRequest, response: HttpResponse, available_at: datetime
    ) -> tuple[MarketObservation, ...]:
        raise ProviderError(
            MarketDataErrorCode.INVALID_RESPONSE,
            f"Le parseur du provider {self._provider.provider_id} n'est pas défini.",
        )


class YahooFinanceAdapter(PublicProviderAdapter):
    """Yahoo chart adapter for raw daily/hourly OHLCV history.

    The endpoint is public-shaped and unofficial; no Yahoo response is treated
    as an official exchange record and adjusted close is never substituted for
    raw close silently.
    """

    def __init__(
        self,
        *,
        network_enabled: bool = False,
        transport: RawTransport = None,
        cache: MarketCache | None = None,
        cache_ttl_seconds: int = 300,
        transport_settings: HttpTransportSettings | None = None,
    ) -> None:
        super().__init__(
            MarketDataProvider(
                provider_id="yahoo.finance",
                display_name="Yahoo Finance public chart history",
                mode=ProviderMode.NOT_VERIFIED,
                endpoint="https://query1.finance.yahoo.com/v8/finance/chart",
                asset_classes=(AssetClass.EQUITY, AssetClass.ETF),
                supported_granularities=(
                    Granularity.ONE_DAY,
                    Granularity.ONE_HOUR,
                    Granularity.FIVE_MINUTES,
                ),
                supports_history=True,
                supports_quotes=False,
                supports_fx=False,
                requires_credentials=False,
                offline_verified=True,
                network_required=True,
                notes="Endpoint non officiel; close brut et historique OHLCV parsés; conditions live non vérifiées.",
            ),
            network_enabled=network_enabled,
            transport=transport,
            cache=cache,
            cache_ttl_seconds=cache_ttl_seconds,
            transport_settings=transport_settings,
        )

    def _request_spec(
        self, request: MarketDataRequest
    ) -> tuple[str, Mapping[str, str | int | float]]:
        symbol = _provider_symbol(request)
        if request.observation_types[0] not in {
            ObservationType.CLOSE,
            ObservationType.OHLCV_BAR,
        }:
            raise ProviderError(
                MarketDataErrorCode.UNSUPPORTED_INSTRUMENT,
                "Yahoo Chart ne transforme pas une clôture en quote ou trade.",
            )
        interval = {
            Granularity.ONE_DAY: "1d",
            Granularity.ONE_HOUR: "1h",
            Granularity.FIVE_MINUTES: "5m",
        }.get(request.granularity)
        if interval is None:
            raise ProviderError(
                MarketDataErrorCode.UNSUPPORTED_INTERVAL,
                "Yahoo ne supporte pas cette granularité dans l'adaptateur M06.1.",
            )
        url = f"{self.provider.endpoint}/{quote(symbol, safe='')}"
        params: dict[str, str | int | float] = {
            "interval": interval,
            "events": "div,splits",
            "includePrePost": "false",
            "includeAdjustedClose": "true",
        }
        if request.start_at is not None:
            params["period1"] = int(request.start_at.timestamp())
        if request.end_at is not None:
            params["period2"] = int(request.end_at.timestamp()) + 1
        if request.start_at is None and request.end_at is None:
            params["range"] = "1mo"
        return url, params

    def _parse_payload(
        self, request: MarketDataRequest, response: HttpResponse, available_at: datetime
    ) -> tuple[MarketObservation, ...]:
        payload = response.json()
        chart = payload.get("chart")
        if not isinstance(chart, dict):
            raise ProviderError(MarketDataErrorCode.SCHEMA_CHANGED, "Yahoo chart est absent.")
        if chart.get("error") is not None:
            error = chart["error"]
            message = (
                str(error.get("description", error)) if isinstance(error, dict) else str(error)
            )
            raise ProviderError(
                MarketDataErrorCode.UNKNOWN_SYMBOL,
                f"Yahoo a refusé le symbole: {message}",
            )
        results = chart.get("result")
        if not isinstance(results, list) or not results or not isinstance(results[0], dict):
            raise ProviderError(
                MarketDataErrorCode.EMPTY_RESPONSE, "Yahoo ne renvoie aucun résultat."
            )
        result = results[0]
        timestamps = result.get("timestamp")
        quote_block = result.get("indicators", {}).get("quote", [{}])[0]
        if not isinstance(timestamps, list) or not isinstance(quote_block, dict):
            raise ProviderError(
                MarketDataErrorCode.SCHEMA_CHANGED, "Structure Yahoo OHLCV absente."
            )
        meta = result.get("meta", {}) if isinstance(result.get("meta", {}), dict) else {}
        currency = _canonical_currency(meta.get("currency"))
        quote_unit = "MINOR" if currency == "GBX" else "STANDARD"
        symbol = str(meta.get("symbol", _provider_symbol(request)))
        observations: list[MarketObservation] = []
        total = len(timestamps)
        requested = request.observation_types[0]
        for index, raw_timestamp in enumerate(timestamps):
            row = {
                key: _optional_decimal(values[index] if index < len(values) else None)
                for key, values in quote_block.items()
                if isinstance(values, list)
            }
            close = row.get("close")
            if close is None:
                continue
            event = datetime.fromtimestamp(float(raw_timestamp), tz=UTC)
            complete = index < total - 1
            quality = _provider_quality(
                valuation_eligible=complete or requested is not ObservationType.OHLCV_BAR,
                session_state=SessionState.UNKNOWN,
            )
            common = _common_observation_kwargs(
                provider_id=self.provider.provider_id,
                request=request,
                symbol=symbol,
                event=event,
                response=response,
                available_at=available_at,
                currency=currency,
                quote_unit=quote_unit,
                quality=quality,
                adjustment=AdjustmentBasis.RAW_UNADJUSTED,
                provider_revision=str(meta.get("regularMarketTime"))
                if meta.get("regularMarketTime") is not None
                else None,
            )
            if requested is ObservationType.OHLCV_BAR:
                if any(row.get(name) is None for name in ("open", "high", "low")):
                    continue
                observations.append(
                    OHLCVBar(
                        observation_type=ObservationType.OHLCV_BAR,
                        value=close,
                        open=row["open"],
                        high=row["high"],
                        low=row["low"],
                        close=close,
                        volume=row.get("volume"),
                        granularity=request.granularity,
                        is_complete=complete,
                        **common,
                    )
                )
            else:
                observations.append(
                    PriceObservation(
                        observation_type=ObservationType.CLOSE,
                        value=close,
                        **common,
                    )
                )
        return tuple(observations)


class KrakenPublicAdapter(PublicProviderAdapter):
    """Kraken public adapter for AssetPairs-shaped symbols, ticker and history."""

    def __init__(
        self,
        *,
        network_enabled: bool = False,
        transport: RawTransport = None,
        cache: MarketCache | None = None,
        cache_ttl_seconds: int = 300,
        transport_settings: HttpTransportSettings | None = None,
    ) -> None:
        super().__init__(
            MarketDataProvider(
                provider_id="kraken.public",
                display_name="Kraken public market data",
                mode=ProviderMode.NOT_VERIFIED,
                endpoint="https://api.kraken.com/0/public",
                asset_classes=(AssetClass.CRYPTO,),
                supported_granularities=(
                    Granularity.ONE_MINUTE,
                    Granularity.ONE_HOUR,
                    Granularity.ONE_DAY,
                ),
                supports_history=True,
                supports_quotes=True,
                supports_fx=False,
                requires_credentials=False,
                offline_verified=True,
                network_required=True,
                notes="AssetPairs/OHLC/Trades/Spread publics; aucune route privée; conditions live non vérifiées.",
            ),
            network_enabled=network_enabled,
            transport=transport,
            cache=cache,
            cache_ttl_seconds=cache_ttl_seconds,
            transport_settings=transport_settings,
        )

    def _request_spec(
        self, request: MarketDataRequest
    ) -> tuple[str, Mapping[str, str | int | float]]:
        symbol = _provider_symbol(request)
        requested = request.observation_types[0]
        if requested is ObservationType.BID_ASK:
            endpoint = "Spread"
        elif requested is ObservationType.LAST_TRADE:
            endpoint = "Trades"
        elif requested in {ObservationType.CLOSE, ObservationType.OHLCV_BAR}:
            endpoint = "OHLC"
        else:
            endpoint = "Ticker"
        params: dict[str, str | int | float] = {"pair": symbol, "assetVersion": 1}
        if endpoint == "OHLC":
            params["interval"] = {
                Granularity.ONE_MINUTE: 1,
                Granularity.ONE_HOUR: 60,
                Granularity.ONE_DAY: 1440,
            }.get(request.granularity, 1440)
            if request.start_at is not None:
                params["since"] = int(request.start_at.timestamp())
        return f"{self.provider.endpoint}/{endpoint}", params

    def _parse_payload(
        self, request: MarketDataRequest, response: HttpResponse, available_at: datetime
    ) -> tuple[MarketObservation, ...]:
        payload = response.json()
        errors = payload.get("error", []) if isinstance(payload, dict) else []
        if errors:
            message = "; ".join(str(item) for item in errors)
            code = (
                MarketDataErrorCode.UNKNOWN_SYMBOL
                if "unknown asset pair" in message.lower()
                else MarketDataErrorCode.INVALID_RESPONSE
            )
            raise ProviderError(code, f"Kraken a renvoyé une erreur métier: {message}")
        result = payload.get("result") if isinstance(payload, dict) else None
        if not isinstance(result, dict):
            raise ProviderError(MarketDataErrorCode.SCHEMA_CHANGED, "Résultat Kraken absent.")
        pair_key = next((key for key in result if key != "last"), None)
        if pair_key is None:
            raise ProviderError(
                MarketDataErrorCode.EMPTY_RESPONSE, "Kraken ne renvoie aucune paire."
            )
        base_currency, quote_currency = _kraken_pair_currencies(
            str(pair_key), _provider_symbol(request)
        )
        requested = request.observation_types[0]
        rows = result[pair_key]
        observations: list[MarketObservation] = []
        if requested in {ObservationType.CLOSE, ObservationType.OHLCV_BAR}:
            if not isinstance(rows, list):
                raise ProviderError(MarketDataErrorCode.SCHEMA_CHANGED, "OHLC Kraken invalide.")
            total = len(rows)
            for index, row in enumerate(rows):
                if not isinstance(row, list) or len(row) < 8:
                    continue
                event = _epoch(row[0])
                open_value, high, low, close, volume = (
                    _decimal(row[1]),
                    _decimal(row[2]),
                    _decimal(row[3]),
                    _decimal(row[4]),
                    _decimal(row[6]),
                )
                complete = index < total - 1
                quality = _provider_quality(
                    valuation_eligible=complete,
                    session_state=SessionState.CONTINUOUS,
                )
                common = _common_observation_kwargs(
                    provider_id=self.provider.provider_id,
                    request=request,
                    symbol=_provider_symbol(request),
                    event=event,
                    response=response,
                    available_at=available_at,
                    currency=quote_currency,
                    quality=quality,
                    adjustment=AdjustmentBasis.RAW_UNADJUSTED,
                    provider_revision=str(result.get("last")) if result.get("last") else None,
                )
                if requested is ObservationType.OHLCV_BAR:
                    observations.append(
                        OHLCVBar(
                            observation_type=ObservationType.OHLCV_BAR,
                            value=close,
                            open=open_value,
                            high=high,
                            low=low,
                            close=close,
                            volume=volume,
                            granularity=request.granularity,
                            is_complete=complete,
                            **common,
                        )
                    )
                elif complete:
                    observations.append(
                        PriceObservation(
                            observation_type=ObservationType.CLOSE,
                            value=close,
                            **common,
                        )
                    )
        elif requested is ObservationType.BID_ASK:
            if not isinstance(rows, list):
                raise ProviderError(MarketDataErrorCode.SCHEMA_CHANGED, "Spread Kraken invalide.")
            for index, row in enumerate(rows):
                if not isinstance(row, list) or len(row) < 3:
                    continue
                event = _epoch(row[0])
                bid, ask = _decimal(row[1]), _decimal(row[2])
                quality = _provider_quality(
                    valuation_eligible=True,
                    session_state=SessionState.CONTINUOUS,
                )
                observations.append(
                    QuoteObservation(
                        observation_type=ObservationType.BID_ASK,
                        value=(bid + ask) / Decimal("2"),
                        bid=bid,
                        ask=ask,
                        **_common_observation_kwargs(
                            provider_id=self.provider.provider_id,
                            request=request,
                            symbol=_provider_symbol(request),
                            event=event,
                            response=response,
                            available_at=available_at,
                            currency=quote_currency,
                            quality=quality,
                            adjustment=AdjustmentBasis.NOT_APPLICABLE,
                            provider_revision=f"spread:{index}",
                        ),
                    )
                )
        elif requested is ObservationType.LAST_TRADE:
            if not isinstance(rows, list):
                raise ProviderError(MarketDataErrorCode.SCHEMA_CHANGED, "Trades Kraken invalide.")
            for index, row in enumerate(rows):
                if not isinstance(row, list) or len(row) < 3:
                    continue
                event = _epoch(row[2])
                price, quantity = _decimal(row[0]), _decimal(row[1])
                observations.append(
                    TradeObservation(
                        observation_type=ObservationType.LAST_TRADE,
                        value=price,
                        trade_quantity=quantity,
                        **_common_observation_kwargs(
                            provider_id=self.provider.provider_id,
                            request=request,
                            symbol=_provider_symbol(request),
                            event=event,
                            response=response,
                            available_at=available_at,
                            currency=quote_currency,
                            quality=_provider_quality(
                                valuation_eligible=True,
                                session_state=SessionState.CONTINUOUS,
                            ),
                            adjustment=AdjustmentBasis.NOT_APPLICABLE,
                            provider_revision=f"trade:{index}",
                        ),
                    )
                )
        else:
            raise ProviderError(
                MarketDataErrorCode.NOT_AVAILABLE_AT_CUTOFF,
                "Kraken Ticker ne fournit pas l'heure exacte du dernier échange; aucune observation canonique n'est inventée.",
            )
        return tuple(observations)


class EuropeanCentralBankAdapter(PublicProviderAdapter):
    """Direct ECB SDMX CSV reference-rate adapter."""

    def __init__(
        self,
        *,
        network_enabled: bool = False,
        transport: RawTransport = None,
        cache: MarketCache | None = None,
        cache_ttl_seconds: int = 300,
        transport_settings: HttpTransportSettings | None = None,
    ) -> None:
        super().__init__(
            MarketDataProvider(
                provider_id="ecb.reference.fx",
                display_name="European Central Bank reference FX",
                mode=ProviderMode.NOT_VERIFIED,
                endpoint="https://data-api.ecb.europa.eu/service/data",
                asset_classes=(AssetClass.FX,),
                supported_granularities=(Granularity.ONE_DAY,),
                supports_history=True,
                supports_quotes=False,
                supports_fx=True,
                requires_credentials=False,
                offline_verified=True,
                network_required=True,
                notes="SDMX EXR direct; daily reference rate, date-labelled and not an execution quote.",
            ),
            network_enabled=network_enabled,
            transport=transport,
            cache=cache,
            cache_ttl_seconds=cache_ttl_seconds,
            transport_settings=transport_settings,
        )

    def _request_spec(
        self, request: MarketDataRequest
    ) -> tuple[str, Mapping[str, str | int | float]]:
        base, quote_currency = _pair_from_request(request)
        url = f"{self.provider.endpoint}/EXR/D.{quote_currency}.{base}.SP00.A"
        params: dict[str, str | int | float] = {"format": "csvdata"}
        if request.start_at is not None:
            params["startPeriod"] = request.start_at.date().isoformat()
        if request.end_at is not None:
            params["endPeriod"] = request.end_at.date().isoformat()
        if request.start_at is None and request.end_at is None:
            params["lastNObservations"] = 5
        return url, params

    def _parse_payload(
        self, request: MarketDataRequest, response: HttpResponse, available_at: datetime
    ) -> tuple[MarketObservation, ...]:
        if request.observation_types[0] is not ObservationType.FX_REFERENCE:
            raise ProviderError(
                MarketDataErrorCode.UNSUPPORTED_INSTRUMENT,
                "La BCE ne fournit que des taux FX de référence dans cet adaptateur.",
            )
        base, quote_currency = _pair_from_request(request)
        text = response.text
        if text.lstrip().startswith("{"):
            raise ProviderError(
                MarketDataErrorCode.SCHEMA_CHANGED,
                "La BCE a renvoyé un format JSON non pris en charge par le parseur CSV.",
            )
        rows = list(csv.DictReader(io.StringIO(text)))
        observations: list[MarketObservation] = []
        for row in rows:
            raw_date = row.get("TIME_PERIOD") or row.get("time_period")
            raw_value = row.get("OBS_VALUE") or row.get("obs_value")
            if not raw_date or raw_value in {None, ""}:
                continue
            reference_date = date.fromisoformat(raw_date[:10])
            event = datetime.combine(reference_date, time(0), tzinfo=UTC)
            observations.append(
                FXRateObservation(
                    observation_type=ObservationType.FX_REFERENCE,
                    value=_decimal(raw_value),
                    base_currency=base,
                    quote_currency=quote_currency,
                    rate=_decimal(raw_value),
                    **_common_observation_kwargs(
                        provider_id=self.provider.provider_id,
                        request=request,
                        symbol=f"{base}/{quote_currency}",
                        event=event,
                        response=response,
                        available_at=available_at,
                        currency=quote_currency,
                        quality=_provider_quality(
                            valuation_eligible=True,
                            session_state=SessionState.UNKNOWN,
                        ),
                        adjustment=AdjustmentBasis.NOT_APPLICABLE,
                        provider_revision=reference_date.isoformat(),
                    ),
                )
            )
        return tuple(observations)


class FrankfurterAdapter(PublicProviderAdapter):
    """Frankfurter v2 reference-rate adapter with explicit upstream provenance."""

    def __init__(
        self,
        *,
        network_enabled: bool = False,
        transport: RawTransport = None,
        cache: MarketCache | None = None,
        cache_ttl_seconds: int = 300,
        transport_settings: HttpTransportSettings | None = None,
    ) -> None:
        super().__init__(
            MarketDataProvider(
                provider_id="frankfurter.reference.fx",
                display_name="Frankfurter reference FX",
                mode=ProviderMode.NOT_VERIFIED,
                endpoint="https://api.frankfurter.dev/v2",
                asset_classes=(AssetClass.FX,),
                supported_granularities=(Granularity.ONE_DAY,),
                supports_history=True,
                supports_quotes=False,
                supports_fx=True,
                requires_credentials=False,
                offline_verified=True,
                network_required=True,
                notes="Reference rates; API aggregates official sources and is not independent of ECB by default.",
            ),
            network_enabled=network_enabled,
            transport=transport,
            cache=cache,
            cache_ttl_seconds=cache_ttl_seconds,
            transport_settings=transport_settings,
        )

    def _request_spec(
        self, request: MarketDataRequest
    ) -> tuple[str, Mapping[str, str | int | float]]:
        base, quote_currency = _pair_from_request(request)
        url = f"{self.provider.endpoint}/rates"
        params: dict[str, str | int | float] = {
            "base": base,
            "quotes": quote_currency,
            "providers": "ecb",
        }
        if request.start_at is not None and request.end_at is not None:
            params["from"] = request.start_at.date().isoformat()
            params["to"] = request.end_at.date().isoformat()
        elif request.end_at is not None:
            params["date"] = request.end_at.date().isoformat()
        return url, params

    def _parse_payload(
        self, request: MarketDataRequest, response: HttpResponse, available_at: datetime
    ) -> tuple[MarketObservation, ...]:
        if request.observation_types[0] is not ObservationType.FX_REFERENCE:
            raise ProviderError(
                MarketDataErrorCode.UNSUPPORTED_INSTRUMENT,
                "Frankfurter ne fournit que des taux FX de référence dans cet adaptateur.",
            )
        base, quote_currency = _pair_from_request(request)
        payload = response.json()
        rows = payload if isinstance(payload, list) else [payload]
        observations: list[MarketObservation] = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            if (
                str(row.get("base", "")).upper() != base
                or str(row.get("quote", "")).upper() != quote_currency
            ):
                continue
            reference_date = date.fromisoformat(str(row["date"])[:10])
            rate = _decimal(row["rate"])
            event = datetime.combine(reference_date, time(0), tzinfo=UTC)
            observations.append(
                FXRateObservation(
                    observation_type=ObservationType.FX_REFERENCE,
                    value=rate,
                    base_currency=base,
                    quote_currency=quote_currency,
                    rate=rate,
                    **_common_observation_kwargs(
                        provider_id=self.provider.provider_id,
                        request=request,
                        symbol=f"{base}/{quote_currency}",
                        event=event,
                        response=response,
                        available_at=available_at,
                        currency=quote_currency,
                        quality=_provider_quality(
                            valuation_eligible=True,
                            session_state=SessionState.UNKNOWN,
                        ),
                        adjustment=AdjustmentBasis.NOT_APPLICABLE,
                        provider_revision=str(row["date"]),
                    ),
                )
            )
        return tuple(observations)


def _provider_symbol(request: MarketDataRequest) -> str:
    symbol = request.provider_symbol or request.listing_id or request.instrument_id
    if symbol is None or not symbol.strip():
        raise ProviderError(MarketDataErrorCode.UNKNOWN_SYMBOL, "Un symbole provider est requis.")
    return symbol.strip()


def _pair_from_request(request: MarketDataRequest) -> tuple[str, str]:
    symbol = _provider_symbol(request).replace("-", "/").upper()
    if "/" not in symbol:
        if len(symbol) == 6:
            return symbol[:3], symbol[3:]
        raise ProviderError(
            MarketDataErrorCode.UNKNOWN_SYMBOL,
            "Le symbole FX doit avoir la forme BASE/QUOTE.",
        )
    base, quote_currency = (item.strip() for item in symbol.split("/", 1))
    if (
        len(base) != 3
        or len(quote_currency) != 3
        or not base.isalpha()
        or not quote_currency.isalpha()
    ):
        raise ProviderError(MarketDataErrorCode.INVALID_CURRENCY, "Paire FX invalide.")
    if base == quote_currency:
        raise ProviderError(
            MarketDataErrorCode.INVALID_CURRENCY, "Une paire FX doit être distincte."
        )
    return base, quote_currency


def _kraken_pair_currencies(pair_key: str, requested: str) -> tuple[str, str]:
    candidate = requested.replace("/", "").upper()
    if "/" in requested:
        parts = requested.upper().split("/", 1)
        return _canonical_crypto_currency(parts[0]), parts[1]
    normalized = pair_key.upper()
    known_quotes = ("ZEUR", "ZUSD", "ZGBP", "USDT", "USD", "EUR", "GBP")
    for quote_currency in known_quotes:
        if normalized.endswith(quote_currency):
            return _canonical_crypto_currency(
                normalized[: -len(quote_currency)]
            ), _canonical_crypto_currency(quote_currency)
    if len(candidate) >= 6:
        return _canonical_crypto_currency(candidate[:-3]), _canonical_crypto_currency(
            candidate[-3:]
        )
    return "BTC", "USD"


def _canonical_crypto_currency(value: str) -> str:
    normalized = value.upper()
    return {"XBT": "BTC", "XXBT": "BTC", "XETH": "ETH", "XDG": "DOGE"}.get(
        normalized, normalized.lstrip("XZ")
    )


def _canonical_currency(value: object) -> str | None:
    if value is None or not str(value).strip():
        return None
    raw = str(value).strip()
    # Yahoo uses the case-sensitive ``GBp`` spelling for pence.  A plain
    # uppercase GBP from another source remains pounds.
    if raw == "GBp":
        return "GBX"
    normalized = raw.upper()
    return "GBX" if normalized == "GBX" else normalized


def _common_observation_kwargs(
    *,
    provider_id: str,
    request: MarketDataRequest,
    symbol: str,
    event: datetime,
    response: HttpResponse,
    available_at: datetime,
    currency: str | None,
    quality: MarketDataQuality,
    adjustment: AdjustmentBasis,
    quote_unit: str = "STANDARD",
    provider_revision: str | None,
) -> dict[str, Any]:
    received = response.received_at
    if available_at < received:
        available_at = received
    system_available_at = available_at
    observation_id = _observation_id(provider_id, request, symbol, event)
    return {
        "observation_id": observation_id,
        "instrument_id": request.instrument_id or f"{provider_id}:instrument:{symbol}",
        "listing_id": request.listing_id or f"{provider_id}:listing:{symbol}",
        "provider_id": provider_id,
        "market_event_at": event,
        "available_at": available_at,
        "received_at": received,
        "ingested_at": available_at,
        "system_available_at": system_available_at,
        "currency": currency,
        "quote_unit": quote_unit,
        "provenance": MarketDataProvenance(
            provider_id=provider_id,
            source=provider_id,
            source_reference=symbol,
            observed_at=event,
            available_at=available_at,
            received_at=received,
            ingested_at=available_at,
            raw_payload_hash=_body_hash(response.body),
            provider_revision=provider_revision,
            system_available_at=system_available_at,
        ),
        "quality": quality,
        "adjustment": adjustment,
    }


def _provider_quality(
    *, valuation_eligible: bool, session_state: SessionState
) -> MarketDataQuality:
    return MarketDataQuality(
        validation=ValidationStatus.VALID,
        freshness=FreshnessStatus.FRESH,
        display_eligible=True,
        research_eligible=True,
        valuation_eligible=valuation_eligible,
        execution_eligible=False,
        session_state=session_state,
    )


def _observation_id(
    provider_id: str, request: MarketDataRequest, symbol: str, event: datetime
) -> str:
    key = f"{provider_id}|{request.instrument_id}|{request.listing_id}|{symbol}|{event.isoformat()}"
    return f"{provider_id}:{hashlib.sha256(key.encode('utf-8')).hexdigest()[:24]}"


def _body_hash(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


def _decimal(value: object) -> Decimal:
    if value is None:
        raise ValueError("Décimale fournisseur absente")
    try:
        result = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError("Décimale fournisseur invalide") from exc
    if result <= 0:
        raise ValueError("Valeur fournisseur non positive")
    return result


def _optional_decimal(value: object) -> Decimal | None:
    if value is None:
        return None
    try:
        result = Decimal(str(value))
    except InvalidOperation:
        return None
    return None if result <= 0 else result


def _epoch(value: object) -> datetime:
    try:
        return datetime.fromtimestamp(float(str(value)), tz=UTC)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Timestamp fournisseur invalide") from exc


def _timestamp(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _optional_timestamp(value: object) -> datetime | None:
    if value is None:
        return None
    return datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone(UTC)


def _host_for(endpoint: str | None) -> str:
    if endpoint is None:
        raise ValueError("A public provider endpoint is required")
    from urllib.parse import urlsplit

    host = urlsplit(endpoint).hostname
    if host is None:
        raise ValueError("A public provider endpoint must include a host")
    return host


def _provider_http_error(provider_id: str, response: HttpResponse) -> ProviderError:
    code = {
        401: MarketDataErrorCode.ACCESS_DENIED,
        403: MarketDataErrorCode.ACCESS_DENIED,
        404: MarketDataErrorCode.UNKNOWN_SYMBOL,
        408: MarketDataErrorCode.NETWORK_TIMEOUT,
        429: MarketDataErrorCode.RATE_LIMITED,
    }.get(response.status_code, MarketDataErrorCode.PROVIDER_UNAVAILABLE)
    return ProviderError(
        code,
        f"{provider_id} a renvoyé HTTP {response.status_code}.",
        details={"http_status": str(response.status_code)},
    )


def _response_payload(response: HttpResponse, system_available_at: datetime) -> dict[str, Any]:
    return {
        "status_code": response.status_code,
        "headers": dict(response.headers),
        "body_base64": base64.b64encode(response.body).decode("ascii"),
        "url": response.url,
        "response_received_at": _timestamp(response.received_at),
        "system_available_at": _timestamp(system_available_at),
    }


def _response_from_cache(payload: dict[str, Any]) -> HttpResponse:
    try:
        return HttpResponse(
            int(payload["status_code"]),
            dict(payload.get("headers", {})),
            base64.b64decode(str(payload["body_base64"]), validate=True),
            str(payload["url"]),
            _optional_timestamp(payload["response_received_at"]) or datetime.now(UTC),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ProviderError(
            MarketDataErrorCode.INVALID_RESPONSE,
            "L'entrée cache du fournisseur est corrompue.",
        ) from exc
