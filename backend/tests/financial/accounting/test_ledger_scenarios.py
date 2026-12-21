from datetime import UTC, datetime
from decimal import Decimal

from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.currencies import CurrencyRegistry, ExchangeRate
from hermes_capital.domain.money import Money
from hermes_capital.services.accounting import (
    AdjustCashReservationCommand,
    AdjustPositionReservationCommand,
    CreatePositionReservationCommand,
    FxConversionCommand,
)

REFERENCE_TIME = datetime(2026, 1, 2, 15, 0, tzinfo=UTC)
INSTRUMENT = "INSTRUMENT-00000001-0000-4000-8000-000000000001"
LISTING = "LISTING-00000001-0000-4000-8000-000000000001"


def test_acquisition_disposal_and_trial_balance_are_exact(ledger) -> None:
    acquired = ledger.acquisition()
    disposed = ledger.disposal()
    projection = ledger.service.replay(ledger.fund_id)

    assert acquired.details == {
        "gross_consideration": "1250",
        "accounting_cost": "1250",
        "commission": "1.25",
        "quantity": "5",
    }
    assert Decimal(disposed.details["allocated_cost"]) == Decimal("500")
    assert Decimal(disposed.details["realized_gain"]) == Decimal("100")
    assert projection.quantity(ledger.account_id, INSTRUMENT, LISTING).value == Decimal("3")
    assert projection.cost(ledger.account_id, INSTRUMENT, LISTING) == Money.from_string(
        "750.000", "EUR"
    )
    assert projection.cash(ledger.account_id, "EUR") == Money.from_string("9348.15", "EUR")
    assert projection.realized_gains == Decimal("100.000")
    assert projection.realized_losses == Decimal("0")
    assert sum(line.debit for line in projection.trial_balance) == sum(
        line.credit for line in projection.trial_balance
    )


def test_cash_reservation_is_persistent_and_consumed_by_acquisition(ledger) -> None:
    reservation = ledger.cash_reservation()
    replay_before = ledger.service.replay(ledger.fund_id)
    assert replay_before.reserved(ledger.account_id, "EUR") == Money.from_string("1300", "EUR")

    acquired = ledger.acquisition(reservation_id=reservation.result_reference)
    released = ledger.service.adjust_cash_reservation(
        AdjustCashReservationCommand(
            ledger.context,
            reservation.result_reference,
            Money.from_string("48.75", "EUR"),
            "RELEASE",
            REFERENCE_TIME,
            "cash-release-1",
            "synthetic-cash-release",
        )
    )
    replay_after = ledger.service.replay(ledger.fund_id)

    assert acquired.idempotent_replay is False
    assert released.result_reference == reservation.result_reference
    assert replay_after.reserved(ledger.account_id, "EUR") == Money.zero("EUR")
    events = ledger.service.reservation_events(ledger.fund_id)["cash"]
    assert [row["event_type"] for row in events] == [
        "RESERVATION_CREATED",
        "RESERVATION_PARTIALLY_CONSUMED",
        "RESERVATION_RELEASED",
    ]


def test_position_reservation_bounds_a_disposal(ledger) -> None:
    ledger.acquisition()
    reservation = ledger.service.create_position_reservation(
        CreatePositionReservationCommand(
            ledger.context,
            INSTRUMENT,
            LISTING,
            Quantity.from_value("2.5"),
            REFERENCE_TIME,
            "position-reservation-1",
            "synthetic-position-reservation",
            reservation_id="RESERVATION-00000002-0000-4000-8000-000000000002",
        )
    )
    disposed = ledger.disposal(reservation_id=reservation.result_reference)
    released = ledger.service.adjust_position_reservation(
        AdjustPositionReservationCommand(
            ledger.context,
            reservation.result_reference,
            Quantity.from_value("0.5"),
            "RELEASE",
            REFERENCE_TIME,
            "position-release-1",
            "synthetic-position-release",
        )
    )
    projection = ledger.service.replay(ledger.fund_id)

    assert disposed.details["quantity"] == "2"
    assert released.result_reference == reservation.result_reference
    assert projection.quantity(ledger.account_id, INSTRUMENT, LISTING).value == Decimal("3")
    assert projection.reserved_quantity(ledger.account_id, INSTRUMENT, LISTING).value == Decimal(
        "0"
    )


def test_crypto_uses_crypto_accounts_and_cost_basis(ledger) -> None:
    ledger.acquisition(
        execution_id="crypto-acquisition-1",
        idempotency_key="crypto-acquisition-1",
        instrument_id="INSTRUMENT-00000002-0000-4000-8000-000000000002",
        listing_id=None,
        instrument_class="CRYPTO",
        quantity="2",
        unit_price="100",
        gross="200",
        commission="1",
    )
    disposed = ledger.disposal(
        execution_id="crypto-disposal-1",
        idempotency_key="crypto-disposal-1",
        instrument_id="INSTRUMENT-00000002-0000-4000-8000-000000000002",
        listing_id=None,
        instrument_class="CRYPTO",
        quantity="1",
        unit_price="150",
        gross="150",
        commission="0.20",
    )

    assert Decimal(disposed.details["allocated_cost"]) == Decimal("100")
    assert Decimal(disposed.details["realized_gain"]) == Decimal("50")
    transaction = ledger.service.transactions(ledger.fund_id)[-1]
    lines = ledger.service.transactions(ledger.fund_id)
    assert transaction["transaction_type"] == "DISPOSAL"
    assert any(row["transaction_type"] == "ACQUISITION" for row in lines)
    account_codes = {row["code"] for row in ledger.service.accounts(ledger.fund_id)}
    assert {"1300", "4400", "5300"}.issubset(account_codes)


def test_fx_conversion_records_native_amounts_and_historical_cost(ledger) -> None:
    registry = CurrencyRegistry.default()
    eur_usd = ExchangeRate(
        registry.require("EUR"),
        registry.require("USD"),
        Decimal("1.10"),
        REFERENCE_TIME,
        REFERENCE_TIME,
        "synthetic.fx",
    )
    first = ledger.service.apply_fx_conversion(
        FxConversionCommand(
            ledger.context,
            Money.from_string("1000", "EUR"),
            Money.from_string("1100", "USD"),
            eur_usd,
            Money.from_string("1.50", "EUR"),
            REFERENCE_TIME,
            "fx-1",
            "synthetic-fx-1",
            "synthetic.fx.observation.1",
        )
    )
    usd_eur = ExchangeRate(
        registry.require("USD"),
        registry.require("EUR"),
        Decimal("1"),
        REFERENCE_TIME,
        REFERENCE_TIME,
        "synthetic.fx",
    )
    second = ledger.service.apply_fx_conversion(
        FxConversionCommand(
            ledger.context,
            Money.from_string("1100", "USD"),
            Money.from_string("1100", "EUR"),
            usd_eur,
            Money.zero("EUR"),
            REFERENCE_TIME,
            "fx-2",
            "synthetic-fx-2",
            "synthetic.fx.observation.2",
        )
    )
    projection = ledger.service.replay(ledger.fund_id)

    assert Decimal(first.details["historical_source_cost"]) == Decimal("1000")
    assert Decimal(second.details["historical_source_cost"]) == Decimal("1000")
    assert Decimal(second.details["realized_fx_gain"]) == Decimal("100")
    assert projection.cash(ledger.account_id, "USD") == Money.zero("USD")
    assert projection.cash(ledger.account_id, "EUR") == Money.from_string("10098.50", "EUR")
    fx_lines = [
        row
        for row in ledger.service.transactions(ledger.fund_id)
        if row["transaction_type"] == "FX_CONVERSION"
    ]
    assert len(fx_lines) == 2
    assert ledger.service.reconcile(ledger.fund_id).status.value == "PASS"
