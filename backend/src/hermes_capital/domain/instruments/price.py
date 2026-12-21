"""Market price observations with provenance and quote-unit semantics."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from hermes_capital.domain.common.exceptions import InvariantViolation
from hermes_capital.domain.common.identifiers import ListingId
from hermes_capital.domain.common.precision import decimal_multiply, ensure_decimal
from hermes_capital.domain.common.provenance import Provenance
from hermes_capital.domain.common.time import ensure_aware_utc
from hermes_capital.domain.instruments.classifications import AdjustmentLevel, PriceType
from hermes_capital.domain.instruments.listing import QuoteUnit
from hermes_capital.domain.money import Money


@dataclass(frozen=True, slots=True)
class Price:
    """A positive observed price; it is not automatically executable."""

    listing_id: ListingId
    amount: Decimal
    quote_unit: QuoteUnit
    market_event_at: datetime
    market_data_available_at: datetime | None
    provenance: Provenance
    price_type: PriceType = PriceType.REFERENCE
    adjustment: AdjustmentLevel = AdjustmentLevel.RAW

    def __post_init__(self) -> None:
        amount = ensure_decimal(self.amount, field_name="price")
        if amount <= 0:
            raise InvariantViolation(
                "A price for an authorized instrument must be strictly positive"
            )
        event_at = ensure_aware_utc(self.market_event_at)
        available_at = (
            None
            if self.market_data_available_at is None
            else ensure_aware_utc(self.market_data_available_at)
        )
        if available_at is not None and available_at < event_at:
            raise InvariantViolation("Price data cannot be available before its market event")
        if self.provenance.observed_at != event_at:
            raise InvariantViolation("Price provenance observed_at must match market_event_at")
        if self.provenance.available_at != available_at:
            raise InvariantViolation(
                "Price provenance available_at must match market_data_available_at"
            )
        object.__setattr__(self, "amount", amount)
        object.__setattr__(self, "market_event_at", event_at)
        object.__setattr__(self, "market_data_available_at", available_at)

    @property
    def currency(self) -> str:
        return self.quote_unit.currency

    @property
    def normalized_money(self) -> Money:
        return Money(
            decimal_multiply(self.amount, self.quote_unit.multiplier_to_currency),
            self.quote_unit.currency,
        )

    def was_available_at(self, moment: datetime) -> bool | None:
        return self.provenance.was_available_at(moment)

    def is_admissible_at(self, moment: datetime) -> bool | None:
        return self.provenance.is_admissible_at(moment)

    def to_dict(self) -> dict[str, object]:
        return {
            "listing_id": str(self.listing_id),
            "amount": str(self.amount),
            "quote_unit": self.quote_unit.to_dict(),
            "currency": self.currency,
            "normalized_amount": str(self.normalized_money.amount),
            "market_event_at": self.market_event_at.isoformat().replace("+00:00", "Z"),
            "market_data_available_at": (
                None
                if self.market_data_available_at is None
                else self.market_data_available_at.isoformat().replace("+00:00", "Z")
            ),
            "price_type": self.price_type.value,
            "adjustment": self.adjustment.value,
            "provenance": self.provenance.to_dict(),
        }
