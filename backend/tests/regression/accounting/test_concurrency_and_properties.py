from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from decimal import Decimal

from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.money import Money
from hermes_capital.services.accounting import AcquisitionCommand, LedgerService

REFERENCE_TIME = datetime(2026, 1, 2, 15, 0, tzinfo=UTC)
INSTRUMENT = "INSTRUMENT-00000001-0000-4000-8000-000000000001"
LISTING = "LISTING-00000001-0000-4000-8000-000000000001"


def acquisition_command(
    ledger,
    *,
    key: str,
    execution_id: str = "concurrent-execution",
    quantity: str = "5",
    unit_price: str = "250",
    gross: str = "1250",
    commission: str = "1.25",
) -> AcquisitionCommand:
    return AcquisitionCommand(
        ledger.context,
        execution_id,
        INSTRUMENT,
        LISTING,
        "EQUITY",
        Quantity.from_value(quantity),
        Money.from_string(unit_price, "EUR"),
        Money.from_string(gross, "EUR"),
        Money.from_string(commission, "EUR"),
        REFERENCE_TIME,
        key,
        "synthetic-concurrency",
    )


def test_concurrent_duplicate_posting_is_serialized_and_idempotent(ledger) -> None:
    command = acquisition_command(ledger, key="concurrent-acquisition")

    def post() -> object:
        service = LedgerService(ledger.engine, ledger.clock)
        return service.apply_acquisition(command)

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: post(), range(2)))

    assert sorted(result.idempotent_replay for result in results) == [False, True]
    assert len(ledger.service.transactions(ledger.fund_id)) == 2
    assert ledger.service.replay(ledger.fund_id).ledger_revision == 2


def test_replay_is_deterministic_and_cost_basis_has_no_residual(ledger) -> None:
    ledger.acquisition(
        execution_id="weighted-acquisition-1",
        idempotency_key="weighted-acquisition-1",
        quantity="3",
        unit_price="10",
        gross="30",
        commission="0",
    )
    ledger.acquisition(
        execution_id="weighted-acquisition-2",
        idempotency_key="weighted-acquisition-2",
        quantity="2",
        unit_price="20",
        gross="40",
        commission="0",
    )
    ledger.disposal(
        execution_id="weighted-disposal-1",
        idempotency_key="weighted-disposal-1",
        quantity="4",
        unit_price="25",
        gross="100",
        commission="0",
    )
    first = ledger.service.replay(ledger.fund_id)
    second = ledger.service.replay(ledger.fund_id)
    pool_key = f"{ledger.account_id}|{INSTRUMENT}|{LISTING}"

    assert first.to_dict() == second.to_dict()
    assert first.quantity(ledger.account_id, INSTRUMENT, LISTING).value == Decimal("1")
    assert first.cost(ledger.account_id, INSTRUMENT, LISTING) == Money.from_string("14", "EUR")
    assert first.cost_basis[pool_key] == (Decimal("14"), "EUR")

    ledger.disposal(
        execution_id="weighted-disposal-2",
        idempotency_key="weighted-disposal-2",
        quantity="1",
        unit_price="30",
        gross="30",
        commission="0",
    )
    closed = ledger.service.replay(ledger.fund_id)
    assert closed.quantity(ledger.account_id, INSTRUMENT, LISTING).is_zero
    assert closed.cost(ledger.account_id, INSTRUMENT, LISTING) == Money.zero("EUR")


def test_small_replay_workload_keeps_monotonic_ledger_sequences(ledger) -> None:
    for number in range(20):
        ledger.acquisition(
            execution_id=f"bulk-acquisition-{number}",
            idempotency_key=f"bulk-acquisition-{number}",
            quantity="1",
            unit_price="10",
            gross="10",
            commission="0",
        )

    transactions = ledger.service.transactions(ledger.fund_id)
    projection = ledger.service.replay(ledger.fund_id)

    assert [int(row["ledger_sequence"]) for row in transactions] == list(range(1, 22))
    assert projection.ledger_revision == 21
    assert projection.quantity(ledger.account_id, INSTRUMENT, LISTING).value == Decimal("20")
