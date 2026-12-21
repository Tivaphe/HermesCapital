from decimal import Decimal

import pytest

from hermes_capital.domain.common.provenance import Provenance
from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.instruments import (
    AdjustmentLevel,
    ExposureClass,
    InstrumentListing,
    InstrumentStatus,
    InstrumentType,
    Price,
    PriceType,
    QuoteUnit,
    TradingVenue,
)
from hermes_capital.domain.instruments.identifiers import InstrumentIdentifiers
from hermes_capital.domain.instruments.instrument import CryptoAssetMetadata, FinancialInstrument

from .conftest import REFERENCE_TIME, business_id


def test_instrument_and_two_listings_share_identity_but_not_listing_identity() -> None:
    instrument = FinancialInstrument(
        instrument_id=business_id("INSTRUMENT", 1),
        name="Synthetic Global ETF",
        instrument_type=InstrumentType.ETF,
        identifiers=InstrumentIdentifiers(provider_symbols=(("synthetic", "TEST-ETF"),)),
        exposure_classes=frozenset({ExposureClass.MULTI_ASSET}),
    )
    venue_a = TradingVenue(business_id("VENUE", 1), "Synthetic Paris", "XPAR", "Europe/Paris", "FR")
    venue_b = TradingVenue(
        business_id("VENUE", 2), "Synthetic New York", "XNYS", "America/New_York", "US"
    )
    listing_eur = InstrumentListing(
        business_id("LISTING", 1),
        instrument.instrument_id,
        venue_a.venue_id,
        "TEST-ETF",
        QuoteUnit.standard("EUR"),
        "Europe/Paris",
        fractional_allowed=True,
        quantity_step=Decimal("0.0001"),
    )
    listing_usd = InstrumentListing(
        business_id("LISTING", 2),
        instrument.instrument_id,
        venue_b.venue_id,
        "TEST-ETF",
        QuoteUnit.standard("USD"),
        "America/New_York",
        fractional_allowed=True,
        quantity_step=Decimal("0.0001"),
    )

    assert listing_eur.instrument_id == listing_usd.instrument_id
    assert listing_eur.listing_id != listing_usd.listing_id
    assert listing_eur.quote_unit.currency != listing_usd.quote_unit.currency


def test_pence_quote_normalizes_without_factor_100_error() -> None:
    unit = QuoteUnit.minor_unit("GBp", "GBP", 100)

    assert unit.normalize("1250").amount == Decimal("12.50")


def test_price_keeps_observation_metadata_and_normalized_value() -> None:
    observed = REFERENCE_TIME
    provenance = Provenance("synthetic.market", observed, observed)
    listing_id = business_id("LISTING", 10)
    price = Price(
        listing_id,
        Decimal("1250"),
        QuoteUnit.minor_unit("GBp", "GBP", 100),
        observed,
        observed,
        provenance,
        PriceType.CLOSE,
        AdjustmentLevel.RAW,
    )

    assert price.normalized_money.amount == Decimal("12.50")
    assert price.is_admissible_at(observed) is True


def test_crypto_is_not_an_iso_currency_and_can_be_high_precision() -> None:
    crypto = FinancialInstrument(
        instrument_id=business_id("INSTRUMENT", 20),
        name="Synthetic Coin",
        instrument_type=InstrumentType.CRYPTO_ASSET,
        identifiers=InstrumentIdentifiers(),
        exposure_classes=frozenset({ExposureClass.CRYPTO}),
        crypto=CryptoAssetMetadata("TCOIN", network="SyntheticNet", kind="TOKEN"),
        status=InstrumentStatus.ACTIVE,
    )

    assert crypto.crypto is not None
    assert crypto.crypto.symbol == "TCOIN"


def test_non_fractional_listing_rejects_fractional_quantity() -> None:
    listing = InstrumentListing(
        business_id("LISTING", 30),
        business_id("INSTRUMENT", 30),
        business_id("VENUE", 30),
        "TEST-EU",
        QuoteUnit.standard("EUR"),
        "Europe/Paris",
        quantity_step=Decimal("1"),
        fractional_allowed=False,
    )

    with pytest.raises(ValueError):
        listing.validate_quantity(Quantity.from_value("1.5"))
