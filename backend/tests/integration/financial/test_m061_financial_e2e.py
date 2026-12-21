"""Independent M06.1 financial proof across the public M03/M04/M05/M06 services.

This file is deliberately an integration consumer, not an orchestration feature.  The
small adapters below only translate M06 evidence into the already-public M04/M05
value objects; they do not add authority, submit orders from M06, or post from M05.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from hermes_capital.core.clock import FrozenClock
from hermes_capital.domain.common.identifiers import AccountId, ExperimentId, FundId
from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.market_data import (
    AdjustmentBasis,
    EligibilityScope,
    Granularity,
    MarketDataProvenance,
    MarketDataQuality,
    MarketDataRequest,
    ObservationType,
    ProviderMode,
    QuoteObservation,
    SessionState,
)
from hermes_capital.domain.market_data import KnowledgeMode as MarketKnowledgeMode
from hermes_capital.domain.money import Money
from hermes_capital.domain.orders import (
    BrokerReasonCode,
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
from hermes_capital.infrastructure.database.migrations import upgrade_database
from hermes_capital.infrastructure.market_database.migrations import upgrade_market_database
from hermes_capital.services.accounting import (
    AccountingContext,
    InitialCapitalCommand,
    LedgerService,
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
from hermes_capital.services.market_data import (
    M05MarketDataAdapter,
    default_market_service,
    qualify_for_m04,
)
from hermes_capital.services.valuation import (
    M03AccountingSnapshotAdapter,
    ValuationService,
    ValuationSnapshotStore,
)

PROJECT_ROOT = Path(__file__).parents[4]
CAPITAL = Decimal("10000")
INSTRUMENT_ID = "INSTRUMENT-E2E-0001"
LISTING_ID = "LISTING-E2E-XPAR-1"
SESSION_ID = "SYNTHETIC-XPAR-2026-01-02"
PROVIDER_ID = "synthetic.m06"
T0 = datetime(2026, 1, 2, 16, 21, 0, tzinfo=UTC)
T_OBSERVATION = datetime(2026, 1, 2, 16, 21, 2, tzinfo=UTC)
T_CORRECTION = datetime(2026, 1, 2, 16, 21, 3, tzinfo=UTC)


def _context(number: int) -> AccountingContext:
    suffix = f"{number:012d}"
    return AccountingContext(
        experiment_id=ExperimentId(f"EXPERIMENT-{suffix[:8]}-0000-4000-8000-{suffix}"),
        fund_id=FundId(f"FUND-{suffix[:8]}-0000-4000-8000-{suffix}"),
        account_id=AccountId(f"ACCOUNT-{suffix[:8]}-0000-4000-8000-{suffix}"),
        experiment_name="M06.1 independent financial integration",
        fund_name=f"M06.1 financial fund {number}",
        account_name=f"M06.1 financial account {number}",
        initial_capital=Money(CAPITAL, "EUR"),
    )


def _start_ledger(
    tmp_path: Path, name: str, number: int
) -> tuple[LedgerService, AccountingContext, FrozenClock, object]:
    database = tmp_path / name
    upgrade_database(PROJECT_ROOT, database)
    engine = create_sqlite_engine(database)
    clock = FrozenClock(T0)
    context = _context(number)
    ledger = LedgerService(engine, clock)
    ledger.register_context(context, created_at=T0)
    ledger.post_initial_capital(
        InitialCapitalCommand(context, Money(CAPITAL, "EUR"), T0, f"m061-capital-{number}")
    )
    return ledger, context, clock, engine


def _m06_quote(
    *,
    observation_id: str,
    value: str,
    event_at: datetime,
    available_at: datetime,
    execution_eligible: bool = True,
    observation_type: ObservationType = ObservationType.BID_ASK,
    session_state: SessionState = SessionState.OPEN,
) -> QuoteObservation:
    received_at = available_at
    provenance = MarketDataProvenance(
        provider_id=PROVIDER_ID,
        source="synthetic.integration.session",
        source_reference=observation_id,
        observed_at=event_at,
        available_at=available_at,
        received_at=received_at,
        ingested_at=received_at,
        system_available_at=received_at,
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
    return QuoteObservation(
        observation_id=observation_id,
        instrument_id=INSTRUMENT_ID,
        listing_id=LISTING_ID,
        provider_id=PROVIDER_ID,
        observation_type=observation_type,
        market_event_at=event_at,
        available_at=available_at,
        received_at=received_at,
        ingested_at=received_at,
        value=Decimal(value),
        currency="EUR",
        quote_unit="STANDARD",
        provenance=provenance,
        quality=quality,
        adjustment=AdjustmentBasis.RAW_UNADJUSTED,
        knowledge_mode=MarketKnowledgeMode.AS_KNOWN,
        session_id=SESSION_ID,
        bid=Decimal(value) - Decimal("0.01"),
        ask=Decimal(value),
    )


def _m06_close(
    *,
    observation_id: str,
    value: str,
    event_at: datetime,
    available_at: datetime,
    execution_eligible: bool = False,
    session_state: SessionState = SessionState.CLOSED,
) -> QuoteObservation:
    return _m06_quote(
        observation_id=observation_id,
        value=value,
        event_at=event_at,
        available_at=available_at,
        execution_eligible=execution_eligible,
        observation_type=ObservationType.CLOSE,
        session_state=session_state,
    )


def _m04_observation(
    selected: QuoteObservation, session: BrokerMarketSession
) -> BrokerMarketObservation:
    """The only M06→M04 adaptation: preserve evidence, identity and temporal fields."""

    assert selected.available_at is not None
    assert selected.currency is not None
    return BrokerMarketObservation(
        observation_id=f"m06-adapter:{selected.observation_id}:r{selected.revision}",
        instrument_id=selected.instrument_id,
        listing_id=selected.listing_id or "",
        source=f"m06:{selected.provider_id}",
        market_event_at=selected.market_event_at,
        available_at=selected.available_at,
        recorded_at=selected.system_available_at or selected.received_at,
        quote_currency=selected.currency,
        market_state=MarketState.OPEN,
        bid=selected.bid,
        ask=selected.ask,
        last=selected.value,
        data_quality=selected.quality.freshness.value,
        execution_mode=ExecutionMode.SYNTHETIC_QUOTE,
        session=session,
    )


def _execution_intent(context: AccountingContext, *, intent_id: str) -> OrderIntent:
    return OrderIntent(
        intent_id=intent_id,
        experiment_id=str(context.experiment_id),
        fund_id=str(context.fund_id),
        account_id=str(context.account_id),
        instrument_id=INSTRUMENT_ID,
        listing_id=LISTING_ID,
        side=OrderSide.BUY,
        order_type=OrderType.MARKET,
        quantity=Quantity.from_value("5"),
        settlement_currency="EUR",
        time_in_force=TimeInForce.DAY,
        decision_id="M061-INTEGRATION-DECISION-1",
        session_id=SESSION_ID,
        mandate_version_id="synthetic-mandate-v1",
        purpose="m061-financial-proof",
        decision_at=T0,
        requested_at=T_OBSERVATION,
        reservation_price=Money(Decimal("250"), "EUR"),
        idempotency_key=f"{intent_id}:submit",
    )


def _broker_context(context: AccountingContext) -> BrokerContext:
    return BrokerContext(accounting=context, mode="PAPER")


def _select(
    market_path: Path,
    clock: FrozenClock,
    *,
    request_id: str,
    observation_type: ObservationType,
    scope: EligibilityScope,
):
    market = default_market_service(market_path, now=clock.now())
    selection = market.select(
        MarketDataRequest(
            request_id=request_id,
            instrument_id=INSTRUMENT_ID,
            listing_id=LISTING_ID,
            provider_id=PROVIDER_ID,
            observation_types=(observation_type,),
            granularity=Granularity.TICK,
            valuation_as_of=clock.now(),
            knowledge_cutoff=clock.now(),
            knowledge_mode=MarketKnowledgeMode.AS_KNOWN,
            scope=scope,
        )
    )
    return market, selection


def test_m061_financial_end_to_end_isolated_and_restartable(tmp_path: Path) -> None:
    """Run T0–T13 with two migrated databases and no fabricated accounting result."""

    capital_path = tmp_path / "capital.sqlite3"
    market_path = tmp_path / "market.sqlite3"
    upgrade_market_database(market_path)
    ledger, context, clock, engine = _start_ledger(tmp_path, "capital.sqlite3", 61)
    broker_context = _broker_context(context)
    listing = ListingRule(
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
    broker_session = BrokerMarketSession(
        session_id=SESSION_ID,
        opens_at=datetime(2026, 1, 2, 16, 20, tzinfo=UTC),
        closes_at=datetime(2026, 1, 2, 16, 30, tzinfo=UTC),
    )
    broker = BrokerService(ledger, clock)
    broker.register_listing(listing)
    broker.register_session(broker_session)

    try:
        # T0–T1: the only capital fact is posted by M03 into capital.sqlite3.
        assert ledger.replay(str(context.fund_id)).cash(str(context.account_id), "EUR") == Money(
            CAPITAL, "EUR"
        )
        capital_before_m06 = ledger.replay(str(context.fund_id)).to_dict()
        transactions_before_m06 = len(ledger.transactions(str(context.fund_id)))
        reservation_events_before_m04 = ledger.reservation_events(str(context.fund_id))

        # T2–T4: M06 ingests and selects a qualified quote; M06 cannot mutate M03.
        clock.current = T_OBSERVATION
        market = default_market_service(market_path, now=clock.now())
        market.register_provider_catalog()
        initial_quote = _m06_quote(
            observation_id="M061-E2E-QUOTE-1",
            value="250",
            event_at=T_OBSERVATION,
            available_at=T_OBSERVATION,
        )
        clock.current = T_OBSERVATION
        ingestion = market.ingest(
            (initial_quote,),
            provider_id=PROVIDER_ID,
            request_id="REQ-M061-E2E-QUOTE",
            mode=ProviderMode.OFFLINE,
            reason="INTEGRATION_T2",
        )
        assert ingestion.status == "COMPLETE"
        assert ingestion.records[0].status == "INSERTED"
        duplicate_ingestion = market.ingest(
            (initial_quote,),
            provider_id=PROVIDER_ID,
            request_id="REQ-M061-E2E-QUOTE-REPLAY",
            mode=ProviderMode.OFFLINE,
            reason="INTEGRATION_T2_REPLAY",
        )
        assert duplicate_ingestion.records[0].status == "IDEMPOTENT"
        market_again, quote_selection = _select(
            market_path,
            clock,
            request_id="REQ-M061-E2E-QUOTE-SELECT",
            observation_type=ObservationType.BID_ASK,
            scope=EligibilityScope.EXECUTION,
        )
        assert quote_selection.eligible
        assert quote_selection.observation is not None
        assert quote_selection.observation.observation_id == initial_quote.observation_id
        qualification = qualify_for_m04(quote_selection)
        assert qualification.status == "ELIGIBLE"
        assert qualification.observation_id == initial_quote.observation_id
        assert ledger.replay(str(context.fund_id)).to_dict() == capital_before_m06
        assert len(ledger.transactions(str(context.fund_id))) == transactions_before_m06
        assert market_again.reconcile().status == "PASS"

        # T5–T7: M04 is the one service allowed to reserve and execute PAPER.
        selected_quote = quote_selection.observation
        assert isinstance(selected_quote, QuoteObservation)
        broker_observation = _m04_observation(selected_quote, broker_session)
        intent = _execution_intent(context, intent_id="M061-E2E-INTENT-1")
        submitted = broker.submit_order(SubmitOrderCommand(broker_context, intent, listing))
        submitted_replay = broker.submit_order(SubmitOrderCommand(broker_context, intent, listing))
        assert submitted.status.value == "OPEN"
        assert submitted_replay.idempotent_replay is True
        assert submitted_replay.order_id == submitted.order_id
        reservation_events_after_m04 = ledger.reservation_events(str(context.fund_id))
        assert sum(len(items) for items in reservation_events_after_m04.values()) > sum(
            len(items) for items in reservation_events_before_m04.values()
        )
        assert ledger.replay(str(context.fund_id)).reserved(
            str(context.account_id), "EUR"
        ) == Money(Decimal("1251.25"), "EUR")

        filled = broker.process_observation(
            ProcessObservationCommand(
                broker_context,
                submitted.order_id,
                broker_observation,
                idempotency_key="M061-E2E-FILL-1",
            )
        )
        assert filled.status.value == "FILLED"
        assert filled.execution_id is not None
        assert filled.accounting_transaction_id is not None
        executions = broker.list_executions(broker_context, order_id=submitted.order_id)
        assert len(executions) == 1
        execution = executions[0]
        assert Decimal(str(execution["filled_quantity_text"])) == Decimal("5")
        assert Decimal(str(execution["executed_unit_price_text"])) == Decimal("250")
        assert Decimal(str(execution["commission_text"])) == Decimal("1.25")
        assert execution["currency"] == "EUR"
        assert len(ledger.transactions(str(context.fund_id))) == transactions_before_m06 + 1

        # T8–T9: M03 facts are observed after M04's real fill; no values are injected.
        projection = ledger.replay(str(context.fund_id))
        cash = projection.cash(str(context.account_id), "EUR")
        position = projection.quantity(str(context.account_id), INSTRUMENT_ID, LISTING_ID)
        historical_cost = projection.cost(str(context.account_id), INSTRUMENT_ID, LISTING_ID)
        assert cash == Money(Decimal("8748.75"), "EUR")
        assert position == Quantity.from_value("5")
        assert historical_cost == Money(Decimal("1250"), "EUR")
        assert projection.expenses["5100"] == Decimal("1.25")
        assert ledger.reconcile(str(context.fund_id)).status.value == "PASS"
        assert broker.reconcile(broker_context)["status"] == "PASS"

        # T10–T11: M06 post-trade valuation observation, then read-only M05.
        clock.current = datetime(2026, 1, 2, 16, 25, tzinfo=UTC)
        post_market = default_market_service(market_path, now=clock.now())
        post_observation = _m06_close(
            observation_id="M061-E2E-CLOSE-1",
            value="275",
            event_at=clock.now(),
            available_at=clock.now(),
        )
        post_ingestion = post_market.ingest(
            (post_observation,),
            provider_id=PROVIDER_ID,
            request_id="REQ-M061-E2E-CLOSE",
            mode=ProviderMode.OFFLINE,
            reason="INTEGRATION_T10",
        )
        assert post_ingestion.status == "COMPLETE"
        _, post_selection = _select(
            market_path,
            clock,
            request_id="REQ-M061-E2E-CLOSE-SELECT",
            observation_type=ObservationType.CLOSE,
            scope=EligibilityScope.VALUATION,
        )
        assert post_selection.eligible
        assert post_selection.observation is not None
        price = M05MarketDataAdapter().price(post_selection)
        assert price.amount == Decimal("275")
        assert price.currency == "EUR"

        capital_before_m05 = ledger.replay(str(context.fund_id)).to_dict()
        transaction_count_before_m05 = len(ledger.transactions(str(context.fund_id)))
        accounting = M03AccountingSnapshotAdapter().snapshot(ledger, str(context.fund_id))
        assert accounting.accounting_revision == 3
        valuation = ValuationService().value(
            ValuationQuery(
                request_id="REQ-M061-E2E-NAV",
                experiment_id=str(context.experiment_id),
                fund_id=str(context.fund_id),
                valuation_as_of=clock.now(),
                knowledge_cutoff=clock.now(),
                generated_at=clock.now(),
                base_currency="EUR",
                knowledge_mode=ValuationKnowledgeMode.AS_KNOWN,
                correlation_id="M061-E2E",
            ),
            accounting,
            prices=(price,),
        )
        assert valuation.nav == Money(Decimal("10123.75"), "EUR")
        assert valuation.market_value == Money(Decimal("1375"), "EUR")
        assert valuation.carrying_value == Money(Decimal("1250"), "EUR")
        assert valuation.unrealized_result == Money(Decimal("125"), "EUR")
        assert valuation.realized_result == Money(Decimal("-1.25"), "EUR")
        assert valuation.total_result == Money(Decimal("123.75"), "EUR")
        assert valuation.simple_return == Decimal("0.012375")
        assert valuation.status.value == "COMPLETE"
        assert ledger.replay(str(context.fund_id)).to_dict() == capital_before_m05
        assert len(ledger.transactions(str(context.fund_id))) == transaction_count_before_m05

        store = ValuationSnapshotStore(engine)
        snapshot_id = store.persist(valuation, clock.now())
        assert store.persist(valuation, clock.now()) == snapshot_id
        persisted = store.get(snapshot_id)
        assert persisted is not None
        assert Decimal(str(persisted["nav_text"])) == Decimal("10123.75")
        assert ledger.replay(str(context.fund_id)).to_dict() == capital_before_m05

        # Historical correction proof on the same real position: 100 EUR -> 102 EUR.
        clock.current = T_OBSERVATION
        historical_market = default_market_service(market_path, now=clock.now())
        historical_price_observation = _m06_close(
            observation_id="M061-E2E-HISTORICAL-PRICE",
            value="100",
            event_at=T_OBSERVATION,
            available_at=T_OBSERVATION,
        )
        historical_ingestion = historical_market.ingest(
            (historical_price_observation,),
            provider_id=PROVIDER_ID,
            request_id="REQ-M061-E2E-HISTORICAL-100",
            mode=ProviderMode.OFFLINE,
            reason="INTEGRATION_HISTORICAL_AS_KNOWN",
        )
        assert historical_ingestion.records[0].revision == 1
        _, historical_selection = _select(
            market_path,
            clock,
            request_id="REQ-M061-E2E-HISTORICAL-AS-KNOWN-100",
            observation_type=ObservationType.CLOSE,
            scope=EligibilityScope.VALUATION,
        )
        assert historical_selection.eligible
        historical_price = M05MarketDataAdapter().price(historical_selection)
        historical_result = ValuationService().value(
            ValuationQuery(
                "REQ-M061-E2E-HISTORICAL-SNAPSHOT",
                str(context.experiment_id),
                str(context.fund_id),
                T_OBSERVATION,
                T_OBSERVATION,
                T_OBSERVATION,
                knowledge_mode=ValuationKnowledgeMode.AS_KNOWN,
            ),
            accounting,
            prices=(historical_price,),
        )
        assert historical_result.nav == Money(Decimal("9248.75"), "EUR")
        historical_snapshot_id = store.persist(historical_result, T_OBSERVATION)
        historical_payload = str(store.get(historical_snapshot_id)["result_json"])

        clock.current = T_CORRECTION
        corrected_market = default_market_service(market_path, now=clock.now())
        corrected_price_observation = _m06_close(
            observation_id="M061-E2E-HISTORICAL-PRICE",
            value="102",
            event_at=T_OBSERVATION,
            available_at=T_CORRECTION,
        )
        corrected_ingestion = corrected_market.ingest(
            (corrected_price_observation,),
            provider_id=PROVIDER_ID,
            request_id="REQ-M061-E2E-HISTORICAL-102",
            mode=ProviderMode.OFFLINE,
            reason="INTEGRATION_PROVIDER_CORRECTION",
        )
        assert corrected_ingestion.records[0].revision == 2
        _, corrected_selection = _select(
            market_path,
            clock,
            request_id="REQ-M061-E2E-HISTORICAL-AS-KNOWN-102",
            observation_type=ObservationType.CLOSE,
            scope=EligibilityScope.VALUATION,
        )
        assert corrected_selection.eligible
        corrected_price = M05MarketDataAdapter().price(corrected_selection)
        corrected_result = ValuationService().value(
            ValuationQuery(
                "REQ-M061-E2E-CORRECTED-CURRENT",
                str(context.experiment_id),
                str(context.fund_id),
                T_CORRECTION,
                T_CORRECTION,
                T_CORRECTION,
                knowledge_mode=ValuationKnowledgeMode.AS_KNOWN,
            ),
            accounting,
            prices=(corrected_price,),
        )
        assert corrected_result.nav == Money(Decimal("9258.75"), "EUR")
        assert str(store.get(historical_snapshot_id)["result_json"]) == historical_payload
        assert ledger.replay(str(context.fund_id)).to_dict() == capital_before_m05

        with pytest.raises(BrokerTerminalOrderError) as terminal_error:
            broker.process_observation(
                ProcessObservationCommand(
                    broker_context,
                    submitted.order_id,
                    broker_observation,
                    idempotency_key="M061-E2E-TERMINAL-RETRY",
                )
            )
        assert terminal_error.value.reason_code == BrokerReasonCode.ORDER_ALREADY_TERMINAL.value

        # T12–T13: restart both authorities and replay idempotently without a second fill.
        engine.dispose()
        reopened_engine = create_sqlite_engine(capital_path)
        try:
            reopened_clock = FrozenClock(clock.now())
            reopened_ledger = LedgerService(reopened_engine, reopened_clock)
            reopened_broker = BrokerService(reopened_ledger, reopened_clock)
            reopened_broker.register_listing(listing)
            reopened_broker.register_session(broker_session)
            reopened_context = _broker_context(context)
            replayed_fill = reopened_broker.process_observation(
                ProcessObservationCommand(
                    reopened_context,
                    submitted.order_id,
                    broker_observation,
                    idempotency_key="M061-E2E-FILL-1",
                )
            )
            assert replayed_fill.idempotent_replay is True
            assert (
                len(reopened_broker.list_executions(reopened_context, order_id=submitted.order_id))
                == 1
            )
            assert reopened_broker.reconcile(reopened_context)["status"] == "PASS"
            assert reopened_ledger.replay(str(context.fund_id)).cash(
                str(context.account_id), "EUR"
            ) == Money(Decimal("8748.75"), "EUR")
            assert ValuationSnapshotStore(reopened_engine).get(snapshot_id) is not None
        finally:
            reopened_engine.dispose()
    finally:
        if not getattr(engine, "_disposed", False):
            engine.dispose()


def test_m061_as_known_correction_preserves_historical_m05_snapshot(tmp_path: Path) -> None:
    """A 100→102 correction is append-only and cannot rewrite a saved M05 result."""

    market_path = tmp_path / "market.sqlite3"
    upgrade_market_database(market_path)
    ledger, context, clock, engine = _start_ledger(tmp_path, "capital.sqlite3", 62)
    try:
        clock.current = T_OBSERVATION
        market = default_market_service(market_path, now=clock.now())
        market.register_provider_catalog()
        historical = _m06_close(
            observation_id="M061-CORRECTION-PRICE",
            value="100",
            event_at=T_OBSERVATION,
            available_at=T_OBSERVATION,
        )
        first = market.ingest(
            (historical,),
            provider_id=PROVIDER_ID,
            request_id="REQ-M061-CORRECTION-1",
            mode=ProviderMode.OFFLINE,
            reason="CORRECTION_INITIAL",
        )
        assert first.records[0].revision == 1
        _, first_selection = _select(
            market_path,
            clock,
            request_id="REQ-M061-CORRECTION-AS-KNOWN-1",
            observation_type=ObservationType.CLOSE,
            scope=EligibilityScope.VALUATION,
        )
        assert first_selection.eligible
        assert first_selection.observation is not None
        assert first_selection.observation.value == Decimal("100")
        first_price = M05MarketDataAdapter().price(first_selection)
        accounting = M03AccountingSnapshotAdapter().snapshot(ledger, str(context.fund_id))
        first_result = ValuationService().value(
            ValuationQuery(
                "REQ-M061-HISTORICAL-SNAPSHOT",
                str(context.experiment_id),
                str(context.fund_id),
                T_OBSERVATION,
                T_OBSERVATION,
                T_OBSERVATION,
                knowledge_mode=ValuationKnowledgeMode.AS_KNOWN,
            ),
            accounting,
            prices=(first_price,),
        )
        assert first_result.nav == Money(CAPITAL, "EUR")
        store = ValuationSnapshotStore(engine)
        snapshot_id = store.persist(first_result, T_OBSERVATION)
        historical_payload = str(store.get(snapshot_id)["result_json"])

        clock.current = T_CORRECTION
        corrected = _m06_close(
            observation_id="M061-CORRECTION-PRICE",
            value="102",
            event_at=T_OBSERVATION,
            available_at=T_CORRECTION,
        )
        second = default_market_service(market_path, now=clock.now()).ingest(
            (corrected,),
            provider_id=PROVIDER_ID,
            request_id="REQ-M061-CORRECTION-2",
            mode=ProviderMode.OFFLINE,
            reason="CORRECTION_PROVIDER_UPDATE",
        )
        assert second.records[0].revision == 2
        _, corrected_selection = _select(
            market_path,
            clock,
            request_id="REQ-M061-CORRECTION-AS-KNOWN-2",
            observation_type=ObservationType.CLOSE,
            scope=EligibilityScope.VALUATION,
        )
        assert corrected_selection.eligible
        assert corrected_selection.observation is not None
        assert corrected_selection.observation.value == Decimal("102")
        corrected_price = M05MarketDataAdapter().price(corrected_selection)
        corrected_result = ValuationService().value(
            ValuationQuery(
                "REQ-M061-CORRECTED-CURRENT",
                str(context.experiment_id),
                str(context.fund_id),
                T_CORRECTION,
                T_CORRECTION,
                T_CORRECTION,
                knowledge_mode=ValuationKnowledgeMode.AS_KNOWN,
            ),
            accounting,
            prices=(corrected_price,),
        )
        assert corrected_result.nav == Money(CAPITAL, "EUR")
        assert str(store.get(snapshot_id)["result_json"]) == historical_payload
        assert len(ledger.transactions(str(context.fund_id))) == 1
    finally:
        engine.dispose()


def test_m061_refusals_and_m03_boundary_are_explicit(tmp_path: Path) -> None:
    """Future, closed, incompatible and terminal inputs never create a fill."""

    market_path = tmp_path / "market.sqlite3"
    upgrade_market_database(market_path)
    ledger, context, clock, engine = _start_ledger(tmp_path, "capital.sqlite3", 63)
    try:
        market = default_market_service(market_path, now=clock.now())
        market.register_provider_catalog()
        broker_context = _broker_context(context)
        listing = ListingRule(
            LISTING_ID,
            INSTRUMENT_ID,
            "EQUITY",
            "EUR",
            quantity_step=Decimal("1"),
            minimum_quantity=Decimal("1"),
            tick_size=Decimal("0.01"),
            fractional_allowed=False,
        )
        session = BrokerMarketSession(
            SESSION_ID,
            T0 - timedelta(minutes=1),
            T0 + timedelta(minutes=9),
        )
        broker = BrokerService(ledger, clock)
        broker.register_listing(listing)
        broker.register_session(session)

        # An M06 close is not an M04 execution qualification.
        close = _m06_close(
            observation_id="M061-REFUSAL-CLOSE",
            value="100",
            event_at=T0,
            available_at=T0,
        )
        market.ingest((close,), provider_id=PROVIDER_ID, mode=ProviderMode.OFFLINE)
        _, close_selection = _select(
            market_path,
            clock,
            request_id="REQ-M061-REFUSAL-CLOSE",
            observation_type=ObservationType.CLOSE,
            scope=EligibilityScope.VALUATION,
        )
        assert qualify_for_m04(close_selection).status == "REJECTED"

        # A future M06 event is quarantined and cannot be selected.
        future = _m06_close(
            observation_id="M061-REFUSAL-FUTURE",
            value="101",
            event_at=T0 + timedelta(minutes=1),
            available_at=T0 + timedelta(minutes=1),
        )
        future_ingestion = market.ingest(
            (future,), provider_id=PROVIDER_ID, mode=ProviderMode.OFFLINE
        )
        assert future_ingestion.status == "REJECTED"
        assert any(issue.code.value == "FUTURE_TIMESTAMP" for issue in future_ingestion.issues)

        # Listing and currency mismatches are rejected before any M03 reservation.
        before_incompatible = len(ledger.transactions(str(context.fund_id)))
        incompatible_listing = ListingRule(
            "LISTING-WRONG",
            INSTRUMENT_ID,
            "EQUITY",
            "EUR",
            quantity_step=Decimal("1"),
            minimum_quantity=Decimal("1"),
            tick_size=Decimal("0.01"),
            fractional_allowed=False,
        )
        with pytest.raises(BrokerValidationError) as listing_error:
            broker.submit_order(
                SubmitOrderCommand(
                    broker_context,
                    _execution_intent(context, intent_id="M061-REFUSAL-LISTING"),
                    incompatible_listing,
                )
            )
        assert listing_error.value.reason_code == BrokerReasonCode.UNKNOWN_LISTING.value
        bad_currency_intent = replace(
            _execution_intent(context, intent_id="M061-REFUSAL-CURRENCY"),
            settlement_currency="USD",
            reservation_price=Money(Decimal("250"), "USD"),
            idempotency_key="M061-REFUSAL-CURRENCY:submit",
        )
        with pytest.raises(BrokerValidationError) as currency_error:
            broker.submit_order(SubmitOrderCommand(broker_context, bad_currency_intent, listing))
        assert currency_error.value.reason_code == BrokerReasonCode.UNSUPPORTED_SETTLEMENT.value
        assert len(ledger.transactions(str(context.fund_id))) == before_incompatible

        # One accepted order exercises temporal refusals without fabricating a fill.
        intent = _execution_intent(context, intent_id="M061-REFUSAL-TEMPORAL")
        submitted = broker.submit_order(SubmitOrderCommand(broker_context, intent, listing))
        future_observation = BrokerMarketObservation(
            "M061-BROKER-FUTURE",
            INSTRUMENT_ID,
            LISTING_ID,
            "m06:synthetic.m06",
            T0,
            T0 + timedelta(seconds=1),
            T0 + timedelta(seconds=1),
            "EUR",
            session=session,
            bid=Decimal("249.99"),
            ask=Decimal("250"),
        )
        waiting_future = broker.process_observation(
            ProcessObservationCommand(
                broker_context, submitted.order_id, future_observation, idempotency_key="future"
            )
        )
        assert waiting_future.status.value == "PENDING_DATA"
        assert waiting_future.reason_code == BrokerReasonCode.MARKET_DATA_NOT_YET_AVAILABLE.value

        closed_observation = BrokerMarketObservation(
            "M061-BROKER-CLOSED",
            INSTRUMENT_ID,
            LISTING_ID,
            "m06:synthetic.m06",
            T0,
            T0,
            T0,
            "EUR",
            market_state=MarketState.CLOSED,
            session=session,
            bid=Decimal("249.99"),
            ask=Decimal("250"),
        )
        waiting_closed = broker.process_observation(
            ProcessObservationCommand(
                broker_context, submitted.order_id, closed_observation, idempotency_key="closed"
            )
        )
        assert waiting_closed.status.value == "PENDING_MARKET"
        assert waiting_closed.reason_code == BrokerReasonCode.MARKET_CLOSED.value

        stale_observation = BrokerMarketObservation(
            "M061-BROKER-STALE",
            INSTRUMENT_ID,
            LISTING_ID,
            "m06:synthetic.m06",
            T0,
            T0,
            T0,
            "EUR",
            data_quality="STALE",
            session=session,
            bid=Decimal("249.99"),
            ask=Decimal("250"),
        )
        waiting_stale = broker.process_observation(
            ProcessObservationCommand(
                broker_context, submitted.order_id, stale_observation, idempotency_key="stale"
            )
        )
        assert waiting_stale.status.value == "PENDING_DATA"
        assert waiting_stale.reason_code == BrokerReasonCode.MARKET_DATA_STALE.value
        broker.cancel_order(
            CancelOrderCommand(
                broker_context,
                submitted.order_id,
                "cancel-temporal",
                "cleanup after refusal proof",
            )
        )

        # A terminal order refuses another observation, and a refused call creates no execution.
        assert len(broker.list_executions(broker_context)) == 0
        assert broker.reconcile(broker_context)["status"] == "PASS"
        assert (
            ledger.replay(str(context.fund_id))
            .quantity(str(context.account_id), INSTRUMENT_ID, LISTING_ID)
            .is_zero
        )
        assert len(ledger.transactions(str(context.fund_id))) == 1
    finally:
        engine.dispose()
