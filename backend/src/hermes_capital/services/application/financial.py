"""Controlled application orchestration over existing M03-M07.1 services."""

from __future__ import annotations

import json
from collections.abc import Mapping
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import Engine

from hermes_capital.api.errors import ResourceNotFound, ServiceNotReady, StateConflict
from hermes_capital.api.security.models import Principal
from hermes_capital.core.clock import Clock, ensure_aware
from hermes_capital.core.settings import ProjectSettings
from hermes_capital.domain.common.identifiers import AccountId, ExperimentId, FundId
from hermes_capital.domain.common.quantities import Quantity
from hermes_capital.domain.money import Money
from hermes_capital.domain.orders import (
    ExecutionMode,
    ListingRule,
    MarketObservation,
    MarketSession,
    OrderIntent,
    OrderSide,
    OrderType,
    TimeInForce,
)
from hermes_capital.infrastructure.database.health import inspect_database
from hermes_capital.infrastructure.market_database.migrations import inspect_market_database
from hermes_capital.infrastructure.market_repositories.repository import MarketDataRepository
from hermes_capital.infrastructure.repositories.accounting_repository import AccountingRepository
from hermes_capital.infrastructure.repositories.valuation_repository import (
    ValuationSnapshotRepository,
)
from hermes_capital.services.accounting import AccountingContext, LedgerService
from hermes_capital.services.broker import (
    BrokerContext,
    BrokerPolicy,
    BrokerResult,
    BrokerService,
    CancelOrderCommand,
    ProcessObservationCommand,
    SubmitOrderCommand,
)
from hermes_capital.services.valuation.accounting_adapter import M03AccountingSnapshotAdapter


class FinancialCoreService:
    """HTTP-safe application facade; route handlers never calculate financial rules."""

    def __init__(
        self,
        settings: ProjectSettings,
        clock: Clock,
        *,
        capital_engine: Engine | None,
        market_database: Path | None = None,
        listings: Mapping[str, ListingRule] | None = None,
        sessions: Mapping[str, MarketSession] | None = None,
        broker_policy: BrokerPolicy | None = None,
        valuation_compute: Any | None = None,
    ) -> None:
        self.settings = settings
        self.clock = clock
        self.capital_engine = capital_engine
        self.market_database = market_database
        self.listings = dict(listings or {})
        self.sessions = dict(sessions or {})
        self.broker_policy = broker_policy or BrokerPolicy()
        self.valuation_compute = valuation_compute
        self.ledger = None if capital_engine is None else LedgerService(capital_engine, clock)
        self.broker = None
        if self.ledger is not None:
            self.broker = BrokerService(self.ledger, clock, policy=self.broker_policy)
            for listing in self.listings.values():
                self.broker.register_listing(listing)
            for session in self.sessions.values():
                self.broker.register_session(session)
        self._valuation_adapter = M03AccountingSnapshotAdapter()

    @property
    def ready(self) -> bool:
        if self.capital_engine is None or not self.settings.paths.capital_database.is_file():
            return False
        try:
            status = inspect_database(
                self.settings.project_root, self.settings.paths.capital_database
            )
            return bool(
                status.initialized
                and status.current_revision == status.head_revision
                and status.integrity == "ok"
                and status.foreign_keys is True
            )
        except Exception:
            return False

    @property
    def market_ready(self) -> bool:
        if self.market_database is None:
            return False
        status = inspect_market_database(self.market_database)
        return status.initialized and status.foreign_keys is True

    def require_ready(self) -> None:
        if not self.ready:
            raise ServiceNotReady(
                "The capital database is unavailable or requires an explicit "
                "administrative upgrade."
            )

    def require_market_ready(self) -> None:
        if not self.market_ready:
            raise ServiceNotReady("The market database is unavailable.")

    def database_status(self) -> dict[str, Any]:
        status = inspect_database(self.settings.project_root, self.settings.paths.capital_database)
        market = (
            inspect_market_database(self.market_database)
            if self.market_database is not None
            else None
        )
        return {
            "capital": status.as_dict(),
            "market": None if market is None else market.as_dict(),
            "financial_reads_available": self.ready,
            "market_reads_available": self.market_ready,
        }

    def _accounting(self) -> LedgerService:
        self.require_ready()
        assert self.ledger is not None
        return self.ledger

    def context_row(self, fund_id: str) -> dict[str, Any]:
        context = self._accounting().context(fund_id)
        if context is None:
            raise ResourceNotFound()
        return context

    def accounting_context(self, fund_id: str) -> AccountingContext:
        row = self.context_row(fund_id)
        return AccountingContext(
            experiment_id=ExperimentId(str(row["experiment_id"])),
            fund_id=FundId(str(row["fund_id"])),
            account_id=AccountId(str(row["account_id"])),
            experiment_name=str(row["experiment_name"]),
            fund_name=str(row["fund_name"]),
            account_name=str(row["account_name"]),
            base_currency=str(row["base_currency"]),
            protocol_version=str(row["protocol_version"]),
            experiment_status=str(row["experiment_status"]),
            fund_status=str(row["fund_status"]),
            initial_capital=Money(
                Decimal(str(row["initial_capital_text"])), str(row["base_currency"])
            ),
        )

    def funds(self, principal: Principal) -> list[dict[str, Any]]:
        self.require_ready()
        assert self.ledger is not None
        with self.ledger.engine.connect() as connection:
            repository = AccountingRepository(connection)
            rows = repository.funds()
            output: list[dict[str, Any]] = []
            for row in rows:
                fund_id = str(row["fund_id"])
                if not principal.can_access_fund(fund_id):
                    continue
                accounts = repository.accounts_for_fund(fund_id)
                if any(
                    principal.can_access_account(str(account["account_id"])) for account in accounts
                ):
                    output.append(row)
        return output

    def fund(self, principal: Principal, fund_id: str) -> dict[str, Any]:
        if not principal.can_access_fund(fund_id):
            raise ResourceNotFound()
        row = self.context_row(fund_id)
        if not principal.can_access_account(str(row["account_id"])):
            raise ResourceNotFound()
        return row

    def accounts(self, principal: Principal, fund_id: str) -> list[dict[str, Any]]:
        self.fund(principal, fund_id)
        assert self.ledger is not None
        with self.ledger.engine.connect() as connection:
            rows = AccountingRepository(connection).accounts_for_fund(fund_id)
        return [row for row in rows if principal.can_access_account(str(row["account_id"]))]

    def projection(self, fund_id: str, upto_revision: int | None = None) -> Any:
        return self._accounting().replay(fund_id, upto_revision)

    def portfolio_positions(self, principal: Principal, fund_id: str) -> list[dict[str, Any]]:
        self.fund(principal, fund_id)
        row = self.context_row(fund_id)
        account_id = str(row["account_id"])
        projection = self.projection(fund_id)
        positions: list[dict[str, Any]] = []
        for key, quantity in sorted(projection.quantities.items()):
            owner, instrument_id, listing_id = key.split("|", 2)
            if owner != account_id or quantity <= 0:
                continue
            listing = None if listing_id == "-" else listing_id
            reserved = projection.reserved_quantity(account_id, instrument_id, listing).value
            cost = projection.cost(account_id, instrument_id, listing)
            positions.append(
                {
                    "position_id": f"POSITION-{account_id}-{instrument_id}-{listing or 'NONE'}",
                    "account_id": account_id,
                    "instrument_id": instrument_id,
                    "listing_id": listing,
                    "quantity_total": str(quantity),
                    "quantity_reserved": str(reserved),
                    "quantity_available": str(quantity - reserved),
                    "historical_cost": None if cost is None else cost.to_dict(),
                    "average_cost": (
                        None
                        if cost is None or quantity == 0
                        else {"amount": str(cost.amount / quantity), "currency": cost.currency}
                    ),
                    "market_price": None,
                    "market_value_base": None,
                    "valuation_quality": "UNAVAILABLE",
                    "issues": ["VALUATION_NOT_PERSISTED"],
                }
            )
        return positions

    def cash(self, principal: Principal, fund_id: str) -> list[dict[str, Any]]:
        self.fund(principal, fund_id)
        row = self.context_row(fund_id)
        account_id = str(row["account_id"])
        projection = self.projection(fund_id)
        result: list[dict[str, Any]] = []
        for key, settled in sorted(projection.cash_balances.items()):
            owner, currency = key.split("|", 1)
            if owner != account_id:
                continue
            reserved = projection.reserved_cash.get(key, Decimal("0"))
            result.append(
                {
                    "account_id": account_id,
                    "currency": currency,
                    "settled": str(settled),
                    "reserved": str(reserved),
                    "available": str(settled - reserved),
                }
            )
        return result

    def receivables(self, principal: Principal, fund_id: str) -> list[dict[str, Any]]:
        self.fund(principal, fund_id)
        projection = self.projection(fund_id)
        return [
            {
                "account_code": line.code,
                "category": "RECEIVABLE",
                "amount": str(line.closing_balance),
                "currency": line.currency,
                "spendable": False,
                "status": "OUTSTANDING" if line.closing_balance > 0 else "SETTLED",
            }
            for line in projection.trial_balance
            if line.code in {"1410", "1420", "1430"} and line.closing_balance >= 0
        ]

    def _latest_snapshot(self, fund_id: str) -> dict[str, Any] | None:
        self.require_ready()
        assert self.ledger is not None
        with self.ledger.engine.connect() as connection:
            return ValuationSnapshotRepository(connection).latest(fund_id)

    def valuation_snapshot(
        self, principal: Principal, fund_id: str, snapshot_id: str
    ) -> dict[str, Any]:
        self.fund(principal, fund_id)
        assert self.ledger is not None
        with self.ledger.engine.connect() as connection:
            result = ValuationSnapshotRepository(connection).get(snapshot_id)
        if result is None or str(result["fund_id"]) != fund_id:
            raise ResourceNotFound()
        return result

    def valuations(
        self, principal: Principal, fund_id: str, limit: int = 50
    ) -> list[dict[str, Any]]:
        self.fund(principal, fund_id)
        assert self.ledger is not None
        with self.ledger.engine.connect() as connection:
            return ValuationSnapshotRepository(connection).list_for_fund(
                fund_id, limit=max(1, min(limit, 200))
            )

    def portfolio_summary(self, principal: Principal, fund_id: str) -> dict[str, Any]:
        self.fund(principal, fund_id)
        context = self.context_row(fund_id)
        snapshot = self._latest_snapshot(fund_id)
        projection = self.projection(fund_id)
        currency = str(context["base_currency"])
        income = Decimal("0")
        commissions = Decimal("0")
        assert self.ledger is not None
        with self.ledger.engine.connect() as connection:
            repository = AccountingRepository(connection)
            for row in repository.journal_rows(fund_id):
                amount = Decimal(str(row["accounting_amount_text"]))
                if str(row["ledger_account_code"]) == "4200" and str(row["side"]) == "CREDIT":
                    income += amount
                if str(row["ledger_account_code"]) in {"5500", "5600", "5700"}:
                    commissions += amount if str(row["side"]) == "DEBIT" else -amount
        if snapshot is None:
            return {
                "fund_id": fund_id,
                "currency": currency,
                "initial_capital": str(projection.initial_capital),
                "settled_cash": None,
                "reserved_cash": None,
                "available_cash": None,
                "receivables": None,
                "market_value": None,
                "nav": None,
                "economic_result": None,
                "simple_return": None,
                "realized_result": {"amount": str(projection.realized_gains), "currency": currency},
                "unrealized_result": None,
                "income": {"amount": str(income), "currency": currency},
                "commissions": {"amount": str(commissions), "currency": currency},
                "accounting_revision": projection.ledger_revision,
                "quality": "UNAVAILABLE",
                "issues": ["VALUATION_NOT_PERSISTED"],
            }
        result = json.loads(str(snapshot["result_json"]))
        return {
            "fund_id": fund_id,
            "currency": currency,
            "initial_capital": result.get("accounting", {}).get("initial_capital"),
            "settled_cash": result.get("cash_settled"),
            "reserved_cash": result.get("cash_reserved"),
            "available_cash": result.get("cash_available"),
            "receivables": result.get("receivables"),
            "market_value": result.get("market_value"),
            "nav": result.get("nav"),
            "economic_result": result.get("total_result"),
            "simple_return": result.get("simple_return"),
            "realized_result": result.get("realized_result"),
            "unrealized_result": result.get("unrealized_result"),
            "income": {"amount": str(income), "currency": currency},
            "commissions": {"amount": str(commissions), "currency": currency},
            "accounting_revision": snapshot.get("accounting_revision"),
            "valuation_as_of": snapshot.get("valuation_as_of"),
            "knowledge_cutoff": snapshot.get("knowledge_cutoff"),
            "snapshot_id": snapshot.get("snapshot_id"),
            "quality": result.get("status"),
            "issues": result.get("issues", []),
        }

    def compute_valuation(self, principal: Principal, fund_id: str, request: Any) -> dict[str, Any]:
        self.fund(principal, fund_id)
        if self.valuation_compute is None:
            raise ServiceNotReady(
                "Valuation computation is unavailable without an injected trusted "
                "market-selection adapter."
            )
        result = self.valuation_compute(fund_id, request)
        if not isinstance(result, dict):
            raise ServiceNotReady("The trusted valuation adapter returned an invalid result.")
        return result

    def allocations(self, principal: Principal, fund_id: str) -> dict[str, Any]:
        self.fund(principal, fund_id)
        snapshot = self._latest_snapshot(fund_id)
        if snapshot is None:
            return {"status": "UNAVAILABLE", "issues": ["VALUATION_NOT_PERSISTED"], "lines": []}
        result = json.loads(str(snapshot["result_json"]))
        if not isinstance(result, dict):
            raise ServiceNotReady("The persisted valuation payload is invalid.")
        allocations = result.get("allocations", {"status": "UNAVAILABLE", "lines": []})
        if not isinstance(allocations, dict):
            raise ServiceNotReady("The persisted allocation payload is invalid.")
        return allocations

    def transactions(
        self, principal: Principal, fund_id: str, *, page_size: int, cursor: str | None
    ) -> tuple[list[dict[str, Any]], str | None]:
        self.fund(principal, fund_id)
        sequence = None if cursor is None else int(cursor)
        assert self.ledger is not None
        with self.ledger.engine.connect() as connection:
            rows = AccountingRepository(connection).transactions(fund_id)
        filtered = [
            row for row in rows if sequence is None or int(row["ledger_sequence"]) > sequence
        ]
        page = filtered[:page_size]
        next_cursor = (
            None if len(filtered) <= page_size or not page else str(page[-1]["ledger_sequence"])
        )
        return page, next_cursor

    def transaction(
        self, principal: Principal, fund_id: str, transaction_id: str
    ) -> dict[str, Any]:
        self.fund(principal, fund_id)
        assert self.ledger is not None
        with self.ledger.engine.connect() as connection:
            repository = AccountingRepository(connection)
            row = repository.transaction_by_id(transaction_id)
            if row is not None and str(row["fund_id"]) == fund_id:
                row["lines"] = repository.journal_lines(transaction_id)
        if row is None or str(row["fund_id"]) != fund_id:
            raise ResourceNotFound()
        return row

    def journal(
        self, principal: Principal, fund_id: str, *, page_size: int
    ) -> list[dict[str, Any]]:
        self.fund(principal, fund_id)
        assert self.ledger is not None
        with self.ledger.engine.connect() as connection:
            rows = AccountingRepository(connection).journal_rows(fund_id)
        return rows[:page_size]

    def reconciliation(self, principal: Principal, fund_id: str) -> dict[str, Any]:
        self.fund(principal, fund_id)
        return self._accounting().reconcile(fund_id).to_dict()

    def orders(
        self, principal: Principal, fund_id: str, status: str | None = None
    ) -> list[dict[str, Any]]:
        self.fund(principal, fund_id)
        assert self.broker is not None
        return self.broker.list_orders(
            BrokerContext(self.accounting_context(fund_id)), status=status
        )

    def order(self, principal: Principal, fund_id: str, order_id: str) -> dict[str, Any]:
        self.fund(principal, fund_id)
        assert self.broker is not None
        row = self.broker.get_order(order_id)
        if row is None or str(row["fund_id"]) != fund_id:
            raise ResourceNotFound()
        return row

    def order_events(
        self, principal: Principal, fund_id: str, order_id: str
    ) -> list[dict[str, Any]]:
        self.order(principal, fund_id, order_id)
        assert self.broker is not None
        return self.broker.order_history(order_id)

    def executions(
        self, principal: Principal, fund_id: str, order_id: str | None = None
    ) -> list[dict[str, Any]]:
        self.fund(principal, fund_id)
        assert self.broker is not None
        return self.broker.list_executions(
            BrokerContext(self.accounting_context(fund_id)), order_id=order_id
        )

    def preview_order(self, principal: Principal, fund_id: str, request: Any) -> dict[str, Any]:
        self.fund(principal, fund_id)
        if not principal.can_access_account(str(request.account_id)):
            raise ResourceNotFound()
        assert self.broker is not None
        listing = self.listings.get(request.listing_id)
        if listing is None or listing.instrument_id != request.instrument_id:
            raise ResourceNotFound("The requested listing is not registered in this application.")
        quantity = request.quantity.to_decimal()
        price_input = request.limit_price or request.reservation_price
        if price_input is None:
            return {
                "status": "UNAVAILABLE",
                "eligible": False,
                "blocking_reasons": ["RESERVATION_PRICE_REQUIRED"],
            }
        price = price_input.to_money()
        gross = price.amount * quantity
        commission = self.broker_policy.commission(
            gross=Money(gross, price.currency), instrument_class=listing.instrument_class
        )
        if request.side == "BUY":
            cash = self.cash(principal, fund_id)
            matching = next((item for item in cash if item["currency"] == price.currency), None)
            available = Decimal("0") if matching is None else Decimal(matching["available"])
            required = gross + commission.amount
            return {
                "status": "AVAILABLE" if available >= required else "REJECTED",
                "eligible": available >= required,
                "estimated_notional": {"amount": str(gross), "currency": price.currency},
                "estimated_commission": commission.to_dict(),
                "estimated_cash_requirement": {"amount": str(required), "currency": price.currency},
                "available_cash": {"amount": str(available), "currency": price.currency},
                "blocking_reasons": []
                if available >= required
                else ["INSUFFICIENT_AVAILABLE_CASH"],
                "mutated": False,
            }
        projection = self.projection(fund_id)
        available_quantity = projection.available_quantity(
            str(self.context_row(fund_id)["account_id"]), request.instrument_id, request.listing_id
        ).value
        eligible = available_quantity >= quantity
        return {
            "status": "AVAILABLE" if eligible else "REJECTED",
            "eligible": eligible,
            "estimated_notional": {"amount": str(gross), "currency": price.currency},
            "estimated_commission": commission.to_dict(),
            "available_quantity": str(available_quantity),
            "blocking_reasons": [] if eligible else ["INSUFFICIENT_AVAILABLE_QUANTITY"],
            "mutated": False,
        }

    def _order_intent(
        self, fund_id: str, request: Any, idempotency_key: str
    ) -> tuple[OrderIntent, ListingRule]:
        listing = self.listings.get(request.listing_id)
        if listing is None or listing.instrument_id != request.instrument_id:
            raise ResourceNotFound("The requested listing is not registered in this application.")
        context = self.accounting_context(fund_id)
        expires = request.expires_at
        if expires is not None:
            expires = ensure_aware(expires)
        if request.time_in_force == "GTD" and expires is None:
            raise StateConflict("INVALID_EXPIRATION", "GTD orders require an expiration timestamp.")
        if request.time_in_force != "GTD" and expires is not None:
            raise StateConflict("INVALID_EXPIRATION", "Only GTD orders may carry an expiration.")
        limit_price = None if request.limit_price is None else request.limit_price.to_money()
        reservation_price = (
            None if request.reservation_price is None else request.reservation_price.to_money()
        )
        intent = OrderIntent(
            intent_id=f"API-INTENT-{idempotency_key}",
            experiment_id=str(context.experiment_id),
            fund_id=fund_id,
            account_id=str(request.account_id),
            instrument_id=request.instrument_id,
            listing_id=request.listing_id,
            side=OrderSide(request.side),
            order_type=OrderType(request.order_type),
            quantity=Quantity(request.quantity.to_decimal()),
            settlement_currency=listing.settlement_currency,
            time_in_force=TimeInForce(request.time_in_force),
            limit_price=limit_price,
            expires_at=expires,
            decision_id=request.decision_reference,
            session_id=request.session_id,
            mandate_version_id=request.mandate_version,
            purpose=request.purpose,
            requested_at=ensure_aware(self.clock.now()),
            reservation_price=reservation_price,
            idempotency_key=idempotency_key,
            execution_mode=ExecutionMode.SYNTHETIC_QUOTE,
        )
        return intent, listing

    def submit_order(
        self, principal: Principal, fund_id: str, request: Any, key: str
    ) -> BrokerResult:
        self.fund(principal, fund_id)
        context = self.accounting_context(fund_id)
        if not principal.can_access_account(str(request.account_id)):
            raise ResourceNotFound()
        if str(request.account_id) != str(context.account_id):
            raise ResourceNotFound()
        assert self.broker is not None
        intent, listing = self._order_intent(fund_id, request, key)
        return self.broker.submit_order(SubmitOrderCommand(BrokerContext(context), intent, listing))

    def cancel_order(
        self, principal: Principal, fund_id: str, order_id: str, key: str, reason: str
    ) -> BrokerResult:
        self.order(principal, fund_id, order_id)
        assert self.broker is not None
        return self.broker.cancel_order(
            CancelOrderCommand(
                BrokerContext(self.accounting_context(fund_id)), order_id, key, reason
            )
        )

    def process_trusted_observation(
        self, fund_id: str, order_id: str, observation: MarketObservation
    ) -> BrokerResult:
        """Developer/demo-only orchestration; never exposed as a public route."""

        assert self.broker is not None
        return self.broker.process_observation(
            ProcessObservationCommand(
                BrokerContext(self.accounting_context(fund_id)), order_id, observation
            )
        )

    def corporate_actions(self, principal: Principal, fund_id: str) -> list[dict[str, Any]]:
        self.fund(principal, fund_id)
        assert self.ledger is not None
        from hermes_capital.services.corporate_actions import CorporateActionService

        return CorporateActionService(self.ledger, self.clock).actions()

    def entitlements(
        self, principal: Principal, fund_id: str, account_id: str | None = None
    ) -> list[dict[str, Any]]:
        self.fund(principal, fund_id)
        if account_id is not None and not principal.can_access_account(account_id):
            raise ResourceNotFound()
        assert self.ledger is not None
        from hermes_capital.services.corporate_actions import CorporateActionService

        return CorporateActionService(self.ledger, self.clock).entitlements(fund_id, account_id)

    def corporate_action_revisions(
        self, principal: Principal, fund_id: str, action_id: str
    ) -> list[dict[str, Any]]:
        self.fund(principal, fund_id)
        assert self.ledger is not None
        from hermes_capital.services.corporate_actions import CorporateActionService

        return CorporateActionService(self.ledger, self.clock).revisions(action_id)

    def corporate_action_payments(
        self, principal: Principal, fund_id: str, action_id: str
    ) -> list[dict[str, Any]]:
        self.fund(principal, fund_id)
        assert self.ledger is not None
        from hermes_capital.infrastructure.repositories.corporate_action_repository import (
            CorporateActionRepository,
        )

        with self.ledger.engine.connect() as connection:
            repository = CorporateActionRepository(connection)
            payments: list[dict[str, Any]] = []
            for entitlement in repository.entitlements(fund_id):
                if str(entitlement["action_id"]) == action_id:
                    payments.extend(repository.payments(str(entitlement["entitlement_id"])))
            return payments

    def corporate_action_reconcile(self, principal: Principal, fund_id: str) -> dict[str, Any]:
        self.fund(principal, fund_id)
        assert self.ledger is not None
        from hermes_capital.services.corporate_actions import CorporateActionService

        return CorporateActionService(self.ledger, self.clock).reconcile(fund_id).to_dict()

    def market_providers(self) -> list[dict[str, Any]]:
        self.require_market_ready()
        assert self.market_database is not None
        repository = MarketDataRepository(self.market_database, initialize=False)
        return list(repository.providers())

    def market_observations(
        self, *, listing_id: str | None = None, limit: int = 50
    ) -> list[dict[str, Any]]:
        self.require_market_ready()
        assert self.market_database is not None
        repository = MarketDataRepository(self.market_database, initialize=False)
        return [item.to_dict() for item in repository.observations(listing_id=listing_id)[:limit]]

    def market_summary(self) -> dict[str, Any]:
        self.require_market_ready()
        assert self.market_database is not None
        return MarketDataRepository(self.market_database, initialize=False).summary()

    def market_issues(self) -> list[dict[str, Any]]:
        self.require_market_ready()
        assert self.market_database is not None
        return list(MarketDataRepository(self.market_database, initialize=False).issues())

    def close(self) -> None:
        if self.capital_engine is not None:
            self.capital_engine.dispose()
