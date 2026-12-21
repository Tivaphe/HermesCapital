from datetime import UTC, datetime, timedelta
from pathlib import Path

from typer.testing import CliRunner

from hermes_capital.cli.main import app
from hermes_capital.domain.market_data import EligibilityScope, MarketDataRequest, ObservationType
from hermes_capital.infrastructure.market_database import (
    inspect_market_database,
    upgrade_market_database,
)
from hermes_capital.infrastructure.market_repositories.repository import MarketDataRepository
from hermes_capital.providers.calendars import calendar_for
from hermes_capital.providers.synthetic import SyntheticMarketProvider
from hermes_capital.services.market_data import MarketDataService

NOW = datetime(2026, 1, 2, 16, tzinfo=UTC)


def test_market_migration_is_idempotent_and_separate(tmp_path: Path) -> None:
    capital = tmp_path / "capital.sqlite3"
    market = tmp_path / "market.sqlite3"
    capital.write_bytes(b"capital-placeholder")
    upgrade_market_database(market)
    upgrade_market_database(market)
    status = inspect_market_database(market)
    assert status.current_revision == "market_0001_initial"
    assert status.foreign_keys is True
    assert capital.read_bytes() == b"capital-placeholder"


def test_pipeline_persists_and_selects_offline_observation(tmp_path: Path) -> None:
    repository = MarketDataRepository(tmp_path / "market.sqlite3")
    provider = SyntheticMarketProvider()
    service = MarketDataService(repository, now=NOW)
    observation = provider.fixture_price(
        observation_id="pipeline",
        instrument_id="instrument",
        listing_id="listing",
        value="10",
    )
    result = service.ingest((observation,), provider_id=provider.provider.provider_id)
    selected = service.select(
        MarketDataRequest(
            "pipeline-request",
            listing_id="listing",
            observation_types=(ObservationType.CLOSE,),
            valuation_as_of=NOW,
            knowledge_cutoff=NOW,
            scope=EligibilityScope.VALUATION,
        )
    )
    assert result.status == "COMPLETE"
    assert selected.eligible
    assert repository.database_path.name == "market.sqlite3"
    assert service.reconcile().status == "PASS"


def test_calendar_distinguishes_weekend_and_crypto_continuous() -> None:
    friday = datetime(2026, 1, 2, 16, tzinfo=UTC)
    saturday = friday + timedelta(days=1)
    paris = calendar_for("XPAR", start=friday, end=saturday)
    crypto = calendar_for("CRYPTO", start=friday, end=saturday)
    assert paris.state_at(saturday) == "CLOSED"
    assert crypto.state_at(saturday) == "CONTINUOUS"


def test_cli_market_demo_preserves_m05_reference() -> None:
    result = CliRunner().invoke(app, ["market", "demo", "--json"])
    assert result.exit_code == 0, result.stdout
    assert '"amount": "10505"' in result.stdout
    assert '"amount": "505"' in result.stdout
    assert '"simple_return": "0.0505"' in result.stdout
