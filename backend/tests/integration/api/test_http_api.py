"""HTTP contract and security tests for the local M08 API."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from hermes_capital.api.application import ApplicationDependencies, create_app
from hermes_capital.api.security.models import PrincipalRole
from hermes_capital.core.clock import FrozenClock
from hermes_capital.core.settings import ProjectSettings, load_project_settings
from hermes_capital.domain.common.identifiers import AccountId, ExperimentId, FundId
from hermes_capital.domain.money import Money
from hermes_capital.domain.orders import ListingRule, MarketSession
from hermes_capital.infrastructure.database.engine import create_sqlite_engine
from hermes_capital.infrastructure.database.migrations import upgrade_database
from hermes_capital.infrastructure.market_database.migrations import upgrade_market_database
from hermes_capital.services.accounting import (
    AccountingContext,
    InitialCapitalCommand,
    LedgerService,
)

PROJECT_ROOT = Path(__file__).parents[4]
REFERENCE_TIME = datetime(2026, 1, 2, 15, 0, tzinfo=UTC)
FUND_ID = "FUND-API-TEST-000000000001"
ACCOUNT_ID = "ACCOUNT-API-TEST-000000000001"
INSTRUMENT_ID = "INSTRUMENT-API-TEST-000000000001"
LISTING_ID = "LISTING-API-TEST-000000000001"
SESSION_ID = "SESSION-API-TEST-000000000001"


@dataclass
class ApiHarness:
    """One isolated migrated API application and its non-persistent test credentials."""

    app: Any
    settings: ProjectSettings
    owner_token: str
    observer_token: str
    fund_id: str
    account_id: str


@pytest.fixture
def api_harness(tmp_path: Path) -> ApiHarness:
    settings = load_project_settings(
        PROJECT_ROOT, environment="test", runtime_root_override=tmp_path / "runtime"
    )
    settings.paths.databases.mkdir(parents=True, exist_ok=True)
    upgrade_database(PROJECT_ROOT, settings.paths.capital_database)
    upgrade_market_database(settings.paths.market_database)

    clock = FrozenClock(REFERENCE_TIME)
    engine = create_sqlite_engine(settings.paths.capital_database)
    context = AccountingContext(
        experiment_id=ExperimentId("EXPERIMENT-API-TEST-000000000001"),
        fund_id=FundId(FUND_ID),
        account_id=AccountId(ACCOUNT_ID),
        experiment_name="M08 API test experiment",
        fund_name="M08 API test fund",
        account_name="M08 API test account",
        base_currency="EUR",
        protocol_version="m03-v1",
        experiment_status="DRAFT",
        fund_status="ACTIVE",
        initial_capital=Money.from_string("10000.00", "EUR"),
    )
    ledger = LedgerService(engine, clock)
    ledger.register_context(context)
    ledger.post_initial_capital(
        InitialCapitalCommand(context, context.initial_capital, REFERENCE_TIME, "api-test-capital")
    )
    engine.dispose()

    listing = ListingRule(
        LISTING_ID,
        INSTRUMENT_ID,
        "EQUITY",
        "EUR",
        quantity_step=Decimal("1"),
        minimum_quantity=Decimal("1"),
        tick_size=Decimal("0.01"),
        fractional_allowed=False,
    )
    session = MarketSession(
        SESSION_ID,
        REFERENCE_TIME - timedelta(hours=1),
        REFERENCE_TIME + timedelta(hours=2),
        "UTC",
    )
    app = create_app(
        settings,
        ApplicationDependencies(
            clock=clock,
            listings={LISTING_ID: listing},
            sessions={SESSION_ID: session},
        ),
    )
    assert app.state.container.security is not None
    owner = app.state.container.security.provision(
        name="M08 owner test",
        role=PrincipalRole.OWNER,
        environment="test",
        fund_ids=[FUND_ID],
        account_ids=[ACCOUNT_ID],
        created_by="test",
    )
    observer = app.state.container.security.provision(
        name="M08 observer test",
        role=PrincipalRole.OBSERVER,
        environment="test",
        fund_ids=[FUND_ID],
        account_ids=[ACCOUNT_ID],
        created_by="test",
    )
    harness = ApiHarness(app, settings, owner.token, observer.token, FUND_ID, ACCOUNT_ID)
    yield harness
    app.state.container.close()


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def order_payload(harness: ApiHarness, *, quantity: str = "2") -> dict[str, Any]:
    return {
        "account_id": harness.account_id,
        "instrument_id": INSTRUMENT_ID,
        "listing_id": LISTING_ID,
        "side": "BUY",
        "order_type": "MARKET",
        "quantity": {"value": quantity},
        "reservation_price": {"amount": "250", "currency": "EUR"},
        "time_in_force": "DAY",
        "session_id": SESSION_ID,
    }


def test_liveness_readiness_and_problem_contract(api_harness: ApiHarness) -> None:
    with TestClient(api_harness.app) as client:
        live = client.get("/health/live")
        ready_denied = client.get("/health/ready")
        ready = client.get("/health/ready", headers=auth(api_harness.owner_token))
        denied = client.get("/api/v1/system/version")

    assert live.status_code == 200
    assert live.json() == {"status": "alive"}
    assert ready_denied.status_code == 401
    assert ready.status_code == 200
    assert denied.status_code == 401
    assert denied.headers["X-Request-ID"]
    problem = denied.json()
    assert problem["type"].startswith("urn:hermes-capital:problem:")
    assert problem["code"] == "AUTHENTICATION_REQUIRED"
    assert "token" not in denied.text.lower()


def test_authenticated_reads_use_scopes_and_decimal_strings(api_harness: ApiHarness) -> None:
    with TestClient(api_harness.app) as client:
        version = client.get("/api/v1/system/version", headers=auth(api_harness.owner_token))
        fund = client.get(f"/api/v1/funds/{FUND_ID}", headers=auth(api_harness.owner_token))
        cash = client.get(
            f"/api/v1/funds/{FUND_ID}/portfolio/cash", headers=auth(api_harness.owner_token)
        )
        forbidden = client.post(
            f"/api/v1/funds/{FUND_ID}/orders/preview",
            headers=auth(api_harness.observer_token),
            json=order_payload(api_harness),
        )
        concealed = client.get(
            "/api/v1/funds/FUND-API-TEST-OTHER/portfolio",
            headers=auth(api_harness.owner_token),
        )

    assert version.status_code == 200
    assert version.json()["data"]["real_trading_enabled"] is False
    assert fund.status_code == 200
    assert fund.json()["data"]["initial_capital"]["amount"] == "10000.00"
    assert cash.status_code == 200
    assert cash.json()["data"][0]["settled"] == "10000.00"
    assert forbidden.status_code == 403
    assert concealed.status_code == 404


def test_strict_financial_input_and_local_host_boundary(api_harness: ApiHarness) -> None:
    with TestClient(api_harness.app, base_url="http://testserver") as client:
        invalid = client.post(
            f"/api/v1/funds/{FUND_ID}/orders/preview",
            headers=auth(api_harness.owner_token),
            json={
                **order_payload(api_harness),
                "reservation_price": {"amount": 250, "currency": "EUR"},
            },
        )
    with TestClient(api_harness.app, base_url="http://evil.example") as hostile_client:
        hostile = hostile_client.get("/health/live")

    assert invalid.status_code == 422
    assert invalid.json()["code"] == "REQUEST_VALIDATION_ERROR"
    assert hostile.status_code == 400
    assert hostile.json()["code"] == "UNSAFE_CONFIGURATION"


def test_paper_submit_is_durable_idempotent_and_scoped(api_harness: ApiHarness) -> None:
    key = "api-test-submit-1"
    payload = order_payload(api_harness)
    with TestClient(api_harness.app) as client:
        first = client.post(
            f"/api/v1/funds/{FUND_ID}/orders",
            headers={**auth(api_harness.owner_token), "Idempotency-Key": key},
            json=payload,
        )
        replay = client.post(
            f"/api/v1/funds/{FUND_ID}/orders",
            headers={**auth(api_harness.owner_token), "Idempotency-Key": key},
            json=payload,
        )
        conflict = client.post(
            f"/api/v1/funds/{FUND_ID}/orders",
            headers={**auth(api_harness.owner_token), "Idempotency-Key": key},
            json={**payload, "quantity": {"value": "3"}},
        )
        order_id = first.json()["data"]["order_id"]
        cancelled = client.post(
            f"/api/v1/funds/{FUND_ID}/orders/{order_id}/cancel",
            headers={**auth(api_harness.owner_token), "Idempotency-Key": "api-test-cancel-1"},
            json={"reason": "test cleanup"},
        )

    assert first.status_code == 201
    assert replay.status_code == 201
    assert replay.json()["data"]["order_id"] == order_id
    assert conflict.status_code == 409
    assert conflict.json()["code"] == "IDEMPOTENCY_CONFLICT"
    assert cancelled.status_code == 200
    assert cancelled.json()["data"]["status"] == "CANCELLED"

    assert api_harness.app.state.container.security is not None
    records = api_harness.app.state.container.security.get_idempotency(
        "missing-principal", FUND_ID, "ORDER_SUBMIT", key
    )
    assert records is None


def test_token_survives_application_restart_without_plaintext_storage(
    api_harness: ApiHarness,
) -> None:
    old_app = api_harness.app
    assert old_app.state.container.security is not None
    with TestClient(old_app) as client:
        assert (
            client.get("/api/v1/system/me", headers=auth(api_harness.owner_token)).status_code
            == 200
        )
    old_app.state.container.close()

    restarted = create_app(api_harness.settings)
    try:
        with TestClient(restarted) as client:
            response = client.get("/api/v1/system/me", headers=auth(api_harness.owner_token))
        assert response.status_code == 200
        assert response.json()["data"]["principal_type"] == "HUMAN"
        assert restarted.state.container.security is not None
        with restarted.state.container.security.engine.connect() as connection:
            rows = connection.exec_driver_sql(
                "SELECT token_hash, token_prefix FROM api_credentials"
            ).fetchall()
        assert rows
        assert all(api_harness.owner_token not in row[0] for row in rows)
        assert all(api_harness.owner_token != row[1] for row in rows)
    finally:
        restarted.state.container.close()


def test_openapi_is_reproducible_and_not_public(api_harness: ApiHarness) -> None:
    with TestClient(api_harness.app) as client:
        public = client.get("/openapi.json")
        contract = client.get("/api/v1/system/openapi.json", headers=auth(api_harness.owner_token))

    assert public.status_code == 404
    assert contract.status_code == 200
    document = contract.json()
    assert document["info"]["version"] == "0.8.0-dev"
    assert "bearerAuth" in document["components"]["securitySchemes"]
    assert api_harness.owner_token not in contract.text


def test_audit_events_are_structured(api_harness: ApiHarness) -> None:
    with TestClient(api_harness.app) as client:
        client.get("/api/v1/system/version", headers=auth(api_harness.owner_token))
        client.get("/api/v1/system/version")

    assert api_harness.app.state.container.security is not None
    events = api_harness.app.state.container.security.audit_events(limit=20)
    assert len(events) >= 2
    assert {event["result"] for event in events} >= {"SUCCESS", "DENIED"}
    assert all(event["request_id"] for event in events)
    assert all("duration_ms_text" in event for event in events)


async def _submit_concurrently(harness: ApiHarness) -> list[httpx.Response]:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=harness.app), base_url="http://testserver"
    ) as client:
        headers = {
            **auth(harness.owner_token),
            "Idempotency-Key": "api-concurrent-submit-1",
        }
        return list(
            await asyncio.gather(
                *[
                    client.post(
                        f"/api/v1/funds/{harness.fund_id}/orders",
                        headers=headers,
                        json=order_payload(harness),
                    )
                    for _ in range(4)
                ]
            )
        )


def test_concurrent_identical_submit_has_one_durable_effect(api_harness: ApiHarness) -> None:
    responses = asyncio.run(_submit_concurrently(api_harness))
    assert all(response.status_code == 201 for response in responses), [
        (response.status_code, response.text) for response in responses
    ]
    order_ids = {response.json()["data"]["order_id"] for response in responses}
    assert len(order_ids) == 1

    assert api_harness.app.state.container.security is not None
    principal = api_harness.app.state.container.security.authenticate(
        api_harness.owner_token, "test"
    )
    rows = api_harness.app.state.container.financial.orders(principal, api_harness.fund_id)
    assert len(rows) == 1
