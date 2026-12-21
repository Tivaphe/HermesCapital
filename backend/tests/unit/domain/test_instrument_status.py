from hermes_capital.domain.instruments import InstrumentStatus, InstrumentType
from hermes_capital.domain.instruments.instrument import FinancialInstrument


def test_unknown_status_is_not_treated_as_active() -> None:
    instrument = FinancialInstrument(
        "INSTRUMENT-00001200-0000-4000-8000-000000001200",
        "Unknown synthetic product",
        InstrumentType.OTHER_LISTED_PRODUCT,
    )

    assert instrument.status is InstrumentStatus.UNKNOWN
    assert instrument.is_historical is False
