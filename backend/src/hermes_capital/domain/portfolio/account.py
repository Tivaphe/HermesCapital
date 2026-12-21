"""Simulated account identities and explicit cash snapshots."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from hermes_capital.domain.common.exceptions import InvariantViolation
from hermes_capital.domain.common.identifiers import AccountId, FundId
from hermes_capital.domain.common.time import ensure_aware_utc
from hermes_capital.domain.money import Money


class AccountType(StrEnum):
    CASH = "CASH"
    SECURITIES = "SECURITIES"
    DIGITAL_ASSETS = "DIGITAL_ASSETS"


class AccountStatus(StrEnum):
    ACTIVE = "ACTIVE"
    CLOSED = "CLOSED"
    SUSPENDED = "SUSPENDED"


@dataclass(frozen=True, slots=True)
class CashBalance:
    """An explicit cash balance snapshot, not a ledger replacement."""

    balance: Money
    reserved: Money

    def __post_init__(self) -> None:
        if self.balance.currency != self.reserved.currency:
            raise InvariantViolation("Cash balance and reservation currencies must match")
        if self.balance.amount < 0:
            raise InvariantViolation("Cash balance cannot be negative")
        if self.reserved.amount < 0:
            raise InvariantViolation("Reserved cash cannot be negative")
        if self.reserved.amount > self.balance.amount:
            raise InvariantViolation("Reserved cash cannot exceed the cash balance")

    @classmethod
    def available(cls, balance: Money) -> CashBalance:
        return cls(balance=balance, reserved=Money.zero(balance.currency))

    @property
    def available_amount(self) -> Money:
        return self.balance - self.reserved

    def with_reservation(self, reserved: Money) -> CashBalance:
        return CashBalance(self.balance, reserved)

    def to_dict(self) -> dict[str, object]:
        return {
            "balance": self.balance.to_dict(),
            "reserved": self.reserved.to_dict(),
            "available": self.available_amount.to_dict(),
        }


@dataclass(frozen=True, slots=True)
class Account:
    """A simulated account belonging to one fund."""

    account_id: AccountId
    fund_id: FundId
    name: str
    account_type: AccountType
    currency: str | None = None
    status: AccountStatus = AccountStatus.ACTIVE
    created_at: datetime | None = None
    closed_at: datetime | None = None
    cash_balances: tuple[CashBalance, ...] = ()

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise InvariantViolation("Account name is required")
        if (
            self.account_type is AccountType.CASH
            and self.currency is None
            and not self.cash_balances
        ):
            raise InvariantViolation("A cash account needs a currency or cash balance")
        normalized_currency = None if self.currency is None else self.currency.strip().upper()
        if normalized_currency is not None and (
            len(normalized_currency) != 3
            or not normalized_currency.isascii()
            or not normalized_currency.isalpha()
        ):
            raise InvariantViolation("Account currency must be a three-letter code")
        codes = [item.balance.currency for item in self.cash_balances]
        if len(codes) != len(set(codes)):
            raise InvariantViolation("An account cannot contain duplicate cash currencies")
        created = None if self.created_at is None else ensure_aware_utc(self.created_at)
        closed = None if self.closed_at is None else ensure_aware_utc(self.closed_at)
        if closed is not None and created is not None and closed < created:
            raise InvariantViolation("Account closure cannot precede creation")
        if self.status is AccountStatus.CLOSED and closed is None:
            raise InvariantViolation("Closed accounts require closed_at")
        object.__setattr__(self, "name", self.name.strip())
        object.__setattr__(self, "currency", normalized_currency)
        object.__setattr__(self, "created_at", created)
        object.__setattr__(self, "closed_at", closed)
        object.__setattr__(self, "cash_balances", tuple(self.cash_balances))

    def cash_for(self, currency: str) -> CashBalance | None:
        normalized = currency.strip().upper()
        return next(
            (balance for balance in self.cash_balances if balance.balance.currency == normalized),
            None,
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "account_id": str(self.account_id),
            "fund_id": str(self.fund_id),
            "name": self.name,
            "account_type": self.account_type.value,
            "currency": self.currency,
            "status": self.status.value,
            "created_at": None if self.created_at is None else self.created_at.isoformat(),
            "closed_at": None if self.closed_at is None else self.closed_at.isoformat(),
            "cash_balances": [item.to_dict() for item in self.cash_balances],
        }
