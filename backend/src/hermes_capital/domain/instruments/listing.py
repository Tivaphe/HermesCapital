"""Instrument listings and quote units."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from hermes_capital.domain.common.exceptions import InvariantViolation
from hermes_capital.domain.common.identifiers import InstrumentId, ListingId, VenueId
from hermes_capital.domain.common.precision import decimal_divide, decimal_multiply, ensure_decimal
from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.instruments.classifications import ListingStatus
from hermes_capital.domain.money import Money


@dataclass(frozen=True, slots=True)
class QuoteUnit:
    """A quoted unit and its multiplier into the settlement currency."""

    code: str
    currency: str
    multiplier_to_currency: Decimal = Decimal("1")

    def __post_init__(self) -> None:
        code = self.code.strip()
        currency = self.currency.strip().upper()
        multiplier = ensure_decimal(self.multiplier_to_currency, field_name="quote_multiplier")
        if not code:
            raise InvariantViolation("Quote-unit code is required")
        if len(currency) != 3 or not currency.isascii() or not currency.isalpha():
            raise InvariantViolation("Quote-unit currency must be a three-letter code")
        if multiplier <= 0:
            raise InvariantViolation("Quote-unit multiplier must be strictly positive")
        object.__setattr__(self, "code", code)
        object.__setattr__(self, "currency", currency)
        object.__setattr__(self, "multiplier_to_currency", multiplier)

    @classmethod
    def standard(cls, currency: str) -> QuoteUnit:
        return cls(currency.strip().upper(), currency.strip().upper(), Decimal("1"))

    @classmethod
    def minor_unit(cls, code: str, currency: str, divisor: Decimal | str | int) -> QuoteUnit:
        divisor_value = ensure_decimal(divisor, field_name="minor_unit_divisor")
        if divisor_value <= 0:
            raise InvariantViolation("Minor-unit divisor must be strictly positive")
        return cls(code, currency, decimal_divide(Decimal("1"), divisor_value))

    def normalize(self, quoted_amount: Decimal | str | int) -> Money:
        value = ensure_decimal(quoted_amount, field_name="quoted_amount")
        return Money(decimal_multiply(value, self.multiplier_to_currency), self.currency)

    def to_dict(self) -> dict[str, str]:
        return {
            "code": self.code,
            "currency": self.currency,
            "multiplier_to_currency": str(self.multiplier_to_currency),
        }


@dataclass(frozen=True, slots=True)
class InstrumentListing:
    """A venue-specific tradable representation of one instrument."""

    listing_id: ListingId
    instrument_id: InstrumentId
    venue_id: VenueId
    local_symbol: str
    quote_unit: QuoteUnit
    timezone: str
    mic: str | None = None
    tick_size: Decimal | None = None
    quantity_step: Decimal | None = None
    minimum_quantity: Quantity | None = None
    fractional_allowed: bool = False
    status: ListingStatus = ListingStatus.ACTIVE

    def __post_init__(self) -> None:
        if not self.local_symbol.strip():
            raise InvariantViolation("Local listing symbol is required")
        if not self.timezone.strip():
            raise InvariantViolation("Listing timezone is required")
        for name, value in (("tick_size", self.tick_size), ("quantity_step", self.quantity_step)):
            if value is not None and ensure_decimal(value, field_name=name) <= 0:
                raise InvariantViolation(f"{name} must be strictly positive")
        if self.minimum_quantity is not None and self.minimum_quantity.value <= 0:
            raise InvariantViolation("Minimum quantity must be strictly positive")
        if (
            not self.fractional_allowed
            and self.quantity_step is not None
            and self.quantity_step != self.quantity_step.to_integral_value()
        ):
            raise InvariantViolation("Non-fractional listings require an integer quantity step")
        if self.mic is not None:
            mic = self.mic.strip().upper()
            if len(mic) != 4 or not mic.isascii() or not mic.isalnum():
                raise InvariantViolation(
                    "Listing MIC must contain four ASCII alphanumeric characters"
                )
            object.__setattr__(self, "mic", mic)
        object.__setattr__(self, "local_symbol", self.local_symbol.strip())
        if self.tick_size is not None:
            object.__setattr__(
                self, "tick_size", ensure_decimal(self.tick_size, field_name="tick_size")
            )
        if self.quantity_step is not None:
            object.__setattr__(
                self,
                "quantity_step",
                ensure_decimal(self.quantity_step, field_name="quantity_step"),
            )

    def validate_quantity(self, quantity: Quantity) -> None:
        quantity.validate_constraints(
            minimum=self.minimum_quantity,
            step=self.quantity_step,
            allow_fractional=self.fractional_allowed,
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "listing_id": str(self.listing_id),
            "instrument_id": str(self.instrument_id),
            "venue_id": str(self.venue_id),
            "local_symbol": self.local_symbol,
            "quote_unit": self.quote_unit.to_dict(),
            "timezone": self.timezone,
            "mic": self.mic,
            "tick_size": None if self.tick_size is None else str(self.tick_size),
            "quantity_step": None if self.quantity_step is None else str(self.quantity_step),
            "minimum_quantity": (
                None if self.minimum_quantity is None else str(self.minimum_quantity.value)
            ),
            "fractional_allowed": self.fractional_allowed,
            "status": self.status.value,
        }
