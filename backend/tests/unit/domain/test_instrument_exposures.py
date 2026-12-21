from hermes_capital.domain.instruments import ExposureClass, InstrumentType
from hermes_capital.domain.instruments.instrument import FinancialInstrument


def test_unknown_exposure_is_explicit() -> None:
    instrument = FinancialInstrument(
        "INSTRUMENT-00001800-0000-4000-8000-000000001800",
        "Unknown",
        InstrumentType.OTHER_LISTED_PRODUCT,
    )

    assert ExposureClass.UNKNOWN in instrument.exposure_classes
