from datetime import UTC, datetime
from decimal import Decimal

import pytest

from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.money import Money
from hermes_capital.domain.orders import (
    ListingRule,
    OrderIntent,
    OrderSide,
    OrderStatus,
    OrderType,
)

NOW = datetime(2026, 1, 2, 15, 0, tzinfo=UTC)


def test_order_intent_requires_explicit_limit_and_temporal_order() -> None:
    with pytest.raises(ValueError):
        OrderIntent(
            "intent",
            "experiment",
            "fund",
            "account",
            "instrument",
            "listing",
            OrderSide.LIMIT if False else OrderSide.BUY,
            OrderType.LIMIT,
            Quantity.from_value("1"),
            "EUR",
            decision_at=NOW,
            requested_at=NOW,
            idempotency_key="key",
        )


def test_listing_quantity_and_order_lifecycle_are_explicit() -> None:
    listing = ListingRule(
        "listing",
        "instrument",
        "EQUITY",
        "EUR",
        quantity_step=Decimal("0.25"),
        fractional_allowed=True,
    )
    listing.validate_quantity(Quantity.from_value("1.50"))
    intent = OrderIntent(
        "intent",
        "experiment",
        "fund",
        "account",
        "instrument",
        "listing",
        OrderSide.BUY,
        OrderType.LIMIT,
        Quantity.from_value("1.50"),
        "EUR",
        limit_price=Money.from_string("10", "EUR"),
        decision_at=NOW,
        requested_at=NOW,
        idempotency_key="key",
    )
    from hermes_capital.domain.orders import Order

    order = Order("order", intent, OrderStatus.DRAFT, Quantity.zero(), intent.quantity, NOW)
    submitted = order.transition(OrderStatus.SUBMITTED, at=NOW)
    validating = submitted.transition(OrderStatus.VALIDATING, at=NOW)
    assert validating.status is OrderStatus.VALIDATING
    with pytest.raises(ValueError):
        validating.transition(OrderStatus.FILLED, at=NOW)
