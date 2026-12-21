import pytest

from hermes_capital.domain.instruments import ExposureClass, InstrumentStatus, InstrumentType
from hermes_capital.domain.instruments.identifiers import InstrumentIdentifiers
from hermes_capital.domain.instruments.instrument import (
    CryptoAssetKind,
    CryptoAssetMetadata,
    FinancialInstrument,
    InverseProductMetadata,
)

from .conftest import business_id


def test_suspended_and_delisted_instruments_remain_representable() -> None:
    instrument = FinancialInstrument(
        business_id("INSTRUMENT", 500),
        "Suspended synthetic equity",
        InstrumentType.EQUITY,
        status=InstrumentStatus.SUSPENDED,
    )

    assert instrument.is_historical is True
    assert instrument.with_status(InstrumentStatus.DELISTED).status is InstrumentStatus.DELISTED


def test_inverse_product_is_described_without_being_authorized() -> None:
    instrument = FinancialInstrument(
        business_id("INSTRUMENT", 501),
        "Synthetic inverse daily ETF",
        InstrumentType.ETF,
        identifiers=InstrumentIdentifiers(),
        exposure_classes=frozenset({ExposureClass.EQUITIES}),
        inverse_product=InverseProductMetadata(
            ExposureClass.EQUITIES, -1, "DAILY", True, "Inverse daily objective"
        ),
    )

    assert instrument.inverse_product is not None
    assert instrument.inverse_product.direction == -1


def test_crypto_metadata_distinguishes_wrapped_assets() -> None:
    metadata = CryptoAssetMetadata("WBTC", network="SyntheticNet", kind=CryptoAssetKind.WRAPPED)
    instrument = FinancialInstrument(
        business_id("INSTRUMENT", 502),
        "Synthetic wrapped bitcoin",
        InstrumentType.CRYPTO_ASSET,
        crypto=metadata,
        exposure_classes=frozenset({ExposureClass.CRYPTO}),
    )

    assert instrument.crypto is not None
    assert instrument.crypto.kind is CryptoAssetKind.WRAPPED

    with pytest.raises(ValueError):
        FinancialInstrument(
            business_id("INSTRUMENT", 503),
            "Missing crypto metadata",
            InstrumentType.CRYPTO_ASSET,
        )
