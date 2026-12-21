"""Pure order, market-observation and lifecycle primitives for M04.

The module contains no persistence, broker, accounting or network code. It
represents intentions and evidence; application services decide whether a
transition is admissible and persist the result.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from hermes_capital.domain.common.precision import ensure_decimal
from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.common.time import ensure_aware_utc
from hermes_capital.domain.money import Money


class OrderSide(StrEnum):
    BUY = "BUY"
    SELL = "SELL"


class OrderType(StrEnum):
    MARKET = "MARKET"
    LIMIT = "LIMIT"


class TimeInForce(StrEnum):
    DAY = "DAY"
    GOOD_TILL_CANCELLED = "GTC"
    GOOD_TILL_DATE = "GTD"


class OrderStatus(StrEnum):
    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    VALIDATING = "VALIDATING"
    ACCEPTED = "ACCEPTED"
    PENDING_MARKET = "PENDING_MARKET"
    PENDING_DATA = "PENDING_DATA"
    OPEN = "OPEN"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"
    REJECTED = "REJECTED"


class MarketState(StrEnum):
    PRE_MARKET = "PRE_MARKET"
    OPEN = "OPEN"
    HALTED = "HALTED"
    CLOSED = "CLOSED"
    POST_MARKET = "POST_MARKET"
    UNKNOWN = "UNKNOWN"
    CONTINUOUS = "CONTINUOUS"


class ExecutionMode(StrEnum):
    SYNTHETIC_QUOTE = "SYNTHETIC_QUOTE"
    SYNTHETIC_INTRADAY_BAR = "SYNTHETIC_INTRADAY_BAR"
    SYNTHETIC_DAILY_BAR = "SYNTHETIC_DAILY_BAR"


class BrokerReasonCode(StrEnum):
    INVALID_ORDER = "INVALID_ORDER"
    INVALID_QUANTITY = "INVALID_QUANTITY"
    INVALID_LIMIT_PRICE = "INVALID_LIMIT_PRICE"
    INVALID_EXPIRATION = "INVALID_EXPIRATION"
    UNKNOWN_LISTING = "UNKNOWN_LISTING"
    LISTING_INACTIVE = "LISTING_INACTIVE"
    INSTRUMENT_SUSPENDED = "INSTRUMENT_SUSPENDED"
    UNSUPPORTED_ORDER_TYPE = "UNSUPPORTED_ORDER_TYPE"
    UNSUPPORTED_SETTLEMENT = "UNSUPPORTED_SETTLEMENT"
    INSUFFICIENT_CASH = "INSUFFICIENT_CASH"
    INSUFFICIENT_QUANTITY = "INSUFFICIENT_QUANTITY"
    CURRENCY_UNAVAILABLE = "CURRENCY_UNAVAILABLE"
    RESERVATION_PRICE_MISSING = "RESERVATION_PRICE_MISSING"
    RESERVATION_LIMIT_EXCEEDED = "RESERVATION_LIMIT_EXCEEDED"
    MARKET_CLOSED = "MARKET_CLOSED"
    MARKET_HALTED = "MARKET_HALTED"
    MARKET_DATA_MISSING = "MARKET_DATA_MISSING"
    MARKET_DATA_STALE = "MARKET_DATA_STALE"
    MARKET_DATA_NOT_YET_AVAILABLE = "MARKET_DATA_NOT_YET_AVAILABLE"
    NO_EXECUTABLE_PRICE = "NO_EXECUTABLE_PRICE"
    NO_SUPPORTED_LIQUIDITY = "NO_SUPPORTED_LIQUIDITY"
    PRICE_LIMIT_NOT_MET = "PRICE_LIMIT_NOT_MET"
    DUPLICATE_INTENT = "DUPLICATE_INTENT"
    IDEMPOTENCY_CONFLICT = "IDEMPOTENCY_CONFLICT"
    ORDER_ALREADY_TERMINAL = "ORDER_ALREADY_TERMINAL"
    UNSUPPORTED_OPERATION = "UNSUPPORTED_OPERATION"
    ACCOUNTING_INTEGRITY_FAILURE = "ACCOUNTING_INTEGRITY_FAILURE"


@dataclass(frozen=True, slots=True)
class ListingRule:
    """Synthetic listing contract used by the offline broker."""

    listing_id: str
    instrument_id: str
    instrument_class: str
    settlement_currency: str
    quantity_step: Decimal = Decimal("1")
    minimum_quantity: Decimal = Decimal("0.00000001")
    tick_size: Decimal = Decimal("0.01")
    fractional_allowed: bool = True
    active: bool = True
    market_state: MarketState = MarketState.CONTINUOUS

    def __post_init__(self) -> None:
        if not self.listing_id.strip() or not self.instrument_id.strip():
            raise ValueError("Listing and instrument identifiers are required")
        for name in ("quantity_step", "minimum_quantity", "tick_size"):
            value = ensure_decimal(getattr(self, name), field_name=name)
            if value <= 0:
                raise ValueError(f"{name} must be strictly positive")
            object.__setattr__(self, name, value)
        currency = self.settlement_currency.strip().upper()
        if len(currency) != 3 or not currency.isalpha():
            raise ValueError("Settlement currency must be a three-letter code")
        object.__setattr__(self, "settlement_currency", currency)
        object.__setattr__(self, "instrument_class", self.instrument_class.strip().upper())

    def validate_quantity(self, quantity: Quantity) -> None:
        quantity.require_positive()
        if quantity.value < self.minimum_quantity:
            raise ValueError("Quantity is below the listing minimum")
        if not self.fractional_allowed and quantity.value != quantity.value.to_integral_value():
            raise ValueError("Fractional quantities are not supported by this listing")
        quotient = quantity.value / self.quantity_step
        if quotient != quotient.to_integral_value():
            raise ValueError("Quantity does not match the listing quantity step")


@dataclass(frozen=True, slots=True)
class OrderIntent:
    """A proposed investment action, never an authoritative execution."""

    intent_id: str
    experiment_id: str
    fund_id: str
    account_id: str
    instrument_id: str
    listing_id: str
    side: OrderSide
    order_type: OrderType
    quantity: Quantity
    settlement_currency: str
    time_in_force: TimeInForce = TimeInForce.DAY
    limit_price: Money | None = None
    expires_at: datetime | None = None
    decision_id: str = "synthetic-decision"
    session_id: str | None = None
    mandate_version_id: str = "synthetic-mandate-v1"
    purpose: str = "synthetic-paper-trading"
    hedge_reference: str | None = None
    decision_at: datetime | None = None
    requested_at: datetime | None = None
    reservation_price: Money | None = None
    idempotency_key: str = ""
    execution_mode: ExecutionMode = ExecutionMode.SYNTHETIC_QUOTE

    def __post_init__(self) -> None:
        for name in (
            "intent_id",
            "experiment_id",
            "fund_id",
            "account_id",
            "instrument_id",
            "listing_id",
            "decision_id",
            "mandate_version_id",
            "purpose",
        ):
            if not str(getattr(self, name)).strip():
                raise ValueError(f"{name} is required")
        self.quantity.require_positive()
        currency = self.settlement_currency.strip().upper()
        if len(currency) != 3 or not currency.isalpha():
            raise ValueError("Settlement currency must be a three-letter code")
        object.__setattr__(self, "settlement_currency", currency)
        if self.limit_price is not None and self.limit_price.amount <= 0:
            raise ValueError("Limit price must be strictly positive")
        if self.limit_price is not None and self.limit_price.currency != currency:
            raise ValueError("Limit price currency must match settlement currency")
        if self.reservation_price is not None:
            if self.reservation_price.amount <= 0:
                raise ValueError("Reservation price must be strictly positive")
            if self.reservation_price.currency != currency:
                raise ValueError("Reservation price currency must match settlement currency")
        if self.order_type is OrderType.LIMIT and self.limit_price is None:
            raise ValueError("Limit orders require a limit price")
        if self.order_type is OrderType.MARKET and self.limit_price is not None:
            raise ValueError("Market orders cannot carry a limit price")
        if not self.idempotency_key.strip():
            raise ValueError("idempotency_key is required")
        if self.time_in_force is TimeInForce.GOOD_TILL_DATE and self.expires_at is None:
            raise ValueError("GTD orders require an expiration timestamp")
        if self.time_in_force is not TimeInForce.GOOD_TILL_DATE and self.expires_at is not None:
            raise ValueError("Only GTD orders may carry an explicit expiration timestamp")
        if self.expires_at is not None:
            object.__setattr__(self, "expires_at", ensure_aware_utc(self.expires_at))
        if self.decision_at is not None:
            object.__setattr__(self, "decision_at", ensure_aware_utc(self.decision_at))
        if self.requested_at is not None:
            object.__setattr__(self, "requested_at", ensure_aware_utc(self.requested_at))
        if (
            self.decision_at is not None
            and self.requested_at is not None
            and self.decision_at > self.requested_at
        ):
            raise ValueError("decision_at must precede requested_at")
        if (
            self.expires_at is not None
            and self.requested_at is not None
            and self.expires_at <= self.requested_at
        ):
            raise ValueError("expires_at must be after requested_at")

    def normalized_payload(self) -> dict[str, Any]:
        return {
            "intent_id": self.intent_id,
            "experiment_id": self.experiment_id,
            "fund_id": self.fund_id,
            "account_id": self.account_id,
            "instrument_id": self.instrument_id,
            "listing_id": self.listing_id,
            "side": self.side.value,
            "order_type": self.order_type.value,
            "quantity": str(self.quantity.value),
            "settlement_currency": self.settlement_currency,
            "time_in_force": self.time_in_force.value,
            "limit_price": None if self.limit_price is None else self.limit_price.to_dict(),
            "expires_at": None if self.expires_at is None else self.expires_at.isoformat(),
            "decision_id": self.decision_id,
            "session_id": self.session_id,
            "mandate_version_id": self.mandate_version_id,
            "purpose": self.purpose,
            "hedge_reference": self.hedge_reference,
            "decision_at": None if self.decision_at is None else self.decision_at.isoformat(),
            "requested_at": None if self.requested_at is None else self.requested_at.isoformat(),
            "reservation_price": (
                None if self.reservation_price is None else self.reservation_price.to_dict()
            ),
            "execution_mode": self.execution_mode.value,
        }

    def to_dict(self) -> dict[str, Any]:
        payload = self.normalized_payload()
        payload["idempotency_key"] = self.idempotency_key
        return payload


@dataclass(frozen=True, slots=True)
class Order:
    """Immutable order snapshot used for pure lifecycle checks."""

    order_id: str
    intent: OrderIntent
    status: OrderStatus
    filled_quantity: Quantity
    remaining_quantity: Quantity
    created_at: datetime
    accepted_at: datetime | None = None
    closed_at: datetime | None = None
    rejection_code: BrokerReasonCode | None = None
    reservation_id: str | None = None

    def __post_init__(self) -> None:
        if self.filled_quantity.value + self.remaining_quantity.value != self.intent.quantity.value:
            raise ValueError("Order quantity conservation invariant failed")
        object.__setattr__(self, "created_at", ensure_aware_utc(self.created_at))
        if self.accepted_at is not None:
            object.__setattr__(self, "accepted_at", ensure_aware_utc(self.accepted_at))
        if self.closed_at is not None:
            object.__setattr__(self, "closed_at", ensure_aware_utc(self.closed_at))

    def transition(
        self,
        status: OrderStatus,
        *,
        at: datetime,
        filled_quantity: Quantity | None = None,
        reason: BrokerReasonCode | None = None,
    ) -> Order:
        """Apply only an explicitly allowed lifecycle transition."""

        allowed = {
            OrderStatus.DRAFT: {OrderStatus.SUBMITTED, OrderStatus.REJECTED},
            OrderStatus.SUBMITTED: {OrderStatus.VALIDATING, OrderStatus.REJECTED},
            OrderStatus.VALIDATING: {
                OrderStatus.ACCEPTED,
                OrderStatus.PENDING_DATA,
                OrderStatus.REJECTED,
            },
            OrderStatus.ACCEPTED: {
                OrderStatus.OPEN,
                OrderStatus.PENDING_MARKET,
                OrderStatus.PENDING_DATA,
            },
            OrderStatus.PENDING_MARKET: {
                OrderStatus.OPEN,
                OrderStatus.PENDING_DATA,
                OrderStatus.EXPIRED,
            },
            OrderStatus.PENDING_DATA: {
                OrderStatus.OPEN,
                OrderStatus.PENDING_MARKET,
                OrderStatus.EXPIRED,
            },
            OrderStatus.OPEN: {
                OrderStatus.PARTIALLY_FILLED,
                OrderStatus.FILLED,
                OrderStatus.CANCELLED,
                OrderStatus.EXPIRED,
            },
            OrderStatus.PARTIALLY_FILLED: {
                OrderStatus.PARTIALLY_FILLED,
                OrderStatus.FILLED,
                OrderStatus.CANCELLED,
                OrderStatus.EXPIRED,
            },
            OrderStatus.FILLED: set(),
            OrderStatus.CANCELLED: set(),
            OrderStatus.EXPIRED: set(),
            OrderStatus.REJECTED: set(),
        }
        if status not in allowed[self.status]:
            raise ValueError(f"Invalid order transition {self.status} -> {status}")
        filled = self.filled_quantity if filled_quantity is None else filled_quantity
        remaining = Quantity(self.intent.quantity.value - filled.value)
        closed = (
            at
            if status
            in {
                OrderStatus.FILLED,
                OrderStatus.CANCELLED,
                OrderStatus.EXPIRED,
                OrderStatus.REJECTED,
            }
            else self.closed_at
        )
        accepted = self.accepted_at or (at if status is OrderStatus.ACCEPTED else None)
        return replace(
            self,
            status=status,
            filled_quantity=filled,
            remaining_quantity=remaining,
            accepted_at=accepted,
            closed_at=closed,
            rejection_code=reason,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "order_id": self.order_id,
            "intent": self.intent.to_dict(),
            "status": self.status.value,
            "filled_quantity": str(self.filled_quantity.value),
            "remaining_quantity": str(self.remaining_quantity.value),
            "created_at": self.created_at.isoformat().replace("+00:00", "Z"),
            "accepted_at": None if self.accepted_at is None else self.accepted_at.isoformat(),
            "closed_at": None if self.closed_at is None else self.closed_at.isoformat(),
            "rejection_code": None if self.rejection_code is None else self.rejection_code.value,
            "reservation_id": self.reservation_id,
        }


@dataclass(frozen=True, slots=True)
class MarketSession:
    """One explicit synthetic market session expressed with UTC boundaries."""

    session_id: str
    opens_at: datetime
    closes_at: datetime
    timezone: str = "UTC"

    def __post_init__(self) -> None:
        if not self.session_id.strip():
            raise ValueError("Market session identity is required")
        opens_at = ensure_aware_utc(self.opens_at)
        closes_at = ensure_aware_utc(self.closes_at)
        if opens_at >= closes_at:
            raise ValueError("Market session must close after it opens")
        try:
            ZoneInfo(self.timezone)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"Unknown IANA timezone: {self.timezone}") from exc
        object.__setattr__(self, "opens_at", opens_at)
        object.__setattr__(self, "closes_at", closes_at)

    def contains_event(self, moment: datetime) -> bool:
        instant = ensure_aware_utc(moment)
        return self.opens_at <= instant < self.closes_at

    def is_open_at(self, moment: datetime) -> bool:
        return self.contains_event(moment)

    def to_dict(self) -> dict[str, str]:
        return {
            "session_id": self.session_id,
            "opens_at": self.opens_at.isoformat().replace("+00:00", "Z"),
            "closes_at": self.closes_at.isoformat().replace("+00:00", "Z"),
            "timezone": self.timezone,
        }


@dataclass(frozen=True, slots=True)
class MarketObservation:
    """Synthetic market evidence with explicit temporal admissibility."""

    observation_id: str
    instrument_id: str
    listing_id: str
    source: str
    market_event_at: datetime
    available_at: datetime
    recorded_at: datetime
    quote_currency: str
    market_state: MarketState = MarketState.OPEN
    bid: Decimal | None = None
    ask: Decimal | None = None
    last: Decimal | None = None
    open: Decimal | None = None
    high: Decimal | None = None
    low: Decimal | None = None
    close: Decimal | None = None
    liquidity: Quantity | None = None
    data_quality: str = "FRESH"
    execution_mode: ExecutionMode = ExecutionMode.SYNTHETIC_QUOTE
    session: MarketSession | None = None

    def __post_init__(self) -> None:
        event_at = ensure_aware_utc(self.market_event_at)
        available_at = ensure_aware_utc(self.available_at)
        recorded_at = ensure_aware_utc(self.recorded_at)
        if available_at < event_at:
            raise ValueError("Market data cannot be available before its market event")
        if not self.source.strip() or not self.observation_id.strip():
            raise ValueError("Observation identity and source are required")
        values = [self.bid, self.ask, self.last, self.open, self.high, self.low, self.close]
        if not any(value is not None for value in values):
            raise ValueError("An observation must provide at least one price")
        for value in values:
            if value is not None and ensure_decimal(value, field_name="market_price") <= 0:
                raise ValueError("Market prices must be strictly positive")
        if self.bid is not None and self.ask is not None and self.bid > self.ask:
            raise ValueError("Bid cannot exceed ask")
        if self.liquidity is not None:
            self.liquidity.require_positive()
        if self.session is not None and not self.session.contains_event(event_at):
            raise ValueError("Market event must belong to the supplied market session")
        object.__setattr__(self, "market_event_at", event_at)
        object.__setattr__(self, "available_at", available_at)
        object.__setattr__(self, "recorded_at", recorded_at)
        object.__setattr__(self, "quote_currency", self.quote_currency.strip().upper())
        for name in ("bid", "ask", "last", "open", "high", "low", "close"):
            value = getattr(self, name)
            if value is not None:
                object.__setattr__(self, name, ensure_decimal(value, field_name=name))

    def admissible_at(self, moment: datetime, earliest_event_at: datetime) -> bool:
        instant = ensure_aware_utc(moment)
        earliest = ensure_aware_utc(earliest_event_at)
        return (
            self.available_at <= instant
            and self.market_event_at >= earliest
            and self.market_event_at <= instant
            and self.recorded_at <= instant
            and self.market_state in {MarketState.OPEN, MarketState.CONTINUOUS}
            and self.data_quality not in {"STALE", "INVALID", "MISSING"}
            and (self.session is None or self.session.is_open_at(instant))
        )

    def spread(self) -> Decimal | None:
        """Return the exact observed ask-minus-bid spread when both sides exist."""

        if self.bid is None or self.ask is None:
            return None
        return self.ask - self.bid

    def to_dict(self) -> dict[str, Any]:
        return {
            "observation_id": self.observation_id,
            "instrument_id": self.instrument_id,
            "listing_id": self.listing_id,
            "source": self.source,
            "market_event_at": self.market_event_at.isoformat().replace("+00:00", "Z"),
            "available_at": self.available_at.isoformat().replace("+00:00", "Z"),
            "recorded_at": self.recorded_at.isoformat().replace("+00:00", "Z"),
            "quote_currency": self.quote_currency,
            "market_state": self.market_state.value,
            "bid": None if self.bid is None else str(self.bid),
            "ask": None if self.ask is None else str(self.ask),
            "last": None if self.last is None else str(self.last),
            "open": None if self.open is None else str(self.open),
            "high": None if self.high is None else str(self.high),
            "low": None if self.low is None else str(self.low),
            "close": None if self.close is None else str(self.close),
            "liquidity": None if self.liquidity is None else str(self.liquidity.value),
            "data_quality": self.data_quality,
            "execution_mode": self.execution_mode.value,
            "synthetic": True,
            "session": None if self.session is None else self.session.to_dict(),
        }
