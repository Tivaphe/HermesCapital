"""Small SQLAlchemy Core repository for the M03 accounting schema."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from sqlalchemy import Connection, text


class AccountingRepository:
    """Repository bound to one explicit SQLAlchemy connection and transaction."""

    def __init__(self, connection: Connection) -> None:
        self.connection = connection

    def execute(self, statement: str, parameters: Mapping[str, Any] | None = None) -> None:
        self.connection.execute(text(statement), parameters or {})

    def one(
        self, statement: str, parameters: Mapping[str, Any] | None = None
    ) -> dict[str, Any] | None:
        row = self.connection.execute(text(statement), parameters or {}).mappings().first()
        return None if row is None else dict(row)

    def many(
        self, statement: str, parameters: Mapping[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        return [
            dict(row)
            for row in self.connection.execute(text(statement), parameters or {}).mappings()
        ]

    def insert_experiment(self, values: Mapping[str, Any]) -> None:
        self.execute(
            """
            INSERT INTO experiments
            (experiment_id, name, protocol_version, status, description, created_at)
            VALUES (:experiment_id, :name, :protocol_version, :status, :description, :created_at)
            """,
            values,
        )

    def insert_fund(self, values: Mapping[str, Any]) -> None:
        self.execute(
            """
            INSERT INTO funds
            (fund_id, experiment_id, name, mode, base_currency,
             initial_capital_text, status, created_at)
            VALUES (:fund_id, :experiment_id, :name, :mode, :base_currency,
                    :initial_capital_text, :status, :created_at)
            """,
            values,
        )

    def insert_portfolio_account(self, values: Mapping[str, Any]) -> None:
        self.execute(
            """
            INSERT INTO portfolio_accounts
            (account_id, fund_id, name, account_type, currency, status, created_at)
            VALUES (:account_id, :fund_id, :name, :account_type, :currency, :status, :created_at)
            """,
            values,
        )

    def context(self, fund_id: str) -> dict[str, Any] | None:
        return self.one(
            """
            SELECT f.fund_id, f.experiment_id, f.name AS fund_name, f.mode,
                   f.base_currency, f.initial_capital_text, f.status AS fund_status,
                   e.name AS experiment_name, e.status AS experiment_status,
                   e.protocol_version, a.account_id, a.name AS account_name,
                   a.account_type, a.status AS account_status
            FROM funds f
            JOIN experiments e ON e.experiment_id = f.experiment_id
            JOIN portfolio_accounts a ON a.fund_id = f.fund_id
            WHERE f.fund_id = :fund_id
            ORDER BY a.account_id
            LIMIT 1
            """,
            {"fund_id": fund_id},
        )

    def funds(self) -> list[dict[str, Any]]:
        return self.many(
            """
            SELECT f.*, e.name AS experiment_name, e.status AS experiment_status,
                   e.protocol_version
            FROM funds f JOIN experiments e ON e.experiment_id = f.experiment_id
            ORDER BY f.created_at, f.fund_id
            """
        )

    def accounts_for_fund(self, fund_id: str) -> list[dict[str, Any]]:
        return self.many(
            """
            SELECT * FROM portfolio_accounts
            WHERE fund_id = :fund_id ORDER BY account_id
            """,
            {"fund_id": fund_id},
        )

    def ledger_account(self, fund_id: str, code: str) -> dict[str, Any] | None:
        return self.one(
            "SELECT * FROM ledger_accounts WHERE fund_id = :fund_id AND code = :code",
            {"fund_id": fund_id, "code": code},
        )

    def ledger_account_by_id(self, account_id: str) -> dict[str, Any] | None:
        return self.one(
            "SELECT * FROM ledger_accounts WHERE ledger_account_id = :account_id",
            {"account_id": account_id},
        )

    def ledger_accounts(self, fund_id: str) -> list[dict[str, Any]]:
        return self.many(
            "SELECT * FROM ledger_accounts WHERE fund_id = :fund_id ORDER BY code",
            {"fund_id": fund_id},
        )

    def insert_ledger_account(self, values: Mapping[str, Any]) -> None:
        self.execute(
            """
            INSERT INTO ledger_accounts
            (ledger_account_id, fund_id, code, name, account_class, normal_balance,
             currency, parent_code, posting_allowed, status)
            VALUES (:ledger_account_id, :fund_id, :code, :name, :account_class,
                    :normal_balance, :currency, :parent_code, :posting_allowed, :status)
            """,
            values,
        )

    def insert_policy(self, values: Mapping[str, Any]) -> None:
        self.execute(
            """
            INSERT INTO accounting_policies
            (policy_id, fund_id, version, accounting_currency, settlement_policy,
             cost_basis_method, allow_external_capital, allow_margin, allow_short)
            VALUES (:policy_id, :fund_id, :version, :accounting_currency,
                    :settlement_policy, :cost_basis_method, :allow_external_capital,
                    :allow_margin, :allow_short)
            """,
            values,
        )

    def policy(self, fund_id: str, version: int) -> dict[str, Any] | None:
        return self.one(
            "SELECT * FROM accounting_policies WHERE fund_id = :fund_id AND version = :version",
            {"fund_id": fund_id, "version": version},
        )

    def latest_sequence(self, fund_id: str) -> int:
        row = self.one(
            """
            SELECT COALESCE(MAX(sequence), 0) AS sequence
            FROM ledger_revisions
            WHERE fund_id = :fund_id
            """,
            {"fund_id": fund_id},
        )
        return int(row["sequence"]) if row is not None else 0

    def insert_event(self, values: Mapping[str, Any]) -> None:
        self.execute(
            """
            INSERT INTO accounting_events
            (event_id, experiment_id, fund_id, event_type, effective_at, recorded_at,
             source_type, source_reference, payload_hash, payload_json,
             description, ledger_sequence)
            VALUES (:event_id, :experiment_id, :fund_id, :event_type, :effective_at,
                    :recorded_at, :source_type, :source_reference, :payload_hash,
                    :payload_json, :description, :ledger_sequence)
            """,
            values,
        )

    def insert_journal_header(self, values: Mapping[str, Any]) -> None:
        self.execute(
            """
            INSERT INTO journal_transactions
            (transaction_id, event_id, experiment_id, fund_id, transaction_type,
             accounting_currency, effective_at, recorded_at, ledger_sequence,
             source_type, source_reference, correlation_id, idempotency_key,
             accounting_policy_version, description, status, reversal_reference,
             decision_reference, order_reference, execution_reference)
            VALUES (:transaction_id, :event_id, :experiment_id, :fund_id, :transaction_type,
                    :accounting_currency, :effective_at, :recorded_at, :ledger_sequence,
                    :source_type, :source_reference, :correlation_id, :idempotency_key,
                    :accounting_policy_version, :description, 'STAGED', :reversal_reference,
                    :decision_reference, :order_reference, :execution_reference)
            """,
            values,
        )

    def insert_journal_line(self, values: Mapping[str, Any]) -> None:
        self.execute(
            """
            INSERT INTO journal_lines
            (line_id, transaction_id, ledger_account_id, account_id, side, accounting_amount_text,
             native_amount_text, native_currency, instrument_id, quantity_text, listing_id,
             fx_observation_reference, accounting_classification, cost_basis_reference,
             source_reference)
            VALUES (:line_id, :transaction_id, :ledger_account_id, :account_id, :side,
                    :accounting_amount_text, :native_amount_text, :native_currency,
                    :instrument_id, :quantity_text, :listing_id,
                    :fx_observation_reference, :accounting_classification,
                    :cost_basis_reference, :source_reference)
            """,
            values,
        )

    def post_journal_header(self, transaction_id: str) -> None:
        self.execute(
            """
            UPDATE journal_transactions
            SET status = 'POSTED'
            WHERE transaction_id = :transaction_id
            """,
            {"transaction_id": transaction_id},
        )

    def insert_revision(self, values: Mapping[str, Any]) -> None:
        self.execute(
            """
            INSERT INTO ledger_revisions
            (revision_id, fund_id, sequence, recorded_at, transaction_id, event_id)
            VALUES (:revision_id, :fund_id, :sequence, :recorded_at, :transaction_id, :event_id)
            """,
            values,
        )

    def idempotency(self, fund_id: str, operation_type: str, key: str) -> dict[str, Any] | None:
        return self.one(
            """
            SELECT * FROM idempotency_records
            WHERE fund_id = :fund_id AND operation_type = :operation_type
              AND idempotency_key = :idempotency_key
            """,
            {"fund_id": fund_id, "operation_type": operation_type, "idempotency_key": key},
        )

    def insert_idempotency(self, values: Mapping[str, Any]) -> None:
        self.execute(
            """
            INSERT INTO idempotency_records
            (idempotency_id, fund_id, operation_type, idempotency_key, payload_hash,
             result_type, result_reference, result_json, created_at)
            VALUES (:idempotency_id, :fund_id, :operation_type, :idempotency_key,
                    :payload_hash, :result_type, :result_reference, :result_json, :created_at)
            """,
            values,
        )

    def transaction_by_id(self, transaction_id: str) -> dict[str, Any] | None:
        return self.one(
            "SELECT * FROM journal_transactions WHERE transaction_id = :transaction_id",
            {"transaction_id": transaction_id},
        )

    def transaction_by_type(self, fund_id: str, transaction_type: str) -> dict[str, Any] | None:
        return self.one(
            """
            SELECT * FROM journal_transactions
            WHERE fund_id = :fund_id AND transaction_type = :transaction_type
            ORDER BY ledger_sequence
            LIMIT 1
            """,
            {"fund_id": fund_id, "transaction_type": transaction_type},
        )

    def transaction_by_source(
        self, fund_id: str, transaction_type: str, source_reference: str
    ) -> dict[str, Any] | None:
        return self.one(
            """
            SELECT * FROM journal_transactions
            WHERE fund_id = :fund_id AND transaction_type = :transaction_type
              AND source_reference = :source_reference
            """,
            {
                "fund_id": fund_id,
                "transaction_type": transaction_type,
                "source_reference": source_reference,
            },
        )

    def reversal_for(self, fund_id: str, transaction_id: str) -> dict[str, Any] | None:
        return self.one(
            """
            SELECT * FROM journal_transactions
            WHERE fund_id = :fund_id AND reversal_reference = :transaction_id
            """,
            {"fund_id": fund_id, "transaction_id": transaction_id},
        )

    def journal_lines(self, transaction_id: str) -> list[dict[str, Any]]:
        return self.many(
            "SELECT * FROM journal_lines WHERE transaction_id = :transaction_id ORDER BY line_id",
            {"transaction_id": transaction_id},
        )

    def transactions(self, fund_id: str, upto_sequence: int | None = None) -> list[dict[str, Any]]:
        where = "fund_id = :fund_id AND status = 'POSTED'"
        params: dict[str, Any] = {"fund_id": fund_id}
        if upto_sequence is not None:
            where += " AND ledger_sequence <= :upto_sequence"
            params["upto_sequence"] = upto_sequence
        return self.many(
            f"SELECT * FROM journal_transactions WHERE {where} ORDER BY ledger_sequence",
            params,
        )

    def journal_rows(
        self,
        fund_id: str,
        upto_sequence: int | None = None,
        effective_at: str | None = None,
    ) -> list[dict[str, Any]]:
        where = "t.fund_id = :fund_id AND t.status = 'POSTED'"
        params: dict[str, Any] = {"fund_id": fund_id}
        if upto_sequence is not None:
            where += " AND t.ledger_sequence <= :upto_sequence"
            params["upto_sequence"] = upto_sequence
        if effective_at is not None:
            where += " AND t.effective_at <= :effective_at"
            params["effective_at"] = effective_at
        return self.many(
            f"""
            SELECT t.*, l.line_id, l.ledger_account_id, l.account_id, l.side,
                   l.accounting_amount_text, l.native_amount_text, l.native_currency,
                   l.instrument_id, l.quantity_text, l.listing_id,
                   l.fx_observation_reference, l.accounting_classification,
                   l.cost_basis_reference, l.source_reference AS line_source_reference,
                   a.code AS ledger_account_code, a.account_class
            FROM journal_transactions t
            JOIN journal_lines l ON l.transaction_id = t.transaction_id
            JOIN ledger_accounts a ON a.ledger_account_id = l.ledger_account_id
            WHERE {where}
            ORDER BY t.ledger_sequence, l.line_id
            """,
            params,
        )

    def quantity_movements(
        self,
        fund_id: str,
        upto_sequence: int | None = None,
        effective_at: str | None = None,
    ) -> list[dict[str, Any]]:
        where = "fund_id = :fund_id"
        params: dict[str, Any] = {"fund_id": fund_id}
        if upto_sequence is not None:
            where += " AND ledger_sequence <= :upto_sequence"
            params["upto_sequence"] = upto_sequence
        if effective_at is not None:
            where += " AND effective_at <= :effective_at"
            params["effective_at"] = effective_at
        return self.many(
            f"SELECT * FROM quantity_movements WHERE {where} ORDER BY ledger_sequence, movement_id",
            params,
        )

    def cost_basis_movements(
        self,
        fund_id: str,
        upto_sequence: int | None = None,
        effective_at: str | None = None,
    ) -> list[dict[str, Any]]:
        where = "c.fund_id = :fund_id"
        params: dict[str, Any] = {"fund_id": fund_id}
        if upto_sequence is not None:
            where += " AND c.ledger_sequence <= :upto_sequence"
            params["upto_sequence"] = upto_sequence
        if effective_at is not None:
            params["effective_at"] = effective_at
            where += " AND t.effective_at <= :effective_at"
        return self.many(
            f"""
            SELECT c.* FROM cost_basis_movements c
            JOIN journal_transactions t ON t.transaction_id = c.transaction_id
            WHERE {where}
            ORDER BY c.ledger_sequence, c.movement_id
            """,
            params,
        )

    def cash_cost_movements(
        self,
        fund_id: str,
        upto_sequence: int | None = None,
        effective_at: str | None = None,
    ) -> list[dict[str, Any]]:
        where = "fund_id = :fund_id"
        params: dict[str, Any] = {"fund_id": fund_id}
        if upto_sequence is not None:
            where += " AND ledger_sequence <= :upto_sequence"
            params["upto_sequence"] = upto_sequence
        if effective_at is not None:
            where += " AND effective_at <= :effective_at"
            params["effective_at"] = effective_at
        return self.many(
            f"""
            SELECT * FROM cash_cost_movements
            WHERE {where}
            ORDER BY ledger_sequence, movement_id
            """,
            params,
        )

    def cash_reservation_events(
        self,
        fund_id: str,
        upto_sequence: int | None = None,
        effective_at: str | None = None,
    ) -> list[dict[str, Any]]:
        where = "fund_id = :fund_id"
        params: dict[str, Any] = {"fund_id": fund_id}
        if upto_sequence is not None:
            where += " AND ledger_sequence <= :upto_sequence"
            params["upto_sequence"] = upto_sequence
        if effective_at is not None:
            where += " AND effective_at <= :effective_at"
            params["effective_at"] = effective_at
        return self.many(
            f"""
            SELECT * FROM cash_reservation_events
            WHERE {where}
            ORDER BY ledger_sequence, event_id
            """,
            params,
        )

    def position_reservation_events(
        self,
        fund_id: str,
        upto_sequence: int | None = None,
        effective_at: str | None = None,
    ) -> list[dict[str, Any]]:
        where = "fund_id = :fund_id"
        params: dict[str, Any] = {"fund_id": fund_id}
        if upto_sequence is not None:
            where += " AND ledger_sequence <= :upto_sequence"
            params["upto_sequence"] = upto_sequence
        if effective_at is not None:
            where += " AND effective_at <= :effective_at"
            params["effective_at"] = effective_at
        return self.many(
            f"""
            SELECT * FROM position_reservation_events
            WHERE {where}
            ORDER BY ledger_sequence, event_id
            """,
            params,
        )

    def insert_quantity_movement(self, values: Mapping[str, Any]) -> None:
        self.execute(
            """
            INSERT INTO quantity_movements
            (movement_id, event_id, transaction_id, fund_id, account_id, instrument_id,
             listing_id, quantity_text, direction, effective_at, ledger_sequence, source_reference)
            VALUES (:movement_id, :event_id, :transaction_id, :fund_id, :account_id,
                    :instrument_id, :listing_id, :quantity_text, :direction,
                    :effective_at, :ledger_sequence, :source_reference)
            """,
            values,
        )

    def insert_cost_basis_movement(self, values: Mapping[str, Any]) -> None:
        self.execute(
            """
            INSERT INTO cost_basis_movements
            (movement_id, event_id, transaction_id, fund_id, account_id, instrument_id,
             listing_id, quantity_text, cost_amount_text, currency, direction, pool_key,
             ledger_sequence, source_reference)
            VALUES (:movement_id, :event_id, :transaction_id, :fund_id, :account_id,
                    :instrument_id, :listing_id, :quantity_text, :cost_amount_text,
                    :currency, :direction, :pool_key, :ledger_sequence, :source_reference)
            """,
            values,
        )

    def insert_cash_cost_movement(self, values: Mapping[str, Any]) -> None:
        self.execute(
            """
            INSERT INTO cash_cost_movements
            (movement_id, event_id, transaction_id, fund_id, account_id, currency,
             native_amount_text, accounting_amount_text, direction, ledger_sequence,
             source_reference)
            VALUES (:movement_id, :event_id, :transaction_id, :fund_id, :account_id,
                    :currency, :native_amount_text, :accounting_amount_text, :direction,
                    :ledger_sequence, :source_reference)
            """,
            values,
        )

    def insert_cash_reservation_event(self, values: Mapping[str, Any]) -> None:
        self.execute(
            """
            INSERT INTO cash_reservation_events
            (event_id, reservation_id, fund_id, account_id, currency, event_type,
             amount_text, created_at, effective_at, source_reference, order_reference,
             expiry_at, idempotency_key, ledger_sequence)
            VALUES (:event_id, :reservation_id, :fund_id, :account_id, :currency,
                    :event_type, :amount_text, :created_at, :effective_at,
                    :source_reference, :order_reference, :expiry_at,
                    :idempotency_key, :ledger_sequence)
            """,
            values,
        )

    def insert_position_reservation_event(self, values: Mapping[str, Any]) -> None:
        self.execute(
            """
            INSERT INTO position_reservation_events
            (event_id, reservation_id, fund_id, account_id, instrument_id, listing_id,
             event_type, quantity_text, created_at, effective_at, source_reference,
             order_reference, expiry_at, idempotency_key, ledger_sequence)
            VALUES (:event_id, :reservation_id, :fund_id, :account_id, :instrument_id,
                    :listing_id, :event_type, :quantity_text, :created_at, :effective_at,
                    :source_reference, :order_reference, :expiry_at,
                    :idempotency_key, :ledger_sequence)
            """,
            values,
        )

    def insert_reversal_transaction(self, values: Mapping[str, Any]) -> None:
        self.insert_journal_header(values)

    def source_events(
        self, fund_id: str, source_type: str, source_reference: str
    ) -> list[dict[str, Any]]:
        return self.many(
            """
            SELECT * FROM accounting_events
            WHERE fund_id = :fund_id AND source_type = :source_type
              AND source_reference = :source_reference
            ORDER BY ledger_sequence
            """,
            {
                "fund_id": fund_id,
                "source_type": source_type,
                "source_reference": source_reference,
            },
        )

    def count_rows(self, table_name: str) -> int:
        allowed = {
            "experiments",
            "funds",
            "journal_transactions",
            "journal_lines",
            "accounting_events",
            "quantity_movements",
            "cash_reservation_events",
            "position_reservation_events",
        }
        if table_name not in allowed:
            raise ValueError("Unsupported accounting table")
        row = self.one(f"SELECT COUNT(*) AS count FROM {table_name}")
        return int(row["count"]) if row is not None else 0
