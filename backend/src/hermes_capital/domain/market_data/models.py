"""Canonical immutable market-data domain objects for M06.

The domain deliberately models observations, provenance and qualification only.
It does not model capital, positions, orders, executions or accounting facts.
All monetary and market values use ``Decimal`` and every timestamp is UTC.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any, Self

from hermes_capital.domain.common.exceptions import InvariantViolation
from hermes_capital.domain.common.precision import ensure_decimal
from hermes_capital.domain.common.time import ensure_aware_utc


class AssetClass(StrEnum):
    """Canonical asset categories supported by the first M06 pipeline."""

    EQUITY = "EQUITY"
    ETF = "ETF"
    CRYPTO = "CRYPTO"
    FX = "FX"
    OTHER = "OTHER"


class ObservationType(StrEnum):
    """Economic meaning of an observation; meanings are not interchangeable."""

    LAST_TRADE = "LAST_TRADE"
    BID = "BID"
    ASK = "ASK"
    MID = "MID"
    BID_ASK = "BID_ASK"
    OPEN = "OPEN"
    HIGH = "HIGH"
    LOW = "LOW"
    CLOSE = "CLOSE"
    OFFICIAL_CLOSE = "OFFICIAL_CLOSE"
    SETTLEMENT = "SETTLEMENT"
    REFERENCE_PRICE = "REFERENCE_PRICE"
    FX_REFERENCE = "FX_REFERENCE"
    OHLCV_BAR = "OHLCV_BAR"


class Granularity(StrEnum):
    """Supported request/bar granularities."""

    TICK = "TICK"
    ONE_MINUTE = "1_MINUTE"
    FIVE_MINUTES = "5_MINUTES"
    FIFTEEN_MINUTES = "15_MINUTES"
    THIRTY_MINUTES = "30_MINUTES"
    ONE_HOUR = "1_HOUR"
    FOUR_HOURS = "4_HOURS"
    ONE_DAY = "1_DAY"
    ONE_WEEK = "1_WEEK"
    ONE_MONTH = "1_MONTH"


class AdjustmentBasis(StrEnum):
    """Adjustment basis attached to a price series."""

    RAW_UNADJUSTED = "RAW_UNADJUSTED"
    SPLIT_ADJUSTED = "SPLIT_ADJUSTED"
    DIVIDEND_ADJUSTED = "DIVIDEND_ADJUSTED"
    TOTAL_RETURN_ADJUSTED = "TOTAL_RETURN_ADJUSTED"
    PROVIDER_ADJUSTED = "PROVIDER_ADJUSTED"
    UNKNOWN = "UNKNOWN"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class KnowledgeMode(StrEnum):
    """Information set used when selecting an observation."""

    AS_KNOWN = "AS_KNOWN"
    ECONOMIC_RECONSTRUCTION = "ECONOMIC_RECONSTRUCTION"


class ValidationStatus(StrEnum):
    """Structural/semantic validation result."""

    VALID = "VALID"
    VALID_WITH_WARNINGS = "VALID_WITH_WARNINGS"
    SUSPECT = "SUSPECT"
    QUARANTINED = "QUARANTINED"
    INVALID = "INVALID"
    UNAVAILABLE = "UNAVAILABLE"


class FreshnessStatus(StrEnum):
    """Freshness is separate from structural validity."""

    FRESH = "FRESH"
    AGING = "AGING"
    STALE = "STALE"
    UNKNOWN = "UNKNOWN"


class EligibilityScope(StrEnum):
    """Use case for which a fact may be consumed."""

    DISPLAY = "DISPLAY"
    RESEARCH = "RESEARCH"
    VALUATION = "VALUATION"
    EXECUTION = "EXECUTION"


class SessionState(StrEnum):
    """Market-session state independent from provider quality."""

    UNKNOWN = "UNKNOWN"
    CLOSED = "CLOSED"
    PRE_MARKET = "PRE_MARKET"
    OPEN = "OPEN"
    BREAK = "BREAK"
    POST_MARKET = "POST_MARKET"
    HALTED = "HALTED"
    SUSPENDED = "SUSPENDED"
    CONTINUOUS = "CONTINUOUS"


class MappingStatus(StrEnum):
    """Lifecycle of a provider symbol mapping."""

    UNVERIFIED = "UNVERIFIED"
    CANDIDATE = "CANDIDATE"
    VERIFIED = "VERIFIED"
    AMBIGUOUS = "AMBIGUOUS"
    CONFLICTED = "CONFLICTED"
    EXPIRED = "EXPIRED"
    DISABLED = "DISABLED"


class ProviderMode(StrEnum):
    """Whether a provider result is offline or network-derived."""

    OFFLINE = "OFFLINE"
    LIVE = "LIVE"
    CACHE_ONLY = "CACHE_ONLY"
    NOT_VERIFIED = "NOT_VERIFIED"


class MarketIssueCode(StrEnum):
    """Structured qualification/rejection reasons."""

    PROVIDER_UNAVAILABLE = "PROVIDER_UNAVAILABLE"
    NETWORK_DISABLED = "NETWORK_DISABLED"
    NETWORK_TIMEOUT = "NETWORK_TIMEOUT"
    RATE_LIMITED = "RATE_LIMITED"
    INVALID_RESPONSE = "INVALID_RESPONSE"
    UNSUPPORTED_INTERVAL = "UNSUPPORTED_INTERVAL"
    UNSUPPORTED_INSTRUMENT = "UNSUPPORTED_INSTRUMENT"
    UNKNOWN_SYMBOL = "UNKNOWN_SYMBOL"
    AMBIGUOUS_SYMBOL = "AMBIGUOUS_SYMBOL"
    EMPTY_RESPONSE = "EMPTY_RESPONSE"
    STALE_RESPONSE = "STALE_RESPONSE"
    FUTURE_TIMESTAMP = "FUTURE_TIMESTAMP"
    INVALID_CURRENCY = "INVALID_CURRENCY"
    INVALID_QUOTE_UNIT = "INVALID_QUOTE_UNIT"
    INVALID_ADJUSTMENT = "INVALID_ADJUSTMENT"
    SCHEMA_CHANGED = "SCHEMA_CHANGED"
    ACCESS_DENIED = "ACCESS_DENIED"
    TERMS_UNVERIFIED = "TERMS_UNVERIFIED"
    OBSERVATION_MISSING = "OBSERVATION_MISSING"
    OBSERVATION_AMBIGUOUS = "OBSERVATION_AMBIGUOUS"
    OBSERVATION_CONFLICT = "OBSERVATION_CONFLICT"
    LOOK_AHEAD = "LOOK_AHEAD"
    NOT_AVAILABLE_AT_CUTOFF = "NOT_AVAILABLE_AT_CUTOFF"
    SESSION_CLOSED = "SESSION_CLOSED"
    CALENDAR_UNKNOWN = "CALENDAR_UNKNOWN"
    CORPORATE_ACTION_SUSPECTED = "CORPORATE_ACTION_SUSPECTED"
    CORPORATE_ACTION_UNRESOLVED = "CORPORATE_ACTION_UNRESOLVED"
    ADJUSTMENT_UNCERTAIN = "ADJUSTMENT_UNCERTAIN"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    QUALITY_NOT_ELIGIBLE = "QUALITY_NOT_ELIGIBLE"
    CURRENCY_PAIR_MISMATCH = "CURRENCY_PAIR_MISMATCH"
    REVISION_CONFLICT = "REVISION_CONFLICT"


class MarketDataErrorCode(StrEnum):
    """Operational provider error taxonomy."""

    PROVIDER_UNAVAILABLE = "PROVIDER_UNAVAILABLE"
    NETWORK_DISABLED = "NETWORK_DISABLED"
    NETWORK_TIMEOUT = "NETWORK_TIMEOUT"
    RATE_LIMITED = "RATE_LIMITED"
    INVALID_RESPONSE = "INVALID_RESPONSE"
    UNSUPPORTED_INTERVAL = "UNSUPPORTED_INTERVAL"
    UNSUPPORTED_INSTRUMENT = "UNSUPPORTED_INSTRUMENT"
    UNKNOWN_SYMBOL = "UNKNOWN_SYMBOL"
    AMBIGUOUS_SYMBOL = "AMBIGUOUS_SYMBOL"
    EMPTY_RESPONSE = "EMPTY_RESPONSE"
    STALE_RESPONSE = "STALE_RESPONSE"
    FUTURE_TIMESTAMP = "FUTURE_TIMESTAMP"
    INVALID_CURRENCY = "INVALID_CURRENCY"
    INVALID_QUOTE_UNIT = "INVALID_QUOTE_UNIT"
    INVALID_ADJUSTMENT = "INVALID_ADJUSTMENT"
    SCHEMA_CHANGED = "SCHEMA_CHANGED"
    ACCESS_DENIED = "ACCESS_DENIED"
    TERMS_UNVERIFIED = "TERMS_UNVERIFIED"
    NOT_AVAILABLE_AT_CUTOFF = "NOT_AVAILABLE_AT_CUTOFF"


@dataclass(frozen=True, slots=True)
class MarketDataIssue:
    """An explicit, serializable qualification or provider error."""

    code: MarketIssueCode | MarketDataErrorCode
    message: str
    severity: str = "ERROR"
    reference: str | None = None
    affects_display: bool = True
    affects_research: bool = True
    affects_valuation: bool = True
    affects_execution: bool = True
    details: tuple[tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        try:
            normalized_code: MarketIssueCode | MarketDataErrorCode = MarketIssueCode(self.code)
        except ValueError:
            normalized_code = MarketDataErrorCode(self.code)
        object.__setattr__(self, "code", normalized_code)
        if not self.message.strip():
            raise InvariantViolation("Market-data issue message is required")
        if self.severity not in {"INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise InvariantViolation("Unsupported market-data issue severity")
        object.__setattr__(self, "details", tuple(sorted(self.details)))

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code.value,
            "message": self.message,
            "severity": self.severity,
            "reference": self.reference,
            "affects_display": self.affects_display,
            "affects_research": self.affects_research,
            "affects_valuation": self.affects_valuation,
            "affects_execution": self.affects_execution,
            "details": {key: value for key, value in self.details},
        }


@dataclass(frozen=True, slots=True)
class MarketDataQuality:
    """Quality and use-case eligibility, intentionally not a single score."""

    validation: ValidationStatus = ValidationStatus.VALID
    freshness: FreshnessStatus = FreshnessStatus.UNKNOWN
    display_eligible: bool = False
    research_eligible: bool = False
    valuation_eligible: bool = False
    execution_eligible: bool = False
    session_state: SessionState = SessionState.UNKNOWN
    issues: tuple[MarketDataIssue, ...] = ()
    quality_score: Decimal | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "validation", ValidationStatus(self.validation))
        object.__setattr__(self, "freshness", FreshnessStatus(self.freshness))
        object.__setattr__(self, "session_state", SessionState(self.session_state))
        if self.quality_score is not None:
            score = ensure_decimal(self.quality_score, field_name="quality_score")
            if score < 0 or score > 1:
                raise InvariantViolation("quality_score must be between zero and one")
            object.__setattr__(self, "quality_score", score)
        if self.validation in {ValidationStatus.INVALID, ValidationStatus.QUARANTINED} and (
            self.valuation_eligible or self.execution_eligible
        ):
            raise InvariantViolation(
                "Invalid or quarantined data cannot be valuation/execution eligible"
            )
        object.__setattr__(self, "issues", tuple(self.issues))

    @classmethod
    def valid(cls, *, freshness: FreshnessStatus = FreshnessStatus.FRESH) -> Self:
        return cls(
            validation=ValidationStatus.VALID,
            freshness=freshness,
            display_eligible=True,
            research_eligible=True,
            valuation_eligible=True,
            execution_eligible=False,
        )

    def eligible_for(self, scope: EligibilityScope) -> bool:
        return {
            EligibilityScope.DISPLAY: self.display_eligible,
            EligibilityScope.RESEARCH: self.research_eligible,
            EligibilityScope.VALUATION: self.valuation_eligible,
            EligibilityScope.EXECUTION: self.execution_eligible,
        }[scope]

    def with_issue(self, issue: MarketDataIssue) -> MarketDataQuality:
        return MarketDataQuality(
            self.validation,
            self.freshness,
            self.display_eligible,
            self.research_eligible,
            self.valuation_eligible,
            self.execution_eligible,
            self.session_state,
            (*self.issues, issue),
            self.quality_score,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "validation": self.validation.value,
            "freshness": self.freshness.value,
            "display_eligible": self.display_eligible,
            "research_eligible": self.research_eligible,
            "valuation_eligible": self.valuation_eligible,
            "execution_eligible": self.execution_eligible,
            "session_state": self.session_state.value,
            "quality_score": None if self.quality_score is None else str(self.quality_score),
            "issues": [issue.to_dict() for issue in self.issues],
        }


@dataclass(frozen=True, slots=True)
class MarketDataProvenance:
    """Evidence and temporal chain for one external observation."""

    provider_id: str
    source: str
    source_reference: str | None
    observed_at: datetime
    available_at: datetime | None
    received_at: datetime
    ingested_at: datetime
    raw_payload_hash: str | None = None
    provider_revision: str | None = None
    provider_published_at: datetime | None = None
    system_available_at: datetime | None = None

    def __post_init__(self) -> None:
        if not self.provider_id.strip() or not self.source.strip():
            raise InvariantViolation("Provider and source are required in provenance")
        observed = ensure_aware_utc(self.observed_at)
        available = None if self.available_at is None else ensure_aware_utc(self.available_at)
        received = ensure_aware_utc(self.received_at)
        ingested = ensure_aware_utc(self.ingested_at)
        published = (
            None
            if self.provider_published_at is None
            else ensure_aware_utc(self.provider_published_at)
        )
        system_available = (
            received
            if self.system_available_at is None
            else ensure_aware_utc(self.system_available_at)
        )
        if published is not None and published > received:
            raise InvariantViolation("provider_published_at cannot follow local receipt")
        if system_available < received:
            raise InvariantViolation("system_available_at cannot precede received_at")
        if available is not None and available < observed:
            raise InvariantViolation("available_at cannot precede observed_at")
        if available is not None and received < available:
            raise InvariantViolation("received_at cannot precede available_at")
        if received < observed:
            raise InvariantViolation("received_at cannot precede observed_at")
        if ingested < received:
            raise InvariantViolation("ingested_at cannot precede received_at")
        object.__setattr__(self, "observed_at", observed)
        object.__setattr__(self, "available_at", available)
        object.__setattr__(self, "received_at", received)
        object.__setattr__(self, "ingested_at", ingested)
        object.__setattr__(self, "provider_published_at", published)
        object.__setattr__(self, "system_available_at", system_available)

    def was_available_at(self, cutoff: datetime) -> bool | None:
        if self.available_at is None:
            return None
        return self.available_at <= ensure_aware_utc(cutoff)

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider_id": self.provider_id,
            "source": self.source,
            "source_reference": self.source_reference,
            "observed_at": _timestamp(self.observed_at),
            "available_at": None if self.available_at is None else _timestamp(self.available_at),
            "received_at": _timestamp(self.received_at),
            "ingested_at": _timestamp(self.ingested_at),
            "raw_payload_hash": self.raw_payload_hash,
            "provider_revision": self.provider_revision,
            "provider_published_at": (
                None
                if self.provider_published_at is None
                else _timestamp(self.provider_published_at)
            ),
            "system_available_at": _timestamp(self.system_available_at or self.received_at),
        }


@dataclass(frozen=True, slots=True)
class InstrumentIdentity:
    """Canonical identity independent from venue-specific symbols."""

    instrument_id: str
    canonical_name: str
    asset_class: AssetClass
    base_currency: str | None = None
    identifiers: tuple[tuple[str, str], ...] = ()
    valid_from: datetime | None = None
    valid_until: datetime | None = None

    def __post_init__(self) -> None:
        if not self.instrument_id.strip() or not self.canonical_name.strip():
            raise InvariantViolation("Instrument identity requires an id and canonical name")
        object.__setattr__(self, "asset_class", AssetClass(self.asset_class))
        currency = None if self.base_currency is None else _currency(self.base_currency)
        start = None if self.valid_from is None else ensure_aware_utc(self.valid_from)
        end = None if self.valid_until is None else ensure_aware_utc(self.valid_until)
        if start is not None and end is not None and end <= start:
            raise InvariantViolation("Instrument validity interval must be positive")
        names = [key.strip().upper() for key, _ in self.identifiers]
        if any(not key.strip() or not value.strip() for key, value in self.identifiers):
            raise InvariantViolation("Instrument identifiers cannot be empty")
        if len(names) != len(set(names)):
            raise InvariantViolation("Instrument identifier namespaces must be unique")
        object.__setattr__(self, "base_currency", currency)
        object.__setattr__(self, "canonical_name", self.canonical_name.strip())
        object.__setattr__(
            self,
            "identifiers",
            tuple((key.upper(), value.strip()) for key, value in self.identifiers),
        )
        object.__setattr__(self, "valid_from", start)
        object.__setattr__(self, "valid_until", end)

    def to_dict(self) -> dict[str, Any]:
        return {
            "instrument_id": self.instrument_id,
            "canonical_name": self.canonical_name,
            "asset_class": self.asset_class.value,
            "base_currency": self.base_currency,
            "identifiers": {key: value for key, value in self.identifiers},
            "valid_from": None if self.valid_from is None else _timestamp(self.valid_from),
            "valid_until": None if self.valid_until is None else _timestamp(self.valid_until),
        }


@dataclass(frozen=True, slots=True)
class InstrumentListingIdentity:
    """Venue-specific identity of a canonical instrument."""

    listing_id: str
    instrument_id: str
    venue_id: str
    symbol: str
    quote_currency: str
    quote_unit: str = "STANDARD"
    timezone: str = "UTC"
    mic: str | None = None
    status: str = "ACTIVE"

    def __post_init__(self) -> None:
        for name in ("listing_id", "instrument_id", "venue_id", "symbol"):
            if not str(getattr(self, name)).strip():
                raise InvariantViolation(f"{name} is required for a listing")
        object.__setattr__(self, "quote_currency", _currency(self.quote_currency))
        object.__setattr__(self, "symbol", self.symbol.strip())
        if self.mic is not None:
            mic = self.mic.strip().upper()
            if len(mic) != 4 or not mic.isascii() or not mic.isalnum():
                raise InvariantViolation("Listing MIC must be four ASCII alphanumeric characters")
            object.__setattr__(self, "mic", mic)

    def to_dict(self) -> dict[str, Any]:
        return {
            "listing_id": self.listing_id,
            "instrument_id": self.instrument_id,
            "venue_id": self.venue_id,
            "symbol": self.symbol,
            "quote_currency": self.quote_currency,
            "quote_unit": self.quote_unit,
            "timezone": self.timezone,
            "mic": self.mic,
            "status": self.status,
        }


@dataclass(frozen=True, slots=True)
class ProviderInstrumentMapping:
    """Versioned provider mapping; a ticker alone is never canonical identity."""

    mapping_id: str
    provider_id: str
    instrument_id: str
    listing_id: str | None
    provider_symbol: str
    exchange: str | None
    asset_class: AssetClass
    status: MappingStatus
    valid_from: datetime | None
    valid_until: datetime | None
    verified_at: datetime | None
    source_reference: str | None = None
    provider_currency: str | None = None
    provider_timezone: str | None = None
    version: int = 1
    issues: tuple[MarketDataIssue, ...] = ()

    def __post_init__(self) -> None:
        for name in ("mapping_id", "provider_id", "instrument_id", "provider_symbol"):
            if not str(getattr(self, name)).strip():
                raise InvariantViolation(f"{name} is required for a provider mapping")
        object.__setattr__(self, "asset_class", AssetClass(self.asset_class))
        object.__setattr__(self, "status", MappingStatus(self.status))
        if self.version < 1:
            raise InvariantViolation("Mapping version must be positive")
        start = None if self.valid_from is None else ensure_aware_utc(self.valid_from)
        end = None if self.valid_until is None else ensure_aware_utc(self.valid_until)
        verified = None if self.verified_at is None else ensure_aware_utc(self.verified_at)
        if start is not None and end is not None and end <= start:
            raise InvariantViolation("Mapping validity interval must be positive")
        if self.provider_currency is not None:
            object.__setattr__(self, "provider_currency", _currency(self.provider_currency))
        object.__setattr__(self, "valid_from", start)
        object.__setattr__(self, "valid_until", end)
        object.__setattr__(self, "verified_at", verified)
        object.__setattr__(self, "provider_symbol", self.provider_symbol.strip())
        object.__setattr__(self, "issues", tuple(self.issues))

    @property
    def usable(self) -> bool:
        return self.status is MappingStatus.VERIFIED and not self.issues

    def is_valid_at(self, moment: datetime) -> bool:
        instant = ensure_aware_utc(moment)
        if self.valid_from is not None and instant < self.valid_from:
            return False
        return self.valid_until is None or instant < self.valid_until

    def to_dict(self) -> dict[str, Any]:
        return {
            "mapping_id": self.mapping_id,
            "provider_id": self.provider_id,
            "instrument_id": self.instrument_id,
            "listing_id": self.listing_id,
            "provider_symbol": self.provider_symbol,
            "exchange": self.exchange,
            "asset_class": self.asset_class.value,
            "status": self.status.value,
            "valid_from": None if self.valid_from is None else _timestamp(self.valid_from),
            "valid_until": None if self.valid_until is None else _timestamp(self.valid_until),
            "verified_at": None if self.verified_at is None else _timestamp(self.verified_at),
            "source_reference": self.source_reference,
            "provider_currency": self.provider_currency,
            "provider_timezone": self.provider_timezone,
            "version": self.version,
            "issues": [issue.to_dict() for issue in self.issues],
        }


@dataclass(frozen=True, slots=True)
class MarketDataProvider:
    """Provider registration and declared capability boundary."""

    provider_id: str
    display_name: str
    mode: ProviderMode
    endpoint: str | None
    asset_classes: tuple[AssetClass, ...]
    supported_granularities: tuple[Granularity, ...]
    supports_history: bool
    supports_quotes: bool
    supports_fx: bool
    requires_credentials: bool
    live_verified: bool = False
    terms_verified: bool = False
    offline_verified: bool = False
    network_required: bool = False
    notes: str = ""

    def __post_init__(self) -> None:
        if not self.provider_id.strip() or not self.display_name.strip():
            raise InvariantViolation("Provider identity is required")
        if self.live_verified and not self.terms_verified:
            raise InvariantViolation("Live verification requires verified terms")
        object.__setattr__(self, "mode", ProviderMode(self.mode))
        object.__setattr__(
            self, "asset_classes", tuple(AssetClass(item) for item in self.asset_classes)
        )
        object.__setattr__(
            self,
            "supported_granularities",
            tuple(Granularity(item) for item in self.supported_granularities),
        )

    @property
    def capability_status(self) -> str:
        if self.mode is ProviderMode.OFFLINE:
            return "IMPLEMENTED_OFFLINE_VERIFIED"
        if self.live_verified:
            return "LIVE_VERIFIED"
        return "LIVE_NOT_VERIFIED"

    @property
    def implementation_status(self) -> str:
        return "IMPLEMENTED_OFFLINE_VERIFIED" if self.offline_verified else "NOT_IMPLEMENTED"

    @property
    def live_status(self) -> str:
        return "LIVE_VERIFIED" if self.live_verified else "LIVE_NOT_VERIFIED"

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider_id": self.provider_id,
            "display_name": self.display_name,
            "mode": self.mode.value,
            "endpoint": self.endpoint,
            "asset_classes": [item.value for item in self.asset_classes],
            "supported_granularities": [item.value for item in self.supported_granularities],
            "supports_history": self.supports_history,
            "supports_quotes": self.supports_quotes,
            "supports_fx": self.supports_fx,
            "requires_credentials": self.requires_credentials,
            "live_verified": self.live_verified,
            "terms_verified": self.terms_verified,
            "offline_verified": self.offline_verified,
            "network_required": self.network_required,
            "capability_status": self.capability_status,
            "implementation_status": self.implementation_status,
            "live_status": self.live_status,
            "notes": self.notes,
        }


@dataclass(frozen=True, slots=True)
class MarketDataRequest:
    """Provider-neutral request with explicit temporal and quality intent."""

    request_id: str
    instrument_id: str | None = None
    listing_id: str | None = None
    provider_id: str | None = None
    observation_types: tuple[ObservationType, ...] = (ObservationType.CLOSE,)
    granularity: Granularity = Granularity.ONE_DAY
    start_at: datetime | None = None
    end_at: datetime | None = None
    valuation_as_of: datetime | None = None
    knowledge_cutoff: datetime | None = None
    knowledge_mode: KnowledgeMode = KnowledgeMode.AS_KNOWN
    scope: EligibilityScope = EligibilityScope.RESEARCH
    allow_stale: bool = False
    max_age_seconds: int | None = None
    provider_symbol: str | None = None

    def __post_init__(self) -> None:
        if not self.request_id.strip():
            raise InvariantViolation("Market data request id is required")
        object.__setattr__(
            self,
            "observation_types",
            tuple(ObservationType(item) for item in self.observation_types),
        )
        object.__setattr__(self, "granularity", Granularity(self.granularity))
        object.__setattr__(self, "knowledge_mode", KnowledgeMode(self.knowledge_mode))
        object.__setattr__(self, "scope", EligibilityScope(self.scope))
        if self.instrument_id is None and self.listing_id is None:
            raise InvariantViolation("A request requires an instrument or listing identity")
        start = None if self.start_at is None else ensure_aware_utc(self.start_at)
        end = None if self.end_at is None else ensure_aware_utc(self.end_at)
        as_of = None if self.valuation_as_of is None else ensure_aware_utc(self.valuation_as_of)
        cutoff = None if self.knowledge_cutoff is None else ensure_aware_utc(self.knowledge_cutoff)
        if start is not None and end is not None and end < start:
            raise InvariantViolation("Request end_at cannot precede start_at")
        if self.max_age_seconds is not None and self.max_age_seconds < 0:
            raise InvariantViolation("Request max_age_seconds cannot be negative")
        if self.provider_symbol is not None:
            symbol = self.provider_symbol.strip()
            if not symbol:
                raise InvariantViolation("provider_symbol cannot be empty")
            object.__setattr__(self, "provider_symbol", symbol)
        object.__setattr__(self, "start_at", start)
        object.__setattr__(self, "end_at", end)
        object.__setattr__(self, "valuation_as_of", as_of)
        object.__setattr__(self, "knowledge_cutoff", cutoff)
        object.__setattr__(self, "observation_types", tuple(self.observation_types))

    def to_dict(self) -> dict[str, Any]:
        return {
            "request_id": self.request_id,
            "instrument_id": self.instrument_id,
            "listing_id": self.listing_id,
            "provider_id": self.provider_id,
            "observation_types": [item.value for item in self.observation_types],
            "granularity": self.granularity.value,
            "start_at": None if self.start_at is None else _timestamp(self.start_at),
            "end_at": None if self.end_at is None else _timestamp(self.end_at),
            "valuation_as_of": None
            if self.valuation_as_of is None
            else _timestamp(self.valuation_as_of),
            "knowledge_cutoff": None
            if self.knowledge_cutoff is None
            else _timestamp(self.knowledge_cutoff),
            "knowledge_mode": self.knowledge_mode.value,
            "scope": self.scope.value,
            "allow_stale": self.allow_stale,
            "max_age_seconds": self.max_age_seconds,
            "provider_symbol": self.provider_symbol,
        }


@dataclass(frozen=True, slots=True)
class MarketSession:
    """One exchange or continuous-market session."""

    session_id: str
    venue_id: str
    open_at: datetime
    close_at: datetime
    timezone: str
    state: SessionState = SessionState.OPEN
    is_short: bool = False
    breaks: tuple[tuple[datetime, datetime], ...] = ()
    source: str = "synthetic.calendar"

    def __post_init__(self) -> None:
        object.__setattr__(self, "state", SessionState(self.state))
        opened = ensure_aware_utc(self.open_at)
        closed = ensure_aware_utc(self.close_at)
        if closed <= opened:
            raise InvariantViolation("Market session close must follow open")
        normalized_breaks: list[tuple[datetime, datetime]] = []
        for start, end in self.breaks:
            left = ensure_aware_utc(start)
            right = ensure_aware_utc(end)
            if left < opened or right > closed or right <= left:
                raise InvariantViolation("Market session break is outside session")
            normalized_breaks.append((left, right))
        object.__setattr__(self, "open_at", opened)
        object.__setattr__(self, "close_at", closed)
        object.__setattr__(self, "breaks", tuple(normalized_breaks))

    def contains(self, moment: datetime) -> bool:
        instant = ensure_aware_utc(moment)
        if not self.open_at <= instant < self.close_at:
            return False
        return not any(start <= instant < end for start, end in self.breaks)

    def state_at(self, moment: datetime) -> SessionState:
        instant = ensure_aware_utc(moment)
        if instant < self.open_at:
            return SessionState.PRE_MARKET
        if instant >= self.close_at:
            return SessionState.POST_MARKET
        for start, end in self.breaks:
            if start <= instant < end:
                return SessionState.BREAK
        return self.state

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "venue_id": self.venue_id,
            "open_at": _timestamp(self.open_at),
            "close_at": _timestamp(self.close_at),
            "timezone": self.timezone,
            "state": self.state.value,
            "is_short": self.is_short,
            "breaks": [[_timestamp(left), _timestamp(right)] for left, right in self.breaks],
            "source": self.source,
        }


@dataclass(frozen=True, slots=True)
class TradingCalendar:
    """Immutable collection of sessions used for deterministic freshness."""

    calendar_id: str
    venue_id: str
    timezone: str
    sessions: tuple[MarketSession, ...] = ()
    continuous: bool = False
    source: str = "synthetic.calendar"

    def session_at(self, moment: datetime) -> MarketSession | None:
        instant = ensure_aware_utc(moment)
        return next((session for session in self.sessions if session.contains(instant)), None)

    def state_at(self, moment: datetime) -> SessionState:
        session = self.session_at(moment)
        if session is not None:
            return session.state_at(moment)
        if self.continuous:
            return SessionState.CONTINUOUS
        return SessionState.CLOSED

    def to_dict(self) -> dict[str, Any]:
        return {
            "calendar_id": self.calendar_id,
            "venue_id": self.venue_id,
            "timezone": self.timezone,
            "continuous": self.continuous,
            "source": self.source,
            "sessions": [session.to_dict() for session in self.sessions],
        }


@dataclass(frozen=True, slots=True)
class MarketObservation:
    """A canonical scalar observation with an immutable evidence chain."""

    observation_id: str
    instrument_id: str
    listing_id: str | None
    provider_id: str
    observation_type: ObservationType
    market_event_at: datetime
    available_at: datetime | None
    received_at: datetime
    ingested_at: datetime
    value: Decimal | None
    currency: str | None
    quote_unit: str | None
    provenance: MarketDataProvenance
    quality: MarketDataQuality = field(default_factory=MarketDataQuality.valid)
    adjustment: AdjustmentBasis = AdjustmentBasis.NOT_APPLICABLE
    knowledge_mode: KnowledgeMode = KnowledgeMode.AS_KNOWN
    session_id: str | None = None
    revision: int = 1
    system_available_at: datetime | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "observation_type", ObservationType(self.observation_type))
        object.__setattr__(self, "adjustment", AdjustmentBasis(self.adjustment))
        object.__setattr__(self, "knowledge_mode", KnowledgeMode(self.knowledge_mode))
        if (
            not self.observation_id.strip()
            or not self.instrument_id.strip()
            or not self.provider_id.strip()
        ):
            raise InvariantViolation("Observation identity is incomplete")
        event = ensure_aware_utc(self.market_event_at)
        available = None if self.available_at is None else ensure_aware_utc(self.available_at)
        received = ensure_aware_utc(self.received_at)
        ingested = ensure_aware_utc(self.ingested_at)
        system_available = (
            received
            if self.system_available_at is None
            else ensure_aware_utc(self.system_available_at)
        )
        if system_available < received:
            raise InvariantViolation("Observation system_available_at cannot precede received_at")
        if available is not None and available < event:
            raise InvariantViolation("Observation available_at cannot precede market_event_at")
        if received < event or (available is not None and received < available):
            raise InvariantViolation("Observation received_at is temporally inconsistent")
        if ingested < received:
            raise InvariantViolation("Observation ingested_at cannot precede received_at")
        if self.provenance.provider_id != self.provider_id:
            raise InvariantViolation("Observation provider and provenance provider must match")
        if (
            self.provenance.observed_at != event
            or self.provenance.available_at != available
            or self.provenance.system_available_at != system_available
        ):
            raise InvariantViolation("Observation and provenance timestamps must match")
        value = (
            None
            if self.value is None
            else ensure_decimal(self.value, field_name="observation_value")
        )
        if value is not None and value <= 0:
            raise InvariantViolation("Scalar market observations must be strictly positive")
        if self.currency is not None:
            object.__setattr__(self, "currency", _currency(self.currency))
        if self.revision < 1:
            raise InvariantViolation("Observation revision must be positive")
        object.__setattr__(self, "market_event_at", event)
        object.__setattr__(self, "available_at", available)
        object.__setattr__(self, "received_at", received)
        object.__setattr__(self, "ingested_at", ingested)
        object.__setattr__(self, "system_available_at", system_available)
        object.__setattr__(self, "value", value)

    @property
    def kind(self) -> str:
        return self.__class__.__name__

    @property
    def content_hash(self) -> str:
        payload = self.to_dict()
        payload.pop("revision", None)
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()

    def was_available_at(self, cutoff: datetime) -> bool | None:
        return self.provenance.was_available_at(cutoff)

    def is_eligible_for(self, scope: EligibilityScope) -> bool:
        return self.quality.eligible_for(scope)

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "observation_id": self.observation_id,
            "instrument_id": self.instrument_id,
            "listing_id": self.listing_id,
            "provider_id": self.provider_id,
            "observation_type": self.observation_type.value,
            "market_event_at": _timestamp(self.market_event_at),
            "available_at": None if self.available_at is None else _timestamp(self.available_at),
            "system_available_at": (
                None if self.system_available_at is None else _timestamp(self.system_available_at)
            ),
            "received_at": _timestamp(self.received_at),
            "ingested_at": _timestamp(self.ingested_at),
            "value": None if self.value is None else str(self.value),
            "currency": self.currency,
            "quote_unit": self.quote_unit,
            "provenance": self.provenance.to_dict(),
            "quality": self.quality.to_dict(),
            "adjustment": self.adjustment.value,
            "knowledge_mode": self.knowledge_mode.value,
            "session_id": self.session_id,
            "revision": self.revision,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> MarketObservation:
        kind = str(payload.get("kind", "MarketObservation"))
        target: type[MarketObservation] = {
            "PriceObservation": PriceObservation,
            "QuoteObservation": QuoteObservation,
            "TradeObservation": TradeObservation,
            "OHLCVBar": OHLCVBar,
            "FXRateObservation": FXRateObservation,
        }.get(kind, MarketObservation)
        provenance_payload = payload["provenance"]
        quality_payload = payload.get("quality", {})
        issues = tuple(_issue_from_dict(item) for item in quality_payload.get("issues", []))
        quality = MarketDataQuality(
            validation=ValidationStatus(quality_payload.get("validation", "VALID")),
            freshness=FreshnessStatus(quality_payload.get("freshness", "UNKNOWN")),
            display_eligible=bool(quality_payload.get("display_eligible", False)),
            research_eligible=bool(quality_payload.get("research_eligible", False)),
            valuation_eligible=bool(quality_payload.get("valuation_eligible", False)),
            execution_eligible=bool(quality_payload.get("execution_eligible", False)),
            session_state=SessionState(quality_payload.get("session_state", "UNKNOWN")),
            issues=issues,
            quality_score=(
                None
                if quality_payload.get("quality_score") is None
                else Decimal(str(quality_payload["quality_score"]))
            ),
        )
        provenance = MarketDataProvenance(
            provider_id=str(provenance_payload["provider_id"]),
            source=str(provenance_payload["source"]),
            source_reference=provenance_payload.get("source_reference"),
            observed_at=_parse_timestamp(str(provenance_payload["observed_at"])),
            available_at=_optional_timestamp(provenance_payload.get("available_at")),
            received_at=_parse_timestamp(str(provenance_payload["received_at"])),
            ingested_at=_parse_timestamp(str(provenance_payload["ingested_at"])),
            raw_payload_hash=provenance_payload.get("raw_payload_hash"),
            provider_revision=provenance_payload.get("provider_revision"),
            provider_published_at=_optional_timestamp(
                provenance_payload.get("provider_published_at")
            ),
            system_available_at=_optional_timestamp(provenance_payload.get("system_available_at")),
        )
        common: dict[str, Any] = {
            "observation_id": str(payload["observation_id"]),
            "instrument_id": str(payload["instrument_id"]),
            "listing_id": payload.get("listing_id"),
            "provider_id": str(payload["provider_id"]),
            "observation_type": ObservationType(payload["observation_type"]),
            "market_event_at": _parse_timestamp(str(payload["market_event_at"])),
            "available_at": _optional_timestamp(payload.get("available_at")),
            "received_at": _parse_timestamp(str(payload["received_at"])),
            "system_available_at": _optional_timestamp(payload.get("system_available_at")),
            "ingested_at": _parse_timestamp(str(payload["ingested_at"])),
            "value": None if payload.get("value") is None else Decimal(str(payload["value"])),
            "currency": payload.get("currency"),
            "quote_unit": payload.get("quote_unit"),
            "provenance": provenance,
            "quality": quality,
            "adjustment": AdjustmentBasis(payload.get("adjustment", "NOT_APPLICABLE")),
            "knowledge_mode": KnowledgeMode(payload.get("knowledge_mode", "AS_KNOWN")),
            "session_id": payload.get("session_id"),
            "revision": int(payload.get("revision", 1)),
        }
        for field_name in (
            "bid",
            "ask",
            "trade_quantity",
            "open",
            "high",
            "low",
            "close",
            "volume",
            "base_currency",
            "quote_currency",
            "rate",
        ):
            if field_name in payload:
                raw = payload[field_name]
                common[field_name] = (
                    None
                    if raw is None
                    else (
                        Decimal(str(raw))
                        if field_name not in {"base_currency", "quote_currency"}
                        else str(raw)
                    )
                )
        if target is OHLCVBar:
            common["granularity"] = Granularity(payload.get("granularity", "1_DAY"))
            common["is_complete"] = bool(payload.get("is_complete", True))
        return target(**common)


@dataclass(frozen=True, slots=True)
class PriceObservation(MarketObservation):
    """Scalar price observation; the base model carries its value."""


@dataclass(frozen=True, slots=True)
class QuoteObservation(MarketObservation):
    """Bid/ask observation with explicit spread semantics."""

    bid: Decimal | None = None
    ask: Decimal | None = None

    def __post_init__(self) -> None:
        super().__post_init__()
        bid = None if self.bid is None else ensure_decimal(self.bid, field_name="bid")
        ask = None if self.ask is None else ensure_decimal(self.ask, field_name="ask")
        if bid is None and ask is None:
            raise InvariantViolation("A quote requires bid, ask or both")
        if bid is not None and bid <= 0 or ask is not None and ask <= 0:
            raise InvariantViolation("Bid and ask must be positive")
        if bid is not None and ask is not None and bid > ask:
            raise InvariantViolation("Bid cannot exceed ask")
        object.__setattr__(self, "bid", bid)
        object.__setattr__(self, "ask", ask)

    @property
    def mid(self) -> Decimal | None:
        if self.bid is None or self.ask is None:
            return None
        return (self.bid + self.ask) / Decimal("2")

    def to_dict(self) -> dict[str, Any]:
        payload = super().to_dict()
        payload.update(
            {
                "bid": None if self.bid is None else str(self.bid),
                "ask": None if self.ask is None else str(self.ask),
                "mid": None if self.mid is None else str(self.mid),
            }
        )
        return payload


@dataclass(frozen=True, slots=True)
class TradeObservation(MarketObservation):
    """Last-trade observation with optional traded quantity."""

    trade_quantity: Decimal | None = None

    def __post_init__(self) -> None:
        super().__post_init__()
        quantity = (
            None
            if self.trade_quantity is None
            else ensure_decimal(self.trade_quantity, field_name="trade_quantity")
        )
        if quantity is not None and quantity < 0:
            raise InvariantViolation("Trade quantity cannot be negative")
        object.__setattr__(self, "trade_quantity", quantity)

    def to_dict(self) -> dict[str, Any]:
        payload = super().to_dict()
        payload["trade_quantity"] = (
            None if self.trade_quantity is None else str(self.trade_quantity)
        )
        return payload


@dataclass(frozen=True, slots=True)
class OHLCVBar(MarketObservation):
    """Completed or in-progress OHLCV bar with strict bounds."""

    open: Decimal | None = None
    high: Decimal | None = None
    low: Decimal | None = None
    close: Decimal | None = None
    volume: Decimal | None = None
    granularity: Granularity = Granularity.ONE_DAY
    is_complete: bool = True

    def __post_init__(self) -> None:
        super().__post_init__()
        values: dict[str, Decimal | None] = {}
        for name in ("open", "high", "low", "close", "volume"):
            raw = getattr(self, name)
            value = None if raw is None else ensure_decimal(raw, field_name=name)
            if name != "volume" and value is not None and value <= 0:
                raise InvariantViolation(f"{name} must be strictly positive")
            if name == "volume" and value is not None and value < 0:
                raise InvariantViolation("volume cannot be negative")
            values[name] = value
        prices = [value for name, value in values.items() if name != "volume" and value is not None]
        if prices and (max(prices) != values["high"] or min(prices) != values["low"]):
            raise InvariantViolation("OHLC bounds are inconsistent")
        if self.observation_type is not ObservationType.OHLCV_BAR:
            raise InvariantViolation("OHLCVBar must use observation_type OHLCV_BAR")
        if not self.is_complete and self.quality.valuation_eligible:
            raise InvariantViolation("An incomplete bar cannot be valuation eligible")
        for name, value in values.items():
            object.__setattr__(self, name, value)

    def to_dict(self) -> dict[str, Any]:
        payload = super().to_dict()
        payload.update(
            {
                name: None if getattr(self, name) is None else str(getattr(self, name))
                for name in ("open", "high", "low", "close", "volume")
            }
        )
        payload.update({"granularity": self.granularity.value, "is_complete": self.is_complete})
        return payload


@dataclass(frozen=True, slots=True)
class FXRateObservation(MarketObservation):
    """Direct FX pair observation; no stablecoin parity is implied."""

    base_currency: str | None = None
    quote_currency: str | None = None
    rate: Decimal | None = None

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.base_currency is None or self.quote_currency is None or self.rate is None:
            raise InvariantViolation("FX observations require base, quote and rate")
        base = _currency(self.base_currency)
        quote = _currency(self.quote_currency)
        rate = ensure_decimal(self.rate, field_name="fx_rate")
        if base == quote or rate <= 0:
            raise InvariantViolation("FX pair must have distinct currencies and a positive rate")
        if self.observation_type is not ObservationType.FX_REFERENCE:
            raise InvariantViolation("FXRateObservation must use observation_type FX_REFERENCE")
        object.__setattr__(self, "base_currency", base)
        object.__setattr__(self, "quote_currency", quote)
        object.__setattr__(self, "rate", rate)

    @property
    def pair(self) -> str:
        return f"{self.base_currency}/{self.quote_currency}"

    def to_dict(self) -> dict[str, Any]:
        payload = super().to_dict()
        payload.update(
            {
                "base_currency": self.base_currency,
                "quote_currency": self.quote_currency,
                "rate": str(self.rate),
            }
        )
        return payload


@dataclass(frozen=True, slots=True)
class MarketDataSelection:
    """Result of a deterministic, cutoff-aware selection."""

    status: str
    observation: MarketObservation | None
    issues: tuple[MarketDataIssue, ...] = ()
    selected_at: datetime | None = None
    request_id: str | None = None
    mode: KnowledgeMode = KnowledgeMode.AS_KNOWN

    def __post_init__(self) -> None:
        if self.status not in {"SELECTED", "MISSING", "REJECTED", "STALE", "AMBIGUOUS"}:
            raise InvariantViolation("Unsupported market selection status")
        if self.status == "SELECTED" and self.observation is None:
            raise InvariantViolation("SELECTED requires an observation")
        if self.selected_at is not None:
            object.__setattr__(self, "selected_at", ensure_aware_utc(self.selected_at))
        object.__setattr__(self, "issues", tuple(self.issues))

    @property
    def eligible(self) -> bool:
        return self.status == "SELECTED" and self.observation is not None

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "observation": None if self.observation is None else self.observation.to_dict(),
            "issues": [issue.to_dict() for issue in self.issues],
            "selected_at": None if self.selected_at is None else _timestamp(self.selected_at),
            "request_id": self.request_id,
            "mode": self.mode.value,
        }


@dataclass(frozen=True, slots=True)
class ProviderHealth:
    """Bounded health state, not a promise of live availability."""

    provider_id: str
    status: str
    checked_at: datetime
    mode: ProviderMode
    message: str
    last_success_at: datetime | None = None
    error_code: MarketDataErrorCode | None = None

    def __post_init__(self) -> None:
        if self.status not in {"READY", "DISABLED", "NOT_VERIFIED", "ERROR", "OFFLINE"}:
            raise InvariantViolation("Unsupported provider health status")
        object.__setattr__(self, "checked_at", ensure_aware_utc(self.checked_at))
        if self.last_success_at is not None:
            object.__setattr__(self, "last_success_at", ensure_aware_utc(self.last_success_at))

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider_id": self.provider_id,
            "status": self.status,
            "checked_at": _timestamp(self.checked_at),
            "mode": self.mode.value,
            "message": self.message,
            "last_success_at": None
            if self.last_success_at is None
            else _timestamp(self.last_success_at),
            "error_code": None if self.error_code is None else self.error_code.value,
        }


@dataclass(frozen=True, slots=True)
class RefreshPlan:
    """Deterministic plan produced without performing network I/O."""

    plan_id: str
    created_at: datetime
    request_ids: tuple[str, ...]
    missing_windows: tuple[tuple[str, str, str], ...]
    provider_ids: tuple[str, ...]
    network_required: bool
    mode: ProviderMode

    def __post_init__(self) -> None:
        object.__setattr__(self, "created_at", ensure_aware_utc(self.created_at))
        object.__setattr__(self, "request_ids", tuple(self.request_ids))
        object.__setattr__(self, "missing_windows", tuple(self.missing_windows))
        object.__setattr__(self, "provider_ids", tuple(self.provider_ids))

    def to_dict(self) -> dict[str, Any]:
        return {
            "plan_id": self.plan_id,
            "created_at": _timestamp(self.created_at),
            "request_ids": list(self.request_ids),
            "missing_windows": [list(item) for item in self.missing_windows],
            "provider_ids": list(self.provider_ids),
            "network_required": self.network_required,
            "mode": self.mode.value,
        }


def _currency(value: str) -> str:
    normalized = value.strip().upper()
    if len(normalized) != 3 or not normalized.isascii() or not normalized.isalpha():
        raise InvariantViolation("Currency must be a three-letter ASCII code")
    return normalized


def _timestamp(value: datetime) -> str:
    return ensure_aware_utc(value).isoformat().replace("+00:00", "Z")


def _parse_timestamp(value: str) -> datetime:
    normalized = value.replace("Z", "+00:00")
    return ensure_aware_utc(datetime.fromisoformat(normalized))


def _optional_timestamp(value: object) -> datetime | None:
    return None if value is None else _parse_timestamp(str(value))


def _issue_from_dict(payload: dict[str, Any]) -> MarketDataIssue:
    raw_code = str(payload.get("code", "REVIEW_REQUIRED"))
    try:
        code: MarketIssueCode | MarketDataErrorCode = MarketIssueCode(raw_code)
    except ValueError:
        code = MarketDataErrorCode(raw_code)
    details = tuple(
        (str(key), str(value)) for key, value in dict(payload.get("details", {})).items()
    )
    return MarketDataIssue(
        code=code,
        message=str(payload.get("message", raw_code)),
        severity=str(payload.get("severity", "ERROR")),
        reference=payload.get("reference"),
        affects_display=bool(payload.get("affects_display", True)),
        affects_research=bool(payload.get("affects_research", True)),
        affects_valuation=bool(payload.get("affects_valuation", True)),
        affects_execution=bool(payload.get("affects_execution", True)),
        details=details,
    )


# Friendly aliases used by service and integration code.
MarketBar = OHLCVBar
Quote = QuoteObservation
FXObservation = FXRateObservation
