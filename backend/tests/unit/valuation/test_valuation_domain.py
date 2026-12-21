from datetime import UTC, datetime, timedelta
from decimal import Decimal

from hermes_capital.domain.common.provenance import DataQuality, Provenance
from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.instruments import Price, PriceType, QuoteUnit
from hermes_capital.domain.money import Money
from hermes_capital.domain.valuation import (
    AccountingSnapshot,
    CashSnapshot,
    FxObservation,
    PositionSnapshotInput,
    QualityStatus,
    ValuationPolicy,
    ValuationQuery,
)
from hermes_capital.domain.valuation.policy import (
    LiquidationPolicy,
    PriceSelectionRule,
    StaleHandling,
)
from hermes_capital.services.valuation import ValuationService

NOW = datetime(2026, 1, 2, 16, tzinfo=UTC)


def _provenance(reference: str, observed: datetime = NOW) -> Provenance:
    return Provenance(
        "synthetic.m05",
        observed,
        observed,
        reference=reference,
        quality=DataQuality.FRESH,
    )


def _query(request_id: str = "REQ-1", *, include_liquidation: bool = False) -> ValuationQuery:
    return ValuationQuery(
        request_id,
        "EXPERIMENT-M05",
        "FUND-M05",
        NOW,
        NOW,
        NOW,
        include_liquidation=include_liquidation,
    )


def _reference_accounting() -> AccountingSnapshot:
    return AccountingSnapshot(
        "EXPERIMENT-M05",
        "FUND-M05",
        7,
        "EUR",
        Money(Decimal("10000"), "EUR"),
        cash=(
            CashSnapshot(
                "ACCOUNT-M05",
                "EUR",
                Money(Decimal("2175"), "EUR"),
                Money.zero("EUR"),
            ),
        ),
        positions=(
            PositionSnapshotInput(
                "POSITION-EQUITY",
                "ACCOUNT-M05",
                "INSTRUMENT-EQUITY",
                "LISTING-EQUITY",
                Quantity.from_value("10"),
                Quantity.zero(),
                Money(Decimal("5000"), "EUR"),
                "EUR",
                "EQUITY",
                "EQUITIES",
            ),
            PositionSnapshotInput(
                "POSITION-ETF",
                "ACCOUNT-M05",
                "INSTRUMENT-ETF",
                "LISTING-ETF",
                Quantity.from_value("10"),
                Quantity.zero(),
                Money(Decimal("2800"), "EUR"),
                "EUR",
                "ETF",
                "EQUITIES",
            ),
        ),
        realized_gain=Money.zero("EUR"),
        realized_loss=Money.zero("EUR"),
        expenses=Money(Decimal("25"), "EUR"),
    )


def _reference_prices() -> tuple[Price, Price]:
    return (
        Price(
            "LISTING-EQUITY",
            Decimal("550"),
            QuoteUnit.standard("EUR"),
            NOW,
            NOW,
            _provenance("price-equity"),
            PriceType.CLOSE,
        ),
        Price(
            "LISTING-ETF",
            Decimal("283"),
            QuoteUnit.standard("EUR"),
            NOW,
            NOW,
            _provenance("price-etf"),
            PriceType.CLOSE,
        ),
    )


def test_reference_multi_asset_portfolio_reconciles_to_expected_nav() -> None:
    result = ValuationService().value(_query(), _reference_accounting(), _reference_prices())

    assert result.status is QualityStatus.COMPLETE
    assert result.nav == Money(Decimal("10505"), "EUR")
    assert result.market_value == Money(Decimal("8330"), "EUR")
    assert result.carrying_value == Money(Decimal("7800"), "EUR")
    assert result.unrealized_result == Money(Decimal("530"), "EUR")
    assert result.realized_result == Money(Decimal("-25"), "EUR")
    assert result.total_result == Money(Decimal("505"), "EUR")
    assert result.simple_return == Decimal("0.0505")
    assert result.allocations.complete is True


def test_reserved_cash_is_included_once_and_available_cash_is_lower() -> None:
    accounting = _reference_accounting()
    reserved_cash = CashSnapshot(
        "ACCOUNT-M05",
        "EUR",
        Money(Decimal("2175"), "EUR"),
        Money(Decimal("500"), "EUR"),
    )
    accounting = AccountingSnapshot(
        accounting.experiment_id,
        accounting.fund_id,
        accounting.accounting_revision,
        accounting.base_currency,
        accounting.initial_capital,
        cash=(reserved_cash,),
        positions=accounting.positions,
        realized_gain=accounting.realized_gain,
        realized_loss=accounting.realized_loss,
        expenses=accounting.expenses,
    )

    result = ValuationService().value(_query(), accounting, _reference_prices())

    assert result.cash_settled == Money(Decimal("2175"), "EUR")
    assert result.cash_reserved == Money(Decimal("500"), "EUR")
    assert result.cash_available == Money(Decimal("1675"), "EUR")
    assert result.nav == Money(Decimal("10505"), "EUR")
    assert result.positions[0].position.quantity == Quantity.from_value("10")


def test_gbx_unit_direct_fx_and_fractional_crypto_are_normalized_exactly() -> None:
    accounting = AccountingSnapshot(
        "EXPERIMENT-M05",
        "FUND-M05",
        2,
        "EUR",
        Money(Decimal("5000"), "EUR"),
        cash=(CashSnapshot("ACCOUNT-M05", "USD", Money(Decimal("110"), "USD"), Money.zero("USD")),),
        positions=(
            PositionSnapshotInput(
                "POSITION-GBX",
                "ACCOUNT-M05",
                "INSTRUMENT-GBX",
                "LISTING-GBX",
                Quantity.from_value("100"),
                Quantity.zero(),
                Money(Decimal("200"), "EUR"),
                "GBP",
                "EQUITY",
                "EQUITIES",
            ),
            PositionSnapshotInput(
                "POSITION-CRYPTO",
                "ACCOUNT-M05",
                "INSTRUMENT-CRYPTO",
                "LISTING-CRYPTO",
                Quantity.from_value("0.125"),
                Quantity.zero(),
                Money(Decimal("1000"), "EUR"),
                "USD",
                "CRYPTO_ASSET",
                "CRYPTO",
            ),
        ),
        realized_gain=Money.zero("EUR"),
        realized_loss=Money.zero("EUR"),
        expenses=Money.zero("EUR"),
    )
    gbp_eur = FxObservation(
        "GBP", "EUR", Decimal("1.20"), NOW, NOW, "synthetic.fx", reference="fx-gbp"
    )
    eur_usd = FxObservation(
        "EUR", "USD", Decimal("1.10"), NOW, NOW, "synthetic.fx", reference="fx-usd"
    )
    prices = (
        Price(
            "LISTING-GBX",
            Decimal("250"),
            QuoteUnit.minor_unit("GBX", "GBP", 100),
            NOW,
            NOW,
            _provenance("price-gbx"),
            PriceType.CLOSE,
        ),
        Price(
            "LISTING-CRYPTO",
            Decimal("8800"),
            QuoteUnit.standard("USD"),
            NOW,
            NOW,
            _provenance("price-crypto"),
            PriceType.LAST,
        ),
    )

    result = ValuationService().value(_query(), accounting, prices, (gbp_eur, eur_usd))

    assert result.status is QualityStatus.COMPLETE
    assert result.positions[0].native_market_value == Money(Decimal("250"), "GBP")
    assert result.positions[0].base_market_value == Money(Decimal("300"), "EUR")
    assert result.positions[1].native_market_value == Money(Decimal("1100"), "USD")
    assert result.positions[1].base_market_value == Money(Decimal("1000"), "EUR")
    assert result.cash_settled == Money(Decimal("100"), "EUR")
    assert result.market_value == Money(Decimal("1300"), "EUR")


def test_missing_price_does_not_become_zero_or_a_complete_nav() -> None:
    result = ValuationService().value(_query(), _reference_accounting(), _reference_prices()[:1])

    assert result.nav is None
    assert result.market_value is None
    assert result.status is QualityStatus.PARTIAL
    assert any(issue.code.value in {"PRICE_MISSING", "LISTING_MISMATCH"} for issue in result.issues)


def test_as_known_rejects_a_future_observation_even_when_it_is_supplied() -> None:
    future = NOW + timedelta(minutes=1)
    price = Price(
        "LISTING-EQUITY",
        Decimal("999"),
        QuoteUnit.standard("EUR"),
        future,
        future,
        _provenance("future", future),
        PriceType.CLOSE,
    )
    result = ValuationService().value(_query(), _reference_accounting(), (price,))

    assert result.nav is None
    assert any(issue.code.value == "PRICE_FUTURE" for issue in result.issues)


def test_genuinely_missing_availability_is_not_treated_as_available() -> None:
    price = Price(
        "LISTING-EQUITY",
        Decimal("550"),
        QuoteUnit.standard("EUR"),
        NOW,
        None,
        Provenance("synthetic.no-publication-time", NOW, None, reference="unknown-time"),
        PriceType.CLOSE,
    )
    result = ValuationService().value(_query(), _reference_accounting(), (price,))

    assert result.nav is None
    assert any(issue.code.value == "PRICE_NOT_ADMISSIBLE" for issue in result.issues)


def test_stale_price_can_be_reported_without_being_relabelled_fresh() -> None:
    observed = NOW - timedelta(days=3)
    stale_provenance = Provenance(
        "synthetic.stale",
        observed,
        observed,
        reference="stale",
        quality=DataQuality.STALE,
    )
    stale_prices = tuple(
        Price(
            listing_id,
            amount,
            QuoteUnit.standard("EUR"),
            observed,
            observed,
            stale_provenance,
            PriceType.CLOSE,
        )
        for listing_id, amount in (
            ("LISTING-EQUITY", Decimal("550")),
            ("LISTING-ETF", Decimal("283")),
        )
    )

    result = ValuationService().value(_query(), _reference_accounting(), stale_prices)

    assert result.status is QualityStatus.STALE
    assert result.nav == Money(Decimal("10505"), "EUR")
    assert any(issue.code.value == "PRICE_STALE" for issue in result.issues)


def test_strict_stale_policy_blocks_nav_but_default_policy_warns() -> None:
    stale = NOW - timedelta(days=3)
    provenance = Provenance("synthetic.stale", stale, stale, quality=DataQuality.STALE)
    prices = tuple(
        Price(
            item.listing_id, item.amount, item.quote_unit, stale, stale, provenance, item.price_type
        )
        for item in _reference_prices()
    )
    policy = ValuationPolicy(stale_handling=StaleHandling.REJECT)

    result = ValuationService().value(_query(), _reference_accounting(), prices, policy=policy)

    assert result.nav is None
    assert result.status is QualityStatus.PARTIAL


def test_hypothetical_liquidation_does_not_change_nav_or_accounting_snapshot() -> None:
    policy = ValuationPolicy(
        liquidation=LiquidationPolicy(
            enabled=True,
            price_rule=PriceSelectionRule.CLOSE,
            slippage_rate=Decimal("0.01"),
            commission_rate=Decimal("0.002"),
            fx_spread_rate=Decimal("0.001"),
        )
    )
    result = ValuationService().value(
        _query("REQ-LIQ", include_liquidation=True),
        _reference_accounting(),
        _reference_prices(),
        policy=policy,
    )

    assert result.nav == Money(Decimal("10505"), "EUR")
    assert result.liquidation is not None
    assert result.liquidation.net_proceeds == Money(Decimal("10396.71"), "EUR")
    assert result.snapshot.accounting.accounting_revision == 7
