import json
from decimal import Decimal

from hermes_capital.domain.common.serialization import to_primitive
from hermes_capital.domain.money import Money


def test_decimal_serialization_never_uses_float() -> None:
    payload = to_primitive(
        {
            "money": Money(Decimal("10000.000000000000000001"), "EUR"),
            "quantity": Decimal("0.00000001"),
        }
    )

    encoded = json.dumps(payload)
    assert '"10000.000000000000000001"' in encoded
    assert '"1E-8"' in encoded
    assert not isinstance(payload["quantity"], float)
