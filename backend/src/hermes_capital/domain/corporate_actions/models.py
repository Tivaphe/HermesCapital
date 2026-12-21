"""Pure M07 corporate-action and investment-income value objects.

# ruff: noqa: E501

M07 models rights and operations on securities.  It deliberately does not
contain SQLAlchemy, broker, valuation or provider code.  All financial values
are exact ``Decimal`` amounts and every temporal boundary is explicit.
"""

# ruff: noqa: E501

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_DOWN, Decimal
from enum import StrEnum
from typing import Any

from hermes_capital.domain.common.exceptions import InvariantViolation
from hermes_capital.domain.common.precision import (
    decimal_divide,
    decimal_multiply,
    decimal_subtract,
    ensure_decimal,
)
from hermes_capital.domain.common.time import ensure_aware_utc
from hermes_capital.domain.money import Money


class CorporateActionType(StrEnum):
    """Corporate-action families understood by the M07 boundary."""

    DIVIDEND = "DIVIDEND"
    DISTRIBUTION = "DISTRIBUTION"
    SPLIT = "SPLIT"
    REVERSE_SPLIT = "REVERSE_SPLIT"
    MERGER = "MERGER"
    SPINOFF = "SPINOFF"
    RIGHTS_OFFER = "RIGHTS_OFFER"
    LIQUIDATION = "LIQUIDATION"
    DELISTING = "DELISTING"
    CRYPTO_FORK = "CRYPTO_FORK"
    CRYPTO_MIGRATION = "CRYPTO_MIGRATION"
    OTHER = "OTHER"


class CorporateActionStatus(StrEnum):
    """Immutable-revision lifecycle status."""

    ANNOUNCED = "ANNOUNCED"
    REVISED = "REVISED"
    CANCELLED = "CANCELLED"
    PROCESSED = "PROCESSED"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    BLOCKED = "BLOCKED"


class SupportLevel(StrEnum):
    """Operational support promised by M07."""

    AUTOMATIC_VERIFIED = "AUTOMATIC_VERIFIED"
    CONTROLLED = "CONTROLLED"
    DETECTION_REVIEW = "DETECTION_REVIEW"


class IncomeKind(StrEnum):
    """Economic classification for an income distribution."""

    ORDINARY = "ORDINARY"
    EXTRAORDINARY = "EXTRAORDINARY"
    ETF_DISTRIBUTION = "ETF_DISTRIBUTION"
    FUND_DISTRIBUTION = "FUND_DISTRIBUTION"


class WithholdingMode(StrEnum):
    """How withholding is evidenced; no fiscal rule is inferred."""

    NONE_DECLARED = "NONE_DECLARED"
    PER_UNIT_AMOUNT = "PER_UNIT_AMOUNT"
    RATE = "RATE"
    UNKNOWN = "UNKNOWN"


class FractionPolicy(StrEnum):
    """Treatment of a non-integral post-split quantity."""

    NOT_APPLICABLE = "NOT_APPLICABLE"
    SECURITY_FRACTION = "SECURITY_FRACTION"
    CASH_IN_LIEU = "CASH_IN_LIEU"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"


class ProcessingStatus(StrEnum):
    """One append-only M07 processing attempt result."""

    COMPLETE = "COMPLETE"
    NO_RIGHTS = "NO_RIGHTS"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    BLOCKED = "BLOCKED"
    FAILED = "FAILED"


class EntitlementStatus(StrEnum):
    """Lifecycle of one historical right."""

    ACCRUED = "ACCRUED"
    PARTIALLY_PAID = "PARTIALLY_PAID"
    PAID = "PAID"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    VOID = "VOID"


@dataclass(frozen=True, slots=True)
class ActionProvenance:
    """Source and availability evidence for one action revision."""

    source: str
    source_reference: str
    observed_at: datetime
    published_at: datetime | None = None
    provider_revision: str | None = None
    payload_hash: str | None = None

    def __post_init__(self) -> None:
        if not self.source.strip() or not self.source_reference.strip():
            raise InvariantViolation(
                "Corporate-action provenance source and reference are required"
            )
        observed = ensure_aware_utc(self.observed_at)
        published = None if self.published_at is None else ensure_aware_utc(self.published_at)
        if published is not None and published < observed:
            raise InvariantViolation("Published action data cannot precede its observation")
        if self.payload_hash is not None and not self.payload_hash.strip():
            raise InvariantViolation("An action payload hash cannot be blank")
        object.__setattr__(self, "observed_at", observed)
        object.__setattr__(self, "published_at", published)

    def to_dict(self) -> dict[str, str | None]:
        return {
            "source": self.source,
            "source_reference": self.source_reference,
            "observed_at": _timestamp(self.observed_at),
            "published_at": None if self.published_at is None else _timestamp(self.published_at),
            "provider_revision": self.provider_revision,
            "payload_hash": self.payload_hash,
        }


@dataclass(frozen=True, slots=True)
class FxEvidence:
    """An explicit, temporally qualified FX fact for a M07 amount."""

    base_currency: str
    quote_currency: str
    rate: Decimal
    observed_at: datetime
    available_at: datetime
    source: str
    reference: str

    def __post_init__(self) -> None:
        base = _currency(self.base_currency)
        quote = _currency(self.quote_currency)
        rate = ensure_decimal(self.rate, field_name="fx_rate")
        if base == quote:
            raise InvariantViolation("FX currencies must differ")
        if rate <= 0:
            raise InvariantViolation("FX rate must be strictly positive")
        observed = ensure_aware_utc(self.observed_at)
        available = ensure_aware_utc(self.available_at)
        if available < observed:
            raise InvariantViolation("FX availability cannot precede its observation")
        if not self.source.strip() or not self.reference.strip():
            raise InvariantViolation("FX source and reference are required")
        object.__setattr__(self, "base_currency", base)
        object.__setattr__(self, "quote_currency", quote)
        object.__setattr__(self, "rate", rate)
        object.__setattr__(self, "observed_at", observed)
        object.__setattr__(self, "available_at", available)

    @property
    def pair(self) -> str:
        return f"{self.base_currency}/{self.quote_currency}"

    def convert(self, amount: Money, target_currency: str) -> Money:
        """Convert an amount only when its currency is in the documented pair."""

        target = _currency(target_currency)
        if amount.currency == self.base_currency and target == self.quote_currency:
            return Money(decimal_multiply(amount.amount, self.rate), target)
        if amount.currency == self.quote_currency and target == self.base_currency:
            if self.rate == 0:  # defensive; construction already rejects zero
                raise InvariantViolation("FX rate cannot be zero")
            return Money(decimal_divide(amount.amount, self.rate), target)
        raise InvariantViolation(
            "FX amount and target do not match the documented pair",
            details={
                "amount_currency": amount.currency,
                "target_currency": target,
                "pair": self.pair,
            },
        )

    def to_dict(self) -> dict[str, str]:
        return {
            "base_currency": self.base_currency,
            "quote_currency": self.quote_currency,
            "rate": str(self.rate),
            "observed_at": _timestamp(self.observed_at),
            "available_at": _timestamp(self.available_at),
            "source": self.source,
            "reference": self.reference,
        }


@dataclass(frozen=True, slots=True)
class CorporateAction:
    """One immutable announcement/revision of a corporate action."""

    action_id: str
    revision: int
    instrument_id: str
    listing_id: str | None
    instrument_class: str
    action_type: CorporateActionType
    announcement_at: datetime
    known_at: datetime
    system_available_at: datetime
    recorded_at: datetime
    provenance: ActionProvenance
    status: CorporateActionStatus = CorporateActionStatus.ANNOUNCED
    ex_date: datetime | None = None
    record_date: datetime | None = None
    payment_date: datetime | None = None
    effective_at: datetime | None = None
    processed_at: datetime | None = None
    income_kind: IncomeKind | None = None
    gross_amount_per_unit: Money | None = None
    withholding_mode: WithholdingMode = WithholdingMode.UNKNOWN
    withholding_amount_per_unit: Money | None = None
    withholding_rate: Decimal | None = None
    fraction_policy: FractionPolicy = FractionPolicy.NOT_APPLICABLE
    cash_in_lieu_price: Money | None = None
    ratio_numerator: Decimal | None = None
    ratio_denominator: Decimal | None = None
    new_instrument_id: str | None = None
    new_listing_id: str | None = None

    def __post_init__(self) -> None:
        if not self.action_id.strip() or not self.instrument_id.strip():
            raise InvariantViolation("Corporate-action identity is incomplete")
        if self.revision < 1:
            raise InvariantViolation("Corporate-action revision must be positive")
        if not self.instrument_class.strip():
            raise InvariantViolation("Corporate-action instrument class is required")
        action_type = CorporateActionType(self.action_type)
        status = CorporateActionStatus(self.status)
        withholding_mode = WithholdingMode(self.withholding_mode)
        fraction_policy = FractionPolicy(self.fraction_policy)
        announcement = ensure_aware_utc(self.announcement_at)
        known = ensure_aware_utc(self.known_at)
        available = ensure_aware_utc(self.system_available_at)
        recorded = ensure_aware_utc(self.recorded_at)
        if known < announcement:
            raise InvariantViolation("known_at cannot precede announcement_at")
        if available < known:
            raise InvariantViolation("system_available_at cannot precede known_at")
        if recorded < available:
            raise InvariantViolation("recorded_at cannot precede system_available_at")
        ex_date = _optional_time(self.ex_date)
        record_date = _optional_time(self.record_date)
        payment_date = _optional_time(self.payment_date)
        effective = _optional_time(self.effective_at)
        processed = _optional_time(self.processed_at)
        if ex_date is not None and record_date is not None and record_date < ex_date:
            raise InvariantViolation("record_date cannot precede ex_date")
        if record_date is not None and payment_date is not None and payment_date < record_date:
            raise InvariantViolation("payment_date cannot precede record_date")
        if processed is not None and processed < recorded:
            raise InvariantViolation("processed_at cannot precede recorded_at")
        gross = self.gross_amount_per_unit
        if action_type in {CorporateActionType.DIVIDEND, CorporateActionType.DISTRIBUTION}:
            if gross is None or gross.amount <= 0:
                raise InvariantViolation("Income actions need a positive gross amount per unit")
            if self.income_kind is None:
                raise InvariantViolation("Income actions need an income kind")
            if withholding_mode is WithholdingMode.PER_UNIT_AMOUNT:
                if self.withholding_amount_per_unit is None:
                    raise InvariantViolation("Per-unit withholding amount is required")
                _same_currency(gross, self.withholding_amount_per_unit)
                if self.withholding_amount_per_unit.amount < 0:
                    raise InvariantViolation("Withholding amount cannot be negative")
                if self.withholding_amount_per_unit.amount > gross.amount:
                    raise InvariantViolation("Withholding cannot exceed gross distribution")
                if self.withholding_rate is not None:
                    raise InvariantViolation("Withholding amount and rate are mutually exclusive")
            elif withholding_mode is WithholdingMode.RATE:
                if self.withholding_rate is None:
                    raise InvariantViolation("Withholding rate is required")
                rate = ensure_decimal(self.withholding_rate, field_name="withholding_rate")
                if rate < 0 or rate > 1:
                    raise InvariantViolation("Withholding rate must be between zero and one")
                if self.withholding_amount_per_unit is not None:
                    raise InvariantViolation("Withholding amount and rate are mutually exclusive")
            elif withholding_mode in {WithholdingMode.NONE_DECLARED, WithholdingMode.UNKNOWN} and (
                self.withholding_rate is not None or self.withholding_amount_per_unit is not None
            ):
                raise InvariantViolation("Withholding details conflict with the selected mode")
        elif (
            gross is not None
            or self.income_kind is not None
            or self.withholding_mode is not WithholdingMode.UNKNOWN
            or self.withholding_amount_per_unit is not None
            or self.withholding_rate is not None
        ):
            raise InvariantViolation("Non-income actions cannot carry distribution tax fields")
        if action_type in {CorporateActionType.SPLIT, CorporateActionType.REVERSE_SPLIT}:
            numerator = _positive_decimal(self.ratio_numerator, "ratio_numerator")
            denominator = _positive_decimal(self.ratio_denominator, "ratio_denominator")
            if numerator is None or denominator is None:
                raise InvariantViolation("Split actions need positive numerator and denominator")
            if fraction_policy is FractionPolicy.NOT_APPLICABLE:
                # The ratio may still happen to produce a fraction; processing will review it.
                pass
            if (
                fraction_policy is FractionPolicy.CASH_IN_LIEU
                and self.cash_in_lieu_price is not None
                and self.cash_in_lieu_price.amount <= 0
            ):
                raise InvariantViolation("Cash-in-lieu price must be positive")
        elif (
            self.ratio_numerator is not None
            or self.ratio_denominator is not None
            or fraction_policy is not FractionPolicy.NOT_APPLICABLE
            or self.cash_in_lieu_price is not None
        ):
            raise InvariantViolation("Non-split actions cannot carry split fields")
        object.__setattr__(self, "action_type", action_type)
        object.__setattr__(self, "status", status)
        object.__setattr__(self, "withholding_mode", withholding_mode)
        object.__setattr__(self, "fraction_policy", fraction_policy)
        object.__setattr__(self, "announcement_at", announcement)
        object.__setattr__(self, "known_at", known)
        object.__setattr__(self, "system_available_at", available)
        object.__setattr__(self, "recorded_at", recorded)
        object.__setattr__(self, "ex_date", ex_date)
        object.__setattr__(self, "record_date", record_date)
        object.__setattr__(self, "payment_date", payment_date)
        object.__setattr__(self, "effective_at", effective)
        object.__setattr__(self, "processed_at", processed)
        if self.withholding_rate is not None:
            object.__setattr__(
                self,
                "withholding_rate",
                ensure_decimal(self.withholding_rate, field_name="withholding_rate"),
            )
        if self.ratio_numerator is not None:
            object.__setattr__(
                self,
                "ratio_numerator",
                ensure_decimal(self.ratio_numerator, field_name="ratio_numerator"),
            )
        if self.ratio_denominator is not None:
            object.__setattr__(
                self,
                "ratio_denominator",
                ensure_decimal(self.ratio_denominator, field_name="ratio_denominator"),
            )

    @property
    def is_income(self) -> bool:
        return self.action_type in {CorporateActionType.DIVIDEND, CorporateActionType.DISTRIBUTION}

    @property
    def is_split(self) -> bool:
        return self.action_type in {CorporateActionType.SPLIT, CorporateActionType.REVERSE_SPLIT}

    @property
    def is_complex(self) -> bool:
        return not self.is_income and not self.is_split

    @property
    def support_level(self) -> SupportLevel:
        if self.instrument_class.strip().upper().startswith("CRYPTO") or self.is_complex:
            return SupportLevel.DETECTION_REVIEW
        if self.is_income:
            if self.withholding_mode is WithholdingMode.UNKNOWN:
                return SupportLevel.DETECTION_REVIEW
            if (
                self.gross_amount_per_unit is not None
                and self.gross_amount_per_unit.currency != "EUR"
            ):
                return SupportLevel.CONTROLLED
            return SupportLevel.AUTOMATIC_VERIFIED
        if self.is_split:
            if self.fraction_policy in {
                FractionPolicy.CASH_IN_LIEU,
                FractionPolicy.REVIEW_REQUIRED,
            }:
                return SupportLevel.CONTROLLED
            return SupportLevel.AUTOMATIC_VERIFIED
        return SupportLevel.DETECTION_REVIEW

    @property
    def rights_date(self) -> datetime | None:
        return self.record_date or self.ex_date or self.effective_at

    @property
    def split_ratio(self) -> Decimal:
        if not self.is_split or self.ratio_numerator is None or self.ratio_denominator is None:
            raise InvariantViolation("Action is not a fully specified split")
        return decimal_divide(self.ratio_numerator, self.ratio_denominator)

    def withholding_per_unit(self) -> Money:
        if not self.is_income or self.gross_amount_per_unit is None:
            raise InvariantViolation("Withholding is available only for income actions")
        if self.withholding_mode is WithholdingMode.NONE_DECLARED:
            return Money.zero(self.gross_amount_per_unit.currency)
        if self.withholding_mode is WithholdingMode.PER_UNIT_AMOUNT:
            assert self.withholding_amount_per_unit is not None
            return self.withholding_amount_per_unit
        if self.withholding_mode is WithholdingMode.RATE:
            assert self.withholding_rate is not None
            return Money(
                decimal_multiply(self.gross_amount_per_unit.amount, self.withholding_rate),
                self.gross_amount_per_unit.currency,
            )
        raise InvariantViolation("Withholding cannot be computed when it is unknown")

    def income_totals(self, quantity: Decimal) -> tuple[Money, Money, Money]:
        """Return gross, withholding and net rights without quantization."""

        if not self.is_income or self.gross_amount_per_unit is None:
            raise InvariantViolation("Action is not an income distribution")
        q = ensure_decimal(quantity, field_name="entitlement_quantity")
        if q < 0:
            raise InvariantViolation("Entitlement quantity cannot be negative")
        gross = Money(
            decimal_multiply(self.gross_amount_per_unit.amount, q),
            self.gross_amount_per_unit.currency,
        )
        withholding_unit = self.withholding_per_unit()
        withholding = Money(decimal_multiply(withholding_unit.amount, q), gross.currency)
        return (
            gross,
            withholding,
            Money(decimal_subtract(gross.amount, withholding.amount), gross.currency),
        )

    def split_quantities(self, quantity: Decimal) -> tuple[Decimal, Decimal]:
        """Return exact post-split quantity and any fraction eligible for CIL."""

        if not self.is_split:
            raise InvariantViolation("Action is not a split")
        q = ensure_decimal(quantity, field_name="split_quantity")
        result = decimal_multiply(q, self.split_ratio)
        whole = result.to_integral_value(rounding=ROUND_DOWN)
        return whole, decimal_subtract(result, whole)

    def to_dict(self) -> dict[str, Any]:
        return {
            "action_id": self.action_id,
            "revision": self.revision,
            "instrument_id": self.instrument_id,
            "listing_id": self.listing_id,
            "instrument_class": self.instrument_class,
            "action_type": self.action_type.value,
            "status": self.status.value,
            "support_level": self.support_level.value,
            "announcement_at": _timestamp(self.announcement_at),
            "ex_date": _optional_timestamp(self.ex_date),
            "record_date": _optional_timestamp(self.record_date),
            "payment_date": _optional_timestamp(self.payment_date),
            "effective_at": _optional_timestamp(self.effective_at),
            "known_at": _timestamp(self.known_at),
            "system_available_at": _timestamp(self.system_available_at),
            "processed_at": _optional_timestamp(self.processed_at),
            "recorded_at": _timestamp(self.recorded_at),
            "income_kind": None if self.income_kind is None else self.income_kind.value,
            "gross_amount_per_unit": (
                None if self.gross_amount_per_unit is None else self.gross_amount_per_unit.to_dict()
            ),
            "withholding_mode": self.withholding_mode.value,
            "withholding_amount_per_unit": (
                None
                if self.withholding_amount_per_unit is None
                else self.withholding_amount_per_unit.to_dict()
            ),
            "withholding_rate": None
            if self.withholding_rate is None
            else str(self.withholding_rate),
            "fraction_policy": self.fraction_policy.value,
            "cash_in_lieu_price": None
            if self.cash_in_lieu_price is None
            else self.cash_in_lieu_price.to_dict(),
            "ratio_numerator": None if self.ratio_numerator is None else str(self.ratio_numerator),
            "ratio_denominator": None
            if self.ratio_denominator is None
            else str(self.ratio_denominator),
            "new_instrument_id": self.new_instrument_id,
            "new_listing_id": self.new_listing_id,
            "provenance": self.provenance.to_dict(),
        }


def _currency(value: str) -> str:
    result = value.strip().upper()
    if len(result) != 3 or not result.isascii() or not result.isalpha():
        raise InvariantViolation("Currency must be a three-letter alphabetic code")
    return result


def _same_currency(left: Money, right: Money) -> None:
    if left.currency != right.currency:
        raise InvariantViolation("Corporate-action amounts must use the same currency")


def _optional_time(value: datetime | None) -> datetime | None:
    return None if value is None else ensure_aware_utc(value)


def _positive_decimal(value: Decimal | None, field_name: str) -> Decimal | None:
    if value is None:
        return None
    result = ensure_decimal(value, field_name=field_name)
    if result <= 0:
        raise InvariantViolation(f"{field_name} must be strictly positive")
    return result


def _timestamp(value: datetime) -> str:
    return ensure_aware_utc(value).isoformat().replace("+00:00", "Z")


def _optional_timestamp(value: datetime | None) -> str | None:
    return None if value is None else _timestamp(value)
