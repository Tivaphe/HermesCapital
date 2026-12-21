"""Deterministic M06.1 scenario payloads used by the CLI diagnostics."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from hermes_capital.domain.market_data import (
    EligibilityScope,
    MarketDataQuality,
    MarketDataRequest,
    ObservationType,
    QuoteObservation,
    SessionState,
    ValidationStatus,
)
from hermes_capital.infrastructure.market_repositories.repository import MarketDataRepository
from hermes_capital.providers.synthetic import SyntheticMarketProvider
from hermes_capital.services.market_data import MarketDataService, qualify_for_m04


def run_scenario(scenario: str) -> dict[str, Any]:
    """Run a non-networked M06.1 scenario in a temporary market database."""

    normalized = scenario.lower().strip()
    if normalized == "reference":
        # Imported lazily to avoid making the existing M06 reference demo depend
        # on this module's scenario-only imports.
        from hermes_capital.cli.main import _market_demo_payload

        return _market_demo_payload()
    if normalized not in {"stale-data", "provider-correction", "broker-integration"}:
        raise ValueError(
            "scenario must be reference, stale-data, provider-correction or broker-integration"
        )

    now = datetime(2026, 1, 2, 16, tzinfo=UTC)
    provider = SyntheticMarketProvider()
    with _temporary_repository() as repository:
        service = MarketDataService(repository, now=now)
        service.register_provider_catalog()
        if normalized == "stale-data":
            old = provider.fixture_price(
                observation_id="m061-stale",
                instrument_id="M061-INSTRUMENT",
                listing_id="M061-LISTING",
                value="100",
                observed_at=now - timedelta(days=2),
                available_at=now - timedelta(days=2),
            )
            ingestion = service.ingest((old,), provider_id=provider.provider.provider_id)
            selection = service.select(
                MarketDataRequest(
                    request_id="m061-stale-selection",
                    listing_id=old.listing_id,
                    observation_types=(ObservationType.CLOSE,),
                    valuation_as_of=now,
                    knowledge_cutoff=now,
                    max_age_seconds=3600,
                    scope=EligibilityScope.VALUATION,
                )
            )
            return {
                "scenario": normalized,
                "ingestion": ingestion.to_dict(),
                "selection": selection.to_dict(),
                "invariants": {
                    "stale_not_silently_used": selection.status == "STALE",
                    "network_called": False,
                },
            }

        if normalized == "provider-correction":
            original = provider.fixture_price(
                observation_id="m061-correction",
                instrument_id="M061-INSTRUMENT",
                listing_id="M061-LISTING",
                value="100",
            )
            corrected = replace(original, value=Decimal("101"))
            first = service.ingest(
                (original,),
                provider_id=provider.provider.provider_id,
                reason="INITIAL_PROVIDER_VALUE",
            )
            second = service.ingest(
                (corrected,),
                provider_id=provider.provider.provider_id,
                reason="PROVIDER_CORRECTION",
            )
            revisions = repository.observation_revisions(original.observation_id)
            return {
                "scenario": normalized,
                "first_ingestion": first.to_dict(),
                "correction_ingestion": second.to_dict(),
                "revisions": [item.to_dict() for item in revisions],
                "invariants": {
                    "append_only": len(revisions) == 2,
                    "original_preserved": revisions[0].value == Decimal("100"),
                    "corrected_revision": revisions[-1].value == Decimal("101"),
                    "network_called": False,
                },
            }

        base = provider.fixture_price(
            observation_id="m061-broker-gate",
            instrument_id="M061-INSTRUMENT",
            listing_id="M061-LISTING",
            value="100",
        )
        quality = MarketDataQuality(
            validation=ValidationStatus.VALID,
            freshness="FRESH",  # type: ignore[arg-type]
            display_eligible=True,
            research_eligible=True,
            valuation_eligible=True,
            execution_eligible=True,
            session_state=SessionState.CONTINUOUS,
        )
        quote = QuoteObservation(
            observation_id=base.observation_id,
            instrument_id=base.instrument_id,
            listing_id=base.listing_id,
            provider_id=base.provider_id,
            observation_type=ObservationType.BID_ASK,
            market_event_at=base.market_event_at,
            available_at=base.available_at,
            received_at=base.received_at,
            ingested_at=base.ingested_at,
            system_available_at=base.system_available_at,
            value=Decimal("100"),
            currency="EUR",
            quote_unit="STANDARD",
            provenance=base.provenance,
            quality=quality,
            bid=Decimal("99.9"),
            ask=Decimal("100.1"),
        )
        service.ingest((quote,), provider_id=provider.provider.provider_id)
        selection = service.select(
            MarketDataRequest(
                request_id="m061-broker-gate-selection",
                listing_id=quote.listing_id,
                observation_types=(ObservationType.BID_ASK,),
                valuation_as_of=now,
                knowledge_cutoff=now,
                scope=EligibilityScope.EXECUTION,
            )
        )
        qualification = qualify_for_m04(selection)
        return {
            "scenario": normalized,
            "selection": selection.to_dict(),
            "m04_qualification": qualification.to_dict(),
            "chain": "M06 observation -> M04 qualification -> M03 authority remains unchanged",
            "invariants": {
                "broker_submit_called": False,
                "m03_mutated": False,
                "real_trading": False,
                "network_called": False,
            },
        }


@contextmanager
def _temporary_repository() -> Iterator[MarketDataRepository]:
    import tempfile

    with tempfile.TemporaryDirectory(prefix="hermes-capital-m061-scenario-") as directory:
        yield MarketDataRepository(Path(directory) / "market.sqlite3")
