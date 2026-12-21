from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from hermes_capital.domain.market_data import (
    EligibilityScope,
    Granularity,
    MarketDataRequest,
    ObservationType,
    ProviderMode,
)
from hermes_capital.infrastructure.market_cache import MarketCache
from hermes_capital.infrastructure.market_database import upgrade_market_database
from hermes_capital.infrastructure.market_repositories.repository import MarketDataRepository
from hermes_capital.providers import (
    EuropeanCentralBankAdapter,
    FrankfurterAdapter,
    KrakenPublicAdapter,
    ProviderRegistry,
    YahooFinanceAdapter,
)
from hermes_capital.providers.base import ProviderError
from hermes_capital.providers.http import (
    CircuitState,
    HttpResponse,
    HttpsTransport,
    HttpTransportError,
    HttpTransportSettings,
    RateLimiter,
)
from hermes_capital.services.market_data import MarketDataService

NOW = datetime(2026, 1, 3, 12, tzinfo=UTC)


class StaticTransport:
    def __init__(self, payload: bytes, *, status_code: int = 200) -> None:
        self.payload = payload
        self.status_code = status_code
        self.calls: list[tuple[str, dict[str, str | int | float]]] = []

    def get(
        self,
        url: str,
        *,
        params: dict[str, str | int | float],
        headers: dict[str, str],
    ) -> HttpResponse:
        self.calls.append((url, params))
        return HttpResponse(
            self.status_code,
            {"content-type": "application/json"},
            self.payload,
            url,
            NOW,
        )


def request(
    provider_id: str,
    observation_type: ObservationType,
    symbol: str,
    *,
    granularity: Granularity = Granularity.ONE_DAY,
) -> MarketDataRequest:
    return MarketDataRequest(
        request_id=f"m061:{provider_id}:{symbol}",
        instrument_id=f"instrument:{symbol}",
        listing_id=f"listing:{symbol}",
        provider_id=provider_id,
        provider_symbol=symbol,
        observation_types=(observation_type,),
        granularity=granularity,
        start_at=NOW - timedelta(days=3),
        end_at=NOW,
        valuation_as_of=NOW,
        knowledge_cutoff=NOW,
    )


def test_yahoo_chart_parser_normalizes_ohlcv_without_adjusting_close() -> None:
    payload = {
        "chart": {
            "result": [
                {
                    "meta": {"symbol": "AAPL", "currency": "USD"},
                    "timestamp": [int((NOW - timedelta(days=1)).timestamp())],
                    "indicators": {
                        "quote": [
                            {
                                "open": [100],
                                "high": [110],
                                "low": [99],
                                "close": [105],
                                "volume": [1000],
                            }
                        ]
                    },
                }
            ],
            "error": None,
        }
    }
    transport = StaticTransport(json.dumps(payload).encode())
    response = YahooFinanceAdapter(transport=transport).fetch(
        request("yahoo.finance", ObservationType.OHLCV_BAR, "AAPL")
    )
    assert response.mode is ProviderMode.LIVE
    assert response.ok
    bar = response.observations[0]
    assert bar.to_dict()["currency"] == "USD"
    assert bar.to_dict()["adjustment"] == "RAW_UNADJUSTED"
    assert bar.to_dict()["system_available_at"] >= bar.to_dict()["received_at"]
    assert transport.calls[0][1]["interval"] == "1d"


def test_yahoo_gbpence_is_explicitly_gbx_minor_unit() -> None:
    payload = {
        "chart": {
            "result": [
                {
                    "meta": {"symbol": "VOD.L", "currency": "GBp"},
                    "timestamp": [int((NOW - timedelta(days=1)).timestamp())],
                    "indicators": {
                        "quote": [
                            {
                                "open": [100],
                                "high": [101],
                                "low": [99],
                                "close": [100],
                                "volume": [1000],
                            }
                        ]
                    },
                }
            ],
            "error": None,
        }
    }
    response = YahooFinanceAdapter(transport=StaticTransport(json.dumps(payload).encode())).fetch(
        request("yahoo.finance", ObservationType.CLOSE, "VOD.L")
    )
    observation = response.observations[0].to_dict()
    assert observation["currency"] == "GBX"
    assert observation["quote_unit"] == "MINOR"


def test_kraken_parser_rejects_business_error_and_does_not_accept_rolling_bar() -> None:
    error_transport = StaticTransport(json.dumps({"error": ["EQuery:Unknown asset pair"]}).encode())
    with pytest.raises(ProviderError) as error:
        KrakenPublicAdapter(transport=error_transport).fetch(
            request("kraken.public", ObservationType.OHLCV_BAR, "XBT/USD")
        )
    assert error.value.code.value == "UNKNOWN_SYMBOL"

    first = int((NOW - timedelta(hours=2)).timestamp())
    rolling = int((NOW - timedelta(hours=1)).timestamp())
    payload = {
        "error": [],
        "result": {
            "XXBTZUSD": [
                [first, "100", "110", "90", "105", "104", "12", 4],
                [rolling, "105", "112", "100", "111", "109", "13", 5],
            ],
            "last": str(rolling),
        },
    }
    response = KrakenPublicAdapter(transport=StaticTransport(json.dumps(payload).encode())).fetch(
        request(
            "kraken.public",
            ObservationType.OHLCV_BAR,
            "XBT/USD",
            granularity=Granularity.ONE_HOUR,
        )
    )
    assert len(response.observations) == 2
    assert response.observations[0].to_dict()["quality"]["valuation_eligible"] is True
    assert response.observations[1].to_dict()["quality"]["valuation_eligible"] is False
    assert response.observations[1].to_dict()["is_complete"] is False


def test_ecb_and_frankfurter_reference_rates_are_direct_pairs() -> None:
    ecb_csv = (
        b"FREQ,REF_AREA,CURRENCY,CURRENCY_DENOM,EXR_TYPE,EXR_SUFFIX,TIME_PERIOD,OBS_VALUE\n"
        b"D,EU,USD,EUR,SP00,A,2026-01-02,1.17\n"
    )
    ecb = EuropeanCentralBankAdapter(transport=StaticTransport(ecb_csv)).fetch(
        request("ecb.reference.fx", ObservationType.FX_REFERENCE, "EUR/USD")
    )
    assert ecb.observations[0].to_dict()["base_currency"] == "EUR"
    assert ecb.observations[0].to_dict()["quote_currency"] == "USD"

    frankfurter_payload = json.dumps(
        {"date": "2026-01-02", "base": "EUR", "quote": "USD", "rate": 1.17}
    ).encode()
    frankfurter = FrankfurterAdapter(transport=StaticTransport(frankfurter_payload)).fetch(
        request("frankfurter.reference.fx", ObservationType.FX_REFERENCE, "EUR/USD")
    )
    assert frankfurter.observations[0].to_dict()["rate"] == "1.17"


def test_cache_fallback_is_explicit_and_does_not_create_new_receive_time(tmp_path: Path) -> None:
    database = tmp_path / "market.sqlite3"
    upgrade_market_database(database)
    cache = MarketCache(database)
    payload = json.dumps(
        {
            "chart": {
                "result": [
                    {
                        "meta": {"symbol": "AAPL", "currency": "USD"},
                        "timestamp": [int((NOW - timedelta(days=1)).timestamp())],
                        "indicators": {
                            "quote": [
                                {
                                    "open": [100],
                                    "high": [110],
                                    "low": [99],
                                    "close": [105],
                                    "volume": [1000],
                                }
                            ]
                        },
                    }
                ],
                "error": None,
            }
        }
    ).encode()
    first = YahooFinanceAdapter(transport=StaticTransport(payload), cache=cache).fetch(
        request("yahoo.finance", ObservationType.CLOSE, "AAPL")
    )
    fallback = YahooFinanceAdapter(network_enabled=False, cache=cache).fetch(
        request("yahoo.finance", ObservationType.CLOSE, "AAPL")
    )
    assert first.observations[0].received_at == fallback.observations[0].received_at
    assert fallback.mode is ProviderMode.CACHE_ONLY
    assert fallback.issues[0].code.value == "NETWORK_DISABLED"


def test_public_response_flows_through_service_persistence_and_selection(tmp_path: Path) -> None:
    payload = json.dumps(
        {
            "chart": {
                "result": [
                    {
                        "meta": {"symbol": "AAPL", "currency": "USD"},
                        "timestamp": [int((NOW - timedelta(days=1)).timestamp())],
                        "indicators": {
                            "quote": [
                                {
                                    "open": [100],
                                    "high": [110],
                                    "low": [99],
                                    "close": [105],
                                    "volume": [1000],
                                }
                            ]
                        },
                    }
                ],
                "error": None,
            }
        }
    ).encode()
    adapter = YahooFinanceAdapter(transport=StaticTransport(payload))
    repository = MarketDataRepository(tmp_path / "market.sqlite3")
    service = MarketDataService(repository, ProviderRegistry((adapter,)), now=NOW)
    result = service.acquire(request("yahoo.finance", ObservationType.CLOSE, "AAPL"))
    assert result.status == "PARTIAL"
    assert result.records
    selection = service.select(
        MarketDataRequest(
            request_id="select:aapl",
            instrument_id="instrument:AAPL",
            listing_id="listing:AAPL",
            observation_types=(ObservationType.CLOSE,),
            valuation_as_of=NOW,
            knowledge_cutoff=NOW,
            scope=EligibilityScope.VALUATION,
        )
    )
    assert selection.status == "SELECTED"
    assert repository.summary()["market_observations"] == 1


def test_http_transport_retry_after_and_circuit_are_bounded() -> None:
    sleeps: list[float] = []
    transport = HttpsTransport(
        HttpTransportSettings(
            allowed_hosts=frozenset({"example.test"}),
            max_attempts=2,
            min_request_interval_seconds=0,
            circuit_failure_threshold=1,
        ),
        sleep_fn=sleeps.append,
        random_fn=lambda: 0.0,
    )
    response = HttpResponse(429, {"Retry-After": "2.5"}, b"{}", "https://example.test/x", NOW)
    transport._request_with_redirects = lambda url, headers: response  # type: ignore[method-assign]
    with pytest.raises(HttpTransportError) as error:
        transport.get("https://example.test/x")
    assert error.value.code.value == "RATE_LIMITED"
    assert sleeps == [2.5]
    assert transport.circuit.state is CircuitState.OPEN
    with pytest.raises(HttpTransportError):
        transport.get("https://example.test/x?different=1")


def test_rate_limiter_enforces_a_minimum_interval_without_unbounded_waits() -> None:
    sleeps: list[float] = []
    limiter = RateLimiter(
        0.25,
        clock=lambda: 10.0,
        sleep_fn=sleeps.append,
    )
    limiter.wait()
    limiter.wait()
    assert sleeps == [0.25]
