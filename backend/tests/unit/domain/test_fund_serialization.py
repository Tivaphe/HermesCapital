from decimal import Decimal

from hermes_capital.domain.money import Money
from hermes_capital.domain.portfolio import Fund, FundMode

from .conftest import REFERENCE_TIME, business_id


def test_fund_serialization_is_json_safe() -> None:
    fund = Fund(
        business_id("FUND", 900),
        business_id("EXPERIMENT", 900),
        "Synthetic fund",
        "EUR",
        Money(Decimal("10000.00"), "EUR"),
        mode=FundMode.PAPER,
        created_at=REFERENCE_TIME,
    )

    payload = fund.to_dict()
    assert payload["initial_capital"] == {"amount": "10000.00", "currency": "EUR"}
    assert payload["mode"] == "PAPER"
