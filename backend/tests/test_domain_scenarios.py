from datetime import UTC, datetime
from decimal import Decimal

from hermes_capital.domain.common.provenance import Provenance
from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.currencies import CurrencyRegistry, ExchangeRate
from hermes_capital.domain.instruments import InstrumentListing, InstrumentType, QuoteUnit
from hermes_capital.domain.instruments.identifiers import InstrumentIdentifiers
from hermes_capital.domain.instruments.instrument import FinancialInstrument
from hermes_capital.domain.money import Money


def test_scenario_1_eur_usd() -> None:
    registry = CurrencyRegistry.default()
    moment = datetime(2026, 1, 2, 16, tzinfo=UTC)
    rate = ExchangeRate(
        registry.require("EUR"),
        registry.require("USD"),
        Decimal("1.10"),
        moment,
        moment,
        "synthetic.fx",
        provenance=Provenance("synthetic.fx", moment, moment),
    )

    assert rate.convert(Money(Decimal("10000"), "EUR")) == Money(Decimal("11000.0"), "USD")
    assert rate.convert(Money(Decimal("11000"), "USD")) == Money(Decimal("10000"), "EUR")


def test_scenario_2_fractional_action_value() -> None:
    local_value = Money(Decimal("3.5"), "USD") * Decimal("220")
    assert local_value == Money(Decimal("770.0"), "USD")

    registry = CurrencyRegistry.default()
    moment = datetime(2026, 1, 2, 16, tzinfo=UTC)
    rate = ExchangeRate(
        registry.require("EUR"), registry.require("USD"), Decimal("1.10"), moment, moment, "fx"
    )
    assert rate.convert(local_value) == Money(Decimal("700"), "EUR")


def test_scenario_3_pence() -> None:
    assert QuoteUnit.minor_unit("GBp", "GBP", 100).normalize("1250") == Money(
        Decimal("12.50"), "GBP"
    )
    assert QuoteUnit.minor_unit("GBp", "GBP", 100).normalize("1250") * 10 == Money(
        Decimal("125.00"), "GBP"
    )


def test_scenario_4_crypto_precision() -> None:
    value = Money(Decimal("0.00012500"), "EUR") * Decimal("80000")
    assert value == Money(Decimal("10.00000000"), "EUR")
    assert Quantity.from_value("0.00012500").value == Decimal("0.00012500")


def test_scenario_5_multi_listing_does_not_duplicate_instrument() -> None:
    instrument_id = "INSTRUMENT-00000001-0000-4000-8000-000000000001"
    instrument = FinancialInstrument(
        instrument_id,
        "Synthetic International ETF",
        InstrumentType.ETF,
        identifiers=InstrumentIdentifiers(provider_symbols=(("fixture", "TEST-ETF"),)),
    )
    eur_listing = InstrumentListing(
        "LISTING-00000001-0000-4000-8000-000000000001",
        instrument.instrument_id,
        "VENUE-00000001-0000-4000-8000-000000000001",
        "TEST-ETF",
        QuoteUnit.standard("EUR"),
        "Europe/Paris",
        fractional_allowed=True,
    )
    usd_listing = InstrumentListing(
        "LISTING-00000002-0000-4000-8000-000000000002",
        instrument.instrument_id,
        "VENUE-00000002-0000-4000-8000-000000000002",
        "TEST-ETF",
        QuoteUnit.standard("USD"),
        "America/New_York",
        fractional_allowed=True,
    )

    assert eur_listing.instrument_id == usd_listing.instrument_id == instrument.instrument_id
    assert eur_listing.listing_id != usd_listing.listing_id


def test_scenario_8_late_data_is_not_known_at_decision() -> None:
    decision = datetime(2026, 1, 2, 10, tzinfo=UTC)
    provenance = Provenance(
        "synthetic.market",
        datetime(2026, 1, 2, 9, 45, tzinfo=UTC),
        datetime(2026, 1, 2, 10, 15, tzinfo=UTC),
    )

    assert provenance.is_admissible_at(decision) is False


def test_scenario_10_decimal_context_does_not_change_result_precision() -> None:
    from decimal import getcontext

    original = getcontext().prec
    getcontext().prec = 6
    try:
        value = Money(Decimal("1.000000000000000001"), "EUR") * Decimal("3")
    finally:
        getcontext().prec = original

    assert value.amount == Decimal("3.000000000000000003")
