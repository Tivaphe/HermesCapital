"""Explicit foreign-exchange rate value object."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from hermes_capital.domain.common.exceptions import InvariantViolation
from hermes_capital.domain.common.precision import decimal_divide, decimal_multiply, ensure_decimal
from hermes_capital.domain.common.provenance import Provenance
from hermes_capital.domain.common.time import ensure_aware_utc
from hermes_capital.domain.currencies.currency import Currency
from hermes_capital.domain.money import Money


class ExchangeRateNature(StrEnum):
    """Semantic nature of a rate; none is automatically executable."""

    REFERENCE = "REFERENCE"
    MID = "MID"
    BID = "BID"
    ASK = "ASK"
    SIMULATED_EXECUTION = "SIMULATED_EXECUTION"


@dataclass(frozen=True, slots=True)
class ExchangeRate:
    """A quote conventionally expressed as one base unit in quote units."""

    base_currency: Currency
    quote_currency: Currency
    rate: Decimal
    market_event_at: datetime
    market_data_available_at: datetime | None
    source: str
    nature: ExchangeRateNature = ExchangeRateNature.REFERENCE
    provenance: Provenance | None = None

    def __post_init__(self) -> None:
        rate = ensure_decimal(self.rate, field_name="exchange_rate")
        if rate <= 0:
            raise InvariantViolation("Exchange rate must be strictly positive")
        if self.base_currency.code == self.quote_currency.code:
            raise InvariantViolation("Base and quote currencies must differ")
        event_at = ensure_aware_utc(self.market_event_at)
        available_at = (
            None
            if self.market_data_available_at is None
            else ensure_aware_utc(self.market_data_available_at)
        )
        if available_at is not None and available_at < event_at:
            raise InvariantViolation("Market data cannot be available before its market event")
        if not self.source.strip():
            raise InvariantViolation("Exchange-rate source is required")
        object.__setattr__(self, "rate", rate)
        object.__setattr__(self, "market_event_at", event_at)
        object.__setattr__(self, "market_data_available_at", available_at)
        if self.provenance is not None and self.provenance.source != self.source:
            raise InvariantViolation("Exchange-rate provenance source must match source")

    @property
    def pair(self) -> str:
        return f"{self.base_currency.code}/{self.quote_currency.code}"

    def was_available_at(self, moment: datetime) -> bool | None:
        if self.provenance is not None:
            return self.provenance.was_available_at(moment)
        if self.market_data_available_at is None:
            return None
        return self.market_data_available_at <= ensure_aware_utc(moment)

    def convert(self, money: Money) -> Money:
        """Convert base to quote or quote to base, with no fees."""

        if money.currency == self.base_currency.code:
            return Money(decimal_multiply(money.amount, self.rate), self.quote_currency.code)
        if money.currency == self.quote_currency.code:
            return Money(decimal_divide(money.amount, self.rate), self.base_currency.code)
        raise InvariantViolation(
            "Money currency is not part of this exchange-rate pair",
            details={"currency": money.currency, "pair": self.pair},
        )

    def inverse(self) -> ExchangeRate:
        """Return the mathematically inverse quote without changing provenance."""

        return ExchangeRate(
            base_currency=self.quote_currency,
            quote_currency=self.base_currency,
            rate=decimal_divide(Decimal("1"), self.rate),
            market_event_at=self.market_event_at,
            market_data_available_at=self.market_data_available_at,
            source=self.source,
            nature=self.nature,
            provenance=self.provenance,
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "base_currency": self.base_currency.code,
            "quote_currency": self.quote_currency.code,
            "rate": str(self.rate),
            "market_event_at": self.market_event_at.isoformat().replace("+00:00", "Z"),
            "market_data_available_at": (
                None
                if self.market_data_available_at is None
                else self.market_data_available_at.isoformat().replace("+00:00", "Z")
            ),
            "source": self.source,
            "nature": self.nature.value,
            "provenance": None if self.provenance is None else self.provenance.to_dict(),
        }
