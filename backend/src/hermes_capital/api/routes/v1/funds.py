"""Scoped financial read endpoints over M03-M07.1 projections."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request

from hermes_capital.api.dependencies import permission_dependency, request_id
from hermes_capital.api.security.models import Principal
from hermes_capital.api.serialization import envelope, safe_value

router = APIRouter(prefix="/funds", tags=["funds", "portfolio", "ledger"])


def _env(request: Request) -> str:
    return str(request.app.state.container.settings.environment.value)


@router.get("")
def list_funds(
    request: Request,
    principal: Principal = Depends(permission_dependency("funds.read")),
) -> dict[str, object]:
    data = [safe_value(item) for item in request.app.state.container.financial.funds(principal)]
    return envelope(data, request_id=request_id(request), environment=_env(request))


@router.get("/{fund_id}")
def get_fund(
    fund_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("funds.read")),
) -> dict[str, object]:
    row = request.app.state.container.financial.fund(principal, fund_id)
    data = {
        "fund_id": row["fund_id"],
        "experiment_id": row["experiment_id"],
        "name": row["fund_name"],
        "experiment_name": row["experiment_name"],
        "mode": row["mode"],
        "base_currency": row["base_currency"],
        "initial_capital": {
            "amount": str(row["initial_capital_text"]),
            "currency": row["base_currency"],
        },
        "status": row["fund_status"],
        "experiment_status": row["experiment_status"],
        "created_at": row.get("created_at"),
        "restrictions": ["PAPER_ONLY", "NO_EXTERNAL_DEPOSITS", "NO_CAPITAL_RESET"],
    }
    return envelope(data, request_id=request_id(request), environment=_env(request))


@router.get("/{fund_id}/accounts")
def list_accounts(
    fund_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("accounts.read")),
) -> dict[str, object]:
    data = [
        safe_value(item)
        for item in request.app.state.container.financial.accounts(principal, fund_id)
    ]
    return envelope(data, request_id=request_id(request), environment=_env(request))


@router.get("/{fund_id}/accounts/{account_id}")
def get_account(
    fund_id: str,
    account_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("accounts.read")),
) -> dict[str, object]:
    rows = request.app.state.container.financial.accounts(principal, fund_id)
    row = next((item for item in rows if str(item["account_id"]) == account_id), None)
    if row is None:
        from hermes_capital.api.errors import ResourceNotFound

        raise ResourceNotFound()
    return envelope(safe_value(row), request_id=request_id(request), environment=_env(request))


@router.get("/{fund_id}/portfolio")
def portfolio_summary(
    fund_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("portfolio.read")),
) -> dict[str, object]:
    data = request.app.state.container.financial.portfolio_summary(principal, fund_id)
    return envelope(
        safe_value(data),
        request_id=request_id(request),
        environment=_env(request),
        quality=str(data.get("quality")),
        issues=data.get("issues", []),
    )


@router.get("/{fund_id}/portfolio/summary")
def portfolio_summary_alias(
    fund_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("portfolio.read")),
) -> dict[str, object]:
    return portfolio_summary(fund_id, request, principal)


@router.get("/{fund_id}/portfolio/positions")
def positions(
    fund_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("positions.read")),
) -> dict[str, object]:
    data = request.app.state.container.financial.portfolio_positions(principal, fund_id)
    return envelope(data, request_id=request_id(request), environment=_env(request))


@router.get("/{fund_id}/portfolio/positions/{position_id}")
def position(
    fund_id: str,
    position_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("positions.read")),
) -> dict[str, object]:
    data = request.app.state.container.financial.portfolio_positions(principal, fund_id)
    item = next((entry for entry in data if entry["position_id"] == position_id), None)
    if item is None:
        from hermes_capital.api.errors import ResourceNotFound

        raise ResourceNotFound()
    return envelope(item, request_id=request_id(request), environment=_env(request))


@router.get("/{fund_id}/portfolio/cash")
def cash(
    fund_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("cash.read")),
) -> dict[str, object]:
    data = request.app.state.container.financial.cash(principal, fund_id)
    return envelope(data, request_id=request_id(request), environment=_env(request))


@router.get("/{fund_id}/portfolio/receivables")
def receivables(
    fund_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("receivables.read")),
) -> dict[str, object]:
    data = request.app.state.container.financial.receivables(principal, fund_id)
    return envelope(data, request_id=request_id(request), environment=_env(request))


@router.get("/{fund_id}/portfolio/allocations")
def allocations(
    fund_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("allocations.read")),
) -> dict[str, object]:
    data = request.app.state.container.financial.allocations(principal, fund_id)
    return envelope(data, request_id=request_id(request), environment=_env(request))


@router.get("/{fund_id}/transactions")
def transactions(
    fund_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("transactions.read")),
    page_size: int = Query(50, ge=1, le=200),
    cursor: str | None = Query(None, max_length=120, pattern=r"^[0-9]+$"),
) -> dict[str, object]:
    rows, next_cursor = request.app.state.container.financial.transactions(
        principal, fund_id, page_size=page_size, cursor=cursor
    )
    return envelope(
        [safe_value(row) for row in rows],
        request_id=request_id(request),
        environment=_env(request),
        page={"page_size": page_size, "next_cursor": next_cursor, "count": len(rows)},
    )


@router.get("/{fund_id}/transactions/{transaction_id}")
def transaction(
    fund_id: str,
    transaction_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("transactions.read")),
) -> dict[str, object]:
    row = request.app.state.container.financial.transaction(principal, fund_id, transaction_id)
    return envelope(safe_value(row), request_id=request_id(request), environment=_env(request))


@router.get("/{fund_id}/ledger/journal")
def journal(
    fund_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("ledger.read")),
    page_size: int = Query(50, ge=1, le=200),
) -> dict[str, object]:
    rows = request.app.state.container.financial.journal(principal, fund_id, page_size=page_size)
    return envelope(
        [safe_value(row) for row in rows],
        request_id=request_id(request),
        environment=_env(request),
        page={"page_size": page_size, "next_cursor": None, "count": len(rows)},
    )


@router.get("/{fund_id}/ledger/balances")
def balances(
    fund_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("ledger.read")),
) -> dict[str, object]:
    request.app.state.container.financial.fund(principal, fund_id)
    projection = request.app.state.container.financial.projection(fund_id)
    return envelope(
        safe_value(projection.to_dict()), request_id=request_id(request), environment=_env(request)
    )


@router.get("/{fund_id}/ledger/reconciliation")
def reconciliation(
    fund_id: str,
    request: Request,
    principal: Principal = Depends(permission_dependency("ledger.read")),
) -> dict[str, object]:
    data = request.app.state.container.financial.reconciliation(principal, fund_id)
    return envelope(
        safe_value(data),
        request_id=request_id(request),
        environment=_env(request),
        quality=str(data.get("status")),
    )
