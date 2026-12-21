from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

from hermes_capital.domain.market_data import (
    EligibilityScope,
    FreshnessStatus,
    MarketDataQuality,
    MarketDataRequest,
    MarketIssueCode,
    ObservationType,
    ValidationStatus,
)
from hermes_capital.infrastructure.market_repositories.repository import MarketDataRepository
from hermes_capital.providers import ProviderError, YahooFinanceAdapter
from hermes_capital.providers.synthetic import SyntheticMarketProvider
from hermes_capital.services.market_data import MarketDataService, qualify_for_m04

NOW = datetime(2026, 1, 2, 16, tzinfo=UTC)


def service(
    tmp_path: Path, *, now: datetime = NOW
) -> tuple[MarketDataService, SyntheticMarketProvider]:
    provider = SyntheticMarketProvider()
    return MarketDataService(MarketDataRepository(tmp_path / "market.sqlite3"), now=now), provider


def request(
    listing_id: str = "listing",
    *,
    as_of: datetime = NOW,
    scope: EligibilityScope = EligibilityScope.VALUATION,
) -> MarketDataRequest:
    return MarketDataRequest(
        request_id=f"request:{listing_id}:{as_of.isoformat()}",
        listing_id=listing_id,
        observation_types=(ObservationType.CLOSE,),
        valuation_as_of=as_of,
        knowledge_cutoff=as_of,
        scope=scope,
    )


def test_ingestion_is_idempotent_and_revisions_are_insert_only(tmp_path: Path) -> None:
    service_instance, provider = service(tmp_path)
    observation = provider.fixture_price(
        observation_id="same", instrument_id="instrument", listing_id="listing", value="10"
    )
    assert service_instance.ingest((observation,)).records[0].status == "INSERTED"
    assert service_instance.ingest((observation,)).records[0].status == "IDEMPOTENT"
    corrected = replace(observation, value=observation.value + 1)  # type: ignore[operator]
    assert service_instance.ingest((corrected,)).records[0].revision == 2
    assert len(service_instance.repository.observation_revisions("same")) == 2


def test_as_known_rejects_unknown_availability(tmp_path: Path) -> None:
    service_instance, provider = service(tmp_path)
    observation = provider.fixture_price(
        observation_id="unknown-availability",
        instrument_id="instrument",
        listing_id="listing",
        value="10",
        available_at=None,
    )
    service_instance.ingest((observation,))
    selection = service_instance.select(request())
    assert selection.status == "REJECTED"
    assert selection.issues[0].code is MarketIssueCode.NOT_AVAILABLE_AT_CUTOFF


def test_future_observation_is_rejected_as_look_ahead(tmp_path: Path) -> None:
    service_instance, provider = service(tmp_path, now=NOW + timedelta(hours=2))
    observation = provider.fixture_price(
        observation_id="future",
        instrument_id="instrument",
        listing_id="listing",
        value="10",
        observed_at=NOW,
    )
    service_instance.ingest((observation,))
    selection = service_instance.select(request(as_of=NOW - timedelta(hours=1)))
    assert selection.issues[0].code is MarketIssueCode.LOOK_AHEAD


def test_stale_is_qualified_and_not_silently_used(tmp_path: Path) -> None:
    service_instance, provider = service(tmp_path)
    observation = provider.fixture_price(
        observation_id="stale", instrument_id="instrument", listing_id="listing", value="10"
    )
    stale_quality = MarketDataQuality(
        validation=ValidationStatus.VALID,
        freshness=FreshnessStatus.STALE,
        display_eligible=True,
        research_eligible=True,
        valuation_eligible=True,
        execution_eligible=False,
    )
    service_instance.ingest((replace(observation, quality=stale_quality),))
    selection = service_instance.select(request())
    assert selection.status == "STALE"
    assert selection.issues[0].code is MarketIssueCode.STALE_RESPONSE


def test_same_timestamp_conflict_is_ambiguous(tmp_path: Path) -> None:
    service_instance, provider = service(tmp_path)
    first = provider.fixture_price(
        observation_id="a", instrument_id="instrument", listing_id="listing", value="10"
    )
    second = provider.fixture_price(
        observation_id="b", instrument_id="instrument", listing_id="listing", value="11"
    )
    service_instance.ingest((first, second))
    selection = service_instance.select(request())
    assert selection.status == "AMBIGUOUS"
    assert selection.issues[0].code is MarketIssueCode.OBSERVATION_AMBIGUOUS


def test_m04_qualification_is_controlled_and_does_not_execute(tmp_path: Path) -> None:
    service_instance, provider = service(tmp_path)
    observation = provider.fixture_price(
        observation_id="close", instrument_id="instrument", listing_id="listing", value="10"
    )
    service_instance.ingest((observation,))
    selection = service_instance.select(request(scope=EligibilityScope.RESEARCH))
    qualification = qualify_for_m04(selection)
    assert qualification.status == "REJECTED"
    assert qualification.eligible is False
    assert "M04_REMAINS_EXECUTION_AUTHORITY" in qualification.to_dict()["authority"]


def test_public_adapters_are_network_disabled_by_default() -> None:
    adapter = YahooFinanceAdapter()
    try:
        adapter.fetch(request("listing"))
    except ProviderError as error:
        assert error.code.value == "NETWORK_DISABLED"
    else:
        raise AssertionError("network provider unexpectedly returned data")
    assert adapter.health(NOW).status == "DISABLED"
    assert adapter.provider.to_dict()["implementation_status"] == "IMPLEMENTED_OFFLINE_VERIFIED"
    assert adapter.provider.to_dict()["live_status"] == "LIVE_NOT_VERIFIED"
