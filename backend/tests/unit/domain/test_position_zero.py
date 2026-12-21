from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.portfolio import Position


def test_zero_quantity_position_can_be_represented_as_closed_history() -> None:
    position = Position(
        "POSITION-00002000-0000-4000-8000-000000002000",
        "FUND-00002000-0000-4000-8000-000000002000",
        "ACCOUNT-00002000-0000-4000-8000-000000002000",
        "INSTRUMENT-00002000-0000-4000-8000-000000002000",
        Quantity.zero(),
    )

    assert position.is_closed is True
