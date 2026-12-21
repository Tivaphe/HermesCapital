from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from hermes_capital.domain.accounting import InvalidReservationError
from hermes_capital.domain.currencies import CurrencyRegistry, ExchangeRate
from hermes_capital.domain.money import Money
from hermes_capital.services.accounting import (
    AdjustCashReservationCommand,
    CreateCashReservationCommand,
    FxConversionCommand,
)

REFERENCE_TIME = datetime(2026, 1, 2, 15, 0, tzinfo=UTC)


def test_cash_expiry_keeps_the_original_deadline_after_partial_release(ledger) -> None:
    expiry = REFERENCE_TIME + timedelta(hours=1)
    reservation = ledger.cash_reservation(amount="100", expiry_at=expiry)
    ledger.service.adjust_cash_reservation(
        AdjustCashReservationCommand(
            ledger.context,
            reservation.result_reference,
            Money.from_string("25", "EUR"),
            "RELEASE",
            REFERENCE_TIME,
            "expiry-partial-release",
            "synthetic-expiry-release",
        )
    )

    expired = ledger.service.adjust_cash_reservation(
        AdjustCashReservationCommand(
            ledger.context,
            reservation.result_reference,
            Money.from_string("75", "EUR"),
            "EXPIRE",
            REFERENCE_TIME + timedelta(hours=2),
            "expiry-final",
            "synthetic-expiry-final",
        )
    )

    assert expired.result_reference == reservation.result_reference
    assert ledger.service.replay(ledger.fund_id).reserved(ledger.account_id, "EUR") == Money.zero(
        "EUR"
    )


def test_explicit_reservation_identifier_cannot_be_created_twice(ledger) -> None:
    ledger.cash_reservation()

    with pytest.raises(InvalidReservationError):
        ledger.cash_reservation(idempotency_key="different-reservation-key")


def test_native_cash_reservation_can_fund_a_non_eur_acquisition(ledger) -> None:
    registry = CurrencyRegistry.default()
    eur_usd = ExchangeRate(
        registry.require("EUR"),
        registry.require("USD"),
        Decimal("1.10"),
        REFERENCE_TIME,
        REFERENCE_TIME,
        "synthetic.fx",
    )
    ledger.service.apply_fx_conversion(
        FxConversionCommand(
            ledger.context,
            Money.from_string("1000", "EUR"),
            Money.from_string("1100", "USD"),
            eur_usd,
            Money.zero("EUR"),
            REFERENCE_TIME,
            "native-fx",
            "synthetic-native-fx",
            "synthetic.fx.native",
        )
    )
    reservation = ledger.service.create_cash_reservation(
        CreateCashReservationCommand(
            ledger.context,
            Money.from_string("1100", "USD"),
            REFERENCE_TIME,
            "native-cash-reservation",
            "synthetic-native-reservation",
            reservation_id="RESERVATION-00000003-0000-4000-8000-000000000003",
        )
    )
    acquisition = ledger.acquisition(
        execution_id="native-acquisition",
        idempotency_key="native-acquisition",
        quantity="1",
        unit_price="1100",
        gross="1100",
        commission="0",
        currency="USD",
        accounting_gross="1000",
        reservation_id=reservation.result_reference,
        fx_reference="synthetic.fx.native",
    )

    assert acquisition.details["accounting_cost"] == "1000"
    projection = ledger.service.replay(ledger.fund_id)
    assert projection.cash(ledger.account_id, "USD") == Money.zero("USD")
    assert projection.quantity(
        ledger.account_id,
        "INSTRUMENT-00000001-0000-4000-8000-000000000001",
        "LISTING-00000001-0000-4000-8000-000000000001",
    ).value == Decimal("1")
