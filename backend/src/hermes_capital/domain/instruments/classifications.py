"""Stable classifications used by the financial domain."""

from __future__ import annotations

from enum import StrEnum


class InstrumentType(StrEnum):
    EQUITY = "EQUITY"
    ETF = "ETF"
    CRYPTO_ASSET = "CRYPTO_ASSET"
    REIT = "REIT"
    ETC = "ETC"
    ETN = "ETN"
    OTHER_LISTED_PRODUCT = "OTHER_LISTED_PRODUCT"


class ExposureClass(StrEnum):
    EQUITIES = "EQUITIES"
    BONDS = "BONDS"
    REAL_ESTATE = "REAL_ESTATE"
    COMMODITIES = "COMMODITIES"
    PRECIOUS_METALS = "PRECIOUS_METALS"
    CRYPTO = "CRYPTO"
    MONEY_MARKET = "MONEY_MARKET"
    MULTI_ASSET = "MULTI_ASSET"
    OTHER = "OTHER"
    UNKNOWN = "UNKNOWN"


class InstrumentStatus(StrEnum):
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    DELISTED = "DELISTED"
    MATURED = "MATURED"
    UNKNOWN = "UNKNOWN"


class ListingStatus(StrEnum):
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    DELISTED = "DELISTED"
    UNKNOWN = "UNKNOWN"


class DistributionPolicy(StrEnum):
    ACCUMULATING = "ACCUMULATING"
    DISTRIBUTING = "DISTRIBUTING"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    UNKNOWN = "UNKNOWN"


class ReplicationMethod(StrEnum):
    PHYSICAL = "PHYSICAL"
    SYNTHETIC = "SYNTHETIC"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    UNKNOWN = "UNKNOWN"


class HedgingStatus(StrEnum):
    HEDGED = "HEDGED"
    UNHEDGED = "UNHEDGED"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    UNKNOWN = "UNKNOWN"


class PriceType(StrEnum):
    OPEN = "OPEN"
    HIGH = "HIGH"
    LOW = "LOW"
    CLOSE = "CLOSE"
    LAST = "LAST"
    BID = "BID"
    ASK = "ASK"
    MID = "MID"
    REFERENCE = "REFERENCE"
    INDICATIVE = "INDICATIVE"


class AdjustmentLevel(StrEnum):
    RAW = "RAW"
    SPLIT_ADJUSTED = "SPLIT_ADJUSTED"
    TOTAL_RETURN_ADJUSTED = "TOTAL_RETURN_ADJUSTED"
    UNKNOWN = "UNKNOWN"
