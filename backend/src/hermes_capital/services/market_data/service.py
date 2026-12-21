"""Offline-first acquisition, normalization, selection and refresh services."""

# ruff: noqa: E501

from __future__ import annotations

import hashlib
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Any

from hermes_capital.domain.market_data import (
    EligibilityScope,
    FreshnessStatus,
    FXRateObservation,
    Granularity,
    KnowledgeMode,
    MarketDataIssue,
    MarketDataProvider,
    MarketDataQuality,
    MarketDataRequest,
    MarketDataSelection,
    MarketIssueCode,
    MarketObservation,
    ObservationType,
    ProviderHealth,
    ProviderInstrumentMapping,
    ProviderMode,
    RefreshPlan,
    SessionState,
    ValidationStatus,
)
from hermes_capital.infrastructure.market_database.migrations import inspect_market_database
from hermes_capital.infrastructure.market_repositories.repository import (
    IngestionRecord,
    MarketDataRepository,
)
from hermes_capital.providers import ProviderRegistry
from hermes_capital.providers.base import ProviderError, issue_from_provider_error


@dataclass(frozen=True, slots=True)
class IngestionResult:
    """Outcome of one offline or provider-backed ingestion run."""

    status: str
    provider_id: str
    request_id: str | None
    records: tuple[IngestionRecord, ...]
    issues: tuple[MarketDataIssue, ...]
    mode: ProviderMode

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "provider_id": self.provider_id,
            "request_id": self.request_id,
            "records": [record.to_dict() for record in self.records],
            "issues": [issue.to_dict() for issue in self.issues],
            "mode": self.mode.value,
        }


@dataclass(frozen=True, slots=True)
class MarketReconciliation:
    """Read-only consistency report for M06 storage."""

    status: str
    database: dict[str, Any]
    counts: dict[str, int]
    issues: tuple[MarketDataIssue, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "database": self.database,
            "counts": self.counts,
            "issues": [issue.to_dict() for issue in self.issues],
        }


class MarketDataService:
    """M06 authority for external observations, never for financial balances."""

    def __init__(
        self,
        repository: MarketDataRepository,
        providers: ProviderRegistry | None = None,
        *,
        now: datetime | None = None,
    ) -> None:
        self.repository = repository
        self.providers = providers or ProviderRegistry()
        self._now = now or datetime.now(UTC)
        if self._now.tzinfo is None or self._now.utcoffset() is None:
            raise ValueError("Market service clock must be timezone-aware")
        self._now = self._now.astimezone(UTC)

    @property
    def now(self) -> datetime:
        return self._now

    def register_provider_catalog(self) -> tuple[MarketDataProvider, ...]:
        providers = self.providers.all()
        for provider in providers:
            self.repository.register_provider(provider, now=self.now)
        return providers

    def register_mapping(self, mapping: ProviderInstrumentMapping) -> None:
        self.repository.register_mapping(mapping, now=self.now)

    def ingest(
        self,
        observations: tuple[MarketObservation, ...],
        *,
        provider_id: str = "manual.offline",
        request_id: str | None = None,
        mode: ProviderMode = ProviderMode.OFFLINE,
        reason: str = "INGEST",
    ) -> IngestionResult:
        normalized: list[MarketObservation] = []
        issues: list[MarketDataIssue] = []
        for observation in observations:
            checked, observation_issues = self.normalize(observation)
            normalized.append(checked)
            issues.extend(observation_issues)
        records = tuple(
            self.repository.store_observation(
                item, issues=tuple(item.quality.issues), reason=reason, now=self.now
            )
            for item in normalized
            if item.quality.validation
            not in {ValidationStatus.INVALID, ValidationStatus.QUARANTINED}
        )
        status = "COMPLETE" if records and not issues else "PARTIAL" if records else "REJECTED"
        return IngestionResult(status, provider_id, request_id, records, tuple(issues), mode)

    def acquire(self, request: MarketDataRequest) -> IngestionResult:
        provider_id = request.provider_id or "synthetic.m06"
        provider = self.providers.provider(provider_id)
        started = self.now
        try:
            response = provider.fetch(request)
        except ProviderError as error:
            issue = issue_from_provider_error(error, reference=provider_id)
            self.repository.record_acquisition(
                f"acq:{request.request_id}",
                request,
                provider_id,
                "REJECTED",
                ProviderMode.NOT_VERIFIED.value,
                {"issues": [issue.to_dict()]},
                started_at=started,
                ended_at=self.now,
            )
            return IngestionResult(
                "REJECTED", provider_id, request.request_id, (), (issue,), ProviderMode.NOT_VERIFIED
            )
        result = self.ingest(
            response.observations,
            provider_id=provider_id,
            request_id=request.request_id,
            mode=response.mode,
            reason="ACQUIRE",
        )
        provider_issues = tuple(response.issues)
        combined_issues = provider_issues + result.issues
        combined_status = (
            "COMPLETE"
            if result.records and not combined_issues
            else "PARTIAL"
            if result.records
            else "REJECTED"
        )
        result = IngestionResult(
            combined_status,
            result.provider_id,
            result.request_id,
            result.records,
            combined_issues,
            result.mode,
        )
        self.repository.record_acquisition(
            f"acq:{request.request_id}",
            request,
            provider_id,
            result.status,
            response.mode.value,
            result.to_dict(),
            started_at=started,
            ended_at=self.now,
        )
        return result

    def normalize(
        self, observation: MarketObservation
    ) -> tuple[MarketObservation, tuple[MarketDataIssue, ...]]:
        """Apply structural checks and qualify without inventing replacement values."""

        issues: list[MarketDataIssue] = []
        quality = observation.quality
        if observation.market_event_at > self.now:
            issues.append(
                MarketDataIssue(
                    MarketIssueCode.FUTURE_TIMESTAMP,
                    "L'instant de marché est postérieur à l'horloge d'ingestion.",
                    reference=observation.observation_id,
                )
            )
        if observation.adjustment.value == "UNKNOWN":
            issues.append(
                MarketDataIssue(
                    MarketIssueCode.ADJUSTMENT_UNCERTAIN,
                    "Le niveau d'ajustement n'est pas démontré.",
                    severity="WARNING",
                    reference=observation.observation_id,
                    affects_valuation=True,
                    affects_execution=True,
                )
            )
        if observation.quality.session_state is SessionState.UNKNOWN:
            issues.append(
                MarketDataIssue(
                    MarketIssueCode.CALENDAR_UNKNOWN,
                    "La séance de marché n'est pas démontrée.",
                    severity="WARNING",
                    reference=observation.observation_id,
                    affects_valuation=False,
                    affects_execution=True,
                )
            )
        for issue in issues:
            quality = quality.with_issue(issue)
        if any(issue.code is MarketIssueCode.FUTURE_TIMESTAMP for issue in issues):
            quality = MarketDataQuality(
                validation=ValidationStatus.QUARANTINED,
                freshness=FreshnessStatus.UNKNOWN,
                display_eligible=False,
                research_eligible=False,
                valuation_eligible=False,
                execution_eligible=False,
                session_state=quality.session_state,
                issues=quality.issues,
                quality_score=quality.quality_score,
            )
        return replace(observation, quality=quality), tuple(issues)

    def select(self, request: MarketDataRequest) -> MarketDataSelection:
        """Select one current observation with no look-ahead and explicit ambiguity."""

        candidates = self.repository.observations(
            instrument_id=request.instrument_id,
            listing_id=request.listing_id,
            observation_types=tuple(item.value for item in request.observation_types),
            start_at=request.start_at,
            end_at=request.end_at,
        )
        as_of = request.valuation_as_of or request.end_at or self.now
        cutoff = request.knowledge_cutoff or as_of
        temporal = [item for item in candidates if item.market_event_at <= as_of]
        if not temporal and candidates:
            return self._selection_rejected(
                request,
                MarketDataIssue(
                    MarketIssueCode.LOOK_AHEAD,
                    "Toutes les observations candidates sont futures à la valuation_as_of.",
                    reference=request.request_id,
                ),
            )
        admissible: list[MarketObservation] = []
        unknown_availability = False
        stale_seen = False
        for item in temporal:
            if (
                item.knowledge_mode is not request.knowledge_mode
                and request.knowledge_mode is KnowledgeMode.AS_KNOWN
            ):
                continue
            available = item.was_available_at(cutoff)
            if request.knowledge_mode is KnowledgeMode.AS_KNOWN and available is not True:
                unknown_availability = unknown_availability or available is None
                continue
            if not item.is_eligible_for(request.scope):
                continue
            age_seconds = max(0.0, (as_of - item.market_event_at).total_seconds())
            if item.quality.freshness is FreshnessStatus.STALE and not request.allow_stale:
                stale_seen = True
                continue
            if (
                request.max_age_seconds is not None
                and age_seconds > request.max_age_seconds
                and not request.allow_stale
            ):
                stale_seen = True
                continue
            admissible.append(item)
        if not admissible:
            code = (
                MarketIssueCode.NOT_AVAILABLE_AT_CUTOFF
                if unknown_availability
                else MarketIssueCode.STALE_RESPONSE
                if stale_seen
                else MarketIssueCode.OBSERVATION_MISSING
            )
            issue = MarketDataIssue(
                code,
                "Aucune observation admissible ne satisfait la politique temporelle et qualité.",
                reference=request.request_id,
            )
            if stale_seen:
                return MarketDataSelection(
                    "STALE",
                    None,
                    (issue,),
                    selected_at=self.now,
                    request_id=request.request_id,
                    mode=request.knowledge_mode,
                )
            return self._selection_rejected(request, issue)
        latest_event = max(item.market_event_at for item in admissible)
        latest = [item for item in admissible if item.market_event_at == latest_event]
        latest_available = max(
            item.available_at or datetime.min.replace(tzinfo=UTC) for item in latest
        )
        tied = [
            item
            for item in latest
            if (item.available_at or datetime.min.replace(tzinfo=UTC)) == latest_available
        ]
        hashes = {item.content_hash for item in tied}
        if len(hashes) > 1:
            return MarketDataSelection(
                "AMBIGUOUS",
                None,
                (
                    MarketDataIssue(
                        MarketIssueCode.OBSERVATION_AMBIGUOUS,
                        "Plusieurs observations concurrentes ont la même priorité temporelle.",
                        reference=request.request_id,
                    ),
                ),
                selected_at=self.now,
                request_id=request.request_id,
                mode=request.knowledge_mode,
            )
        selected = min(tied, key=lambda item: (item.provider_id, item.observation_id))
        status = "SELECTED"
        if selected.quality.freshness is FreshnessStatus.STALE:
            status = "STALE"
        return MarketDataSelection(
            status,
            selected,
            selected_at=self.now,
            request_id=request.request_id,
            mode=request.knowledge_mode,
        )

    def select_fx(
        self, request: MarketDataRequest, base_currency: str, quote_currency: str
    ) -> MarketDataSelection:
        """Select a direct or inverse pair; cross-rates are never inferred."""

        pair_candidates = self.repository.observations(
            instrument_id=request.instrument_id,
            listing_id=request.listing_id,
            observation_types=(ObservationType.FX_REFERENCE.value,),
        )
        base = base_currency.upper()
        quote = quote_currency.upper()
        direct = [
            item
            for item in pair_candidates
            if isinstance(item, FXRateObservation)
            and item.base_currency == base
            and item.quote_currency == quote
        ]
        inverse = [
            item
            for item in pair_candidates
            if isinstance(item, FXRateObservation)
            and item.base_currency == quote
            and item.quote_currency == base
        ]
        if not direct and not inverse:
            return self._selection_rejected(
                request,
                MarketDataIssue(
                    MarketIssueCode.CURRENCY_PAIR_MISMATCH,
                    f"Aucun taux direct ou inverse {base}/{quote} n'est disponible.",
                    reference=f"{base}/{quote}",
                ),
            )
        selected_request = replace(request, observation_types=(ObservationType.FX_REFERENCE,))
        # The normal selector enforces cutoffs and quality; filter pair after it by a local candidate request.
        eligible = [
            item
            for item in (*direct, *inverse)
            if self._eligible_temporally(item, selected_request)
        ]
        if not eligible:
            return self._selection_rejected(
                request,
                MarketDataIssue(
                    MarketIssueCode.NOT_AVAILABLE_AT_CUTOFF,
                    "Le taux FX n'est pas admissible à la cutoff.",
                    reference=f"{base}/{quote}",
                ),
            )
        chosen = max(
            eligible,
            key=lambda item: (
                item.market_event_at,
                item.available_at or datetime.min.replace(tzinfo=UTC),
                item.provider_id,
                item.observation_id,
            ),
        )
        return MarketDataSelection(
            "SELECTED",
            chosen,
            selected_at=self.now,
            request_id=request.request_id,
            mode=request.knowledge_mode,
        )

    def plan_refresh(self, requests: tuple[MarketDataRequest, ...]) -> RefreshPlan:
        missing: list[tuple[str, str, str]] = []
        provider_ids: list[str] = []
        for request in requests:
            provider_id = request.provider_id or "synthetic.m06"
            provider_ids.append(provider_id)
            existing = self.repository.observations(
                instrument_id=request.instrument_id,
                listing_id=request.listing_id,
                observation_types=tuple(item.value for item in request.observation_types),
                start_at=request.start_at,
                end_at=request.end_at,
            )
            if not existing:
                missing.append(
                    (
                        request.request_id,
                        request.start_at.isoformat() if request.start_at else "",
                        request.end_at.isoformat() if request.end_at else "",
                    )
                )
        unique_providers = tuple(dict.fromkeys(provider_ids))
        network_required = any(
            self.providers.provider(item).provider.network_required for item in unique_providers
        )
        plan_id = (
            "refresh:"
            + hashlib.sha256(
                "|".join(item.request_id for item in requests).encode("utf-8")
            ).hexdigest()[:16]
        )
        return RefreshPlan(
            plan_id,
            self.now,
            tuple(item.request_id for item in requests),
            tuple(missing),
            unique_providers,
            network_required,
            ProviderMode.OFFLINE if not network_required else ProviderMode.NOT_VERIFIED,
        )

    def refresh(
        self, requests: tuple[MarketDataRequest, ...], *, dry_run: bool = False
    ) -> dict[str, Any]:
        plan = self.plan_refresh(requests)
        if dry_run:
            return {"status": "DRY_RUN", "plan": plan.to_dict(), "results": []}
        results = tuple(self.acquire(request) for request in requests)
        return {
            "status": "COMPLETE"
            if all(item.status in {"COMPLETE", "PARTIAL"} for item in results)
            else "PARTIAL",
            "plan": plan.to_dict(),
            "results": [item.to_dict() for item in results],
        }

    def refresh_due(self, requests: tuple[MarketDataRequest, ...]) -> tuple[MarketDataRequest, ...]:
        """Return only requests whose local history has a missing window."""

        plan = self.plan_refresh(requests)
        due = set(plan.request_ids) if plan.missing_windows else set()
        return tuple(request for request in requests if request.request_id in due)

    def refresh_instrument(
        self,
        instrument_id: str,
        *,
        provider_id: str = "synthetic.m06",
        start_at: datetime | None = None,
        end_at: datetime | None = None,
        granularity: Granularity = Granularity.ONE_DAY,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Refresh one canonical instrument through the selected provider."""

        request = MarketDataRequest(
            request_id=f"instrument-refresh:{instrument_id}:{provider_id}",
            instrument_id=instrument_id,
            provider_id=provider_id,
            observation_types=(ObservationType.CLOSE,),
            granularity=granularity,
            start_at=start_at,
            end_at=end_at,
            valuation_as_of=end_at,
            knowledge_cutoff=end_at,
            scope=EligibilityScope.RESEARCH,
        )
        return self.refresh((request,), dry_run=dry_run)

    def refresh_portfolio(
        self,
        instrument_ids: tuple[str, ...],
        *,
        provider_id: str = "synthetic.m06",
        end_at: datetime | None = None,
        dry_run: bool = True,
    ) -> dict[str, Any]:
        """Refresh a bounded list; no scheduler or background worker is created."""

        requests = tuple(
            MarketDataRequest(
                request_id=f"portfolio-refresh:{instrument_id}:{provider_id}",
                instrument_id=instrument_id,
                provider_id=provider_id,
                observation_types=(ObservationType.CLOSE,),
                end_at=end_at,
                valuation_as_of=end_at,
                knowledge_cutoff=end_at,
                scope=EligibilityScope.RESEARCH,
            )
            for instrument_id in instrument_ids
        )
        return self.refresh(requests, dry_run=dry_run)

    def backfill_history(
        self,
        *,
        instrument_id: str,
        start_at: datetime,
        end_at: datetime,
        provider_id: str = "synthetic.m06",
        granularity: Granularity = Granularity.ONE_DAY,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Bounded historical backfill; provider decides whether interval is supported."""

        return self.refresh_instrument(
            instrument_id,
            provider_id=provider_id,
            start_at=start_at,
            end_at=end_at,
            granularity=granularity,
            dry_run=dry_run,
        )

    def health(self) -> tuple[ProviderHealth, ...]:
        return self.providers.health(self.now)

    def quality(self, *, observation_id: str | None = None) -> tuple[dict[str, Any], ...]:
        observations = (
            (self.repository.current_observation(observation_id),)
            if observation_id is not None
            else self.repository.observations()
        )
        return tuple(
            {"observation_id": item.observation_id, "quality": item.quality.to_dict()}
            for item in observations
            if item is not None
        )

    def reconcile(self) -> MarketReconciliation:
        status = inspect_market_database(self.repository.database_path)
        issues: list[MarketDataIssue] = []
        if not status.initialized or status.integrity != "ok" or not status.foreign_keys:
            issues.append(
                MarketDataIssue(
                    MarketIssueCode.REVIEW_REQUIRED, "La base market n'est pas prête ou intègre."
                )
            )
        return MarketReconciliation(
            "PASS" if not issues else "FAIL",
            status.as_dict(),
            self.repository.summary(),
            tuple(issues),
        )

    def _eligible_temporally(self, item: MarketObservation, request: MarketDataRequest) -> bool:
        as_of = request.valuation_as_of or request.end_at or self.now
        cutoff = request.knowledge_cutoff or as_of
        if item.market_event_at > as_of:
            return False
        if (
            request.knowledge_mode is KnowledgeMode.AS_KNOWN
            and item.was_available_at(cutoff) is not True
        ):
            return False
        if not item.is_eligible_for(request.scope):
            return False
        return not (item.quality.freshness is FreshnessStatus.STALE and not request.allow_stale)

    def _selection_rejected(
        self, request: MarketDataRequest, issue: MarketDataIssue
    ) -> MarketDataSelection:
        return MarketDataSelection(
            "REJECTED",
            None,
            (issue,),
            selected_at=self.now,
            request_id=request.request_id,
            mode=request.knowledge_mode,
        )


def default_market_service(database_path: Any, *, now: datetime | None = None) -> MarketDataService:
    """Build a service for a path without coupling the domain to SQLite."""

    return MarketDataService(MarketDataRepository(database_path), now=now)
