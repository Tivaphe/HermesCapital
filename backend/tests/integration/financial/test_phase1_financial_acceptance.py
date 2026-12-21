"""Final Phase I financial acceptance across the real offline M03-M07 services."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, ValidationError
from sqlalchemy import Engine
from typer.testing import CliRunner

from hermes_capital.cli.main import app
from hermes_capital.core.clock import FrozenClock
from hermes_capital.domain.common.identifiers import AccountId, ExperimentId, FundId
from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.corporate_actions import (
    ActionProvenance,
    CorporateAction,
    CorporateActionType,
    FractionPolicy,
    IncomeKind,
    ProcessingStatus,
    WithholdingMode,
)
from hermes_capital.domain.market_data import (
    AdjustmentBasis,
    EligibilityScope,
    Granularity,
    MarketDataProvenance,
    MarketDataQuality,
    MarketDataRequest,
    MarketDataSelection,
    ObservationType,
    ProviderMode,
    QuoteObservation,
    SessionState,
)
from hermes_capital.domain.market_data import KnowledgeMode as MarketKnowledgeMode
from hermes_capital.domain.money import Money
from hermes_capital.domain.orders import (
    ExecutionMode,
    ListingRule,
    MarketState,
    OrderIntent,
    OrderSide,
    OrderType,
    TimeInForce,
)
from hermes_capital.domain.orders import MarketObservation as BrokerMarketObservation
from hermes_capital.domain.orders import MarketSession as BrokerMarketSession
from hermes_capital.domain.valuation import KnowledgeMode as ValuationKnowledgeMode
from hermes_capital.domain.valuation import ValuationQuery
from hermes_capital.infrastructure.database.engine import create_sqlite_engine
from hermes_capital.infrastructure.database.health import inspect_database
from hermes_capital.infrastructure.database.migrations import upgrade_database
from hermes_capital.infrastructure.market_database import (
    inspect_market_database,
    upgrade_market_database,
)
from hermes_capital.providers import FrankfurterAdapter, YahooFinanceAdapter
from hermes_capital.providers.calendars import calendar_for
from hermes_capital.providers.http import HttpResponse
from hermes_capital.services.accounting import (
    AccountingContext,
    InitialCapitalCommand,
    LedgerService,
)
from hermes_capital.services.broker import (
    BrokerContext,
    BrokerService,
    ProcessObservationCommand,
    SubmitOrderCommand,
)
from hermes_capital.services.corporate_actions import CorporateActionService
from hermes_capital.services.market_data import M05MarketDataAdapter, default_market_service
from hermes_capital.services.valuation import (
    M03AccountingSnapshotAdapter,
    ValuationService,
    ValuationSnapshotStore,
)

PROJECT_ROOT = Path(__file__).parents[4]
CAPITAL = Decimal("10000")
INSTRUMENT_ID = "PHASE1-INSTRUMENT-EQUITY"
LISTING_ID = "PHASE1-LISTING-XPAR"
PROVIDER_ID = "phase1.synthetic.m06"
SESSION_ID = "PHASE1-SYNTHETIC-SESSION"
T0 = datetime(2026, 1, 2, 15, tzinfo=UTC)
T_RIGHTS = datetime(2026, 1, 5, 15, tzinfo=UTC)
T_PAYMENT = datetime(2026, 1, 8, 15, tzinfo=UTC)
T_SPLIT = datetime(2026, 1, 9, 15, tzinfo=UTC)
T_SALE = datetime(2026, 1, 10, 15, tzinfo=UTC)
T_RESTART = datetime(2026, 1, 11, 15, tzinfo=UTC)


def _context() -> AccountingContext:
    return AccountingContext(
        experiment_id=ExperimentId("EXPERIMENT-PHASE1-FINANCIAL"),
        fund_id=FundId("FUND-PHASE1-FINANCIAL"),
        account_id=AccountId("ACCOUNT-PHASE1-FINANCIAL"),
        experiment_name="Phase I final financial acceptance",
        fund_name="Phase I synthetic acceptance fund",
        account_name="Phase I synthetic acceptance account",
        initial_capital=Money(CAPITAL, "EUR"),
        protocol_version="0.7.1-dev",
    )


def _listing() -> ListingRule:
    return ListingRule(
        listing_id=LISTING_ID,
        instrument_id=INSTRUMENT_ID,
        instrument_class="EQUITY",
        settlement_currency="EUR",
        quantity_step=Decimal("1"),
        minimum_quantity=Decimal("1"),
        tick_size=Decimal("0.01"),
        fractional_allowed=False,
        market_state=MarketState.CONTINUOUS,
    )


def _broker_session() -> BrokerMarketSession:
    return BrokerMarketSession(
        session_id=SESSION_ID,
        opens_at=T0 - timedelta(minutes=1),
        closes_at=T_RESTART + timedelta(hours=1),
    )


def _start_harness(
    tmp_path: Path,
) -> tuple[Path, Path, LedgerService, AccountingContext, FrozenClock, Engine]:
    capital_path = tmp_path / "capital.sqlite3"
    market_path = tmp_path / "market.sqlite3"
    upgrade_database(PROJECT_ROOT, capital_path)
    upgrade_market_database(market_path)
    engine = create_sqlite_engine(capital_path)
    clock = FrozenClock(T0)
    context = _context()
    ledger = LedgerService(engine, clock)
    ledger.register_context(context, created_at=T0)
    ledger.post_initial_capital(
        InitialCapitalCommand(context, Money(CAPITAL, "EUR"), T0, "phase1-initial-capital")
    )
    return capital_path, market_path, ledger, context, clock, engine


def _m06_quote(
    *,
    observation_id: str,
    value: str,
    event_at: datetime,
    observation_type: ObservationType,
    execution_eligible: bool,
    session_state: SessionState,
) -> QuoteObservation:
    provenance = MarketDataProvenance(
        provider_id=PROVIDER_ID,
        source="synthetic.phase1.acceptance",
        source_reference=observation_id,
        observed_at=event_at,
        available_at=event_at,
        received_at=event_at,
        ingested_at=event_at,
        system_available_at=event_at,
    )
    quality = MarketDataQuality(
        validation="VALID",  # type: ignore[arg-type]
        freshness="FRESH",  # type: ignore[arg-type]
        display_eligible=True,
        research_eligible=True,
        valuation_eligible=True,
        execution_eligible=execution_eligible,
        session_state=session_state,
        quality_score=Decimal("1"),
    )
    amount = Decimal(value)
    return QuoteObservation(
        observation_id=observation_id,
        instrument_id=INSTRUMENT_ID,
        listing_id=LISTING_ID,
        provider_id=PROVIDER_ID,
        observation_type=observation_type,
        market_event_at=event_at,
        available_at=event_at,
        received_at=event_at,
        ingested_at=event_at,
        value=amount,
        currency="EUR",
        quote_unit="STANDARD",
        provenance=provenance,
        quality=quality,
        adjustment=AdjustmentBasis.RAW_UNADJUSTED,
        knowledge_mode=MarketKnowledgeMode.AS_KNOWN,
        session_id=SESSION_ID,
        bid=amount,
        ask=amount,
    )


def _select_m06(
    market_path: Path,
    clock: FrozenClock,
    observation: QuoteObservation,
    *,
    scope: EligibilityScope,
) -> QuoteObservation:
    market = default_market_service(market_path, now=clock.now())
    market.register_provider_catalog()
    ingested = market.ingest(
        (observation,),
        provider_id=PROVIDER_ID,
        request_id=f"REQ-{observation.observation_id}",
        mode=ProviderMode.OFFLINE,
        reason="PHASE1_ACCEPTANCE",
    )
    assert ingested.records
    selection = market.select(
        MarketDataRequest(
            request_id=f"SELECT-{observation.observation_id}",
            instrument_id=INSTRUMENT_ID,
            listing_id=LISTING_ID,
            provider_id=PROVIDER_ID,
            observation_types=(observation.observation_type,),
            granularity=Granularity.TICK,
            valuation_as_of=clock.now(),
            knowledge_cutoff=clock.now(),
            knowledge_mode=MarketKnowledgeMode.AS_KNOWN,
            scope=scope,
        )
    )
    assert selection.eligible
    assert isinstance(selection.observation, QuoteObservation)
    return selection.observation


def _m04_observation(
    selected: QuoteObservation, session: BrokerMarketSession
) -> BrokerMarketObservation:
    assert selected.available_at is not None
    return BrokerMarketObservation(
        observation_id=f"m06-adapter:{selected.observation_id}:r{selected.revision}",
        instrument_id=selected.instrument_id,
        listing_id=selected.listing_id or "",
        source=f"m06:{selected.provider_id}",
        market_event_at=selected.market_event_at,
        available_at=selected.available_at,
        recorded_at=selected.system_available_at or selected.received_at,
        quote_currency=selected.currency or "EUR",
        market_state=MarketState.OPEN,
        bid=selected.bid,
        ask=selected.ask,
        last=selected.value,
        data_quality=selected.quality.freshness.value,
        execution_mode=ExecutionMode.SYNTHETIC_QUOTE,
        session=session,
    )


def _intent(
    context: AccountingContext,
    clock: FrozenClock,
    *,
    intent_id: str,
    side: OrderSide,
    quantity: str,
    order_type: OrderType,
    reservation_price: str,
    limit_price: str | None = None,
) -> OrderIntent:
    limit = None if limit_price is None else Money(Decimal(limit_price), "EUR")
    return OrderIntent(
        intent_id=intent_id,
        experiment_id=str(context.experiment_id),
        fund_id=str(context.fund_id),
        account_id=str(context.account_id),
        instrument_id=INSTRUMENT_ID,
        listing_id=LISTING_ID,
        side=side,
        order_type=order_type,
        quantity=Quantity.from_value(quantity),
        settlement_currency="EUR",
        time_in_force=TimeInForce.DAY,
        limit_price=limit,
        decision_id=f"DECISION-{intent_id}",
        session_id=SESSION_ID,
        mandate_version_id="phase1-acceptance-mandate-v1",
        purpose="phase1-financial-acceptance",
        decision_at=clock.now(),
        requested_at=clock.now(),
        reservation_price=Money(Decimal(reservation_price), "EUR"),
        idempotency_key=f"{intent_id}:submit",
    )


def _dividend() -> CorporateAction:
    return CorporateAction(
        action_id="PHASE1-DIVIDEND",
        revision=1,
        instrument_id=INSTRUMENT_ID,
        listing_id=LISTING_ID,
        instrument_class="EQUITY",
        action_type=CorporateActionType.DIVIDEND,
        announcement_at=T0,
        ex_date=T_RIGHTS,
        record_date=T_RIGHTS,
        payment_date=T_PAYMENT,
        effective_at=T_RIGHTS,
        known_at=T0,
        system_available_at=T0,
        recorded_at=T0,
        provenance=ActionProvenance("fixture.phase1", "phase1-dividend-r1", T0),
        income_kind=IncomeKind.ORDINARY,
        gross_amount_per_unit=Money(Decimal("2"), "EUR"),
        withholding_mode=WithholdingMode.NONE_DECLARED,
    )


def _forward_split() -> CorporateAction:
    return CorporateAction(
        action_id="PHASE1-SPLIT-2-1",
        revision=1,
        instrument_id=INSTRUMENT_ID,
        listing_id=LISTING_ID,
        instrument_class="EQUITY",
        action_type=CorporateActionType.SPLIT,
        announcement_at=T0,
        effective_at=T_SPLIT,
        known_at=T0,
        system_available_at=T0,
        recorded_at=T0,
        provenance=ActionProvenance("fixture.phase1", "phase1-split-r1", T0),
        ratio_numerator=Decimal("2"),
        ratio_denominator=Decimal("1"),
    )


def _valuation(
    ledger: LedgerService,
    clock: FrozenClock,
    selected: QuoteObservation,
    request_id: str,
):
    accounting = M03AccountingSnapshotAdapter().snapshot(ledger, str(_context().fund_id))
    selection = MarketDataSelection(
        status="SELECTED",
        observation=selected,
        selected_at=clock.now(),
        request_id=request_id,
        mode=MarketKnowledgeMode.AS_KNOWN,
    )
    price = M05MarketDataAdapter().price(selection)
    result = ValuationService().value(
        ValuationQuery(
            request_id=request_id,
            experiment_id=accounting.experiment_id,
            fund_id=accounting.fund_id,
            valuation_as_of=clock.now(),
            knowledge_cutoff=clock.now(),
            generated_at=clock.now(),
            base_currency="EUR",
            knowledge_mode=ValuationKnowledgeMode.AS_KNOWN,
            correlation_id=request_id,
        ),
        accounting,
        prices=(price,),
    )
    return accounting, result


def test_phase1_cross_module_financial_acceptance_and_restart(tmp_path: Path) -> None:
    """Prove the target cash, position, cost, market value and NAV without injection."""

    capital_path, market_path, ledger, context, clock, engine = _start_harness(tmp_path)
    broker_context = BrokerContext(accounting=context, mode="PAPER")
    listing = _listing()
    session = _broker_session()
    broker = BrokerService(ledger, clock)
    broker.register_listing(listing)
    broker.register_session(session)
    corporate_actions = CorporateActionService(ledger, clock)
    reopened_engine: Engine | None = None

    try:
        assert inspect_database(PROJECT_ROOT, capital_path).current_revision == "0006_api_security"
        assert inspect_market_database(market_path).current_revision == "market_0001_initial"
        corporate_actions.announce(_dividend())
        corporate_actions.announce(_forward_split())

        # M04 acquisition: 10 units at 100 EUR, with the real PAPER reservation and fee.
        buy_quote = _select_m06(
            market_path,
            clock,
            _m06_quote(
                observation_id="PHASE1-BUY-100",
                value="100",
                event_at=T0,
                observation_type=ObservationType.BID_ASK,
                execution_eligible=True,
                session_state=SessionState.OPEN,
            ),
            scope=EligibilityScope.EXECUTION,
        )
        buy_order = broker.submit_order(
            SubmitOrderCommand(
                broker_context,
                _intent(
                    context,
                    clock,
                    intent_id="PHASE1-BUY-10",
                    side=OrderSide.BUY,
                    quantity="10",
                    order_type=OrderType.MARKET,
                    reservation_price="100",
                ),
                listing,
            )
        )
        assert buy_order.status.value == "OPEN"
        assert ledger.replay(str(context.fund_id)).reserved(
            str(context.account_id), "EUR"
        ) == Money(Decimal("1001"), "EUR")
        buy_fill = broker.process_observation(
            ProcessObservationCommand(
                broker_context,
                buy_order.order_id,
                _m04_observation(buy_quote, session),
                idempotency_key="PHASE1-BUY-10:FILL",
            )
        )
        assert buy_fill.status.value == "FILLED"
        assert buy_fill.details["executed_unit_price"] == "100"
        assert Decimal(str(buy_fill.details["commission"])) == Decimal("1")
        projection = ledger.replay(str(context.fund_id))
        assert projection.cash(str(context.account_id), "EUR") == Money(Decimal("8999"), "EUR")
        assert projection.quantity(
            str(context.account_id), INSTRUMENT_ID, LISTING_ID
        ) == Quantity.from_value("10")
        assert projection.cost(str(context.account_id), INSTRUMENT_ID, LISTING_ID) == Money(
            Decimal("1000"), "EUR"
        )

        # M07 right -> M03 receivable -> M05/M06 before payment: the receivable is an asset,
        # not available cash, and is counted exactly once in NAV.
        clock.current = T_RIGHTS
        accrued = corporate_actions.process_income(_dividend().action_id, context)
        assert accrued.status is ProcessingStatus.COMPLETE
        assert accrued.entitlement_id is not None
        assert accrued.details is not None
        assert accrued.details["gross"] == "20"
        assert accrued.details["withholding"] == "0"
        assert accrued.details["net"] == "20"
        projection = ledger.replay(str(context.fund_id))
        assert projection.cash(str(context.account_id), "EUR") == Money(Decimal("8999"), "EUR")
        assert next(
            line.closing_balance for line in projection.trial_balance if line.code == "1410"
        ) == Decimal("20")
        prepayment_quote = _select_m06(
            market_path,
            clock,
            _m06_quote(
                observation_id="PHASE1-PREPAYMENT-CLOSE-100",
                value="100",
                event_at=T_RIGHTS,
                observation_type=ObservationType.CLOSE,
                execution_eligible=False,
                session_state=SessionState.CLOSED,
            ),
            scope=EligibilityScope.VALUATION,
        )
        accounting_before_payment, prepayment = _valuation(
            ledger, clock, prepayment_quote, "PHASE1-PREPAYMENT-NAV"
        )
        assert accounting_before_payment.receivables == (Money(Decimal("20"), "EUR"),)
        assert prepayment.cash_settled == Money(Decimal("8999"), "EUR")
        assert prepayment.market_value == Money(Decimal("1000"), "EUR")
        assert prepayment.receivables == Money(Decimal("20"), "EUR")
        assert prepayment.gross_assets == Money(Decimal("10019"), "EUR")
        assert prepayment.nav == Money(Decimal("10019"), "EUR")
        assert prepayment.total_result == Money(Decimal("19"), "EUR")

        # Keep an open M04 sell order; its position reservation must remain explicit through M07.
        open_order = broker.submit_order(
            SubmitOrderCommand(
                broker_context,
                _intent(
                    context,
                    clock,
                    intent_id="PHASE1-OPEN-SELL-2",
                    side=OrderSide.SELL,
                    quantity="2",
                    order_type=OrderType.LIMIT,
                    reservation_price="100",
                    limit_price="100",
                ),
                listing,
            )
        )
        assert open_order.status.value == "OPEN"
        assert ledger.replay(str(context.fund_id)).reserved_quantity(
            str(context.account_id), INSTRUMENT_ID, LISTING_ID
        ) == Quantity.from_value("2")

        # M07 payment clears the receivable; the prepayment NAV must not rise a second time.
        clock.current = T_PAYMENT
        paid = corporate_actions.pay_income(accrued.entitlement_id, context)
        assert paid.status is ProcessingStatus.COMPLETE
        projection = ledger.replay(str(context.fund_id))
        assert projection.cash(str(context.account_id), "EUR") == Money(Decimal("9019"), "EUR")
        accounting_after_payment, after_payment = _valuation(
            ledger, clock, prepayment_quote, "PHASE1-AFTER-PAYMENT-NAV"
        )
        assert accounting_after_payment.receivables == ()
        assert after_payment.receivables == Money.zero("EUR")
        assert after_payment.nav == prepayment.nav == Money(Decimal("10019"), "EUR")

        # The 2:1 split doubles quantity and halves the market price economically; the open
        # order stays open and its original reservation is not multiplied silently.
        clock.current = T_SPLIT
        split = corporate_actions.process_split(_forward_split().action_id, context)
        assert split.status is ProcessingStatus.COMPLETE
        assert split.details is not None
        assert split.details["quantity_before"] == "10"
        assert split.details["exact_quantity_after"] == "20"
        assert split.details["quantity_after"] == "20"
        assert split.details["historical_cost_preserved"] is True
        post_split_projection = ledger.replay(str(context.fund_id))
        assert post_split_projection.quantity(
            str(context.account_id), INSTRUMENT_ID, LISTING_ID
        ) == Quantity.from_value("20")
        assert post_split_projection.cost(
            str(context.account_id), INSTRUMENT_ID, LISTING_ID
        ) == Money(Decimal("1000"), "EUR")
        assert post_split_projection.reserved_quantity(
            str(context.account_id), INSTRUMENT_ID, LISTING_ID
        ) == Quantity.from_value("2")
        assert broker.get_order(open_order.order_id)["status"] == "OPEN"

        post_split_execution_quote = _select_m06(
            market_path,
            clock,
            _m06_quote(
                observation_id="PHASE1-POST-SPLIT-BID-50",
                value="50",
                event_at=T_SPLIT,
                observation_type=ObservationType.BID_ASK,
                execution_eligible=True,
                session_state=SessionState.OPEN,
            ),
            scope=EligibilityScope.EXECUTION,
        )
        waiting_open = broker.process_observation(
            ProcessObservationCommand(
                broker_context,
                open_order.order_id,
                _m04_observation(post_split_execution_quote, session),
                idempotency_key="PHASE1-OPEN-SELL-2:POST-SPLIT-CHECK",
            )
        )
        assert waiting_open.status.value == "OPEN"
        assert waiting_open.reason_code == "PRICE_LIMIT_NOT_MET"
        assert len(broker.list_executions(broker_context, order_id=open_order.order_id)) == 0

        post_split_close = _select_m06(
            market_path,
            clock,
            _m06_quote(
                observation_id="PHASE1-POST-SPLIT-CLOSE-50",
                value="50",
                event_at=T_SPLIT,
                observation_type=ObservationType.CLOSE,
                execution_eligible=False,
                session_state=SessionState.CLOSED,
            ),
            scope=EligibilityScope.VALUATION,
        )
        accounting_after_split, after_split = _valuation(
            ledger, clock, post_split_close, "PHASE1-POST-SPLIT-NAV"
        )
        assert accounting_after_split.positions[0].reserved_quantity == Quantity.from_value("2")
        assert after_split.market_value == Money(Decimal("1000"), "EUR")
        assert after_split.nav == Money(Decimal("10019"), "EUR")

        # M04 partial sale: 5 units at 60, 0.30 fee, leaving 15 units and 750 EUR cost.
        clock.current = T_SALE
        sale_execution_quote = _select_m06(
            market_path,
            clock,
            _m06_quote(
                observation_id="PHASE1-SALE-BID-60",
                value="60",
                event_at=T_SALE,
                observation_type=ObservationType.BID_ASK,
                execution_eligible=True,
                session_state=SessionState.OPEN,
            ),
            scope=EligibilityScope.EXECUTION,
        )
        sale_order = broker.submit_order(
            SubmitOrderCommand(
                broker_context,
                _intent(
                    context,
                    clock,
                    intent_id="PHASE1-SELL-5",
                    side=OrderSide.SELL,
                    quantity="5",
                    order_type=OrderType.MARKET,
                    reservation_price="60",
                ),
                listing,
            )
        )
        assert ledger.replay(str(context.fund_id)).reserved_quantity(
            str(context.account_id), INSTRUMENT_ID, LISTING_ID
        ) == Quantity.from_value("7")
        sale_fill = broker.process_observation(
            ProcessObservationCommand(
                broker_context,
                sale_order.order_id,
                _m04_observation(sale_execution_quote, session),
                idempotency_key="PHASE1-SELL-5:FILL",
            )
        )
        assert sale_fill.status.value == "FILLED"
        assert sale_fill.details["executed_unit_price"] == "60"
        assert sale_fill.details["gross_consideration"] == "300"
        assert Decimal(str(sale_fill.details["commission"])) == Decimal("0.30")

        final_projection = ledger.replay(str(context.fund_id))
        assert final_projection.cash(str(context.account_id), "EUR") == Money(
            Decimal("9318.70"), "EUR"
        )
        assert final_projection.quantity(
            str(context.account_id), INSTRUMENT_ID, LISTING_ID
        ) == Quantity.from_value("15")
        assert final_projection.reserved_quantity(
            str(context.account_id), INSTRUMENT_ID, LISTING_ID
        ) == Quantity.from_value("2")
        assert final_projection.cost(str(context.account_id), INSTRUMENT_ID, LISTING_ID) == Money(
            Decimal("750"), "EUR"
        )
        assert final_projection.realized_gains == Decimal("50")
        assert final_projection.expenses["5100"] == Decimal("1.30")

        final_close = _select_m06(
            market_path,
            clock,
            _m06_quote(
                observation_id="PHASE1-FINAL-CLOSE-60",
                value="60",
                event_at=T_SALE,
                observation_type=ObservationType.CLOSE,
                execution_eligible=False,
                session_state=SessionState.CLOSED,
            ),
            scope=EligibilityScope.VALUATION,
        )
        accounting_final, final_value = _valuation(ledger, clock, final_close, "PHASE1-FINAL-NAV")
        assert accounting_final.receivables == ()
        assert final_value.cash_settled == Money(Decimal("9318.70"), "EUR")
        assert final_value.market_value == Money(Decimal("900"), "EUR")
        assert final_value.carrying_value == Money(Decimal("750"), "EUR")
        assert final_value.nav == Money(Decimal("10218.70"), "EUR")
        assert final_value.unrealized_result == Money(Decimal("150"), "EUR")
        assert final_value.total_result == Money(Decimal("218.70"), "EUR")
        assert final_value.simple_return == Decimal("0.02187")
        assert (
            sum(
                value.amount
                for value in (
                    final_value.cash_settled,
                    final_value.market_value,
                    final_value.receivables,
                )
                if value is not None
            )
            == final_value.nav.amount
        )

        store = ValuationSnapshotStore(engine)
        final_snapshot_id = store.persist(final_value, clock.now())
        assert store.persist(final_value, clock.now()) == final_snapshot_id
        transactions_before_restart = ledger.transactions(str(context.fund_id))
        assert len(transactions_before_restart) == 6
        assert [row["transaction_type"] for row in transactions_before_restart].count(
            "INITIAL_CAPITAL"
        ) == 1
        assert broker.reconcile(broker_context)["status"] == "PASS"
        assert corporate_actions.reconcile(str(context.fund_id)).status == "PASS"
        assert ledger.reconcile(str(context.fund_id)).status.value == "PASS"

        engine.dispose()
        reopened_engine = create_sqlite_engine(capital_path)
        reopened_clock = FrozenClock(T_RESTART)
        reopened_ledger = LedgerService(reopened_engine, reopened_clock)
        reopened_broker = BrokerService(reopened_ledger, reopened_clock)
        reopened_broker.register_listing(listing)
        reopened_broker.register_session(session)
        reopened_actions = CorporateActionService(reopened_ledger, reopened_clock)
        replayed_payment = reopened_actions.pay_income(accrued.entitlement_id, context)
        replayed_split = reopened_actions.process_split(_forward_split().action_id, context)
        replayed_sale = reopened_broker.process_observation(
            ProcessObservationCommand(
                broker_context,
                sale_order.order_id,
                _m04_observation(sale_execution_quote, session),
                idempotency_key="PHASE1-SELL-5:FILL",
            )
        )
        assert replayed_payment.idempotent_replay is True
        assert replayed_split.idempotent_replay is True
        assert replayed_sale.idempotent_replay is True
        assert len(reopened_ledger.transactions(str(context.fund_id))) == len(
            transactions_before_restart
        )
        assert reopened_ledger.replay(str(context.fund_id)).cash(
            str(context.account_id), "EUR"
        ) == Money(Decimal("9318.70"), "EUR")
        assert reopened_broker.reconcile(broker_context)["status"] == "PASS"
        assert reopened_actions.reconcile(str(context.fund_id)).status == "PASS"
        persisted = ValuationSnapshotStore(reopened_engine).get(final_snapshot_id)
        assert persisted is not None
        assert Decimal(str(persisted["nav_text"])) == Decimal("10218.70")
    finally:
        if reopened_engine is not None:
            reopened_engine.dispose()
        else:
            engine.dispose()


def test_phase1_reverse_split_exact_fraction_and_cash_in_lieu(tmp_path: Path) -> None:
    """The rational 10 x 1/3 case keeps a documented fractional cost and CIL."""

    database = tmp_path / "capital.sqlite3"
    upgrade_database(PROJECT_ROOT, database)
    engine = create_sqlite_engine(database)
    clock = FrozenClock(T0)
    context = _context()
    ledger = LedgerService(engine, clock)
    ledger.register_context(context, created_at=T0)
    try:
        ledger.post_initial_capital(
            InitialCapitalCommand(context, Money(CAPITAL, "EUR"), T0, "reverse-capital")
        )
        from hermes_capital.services.accounting import AcquisitionCommand

        ledger.apply_acquisition(
            AcquisitionCommand(
                context,
                "reverse-acquisition",
                INSTRUMENT_ID,
                LISTING_ID,
                "EQUITY",
                Quantity.from_value("10"),
                Money(Decimal("100"), "EUR"),
                Money(Decimal("1000"), "EUR"),
                Money.zero("EUR"),
                T0,
                "reverse-acquisition-key",
                "reverse-acquisition-source",
            )
        )
        action = CorporateAction(
            action_id="PHASE1-REVERSE-1-3",
            revision=1,
            instrument_id=INSTRUMENT_ID,
            listing_id=LISTING_ID,
            instrument_class="EQUITY",
            action_type=CorporateActionType.REVERSE_SPLIT,
            announcement_at=T0,
            effective_at=T0,
            known_at=T0,
            system_available_at=T0,
            recorded_at=T0,
            provenance=ActionProvenance("fixture.phase1", "phase1-reverse-r1", T0),
            ratio_numerator=Decimal("1"),
            ratio_denominator=Decimal("3"),
            fraction_policy=FractionPolicy.CASH_IN_LIEU,
            cash_in_lieu_price=Money(Decimal("120"), "EUR"),
        )
        service = CorporateActionService(ledger, clock)
        service.announce(action)
        result = service.process_split(action.action_id, context)
        assert result.status is ProcessingStatus.COMPLETE
        assert result.details is not None
        assert result.details["exact_quantity_after"] == (
            "3.3333333333333333333333333333333333333333333333333"
        )
        assert result.details["quantity_after"] == "3"
        assert result.details["fraction_cash_settled"] == (
            "0.3333333333333333333333333333333333333333333333333"
        )
        projection = ledger.replay(str(context.fund_id))
        assert projection.quantity(
            str(context.account_id), INSTRUMENT_ID, LISTING_ID
        ) == Quantity.from_value("3")
        assert projection.cost(str(context.account_id), INSTRUMENT_ID, LISTING_ID) == Money(
            Decimal("900"), "EUR"
        )
        assert projection.cash(str(context.account_id), "EUR") == Money(Decimal("9040"), "EUR")
        assert service.reconcile(str(context.fund_id)).status == "PASS"
    finally:
        engine.dispose()


def test_phase1_m061_prechecks_keep_sessions_adjustments_and_fx_calendar_explicit() -> None:
    """Re-run the offline M06.1 boundaries used by the financial acceptance."""

    normal = calendar_for(
        "XNYS",
        start=datetime(2026, 1, 2, tzinfo=UTC),
        end=datetime(2026, 1, 2, 23, tzinfo=UTC),
    )
    shortened = calendar_for(
        "XNYS",
        start=datetime(2026, 11, 27, tzinfo=UTC),
        end=datetime(2026, 11, 27, 23, tzinfo=UTC),
    )
    assert normal.sessions[0].open_at == datetime(2026, 1, 2, 14, 30, tzinfo=UTC)
    assert normal.sessions[0].close_at == datetime(2026, 1, 2, 21, tzinfo=UTC)
    assert normal.sessions[0].is_short is False
    assert shortened.sessions[0].close_at == datetime(2026, 11, 27, 18, tzinfo=UTC)
    assert shortened.sessions[0].is_short is True

    yahoo_payload = {
        "chart": {
            "result": [
                {
                    "meta": {"symbol": "AAPL", "currency": "USD"},
                    "timestamp": [int(T0.timestamp())],
                    "indicators": {
                        "quote": [
                            {
                                "open": [100],
                                "high": [101],
                                "low": [99],
                                "close": [100],
                                "volume": [1000],
                            }
                        ]
                    },
                }
            ],
            "error": None,
        }
    }
    yahoo_request = MarketDataRequest(
        request_id="PHASE1-YAHOO-PRECHECK",
        instrument_id="PHASE1-YAHOO",
        listing_id="PHASE1-YAHOO-LISTING",
        provider_id="yahoo.finance",
        provider_symbol="AAPL",
        observation_types=(ObservationType.CLOSE,),
        granularity=Granularity.ONE_DAY,
        valuation_as_of=T0,
        knowledge_cutoff=T0,
    )

    class _StaticTransport:
        def get(self, url: str, *, params, headers) -> HttpResponse:  # type: ignore[no-untyped-def]
            return HttpResponse(
                200,
                {"content-type": "application/json"},
                json.dumps(yahoo_payload).encode(),
                url,
                T0,
            )

    yahoo_response = YahooFinanceAdapter(transport=_StaticTransport()).fetch(yahoo_request)
    assert yahoo_response.observations[0].adjustment is AdjustmentBasis.RAW_UNADJUSTED
    assert yahoo_response.observations[0].quality.session_state is SessionState.UNKNOWN

    fx_payload = json.dumps(
        {"date": "2026-01-02", "base": "EUR", "quote": "USD", "rate": 1.10}
    ).encode()
    fx_response = FrankfurterAdapter(transport=_StaticTransportFX(fx_payload)).fetch(
        MarketDataRequest(
            request_id="PHASE1-FX-PRECHECK",
            instrument_id="EUR/USD",
            listing_id="EUR/USD",
            provider_id="frankfurter.reference.fx",
            provider_symbol="EUR/USD",
            observation_types=(ObservationType.FX_REFERENCE,),
            granularity=Granularity.ONE_DAY,
            valuation_as_of=T0,
            knowledge_cutoff=T0,
        )
    )
    assert fx_response.observations[0].quality.session_state is SessionState.UNKNOWN


class _StaticTransportFX:
    def __init__(self, payload: bytes) -> None:
        self.payload = payload

    def get(self, url: str, *, params, headers) -> HttpResponse:  # type: ignore[no-untyped-def]
        return HttpResponse(200, {"content-type": "application/json"}, self.payload, url, T0)


def _validate(schema: dict[str, object], payload: object) -> None:
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER).validate(
        payload
    )


def test_phase1_jsonschema_positive_negative_and_real_cli_output() -> None:
    """Validate schema documents, positive fixtures, a negative fixture and real CLI JSON."""

    contract_dir = PROJECT_ROOT / "docs" / "contracts"
    fixture_dir = PROJECT_ROOT / "fixtures"
    corporate_schema = json.loads(
        (contract_dir / "m07_corporate_action.schema.json").read_text(encoding="utf-8")
    )
    processing_schema = json.loads(
        (contract_dir / "m07_processing_result.schema.json").read_text(encoding="utf-8")
    )
    reconciliation_schema = json.loads(
        (contract_dir / "m07_reconciliation.schema.json").read_text(encoding="utf-8")
    )
    fixture = json.loads(
        (fixture_dir / "m07" / "corporate_actions.json").read_text(encoding="utf-8")
    )
    for action in fixture["actions"]:
        _validate(corporate_schema, action)

    negative = json.loads(
        (fixture_dir / "m07" / "negative_corporate_action.json").read_text(encoding="utf-8")
    )
    with pytest.raises(ValidationError):
        _validate(corporate_schema, negative)

    result = CliRunner().invoke(
        app,
        [
            "corporate-actions",
            "demo",
            "--json",
        ],
    )
    assert result.exit_code == 0, result.stdout
    cli_payload = json.loads(result.stdout)
    for key in ("announced", "accrued", "paid", "split"):
        _validate(processing_schema, cli_payload[key])
    _validate(reconciliation_schema, cli_payload["reconciliation"])
    assert cli_payload["mode"] == "M07 / SYNTHETIC / OFFLINE"
    assert cli_payload["reconciliation"]["status"] == "PASS"
