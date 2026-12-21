from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.money import Money
from hermes_capital.domain.orders import (
    ListingRule,
    MarketObservation,
    MarketSession,
    OrderIntent,
    OrderSide,
    OrderStatus,
    OrderType,
    TimeInForce,
)
from hermes_capital.services.broker import (
    BrokerContext,
    BrokerService,
    BrokerTerminalOrderError,
    BrokerValidationError,
    CancelOrderCommand,
    ProcessObservationCommand,
    SubmitOrderCommand,
)

REFERENCE_TIME = datetime(2026, 1, 2, 15, 0, tzinfo=UTC)
INSTRUMENT = "INSTRUMENT-00000001-0000-4000-8000-000000000001"
LISTING = "LISTING-00000001-0000-4000-8000-000000000001"
SESSION = "SESSION-20260102-0000-4000-8000-000000000001"


def synthetic_session() -> MarketSession:
    return MarketSession(
        SESSION,
        REFERENCE_TIME - timedelta(hours=1),
        REFERENCE_TIME + timedelta(hours=2),
        "UTC",
    )


def broker_setup(ledger):
    context = BrokerContext(ledger.context)
    service = BrokerService(ledger.service, ledger.clock)
    listing = ListingRule(
        LISTING,
        INSTRUMENT,
        "EQUITY",
        "EUR",
        quantity_step=Decimal("1"),
        minimum_quantity=Decimal("1"),
        tick_size=Decimal("0.01"),
        fractional_allowed=False,
    )
    service.register_listing(listing)
    service.register_session(synthetic_session())
    return context, service, listing


def intent(
    ledger,
    listing,
    *,
    name: str,
    side: OrderSide,
    quantity: str = "5",
    order_type: OrderType = OrderType.MARKET,
    limit: str | None = None,
    reservation: str | None = "250",
    time_in_force: TimeInForce = TimeInForce.DAY,
    expires_at: datetime | None = None,
    session_id: str | None = SESSION,
) -> OrderIntent:
    return OrderIntent(
        intent_id=f"INTENT-{name}",
        experiment_id=str(ledger.context.experiment_id),
        fund_id=str(ledger.context.fund_id),
        account_id=str(ledger.context.account_id),
        instrument_id=listing.instrument_id,
        listing_id=listing.listing_id,
        side=side,
        order_type=order_type,
        quantity=Quantity.from_value(quantity),
        settlement_currency="EUR",
        limit_price=None if limit is None else Money.from_string(limit, "EUR"),
        reservation_price=None if reservation is None else Money.from_string(reservation, "EUR"),
        time_in_force=time_in_force,
        expires_at=expires_at,
        session_id=session_id,
        decision_at=REFERENCE_TIME,
        requested_at=REFERENCE_TIME,
        idempotency_key=f"idempotency-{name}",
    )


def observation(
    ledger,
    listing,
    *,
    name: str,
    bid: str | None = None,
    ask: str | None = None,
    liquidity: str | None = None,
) -> MarketObservation:
    event_at = ledger.clock.now() - timedelta(seconds=1)
    return MarketObservation(
        observation_id=f"OBS-{name}",
        instrument_id=listing.instrument_id,
        listing_id=listing.listing_id,
        source="synthetic.m04.fixture",
        market_event_at=event_at,
        available_at=event_at,
        recorded_at=ledger.clock.now(),
        quote_currency="EUR",
        bid=None if bid is None else Decimal(bid),
        ask=None if ask is None else Decimal(ask),
        liquidity=None if liquidity is None else Quantity.from_value(liquidity),
        session=synthetic_session(),
    )


def advance_for_observation(ledger) -> None:
    ledger.clock.advance(timedelta(seconds=30))


def test_market_buy_uses_m03_and_reconciles(ledger) -> None:
    context, broker, listing = broker_setup(ledger)
    submitted = broker.submit_order(
        SubmitOrderCommand(
            context, intent(ledger, listing, name="buy-basic", side=OrderSide.BUY), listing
        )
    )
    replayed = broker.submit_order(
        SubmitOrderCommand(
            context, intent(ledger, listing, name="buy-basic", side=OrderSide.BUY), listing
        )
    )
    assert replayed.idempotent_replay is True
    assert replayed.order_id == submitted.order_id

    advance_for_observation(ledger)
    filled = broker.process_observation(
        ProcessObservationCommand(
            context,
            submitted.order_id,
            observation(ledger, listing, name="buy-basic", bid="249.95", ask="250.00"),
        )
    )
    projection = ledger.service.replay(ledger.fund_id)

    assert filled.status is OrderStatus.FILLED
    assert filled.details["gross_consideration"] == "1250.00"
    assert filled.details["commission"] == "1.250000"
    assert projection.cash(ledger.account_id, "EUR") == Money.from_string("8748.75", "EUR")
    assert projection.quantity(ledger.account_id, INSTRUMENT, LISTING).value == Decimal("5")
    assert broker.reconcile(context)["status"] == "PASS"
    assert ledger.service.reconcile(ledger.fund_id).status.value == "PASS"


def test_limit_order_waits_then_fills_without_lookahead(ledger) -> None:
    context, broker, listing = broker_setup(ledger)
    submitted = broker.submit_order(
        SubmitOrderCommand(
            context,
            intent(
                ledger,
                listing,
                name="limit",
                side=OrderSide.BUY,
                order_type=OrderType.LIMIT,
                limit="240",
                reservation=None,
            ),
            listing,
        )
    )
    advance_for_observation(ledger)
    not_reached = broker.process_observation(
        ProcessObservationCommand(
            context,
            submitted.order_id,
            observation(ledger, listing, name="limit-high", ask="250.00"),
        )
    )
    assert not_reached.status is OrderStatus.OPEN
    assert not_reached.reason_code == "PRICE_LIMIT_NOT_MET"

    advance_for_observation(ledger)
    filled = broker.process_observation(
        ProcessObservationCommand(
            context,
            submitted.order_id,
            observation(ledger, listing, name="limit-cross", ask="238.00"),
        )
    )
    assert filled.status is OrderStatus.FILLED
    assert Decimal(filled.details["executed_unit_price"]) <= Decimal("240")


def test_sell_reservation_and_partial_fill_conserve_position(ledger) -> None:
    context, broker, listing = broker_setup(ledger)
    buy = broker.submit_order(
        SubmitOrderCommand(
            context, intent(ledger, listing, name="seed", side=OrderSide.BUY), listing
        )
    )
    advance_for_observation(ledger)
    broker.process_observation(
        ProcessObservationCommand(
            context, buy.order_id, observation(ledger, listing, name="seed", ask="250")
        )
    )

    sell = broker.submit_order(
        SubmitOrderCommand(
            context,
            intent(
                ledger, listing, name="sell", side=OrderSide.SELL, quantity="2", reservation=None
            ),
            listing,
        )
    )
    assert sell.status is OrderStatus.OPEN
    advance_for_observation(ledger)
    filled = broker.process_observation(
        ProcessObservationCommand(
            context, sell.order_id, observation(ledger, listing, name="sell", bid="300")
        )
    )
    projection = ledger.service.replay(ledger.fund_id)

    assert filled.status is OrderStatus.FILLED
    assert projection.quantity(ledger.account_id, INSTRUMENT, LISTING).value == Decimal("3")
    assert projection.cost(ledger.account_id, INSTRUMENT, LISTING) == Money.from_string(
        "750", "EUR"
    )
    assert projection.realized_gains == Decimal("100")
    assert projection.reserved_quantity(ledger.account_id, INSTRUMENT, LISTING).is_zero


def test_partial_fills_consume_explicit_synthetic_liquidity(ledger) -> None:
    context, broker, listing = broker_setup(ledger)
    submitted = broker.submit_order(
        SubmitOrderCommand(
            context,
            intent(ledger, listing, name="partial", side=OrderSide.BUY, quantity="10"),
            listing,
        )
    )
    results = []
    for name, quantity in (("p1", "4"), ("p2", "3"), ("p3", "3")):
        advance_for_observation(ledger)
        results.append(
            broker.process_observation(
                ProcessObservationCommand(
                    context,
                    submitted.order_id,
                    observation(ledger, listing, name=name, ask="100", liquidity=quantity),
                )
            )
        )
    assert [result.status for result in results] == [
        OrderStatus.PARTIALLY_FILLED,
        OrderStatus.PARTIALLY_FILLED,
        OrderStatus.FILLED,
    ]
    assert sum(Decimal(result.details["filled_quantity"]) for result in results) == Decimal("10")
    assert len(broker.list_executions(context, order_id=submitted.order_id)) == 3


def test_cancellation_releases_unfilled_cash_reservation(ledger) -> None:
    context, broker, listing = broker_setup(ledger)
    submitted = broker.submit_order(
        SubmitOrderCommand(
            context, intent(ledger, listing, name="cancel", side=OrderSide.BUY), listing
        )
    )
    cancelled = broker.cancel_order(CancelOrderCommand(context, submitted.order_id, "cancel-key"))
    projection = ledger.service.replay(ledger.fund_id)

    assert cancelled.status is OrderStatus.CANCELLED
    assert projection.reserved(ledger.account_id, "EUR").amount == Decimal("0")
    assert broker.cancel_order(
        CancelOrderCommand(context, submitted.order_id, "cancel-key")
    ).idempotent_replay
    with pytest.raises(BrokerTerminalOrderError):
        broker.cancel_order(CancelOrderCommand(context, submitted.order_id, "another-cancel"))


def test_limit_sell_waits_then_fills_at_or_above_limit(ledger) -> None:
    context, broker, listing = broker_setup(ledger)
    seed = broker.submit_order(
        SubmitOrderCommand(
            context,
            intent(ledger, listing, name="limit-sell-seed", side=OrderSide.BUY),
            listing,
        )
    )
    advance_for_observation(ledger)
    broker.process_observation(
        ProcessObservationCommand(
            context,
            seed.order_id,
            observation(ledger, listing, name="limit-sell-seed", ask="250"),
        )
    )
    sell = broker.submit_order(
        SubmitOrderCommand(
            context,
            intent(
                ledger,
                listing,
                name="limit-sell",
                side=OrderSide.SELL,
                quantity="2",
                order_type=OrderType.LIMIT,
                limit="300",
                reservation=None,
            ),
            listing,
        )
    )
    advance_for_observation(ledger)
    waiting = broker.process_observation(
        ProcessObservationCommand(
            context,
            sell.order_id,
            observation(ledger, listing, name="limit-sell-low", bid="299"),
        )
    )
    assert waiting.status is OrderStatus.OPEN
    assert waiting.reason_code == "PRICE_LIMIT_NOT_MET"

    advance_for_observation(ledger)
    filled = broker.process_observation(
        ProcessObservationCommand(
            context,
            sell.order_id,
            observation(ledger, listing, name="limit-sell-cross", bid="300"),
        )
    )
    assert filled.status is OrderStatus.FILLED
    assert Decimal(filled.details["executed_unit_price"]) >= Decimal("300")


def test_unsupported_settlement_rejects_without_mutation(ledger) -> None:
    context, broker, listing = broker_setup(ledger)
    usd_listing = ListingRule("LISTING-USD", "INSTRUMENT-USD", "EQUITY", "USD")
    usd_intent = OrderIntent(
        "INTENT-USD",
        str(ledger.context.experiment_id),
        str(ledger.context.fund_id),
        str(ledger.context.account_id),
        "INSTRUMENT-USD",
        "LISTING-USD",
        OrderSide.BUY,
        OrderType.MARKET,
        Quantity.from_value("1"),
        "USD",
        reservation_price=Money.from_string("100", "USD"),
        decision_at=REFERENCE_TIME,
        requested_at=REFERENCE_TIME,
        idempotency_key="usd-rejected",
    )
    with pytest.raises(BrokerValidationError):
        broker.submit_order(SubmitOrderCommand(context, usd_intent, usd_listing))
    assert broker.list_orders(context) == []
