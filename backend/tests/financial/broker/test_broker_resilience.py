from __future__ import annotations

import sqlite3
from concurrent.futures import ThreadPoolExecutor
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
    BrokerPolicy,
    BrokerService,
    CancelOrderCommand,
    ProcessObservationCommand,
    SubmitOrderCommand,
)

REFERENCE_TIME = datetime(2026, 1, 2, 15, 0, tzinfo=UTC)
INSTRUMENT = "INSTRUMENT-00000001-0000-4000-8000-000000000001"
LISTING = "LISTING-00000001-0000-4000-8000-000000000001"
SESSION = "SESSION-20260102-0000-4000-8000-000000000001"


def session(*, close: datetime | None = None) -> MarketSession:
    return MarketSession(
        SESSION,
        REFERENCE_TIME - timedelta(hours=1),
        close or REFERENCE_TIME + timedelta(hours=2),
        "UTC",
    )


def setup(ledger, *, policy: BrokerPolicy | None = None):
    context = BrokerContext(ledger.context)
    broker = BrokerService(ledger.service, ledger.clock, policy=policy)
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
    broker.register_listing(listing)
    broker.register_session(session())
    return context, broker, listing


def intent(
    ledger,
    listing,
    *,
    name: str,
    side: OrderSide = OrderSide.BUY,
    quantity: str = "1",
    reservation: str = "250",
    tif: TimeInForce = TimeInForce.DAY,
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
        order_type=OrderType.MARKET,
        quantity=Quantity.from_value(quantity),
        settlement_currency="EUR",
        time_in_force=tif,
        reservation_price=Money.from_string(reservation, "EUR"),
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
    ask: str = "100",
    event_at: datetime | None = None,
    available_at: datetime | None = None,
    recorded_at: datetime | None = None,
    with_session: bool = True,
) -> MarketObservation:
    event = event_at or ledger.clock.now() - timedelta(seconds=1)
    return MarketObservation(
        observation_id=f"OBS-{name}",
        instrument_id=listing.instrument_id,
        listing_id=listing.listing_id,
        source="synthetic.m04.resilience",
        market_event_at=event,
        available_at=available_at or event,
        recorded_at=recorded_at or ledger.clock.now(),
        quote_currency="EUR",
        bid=Decimal(ask) - Decimal("0.10"),
        ask=Decimal(ask),
        session=session() if with_session else None,
    )


def submit(ledger, broker, context, listing, order_intent):
    return broker.submit_order(SubmitOrderCommand(context, order_intent, listing))


def test_day_gtc_and_gtd_have_explicit_persisted_expiration(ledger) -> None:
    context, broker, listing = setup(ledger)
    day = submit(ledger, broker, context, listing, intent(ledger, listing, name="day"))
    gtc = submit(
        ledger,
        broker,
        context,
        listing,
        intent(ledger, listing, name="gtc", tif=TimeInForce.GOOD_TILL_CANCELLED),
    )
    gtd_expiry = REFERENCE_TIME + timedelta(days=1)
    gtd = submit(
        ledger,
        broker,
        context,
        listing,
        intent(
            ledger,
            listing,
            name="gtd",
            tif=TimeInForce.GOOD_TILL_DATE,
            expires_at=gtd_expiry,
        ),
    )

    assert broker.get_order(day.order_id)["expires_at"] == session().closes_at.isoformat().replace(
        "+00:00", "Z"
    )
    assert broker.get_order(gtc.order_id)["expires_at"] == (
        REFERENCE_TIME + timedelta(days=30)
    ).isoformat().replace("+00:00", "Z")
    assert broker.get_order(gtd.order_id)["expires_at"] == gtd_expiry.isoformat().replace(
        "+00:00", "Z"
    )

    ledger.clock.advance(timedelta(hours=3))
    recovered = broker.recover_expired(context)
    assert {result.order_id for result in recovered} == {day.order_id}
    assert broker.get_order(day.order_id)["status"] == OrderStatus.EXPIRED.value
    assert ledger.service.replay(ledger.fund_id).reserved(
        ledger.account_id, "EUR"
    ).amount == Decimal("500.50")


def test_future_and_stale_observations_are_waiting_data_not_fills(ledger) -> None:
    context, broker, listing = setup(ledger)
    future = submit(
        ledger,
        broker,
        context,
        listing,
        intent(
            ledger, listing, name="future", tif=TimeInForce.GOOD_TILL_CANCELLED, session_id=None
        ),
    )
    future_event = ledger.clock.now() + timedelta(minutes=1)
    future_observation = observation(
        ledger,
        listing,
        name="future",
        event_at=future_event,
        available_at=future_event,
        recorded_at=future_event,
        with_session=True,
    )
    future_result = broker.process_observation(
        ProcessObservationCommand(context, future.order_id, future_observation)
    )
    assert future_result.status is OrderStatus.PENDING_DATA
    assert future_result.reason_code == "MARKET_DATA_NOT_YET_AVAILABLE"
    ledger.clock.advance(timedelta(minutes=2))
    retried_future = broker.process_observation(
        ProcessObservationCommand(context, future.order_id, future_observation)
    )
    assert retried_future.status is OrderStatus.FILLED

    stale = submit(
        ledger,
        broker,
        context,
        listing,
        intent(ledger, listing, name="stale", tif=TimeInForce.GOOD_TILL_CANCELLED, session_id=None),
    )
    stale_event = ledger.clock.now() - timedelta(days=2)
    stale_result = broker.process_observation(
        ProcessObservationCommand(
            context,
            stale.order_id,
            observation(
                ledger,
                listing,
                name="stale",
                event_at=stale_event,
                available_at=stale_event,
                with_session=False,
            ),
        )
    )
    assert stale_result.status is OrderStatus.PENDING_DATA
    assert stale_result.reason_code == "MARKET_DATA_STALE"
    assert ledger.service.transactions(ledger.fund_id)
    assert broker.list_executions(context, order_id=stale.order_id) == []


def test_slippage_spread_commission_and_evidence_remain_exact_decimal(ledger) -> None:
    policy = BrokerPolicy(slippage_ratio=Decimal("0.01"))
    context, broker, listing = setup(ledger, policy=policy)
    submitted = submit(
        ledger,
        broker,
        context,
        listing,
        intent(ledger, listing, name="slippage", reservation="105"),
    )
    ledger.clock.advance(timedelta(seconds=30))
    result = broker.process_observation(
        ProcessObservationCommand(
            context,
            submitted.order_id,
            observation(ledger, listing, name="slippage", ask="100"),
        )
    )

    assert result.status is OrderStatus.FILLED
    assert result.details["reference_price"] == "100"
    assert result.details["executed_unit_price"] == "101.00"
    assert result.details["spread"] == "0.10"
    assert result.details["slippage_ratio"] == "0.01"
    assert result.details["commission"] == "0.101000"
    with sqlite3.connect(ledger.database_path) as connection:
        evidence = connection.execute(
            "SELECT raw_bid_text, raw_ask_text, raw_reference_text, "
            "slippage_ratio_text, payload_json "
            "FROM execution_evidence WHERE execution_id = ?",
            (result.execution_id,),
        ).fetchone()
    assert evidence[:4] == ("99.90", "100", "100", "0.01")
    assert '"spread": "0.10"' in evidence[4]


def test_failure_injection_rolls_back_broker_and_m03_together(ledger) -> None:
    context, broker, listing = setup(ledger)
    submitted = submit(ledger, broker, context, listing, intent(ledger, listing, name="failure"))

    def fail(point: str) -> None:
        if point == "after_accounting":
            raise RuntimeError("synthetic broker failure")

    faulty = BrokerService(ledger.service, ledger.clock, failure_injector=fail)
    faulty.register_listing(listing)
    faulty.register_session(session())
    ledger.clock.advance(timedelta(seconds=30))
    with pytest.raises(RuntimeError, match="synthetic broker failure"):
        faulty.process_observation(
            ProcessObservationCommand(
                context,
                submitted.order_id,
                observation(ledger, listing, name="failure"),
            )
        )

    assert len(ledger.service.transactions(ledger.fund_id)) == 1
    assert broker.list_executions(context) == []
    retry = broker.process_observation(
        ProcessObservationCommand(
            context,
            submitted.order_id,
            observation(ledger, listing, name="failure"),
        )
    )
    assert retry.status is OrderStatus.FILLED


def test_concurrent_duplicate_submit_is_persistent_idempotency(ledger) -> None:
    context = BrokerContext(ledger.context)
    listing = ListingRule(LISTING, INSTRUMENT, "EQUITY", "EUR")
    order_intent = intent(ledger, listing, name="concurrent")

    def submit_from_new_service() -> object:
        service = BrokerService(ledger.service, ledger.clock)
        service.register_listing(listing)
        service.register_session(session())
        return submit(ledger, service, context, listing, order_intent)

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: submit_from_new_service(), range(2)))

    assert sorted(result.idempotent_replay for result in results) == [False, True]
    assert len(BrokerService(ledger.service, ledger.clock).list_orders(context)) == 1


def test_restart_reloads_order_identity_and_financial_fill(ledger) -> None:
    context, broker, listing = setup(ledger)
    submitted = submit(ledger, broker, context, listing, intent(ledger, listing, name="restart"))
    restarted = BrokerService(ledger.service, ledger.clock)
    restarted.register_listing(listing)
    restarted.register_session(session())

    replayed = submit(ledger, restarted, context, listing, intent(ledger, listing, name="restart"))
    assert replayed.idempotent_replay is True
    assert restarted.get_order(submitted.order_id)["status"] == OrderStatus.OPEN.value

    ledger.clock.advance(timedelta(seconds=30))
    filled = restarted.process_observation(
        ProcessObservationCommand(
            context,
            submitted.order_id,
            observation(ledger, listing, name="restart"),
        )
    )
    assert filled.status is OrderStatus.FILLED
    assert len(restarted.list_executions(context, order_id=submitted.order_id)) == 1
    assert ledger.service.replay(ledger.fund_id).quantity(
        ledger.account_id, INSTRUMENT, LISTING
    ).value == Decimal("1")


def test_cancel_is_append_only_and_releases_m03_reservation(ledger) -> None:
    context, broker, listing = setup(ledger)
    submitted = submit(
        ledger, broker, context, listing, intent(ledger, listing, name="append-cancel")
    )
    cancelled = broker.cancel_order(CancelOrderCommand(context, submitted.order_id, "cancel"))
    history = broker.order_history(submitted.order_id)

    assert cancelled.status is OrderStatus.CANCELLED
    assert [event["event_type"] for event in history][-1] == "ORDER_CANCELLED"
    assert ledger.service.replay(ledger.fund_id).reserved(ledger.account_id, "EUR").amount == 0
