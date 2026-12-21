"""Authorized, atomic accounting application service for M03.

The service accepts only normalized synthetic accounting commands. It does not
select prices, create orders, contact a broker, or expose arbitrary journal
writing to a future financial agent.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import Connection, Engine

from hermes_capital.core.clock import Clock
from hermes_capital.core.identifiers import new_identifier
from hermes_capital.domain.accounting import (
    AccountingEventType,
    AccountingPolicy,
    ChartOfAccounts,
    CostBasisPool,
    EntrySide,
    JournalLine,
    JournalTransaction,
    ReservationEventType,
)
from hermes_capital.domain.accounting.exceptions import (
    AccountingCurrencyMismatchError,
    CrossFundReferenceError,
    DependentTransactionError,
    DuplicateCapitalContributionError,
    DuplicateExecutionError,
    IdempotencyConflictError,
    InsufficientCashError,
    InsufficientQuantityError,
    InvalidPostingError,
    InvalidReservationError,
    InvalidReversalError,
)
from hermes_capital.domain.accounting.reservations import (
    CashReservationState,
    PositionReservationState,
    ReservationStatus,
)
from hermes_capital.domain.common.identifiers import (
    AccountingPolicyId,
    FundId,
    JournalLineId,
    JournalTransactionId,
    LedgerAccountId,
)
from hermes_capital.domain.common.precision import (
    decimal_add,
    decimal_divide,
    decimal_multiply,
    decimal_subtract,
    ensure_decimal,
)
from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.common.time import ensure_aware_utc
from hermes_capital.domain.money import Money
from hermes_capital.infrastructure.database.decimal_codec import (
    decimal_from_storage,
    decimal_to_storage,
)
from hermes_capital.infrastructure.repositories.accounting_repository import AccountingRepository
from hermes_capital.services.accounting.commands import (
    AccountingContext,
    AcquisitionCommand,
    AdjustCashReservationCommand,
    AdjustPositionReservationCommand,
    CreateCashReservationCommand,
    CreatePositionReservationCommand,
    DisposalCommand,
    FxConversionCommand,
    IncomeAccrualCommand,
    IncomePaymentCommand,
    InitialCapitalCommand,
    OperationResult,
    QuantityAdjustmentCommand,
    ReversalCommand,
)
from hermes_capital.services.accounting.projection_service import (
    LedgerProjection,
    ProjectionService,
)
from hermes_capital.services.accounting.reconciliation_service import (
    ReconciliationReport,
    ReconciliationService,
)


class LedgerService:
    """Perform one complete accounting operation per SQLite write transaction."""

    def __init__(
        self,
        engine: Engine,
        clock: Clock,
        *,
        policy: AccountingPolicy | None = None,
        failure_injector: Callable[[str], None] | None = None,
    ) -> None:
        self.engine = engine
        self.clock = clock
        self.policy = policy or AccountingPolicy(
            policy_id=AccountingPolicyId(new_identifier("ACCOUNTING_POLICY")),
            version=1,
        )
        self.failure_injector = failure_injector
        self.projections = ProjectionService()
        self._bound_connection: ContextVar[Connection | None] = ContextVar(
            "ledger_bound_connection", default=None
        )

    @contextmanager
    def bound_connection(self, connection: Connection) -> Iterator[None]:
        """Run accounting operations inside a caller-owned transaction.

        This is the integration boundary used by the simulated broker. The
        broker owns the single SQLite transaction while M03 operations reuse
        its connection; no nested commit can strand a reservation or fill.
        """

        token = self._bound_connection.set(connection)
        try:
            yield
        finally:
            self._bound_connection.reset(token)

    @contextmanager
    def atomic_write(self) -> Iterator[Connection]:
        """Open a serialized transaction for a composite broker operation."""

        connection = self.engine.connect()
        try:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            with self.bound_connection(connection):
                yield connection
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()

    @contextmanager
    def _write(self) -> Iterator[AccountingRepository]:
        """Open a serialized SQLite writer transaction."""

        bound = self._bound_connection.get()
        if bound is not None:
            yield AccountingRepository(bound)
            return
        connection = self.engine.connect()
        try:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            yield AccountingRepository(connection)
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()

    @contextmanager
    def _read(self) -> Iterator[AccountingRepository]:
        bound = self._bound_connection.get()
        if bound is not None:
            yield AccountingRepository(bound)
            return
        connection = self.engine.connect()
        try:
            yield AccountingRepository(connection)
        finally:
            connection.close()

    def register_context(
        self, context: AccountingContext, *, created_at: datetime | None = None
    ) -> None:
        """Register one explicit synthetic fund and its chart of accounts."""

        timestamp = ensure_aware_utc(created_at or self.clock.now())
        if context.initial_capital.currency != "EUR" or context.initial_capital.amount <= 0:
            raise InvalidPostingError("A registered accounting context needs positive EUR capital")
        with self._write() as repository:
            existing = repository.context(str(context.fund_id))
            if existing is None:
                repository.insert_experiment(
                    {
                        "experiment_id": str(context.experiment_id),
                        "name": context.experiment_name,
                        "protocol_version": context.protocol_version,
                        "status": context.experiment_status.upper(),
                        "description": "Synthetic M03 accounting context",
                        "created_at": self._timestamp(timestamp),
                    }
                )
                repository.insert_fund(
                    {
                        "fund_id": str(context.fund_id),
                        "experiment_id": str(context.experiment_id),
                        "name": context.fund_name,
                        "mode": "PAPER",
                        "base_currency": "EUR",
                        "initial_capital_text": decimal_to_storage(context.initial_capital.amount),
                        "status": context.fund_status.upper(),
                        "created_at": self._timestamp(timestamp),
                    }
                )
                repository.insert_portfolio_account(
                    {
                        "account_id": str(context.account_id),
                        "fund_id": str(context.fund_id),
                        "name": context.account_name,
                        "account_type": "CASH",
                        "currency": "EUR",
                        "status": "ACTIVE",
                        "created_at": self._timestamp(timestamp),
                    }
                )
            else:
                self._validate_context(repository, context)
                stored_capital = decimal_from_storage(
                    str(existing["initial_capital_text"]), field_name="initial_capital"
                )
                if stored_capital != context.initial_capital.amount:
                    raise CrossFundReferenceError(
                        "Existing fund context has a different initial capital"
                    )
            chart = ChartOfAccounts.default(FundId(str(context.fund_id)))
            for account in chart.accounts:
                if repository.ledger_account(str(context.fund_id), account.code) is None:
                    repository.insert_ledger_account(
                        {
                            "ledger_account_id": str(account.ledger_account_id),
                            "fund_id": str(context.fund_id),
                            "code": account.code,
                            "name": account.name,
                            "account_class": account.account_class.value,
                            "normal_balance": account.normal_balance.value,
                            "currency": account.currency,
                            "parent_code": account.parent_code,
                            "posting_allowed": account.posting_allowed,
                            "status": account.status.value,
                        }
                    )
            policy_id = self._stable_identifier("ACCOUNTING_POLICY", str(context.fund_id))
            if repository.policy(str(context.fund_id), self.policy.version) is None:
                repository.insert_policy(
                    {
                        "policy_id": policy_id,
                        "fund_id": str(context.fund_id),
                        "version": self.policy.version,
                        "accounting_currency": self.policy.accounting_currency,
                        "settlement_policy": self.policy.settlement_policy.value,
                        "cost_basis_method": self.policy.cost_basis_method.value,
                        "allow_external_capital": self.policy.allow_external_capital,
                        "allow_margin": self.policy.allow_margin,
                        "allow_short": self.policy.allow_short,
                    }
                )

    def context_exists(self, fund_id: str) -> bool:
        with self._read() as repository:
            return repository.context(fund_id) is not None

    def post_initial_capital(self, command: InitialCapitalCommand) -> OperationResult:
        payload = {
            "fund_id": str(command.context.fund_id),
            "experiment_id": str(command.context.experiment_id),
            "account_id": str(command.context.account_id),
            "amount": command.amount.to_dict(),
            "effective_at": self._timestamp(command.effective_at),
            "source_reference": command.source_reference,
            "authorization_context": command.authorization_context,
        }
        payload_hash = self._payload_hash(payload)
        with self._write() as repository:
            self._validate_context(repository, command.context)
            replay = self._idempotent_result(
                repository,
                str(command.context.fund_id),
                "INITIAL_CAPITAL",
                command.idempotency_key,
                payload_hash,
            )
            if replay is not None:
                return replay
            if not command.authorization_context.strip():
                raise InvalidPostingError(
                    "Initial capital requires an explicit authorization context"
                )
            if command.amount.currency != "EUR" or command.amount.amount <= 0:
                raise AccountingCurrencyMismatchError("Initial capital must be positive EUR")
            if command.amount.amount != command.context.initial_capital.amount:
                raise InvalidPostingError(
                    "Initial capital must match the registered synthetic context"
                )
            if (
                repository.transaction_by_type(str(command.context.fund_id), "INITIAL_CAPITAL")
                is not None
            ):
                raise DuplicateCapitalContributionError(
                    "A fund can receive only one initial capital contribution"
                )
            chart = self._chart(repository, command.context)
            cash = self._account(repository, command.context, chart.account_for_cash("EUR").code)
            equity = self._account(repository, command.context, chart.require_code("3100").code)
            event_id = self._new_id("ACCOUNTING_EVENT")
            transaction_id = self._new_id("JOURNAL_TRANSACTION")
            sequence = repository.latest_sequence(str(command.context.fund_id)) + 1
            lines = (
                self._line(
                    command.context,
                    cash,
                    EntrySide.DEBIT,
                    command.amount,
                    native_amount=command.amount,
                    classification="INITIAL_CAPITAL_CASH",
                    source_reference=command.source_reference,
                ),
                self._line(
                    command.context,
                    equity,
                    EntrySide.CREDIT,
                    command.amount,
                    classification="INITIAL_CAPITAL",
                    source_reference=command.source_reference,
                ),
            )
            self._post_journal(
                repository,
                context=command.context,
                event_id=event_id,
                transaction_id=transaction_id,
                transaction_type="INITIAL_CAPITAL",
                source_type="INITIAL_CAPITAL",
                source_reference=command.source_reference,
                correlation_id=command.correlation_id,
                idempotency_key=command.idempotency_key,
                effective_at=command.effective_at,
                sequence=sequence,
                description="Authorized synthetic initial capital",
                payload=payload,
                lines=lines,
                execution_reference=None,
            )
            self._record_cash_cost(
                repository,
                command.context,
                event_id,
                transaction_id,
                sequence,
                cash,
                command.amount,
                command.amount,
                "INCREASE",
                command.source_reference,
            )
            result = OperationResult(
                "INITIAL_CAPITAL",
                transaction_id,
                sequence,
                transaction_id=transaction_id,
                event_id=event_id,
                details={"amount": str(command.amount.amount), "currency": "EUR"},
            )
            self._store_idempotency(
                repository,
                command.context,
                "INITIAL_CAPITAL",
                command.idempotency_key,
                payload_hash,
                result,
            )
            return result

    def create_cash_reservation(self, command: CreateCashReservationCommand) -> OperationResult:
        payload = self._cash_reservation_payload(command, "CREATE")
        payload_hash = self._payload_hash(payload)
        with self._write() as repository:
            self._validate_context(repository, command.context)
            replay = self._idempotent_result(
                repository,
                str(command.context.fund_id),
                "CASH_RESERVATION_CREATE",
                command.idempotency_key,
                payload_hash,
            )
            if replay is not None:
                return replay
            if command.reservation_id is not None:
                existing_state, existing_row = self._cash_reservation_state(
                    repository, command.reservation_id
                )
                if existing_state is not None and existing_row is not None:
                    if str(existing_row["fund_id"]) != str(command.context.fund_id):
                        raise CrossFundReferenceError(
                            "Cash reservation identifier belongs to another fund"
                        )
                    raise InvalidReservationError("Cash reservation identifier already exists")
            self._require_positive_money(command.amount, "Cash reservation")
            projection = self.projections.replay(repository, str(command.context.fund_id))
            available = projection.available_cash(
                str(command.context.account_id), command.amount.currency
            )
            if command.amount.amount > available.amount:
                raise InsufficientCashError("Cash reservation exceeds available cash")
            reservation_id = command.reservation_id or self._new_id("RESERVATION")
            event_id = self._new_id("ACCOUNTING_EVENT")
            sequence = repository.latest_sequence(str(command.context.fund_id)) + 1
            self._post_event_only(
                repository,
                context=command.context,
                event_id=event_id,
                event_type=AccountingEventType.CASH_RESERVATION.value,
                source_type="CASH_RESERVATION",
                source_reference=command.source_reference,
                effective_at=command.effective_at,
                sequence=sequence,
                payload=payload,
                description="Cash reservation created",
            )
            repository.insert_cash_reservation_event(
                self._cash_reservation_values(
                    command.context,
                    event_id,
                    reservation_id,
                    ReservationEventType.CREATED,
                    command.amount,
                    command.effective_at,
                    command.source_reference,
                    command.idempotency_key,
                    sequence,
                    command.order_reference,
                    command.expiry_at,
                )
            )
            result = OperationResult(
                "CASH_RESERVATION_CREATE",
                reservation_id,
                sequence,
                event_id=event_id,
                details={"amount": str(command.amount.amount), "currency": command.amount.currency},
            )
            self._store_idempotency(
                repository,
                command.context,
                "CASH_RESERVATION_CREATE",
                command.idempotency_key,
                payload_hash,
                result,
            )
            return result

    def adjust_cash_reservation(self, command: AdjustCashReservationCommand) -> OperationResult:
        payload = {
            "fund_id": str(command.context.fund_id),
            "account_id": str(command.context.account_id),
            "reservation_id": command.reservation_id,
            "amount": command.amount.to_dict(),
            "event_kind": command.event_kind.upper(),
            "effective_at": self._timestamp(command.effective_at),
            "source_reference": command.source_reference,
        }
        payload_hash = self._payload_hash(payload)
        operation = f"CASH_RESERVATION_{command.event_kind.upper()}"
        with self._write() as repository:
            self._validate_context(repository, command.context)
            replay = self._idempotent_result(
                repository,
                str(command.context.fund_id),
                operation,
                command.idempotency_key,
                payload_hash,
            )
            if replay is not None:
                return replay
            state, stored = self._cash_reservation_state(repository, command.reservation_id)
            if (
                state is None
                or stored is None
                or str(stored["fund_id"]) != str(command.context.fund_id)
            ):
                raise InvalidReservationError(
                    "Cash reservation does not belong to the requested fund"
                )
            if str(stored["account_id"]) != str(command.context.account_id):
                raise CrossFundReferenceError(
                    "Cash reservation belongs to another portfolio account"
                )
            if command.amount.currency != state.currency:
                raise InvalidReservationError("Cash reservation adjustment currency mismatch")
            new_state, event_type = self._adjust_cash_state(
                state, command.event_kind, command.amount, command.effective_at, stored
            )
            del new_state
            event_id = self._new_id("ACCOUNTING_EVENT")
            sequence = repository.latest_sequence(str(command.context.fund_id)) + 1
            self._post_event_only(
                repository,
                context=command.context,
                event_id=event_id,
                event_type=AccountingEventType.CASH_RESERVATION.value,
                source_type="CASH_RESERVATION",
                source_reference=command.source_reference,
                effective_at=command.effective_at,
                sequence=sequence,
                payload=payload,
                description=f"Cash reservation {command.event_kind.lower()}",
            )
            repository.insert_cash_reservation_event(
                self._cash_reservation_values(
                    command.context,
                    event_id,
                    command.reservation_id,
                    event_type,
                    command.amount,
                    command.effective_at,
                    command.source_reference,
                    command.idempotency_key,
                    sequence,
                    command.order_reference,
                    None,
                    str(stored["currency"]),
                )
            )
            result = OperationResult(
                operation,
                command.reservation_id,
                sequence,
                event_id=event_id,
                details={"amount": str(command.amount.amount), "currency": command.amount.currency},
            )
            self._store_idempotency(
                repository,
                command.context,
                operation,
                command.idempotency_key,
                payload_hash,
                result,
            )
            return result

    def create_position_reservation(
        self, command: CreatePositionReservationCommand
    ) -> OperationResult:
        payload = self._position_reservation_payload(command, "CREATE")
        payload_hash = self._payload_hash(payload)
        with self._write() as repository:
            self._validate_context(repository, command.context)
            replay = self._idempotent_result(
                repository,
                str(command.context.fund_id),
                "POSITION_RESERVATION_CREATE",
                command.idempotency_key,
                payload_hash,
            )
            if replay is not None:
                return replay
            if command.reservation_id is not None:
                existing_state, existing_row = self._position_reservation_state(
                    repository, command.reservation_id
                )
                if existing_state is not None and existing_row is not None:
                    if str(existing_row["fund_id"]) != str(command.context.fund_id):
                        raise CrossFundReferenceError(
                            "Position reservation identifier belongs to another fund"
                        )
                    raise InvalidReservationError("Position reservation identifier already exists")
            command.quantity.require_positive()
            projection = self.projections.replay(repository, str(command.context.fund_id))
            available = projection.available_quantity(
                str(command.context.account_id), command.instrument_id, command.listing_id
            )
            if command.quantity.value > available.value:
                raise InsufficientQuantityError("Position reservation exceeds available quantity")
            reservation_id = command.reservation_id or self._new_id("RESERVATION")
            event_id = self._new_id("ACCOUNTING_EVENT")
            sequence = repository.latest_sequence(str(command.context.fund_id)) + 1
            self._post_event_only(
                repository,
                context=command.context,
                event_id=event_id,
                event_type=AccountingEventType.POSITION_RESERVATION.value,
                source_type="POSITION_RESERVATION",
                source_reference=command.source_reference,
                effective_at=command.effective_at,
                sequence=sequence,
                payload=payload,
                description="Position reservation created",
            )
            repository.insert_position_reservation_event(
                self._position_reservation_values(
                    command.context,
                    event_id,
                    reservation_id,
                    ReservationEventType.CREATED,
                    command,
                    command.quantity,
                    sequence,
                )
            )
            result = OperationResult(
                "POSITION_RESERVATION_CREATE",
                reservation_id,
                sequence,
                event_id=event_id,
                details={"quantity": str(command.quantity.value)},
            )
            self._store_idempotency(
                repository,
                command.context,
                "POSITION_RESERVATION_CREATE",
                command.idempotency_key,
                payload_hash,
                result,
            )
            return result

    def adjust_position_reservation(
        self, command: AdjustPositionReservationCommand
    ) -> OperationResult:
        payload = {
            "fund_id": str(command.context.fund_id),
            "account_id": str(command.context.account_id),
            "reservation_id": command.reservation_id,
            "quantity": str(command.quantity.value),
            "event_kind": command.event_kind.upper(),
            "effective_at": self._timestamp(command.effective_at),
            "source_reference": command.source_reference,
        }
        payload_hash = self._payload_hash(payload)
        operation = f"POSITION_RESERVATION_{command.event_kind.upper()}"
        with self._write() as repository:
            self._validate_context(repository, command.context)
            replay = self._idempotent_result(
                repository,
                str(command.context.fund_id),
                operation,
                command.idempotency_key,
                payload_hash,
            )
            if replay is not None:
                return replay
            state, stored = self._position_reservation_state(repository, command.reservation_id)
            if (
                state is None
                or stored is None
                or str(stored["fund_id"]) != str(command.context.fund_id)
            ):
                raise InvalidReservationError(
                    "Position reservation does not belong to the requested fund"
                )
            if str(stored["account_id"]) != str(command.context.account_id):
                raise CrossFundReferenceError("Position reservation belongs to another account")
            new_state, event_type = self._adjust_position_state(
                state, command.event_kind, command.quantity, command.effective_at, stored
            )
            del new_state
            event_id = self._new_id("ACCOUNTING_EVENT")
            sequence = repository.latest_sequence(str(command.context.fund_id)) + 1
            self._post_event_only(
                repository,
                context=command.context,
                event_id=event_id,
                event_type=AccountingEventType.POSITION_RESERVATION.value,
                source_type="POSITION_RESERVATION",
                source_reference=command.source_reference,
                effective_at=command.effective_at,
                sequence=sequence,
                payload=payload,
                description=f"Position reservation {command.event_kind.lower()}",
            )
            repository.insert_position_reservation_event(
                self._position_adjustment_values(
                    command.context,
                    event_id,
                    command.reservation_id,
                    event_type,
                    command,
                    sequence,
                    stored,
                )
            )
            result = OperationResult(
                operation,
                command.reservation_id,
                sequence,
                event_id=event_id,
                details={"quantity": str(command.quantity.value)},
            )
            self._store_idempotency(
                repository,
                command.context,
                operation,
                command.idempotency_key,
                payload_hash,
                result,
            )
            return result

    def apply_acquisition(self, command: AcquisitionCommand) -> OperationResult:
        payload = self._trade_payload(command, "ACQUISITION")
        payload_hash = self._payload_hash(payload)
        with self._write() as repository:
            self._validate_context(repository, command.context)
            replay = self._idempotent_result(
                repository,
                str(command.context.fund_id),
                "ACQUISITION",
                command.idempotency_key,
                payload_hash,
            )
            if replay is not None:
                return replay
            existing_execution = repository.transaction_by_source(
                str(command.context.fund_id), "ACQUISITION", command.execution_id
            )
            if existing_execution is not None:
                raise DuplicateExecutionError("Execution identifier has already been accounted")
            accounting_gross = self._validate_trade(command)
            commission = self._validate_commission(command.commission)
            total_eur = decimal_add(accounting_gross.amount, commission.amount)
            reservation_state: CashReservationState | None = None
            reservation_row: dict[str, Any] | None = None
            reservation_amount: Money | None = None
            if command.reservation_id is not None:
                reservation_state, reservation_row = self._cash_reservation_state(
                    repository, command.reservation_id
                )
                reservation_amount = (
                    Money(total_eur, "EUR")
                    if command.gross_consideration.currency == "EUR"
                    else command.gross_consideration
                )
                self._validate_cash_reservation_for_trade(
                    reservation_state,
                    reservation_row,
                    command,
                    reservation_amount,
                )
            projection = self.projections.replay(repository, str(command.context.fund_id))
            self._validate_trade_cash(
                projection,
                command,
                total_eur,
                command.gross_consideration.amount,
                allow_reservation=reservation_amount is not None,
                reserved_amount=reservation_amount,
            )
            chart = self._chart(repository, command.context)
            asset = self._account(
                repository,
                command.context,
                chart.account_for_instrument(command.instrument_class).code,
            )
            fee_account = self._account(
                repository,
                command.context,
                chart.expense_account(
                    "CRYPTO_COMMISSION"
                    if command.instrument_class.upper().startswith("CRYPTO")
                    else "TRADING_COMMISSION"
                ).code,
            )
            cash_source = self._account(
                repository,
                command.context,
                chart.account_for_cash(command.gross_consideration.currency).code,
            )
            event_id = self._new_id("ACCOUNTING_EVENT")
            transaction_id = self._new_id("JOURNAL_TRANSACTION")
            sequence = repository.latest_sequence(str(command.context.fund_id)) + 1
            lines: list[JournalLine] = [
                self._line(
                    command.context,
                    asset,
                    EntrySide.DEBIT,
                    accounting_gross,
                    native_amount=command.gross_consideration,
                    instrument_id=command.instrument_id,
                    quantity=command.quantity,
                    listing_id=command.listing_id,
                    fx_reference=command.fx_observation_reference,
                    classification="CRYPTO_ACQUISITION"
                    if command.instrument_class.upper().startswith("CRYPTO")
                    else "SECURITY_ACQUISITION",
                    source_reference=command.source_reference,
                )
            ]
            if commission.amount > 0:
                lines.append(
                    self._line(
                        command.context,
                        fee_account,
                        EntrySide.DEBIT,
                        commission,
                        classification="CRYPTO_COMMISSION"
                        if command.instrument_class.upper().startswith("CRYPTO")
                        else "TRADING_COMMISSION",
                        source_reference=command.source_reference,
                    )
                )
            lines.append(
                self._line(
                    command.context,
                    cash_source,
                    EntrySide.CREDIT,
                    accounting_gross,
                    native_amount=command.gross_consideration,
                    fx_reference=command.fx_observation_reference,
                    classification="CASH_SETTLEMENT",
                    source_reference=command.source_reference,
                )
            )
            if commission.amount > 0 and command.gross_consideration.currency != "EUR":
                cash_eur = self._account(
                    repository, command.context, chart.account_for_cash("EUR").code
                )
                lines.append(
                    self._line(
                        command.context,
                        cash_eur,
                        EntrySide.CREDIT,
                        commission,
                        native_amount=commission,
                        classification="CASH_FEE_SETTLEMENT",
                        source_reference=command.source_reference,
                    )
                )
                lines[0] = lines[0]
            elif command.gross_consideration.currency == "EUR":
                lines[-1] = self._line(
                    command.context,
                    cash_source,
                    EntrySide.CREDIT,
                    Money(total_eur, "EUR"),
                    native_amount=Money(total_eur, "EUR"),
                    fx_reference=command.fx_observation_reference,
                    classification="CASH_SETTLEMENT",
                    source_reference=command.source_reference,
                )
            self._post_journal(
                repository,
                context=command.context,
                event_id=event_id,
                transaction_id=transaction_id,
                transaction_type="ACQUISITION",
                source_type="EXECUTION",
                source_reference=command.execution_id,
                correlation_id=command.correlation_id,
                idempotency_key=command.idempotency_key,
                effective_at=command.effective_at,
                sequence=sequence,
                description="Normalized synthetic acquisition",
                payload=payload,
                lines=tuple(lines),
                execution_reference=command.execution_id,
                order_reference=command.order_reference,
            )
            repository.insert_quantity_movement(
                {
                    "movement_id": self._new_id("QUANTITY_MOVEMENT"),
                    "event_id": event_id,
                    "transaction_id": transaction_id,
                    "fund_id": str(command.context.fund_id),
                    "account_id": str(command.context.account_id),
                    "instrument_id": command.instrument_id,
                    "listing_id": command.listing_id,
                    "quantity_text": decimal_to_storage(command.quantity.value),
                    "direction": "INCREASE",
                    "effective_at": self._timestamp(command.effective_at),
                    "ledger_sequence": sequence,
                    "source_reference": command.source_reference,
                }
            )
            pool_key = self._pool_key(command.context, command.instrument_id, command.listing_id)
            repository.insert_cost_basis_movement(
                {
                    "movement_id": self._new_id("COST_BASIS_MOVEMENT"),
                    "event_id": event_id,
                    "transaction_id": transaction_id,
                    "fund_id": str(command.context.fund_id),
                    "account_id": str(command.context.account_id),
                    "instrument_id": command.instrument_id,
                    "listing_id": command.listing_id,
                    "quantity_text": decimal_to_storage(command.quantity.value),
                    "cost_amount_text": decimal_to_storage(accounting_gross.amount),
                    "currency": "EUR",
                    "direction": "ACQUISITION",
                    "pool_key": pool_key,
                    "ledger_sequence": sequence,
                    "source_reference": command.source_reference,
                }
            )
            for line, account_code in self._cash_lines(lines, chart):
                self._record_cash_cost_from_line(
                    repository,
                    command.context,
                    event_id,
                    transaction_id,
                    sequence,
                    line,
                    account_code,
                    command.source_reference,
                )
            if command.reservation_id is not None:
                self._consume_cash_reservation_for_trade(
                    repository,
                    command.context,
                    event_id,
                    command.reservation_id,
                    reservation_amount or Money(total_eur, "EUR"),
                    command.effective_at,
                    command.source_reference,
                    command.idempotency_key,
                    sequence,
                    reservation_state,
                    reservation_row,
                )
            result = OperationResult(
                "ACQUISITION",
                transaction_id,
                sequence,
                transaction_id=transaction_id,
                event_id=event_id,
                details={
                    "gross_consideration": str(command.gross_consideration.amount),
                    "accounting_cost": str(accounting_gross.amount),
                    "commission": str(commission.amount),
                    "quantity": str(command.quantity.value),
                },
            )
            self._store_idempotency(
                repository,
                command.context,
                "ACQUISITION",
                command.idempotency_key,
                payload_hash,
                result,
            )
            return result

    def apply_disposal(self, command: DisposalCommand) -> OperationResult:
        payload = self._trade_payload(command, "DISPOSAL")
        payload_hash = self._payload_hash(payload)
        with self._write() as repository:
            self._validate_context(repository, command.context)
            replay = self._idempotent_result(
                repository,
                str(command.context.fund_id),
                "DISPOSAL",
                command.idempotency_key,
                payload_hash,
            )
            if replay is not None:
                return replay
            existing_execution = repository.transaction_by_source(
                str(command.context.fund_id), "DISPOSAL", command.execution_id
            )
            if existing_execution is not None:
                raise DuplicateExecutionError("Execution identifier has already been accounted")
            accounting_gross = self._validate_trade(command)
            commission = self._validate_commission(command.commission)
            projection = self.projections.replay(repository, str(command.context.fund_id))
            held = projection.quantity(
                str(command.context.account_id), command.instrument_id, command.listing_id
            )
            available = projection.available_quantity(
                str(command.context.account_id), command.instrument_id, command.listing_id
            )
            reservation_state: PositionReservationState | None = None
            reservation_row: dict[str, Any] | None = None
            if command.reservation_id is not None:
                reservation_state, reservation_row = self._position_reservation_state(
                    repository, command.reservation_id
                )
                if reservation_state is None or reservation_row is None:
                    raise InvalidReservationError("Position reservation was not found")
                if str(reservation_row["fund_id"]) != str(command.context.fund_id):
                    raise CrossFundReferenceError("Position reservation belongs to another fund")
                if str(reservation_row["account_id"]) != str(command.context.account_id):
                    raise CrossFundReferenceError("Position reservation belongs to another account")
                if str(reservation_row["instrument_id"]) != command.instrument_id:
                    raise InvalidReservationError(
                        "Position reservation instrument is incompatible with disposal"
                    )
                if reservation_row["listing_id"] != command.listing_id:
                    raise InvalidReservationError(
                        "Position reservation listing is incompatible with disposal"
                    )
                if command.quantity.value > reservation_state.remaining_quantity.value:
                    raise InvalidReservationError(
                        "Disposal exceeds the referenced position reservation"
                    )
                reserved_available = decimal_add(
                    available.value, reservation_state.remaining_quantity.value
                )
            else:
                reserved_available = available.value
            if command.quantity.value > reserved_available:
                raise InsufficientQuantityError("Disposal exceeds available instrument quantity")
            existing_cost = projection.cost(
                str(command.context.account_id), command.instrument_id, command.listing_id
            )
            if existing_cost is None or held.is_zero:
                raise InvalidPostingError("Disposal requires an existing economic cost basis")
            pool = CostBasisPool(held, existing_cost)
            if (
                command.cost_basis_allocation_numerator is None
                and command.cost_basis_allocation_denominator is None
            ):
                allocated_cost, _ = pool.allocate_disposal(command.quantity)
            else:
                if (
                    command.cost_basis_allocation_numerator is None
                    or command.cost_basis_allocation_denominator is None
                ):
                    raise InvalidPostingError(
                        "Cost-basis allocation requires numerator and denominator"
                    )
                allocated_cost, _ = pool.allocate_disposal(
                    command.quantity,
                    ratio_numerator=command.cost_basis_allocation_numerator,
                    ratio_denominator=command.cost_basis_allocation_denominator,
                )
            self._validate_trade_cash(
                projection,
                command,
                Decimal("0"),
                command.gross_consideration.amount,
                allow_reservation=False,
                cash_is_receipt=True,
            )
            chart = self._chart(repository, command.context)
            asset = self._account(
                repository,
                command.context,
                chart.account_for_instrument(command.instrument_class).code,
            )
            fee_account = self._account(
                repository,
                command.context,
                chart.expense_account(
                    "CRYPTO_COMMISSION"
                    if command.instrument_class.upper().startswith("CRYPTO")
                    else "TRADING_COMMISSION"
                ).code,
            )
            cash_source = self._account(
                repository,
                command.context,
                chart.account_for_cash(command.gross_consideration.currency).code,
            )
            event_id = self._new_id("ACCOUNTING_EVENT")
            transaction_id = self._new_id("JOURNAL_TRANSACTION")
            sequence = repository.latest_sequence(str(command.context.fund_id)) + 1
            lines: list[JournalLine] = []
            if command.gross_consideration.currency == "EUR":
                net = decimal_subtract(command.gross_consideration.amount, commission.amount)
                if net < 0:
                    raise InvalidPostingError("Commission exceeds disposal proceeds")
                lines.append(
                    self._line(
                        command.context,
                        cash_source,
                        EntrySide.DEBIT,
                        Money(net, "EUR"),
                        native_amount=Money(net, "EUR"),
                        classification="CASH_SETTLEMENT",
                        source_reference=command.source_reference,
                    )
                )
            else:
                lines.append(
                    self._line(
                        command.context,
                        cash_source,
                        EntrySide.DEBIT,
                        accounting_gross,
                        native_amount=command.gross_consideration,
                        fx_reference=command.fx_observation_reference,
                        classification="CASH_SETTLEMENT",
                        source_reference=command.source_reference,
                    )
                )
            if commission.amount > 0:
                lines.append(
                    self._line(
                        command.context,
                        fee_account,
                        EntrySide.DEBIT,
                        commission,
                        classification="CRYPTO_COMMISSION"
                        if command.instrument_class.upper().startswith("CRYPTO")
                        else "TRADING_COMMISSION",
                        source_reference=command.source_reference,
                    )
                )
            difference = decimal_subtract(accounting_gross.amount, allocated_cost.amount)
            if difference > 0:
                lines.append(
                    self._line(
                        command.context,
                        chart.realized_gain_account(command.instrument_class),
                        EntrySide.CREDIT,
                        Money(difference, "EUR"),
                        classification="REALIZED_GAIN",
                        source_reference=command.source_reference,
                    )
                )
            elif difference < 0:
                lines.append(
                    self._line(
                        command.context,
                        chart.realized_loss_account(command.instrument_class),
                        EntrySide.DEBIT,
                        Money(
                            decimal_subtract(allocated_cost.amount, accounting_gross.amount),
                            "EUR",
                        ),
                        classification="REALIZED_LOSS",
                        source_reference=command.source_reference,
                    )
                )
            lines.append(
                self._line(
                    command.context,
                    asset,
                    EntrySide.CREDIT,
                    allocated_cost,
                    native_amount=allocated_cost,
                    instrument_id=command.instrument_id,
                    quantity=command.quantity,
                    listing_id=command.listing_id,
                    classification="CRYPTO_DISPOSAL_COST"
                    if command.instrument_class.upper().startswith("CRYPTO")
                    else "SECURITY_DISPOSAL_COST",
                    cost_basis_reference=self._pool_key(
                        command.context, command.instrument_id, command.listing_id
                    ),
                    source_reference=command.source_reference,
                )
            )
            if command.gross_consideration.currency != "EUR" and commission.amount > 0:
                cash_eur = self._account(
                    repository, command.context, chart.account_for_cash("EUR").code
                )
                lines.append(
                    self._line(
                        command.context,
                        cash_eur,
                        EntrySide.CREDIT,
                        commission,
                        native_amount=commission,
                        classification="CASH_FEE_SETTLEMENT",
                        source_reference=command.source_reference,
                    )
                )
            self._post_journal(
                repository,
                context=command.context,
                event_id=event_id,
                transaction_id=transaction_id,
                transaction_type="DISPOSAL",
                source_type="EXECUTION",
                source_reference=command.execution_id,
                correlation_id=command.correlation_id,
                idempotency_key=command.idempotency_key,
                effective_at=command.effective_at,
                sequence=sequence,
                description="Normalized synthetic disposal",
                payload=payload,
                lines=tuple(lines),
                execution_reference=command.execution_id,
                order_reference=command.order_reference,
            )
            repository.insert_quantity_movement(
                {
                    "movement_id": self._new_id("QUANTITY_MOVEMENT"),
                    "event_id": event_id,
                    "transaction_id": transaction_id,
                    "fund_id": str(command.context.fund_id),
                    "account_id": str(command.context.account_id),
                    "instrument_id": command.instrument_id,
                    "listing_id": command.listing_id,
                    "quantity_text": decimal_to_storage(command.quantity.value),
                    "direction": "DECREASE",
                    "effective_at": self._timestamp(command.effective_at),
                    "ledger_sequence": sequence,
                    "source_reference": command.source_reference,
                }
            )
            repository.insert_cost_basis_movement(
                {
                    "movement_id": self._new_id("COST_BASIS_MOVEMENT"),
                    "event_id": event_id,
                    "transaction_id": transaction_id,
                    "fund_id": str(command.context.fund_id),
                    "account_id": str(command.context.account_id),
                    "instrument_id": command.instrument_id,
                    "listing_id": command.listing_id,
                    "quantity_text": decimal_to_storage(command.quantity.value),
                    "cost_amount_text": decimal_to_storage(allocated_cost.amount),
                    "currency": allocated_cost.currency,
                    "direction": "DISPOSAL_ALLOCATION",
                    "pool_key": self._pool_key(
                        command.context, command.instrument_id, command.listing_id
                    ),
                    "ledger_sequence": sequence,
                    "source_reference": command.source_reference,
                }
            )
            for line, account_code in self._cash_lines(lines, chart):
                self._record_cash_cost_from_line(
                    repository,
                    command.context,
                    event_id,
                    transaction_id,
                    sequence,
                    line,
                    account_code,
                    command.source_reference,
                )
            if command.reservation_id is not None:
                self._consume_position_reservation_for_trade(
                    repository,
                    command.context,
                    event_id,
                    command.reservation_id,
                    command.quantity,
                    command.effective_at,
                    command.source_reference,
                    command.idempotency_key,
                    sequence,
                    reservation_state,
                    reservation_row,
                )
            result = OperationResult(
                "DISPOSAL",
                transaction_id,
                sequence,
                transaction_id=transaction_id,
                event_id=event_id,
                details={
                    "gross_consideration": str(command.gross_consideration.amount),
                    "allocated_cost": str(allocated_cost.amount),
                    "commission": str(commission.amount),
                    "realized_gain": str(max(difference, Decimal("0"))),
                    "realized_loss": str(
                        max(
                            decimal_subtract(allocated_cost.amount, accounting_gross.amount),
                            Decimal("0"),
                        )
                    ),
                    "quantity": str(command.quantity.value),
                },
            )
            self._store_idempotency(
                repository,
                command.context,
                "DISPOSAL",
                command.idempotency_key,
                payload_hash,
                result,
            )
            return result

    def apply_income_accrual(self, command: IncomeAccrualCommand) -> OperationResult:
        """Post a documented distribution right without changing available cash."""

        payload = {
            "fund_id": str(command.context.fund_id),
            "instrument_id": command.instrument_id,
            "listing_id": command.listing_id,
            "instrument_class": command.instrument_class,
            "holding_quantity": str(command.holding_quantity.value),
            "gross_amount": command.gross_amount.to_dict(),
            "withholding_amount": command.withholding_amount.to_dict(),
            "accounting_gross": command.accounting_gross.to_dict(),
            "accounting_withholding": command.accounting_withholding.to_dict(),
            "income_kind": command.income_kind,
            "effective_at": self._timestamp(command.effective_at),
            "source_reference": command.source_reference,
            "fx_observation_reference": command.fx_observation_reference,
        }
        payload_hash = self._payload_hash(payload)
        with self._write() as repository:
            self._validate_context(repository, command.context)
            replay = self._idempotent_result(
                repository,
                str(command.context.fund_id),
                "INCOME_ACCRUAL",
                command.idempotency_key,
                payload_hash,
            )
            if replay is not None:
                return replay
            if (
                repository.transaction_by_source(
                    str(command.context.fund_id), "INCOME_ACCRUAL", command.source_reference
                )
                is not None
            ):
                raise DuplicateExecutionError("Income accrual source has already been posted")
            command.holding_quantity.require_positive()
            if command.gross_amount.amount <= 0:
                raise InvalidPostingError("Gross investment income must be positive")
            if command.withholding_amount.amount < 0:
                raise InvalidPostingError("Withholding amount cannot be negative")
            if command.gross_amount.currency != command.withholding_amount.currency:
                raise AccountingCurrencyMismatchError("Income amounts must use one native currency")
            if command.withholding_amount.amount > command.gross_amount.amount:
                raise InvalidPostingError("Withholding cannot exceed gross income")
            for value, label in (
                (command.accounting_gross, "accounting_gross"),
                (command.accounting_withholding, "accounting_withholding"),
            ):
                if value.currency != "EUR" or value.amount < 0:
                    raise AccountingCurrencyMismatchError(f"{label} must be non-negative EUR")
            if command.accounting_gross.amount <= 0:
                raise InvalidPostingError("Accounting gross income must be positive")
            if command.accounting_withholding.amount > command.accounting_gross.amount:
                raise InvalidPostingError("Accounting withholding cannot exceed accounting gross")
            if command.gross_amount.currency == "EUR":
                if command.accounting_gross.amount != command.gross_amount.amount:
                    raise InvalidPostingError("EUR accounting gross must equal native gross")
                if command.accounting_withholding.amount != command.withholding_amount.amount:
                    raise InvalidPostingError(
                        "EUR accounting withholding must equal native withholding"
                    )
            elif not command.fx_observation_reference:
                raise InvalidPostingError("Foreign income requires an FX observation reference")
            net_native = decimal_subtract(
                command.gross_amount.amount, command.withholding_amount.amount
            )
            net_accounting = decimal_subtract(
                command.accounting_gross.amount, command.accounting_withholding.amount
            )
            if net_native <= 0 or net_accounting <= 0:
                raise InvalidPostingError("A payable income right must have positive net value")
            chart = self._chart(repository, command.context)
            receivable = self._account(repository, command.context, "1410")
            income = self._account(repository, command.context, "4200")
            event_id = self._new_id("ACCOUNTING_EVENT")
            transaction_id = self._new_id("JOURNAL_TRANSACTION")
            sequence = repository.latest_sequence(str(command.context.fund_id)) + 1
            lines: list[JournalLine] = [
                self._line(
                    command.context,
                    receivable,
                    EntrySide.DEBIT,
                    Money(net_accounting, "EUR"),
                    native_amount=Money(net_native, command.gross_amount.currency),
                    instrument_id=command.instrument_id,
                    quantity=command.holding_quantity,
                    listing_id=command.listing_id,
                    fx_reference=command.fx_observation_reference,
                    classification="DIVIDEND_RECEIVABLE",
                    source_reference=command.source_reference,
                )
            ]
            if command.accounting_withholding.amount > 0:
                withholding = self._account(repository, command.context, "5400")
                lines.append(
                    self._line(
                        command.context,
                        withholding,
                        EntrySide.DEBIT,
                        command.accounting_withholding,
                        native_amount=command.withholding_amount,
                        fx_reference=command.fx_observation_reference,
                        classification="WITHHOLDING_EXPLICIT",
                        source_reference=command.source_reference,
                    )
                )
            lines.append(
                self._line(
                    command.context,
                    income,
                    EntrySide.CREDIT,
                    command.accounting_gross,
                    native_amount=command.gross_amount,
                    instrument_id=command.instrument_id,
                    quantity=command.holding_quantity,
                    listing_id=command.listing_id,
                    fx_reference=command.fx_observation_reference,
                    classification=f"{command.income_kind}_INCOME",
                    source_reference=command.source_reference,
                )
            )
            self._post_journal(
                repository,
                context=command.context,
                event_id=event_id,
                transaction_id=transaction_id,
                transaction_type="INCOME_ACCRUAL",
                source_type="CORPORATE_ACTION",
                source_reference=command.source_reference,
                correlation_id=command.correlation_id,
                idempotency_key=command.idempotency_key,
                effective_at=command.effective_at,
                sequence=sequence,
                description="M07 documented investment-income accrual",
                payload=payload,
                lines=tuple(lines),
            )
            result = OperationResult(
                "INCOME_ACCRUAL",
                transaction_id,
                sequence,
                transaction_id=transaction_id,
                event_id=event_id,
                details={
                    "gross": str(command.gross_amount.amount),
                    "withholding": str(command.withholding_amount.amount),
                    "net": str(net_native),
                    "currency": command.gross_amount.currency,
                    "income_kind": command.income_kind,
                },
            )
            self._store_idempotency(
                repository,
                command.context,
                "INCOME_ACCRUAL",
                command.idempotency_key,
                payload_hash,
                result,
            )
            del chart
            return result

    def apply_income_payment(self, command: IncomePaymentCommand) -> OperationResult:
        """Settle an existing M07 receivable into an explicit cash currency."""

        payload = {
            "fund_id": str(command.context.fund_id),
            "settlement_amount": command.settlement_amount.to_dict(),
            "accounting_amount": command.accounting_amount.to_dict(),
            "effective_at": self._timestamp(command.effective_at),
            "source_reference": command.source_reference,
            "fx_observation_reference": command.fx_observation_reference,
        }
        payload_hash = self._payload_hash(payload)
        with self._write() as repository:
            self._validate_context(repository, command.context)
            replay = self._idempotent_result(
                repository,
                str(command.context.fund_id),
                "INCOME_PAYMENT",
                command.idempotency_key,
                payload_hash,
            )
            if replay is not None:
                return replay
            if (
                repository.transaction_by_source(
                    str(command.context.fund_id), "INCOME_PAYMENT", command.source_reference
                )
                is not None
            ):
                raise DuplicateExecutionError("Income payment source has already been posted")
            if command.settlement_amount.amount <= 0 or command.accounting_amount.amount <= 0:
                raise InvalidPostingError("Income settlement amounts must be positive")
            if command.accounting_amount.currency != "EUR":
                raise AccountingCurrencyMismatchError(
                    "Income payment accounting amount must be EUR"
                )
            if command.settlement_amount.currency == "EUR":
                if command.accounting_amount.amount != command.settlement_amount.amount:
                    raise InvalidPostingError("EUR settlement must equal accounting amount")
            elif not command.fx_observation_reference:
                raise InvalidPostingError("Foreign settlement requires an FX observation reference")
            projection = self.projections.replay(repository, str(command.context.fund_id))
            receivable_balance = next(
                (line.closing_balance for line in projection.trial_balance if line.code == "1410"),
                Decimal("0"),
            )
            if command.accounting_amount.amount > receivable_balance:
                raise InvalidPostingError("Income payment exceeds the recorded receivable")
            chart = self._chart(repository, command.context)
            cash = self._account(
                repository,
                command.context,
                chart.account_for_cash(command.settlement_amount.currency).code,
            )
            receivable = self._account(repository, command.context, "1410")
            event_id = self._new_id("ACCOUNTING_EVENT")
            transaction_id = self._new_id("JOURNAL_TRANSACTION")
            sequence = repository.latest_sequence(str(command.context.fund_id)) + 1
            lines = (
                self._line(
                    command.context,
                    cash,
                    EntrySide.DEBIT,
                    command.accounting_amount,
                    native_amount=command.settlement_amount,
                    fx_reference=command.fx_observation_reference,
                    classification="INCOME_CASH_SETTLEMENT",
                    source_reference=command.source_reference,
                ),
                self._line(
                    command.context,
                    receivable,
                    EntrySide.CREDIT,
                    command.accounting_amount,
                    native_amount=command.settlement_amount,
                    fx_reference=command.fx_observation_reference,
                    classification="DIVIDEND_RECEIVABLE_SETTLEMENT",
                    source_reference=command.source_reference,
                ),
            )
            self._post_journal(
                repository,
                context=command.context,
                event_id=event_id,
                transaction_id=transaction_id,
                transaction_type="INCOME_PAYMENT",
                source_type="CORPORATE_ACTION",
                source_reference=command.source_reference,
                correlation_id=command.correlation_id,
                idempotency_key=command.idempotency_key,
                effective_at=command.effective_at,
                sequence=sequence,
                description="M07 documented investment-income payment",
                payload=payload,
                lines=lines,
            )
            self._record_cash_cost(
                repository,
                command.context,
                event_id,
                transaction_id,
                sequence,
                cash,
                command.settlement_amount,
                command.accounting_amount,
                "INCREASE",
                command.source_reference,
            )
            result = OperationResult(
                "INCOME_PAYMENT",
                transaction_id,
                sequence,
                transaction_id=transaction_id,
                event_id=event_id,
                details={
                    "settlement": str(command.settlement_amount.amount),
                    "accounting": str(command.accounting_amount.amount),
                    "currency": command.settlement_amount.currency,
                },
            )
            self._store_idempotency(
                repository,
                command.context,
                "INCOME_PAYMENT",
                command.idempotency_key,
                payload_hash,
                result,
            )
            return result

    def apply_quantity_adjustment(self, command: QuantityAdjustmentCommand) -> OperationResult:
        """Apply an exact split/reverse-split quantity transformation."""

        payload = {
            "fund_id": str(command.context.fund_id),
            "instrument_id": command.instrument_id,
            "listing_id": command.listing_id,
            "instrument_class": command.instrument_class,
            "quantity_before": str(command.quantity_before.value),
            "quantity_after": str(command.quantity_after.value),
            "ratio_numerator": str(command.ratio_numerator),
            "ratio_denominator": str(command.ratio_denominator),
            "effective_at": self._timestamp(command.effective_at),
            "source_reference": command.source_reference,
        }
        payload_hash = self._payload_hash(payload)
        with self._write() as repository:
            self._validate_context(repository, command.context)
            replay = self._idempotent_result(
                repository,
                str(command.context.fund_id),
                "QUANTITY_ADJUSTMENT",
                command.idempotency_key,
                payload_hash,
            )
            if replay is not None:
                return replay
            if command.quantity_before.value <= 0 or command.quantity_after.value <= 0:
                raise InvalidPostingError("Split quantities must be positive")
            numerator = ensure_decimal(command.ratio_numerator, field_name="ratio_numerator")
            denominator = ensure_decimal(command.ratio_denominator, field_name="ratio_denominator")
            if numerator <= 0 or denominator <= 0:
                raise InvalidPostingError("Split ratio must be positive")
            if (
                decimal_multiply(
                    command.quantity_before.value, decimal_divide(numerator, denominator)
                )
                != command.quantity_after.value
            ):
                raise InvalidPostingError("Quantity adjustment is not the exact supplied ratio")
            projection = self.projections.replay(repository, str(command.context.fund_id))
            current = projection.quantity(
                str(command.context.account_id), command.instrument_id, command.listing_id
            )
            if current.value != command.quantity_before.value:
                raise InvalidPostingError(
                    "Quantity adjustment does not match the current M03 position"
                )
            cost = projection.cost(
                str(command.context.account_id), command.instrument_id, command.listing_id
            )
            if cost is None or cost.amount <= 0:
                raise InvalidPostingError("Split requires an existing positive historical cost")
            delta = decimal_subtract(command.quantity_after.value, command.quantity_before.value)
            if delta == 0:
                raise InvalidPostingError("A zero quantity change is not a split operation")
            absolute_delta_value = delta if delta > 0 else decimal_subtract(Decimal("0"), delta)
            absolute_delta = Quantity(absolute_delta_value)
            chart = self._chart(repository, command.context)
            asset = self._account(
                repository,
                command.context,
                chart.account_for_instrument(command.instrument_class).code,
            )
            event_id = self._new_id("ACCOUNTING_EVENT")
            transaction_id = self._new_id("JOURNAL_TRANSACTION")
            sequence = repository.latest_sequence(str(command.context.fund_id)) + 1
            lines = (
                self._line(
                    command.context,
                    asset,
                    EntrySide.DEBIT,
                    cost,
                    instrument_id=command.instrument_id,
                    quantity=absolute_delta,
                    listing_id=command.listing_id,
                    classification="SPLIT_QUANTITY_RECLASSIFICATION",
                    source_reference=command.source_reference,
                ),
                self._line(
                    command.context,
                    asset,
                    EntrySide.CREDIT,
                    cost,
                    instrument_id=command.instrument_id,
                    quantity=absolute_delta,
                    listing_id=command.listing_id,
                    classification="SPLIT_QUANTITY_OFFSET",
                    source_reference=command.source_reference,
                ),
            )
            self._post_journal(
                repository,
                context=command.context,
                event_id=event_id,
                transaction_id=transaction_id,
                transaction_type="QUANTITY_ADJUSTMENT",
                source_type="CORPORATE_ACTION",
                source_reference=command.source_reference,
                correlation_id=command.correlation_id,
                idempotency_key=command.idempotency_key,
                effective_at=command.effective_at,
                sequence=sequence,
                description="M07 exact split quantity adjustment",
                payload=payload,
                lines=lines,
            )
            direction = "INCREASE" if delta > 0 else "DECREASE"
            repository.insert_quantity_movement(
                {
                    "movement_id": self._new_id("QUANTITY_MOVEMENT"),
                    "event_id": event_id,
                    "transaction_id": transaction_id,
                    "fund_id": str(command.context.fund_id),
                    "account_id": str(command.context.account_id),
                    "instrument_id": command.instrument_id,
                    "listing_id": command.listing_id,
                    "quantity_text": decimal_to_storage(absolute_delta.value),
                    "direction": direction,
                    "effective_at": self._timestamp(command.effective_at),
                    "ledger_sequence": sequence,
                    "source_reference": command.source_reference,
                }
            )
            repository.insert_cost_basis_movement(
                {
                    "movement_id": self._new_id("COST_BASIS_MOVEMENT"),
                    "event_id": event_id,
                    "transaction_id": transaction_id,
                    "fund_id": str(command.context.fund_id),
                    "account_id": str(command.context.account_id),
                    "instrument_id": command.instrument_id,
                    "listing_id": command.listing_id,
                    "quantity_text": decimal_to_storage(absolute_delta.value),
                    "cost_amount_text": decimal_to_storage(Decimal("0")),
                    "currency": cost.currency,
                    "direction": "ACQUISITION" if delta > 0 else "DISPOSAL_ALLOCATION",
                    "pool_key": self._pool_key(
                        command.context, command.instrument_id, command.listing_id
                    ),
                    "ledger_sequence": sequence,
                    "source_reference": command.source_reference,
                }
            )
            result = OperationResult(
                "QUANTITY_ADJUSTMENT",
                transaction_id,
                sequence,
                transaction_id=transaction_id,
                event_id=event_id,
                details={
                    "quantity_before": str(command.quantity_before.value),
                    "quantity_after": str(command.quantity_after.value),
                    "delta": str(delta),
                    "historical_cost": str(cost.amount),
                },
            )
            self._store_idempotency(
                repository,
                command.context,
                "QUANTITY_ADJUSTMENT",
                command.idempotency_key,
                payload_hash,
                result,
            )
            return result

    def apply_fx_conversion(self, command: FxConversionCommand) -> OperationResult:
        payload = {
            "fund_id": str(command.context.fund_id),
            "source_amount": command.source_amount.to_dict(),
            "target_amount": command.target_amount.to_dict(),
            "rate": str(command.rate.rate),
            "pair": command.rate.pair,
            "fee": command.fee.to_dict(),
            "effective_at": self._timestamp(command.effective_at),
            "source_reference": command.source_reference,
            "fx_observation_reference": command.fx_observation_reference,
        }
        payload_hash = self._payload_hash(payload)
        with self._write() as repository:
            self._validate_context(repository, command.context)
            replay = self._idempotent_result(
                repository,
                str(command.context.fund_id),
                "FX_CONVERSION",
                command.idempotency_key,
                payload_hash,
            )
            if replay is not None:
                return replay
            if command.source_amount.currency == command.target_amount.currency:
                raise InvalidPostingError("FX conversion currencies must differ")
            if command.fee.currency != "EUR" or command.fee.amount < 0:
                raise AccountingCurrencyMismatchError("FX fees must be non-negative EUR")
            expected = command.rate.convert(command.source_amount)
            if expected != command.target_amount:
                raise InvalidPostingError("FX target amount does not match the supplied rate")
            projection = self.projections.replay(repository, str(command.context.fund_id))
            source_available = projection.available_cash(
                str(command.context.account_id), command.source_amount.currency
            )
            required_source = decimal_add(
                command.source_amount.amount,
                command.fee.amount if command.source_amount.currency == "EUR" else Decimal("0"),
            )
            if required_source > source_available.amount:
                raise InsufficientCashError("FX conversion exceeds available source cash")
            if command.source_amount.currency != "EUR" and command.fee.amount > 0:
                fee_available = projection.available_cash(str(command.context.account_id), "EUR")
                if command.fee.amount > fee_available.amount:
                    raise InsufficientCashError("FX fee exceeds available EUR cash")
            source_cost = self._cash_carrying_cost(
                repository,
                str(command.context.fund_id),
                str(command.context.account_id),
                command.source_amount.currency,
                command.source_amount.amount,
            )
            target_accounting = (
                command.target_amount.amount
                if command.target_amount.currency == "EUR"
                else source_cost
            )
            chart = self._chart(repository, command.context)
            source_account = self._account(
                repository,
                command.context,
                chart.account_for_cash(command.source_amount.currency).code,
            )
            target_account = self._account(
                repository,
                command.context,
                chart.account_for_cash(command.target_amount.currency).code,
            )
            event_id = self._new_id("ACCOUNTING_EVENT")
            transaction_id = self._new_id("JOURNAL_TRANSACTION")
            sequence = repository.latest_sequence(str(command.context.fund_id)) + 1
            lines: list[JournalLine] = [
                self._line(
                    command.context,
                    target_account,
                    EntrySide.DEBIT,
                    Money(target_accounting, "EUR"),
                    native_amount=command.target_amount,
                    fx_reference=command.fx_observation_reference,
                    classification="FX_TARGET_CASH",
                    source_reference=command.source_reference,
                )
            ]
            if command.fee.amount > 0:
                lines.append(
                    self._line(
                        command.context,
                        self._account(
                            repository, command.context, chart.expense_account("FX_COMMISSION").code
                        ),
                        EntrySide.DEBIT,
                        command.fee,
                        classification="FX_COMMISSION",
                        source_reference=command.source_reference,
                    )
                )
            source_credit_amount = source_cost
            source_native = command.source_amount
            if command.source_amount.currency == "EUR":
                source_credit_amount = decimal_add(source_credit_amount, command.fee.amount)
                source_native = Money(
                    decimal_add(command.source_amount.amount, command.fee.amount),
                    "EUR",
                )
            lines.append(
                self._line(
                    command.context,
                    source_account,
                    EntrySide.CREDIT,
                    Money(source_credit_amount, "EUR"),
                    native_amount=source_native,
                    fx_reference=command.fx_observation_reference,
                    classification="FX_SOURCE_CASH",
                    source_reference=command.source_reference,
                )
            )
            if command.source_amount.currency != "EUR" and command.fee.amount > 0:
                lines.append(
                    self._line(
                        command.context,
                        self._account(
                            repository, command.context, chart.account_for_cash("EUR").code
                        ),
                        EntrySide.CREDIT,
                        command.fee,
                        native_amount=command.fee,
                        classification="FX_FEE_CASH",
                        source_reference=command.source_reference,
                    )
                )
            fx_difference = Decimal("0")
            if command.target_amount.currency == "EUR":
                fx_difference = decimal_subtract(command.target_amount.amount, source_cost)
                if fx_difference > 0:
                    lines.append(
                        self._line(
                            command.context,
                            self._account(
                                repository, command.context, chart.require_code("4500").code
                            ),
                            EntrySide.CREDIT,
                            Money(fx_difference, "EUR"),
                            classification="REALIZED_FX_GAIN",
                            source_reference=command.source_reference,
                        )
                    )
                elif fx_difference < 0:
                    lines.append(
                        self._line(
                            command.context,
                            self._account(
                                repository, command.context, chart.require_code("5700").code
                            ),
                            EntrySide.DEBIT,
                            Money(-fx_difference, "EUR"),
                            classification="REALIZED_FX_LOSS",
                            source_reference=command.source_reference,
                        )
                    )
            self._post_journal(
                repository,
                context=command.context,
                event_id=event_id,
                transaction_id=transaction_id,
                transaction_type="FX_CONVERSION",
                source_type="FX_CONVERSION",
                source_reference=command.source_reference,
                correlation_id=command.correlation_id,
                idempotency_key=command.idempotency_key,
                effective_at=command.effective_at,
                sequence=sequence,
                description="Normalized synthetic fiat currency conversion",
                payload=payload,
                lines=tuple(lines),
            )
            self._record_cash_cost(
                repository,
                command.context,
                event_id,
                transaction_id,
                sequence,
                target_account,
                command.target_amount,
                Money(target_accounting, "EUR"),
                "INCREASE",
                command.source_reference,
            )
            self._record_cash_cost(
                repository,
                command.context,
                event_id,
                transaction_id,
                sequence,
                source_account,
                source_native,
                Money(source_credit_amount, "EUR"),
                "DECREASE",
                command.source_reference,
            )
            if command.source_amount.currency != "EUR" and command.fee.amount > 0:
                self._record_cash_cost(
                    repository,
                    command.context,
                    event_id,
                    transaction_id,
                    sequence,
                    self._account(repository, command.context, chart.account_for_cash("EUR").code),
                    command.fee,
                    command.fee,
                    "DECREASE",
                    command.source_reference,
                )
            result = OperationResult(
                "FX_CONVERSION",
                transaction_id,
                sequence,
                transaction_id=transaction_id,
                event_id=event_id,
                details={
                    "source_amount": str(command.source_amount.amount),
                    "target_amount": str(command.target_amount.amount),
                    "historical_source_cost": str(source_cost),
                    "realized_fx_gain": str(max(fx_difference, Decimal("0"))),
                    "realized_fx_loss": str(max(-fx_difference, Decimal("0"))),
                    "fee": str(command.fee.amount),
                },
            )
            self._store_idempotency(
                repository,
                command.context,
                "FX_CONVERSION",
                command.idempotency_key,
                payload_hash,
                result,
            )
            return result

    def reverse_transaction(self, command: ReversalCommand) -> OperationResult:
        payload = {
            "fund_id": str(command.context.fund_id),
            "original_transaction_id": command.original_transaction_id,
            "reason": command.reason,
            "authorization_context": command.authorization_context,
            "effective_at": self._timestamp(command.effective_at),
            "source_reference": command.source_reference,
        }
        payload_hash = self._payload_hash(payload)
        with self._write() as repository:
            self._validate_context(repository, command.context)
            replay = self._idempotent_result(
                repository,
                str(command.context.fund_id),
                "REVERSAL",
                command.idempotency_key,
                payload_hash,
            )
            if replay is not None:
                return replay
            if not command.reason.strip() or not command.authorization_context.strip():
                raise InvalidReversalError("Reversal reason and authorization are required")
            original = repository.transaction_by_id(command.original_transaction_id)
            if original is None or str(original["fund_id"]) != str(command.context.fund_id):
                raise InvalidReversalError("Original transaction is not in the requested fund")
            if str(original["transaction_type"]) == "INITIAL_CAPITAL":
                raise InvalidReversalError("Initial capital cannot be reversed in M03")
            if (
                repository.reversal_for(
                    str(command.context.fund_id), command.original_transaction_id
                )
                is not None
            ):
                raise InvalidReversalError("A transaction cannot be reversed twice")
            later = repository.transactions(str(command.context.fund_id))
            original_sequence = int(original["ledger_sequence"])
            if any(
                int(row["ledger_sequence"]) > original_sequence
                and str(row["transaction_id"]) != command.original_transaction_id
                for row in later
            ):
                raise DependentTransactionError(
                    "The conservative M03 reversal policy rejects dependent history"
                )
            original_lines = repository.journal_lines(command.original_transaction_id)
            event_id = self._new_id("ACCOUNTING_EVENT")
            transaction_id = self._new_id("JOURNAL_TRANSACTION")
            sequence = repository.latest_sequence(str(command.context.fund_id)) + 1
            chart = self._chart(repository, command.context)
            reversed_lines: list[JournalLine] = []
            for row in original_lines:
                amount = Money(
                    decimal_from_storage(
                        str(row["accounting_amount_text"]), field_name="accounting_amount"
                    ),
                    "EUR",
                )
                native = None
                if row["native_amount_text"] is not None:
                    native = Money(
                        decimal_from_storage(
                            str(row["native_amount_text"]), field_name="native_amount"
                        ),
                        str(row["native_currency"]),
                    )
                reversed_lines.append(
                    self._line(
                        command.context,
                        self._account_by_id(repository, str(row["ledger_account_id"])),
                        EntrySide.CREDIT
                        if row["side"] == EntrySide.DEBIT.value
                        else EntrySide.DEBIT,
                        amount,
                        native_amount=native,
                        instrument_id=row["instrument_id"],
                        quantity=(
                            Quantity(
                                decimal_from_storage(
                                    str(row["quantity_text"]), field_name="quantity"
                                )
                            )
                            if row["quantity_text"] is not None
                            else None
                        ),
                        listing_id=row["listing_id"],
                        fx_reference=row["fx_observation_reference"],
                        classification=f"REVERSAL_{row['accounting_classification']}",
                        cost_basis_reference=row["cost_basis_reference"],
                        source_reference=command.source_reference,
                    )
                )
            reversal_reference = command.original_transaction_id
            self._post_journal(
                repository,
                context=command.context,
                event_id=event_id,
                transaction_id=transaction_id,
                transaction_type="REVERSAL",
                source_type="REVERSAL",
                source_reference=f"reversal:{reversal_reference}",
                correlation_id=command.correlation_id,
                idempotency_key=command.idempotency_key,
                effective_at=command.effective_at,
                sequence=sequence,
                description=f"Compensating reversal: {command.reason}",
                payload=payload,
                lines=tuple(reversed_lines),
                reversal_reference=reversal_reference,
            )
            original_quantity = repository.many(
                "SELECT * FROM quantity_movements WHERE transaction_id = :transaction_id",
                {"transaction_id": command.original_transaction_id},
            )
            for row in original_quantity:
                repository.insert_quantity_movement(
                    {
                        "movement_id": self._new_id("QUANTITY_MOVEMENT"),
                        "event_id": event_id,
                        "transaction_id": transaction_id,
                        "fund_id": str(command.context.fund_id),
                        "account_id": str(row["account_id"]),
                        "instrument_id": str(row["instrument_id"]),
                        "listing_id": row["listing_id"],
                        "quantity_text": str(row["quantity_text"]),
                        "direction": "DECREASE" if row["direction"] == "INCREASE" else "INCREASE",
                        "effective_at": self._timestamp(command.effective_at),
                        "ledger_sequence": sequence,
                        "source_reference": command.source_reference,
                    }
                )
            original_cost = repository.many(
                "SELECT * FROM cost_basis_movements WHERE transaction_id = :transaction_id",
                {"transaction_id": command.original_transaction_id},
            )
            for row in original_cost:
                repository.insert_cost_basis_movement(
                    {
                        "movement_id": self._new_id("COST_BASIS_MOVEMENT"),
                        "event_id": event_id,
                        "transaction_id": transaction_id,
                        "fund_id": str(command.context.fund_id),
                        "account_id": str(row["account_id"]),
                        "instrument_id": str(row["instrument_id"]),
                        "listing_id": row["listing_id"],
                        "quantity_text": str(row["quantity_text"]),
                        "cost_amount_text": str(row["cost_amount_text"]),
                        "currency": str(row["currency"]),
                        "direction": (
                            "DISPOSAL_ALLOCATION"
                            if row["direction"] == "ACQUISITION"
                            else "ACQUISITION"
                        ),
                        "pool_key": str(row["pool_key"]),
                        "ledger_sequence": sequence,
                        "source_reference": command.source_reference,
                    }
                )
            original_cash_cost = repository.many(
                "SELECT * FROM cash_cost_movements WHERE transaction_id = :transaction_id",
                {"transaction_id": command.original_transaction_id},
            )
            for row in original_cash_cost:
                repository.insert_cash_cost_movement(
                    {
                        "movement_id": self._new_id("COST_BASIS_MOVEMENT"),
                        "event_id": event_id,
                        "transaction_id": transaction_id,
                        "fund_id": str(command.context.fund_id),
                        "account_id": str(row["account_id"]),
                        "currency": str(row["currency"]),
                        "native_amount_text": str(row["native_amount_text"]),
                        "accounting_amount_text": str(row["accounting_amount_text"]),
                        "direction": "DECREASE" if row["direction"] == "INCREASE" else "INCREASE",
                        "ledger_sequence": sequence,
                        "source_reference": command.source_reference,
                    }
                )
            result = OperationResult(
                "REVERSAL",
                transaction_id,
                sequence,
                transaction_id=transaction_id,
                event_id=event_id,
                details={"original_transaction_id": command.original_transaction_id},
            )
            self._store_idempotency(
                repository,
                command.context,
                "REVERSAL",
                command.idempotency_key,
                payload_hash,
                result,
            )
            del chart
            return result

    def replay(self, fund_id: str, upto_sequence: int | None = None) -> LedgerProjection:
        with self._read() as repository:
            return self.projections.replay(repository, fund_id, upto_sequence)

    def replay_as_of(self, fund_id: str, effective_at: datetime) -> LedgerProjection:
        """Replay M03 movements known by an economic effective timestamp."""

        with self._read() as repository:
            return self.projections.replay(repository, fund_id, effective_at=effective_at)

    def reconcile(self, fund_id: str, upto_sequence: int | None = None) -> ReconciliationReport:
        with self._read() as repository:
            return ReconciliationService().reconcile(repository, fund_id, upto_sequence)

    def context(self, fund_id: str) -> dict[str, Any] | None:
        with self._read() as repository:
            return repository.context(fund_id)

    def accounts(self, fund_id: str) -> list[dict[str, Any]]:
        with self._read() as repository:
            return repository.ledger_accounts(fund_id)

    def transactions(self, fund_id: str, upto_sequence: int | None = None) -> list[dict[str, Any]]:
        with self._read() as repository:
            return repository.transactions(fund_id, upto_sequence)

    def reservation_events(self, fund_id: str) -> dict[str, list[dict[str, Any]]]:
        with self._read() as repository:
            return {
                "cash": repository.cash_reservation_events(fund_id),
                "position": repository.position_reservation_events(fund_id),
            }

    def _validate_context(
        self, repository: AccountingRepository, context: AccountingContext
    ) -> dict[str, Any]:
        stored = repository.context(str(context.fund_id))
        if stored is None:
            raise CrossFundReferenceError("Accounting context is not registered")
        if str(stored["experiment_id"]) != str(context.experiment_id):
            raise CrossFundReferenceError("Fund and experiment identifiers do not match")
        if str(stored["account_id"]) != str(context.account_id):
            raise CrossFundReferenceError("Portfolio account does not belong to the requested fund")
        if str(stored["mode"]) != "PAPER" or str(stored["base_currency"]) != "EUR":
            raise InvalidPostingError("Only PAPER funds with EUR accounting currency are supported")
        return stored

    def _chart(
        self, repository: AccountingRepository, context: AccountingContext
    ) -> ChartOfAccounts:
        currencies = ["EUR", "USD", "GBP", "JPY", "KWD"]
        for row in repository.ledger_accounts(str(context.fund_id)):
            currency = row.get("currency")
            if currency is not None and str(currency) not in currencies:
                currencies.append(str(currency))
        return ChartOfAccounts.default(FundId(str(context.fund_id)), currencies=tuple(currencies))

    def _account(
        self, repository: AccountingRepository, context: AccountingContext, code: str
    ) -> dict[str, Any]:
        row = repository.ledger_account(str(context.fund_id), code)
        if row is None:
            raise InvalidPostingError(f"Ledger account is not registered: {code}")
        return row

    @staticmethod
    def _account_by_id(repository: AccountingRepository, account_id: str) -> dict[str, Any]:
        row = repository.ledger_account_by_id(account_id)
        if row is None:
            raise InvalidPostingError("Journal line references an unknown ledger account")
        return row

    def _line(
        self,
        context: AccountingContext,
        account: dict[str, Any] | Any,
        side: EntrySide,
        amount: Money,
        *,
        native_amount: Money | None = None,
        instrument_id: str | None = None,
        quantity: Quantity | None = None,
        listing_id: str | None = None,
        fx_reference: str | None = None,
        classification: str,
        cost_basis_reference: str | None = None,
        source_reference: str | None = None,
    ) -> JournalLine:
        account_id = (
            str(account["ledger_account_id"])
            if isinstance(account, dict)
            else str(account.ledger_account_id)
        )
        return JournalLine(
            line_id=JournalLineId(self._new_id("JOURNAL_LINE")),
            ledger_account_id=LedgerAccountId(account_id),
            side=side,
            accounting_amount=amount,
            native_amount=native_amount,
            account_id=str(context.account_id),
            instrument_id=instrument_id,
            quantity=quantity,
            listing_id=listing_id,
            fx_observation_reference=fx_reference,
            accounting_classification=classification,
            cost_basis_reference=cost_basis_reference,
            source_reference=source_reference,
        )

    def _post_journal(
        self,
        repository: AccountingRepository,
        *,
        context: AccountingContext,
        event_id: str,
        transaction_id: str,
        transaction_type: str,
        source_type: str,
        source_reference: str,
        correlation_id: str,
        idempotency_key: str,
        effective_at: datetime,
        sequence: int,
        description: str,
        payload: dict[str, Any],
        lines: tuple[JournalLine, ...],
        execution_reference: str | None = None,
        order_reference: str | None = None,
        reversal_reference: str | None = None,
    ) -> JournalTransaction:
        recorded_at = ensure_aware_utc(self.clock.now())
        transaction = JournalTransaction(
            transaction_id=JournalTransactionId(transaction_id),
            experiment_id=context.experiment_id,
            fund_id=context.fund_id,
            event_id=event_id,
            transaction_type=transaction_type,
            accounting_currency="EUR",
            effective_at=effective_at,
            recorded_at=recorded_at,
            ledger_sequence=sequence,
            source_type=source_type,
            source_reference=source_reference,
            correlation_id=correlation_id,
            idempotency_key=idempotency_key,
            accounting_policy_version=self.policy.version,
            description=description,
            lines=lines,
            reversal_reference=reversal_reference,
            order_reference=order_reference,
            execution_reference=execution_reference,
        )
        repository.insert_event(
            {
                "event_id": event_id,
                "experiment_id": str(context.experiment_id),
                "fund_id": str(context.fund_id),
                "event_type": transaction_type,
                "effective_at": self._timestamp(effective_at),
                "recorded_at": self._timestamp(recorded_at),
                "source_type": source_type,
                "source_reference": source_reference,
                "payload_hash": self._payload_hash(payload),
                "payload_json": json.dumps(payload, sort_keys=True, separators=(",", ":")),
                "description": description,
                "ledger_sequence": sequence,
            }
        )
        repository.insert_journal_header(
            {
                "transaction_id": transaction_id,
                "event_id": event_id,
                "experiment_id": str(context.experiment_id),
                "fund_id": str(context.fund_id),
                "transaction_type": transaction_type,
                "accounting_currency": "EUR",
                "effective_at": self._timestamp(effective_at),
                "recorded_at": self._timestamp(recorded_at),
                "ledger_sequence": sequence,
                "source_type": source_type,
                "source_reference": source_reference,
                "correlation_id": correlation_id,
                "idempotency_key": idempotency_key,
                "accounting_policy_version": self.policy.version,
                "description": description,
                "reversal_reference": reversal_reference,
                "decision_reference": None,
                "order_reference": order_reference,
                "execution_reference": execution_reference,
            }
        )
        self._maybe_fail("after_journal_header")
        for index, line in enumerate(lines):
            repository.insert_journal_line(
                {
                    "line_id": str(line.line_id),
                    "transaction_id": transaction_id,
                    "ledger_account_id": str(line.ledger_account_id),
                    "account_id": line.account_id,
                    "side": line.side.value,
                    "accounting_amount_text": decimal_to_storage(line.accounting_amount.amount),
                    "native_amount_text": (
                        None
                        if line.native_amount is None
                        else decimal_to_storage(line.native_amount.amount)
                    ),
                    "native_currency": None
                    if line.native_amount is None
                    else line.native_amount.currency,
                    "instrument_id": line.instrument_id,
                    "quantity_text": None
                    if line.quantity is None
                    else decimal_to_storage(line.quantity.value),
                    "listing_id": line.listing_id,
                    "fx_observation_reference": line.fx_observation_reference,
                    "accounting_classification": line.accounting_classification,
                    "cost_basis_reference": line.cost_basis_reference,
                    "source_reference": line.source_reference,
                }
            )
            if index == 0:
                self._maybe_fail("after_first_journal_line")
        repository.post_journal_header(transaction_id)
        repository.insert_revision(
            {
                "revision_id": self._new_id("LEDGER_REVISION"),
                "fund_id": str(context.fund_id),
                "sequence": sequence,
                "recorded_at": self._timestamp(recorded_at),
                "transaction_id": transaction_id,
                "event_id": None,
            }
        )
        self._maybe_fail("after_journal_posted")
        return transaction

    def _post_event_only(
        self,
        repository: AccountingRepository,
        *,
        context: AccountingContext,
        event_id: str,
        event_type: str,
        source_type: str,
        source_reference: str,
        effective_at: datetime,
        sequence: int,
        payload: dict[str, Any],
        description: str,
    ) -> None:
        recorded_at = ensure_aware_utc(self.clock.now())
        repository.insert_event(
            {
                "event_id": event_id,
                "experiment_id": str(context.experiment_id),
                "fund_id": str(context.fund_id),
                "event_type": event_type,
                "effective_at": self._timestamp(effective_at),
                "recorded_at": self._timestamp(recorded_at),
                "source_type": source_type,
                "source_reference": source_reference,
                "payload_hash": self._payload_hash(payload),
                "payload_json": json.dumps(payload, sort_keys=True, separators=(",", ":")),
                "description": description,
                "ledger_sequence": sequence,
            }
        )
        repository.insert_revision(
            {
                "revision_id": self._new_id("LEDGER_REVISION"),
                "fund_id": str(context.fund_id),
                "sequence": sequence,
                "recorded_at": self._timestamp(recorded_at),
                "transaction_id": None,
                "event_id": event_id,
            }
        )
        self._maybe_fail("after_event_recorded")

    def _cash_lines(
        self, lines: list[JournalLine], chart: ChartOfAccounts
    ) -> list[tuple[JournalLine, str]]:
        codes = {str(account.ledger_account_id): account.code for account in chart.accounts}
        return [
            (line, codes[str(line.ledger_account_id)])
            for line in lines
            if str(line.ledger_account_id) in codes
            and codes[str(line.ledger_account_id)].startswith("CASH_")
        ]

    def _record_cash_cost_from_line(
        self,
        repository: AccountingRepository,
        context: AccountingContext,
        event_id: str,
        transaction_id: str,
        sequence: int,
        line: JournalLine,
        account_code: str,
        source_reference: str,
    ) -> None:
        native = line.accounting_amount if line.native_amount is None else line.native_amount
        self._record_cash_cost(
            repository,
            context,
            event_id,
            transaction_id,
            sequence,
            {"ledger_account_id": str(line.ledger_account_id)},
            native,
            line.accounting_amount,
            "INCREASE" if line.side is EntrySide.DEBIT else "DECREASE",
            source_reference,
        )
        del account_code

    def _record_cash_cost(
        self,
        repository: AccountingRepository,
        context: AccountingContext,
        event_id: str,
        transaction_id: str,
        sequence: int,
        account: dict[str, Any],
        native_amount: Money,
        accounting_amount: Money,
        direction: str,
        source_reference: str,
    ) -> None:
        repository.insert_cash_cost_movement(
            {
                "movement_id": self._new_id("COST_BASIS_MOVEMENT"),
                "event_id": event_id,
                "transaction_id": transaction_id,
                "fund_id": str(context.fund_id),
                "account_id": str(context.account_id),
                "currency": native_amount.currency,
                "native_amount_text": decimal_to_storage(native_amount.amount),
                "accounting_amount_text": decimal_to_storage(accounting_amount.amount),
                "direction": direction,
                "ledger_sequence": sequence,
                "source_reference": source_reference,
            }
        )

    def _validate_trade(self, command: AcquisitionCommand | DisposalCommand) -> Money:
        command.quantity.require_positive()
        if command.execution_price.currency != command.gross_consideration.currency:
            raise AccountingCurrencyMismatchError(
                "Execution price and gross consideration currencies differ"
            )
        expected = decimal_multiply(command.execution_price.amount, command.quantity.value)
        if expected != command.gross_consideration.amount:
            raise InvalidPostingError(
                "Gross consideration does not match quantity multiplied by price"
            )
        if command.gross_consideration.amount <= 0:
            raise InvalidPostingError("Gross consideration must be positive")
        if command.accounting_consideration is None:
            if command.gross_consideration.currency != "EUR":
                raise AccountingCurrencyMismatchError(
                    "Non-EUR acquisition or disposal requires explicit accounting consideration"
                )
            return command.gross_consideration
        if (
            command.accounting_consideration.currency != "EUR"
            or command.accounting_consideration.amount <= 0
        ):
            raise AccountingCurrencyMismatchError("Accounting consideration must be positive EUR")
        if command.gross_consideration.currency != "EUR" and not (
            command.fx_observation_reference and command.fx_observation_reference.strip()
        ):
            raise InvalidPostingError(
                "Non-EUR acquisition or disposal requires an FX observation reference"
            )
        if (
            command.gross_consideration.currency == "EUR"
            and command.accounting_consideration.amount != command.gross_consideration.amount
        ):
            raise InvalidPostingError(
                "EUR accounting consideration must equal the gross consideration"
            )
        return command.accounting_consideration

    @staticmethod
    def _validate_commission(commission: Money) -> Money:
        if commission.currency != "EUR" or commission.amount < 0:
            raise AccountingCurrencyMismatchError("Commission must be a non-negative EUR amount")
        return commission

    def _validate_trade_cash(
        self,
        projection: LedgerProjection,
        command: AcquisitionCommand | DisposalCommand,
        total_eur: Decimal,
        native_gross: Decimal,
        *,
        allow_reservation: bool,
        reserved_amount: Money | None = None,
        cash_is_receipt: bool = False,
    ) -> None:
        if cash_is_receipt:
            return
        currency = command.gross_consideration.currency
        if currency == "EUR":
            required = total_eur
            available = projection.available_cash(str(command.context.account_id), "EUR")
            reserved = (
                reserved_amount.amount
                if allow_reservation
                and reserved_amount is not None
                and reserved_amount.currency == "EUR"
                else Decimal("0")
            )
            if required > decimal_add(available.amount, reserved):
                raise InsufficientCashError("Acquisition exceeds available cash")
            return
        available_native = projection.available_cash(str(command.context.account_id), currency)
        reserved_native = (
            reserved_amount.amount
            if allow_reservation
            and reserved_amount is not None
            and reserved_amount.currency == currency
            else Decimal("0")
        )
        if native_gross > decimal_add(available_native.amount, reserved_native):
            raise InsufficientCashError("Acquisition exceeds available native cash")
        if command.commission.amount > 0:
            available_eur = projection.available_cash(str(command.context.account_id), "EUR")
            if command.commission.amount > available_eur.amount:
                raise InsufficientCashError("Acquisition commission exceeds available EUR cash")

    def _validate_cash_reservation_for_trade(
        self,
        state: CashReservationState | None,
        row: dict[str, Any] | None,
        command: AcquisitionCommand,
        amount: Money,
    ) -> None:
        if state is None or row is None:
            raise InvalidReservationError("Cash reservation was not found")
        if str(row["fund_id"]) != str(command.context.fund_id):
            raise CrossFundReferenceError("Cash reservation belongs to another fund")
        if str(row["account_id"]) != str(command.context.account_id):
            raise CrossFundReferenceError("Cash reservation belongs to another account")
        if state.currency != amount.currency:
            raise InvalidReservationError(
                "Cash reservation currency is incompatible with acquisition"
            )
        if amount.amount > state.remaining_amount.amount:
            raise InvalidReservationError("Acquisition exceeds the referenced cash reservation")

    def _consume_cash_reservation_for_trade(
        self,
        repository: AccountingRepository,
        context: AccountingContext,
        event_id: str,
        reservation_id: str,
        amount: Money,
        effective_at: datetime,
        source_reference: str,
        idempotency_key: str,
        sequence: int,
        state: CashReservationState | None,
        row: dict[str, Any] | None,
    ) -> None:
        if state is None or row is None:
            raise InvalidReservationError("Cash reservation was not found")
        new_state = state.consume(amount)
        event_type = (
            ReservationEventType.CONSUMED
            if new_state.status is ReservationStatus.CONSUMED
            else ReservationEventType.PARTIALLY_CONSUMED
        )
        repository.insert_cash_reservation_event(
            self._cash_reservation_values(
                context,
                event_id,
                reservation_id,
                event_type,
                amount,
                effective_at,
                source_reference,
                idempotency_key,
                sequence,
                None,
                None,
                state.currency,
            )
        )

    def _consume_position_reservation_for_trade(
        self,
        repository: AccountingRepository,
        context: AccountingContext,
        event_id: str,
        reservation_id: str,
        quantity: Quantity,
        effective_at: datetime,
        source_reference: str,
        idempotency_key: str,
        sequence: int,
        state: PositionReservationState | None,
        row: dict[str, Any] | None,
    ) -> None:
        if state is None or row is None:
            raise InvalidReservationError("Position reservation was not found")
        new_state = state.consume(quantity)
        event_type = (
            ReservationEventType.CONSUMED
            if new_state.status is ReservationStatus.CONSUMED
            else ReservationEventType.PARTIALLY_CONSUMED
        )
        command = CreatePositionReservationCommand(
            context=context,
            instrument_id=str(row["instrument_id"]),
            listing_id=row["listing_id"],
            quantity=quantity,
            effective_at=effective_at,
            idempotency_key=idempotency_key,
            source_reference=source_reference,
            reservation_id=reservation_id,
        )
        repository.insert_position_reservation_event(
            self._position_reservation_values(
                context,
                event_id,
                reservation_id,
                event_type,
                command,
                quantity,
                sequence,
            )
        )

    def _cash_reservation_state(
        self, repository: AccountingRepository, reservation_id: str
    ) -> tuple[CashReservationState | None, dict[str, Any] | None]:
        rows = repository.many(
            """
            SELECT * FROM cash_reservation_events
            WHERE reservation_id = :reservation_id ORDER BY ledger_sequence, event_id
            """,
            {"reservation_id": reservation_id},
        )
        if not rows:
            return None, None
        state: CashReservationState | None = None
        for row in rows:
            amount = Money(
                decimal_from_storage(str(row["amount_text"]), field_name="reservation_amount"),
                str(row["currency"]),
            )
            event_type = ReservationEventType(str(row["event_type"]))
            if event_type is ReservationEventType.CREATED:
                if state is not None:
                    raise InvalidReservationError("Cash reservation has duplicate creation")
                state = CashReservationState.create(amount)
            elif state is None:
                raise InvalidReservationError("Cash reservation starts without creation")
            elif event_type in {
                ReservationEventType.PARTIALLY_CONSUMED,
                ReservationEventType.CONSUMED,
            }:
                state = state.consume(amount)
            elif event_type in {
                ReservationEventType.PARTIALLY_RELEASED,
                ReservationEventType.RELEASED,
            }:
                state = state.release(amount)
            else:
                if amount.amount != state.remaining_amount.amount:
                    raise InvalidReservationError(
                        "Cash expiry amount must equal remaining reservation"
                    )
                state = state.expire()
        representative = dict(rows[-1])
        creation = next(
            row for row in rows if str(row["event_type"]) == ReservationEventType.CREATED.value
        )
        representative["expiry_at"] = creation["expiry_at"]
        return state, representative

    def _position_reservation_state(
        self, repository: AccountingRepository, reservation_id: str
    ) -> tuple[PositionReservationState | None, dict[str, Any] | None]:
        rows = repository.many(
            """
            SELECT * FROM position_reservation_events
            WHERE reservation_id = :reservation_id ORDER BY ledger_sequence, event_id
            """,
            {"reservation_id": reservation_id},
        )
        if not rows:
            return None, None
        state: PositionReservationState | None = None
        for row in rows:
            quantity = Quantity(
                decimal_from_storage(str(row["quantity_text"]), field_name="reservation_quantity")
            )
            event_type = ReservationEventType(str(row["event_type"]))
            if event_type is ReservationEventType.CREATED:
                if state is not None:
                    raise InvalidReservationError("Position reservation has duplicate creation")
                state = PositionReservationState.create(quantity)
            elif state is None:
                raise InvalidReservationError("Position reservation starts without creation")
            elif event_type in {
                ReservationEventType.PARTIALLY_CONSUMED,
                ReservationEventType.CONSUMED,
            }:
                state = state.consume(quantity)
            elif event_type in {
                ReservationEventType.PARTIALLY_RELEASED,
                ReservationEventType.RELEASED,
            }:
                state = state.release(quantity)
            else:
                if quantity.value != state.remaining_quantity.value:
                    raise InvalidReservationError(
                        "Position expiry quantity must equal remaining reservation"
                    )
                state = state.expire()
        representative = dict(rows[-1])
        creation = next(
            row for row in rows if str(row["event_type"]) == ReservationEventType.CREATED.value
        )
        representative["expiry_at"] = creation["expiry_at"]
        return state, representative

    def _adjust_cash_state(
        self,
        state: CashReservationState,
        event_kind: str,
        amount: Money,
        effective_at: datetime,
        stored: dict[str, Any],
    ) -> tuple[CashReservationState, ReservationEventType]:
        kind = event_kind.upper()
        if kind == "CONSUME":
            new_state = state.consume(amount)
            event = (
                ReservationEventType.CONSUMED
                if new_state.status is ReservationStatus.CONSUMED
                else ReservationEventType.PARTIALLY_CONSUMED
            )
        elif kind == "RELEASE":
            new_state = state.release(amount)
            event = (
                ReservationEventType.RELEASED
                if new_state.status is ReservationStatus.RELEASED
                else ReservationEventType.PARTIALLY_RELEASED
            )
        elif kind == "EXPIRE":
            expiry = stored.get("expiry_at")
            if expiry is None or self._parse_timestamp(str(expiry)) > ensure_aware_utc(
                effective_at
            ):
                raise InvalidReservationError(
                    "Cash reservation cannot expire before its explicit expiry"
                )
            if amount.amount != state.remaining_amount.amount:
                raise InvalidReservationError(
                    "Expiration must release the complete remaining reservation"
                )
            new_state = state.expire()
            event = ReservationEventType.EXPIRED
        else:
            raise InvalidReservationError("Unsupported cash reservation adjustment")
        return new_state, event

    def _adjust_position_state(
        self,
        state: PositionReservationState,
        event_kind: str,
        quantity: Quantity,
        effective_at: datetime,
        stored: dict[str, Any],
    ) -> tuple[PositionReservationState, ReservationEventType]:
        kind = event_kind.upper()
        if kind == "CONSUME":
            new_state = state.consume(quantity)
            event = (
                ReservationEventType.CONSUMED
                if new_state.status is ReservationStatus.CONSUMED
                else ReservationEventType.PARTIALLY_CONSUMED
            )
        elif kind == "RELEASE":
            new_state = state.release(quantity)
            event = (
                ReservationEventType.RELEASED
                if new_state.status is ReservationStatus.RELEASED
                else ReservationEventType.PARTIALLY_RELEASED
            )
        elif kind == "EXPIRE":
            expiry = stored.get("expiry_at")
            if expiry is None or self._parse_timestamp(str(expiry)) > ensure_aware_utc(
                effective_at
            ):
                raise InvalidReservationError(
                    "Position reservation cannot expire before its explicit expiry"
                )
            if quantity.value != state.remaining_quantity.value:
                raise InvalidReservationError(
                    "Expiration must release the complete remaining reservation"
                )
            new_state = state.expire()
            event = ReservationEventType.EXPIRED
        else:
            raise InvalidReservationError("Unsupported position reservation adjustment")
        return new_state, event

    def _cash_reservation_values(
        self,
        context: AccountingContext,
        event_id: str,
        reservation_id: str,
        event_type: ReservationEventType,
        amount: Money,
        effective_at: datetime,
        source_reference: str,
        idempotency_key: str,
        sequence: int,
        order_reference: str | None,
        expiry_at: datetime | None,
        currency: str | None = None,
    ) -> dict[str, Any]:
        return {
            "event_id": event_id,
            "reservation_id": reservation_id,
            "fund_id": str(context.fund_id),
            "account_id": str(context.account_id),
            "currency": currency or amount.currency,
            "event_type": event_type.value,
            "amount_text": decimal_to_storage(amount.amount),
            "created_at": self._timestamp(self.clock.now()),
            "effective_at": self._timestamp(effective_at),
            "source_reference": source_reference,
            "order_reference": order_reference,
            "expiry_at": None if expiry_at is None else self._timestamp(expiry_at),
            "idempotency_key": idempotency_key,
            "ledger_sequence": sequence,
        }

    def _position_reservation_values(
        self,
        context: AccountingContext,
        event_id: str,
        reservation_id: str,
        event_type: ReservationEventType,
        command: CreatePositionReservationCommand,
        quantity: Quantity,
        sequence: int,
    ) -> dict[str, Any]:
        return {
            "event_id": event_id,
            "reservation_id": reservation_id,
            "fund_id": str(context.fund_id),
            "account_id": str(context.account_id),
            "instrument_id": command.instrument_id,
            "listing_id": command.listing_id,
            "event_type": event_type.value,
            "quantity_text": decimal_to_storage(quantity.value),
            "created_at": self._timestamp(self.clock.now()),
            "effective_at": self._timestamp(command.effective_at),
            "source_reference": command.source_reference,
            "order_reference": command.order_reference,
            "expiry_at": None if command.expiry_at is None else self._timestamp(command.expiry_at),
            "idempotency_key": command.idempotency_key,
            "ledger_sequence": sequence,
        }

    def _position_adjustment_values(
        self,
        context: AccountingContext,
        event_id: str,
        reservation_id: str,
        event_type: ReservationEventType,
        command: AdjustPositionReservationCommand,
        sequence: int,
        stored: dict[str, Any],
    ) -> dict[str, Any]:
        return {
            "event_id": event_id,
            "reservation_id": reservation_id,
            "fund_id": str(context.fund_id),
            "account_id": str(context.account_id),
            "instrument_id": str(stored["instrument_id"]),
            "listing_id": stored["listing_id"],
            "event_type": event_type.value,
            "quantity_text": decimal_to_storage(command.quantity.value),
            "created_at": self._timestamp(self.clock.now()),
            "effective_at": self._timestamp(command.effective_at),
            "source_reference": command.source_reference,
            "order_reference": command.order_reference,
            "expiry_at": None,
            "idempotency_key": command.idempotency_key,
            "ledger_sequence": sequence,
        }

    def _cash_carrying_cost(
        self,
        repository: AccountingRepository,
        fund_id: str,
        account_id: str,
        currency: str,
        amount: Decimal,
    ) -> Decimal:
        requested = ensure_decimal(amount, field_name="cash_amount")
        native_total = Decimal("0")
        accounting_total = Decimal("0")
        Decimal("0")
        for row in repository.cash_cost_movements(fund_id):
            if str(row["account_id"]) != account_id or str(row["currency"]) != currency:
                continue
            native = decimal_from_storage(
                str(row["native_amount_text"]), field_name="cash_native_amount"
            )
            accounting = decimal_from_storage(
                str(row["accounting_amount_text"]), field_name="cash_accounting_amount"
            )
            if row["direction"] == "INCREASE":
                native_total = decimal_add(native_total, native)
                accounting_total = decimal_add(accounting_total, accounting)
            else:
                if native > native_total:
                    raise InsufficientCashError("Cash carrying-cost history is inconsistent")
                if native == native_total:
                    consumed_cost = accounting_total
                else:
                    consumed_cost = decimal_multiply(
                        accounting_total,
                        decimal_divide(native, native_total),
                    )
                native_total = decimal_subtract(native_total, native)
                accounting_total = decimal_subtract(accounting_total, consumed_cost)
            if native_total < 0 or accounting_total < 0:
                raise InvalidPostingError("Cash carrying-cost history became negative")
        if requested > native_total:
            raise InsufficientCashError("Requested cash exceeds carrying-cost pool")
        if requested == native_total:
            return accounting_total
        if native_total == 0:
            raise InsufficientCashError("No carrying cost exists for the requested cash")
        return decimal_multiply(accounting_total, decimal_divide(requested, native_total))

    def _pool_key(
        self, context: AccountingContext, instrument_id: str, listing_id: str | None
    ) -> str:
        return f"{context.account_id}|{instrument_id}|{listing_id or '-'}"

    def _cash_reservation_payload(
        self, command: CreateCashReservationCommand, operation: str
    ) -> dict[str, Any]:
        return {
            "fund_id": str(command.context.fund_id),
            "account_id": str(command.context.account_id),
            "amount": command.amount.to_dict(),
            "operation": operation,
            "effective_at": self._timestamp(command.effective_at),
            "source_reference": command.source_reference,
            "reservation_id": command.reservation_id,
            "expiry_at": None if command.expiry_at is None else self._timestamp(command.expiry_at),
        }

    def _position_reservation_payload(
        self, command: CreatePositionReservationCommand, operation: str
    ) -> dict[str, Any]:
        return {
            "fund_id": str(command.context.fund_id),
            "account_id": str(command.context.account_id),
            "instrument_id": command.instrument_id,
            "listing_id": command.listing_id,
            "quantity": str(command.quantity.value),
            "operation": operation,
            "effective_at": self._timestamp(command.effective_at),
            "source_reference": command.source_reference,
            "reservation_id": command.reservation_id,
        }

    def _trade_payload(
        self, command: AcquisitionCommand | DisposalCommand, operation: str
    ) -> dict[str, Any]:
        allocation_numerator = (
            command.cost_basis_allocation_numerator
            if isinstance(command, DisposalCommand)
            else None
        )
        allocation_denominator = (
            command.cost_basis_allocation_denominator
            if isinstance(command, DisposalCommand)
            else None
        )
        return {
            "operation": operation,
            "fund_id": str(command.context.fund_id),
            "experiment_id": str(command.context.experiment_id),
            "account_id": str(command.context.account_id),
            "execution_id": command.execution_id,
            "instrument_id": command.instrument_id,
            "listing_id": command.listing_id,
            "instrument_class": command.instrument_class,
            "quantity": str(command.quantity.value),
            "execution_price": command.execution_price.to_dict(),
            "gross_consideration": command.gross_consideration.to_dict(),
            "commission": command.commission.to_dict(),
            "accounting_consideration": (
                None
                if command.accounting_consideration is None
                else command.accounting_consideration.to_dict()
            ),
            "effective_at": self._timestamp(command.effective_at),
            "source_reference": command.source_reference,
            "reservation_id": command.reservation_id,
            "fx_observation_reference": command.fx_observation_reference,
            "cost_basis_allocation_numerator": (
                None if allocation_numerator is None else str(allocation_numerator)
            ),
            "cost_basis_allocation_denominator": (
                None if allocation_denominator is None else str(allocation_denominator)
            ),
        }

    def _idempotent_result(
        self,
        repository: AccountingRepository,
        fund_id: str,
        operation_type: str,
        key: str,
        payload_hash: str,
    ) -> OperationResult | None:
        if not key.strip():
            raise InvalidPostingError("An idempotency key is required")
        row = repository.idempotency(fund_id, operation_type, key)
        if row is None:
            return None
        if str(row["payload_hash"]) != payload_hash:
            raise IdempotencyConflictError("Idempotency key was reused with a different command")
        data = json.loads(str(row["result_json"]))
        return OperationResult(
            operation_type=str(data["operation_type"]),
            result_reference=str(data["result_reference"]),
            ledger_sequence=int(data["ledger_sequence"]),
            transaction_id=data.get("transaction_id"),
            event_id=data.get("event_id"),
            idempotent_replay=True,
            details=data.get("details"),
        )

    def _store_idempotency(
        self,
        repository: AccountingRepository,
        context: AccountingContext,
        operation_type: str,
        key: str,
        payload_hash: str,
        result: OperationResult,
    ) -> None:
        repository.insert_idempotency(
            {
                "idempotency_id": self._new_id("IDEMPOTENCY"),
                "fund_id": str(context.fund_id),
                "operation_type": operation_type,
                "idempotency_key": key,
                "payload_hash": payload_hash,
                "result_type": operation_type,
                "result_reference": result.result_reference,
                "result_json": json.dumps(result.to_dict(), sort_keys=True, separators=(",", ":")),
                "created_at": self._timestamp(self.clock.now()),
            }
        )

    def _maybe_fail(self, point: str) -> None:
        if self.failure_injector is not None:
            self.failure_injector(point)

    @staticmethod
    def _timestamp(value: datetime) -> str:
        return ensure_aware_utc(value).isoformat().replace("+00:00", "Z")

    @staticmethod
    def _parse_timestamp(value: str) -> datetime:
        return ensure_aware_utc(datetime.fromisoformat(value.replace("Z", "+00:00")))

    @staticmethod
    def _payload_hash(payload: dict[str, Any]) -> str:
        encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return sha256(encoded.encode("utf-8")).hexdigest()

    @staticmethod
    def _stable_identifier(prefix: str, value: str) -> str:
        stable = uuid5(NAMESPACE_URL, f"hermes-capital:{prefix}:{value}")
        return f"{prefix}-{stable}"

    @staticmethod
    def _new_id(prefix: str) -> str:
        return new_identifier(prefix)

    @staticmethod
    def _require_positive_money(value: Money, label: str) -> None:
        if value.amount <= 0:
            raise InvalidReservationError(f"{label} amount must be strictly positive")
