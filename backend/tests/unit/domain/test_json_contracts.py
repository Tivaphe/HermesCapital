import json

from hermes_capital.domain.money import Money


def test_money_contract_uses_string_amount() -> None:
    payload = Money.from_string("10000.00", "EUR").to_dict()

    assert json.loads(json.dumps(payload)) == {"amount": "10000.00", "currency": "EUR"}
