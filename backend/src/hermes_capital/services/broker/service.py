"""Atomic, deterministic paper-broker application service for M04."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from hashlib import sha256
from typing import Any
from uuid import uuid4

from hermes_capital.core.clock import Clock
from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.common.time import ensure_aware_utc
from hermes_capital.domain.money import Money
from hermes_capital.domain.orders import (
    BrokerReasonCode,
    ListingRule,
    MarketObservation,
    MarketSession,
    MarketState,
    OrderIntent,
    OrderSide,
    OrderStatus,
    OrderType,
    TimeInForce,
)
from hermes_capital.infrastructure.database.decimal_codec import decimal_to_storage
from hermes_capital.infrastructure.repositories.broker_repository import BrokerRepository
from hermes_capital.services.accounting import (
    AcquisitionCommand,
    AdjustCashReservationCommand,
    AdjustPositionReservationCommand,
    CreateCashReservationCommand,
    CreatePositionReservationCommand,
    DisposalCommand,
    LedgerService,
)
from hermes_capital.services.broker.commands import (
    BrokerContext,
    BrokerPolicy,
    BrokerResult,
    CancelOrderCommand,
    ExpireOrderCommand,
    ProcessObservationCommand,
    SubmitOrderCommand,
)
from hermes_capital.services.broker.exceptions import (
    BrokerIdempotencyConflictError,
    BrokerMarketDataError,
    BrokerOrderNotFoundError,
    BrokerTerminalOrderError,
    BrokerValidationError,
)

_TERMINAL = {
    OrderStatus.FILLED.value,
    OrderStatus.CANCELLED.value,
    OrderStatus.EXPIRED.value,
    OrderStatus.REJECTED.value,
}
_ACTIVE = {
    OrderStatus.OPEN.value,
    OrderStatus.PARTIALLY_FILLED.value,
    OrderStatus.PENDING_MARKET.value,
    OrderStatus.PENDING_DATA.value,
}


def _timestamp(value: datetime) -> str:
    return ensure_aware_utc(value).isoformat().replace("+00:00", "Z")


def _parse_timestamp(value: str) -> datetime:
    return ensure_aware_utc(datetime.fromisoformat(value.replace("Z", "+00:00")))


def _parse_decimal(value: str | None) -> Decimal:
    return Decimal("0") if value is None else Decimal(value)


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid4()}"


class BrokerService:
    """Manage simulated orders while delegating every financial movement to M03."""

    def __init__(
        self,
        ledger: LedgerService,
        clock: Clock,
        *,
        policy: BrokerPolicy | None = None,
        failure_injector: Callable[[str], None] | None = None,
    ) -> None:
        self.ledger = ledger
        self.engine = ledger.engine
        self.clock = clock
        self.policy = policy or BrokerPolicy()
        self.failure_injector = failure_injector
        self._listings: dict[str, ListingRule] = {}
        self._sessions: dict[str, MarketSession] = {}

    def register_listing(self, listing: ListingRule) -> None:
        """Register a synthetic listing contract in this broker instance."""

        self._listings[listing.listing_id] = listing

    def register_session(self, session: MarketSession) -> None:
        """Register one explicit synthetic session used by DAY orders."""

        self._sessions[session.session_id] = session

    def submit_order(self, command: SubmitOrderCommand) -> BrokerResult:
        """Validate, reserve and persist one order atomically."""

        intent = command.intent
        listing = command.listing
        now = ensure_aware_utc(self.clock.now())
        self._validate_context(command.context, intent)
        self._validate_listing(intent, listing)
        self._validate_order_session(intent, now)
        payload_hash = self._payload_hash(
            {"intent": intent.normalized_payload(), "listing": self._listing_payload(listing)}
        )
        order_id = _new_id("ORDER")
        with self.ledger.atomic_write() as connection:
            repository = BrokerRepository(connection)
            replay = self._idempotent_result(
                repository,
                str(intent.fund_id),
                "SUBMIT",
                intent.idempotency_key,
                payload_hash,
            )
            if replay is not None:
                return replay
            if repository.order_by_intent(intent.intent_id) is not None:
                raise BrokerValidationError(
                    "Order intent has already been submitted",
                    reason_code=BrokerReasonCode.DUPLICATE_INTENT.value,
                )
            expires_at = self._expiration(intent, now)
            reservation_id = _new_id("RESERVATION")
            reservation_amount: Decimal | None = None
            reservation_quantity: Decimal | None = None
            if intent.side is OrderSide.BUY:
                reservation_amount = self._reserve_buy(
                    command.context,
                    intent,
                    listing,
                    reservation_id,
                    expires_at,
                )
            else:
                reservation_quantity = intent.quantity.value
                self.ledger.create_position_reservation(
                    CreatePositionReservationCommand(
                        command.context.accounting,
                        intent.instrument_id,
                        intent.listing_id,
                        intent.quantity,
                        now,
                        f"broker-submit-{intent.intent_id}",
                        f"broker:{order_id}:position-reservation",
                        reservation_id=reservation_id,
                        order_reference=order_id,
                        expiry_at=expires_at,
                    )
                )
            self._inject("after_reservation")
            values = self._order_values(
                order_id,
                command.context,
                intent,
                listing,
                now,
                expires_at,
                reservation_id,
                reservation_amount,
                reservation_quantity,
            )
            repository.insert_order(values)
            self._insert_event(
                repository,
                order_id=order_id,
                fund_id=intent.fund_id,
                event_type="ORDER_SUBMITTED",
                previous_status=None,
                new_status=OrderStatus.SUBMITTED.value,
                occurred_at=now,
                payload=intent.to_dict(),
                correlation_id=intent.intent_id,
            )
            self._insert_event(
                repository,
                order_id=order_id,
                fund_id=intent.fund_id,
                event_type="ORDER_VALIDATION_STARTED",
                previous_status=OrderStatus.SUBMITTED.value,
                new_status=OrderStatus.VALIDATING.value,
                occurred_at=now,
                payload={"listing_id": intent.listing_id},
                correlation_id=intent.intent_id,
            )
            self._insert_event(
                repository,
                order_id=order_id,
                fund_id=intent.fund_id,
                event_type="ORDER_ACCEPTED",
                previous_status=OrderStatus.VALIDATING.value,
                new_status=OrderStatus.ACCEPTED.value,
                occurred_at=now,
                payload={"reservation_id": reservation_id},
                correlation_id=intent.intent_id,
            )
            event = self._insert_event(
                repository,
                order_id=order_id,
                fund_id=intent.fund_id,
                event_type="ORDER_OPENED",
                previous_status=OrderStatus.ACCEPTED.value,
                new_status=OrderStatus.OPEN.value,
                occurred_at=now,
                payload={"expires_at": None if expires_at is None else _timestamp(expires_at)},
                correlation_id=intent.intent_id,
            )
            repository.update_order(
                {
                    "order_id": order_id,
                    "filled_quantity_text": "0",
                    "remaining_quantity_text": decimal_to_storage(intent.quantity.value),
                    "accepted_at": _timestamp(now),
                    "expires_at": None if expires_at is None else _timestamp(expires_at),
                    "closed_at": None,
                    "status": OrderStatus.OPEN.value,
                    "reservation_id": reservation_id,
                    "reservation_amount_text": (
                        None
                        if reservation_amount is None
                        else decimal_to_storage(reservation_amount)
                    ),
                    "reservation_quantity_text": (
                        None
                        if reservation_quantity is None
                        else decimal_to_storage(reservation_quantity)
                    ),
                    "rejection_code": None,
                    "cancellation_reason": None,
                    "last_event_sequence": event,
                }
            )
            result = BrokerResult(
                "SUBMIT",
                order_id,
                OrderStatus.OPEN,
                details={
                    "intent_id": intent.intent_id,
                    "reservation_id": reservation_id,
                    "reserved_cash": None
                    if reservation_amount is None
                    else str(reservation_amount),
                    "reserved_quantity": None
                    if reservation_quantity is None
                    else str(reservation_quantity),
                    "expires_at": None if expires_at is None else _timestamp(expires_at),
                },
            )
            self._store_idempotency(
                repository, intent.fund_id, "SUBMIT", intent.idempotency_key, payload_hash, result
            )
            return result

    def process_observation(self, command: ProcessObservationCommand) -> BrokerResult:
        """Process one post-acceptance synthetic observation and, if eligible, fill."""

        observation = command.observation
        now = ensure_aware_utc(self.clock.now())
        fill_key = command.idempotency_key or f"{command.order_id}:{observation.observation_id}"
        payload_hash = self._payload_hash(
            {
                "order_id": command.order_id,
                "observation": observation.to_dict(),
                "fill_quantity": None
                if command.fill_quantity is None
                else str(command.fill_quantity.value),
            }
        )
        with self.ledger.atomic_write() as connection:
            repository = BrokerRepository(connection)
            order = repository.order(command.order_id)
            if order is None:
                raise BrokerOrderNotFoundError("Order does not exist")
            self._validate_context_account(command.context, order)
            replay = self._idempotent_result(
                repository,
                str(order["fund_id"]),
                "FILL",
                fill_key,
                payload_hash,
            )
            if replay is not None:
                return replay
            if str(order["status"]) in _TERMINAL:
                raise BrokerTerminalOrderError(
                    "A terminal order cannot be filled",
                    reason_code=BrokerReasonCode.ORDER_ALREADY_TERMINAL.value,
                )
            submitted_intent = repository.submitted_intent(command.order_id)
            self._validate_observation_identity(order, observation, submitted_intent)
            stored_observation = repository.observation(observation.observation_id)
            if stored_observation is None:
                repository.insert_observation(self._observation_values(observation, now))
                consumed = Decimal("0")
            else:
                consumed = _parse_decimal(str(stored_observation["consumed_liquidity_text"]))
                if (
                    repository.one(
                        """
                        SELECT execution_id
                        FROM broker_executions
                        WHERE order_id = :order_id AND observation_id = :observation_id
                        """,
                        {
                            "order_id": command.order_id,
                            "observation_id": observation.observation_id,
                        },
                    )
                    is not None
                ):
                    raise BrokerValidationError(
                        "The same observation cannot fill the same order twice",
                        reason_code=BrokerReasonCode.DUPLICATE_INTENT.value,
                    )
            accepted_at = _parse_timestamp(str(order["accepted_at"]))
            eligible_at = accepted_at + self.policy.execution_latency
            if (
                observation.available_at > now
                or observation.market_event_at > now
                or observation.recorded_at > now
            ):
                return self._record_waiting(
                    repository,
                    order,
                    command.context,
                    fill_key,
                    payload_hash,
                    "ORDER_WAITING_DATA",
                    OrderStatus.PENDING_DATA,
                    BrokerReasonCode.MARKET_DATA_NOT_YET_AVAILABLE,
                    now,
                )
            if observation.session is not None and not observation.session.is_open_at(now):
                return self._record_waiting(
                    repository,
                    order,
                    command.context,
                    fill_key,
                    payload_hash,
                    "ORDER_WAITING_MARKET",
                    OrderStatus.PENDING_MARKET,
                    BrokerReasonCode.MARKET_CLOSED,
                    now,
                )
            if observation.market_state in {
                MarketState.CLOSED,
                MarketState.PRE_MARKET,
                MarketState.POST_MARKET,
            }:
                return self._record_waiting(
                    repository,
                    order,
                    command.context,
                    fill_key,
                    payload_hash,
                    "ORDER_WAITING_MARKET",
                    OrderStatus.PENDING_MARKET,
                    BrokerReasonCode.MARKET_CLOSED,
                    now,
                )
            if observation.market_state is MarketState.HALTED:
                return self._record_waiting(
                    repository,
                    order,
                    command.context,
                    fill_key,
                    payload_hash,
                    "ORDER_WAITING_MARKET",
                    OrderStatus.PENDING_MARKET,
                    BrokerReasonCode.MARKET_HALTED,
                    now,
                )
            if now - observation.market_event_at > self.policy.maximum_observation_age:
                return self._record_waiting(
                    repository,
                    order,
                    command.context,
                    fill_key,
                    payload_hash,
                    "ORDER_WAITING_DATA",
                    OrderStatus.PENDING_DATA,
                    BrokerReasonCode.MARKET_DATA_STALE,
                    now,
                )
            if not observation.admissible_at(now, eligible_at):
                reason = (
                    BrokerReasonCode.MARKET_DATA_STALE
                    if observation.data_quality in {"STALE", "INVALID", "MISSING"}
                    else BrokerReasonCode.MARKET_DATA_NOT_YET_AVAILABLE
                )
                return self._record_waiting(
                    repository,
                    order,
                    command.context,
                    fill_key,
                    payload_hash,
                    "ORDER_WAITING_DATA",
                    OrderStatus.PENDING_DATA,
                    reason,
                    now,
                )
            price, reference, spread_status = self._execution_price(order, observation)
            price = self._apply_slippage_and_tick(price, order, command.context, observation)
            limit = (
                _parse_decimal(str(order["limit_price_text"]))
                if order["limit_price_text"]
                else None
            )
            if limit is not None:
                if str(order["side"]) == OrderSide.BUY.value and price > limit:
                    return self._record_waiting(
                        repository,
                        order,
                        command.context,
                        fill_key,
                        payload_hash,
                        "ORDER_LIMIT_NOT_MET",
                        OrderStatus.OPEN,
                        BrokerReasonCode.PRICE_LIMIT_NOT_MET,
                        now,
                    )
                if str(order["side"]) == OrderSide.SELL.value and price < limit:
                    return self._record_waiting(
                        repository,
                        order,
                        command.context,
                        fill_key,
                        payload_hash,
                        "ORDER_LIMIT_NOT_MET",
                        OrderStatus.OPEN,
                        BrokerReasonCode.PRICE_LIMIT_NOT_MET,
                        now,
                    )
            remaining = _parse_decimal(str(order["remaining_quantity_text"]))
            fill_quantity = (
                command.fill_quantity.value if command.fill_quantity is not None else remaining
            )
            if observation.liquidity is not None:
                available_liquidity = observation.liquidity.value - consumed
                if available_liquidity <= 0:
                    return self._record_waiting(
                        repository,
                        order,
                        command.context,
                        fill_key,
                        payload_hash,
                        "ORDER_WAITING_DATA",
                        OrderStatus.OPEN,
                        BrokerReasonCode.NO_SUPPORTED_LIQUIDITY,
                        now,
                    )
                fill_quantity = min(fill_quantity, available_liquidity)
            if fill_quantity <= 0 or fill_quantity > remaining:
                raise BrokerValidationError(
                    "Fill quantity is outside the remaining order quantity",
                    reason_code=BrokerReasonCode.INVALID_QUANTITY.value,
                )
            self._validate_resource_currency(order, observation)
            gross = price * fill_quantity
            commission = self.policy.commission(
                Money(gross, str(order["settlement_currency"])),
                str(order["instrument_class"]) if "instrument_class" in order else "EQUITY",
            )
            execution_id = self._execution_id(
                command.order_id, observation.observation_id, int(order["last_event_sequence"]) + 1
            )
            self._inject("before_accounting")
            if str(order["side"]) == OrderSide.BUY.value:
                accounting = self.ledger.apply_acquisition(
                    AcquisitionCommand(
                        command.context.accounting,
                        execution_id,
                        str(order["instrument_id"]),
                        str(order["listing_id"]),
                        self._instrument_class(command.context, order),
                        Quantity(fill_quantity),
                        Money(price, str(order["settlement_currency"])),
                        Money(gross, str(order["settlement_currency"])),
                        commission,
                        observation.market_event_at,
                        f"broker-accounting-{execution_id}",
                        f"broker:{order['order_id']}:acquisition:{execution_id}",
                        accounting_consideration=Money(gross, "EUR"),
                        reservation_id=str(order["reservation_id"]),
                        correlation_id=str(order["order_id"]),
                        order_reference=str(order["order_id"]),
                        fx_observation_reference="synthetic-broker-eur",
                    )
                )
            else:
                accounting = self.ledger.apply_disposal(
                    DisposalCommand(
                        command.context.accounting,
                        execution_id,
                        str(order["instrument_id"]),
                        str(order["listing_id"]),
                        self._instrument_class(command.context, order),
                        Quantity(fill_quantity),
                        Money(price, str(order["settlement_currency"])),
                        Money(gross, str(order["settlement_currency"])),
                        commission,
                        observation.market_event_at,
                        f"broker-accounting-{execution_id}",
                        f"broker:{order['order_id']}:disposal:{execution_id}",
                        accounting_consideration=Money(gross, "EUR"),
                        reservation_id=str(order["reservation_id"]),
                        correlation_id=str(order["order_id"]),
                        order_reference=str(order["order_id"]),
                        fx_observation_reference="synthetic-broker-eur",
                    )
                )
            self._inject("after_accounting")
            new_filled = _parse_decimal(str(order["filled_quantity_text"])) + fill_quantity
            new_remaining = remaining - fill_quantity
            new_status = OrderStatus.FILLED if new_remaining == 0 else OrderStatus.PARTIALLY_FILLED
            reservation_amount = self._adjust_buy_reservation(
                repository,
                command.context,
                order,
                new_remaining,
                gross + commission.amount,
                now,
                execution_id,
            )
            reservation_quantity = (
                max(
                    _parse_decimal(str(order["reservation_quantity_text"])) - fill_quantity,
                    Decimal("0"),
                )
                if order["reservation_quantity_text"] is not None
                else None
            )
            self._inject("after_reservation_consumption")
            fill_sequence = int(order["last_event_sequence"]) + 1
            repository.insert_execution(
                {
                    "execution_id": execution_id,
                    "order_id": order["order_id"],
                    "fund_id": order["fund_id"],
                    "fill_sequence": fill_sequence,
                    "filled_quantity_text": decimal_to_storage(fill_quantity),
                    "executed_unit_price_text": decimal_to_storage(price),
                    "gross_consideration_text": decimal_to_storage(gross),
                    "commission_text": decimal_to_storage(commission.amount),
                    "currency": order["settlement_currency"],
                    "observation_id": observation.observation_id,
                    "market_event_at": _timestamp(observation.market_event_at),
                    "processed_at": _timestamp(now),
                    "accounting_transaction_id": accounting.transaction_id
                    or accounting.result_reference,
                    "reservation_movement_reference": str(order["reservation_id"]),
                    "execution_policy_version": command.context.execution_policy_version,
                    "fee_policy_version": command.context.fee_policy_version,
                    "status": "COMMITTED",
                }
            )
            repository.insert_evidence(
                self._evidence_values(
                    execution_id,
                    observation,
                    accepted_at,
                    eligible_at,
                    now,
                    reference,
                    price,
                    str(order["side"]),
                    spread_status,
                )
            )
            if observation.liquidity is not None:
                repository.update_observation_consumed(
                    observation.observation_id,
                    decimal_to_storage(consumed + fill_quantity),
                )
            event_sequence = self._insert_event(
                repository,
                order_id=order["order_id"],
                fund_id=order["fund_id"],
                event_type="ORDER_FILLED"
                if new_status is OrderStatus.FILLED
                else "ORDER_PARTIALLY_FILLED",
                previous_status=order["status"],
                new_status=new_status.value,
                occurred_at=now,
                payload={
                    "execution_id": execution_id,
                    "filled_quantity": str(fill_quantity),
                    "remaining_quantity": str(new_remaining),
                    "price": str(price),
                    "commission": str(commission.amount),
                },
                correlation_id=order["order_id"],
            )
            repository.update_order(
                {
                    "order_id": order["order_id"],
                    "filled_quantity_text": decimal_to_storage(new_filled),
                    "remaining_quantity_text": decimal_to_storage(new_remaining),
                    "accepted_at": order["accepted_at"],
                    "expires_at": order["expires_at"],
                    "closed_at": _timestamp(now) if new_status is OrderStatus.FILLED else None,
                    "status": new_status.value,
                    "reservation_id": order["reservation_id"],
                    "reservation_amount_text": None
                    if reservation_amount is None
                    else decimal_to_storage(reservation_amount),
                    "reservation_quantity_text": None
                    if reservation_quantity is None
                    else decimal_to_storage(reservation_quantity),
                    "rejection_code": None,
                    "cancellation_reason": None,
                    "last_event_sequence": event_sequence,
                }
            )
            result = BrokerResult(
                "FILL",
                order["order_id"],
                new_status,
                execution_id=execution_id,
                accounting_transaction_id=accounting.transaction_id,
                details={
                    "filled_quantity": str(fill_quantity),
                    "remaining_quantity": str(new_remaining),
                    "executed_unit_price": str(price),
                    "reference_price": str(reference),
                    "bid": None if observation.bid is None else str(observation.bid),
                    "ask": None if observation.ask is None else str(observation.ask),
                    "spread": None if observation.spread() is None else str(observation.spread()),
                    "slippage_ratio": str(
                        self._actual_slippage_ratio(reference, price, str(order["side"]))
                    ),
                    "gross_consideration": str(gross),
                    "commission": str(commission.amount),
                    "observation_id": observation.observation_id,
                },
            )
            self._store_idempotency(
                repository, order["fund_id"], "FILL", fill_key, payload_hash, result
            )
            return result

    def cancel_order(self, command: CancelOrderCommand) -> BrokerResult:
        return self._close_order(
            command.context, command.order_id, command.idempotency_key, "CANCEL", command.reason
        )

    def expire_order(self, command: ExpireOrderCommand) -> BrokerResult:
        return self._close_order(
            command.context, command.order_id, command.idempotency_key, "EXPIRE", command.reason
        )

    def recover_expired(self, context: BrokerContext) -> list[BrokerResult]:
        """Expire overdue active orders without replaying stale market data."""

        now = ensure_aware_utc(self.clock.now())
        with self.engine.connect() as connection:
            repository = BrokerRepository(connection)
            rows = repository.orders(str(context.accounting.fund_id))
        results: list[BrokerResult] = []
        for row in rows:
            if (
                row["status"] in _ACTIVE
                and row["expires_at"] is not None
                and _parse_timestamp(str(row["expires_at"])) <= now
            ):
                results.append(
                    self.expire_order(
                        ExpireOrderCommand(
                            context,
                            str(row["order_id"]),
                            f"recovery-expire-{row['order_id']}-{_timestamp(now)}",
                        )
                    )
                )
        return results

    def get_order(self, order_id: str) -> dict[str, Any] | None:
        with self.engine.connect() as connection:
            return BrokerRepository(connection).order(order_id)

    def list_orders(
        self, context: BrokerContext, *, status: str | None = None
    ) -> list[dict[str, Any]]:
        with self.engine.connect() as connection:
            return BrokerRepository(connection).orders(str(context.accounting.fund_id), status)

    def list_executions(
        self, context: BrokerContext, *, order_id: str | None = None
    ) -> list[dict[str, Any]]:
        with self.engine.connect() as connection:
            return BrokerRepository(connection).executions(
                order_id, str(context.accounting.fund_id)
            )

    def order_history(self, order_id: str) -> list[dict[str, Any]]:
        with self.engine.connect() as connection:
            return BrokerRepository(connection).events(order_id)

    def reconcile(self, context: BrokerContext) -> dict[str, Any]:
        """Return broker/accounting consistency checks without repairing data."""

        fund_id = str(context.accounting.fund_id)
        with self.engine.connect() as connection:
            repository = BrokerRepository(connection)
            orders = repository.orders(fund_id)
            executions = repository.executions(fund_id=fund_id)
            orphaned: list[str] = []
            executed_by_order: dict[str, Decimal] = {}
            for execution in executions:
                order_id = str(execution["order_id"])
                executed_by_order[order_id] = executed_by_order.get(
                    order_id, Decimal("0")
                ) + _parse_decimal(str(execution["filled_quantity_text"]))
                row = repository.one(
                    """
                    SELECT transaction_id
                    FROM journal_transactions
                    WHERE transaction_id = :transaction_id AND fund_id = :fund_id
                    """,
                    {"transaction_id": execution["accounting_transaction_id"], "fund_id": fund_id},
                )
                if row is None:
                    orphaned.append(str(execution["execution_id"]))
            violations: list[str] = []
            for order in orders:
                requested = _parse_decimal(str(order["requested_quantity_text"]))
                filled = _parse_decimal(str(order["filled_quantity_text"]))
                remaining = _parse_decimal(str(order["remaining_quantity_text"]))
                if filled + remaining != requested:
                    violations.append(f"quantity:{order['order_id']}")
                if executed_by_order.get(str(order["order_id"]), Decimal("0")) != filled:
                    violations.append(f"executions:{order['order_id']}")
                if (
                    order["status"] in _TERMINAL
                    and order["reservation_id"] is not None
                    and (
                        _parse_decimal(order["reservation_amount_text"]) != 0
                        or _parse_decimal(order["reservation_quantity_text"]) != 0
                    )
                ):
                    violations.append(f"reservation:{order['order_id']}")
            ledger_report = self.ledger.reconcile(fund_id)
            status = (
                "FAIL" if orphaned or violations or ledger_report.status.value != "PASS" else "PASS"
            )
            return {
                "fund_id": fund_id,
                "status": status,
                "ledger_status": ledger_report.status.value,
                "orders": len(orders),
                "executions": len(executions),
                "orphaned_executions": orphaned,
                "violations": violations,
            }

    def replay_order(self, order_id: str) -> dict[str, Any]:
        """Return the mutable projection plus its immutable event history."""

        with self.engine.connect() as connection:
            repository = BrokerRepository(connection)
            order = repository.order(order_id)
            if order is None:
                raise BrokerOrderNotFoundError("Order does not exist")
            return {
                "order": order,
                "events": repository.events(order_id),
                "executions": repository.executions(order_id),
            }

    def _close_order(
        self,
        context: BrokerContext,
        order_id: str,
        idempotency_key: str,
        operation: str,
        reason: str,
    ) -> BrokerResult:
        now = ensure_aware_utc(self.clock.now())
        payload_hash = self._payload_hash(
            {"order_id": order_id, "reason": reason, "operation": operation}
        )
        with self.ledger.atomic_write() as connection:
            repository = BrokerRepository(connection)
            order = repository.order(order_id)
            if order is None:
                raise BrokerOrderNotFoundError("Order does not exist")
            self._validate_context_account(context, order)
            replay = self._idempotent_result(
                repository, order["fund_id"], operation, idempotency_key, payload_hash
            )
            if replay is not None:
                return replay
            if order["status"] in _TERMINAL:
                raise BrokerTerminalOrderError(
                    "Only an active order can be cancelled or expired",
                    reason_code=BrokerReasonCode.ORDER_ALREADY_TERMINAL.value,
                )
            remaining = _parse_decimal(str(order["remaining_quantity_text"]))
            if order["reservation_id"] is not None:
                if order["side"] == OrderSide.BUY.value:
                    amount = _parse_decimal(str(order["reservation_amount_text"] or "0"))
                    if amount > 0:
                        self.ledger.adjust_cash_reservation(
                            AdjustCashReservationCommand(
                                context.accounting,
                                str(order["reservation_id"]),
                                Money(amount, str(order["settlement_currency"])),
                                "RELEASE",
                                now,
                                f"broker-{operation.lower()}-{order_id}",
                                f"broker:{order_id}:{operation.lower()}:release",
                                order_reference=order_id,
                            )
                        )
                else:
                    if remaining > 0:
                        self.ledger.adjust_position_reservation(
                            AdjustPositionReservationCommand(
                                context.accounting,
                                str(order["reservation_id"]),
                                Quantity(remaining),
                                "RELEASE",
                                now,
                                f"broker-{operation.lower()}-{order_id}",
                                f"broker:{order_id}:{operation.lower()}:release",
                                order_reference=order_id,
                            )
                        )
            new_status = OrderStatus.CANCELLED if operation == "CANCEL" else OrderStatus.EXPIRED
            event_sequence = self._insert_event(
                repository,
                order_id=order_id,
                fund_id=order["fund_id"],
                event_type="ORDER_CANCELLED"
                if new_status is OrderStatus.CANCELLED
                else "ORDER_EXPIRED",
                previous_status=order["status"],
                new_status=new_status.value,
                occurred_at=now,
                reason_code=reason,
                payload={"reason": reason, "released_quantity": str(remaining)},
                correlation_id=order_id,
            )
            repository.update_order(
                {
                    "order_id": order_id,
                    "filled_quantity_text": order["filled_quantity_text"],
                    "remaining_quantity_text": order["remaining_quantity_text"],
                    "accepted_at": order["accepted_at"],
                    "expires_at": order["expires_at"],
                    "closed_at": _timestamp(now),
                    "status": new_status.value,
                    "reservation_id": order["reservation_id"],
                    "reservation_amount_text": "0",
                    "reservation_quantity_text": "0",
                    "rejection_code": None,
                    "cancellation_reason": reason,
                    "last_event_sequence": event_sequence,
                }
            )
            result = BrokerResult(operation, order_id, new_status, details={"reason": reason})
            self._store_idempotency(
                repository, order["fund_id"], operation, idempotency_key, payload_hash, result
            )
            return result

    def _reserve_buy(
        self,
        context: BrokerContext,
        intent: OrderIntent,
        listing: ListingRule,
        reservation_id: str,
        expires_at: datetime | None,
    ) -> Decimal:
        if intent.settlement_currency != "EUR":
            raise BrokerValidationError(
                "M04 V1 supports EUR settlement only; native FX settlement is future scope",
                reason_code=BrokerReasonCode.UNSUPPORTED_SETTLEMENT.value,
            )
        ceiling = (
            intent.limit_price if intent.order_type is OrderType.LIMIT else intent.reservation_price
        )
        if ceiling is None:
            raise BrokerValidationError(
                "A market buy requires an explicit reservation price",
                reason_code=BrokerReasonCode.RESERVATION_PRICE_MISSING.value,
            )
        gross = ceiling.amount * intent.quantity.value
        reserve_gross = gross * (Decimal("1") + self.policy.slippage_ratio)
        fee = self.policy.commission(
            Money(reserve_gross, intent.settlement_currency), listing.instrument_class
        )
        required = reserve_gross + fee.amount
        if self.policy.reservation_buffer:
            required += reserve_gross * self.policy.reservation_buffer
        self.ledger.create_cash_reservation(
            CreateCashReservationCommand(
                context.accounting,
                Money(required, intent.settlement_currency),
                ensure_aware_utc(self.clock.now()),
                f"broker-submit-{intent.intent_id}",
                f"broker:{reservation_id}:cash",
                reservation_id=reservation_id,
                order_reference=intent.intent_id,
                expiry_at=expires_at,
            )
        )
        return required

    def _validate_order_session(self, intent: OrderIntent, now: datetime) -> None:
        if intent.time_in_force is TimeInForce.DAY and intent.session_id is None:
            raise BrokerValidationError(
                "DAY orders require an explicit synthetic market session",
                reason_code=BrokerReasonCode.INVALID_EXPIRATION.value,
            )
        if intent.session_id is not None and intent.session_id not in self._sessions:
            raise BrokerValidationError(
                "The referenced synthetic market session is not registered",
                reason_code=BrokerReasonCode.MARKET_DATA_MISSING.value,
            )
        session = None if intent.session_id is None else self._sessions[intent.session_id]
        if session is not None and session.closes_at <= now:
            raise BrokerValidationError(
                "The referenced market session is already closed",
                reason_code=BrokerReasonCode.MARKET_CLOSED.value,
            )

    def _expiration(self, intent: OrderIntent, now: datetime) -> datetime | None:
        if intent.time_in_force is TimeInForce.DAY:
            assert intent.session_id is not None
            return self._sessions[intent.session_id].closes_at
        if intent.time_in_force is TimeInForce.GOOD_TILL_DATE:
            if intent.expires_at is None:
                raise BrokerValidationError(
                    "GTD requires a future expiration",
                    reason_code=BrokerReasonCode.INVALID_EXPIRATION.value,
                )
            if intent.expires_at <= now:
                raise BrokerValidationError(
                    "Order expiration must be in the future",
                    reason_code=BrokerReasonCode.INVALID_EXPIRATION.value,
                )
            return intent.expires_at
        if intent.time_in_force is TimeInForce.GOOD_TILL_CANCELLED:
            return now + self.policy.maximum_gtc_lifetime
        return None

    @staticmethod
    def _validate_context(context: BrokerContext, intent: OrderIntent) -> None:
        if (
            str(context.accounting.fund_id) != intent.fund_id
            or str(context.accounting.account_id) != intent.account_id
        ):
            raise BrokerValidationError(
                "Order context does not match the authorized accounting fund/account",
                reason_code=BrokerReasonCode.INVALID_ORDER.value,
            )
        if intent.experiment_id != str(context.accounting.experiment_id):
            raise BrokerValidationError(
                "Order experiment context does not match",
                reason_code=BrokerReasonCode.INVALID_ORDER.value,
            )

    @staticmethod
    def _validate_context_account(context: BrokerContext, order: dict[str, Any]) -> None:
        if str(context.accounting.fund_id) != str(order["fund_id"]) or str(
            context.accounting.account_id
        ) != str(order["account_id"]):
            raise BrokerValidationError(
                "Broker context does not own the order",
                reason_code=BrokerReasonCode.INVALID_ORDER.value,
            )

    def _validate_listing(self, intent: OrderIntent, listing: ListingRule) -> None:
        if listing.listing_id != intent.listing_id or listing.instrument_id != intent.instrument_id:
            raise BrokerValidationError(
                "Listing and instrument identity do not match",
                reason_code=BrokerReasonCode.UNKNOWN_LISTING.value,
            )
        if not listing.active:
            raise BrokerValidationError(
                "Listing is not active", reason_code=BrokerReasonCode.LISTING_INACTIVE.value
            )
        if intent.settlement_currency != listing.settlement_currency:
            raise BrokerValidationError(
                "Settlement currency does not match listing",
                reason_code=BrokerReasonCode.UNSUPPORTED_SETTLEMENT.value,
            )
        try:
            listing.validate_quantity(intent.quantity)
        except ValueError as exc:
            raise BrokerValidationError(
                str(exc), reason_code=BrokerReasonCode.INVALID_QUANTITY.value
            ) from exc
        if intent.order_type is OrderType.LIMIT:
            assert intent.limit_price is not None
            quotient = intent.limit_price.amount / listing.tick_size
            if quotient != quotient.to_integral_value():
                raise BrokerValidationError(
                    "Limit price does not match the listing tick",
                    reason_code=BrokerReasonCode.INVALID_LIMIT_PRICE.value,
                )
        if intent.time_in_force is TimeInForce.GOOD_TILL_DATE and intent.expires_at is None:
            raise BrokerValidationError(
                "GTD expiration is required", reason_code=BrokerReasonCode.INVALID_EXPIRATION.value
            )

    @staticmethod
    def _listing_payload(listing: ListingRule) -> dict[str, Any]:
        return {
            "listing_id": listing.listing_id,
            "instrument_id": listing.instrument_id,
            "instrument_class": listing.instrument_class,
            "settlement_currency": listing.settlement_currency,
            "quantity_step": str(listing.quantity_step),
            "minimum_quantity": str(listing.minimum_quantity),
            "tick_size": str(listing.tick_size),
            "fractional_allowed": listing.fractional_allowed,
            "active": listing.active,
            "market_state": listing.market_state.value,
        }

    def _order_values(
        self,
        order_id: str,
        context: BrokerContext,
        intent: OrderIntent,
        listing: ListingRule,
        now: datetime,
        expires_at: datetime | None,
        reservation_id: str,
        reservation_amount: Decimal | None,
        reservation_quantity: Decimal | None,
    ) -> dict[str, Any]:
        ceiling = intent.limit_price or intent.reservation_price
        return {
            "order_id": order_id,
            "intent_id": intent.intent_id,
            "experiment_id": intent.experiment_id,
            "fund_id": intent.fund_id,
            "account_id": intent.account_id,
            "instrument_id": intent.instrument_id,
            "listing_id": intent.listing_id,
            "instrument_class": listing.instrument_class,
            "side": intent.side.value,
            "order_type": intent.order_type.value,
            "requested_quantity_text": decimal_to_storage(intent.quantity.value),
            "filled_quantity_text": "0",
            "remaining_quantity_text": decimal_to_storage(intent.quantity.value),
            "limit_price_text": None
            if intent.limit_price is None
            else decimal_to_storage(intent.limit_price.amount),
            "reservation_price_text": None
            if ceiling is None
            else decimal_to_storage(ceiling.amount),
            "settlement_currency": intent.settlement_currency,
            "time_in_force": intent.time_in_force.value,
            "created_at": _timestamp(now),
            "submitted_at": _timestamp(intent.requested_at or now),
            "accepted_at": None,
            "expires_at": None if expires_at is None else _timestamp(expires_at),
            "closed_at": None,
            "status": OrderStatus.SUBMITTED.value,
            "decision_reference": intent.decision_id,
            "mandate_version_reference": intent.mandate_version_id,
            "broker_policy_version": context.broker_policy_version,
            "execution_policy_version": context.execution_policy_version,
            "fee_policy_version": context.fee_policy_version,
            "reservation_id": reservation_id,
            "reservation_amount_text": None
            if reservation_amount is None
            else decimal_to_storage(reservation_amount),
            "reservation_quantity_text": None
            if reservation_quantity is None
            else decimal_to_storage(reservation_quantity),
            "rejection_code": None,
            "cancellation_reason": None,
            "idempotency_key": intent.idempotency_key,
            "execution_mode": intent.execution_mode.value,
            "last_event_sequence": 0,
        }

    def _adjust_buy_reservation(
        self,
        repository: BrokerRepository,
        context: BrokerContext,
        order: dict[str, Any],
        remaining: Decimal,
        actual_total: Decimal,
        now: datetime,
        execution_id: str,
    ) -> Decimal | None:
        if order["side"] != OrderSide.BUY.value or order["reservation_amount_text"] is None:
            return None if order["side"] == OrderSide.BUY.value else None
        current = _parse_decimal(str(order["reservation_amount_text"]))
        ceiling = _parse_decimal(str(order["reservation_price_text"]))
        instrument_class = str(order.get("instrument_class", "EQUITY"))
        desired = Decimal("0")
        if remaining > 0:
            gross = ceiling * remaining
            reserve_gross = gross * (Decimal("1") + self.policy.slippage_ratio)
            desired = (
                reserve_gross
                + self.policy.commission(
                    Money(reserve_gross, str(order["settlement_currency"])), instrument_class
                ).amount
            )
            desired += reserve_gross * self.policy.reservation_buffer
        after_consumption = current - actual_total
        release = max(after_consumption - desired, Decimal("0"))
        if release > 0:
            self.ledger.adjust_cash_reservation(
                AdjustCashReservationCommand(
                    context.accounting,
                    str(order["reservation_id"]),
                    Money(release, str(order["settlement_currency"])),
                    "RELEASE",
                    now,
                    f"broker-release-{execution_id}",
                    f"broker:{order['order_id']}:release:{execution_id}",
                    order_reference=str(order["order_id"]),
                )
            )
        return after_consumption - release

    def _record_waiting(
        self,
        repository: BrokerRepository,
        order: dict[str, Any],
        context: BrokerContext,
        key: str,
        payload_hash: str,
        event_type: str,
        status: OrderStatus,
        reason: BrokerReasonCode,
        now: datetime,
    ) -> BrokerResult:
        event_sequence = self._insert_event(
            repository,
            order_id=order["order_id"],
            fund_id=order["fund_id"],
            event_type=event_type,
            previous_status=order["status"],
            new_status=status.value,
            occurred_at=now,
            reason_code=reason.value,
            payload={"reason_code": reason.value},
            correlation_id=order["order_id"],
        )
        repository.update_order(
            {
                "order_id": order["order_id"],
                "filled_quantity_text": order["filled_quantity_text"],
                "remaining_quantity_text": order["remaining_quantity_text"],
                "accepted_at": order["accepted_at"],
                "expires_at": order["expires_at"],
                "closed_at": None,
                "status": status.value,
                "reservation_id": order["reservation_id"],
                "reservation_amount_text": order["reservation_amount_text"],
                "reservation_quantity_text": order["reservation_quantity_text"],
                "rejection_code": reason.value,
                "cancellation_reason": None,
                "last_event_sequence": event_sequence,
            }
        )
        result = BrokerResult("OBSERVATION", order["order_id"], status, reason_code=reason.value)
        transient_reasons = {
            BrokerReasonCode.MARKET_DATA_NOT_YET_AVAILABLE,
            BrokerReasonCode.MARKET_DATA_STALE,
            BrokerReasonCode.MARKET_CLOSED,
            BrokerReasonCode.MARKET_HALTED,
        }
        if reason not in transient_reasons:
            self._store_idempotency(repository, order["fund_id"], "FILL", key, payload_hash, result)
        return result

    @staticmethod
    def _validate_observation_identity(
        order: dict[str, Any],
        observation: MarketObservation,
        submitted_intent: dict[str, Any] | None,
    ) -> None:
        if (
            order["instrument_id"] != observation.instrument_id
            or order["listing_id"] != observation.listing_id
        ):
            raise BrokerMarketDataError(
                "Observation identity does not match the order",
                reason_code=BrokerReasonCode.UNKNOWN_LISTING.value,
            )
        order_session = None if submitted_intent is None else submitted_intent.get("session_id")
        observation_session = (
            None if observation.session is None else observation.session.session_id
        )
        if order_session is not None and observation_session != order_session:
            raise BrokerMarketDataError(
                "Observation session does not match the order session",
                reason_code=BrokerReasonCode.MARKET_DATA_MISSING.value,
            )

    @staticmethod
    def _validate_resource_currency(order: dict[str, Any], observation: MarketObservation) -> None:
        if order["settlement_currency"] != observation.quote_currency:
            raise BrokerValidationError(
                "Observation currency does not match settlement",
                reason_code=BrokerReasonCode.UNSUPPORTED_SETTLEMENT.value,
            )

    def _execution_price(
        self, order: dict[str, Any], observation: MarketObservation
    ) -> tuple[Decimal, Decimal, str]:
        buy = order["side"] == OrderSide.BUY.value
        if buy:
            reference = (
                observation.ask
                if observation.ask is not None
                else observation.open or observation.last
            )
        else:
            reference = (
                observation.bid
                if observation.bid is not None
                else observation.open or observation.last
            )
        if reference is None:
            raise BrokerMarketDataError(
                "No executable synthetic price is available",
                reason_code=BrokerReasonCode.NO_EXECUTABLE_PRICE.value,
            )
        spread_status = (
            "OBSERVED_BID_ASK"
            if observation.bid is not None and observation.ask is not None
            else "ESTIMATED_REFERENCE"
        )
        return reference, reference, spread_status

    @staticmethod
    def _actual_slippage_ratio(reference: Decimal, executed: Decimal, side: str) -> Decimal:
        if reference <= 0:
            return Decimal("0")
        difference = executed - reference if side == OrderSide.BUY.value else reference - executed
        return difference / reference

    def _apply_slippage_and_tick(
        self,
        price: Decimal,
        order: dict[str, Any],
        context: BrokerContext,
        observation: MarketObservation,
    ) -> Decimal:
        value = (
            price * (Decimal("1") + self.policy.slippage_ratio)
            if order["side"] == OrderSide.BUY.value
            else price * (Decimal("1") - self.policy.slippage_ratio)
        )
        listing = self._listings.get(str(order["listing_id"]))
        tick = listing.tick_size if listing is not None else Decimal("0.01")
        units = value / tick
        rounding = ROUND_CEILING if order["side"] == OrderSide.BUY.value else ROUND_FLOOR
        return units.to_integral_value(rounding=rounding) * tick

    @staticmethod
    def _instrument_class(context: BrokerContext, order: dict[str, Any]) -> str:
        return str(order.get("instrument_class", "EQUITY"))

    @staticmethod
    def _execution_id(order_id: str, observation_id: str, sequence: int) -> str:
        digest = sha256(f"{order_id}|{observation_id}|{sequence}".encode()).hexdigest()[:32]
        return f"EXECUTION-{digest}"

    @staticmethod
    def _payload_hash(payload: dict[str, Any]) -> str:
        return sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode()
        ).hexdigest()

    @staticmethod
    def _idempotent_result(
        repository: BrokerRepository,
        fund_id: str,
        operation: str,
        key: str,
        payload_hash: str,
    ) -> BrokerResult | None:
        if not key.strip():
            raise BrokerValidationError(
                "An idempotency key is required", reason_code=BrokerReasonCode.INVALID_ORDER.value
            )
        row = repository.idempotency(fund_id, operation, key)
        if row is None:
            return None
        if str(row["payload_hash"]) != payload_hash:
            raise BrokerIdempotencyConflictError(
                "Idempotency key was reused with a different payload",
                reason_code=BrokerReasonCode.IDEMPOTENCY_CONFLICT.value,
            )
        payload = json.loads(str(row["result_json"]))
        return BrokerResult(
            str(payload["operation_type"]),
            str(payload["order_id"]),
            OrderStatus(str(payload["status"])),
            idempotent_replay=True,
            execution_id=payload.get("execution_id"),
            reason_code=payload.get("reason_code"),
            accounting_transaction_id=payload.get("accounting_transaction_id"),
            details=dict(payload.get("details") or {}),
        )

    def _store_idempotency(
        self,
        repository: BrokerRepository,
        fund_id: str,
        operation: str,
        key: str,
        payload_hash: str,
        result: BrokerResult,
    ) -> None:
        repository.insert_idempotency(
            {
                "idempotency_id": _new_id("BROKER_IDEMPOTENCY"),
                "fund_id": fund_id,
                "operation_type": operation,
                "idempotency_key": key,
                "payload_hash": payload_hash,
                "result_json": json.dumps(result.to_dict(), sort_keys=True, default=str),
                "created_at": _timestamp(self.clock.now()),
            }
        )

    @staticmethod
    def _insert_event(
        repository: BrokerRepository,
        *,
        order_id: str,
        fund_id: str,
        event_type: str,
        previous_status: str | None,
        new_status: str,
        occurred_at: datetime,
        payload: dict[str, Any],
        correlation_id: str,
        reason_code: str | None = None,
    ) -> int:
        sequence = repository.next_event_sequence(order_id)
        repository.insert_event(
            {
                "event_id": _new_id("ORDER_EVENT"),
                "order_id": order_id,
                "fund_id": fund_id,
                "event_sequence": sequence,
                "event_type": event_type,
                "previous_status": previous_status,
                "new_status": new_status,
                "occurred_at": _timestamp(occurred_at),
                "reason_code": reason_code,
                "payload_json": json.dumps(payload, sort_keys=True, default=str),
                "correlation_id": correlation_id,
            }
        )
        return sequence

    @staticmethod
    def _observation_values(
        observation: MarketObservation, recorded_at: datetime
    ) -> dict[str, Any]:
        return {
            "observation_id": observation.observation_id,
            "instrument_id": observation.instrument_id,
            "listing_id": observation.listing_id,
            "source": observation.source,
            "market_event_at": _timestamp(observation.market_event_at),
            "available_at": _timestamp(observation.available_at),
            "recorded_at": _timestamp(recorded_at),
            "quote_currency": observation.quote_currency,
            "market_state": observation.market_state.value,
            "bid_text": None if observation.bid is None else decimal_to_storage(observation.bid),
            "ask_text": None if observation.ask is None else decimal_to_storage(observation.ask),
            "last_text": None if observation.last is None else decimal_to_storage(observation.last),
            "open_text": None if observation.open is None else decimal_to_storage(observation.open),
            "high_text": None if observation.high is None else decimal_to_storage(observation.high),
            "low_text": None if observation.low is None else decimal_to_storage(observation.low),
            "close_text": None
            if observation.close is None
            else decimal_to_storage(observation.close),
            "liquidity_text": None
            if observation.liquidity is None
            else decimal_to_storage(observation.liquidity.value),
            "consumed_liquidity_text": "0",
            "data_quality": observation.data_quality,
            "execution_mode": observation.execution_mode.value,
            "provenance_json": json.dumps(observation.to_dict(), sort_keys=True, default=str),
        }

    @staticmethod
    def _evidence_values(
        execution_id: str,
        observation: MarketObservation,
        accepted_at: datetime,
        eligible_at: datetime,
        now: datetime,
        reference: Decimal,
        executed_price: Decimal,
        side: str,
        spread_status: str,
    ) -> dict[str, Any]:
        return {
            "evidence_id": _new_id("EXECUTION_EVIDENCE"),
            "execution_id": execution_id,
            "source": observation.source,
            "source_type": "SYNTHETIC",
            "observed_at": _timestamp(observation.market_event_at),
            "available_at": _timestamp(observation.available_at),
            "accepted_at": _timestamp(accepted_at),
            "eligible_at": _timestamp(eligible_at),
            "recorded_at": _timestamp(now),
            "raw_bid_text": None
            if observation.bid is None
            else decimal_to_storage(observation.bid),
            "raw_ask_text": None
            if observation.ask is None
            else decimal_to_storage(observation.ask),
            "raw_reference_text": decimal_to_storage(reference),
            "slippage_ratio_text": decimal_to_storage(
                BrokerService._actual_slippage_ratio(reference, executed_price, side)
            ),
            "spread_status": spread_status,
            "liquidity_assumption": "EXPLICIT_SYNTHETIC_LIQUIDITY"
            if observation.liquidity is not None
            else "SMALL_ORDER_ASSUMPTION",
            "data_quality": observation.data_quality,
            "synthetic": True,
            "payload_json": json.dumps(
                {
                    "observation": observation.to_dict(),
                    "spread": None if observation.spread() is None else str(observation.spread()),
                    "executed_price": str(executed_price),
                    "slippage_ratio": str(
                        BrokerService._actual_slippage_ratio(reference, executed_price, side)
                    ),
                },
                sort_keys=True,
                default=str,
            ),
        }

    def _inject(self, point: str) -> None:
        if self.failure_injector is not None:
            self.failure_injector(point)
