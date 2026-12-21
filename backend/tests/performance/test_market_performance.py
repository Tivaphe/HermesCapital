from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

from hermes_capital.domain.market_data import EligibilityScope, MarketDataRequest, ObservationType
from hermes_capital.infrastructure.market_repositories.repository import MarketDataRepository
from hermes_capital.providers.synthetic import SyntheticMarketProvider
from hermes_capital.services.market_data import MarketDataService

NOW = datetime(2026, 1, 2, 16, tzinfo=UTC)


def test_synthetic_ingestion_and_selection_scales() -> None:
    provider = SyntheticMarketProvider()
    measurements: list[tuple[int, float, float, int]] = []
    for size in (10, 50, 100, 500):
        root = Path("/tmp") / f"hermes-m06-performance-{size}.sqlite3"
        if root.exists():
            root.unlink()
        repository = MarketDataRepository(root)
        service = MarketDataService(repository, now=NOW)
        observations = tuple(
            provider.fixture_price(
                observation_id=f"perf-{size}-{index}",
                instrument_id=f"instrument-{index}",
                listing_id=f"listing-{index}",
                value=str(10 + index),
            )
            for index in range(size)
        )
        started = perf_counter()
        service.ingest(observations, provider_id=provider.provider.provider_id)
        ingest_seconds = perf_counter() - started
        started = perf_counter()
        selected = sum(
            service.select(
                MarketDataRequest(
                    f"perf-request-{size}-{index}",
                    listing_id=f"listing-{index}",
                    observation_types=(ObservationType.CLOSE,),
                    valuation_as_of=NOW,
                    knowledge_cutoff=NOW,
                    scope=EligibilityScope.VALUATION,
                )
            ).eligible
            for index in range(size)
        )
        select_seconds = perf_counter() - started
        measurements.append((size, ingest_seconds, select_seconds, selected))
        assert selected == size
        root.unlink(missing_ok=True)
    print("M06_PERFORMANCE", measurements)
