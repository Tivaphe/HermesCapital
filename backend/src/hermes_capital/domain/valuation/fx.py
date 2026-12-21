"""Valuation-specific FX observation with explicit orientation and quality."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any

from hermes_capital.domain.common.exceptions import InvariantViolation
from hermes_capital.domain.common.precision import decimal_divide, decimal_multiply, ensure_decimal
from hermes_capital.domain.common.provenance import DataQuality, Provenance
from hermes_capital.domain.common.time import ensure_aware_utc
from hermes_capital.domain.valuation.enums import DataCategory


@dataclass(frozen=True, slots=True)
class FxObservation:
    """One synthetic admissible rate: one base currency equals rate quote units."""

    base_currency: str
    quote_currency: str
    rate: Decimal
    observed_at: datetime
    available_at: datetime | None
    source: str
    provenance: Provenance | None = None
    quality: DataQuality = DataQuality.UNKNOWN
    reference: str | None = None

    def __post_init__(self) -> None:
        base = self.base_currency.strip().upper()
        quote = self.quote_currency.strip().upper()
        rate = ensure_decimal(self.rate, field_name="fx_rate")
        observed = ensure_aware_utc(self.observed_at)
        available = None if self.available_at is None else ensure_aware_utc(self.available_at)
        if len(base) != 3 or len(quote) != 3 or base == quote:
            raise InvariantViolation("FX currencies must be distinct three-letter codes")
        if rate <= 0 or not self.source.strip():
            raise InvariantViolation("FX rate and source are required")
        if available is not None and available < observed:
            raise InvariantViolation("FX availability cannot precede observation")
        if self.provenance is not None:
            if self.provenance.observed_at != observed or self.provenance.available_at != available:
                raise InvariantViolation("FX provenance timestamps must match the observation")
            if self.provenance.source != self.source:
                raise InvariantViolation("FX provenance source must match source")
        object.__setattr__(self, "base_currency", base)
        object.__setattr__(self, "quote_currency", quote)
        object.__setattr__(self, "rate", rate)
        object.__setattr__(self, "observed_at", observed)
        object.__setattr__(self, "available_at", available)
        object.__setattr__(self, "source", self.source.strip())

    @property
    def pair(self) -> str:
        return f"{self.base_currency}/{self.quote_currency}"

    @property
    def category(self) -> DataCategory:
        return DataCategory.FX

    def was_available_at(self, moment: datetime) -> bool | None:
        if self.provenance is not None:
            return self.provenance.was_available_at(moment)
        if self.available_at is None:
            return None
        return self.available_at <= ensure_aware_utc(moment)

    def is_admissible_at(self, moment: datetime) -> bool | None:
        if self.provenance is not None:
            return self.provenance.is_admissible_at(moment)
        return self.was_available_at(moment)

    def convert_amount(self, amount: Decimal, currency: str) -> Decimal:
        """Convert an amount in either side of the pair without hidden parity."""

        value = ensure_decimal(amount, field_name="fx_amount")
        normalized = currency.strip().upper()
        if normalized == self.base_currency:
            return decimal_multiply(value, self.rate)
        if normalized == self.quote_currency:
            return decimal_divide(value, self.rate)
        raise InvariantViolation(f"Currency {normalized} is outside FX pair {self.pair}")

    def inverse(self) -> FxObservation:
        return FxObservation(
            base_currency=self.quote_currency,
            quote_currency=self.base_currency,
            rate=decimal_divide(Decimal("1"), self.rate),
            observed_at=self.observed_at,
            available_at=self.available_at,
            source=self.source,
            provenance=self.provenance,
            quality=self.quality,
            reference=self.reference,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "base_currency": self.base_currency,
            "quote_currency": self.quote_currency,
            "pair": self.pair,
            "rate": str(self.rate),
            "observed_at": self.observed_at.isoformat().replace("+00:00", "Z"),
            "available_at": None
            if self.available_at is None
            else self.available_at.isoformat().replace("+00:00", "Z"),
            "source": self.source,
            "quality": self.quality.value,
            "reference": self.reference,
            "provenance": None if self.provenance is None else self.provenance.to_dict(),
        }
