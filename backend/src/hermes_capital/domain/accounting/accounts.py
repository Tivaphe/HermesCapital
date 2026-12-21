"""Pure chart-of-accounts definitions for the simulated ledger."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from uuid import NAMESPACE_URL, uuid5

from hermes_capital.domain.accounting.exceptions import InvalidPostingError
from hermes_capital.domain.common.identifiers import FundId, LedgerAccountId
from hermes_capital.domain.money import Money


class LedgerAccountClass(StrEnum):
    """High-level accounting classification used by the simulation."""

    ASSET = "ASSET"
    LIABILITY = "LIABILITY"
    EQUITY = "EQUITY"
    INCOME = "INCOME"
    EXPENSE = "EXPENSE"


class EntrySide(StrEnum):
    """The explicit side of a positive journal amount."""

    DEBIT = "DEBIT"
    CREDIT = "CREDIT"


class AccountStatus(StrEnum):
    """Posting availability of a ledger account."""

    ACTIVE = "ACTIVE"
    CLOSED = "CLOSED"


@dataclass(frozen=True, slots=True)
class LedgerAccount:
    """A general-ledger account, distinct from an M02 portfolio account."""

    ledger_account_id: LedgerAccountId
    fund_id: FundId
    code: str
    name: str
    account_class: LedgerAccountClass
    normal_balance: EntrySide
    currency: str | None = None
    parent_code: str | None = None
    posting_allowed: bool = True
    status: AccountStatus = AccountStatus.ACTIVE

    def __post_init__(self) -> None:
        if not self.code.strip() or not self.name.strip():
            raise InvalidPostingError("Ledger account code and name are required")
        if self.currency is not None:
            currency = self.currency.strip().upper()
            if len(currency) != 3 or not currency.isascii() or not currency.isalpha():
                raise InvalidPostingError("Ledger account currency must be a three-letter code")
            object.__setattr__(self, "currency", currency)
        object.__setattr__(self, "code", self.code.strip().upper())
        object.__setattr__(self, "name", self.name.strip())
        if self.parent_code is not None:
            object.__setattr__(self, "parent_code", self.parent_code.strip().upper())

    def validate_posting(self, amount: Money) -> None:
        """Reject closed, presentation-only or incompatible postings."""

        if self.status is not AccountStatus.ACTIVE:
            raise InvalidPostingError(f"Ledger account {self.code} is not active")
        if not self.posting_allowed:
            raise InvalidPostingError(f"Ledger account {self.code} is presentation-only")
        if amount.amount <= 0:
            raise InvalidPostingError("Journal line amount must be strictly positive")
        if self.currency is not None and self.currency != amount.currency:
            raise InvalidPostingError(
                "Ledger account currency is incompatible with the posting",
                details={"account": self.currency, "amount": amount.currency},
            )


@dataclass(frozen=True, slots=True)
class ChartOfAccounts:
    """An immutable chart with deterministic account codes for one fund."""

    fund_id: FundId
    accounts: tuple[LedgerAccount, ...]

    def __post_init__(self) -> None:
        codes = [account.code for account in self.accounts]
        if len(codes) != len(set(codes)):
            raise InvalidPostingError("Chart of accounts contains duplicate codes")
        if any(account.fund_id != self.fund_id for account in self.accounts):
            raise InvalidPostingError("Chart of accounts cannot mix funds")
        object.__setattr__(self, "accounts", tuple(self.accounts))

    @staticmethod
    def _account_id(fund_id: FundId, code: str) -> LedgerAccountId:
        stable = uuid5(NAMESPACE_URL, f"hermes-capital:{fund_id}:{code}")
        return LedgerAccountId(f"LEDGER_ACCOUNT-{stable}")

    @classmethod
    def default(
        cls,
        fund_id: FundId,
        *,
        currencies: tuple[str, ...] = ("EUR", "USD", "GBP", "JPY", "KWD"),
    ) -> ChartOfAccounts:
        """Build the small configurable chart used by M03 demonstrations."""

        normalized = tuple(dict.fromkeys(currency.strip().upper() for currency in currencies))
        definitions: list[tuple[str, str, LedgerAccountClass, EntrySide, str | None, bool]] = [
            ("1000", "Assets", LedgerAccountClass.ASSET, EntrySide.DEBIT, None, False),
            ("1100", "Cash", LedgerAccountClass.ASSET, EntrySide.DEBIT, "1000", False),
            ("1200", "Securities", LedgerAccountClass.ASSET, EntrySide.DEBIT, "1000", False),
            ("1300", "Crypto assets", LedgerAccountClass.ASSET, EntrySide.DEBIT, "1000", False),
            ("1400", "Receivables", LedgerAccountClass.ASSET, EntrySide.DEBIT, "1000", False),
            ("2000", "Liabilities", LedgerAccountClass.LIABILITY, EntrySide.CREDIT, None, False),
            (
                "2100",
                "Settlement payable",
                LedgerAccountClass.LIABILITY,
                EntrySide.CREDIT,
                "2000",
                True,
            ),
            ("2200", "Tax payable", LedgerAccountClass.LIABILITY, EntrySide.CREDIT, "2000", True),
            ("3000", "Equity", LedgerAccountClass.EQUITY, EntrySide.CREDIT, None, False),
            ("3100", "Initial capital", LedgerAccountClass.EQUITY, EntrySide.CREDIT, "3000", True),
            (
                "3200",
                "Accumulated result",
                LedgerAccountClass.EQUITY,
                EntrySide.CREDIT,
                "3000",
                True,
            ),
            ("4000", "Income", LedgerAccountClass.INCOME, EntrySide.CREDIT, None, False),
            (
                "4100",
                "Realized securities gains",
                LedgerAccountClass.INCOME,
                EntrySide.CREDIT,
                "4000",
                True,
            ),
            ("4200", "Dividend income", LedgerAccountClass.INCOME, EntrySide.CREDIT, "4000", True),
            ("4300", "Interest income", LedgerAccountClass.INCOME, EntrySide.CREDIT, "4000", True),
            (
                "4400",
                "Realized crypto gains",
                LedgerAccountClass.INCOME,
                EntrySide.CREDIT,
                "4000",
                True,
            ),
            (
                "4500",
                "Realized FX gains",
                LedgerAccountClass.INCOME,
                EntrySide.CREDIT,
                "4000",
                True,
            ),
            (
                "4900",
                "Other documented income",
                LedgerAccountClass.INCOME,
                EntrySide.CREDIT,
                "4000",
                True,
            ),
            ("5000", "Expenses", LedgerAccountClass.EXPENSE, EntrySide.DEBIT, None, False),
            (
                "5100",
                "Trading commissions",
                LedgerAccountClass.EXPENSE,
                EntrySide.DEBIT,
                "5000",
                True,
            ),
            ("5200", "FX commissions", LedgerAccountClass.EXPENSE, EntrySide.DEBIT, "5000", True),
            (
                "5300",
                "Crypto commissions",
                LedgerAccountClass.EXPENSE,
                EntrySide.DEBIT,
                "5000",
                True,
            ),
            (
                "5400",
                "Transaction taxes",
                LedgerAccountClass.EXPENSE,
                EntrySide.DEBIT,
                "5000",
                True,
            ),
            (
                "5500",
                "Realized securities losses",
                LedgerAccountClass.EXPENSE,
                EntrySide.DEBIT,
                "5000",
                True,
            ),
            (
                "5600",
                "Realized crypto losses",
                LedgerAccountClass.EXPENSE,
                EntrySide.DEBIT,
                "5000",
                True,
            ),
            (
                "5700",
                "Realized FX losses",
                LedgerAccountClass.EXPENSE,
                EntrySide.DEBIT,
                "5000",
                True,
            ),
            (
                "5800",
                "Other documented expenses",
                LedgerAccountClass.EXPENSE,
                EntrySide.DEBIT,
                "5000",
                True,
            ),
            (
                "1410",
                "Dividends receivable",
                LedgerAccountClass.ASSET,
                EntrySide.DEBIT,
                "1400",
                True,
            ),
            (
                "1420",
                "Settlement receivable",
                LedgerAccountClass.ASSET,
                EntrySide.DEBIT,
                "1400",
                True,
            ),
            ("1430", "Tax receivable", LedgerAccountClass.ASSET, EntrySide.DEBIT, "1400", True),
        ]
        accounts = [
            LedgerAccount(
                ledger_account_id=cls._account_id(fund_id, code),
                fund_id=fund_id,
                code=code,
                name=name,
                account_class=account_class,
                normal_balance=normal_balance,
                parent_code=parent_code,
                posting_allowed=posting_allowed,
            )
            for (
                code,
                name,
                account_class,
                normal_balance,
                parent_code,
                posting_allowed,
            ) in definitions
        ]
        for currency in normalized:
            accounts.append(
                LedgerAccount(
                    ledger_account_id=cls._account_id(fund_id, f"CASH_{currency}"),
                    fund_id=fund_id,
                    code=f"CASH_{currency}",
                    name=f"Cash {currency}",
                    account_class=LedgerAccountClass.ASSET,
                    normal_balance=EntrySide.DEBIT,
                    currency=currency,
                    parent_code="1100",
                )
            )
        for code, name in (
            ("1210", "Equities securities"),
            ("1220", "ETF securities"),
            ("1230", "Listed real estate"),
            ("1240", "Commodity products"),
            ("1250", "Fixed income products"),
            ("1290", "Other eligible securities"),
            ("1310", "Native crypto assets"),
            ("1320", "Crypto tokens"),
            ("1330", "Crypto stablecoins"),
        ):
            accounts.append(
                LedgerAccount(
                    ledger_account_id=cls._account_id(fund_id, code),
                    fund_id=fund_id,
                    code=code,
                    name=name,
                    account_class=LedgerAccountClass.ASSET,
                    normal_balance=EntrySide.DEBIT,
                    parent_code="1300" if code.startswith("13") else "1200",
                )
            )
        return cls(fund_id=fund_id, accounts=tuple(accounts))

    def require_code(self, code: str) -> LedgerAccount:
        normalized = code.strip().upper()
        for account in self.accounts:
            if account.code == normalized:
                return account
        raise InvalidPostingError(f"Unknown ledger account code: {normalized}")

    def account_for_instrument(self, instrument_class: str) -> LedgerAccount:
        normalized = instrument_class.strip().upper()
        mapping = {
            "EQUITY": "1210",
            "STOCK": "1210",
            "ETF": "1220",
            "LISTED_REAL_ESTATE": "1230",
            "COMMODITY": "1240",
            "FIXED_INCOME": "1250",
            "CRYPTO": "1310",
            "CRYPTO_NATIVE": "1310",
            "CRYPTO_TOKEN": "1320",
            "STABLECOIN": "1330",
        }
        return self.require_code(mapping.get(normalized, "1290"))

    def account_for_cash(self, currency: str) -> LedgerAccount:
        return self.require_code(f"CASH_{currency.strip().upper()}")

    def expense_account(self, classification: str) -> LedgerAccount:
        mapping = {
            "TRADING_COMMISSION": "5100",
            "FX_COMMISSION": "5200",
            "CRYPTO_COMMISSION": "5300",
            "TRANSACTION_TAX": "5400",
        }
        return self.require_code(mapping.get(classification.strip().upper(), "5800"))

    def realized_gain_account(self, instrument_class: str) -> LedgerAccount:
        return self.require_code("4400" if instrument_class.strip().upper() == "CRYPTO" else "4100")

    def realized_loss_account(self, instrument_class: str) -> LedgerAccount:
        return self.require_code("5600" if instrument_class.strip().upper() == "CRYPTO" else "5500")

    def to_dict(self) -> list[dict[str, object]]:
        return [
            {
                "ledger_account_id": str(account.ledger_account_id),
                "code": account.code,
                "name": account.name,
                "account_class": account.account_class.value,
                "normal_balance": account.normal_balance.value,
                "currency": account.currency,
                "parent_code": account.parent_code,
                "posting_allowed": account.posting_allowed,
                "status": account.status.value,
            }
            for account in self.accounts
        ]
