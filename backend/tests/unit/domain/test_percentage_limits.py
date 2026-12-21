import pytest

from hermes_capital.domain.common.percentages import Percentage


def test_bounded_percentage_rejects_out_of_range_values() -> None:
    with pytest.raises(ValueError):
        Percentage.from_percent("100.01")
    with pytest.raises(ValueError):
        Percentage.from_ratio("-0.01")
