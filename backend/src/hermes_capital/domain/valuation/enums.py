"""Enums shared by the pure valuation domain."""

from __future__ import annotations

from enum import StrEnum


class KnowledgeMode(StrEnum):
    """Temporal information set used by a valuation."""

    AS_KNOWN = "AS_KNOWN"
    HISTORICAL_RECONSTRUCTION = "HISTORICAL_RECONSTRUCTION"


class AccountingRevisionKind(StrEnum):
    """How the coherent M03 boundary is selected."""

    LATEST = "LATEST"
    EXPLICIT = "EXPLICIT"


class DataCategory(StrEnum):
    """Categories with independent freshness and admissibility rules."""

    EQUITY = "EQUITY"
    ETF = "ETF"
    CRYPTO = "CRYPTO"
    FX = "FX"
    CASH = "CASH"
    ACCOUNTING = "ACCOUNTING"
    METADATA = "METADATA"


class QualityStatus(StrEnum):
    """Overall valuation quality."""

    COMPLETE = "COMPLETE"
    COMPLETE_WITH_WARNINGS = "COMPLETE_WITH_WARNINGS"
    PARTIAL = "PARTIAL"
    STALE = "STALE"
    UNAVAILABLE = "UNAVAILABLE"
    INVALID = "INVALID"


class CompletenessStatus(StrEnum):
    """Whether all mandatory components support a NAV."""

    COMPLETE = "COMPLETE"
    PARTIAL = "PARTIAL"
    UNKNOWN = "UNKNOWN"


class ValuationIssueCode(StrEnum):
    """Machine-readable reasons why a value is qualified or unavailable."""

    ACCOUNTING_INTEGRITY_FAILURE = "ACCOUNTING_INTEGRITY_FAILURE"
    ACCOUNTING_REVISION_INCOHERENT = "ACCOUNTING_REVISION_INCOHERENT"
    PRICE_MISSING = "PRICE_MISSING"
    PRICE_STALE = "PRICE_STALE"
    PRICE_FUTURE = "PRICE_FUTURE"
    PRICE_NOT_ADMISSIBLE = "PRICE_NOT_ADMISSIBLE"
    PRICE_INVALID = "PRICE_INVALID"
    QUOTE_UNIT_UNSUPPORTED = "QUOTE_UNIT_UNSUPPORTED"
    LISTING_MISMATCH = "LISTING_MISMATCH"
    FX_MISSING = "FX_MISSING"
    FX_STALE = "FX_STALE"
    FX_FUTURE = "FX_FUTURE"
    FX_NOT_ADMISSIBLE = "FX_NOT_ADMISSIBLE"
    FX_PATH_UNSUPPORTED = "FX_PATH_UNSUPPORTED"
    FX_DOUBLE_CONVERSION = "FX_DOUBLE_CONVERSION"
    METADATA_UNKNOWN = "METADATA_UNKNOWN"
    INSTRUMENT_UNSUPPORTED = "INSTRUMENT_UNSUPPORTED"
    POSITION_CLOSED = "POSITION_CLOSED"
    COST_MISSING = "COST_MISSING"
    LIQUIDATION_INCOMPLETE = "LIQUIDATION_INCOMPLETE"
    UNKNOWN_VALUE = "UNKNOWN_VALUE"
    TAX_NOT_CALCULATED = "TAX_NOT_CALCULATED"
    RECONCILIATION_MISMATCH = "RECONCILIATION_MISMATCH"


class SelectionStatus(StrEnum):
    """Price or FX selection result."""

    SELECTED = "SELECTED"
    MISSING = "MISSING"
    REJECTED = "REJECTED"
    STALE = "STALE"
