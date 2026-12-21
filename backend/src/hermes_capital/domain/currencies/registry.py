"""Explicit, extensible registry of settlement currencies."""

from __future__ import annotations

from dataclasses import dataclass

from hermes_capital.domain.common.exceptions import UnknownCurrencyError
from hermes_capital.domain.currencies.currency import Currency

_DEFAULT_CURRENCIES: tuple[Currency, ...] = (
    Currency("EUR", "Euro", 2),
    Currency("USD", "United States dollar", 2),
    Currency("GBP", "Pound sterling", 2),
    Currency("CHF", "Swiss franc", 2),
    Currency("JPY", "Japanese yen", 0),
    Currency("CAD", "Canadian dollar", 2),
    Currency("AUD", "Australian dollar", 2),
    Currency("NZD", "New Zealand dollar", 2),
    Currency("HKD", "Hong Kong dollar", 2),
    Currency("SGD", "Singapore dollar", 2),
    Currency("CNY", "Chinese yuan", 2),
    Currency("SEK", "Swedish krona", 2),
    Currency("NOK", "Norwegian krone", 2),
    Currency("DKK", "Danish krone", 2),
    Currency("PLN", "Polish zloty", 2),
    Currency("CZK", "Czech koruna", 2),
    Currency("HUF", "Hungarian forint", 2),
    Currency("INR", "Indian rupee", 2),
    Currency("BRL", "Brazilian real", 2),
    Currency("MXN", "Mexican peso", 2),
    Currency("ZAR", "South African rand", 2),
    Currency("KRW", "South Korean won", 0),
    Currency("KWD", "Kuwaiti dinar", 3),
)


@dataclass(frozen=True, slots=True)
class CurrencyRegistry:
    """Immutable registry snapshot; extensions return a new registry."""

    currencies: tuple[Currency, ...]

    @classmethod
    def default(cls) -> CurrencyRegistry:
        return cls(_DEFAULT_CURRENCIES)

    def __post_init__(self) -> None:
        codes = [currency.code for currency in self.currencies]
        if len(codes) != len(set(codes)):
            raise ValueError("Currency registry contains duplicate codes")

    def get(self, code: str) -> Currency | None:
        normalized = code.strip().upper()
        return next((currency for currency in self.currencies if currency.code == normalized), None)

    def require(self, code: str) -> Currency:
        currency = self.get(code)
        if currency is None:
            raise UnknownCurrencyError(f"Currency is not registered: {code}")
        return currency

    def extend(self, currency: Currency) -> CurrencyRegistry:
        if self.get(currency.code) is not None:
            raise ValueError(f"Currency is already registered: {currency.code}")
        return CurrencyRegistry((*self.currencies, currency))

    def to_dict(self) -> list[dict[str, object]]:
        return [currency.to_dict() for currency in self.currencies]
