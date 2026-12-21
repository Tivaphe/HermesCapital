"""Deterministic offline Phase I API demonstration in an isolated temporary runtime."""

from __future__ import annotations

import asyncio
import tempfile
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx

from hermes_capital.api.application import ApplicationDependencies, create_app
from hermes_capital.api.security.models import PrincipalRole
from hermes_capital.core.clock import FrozenClock
from hermes_capital.core.settings import load_project_settings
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

_REFERENCE_TIME = datetime(2026, 1, 2, 15, 0, tzinfo=UTC)
_EXPERIMENT_ID = "EXPERIMENT-API-DEMO-000000000001"
_FUND_ID = "FUND-API-DEMO-000000000001"
_ACCOUNT_ID = "ACCOUNT-API-DEMO-0000000001"
_INSTRUMENT_ID = "INSTRUMENT-API-DEMO-000000001"
_LISTING_ID = "LISTING-API-DEMO-000000001"
_SESSION_ID = "SESSION-API-DEMO-000000001"


def _context() -> AccountingContext:
    return AccountingContext(
        experiment_id=ExperimentId(_EXPERIMENT_ID),
        fund_id=FundId(_FUND_ID),
        account_id=AccountId(_ACCOUNT_ID),
        experiment_name="Hermes Capital API Phase I demo",
        fund_name="Synthetic API demo fund",
        account_name="Synthetic API demo account",
        base_currency="EUR",
        protocol_version="m03-v1",
        experiment_status="DRAFT",
        fund_status="ACTIVE",
        initial_capital=Money.from_string("10000.00", "EUR"),
    )


def _setup(root: Path, runtime_root: Path) -> tuple[Any, Any, FrozenClock, Path]:
    settings = load_project_settings(root, environment="test", runtime_root_override=runtime_root)
    settings.paths.databases.mkdir(parents=True, exist_ok=True)
    upgrade_database(root, settings.paths.capital_database)
    upgrade_market_database(settings.paths.market_database)
    clock = FrozenClock(_REFERENCE_TIME)
    engine = create_sqlite_engine(settings.paths.capital_database)
    ledger = LedgerService(engine, clock)
    context = _context()
    ledger.register_context(context)
    ledger.post_initial_capital(
        InitialCapitalCommand(
            context,
            context.initial_capital,
            _REFERENCE_TIME,
            "api-demo-initial-capital",
        )
    )
    engine.dispose()
    listing = ListingRule(
        _LISTING_ID,
        _INSTRUMENT_ID,
        "EQUITY",
        "EUR",
        quantity_step=Decimal("1"),
        minimum_quantity=Decimal("1"),
        tick_size=Decimal("0.01"),
        fractional_allowed=False,
    )
    session = MarketSession(
        _SESSION_ID,
        _REFERENCE_TIME - timedelta(hours=1),
        _REFERENCE_TIME + timedelta(hours=2),
        "UTC",
    )
    app = create_app(
        settings,
        ApplicationDependencies(
            clock=clock,
            listings={_LISTING_ID: listing},
            sessions={_SESSION_ID: session},
        ),
    )
    return settings, app, clock, settings.paths.capital_database


async def _exercise(app: Any, token: str) -> dict[str, Any]:
    headers = {"Authorization": f"Bearer {token}"}
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        live = await client.get("/health/live")
        unauthenticated = await client.get("/api/v1/system/version")
        version = await client.get("/api/v1/system/version", headers=headers)
        funds = await client.get("/api/v1/funds", headers=headers)
        preview_body = {
            "account_id": _ACCOUNT_ID,
            "instrument_id": _INSTRUMENT_ID,
            "listing_id": _LISTING_ID,
            "side": "BUY",
            "order_type": "MARKET",
            "quantity": {"value": "2"},
            "reservation_price": {"amount": "250", "currency": "EUR"},
            "time_in_force": "DAY",
            "session_id": _SESSION_ID,
        }
        preview = await client.post(
            f"/api/v1/funds/{_FUND_ID}/orders/preview",
            headers=headers,
            json=preview_body,
        )
        submit = await client.post(
            f"/api/v1/funds/{_FUND_ID}/orders",
            headers={**headers, "Idempotency-Key": "api-demo-submit-1"},
            json={**preview_body, "decision_reference": "api-demo-decision"},
        )
        replay = await client.post(
            f"/api/v1/funds/{_FUND_ID}/orders",
            headers={**headers, "Idempotency-Key": "api-demo-submit-1"},
            json={**preview_body, "decision_reference": "api-demo-decision"},
        )
        order_id = submit.json().get("data", {}).get("order_id")
        cancel = await client.post(
            f"/api/v1/funds/{_FUND_ID}/orders/{order_id}/cancel",
            headers={**headers, "Idempotency-Key": "api-demo-cancel-1"},
            json={"reason": "Phase I demo cleanup"},
        )
        return {
            "live_status": live.status_code,
            "unauthenticated_status": unauthenticated.status_code,
            "version_status": version.status_code,
            "funds_status": funds.status_code,
            "fund_count": len(funds.json().get("data", [])),
            "preview_status": preview.status_code,
            "preview_quality": preview.json().get("meta", {}).get("quality"),
            "submit_status": submit.status_code,
            "replay_status": replay.status_code,
            "same_order_on_replay": (
                submit.json().get("data", {}).get("order_id")
                == replay.json().get("data", {}).get("order_id")
            ),
            "cancel_status": cancel.status_code,
            "order_id": order_id,
        }


def run_api_demo(project_root: Path) -> dict[str, Any]:
    """Run HTTP requests against an isolated ASGI app; never touches project runtime data."""

    with tempfile.TemporaryDirectory(prefix="hermes-api-demo-") as temporary:
        runtime_root = Path(temporary) / "runtime"
        _settings, app, _clock, database_path = _setup(project_root, runtime_root)
        container = app.state.container
        assert container.security is not None
        credential = container.security.provision(
            name="API offline demo",
            role=PrincipalRole.OWNER,
            environment="test",
            fund_ids=[_FUND_ID],
            account_ids=[_ACCOUNT_ID],
            created_by="capital-api-demo",
        )
        try:
            payload = asyncio.run(_exercise(app, credential.token))
        finally:
            container.close()
        return {
            "demo": "api-phase-i-offline",
            "environment": "isolated-temporary-test",
            "database_path": str(database_path),
            "token_persisted_as_plaintext": False,
            "network_used": False,
            "real_trading": False,
            "checks": payload,
        }
