import pytest

from hermes_capital.domain.instruments.identifiers import ISIN, InstrumentIdentifiers


def test_valid_isin_checksum() -> None:
    assert ISIN("US0378331005").value == "US0378331005"


def test_invalid_isin_checksum_is_rejected() -> None:
    with pytest.raises(ValueError):
        ISIN("US0378331006")


def test_crypto_can_omit_isin_and_symbols_are_provider_specific() -> None:
    identifiers = InstrumentIdentifiers(
        provider_symbols=(("synthetic", "TEST-US"), ("other", "TST"))
    )

    assert identifiers.isin is None
    assert identifiers.symbol_for("synthetic") == "TEST-US"

    with pytest.raises(ValueError):
        InstrumentIdentifiers(provider_symbols=(("synthetic", "A"), ("synthetic", "B")))
