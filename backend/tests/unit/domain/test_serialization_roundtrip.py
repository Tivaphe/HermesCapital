import json
from datetime import UTC, datetime
from decimal import Decimal

from hermes_capital.domain.common.serialization import to_primitive
from hermes_capital.domain.currencies import CurrencyRegistry, ExchangeRate
from hermes_capital.domain.money import Money


def test_exchange_rate_serialization_keeps_decimal_strings_and_utc() -> None:
    moment = datetime(2026, 1, 2, 16, tzinfo=UTC)
    rate = ExchangeRate(
        CurrencyRegistry.default().require("EUR"),
        CurrencyRegistry.default().require("USD"),
        Decimal("1.100000"),
        moment,
        moment,
        "synthetic.fx",
    )
    payload = to_primitive(rate)
    encoded = json.dumps(payload)

    assert '"rate": "1.100000"' in encoded
    assert "2026-01-02T16:00:00Z" in encoded
    assert isinstance(payload["rate"], str)


def test_money_roundtrip_has_no_float() -> None:
    money = Money.from_string("0.000000000000000001", "EUR")
    payload = money.to_dict()

    assert payload == {"amount": "1E-18", "currency": "EUR"}
