"""Deterministic replay and derived projections from authoritative movements."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any

from hermes_capital.domain.accounting import EntrySide, ReservationEventType
from hermes_capital.domain.accounting.exceptions import LedgerIntegrityError
from hermes_capital.domain.common.precision import decimal_add, decimal_subtract
from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.common.time import ensure_aware_utc
from hermes_capital.domain.money import Money
from hermes_capital.infrastructure.database.decimal_codec import decimal_from_storage
from hermes_capital.infrastructure.repositories.accounting_repository import AccountingRepository


def _add(mapping: dict[str, Decimal], key: str, amount: Decimal) -> None:
    mapping[key] = decimal_add(mapping.get(key, Decimal("0")), amount)


def _pool_key(account_id: str, instrument_id: str, listing_id: str | None) -> str:
    return f"{account_id}|{instrument_id}|{listing_id or '-'}"


@dataclass(frozen=True, slots=True)
class TrialBalanceLine:
    """One account line in the accounting trial balance."""

    code: str
    account_class: str
    debit: Decimal
    credit: Decimal
    closing_balance: Decimal
    currency: str

    def to_dict(self) -> dict[str, str]:
        return {
            "code": self.code,
            "account_class": self.account_class,
            "debit": str(self.debit),
            "credit": str(self.credit),
            "closing_balance": str(self.closing_balance),
            "currency": self.currency,
        }


@dataclass(slots=True)
class LedgerProjection:
    """Rebuildable financial view; it is never authoritative by itself."""

    fund_id: str
    ledger_revision: int = 0
    cash_balances: dict[str, Decimal] = field(default_factory=dict)
    reserved_cash: dict[str, Decimal] = field(default_factory=dict)
    quantities: dict[str, Decimal] = field(default_factory=dict)
    reserved_quantities: dict[str, Decimal] = field(default_factory=dict)
    cost_basis: dict[str, tuple[Decimal, str]] = field(default_factory=dict)
    realized_gains: Decimal = Decimal("0")
    realized_losses: Decimal = Decimal("0")
    expenses: dict[str, Decimal] = field(default_factory=dict)
    initial_capital: Decimal = Decimal("0")
    trial_balance: tuple[TrialBalanceLine, ...] = ()

    def cash(self, account_id: str, currency: str) -> Money:
        key = f"{account_id}|{currency.upper()}"
        return Money(self.cash_balances.get(key, Decimal("0")), currency.upper())

    def reserved(self, account_id: str, currency: str) -> Money:
        key = f"{account_id}|{currency.upper()}"
        return Money(self.reserved_cash.get(key, Decimal("0")), currency.upper())

    def available_cash(self, account_id: str, currency: str) -> Money:
        total = self.cash(account_id, currency)
        reserved = self.reserved(account_id, currency)
        available = decimal_subtract(total.amount, reserved.amount)
        if available < 0:
            raise LedgerIntegrityError("Available cash is negative in replay")
        return Money(available, total.currency)

    def quantity(self, account_id: str, instrument_id: str, listing_id: str | None) -> Quantity:
        return Quantity(
            self.quantities.get(_pool_key(account_id, instrument_id, listing_id), Decimal("0"))
        )

    def reserved_quantity(
        self, account_id: str, instrument_id: str, listing_id: str | None
    ) -> Quantity:
        return Quantity(
            self.reserved_quantities.get(
                _pool_key(account_id, instrument_id, listing_id), Decimal("0")
            )
        )

    def available_quantity(
        self, account_id: str, instrument_id: str, listing_id: str | None
    ) -> Quantity:
        held = self.quantity(account_id, instrument_id, listing_id)
        reserved = self.reserved_quantity(account_id, instrument_id, listing_id)
        return held - reserved

    def cost(self, account_id: str, instrument_id: str, listing_id: str | None) -> Money | None:
        value = self.cost_basis.get(_pool_key(account_id, instrument_id, listing_id))
        if value is None:
            return None
        amount, currency = value
        return Money(amount, currency)

    def to_dict(self) -> dict[str, Any]:
        return {
            "fund_id": self.fund_id,
            "ledger_revision": self.ledger_revision,
            "cash_balances": {key: str(value) for key, value in sorted(self.cash_balances.items())},
            "available_cash": {
                key: str(decimal_subtract(value, self.reserved_cash.get(key, Decimal("0"))))
                for key, value in sorted(self.cash_balances.items())
            },
            "reserved_cash": {key: str(value) for key, value in sorted(self.reserved_cash.items())},
            "quantities": {key: str(value) for key, value in sorted(self.quantities.items())},
            "reserved_quantities": {
                key: str(value) for key, value in sorted(self.reserved_quantities.items())
            },
            "cost_basis": {
                key: {"amount": str(amount), "currency": currency}
                for key, (amount, currency) in sorted(self.cost_basis.items())
            },
            "realized_gains": str(self.realized_gains),
            "realized_losses": str(self.realized_losses),
            "expenses": {key: str(value) for key, value in sorted(self.expenses.items())},
            "initial_capital": str(self.initial_capital),
            "trial_balance": [line.to_dict() for line in self.trial_balance],
        }


class ProjectionService:
    """Replay authoritative rows without external data or mutable snapshots."""

    def replay(
        self,
        repository: AccountingRepository,
        fund_id: str,
        upto_sequence: int | None = None,
        effective_at: datetime | None = None,
    ) -> LedgerProjection:
        projection = LedgerProjection(fund_id=fund_id)
        effective_text = (
            None
            if effective_at is None
            else ensure_aware_utc(effective_at).isoformat().replace("+00:00", "Z")
        )
        rows = repository.journal_rows(fund_id, upto_sequence, effective_text)
        account_totals: dict[str, tuple[Decimal, Decimal, str, str]] = {}
        for row in rows:
            sequence = int(row["ledger_sequence"])
            projection.ledger_revision = max(projection.ledger_revision, sequence)
            amount = decimal_from_storage(
                str(row["accounting_amount_text"]), field_name="accounting_amount"
            )
            code = str(row["ledger_account_code"])
            account_class = str(row["account_class"])
            debit, credit, _, _ = account_totals.get(
                code,
                (Decimal("0"), Decimal("0"), account_class, str(row["accounting_currency"])),
            )
            if row["side"] == EntrySide.DEBIT.value:
                debit = decimal_add(debit, amount)
                signed = amount
            else:
                credit = decimal_add(credit, amount)
                signed = decimal_subtract(Decimal("0"), amount)
            account_totals[code] = (debit, credit, account_class, str(row["accounting_currency"]))
            if code.startswith("CASH_"):
                cash_currency = str(row["native_currency"] or code[5:]).upper()
                cash_amount = (
                    decimal_from_storage(
                        str(row["native_amount_text"]), field_name="native_cash_amount"
                    )
                    if row["native_amount_text"] is not None
                    else amount
                )
                cash_key = f"{self._account_id_for_row(row)}|{cash_currency}"
                _add(
                    projection.cash_balances,
                    cash_key,
                    cash_amount
                    if row["side"] == EntrySide.DEBIT.value
                    else decimal_subtract(Decimal("0"), cash_amount),
                )
            if code == "3100":
                projection.initial_capital = decimal_add(
                    projection.initial_capital,
                    amount
                    if row["side"] == EntrySide.CREDIT.value
                    else decimal_subtract(Decimal("0"), amount),
                )
            if account_class == "EXPENSE":
                _add(
                    projection.expenses,
                    code,
                    amount
                    if row["side"] == EntrySide.DEBIT.value
                    else decimal_subtract(Decimal("0"), amount),
                )
            if code in {"4100", "4400", "4500"}:
                projection.realized_gains = decimal_add(
                    projection.realized_gains,
                    amount
                    if row["side"] == EntrySide.CREDIT.value
                    else decimal_subtract(Decimal("0"), amount),
                )
            if code in {"5500", "5600", "5700"}:
                projection.realized_losses = decimal_add(
                    projection.realized_losses,
                    amount
                    if row["side"] == EntrySide.DEBIT.value
                    else decimal_subtract(Decimal("0"), amount),
                )

        projection.trial_balance = tuple(
            TrialBalanceLine(
                code=code,
                account_class=account_class,
                debit=debit,
                credit=credit,
                closing_balance=(
                    decimal_subtract(debit, credit)
                    if account_class in {"ASSET", "EXPENSE"}
                    else decimal_subtract(credit, debit)
                ),
                currency=currency,
            )
            for code, (debit, credit, account_class, currency) in sorted(account_totals.items())
        )

        for row in repository.quantity_movements(fund_id, upto_sequence, effective_text):
            key = _pool_key(str(row["account_id"]), str(row["instrument_id"]), row["listing_id"])
            quantity = decimal_from_storage(str(row["quantity_text"]), field_name="quantity")
            signed = (
                quantity
                if row["direction"] == "INCREASE"
                else decimal_subtract(Decimal("0"), quantity)
            )
            _add(projection.quantities, key, signed)
            if projection.quantities[key] < 0:
                raise LedgerIntegrityError("Replay produced a negative instrument quantity")
            projection.ledger_revision = max(
                projection.ledger_revision, int(row["ledger_sequence"])
            )

        projection.reserved_cash = self._replay_cash_reservations(
            repository.cash_reservation_events(fund_id, upto_sequence, effective_text), projection
        )
        projection.reserved_quantities = self._replay_position_reservations(
            repository.position_reservation_events(fund_id, upto_sequence, effective_text),
            projection,
        )
        for key, value in projection.reserved_quantities.items():
            if value > projection.quantities.get(key, Decimal("0")):
                raise LedgerIntegrityError("Replay produced an over-reserved instrument quantity")

        cost_quantities: dict[str, Decimal] = {}
        for row in repository.cost_basis_movements(fund_id, upto_sequence, effective_text):
            key = str(row["pool_key"])
            quantity = decimal_from_storage(str(row["quantity_text"]), field_name="cost_quantity")
            amount = decimal_from_storage(str(row["cost_amount_text"]), field_name="cost_amount")
            current_quantity = cost_quantities.get(key, Decimal("0"))
            current_cost, currency = projection.cost_basis.get(
                key, (Decimal("0"), str(row["currency"]))
            )
            if row["direction"] == "ACQUISITION":
                cost_quantities[key] = decimal_add(current_quantity, quantity)
                projection.cost_basis[key] = (decimal_add(current_cost, amount), currency)
            elif row["direction"] == "DISPOSAL_ALLOCATION":
                next_quantity = decimal_subtract(current_quantity, quantity)
                next_cost = decimal_subtract(current_cost, amount)
                if next_quantity < 0 or next_cost < 0:
                    raise LedgerIntegrityError("Replay produced a negative cost basis")
                cost_quantities[key] = next_quantity
                projection.cost_basis[key] = (
                    Decimal("0") if next_quantity == 0 else next_cost,
                    currency,
                )
            elif row["direction"] == "REVERSAL":
                cost_quantities[key] = decimal_add(current_quantity, quantity)
                projection.cost_basis[key] = (decimal_add(current_cost, amount), currency)
            projection.ledger_revision = max(
                projection.ledger_revision, int(row["ledger_sequence"])
            )

        for key, cost_quantity in cost_quantities.items():
            if cost_quantity != projection.quantities.get(key, Decimal("0")):
                raise LedgerIntegrityError("Cost-basis quantity diverges from held quantity")
        if any(value < 0 for value in projection.cash_balances.values()):
            raise LedgerIntegrityError("Replay produced a negative cash balance")
        for key, (amount, _) in list(projection.cost_basis.items()):
            if projection.quantities.get(key, Decimal("0")) == 0 and amount != 0:
                raise LedgerIntegrityError("Replay retained cost basis for a closed holding")
        return projection

    @staticmethod
    def _account_id_for_row(row: dict[str, Any]) -> str:
        account_id = row.get("account_id")
        if account_id is None:
            raise LedgerIntegrityError("Cash journal line is missing a portfolio account")
        return str(account_id)

    def _replay_cash_reservations(
        self, rows: list[dict[str, Any]], projection: LedgerProjection
    ) -> dict[str, Decimal]:
        states: dict[str, tuple[Decimal, Decimal, str, str]] = {}
        for row in rows:
            reservation = str(row["reservation_id"])
            amount = decimal_from_storage(str(row["amount_text"]), field_name="reservation_amount")
            if amount <= 0:
                raise LedgerIntegrityError("Cash reservation event amount must be positive")
            event_type = ReservationEventType(str(row["event_type"]))
            currency = str(row["currency"]).upper()
            account_id = str(row["account_id"])
            initial, remaining, account_currency, stored_account_id = states.get(
                reservation, (Decimal("0"), Decimal("0"), currency, account_id)
            )
            if currency != account_currency or account_id != stored_account_id:
                raise LedgerIntegrityError("Cash reservation identity changed during replay")
            if event_type is ReservationEventType.CREATED:
                if initial != 0:
                    raise LedgerIntegrityError("Cash reservation was created more than once")
                initial = amount
                remaining = amount
            else:
                remaining = decimal_subtract(remaining, amount)
                if remaining < 0:
                    raise LedgerIntegrityError("Cash reservation was consumed or released twice")
            states[reservation] = (initial, remaining, account_currency, stored_account_id)
            projection.ledger_revision = max(
                projection.ledger_revision, int(row["ledger_sequence"])
            )
        result: dict[str, Decimal] = {}
        for _, (_, remaining, currency, account_id) in states.items():
            key = f"{account_id}|{currency}"
            result[key] = decimal_add(result.get(key, Decimal("0")), remaining)
        return result

    def _replay_position_reservations(
        self, rows: list[dict[str, Any]], projection: LedgerProjection
    ) -> dict[str, Decimal]:
        states: dict[str, tuple[Decimal, Decimal, str, str, str | None]] = {}
        for row in rows:
            reservation = str(row["reservation_id"])
            amount = decimal_from_storage(
                str(row["quantity_text"]), field_name="reservation_quantity"
            )
            if amount <= 0:
                raise LedgerIntegrityError("Position reservation event quantity must be positive")
            event_type = ReservationEventType(str(row["event_type"]))
            account_id = str(row["account_id"])
            instrument_id = str(row["instrument_id"])
            listing_id = row["listing_id"]
            initial, remaining, stored_account, stored_instrument, stored_listing = states.get(
                reservation, (Decimal("0"), Decimal("0"), account_id, instrument_id, listing_id)
            )
            if (
                account_id != stored_account
                or instrument_id != stored_instrument
                or listing_id != stored_listing
            ):
                raise LedgerIntegrityError("Position reservation identity changed during replay")
            if event_type is ReservationEventType.CREATED:
                if initial != 0:
                    raise LedgerIntegrityError("Position reservation was created more than once")
                initial = amount
                remaining = amount
            else:
                remaining = decimal_subtract(remaining, amount)
                if remaining < 0:
                    raise LedgerIntegrityError(
                        "Position reservation was consumed or released twice"
                    )
            states[reservation] = (
                initial,
                remaining,
                stored_account,
                stored_instrument,
                stored_listing,
            )
            projection.ledger_revision = max(
                projection.ledger_revision, int(row["ledger_sequence"])
            )
        result: dict[str, Decimal] = {}
        for _, (_, remaining, account_id, instrument_id, listing_id) in states.items():
            key = _pool_key(account_id, instrument_id, listing_id)
            result[key] = decimal_add(result.get(key, Decimal("0")), remaining)
        return result
