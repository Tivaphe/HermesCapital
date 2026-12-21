"""Small SQLAlchemy Core repository for the M04 paper broker."""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from sqlalchemy import Connection, text


class BrokerRepository:
    """Repository bound to the broker's outer transaction connection."""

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

    def order(self, order_id: str) -> dict[str, Any] | None:
        return self.one("SELECT * FROM orders WHERE order_id = :order_id", {"order_id": order_id})

    def order_by_intent(self, intent_id: str) -> dict[str, Any] | None:
        return self.one(
            "SELECT * FROM orders WHERE intent_id = :intent_id", {"intent_id": intent_id}
        )

    def order_by_idempotency(self, fund_id: str, key: str) -> dict[str, Any] | None:
        return self.one(
            "SELECT * FROM orders WHERE fund_id = :fund_id AND idempotency_key = :key",
            {"fund_id": fund_id, "key": key},
        )

    def insert_order(self, values: Mapping[str, Any]) -> None:
        self.execute(
            """
            INSERT INTO orders
            (order_id, intent_id, experiment_id, fund_id, account_id, instrument_id, listing_id,
             instrument_class, side, order_type, requested_quantity_text, filled_quantity_text,
             remaining_quantity_text, limit_price_text, reservation_price_text,
             settlement_currency, time_in_force, created_at, submitted_at, accepted_at,
             expires_at, closed_at, status, decision_reference, mandate_version_reference,
             broker_policy_version, execution_policy_version, fee_policy_version,
             reservation_id, reservation_amount_text, reservation_quantity_text,
             rejection_code, cancellation_reason, idempotency_key, execution_mode,
             last_event_sequence)
            VALUES
            (:order_id, :intent_id, :experiment_id, :fund_id, :account_id, :instrument_id,
             :listing_id, :instrument_class, :side, :order_type, :requested_quantity_text,
             :filled_quantity_text, :remaining_quantity_text, :limit_price_text,
             :reservation_price_text, :settlement_currency, :time_in_force, :created_at,
             :submitted_at, :accepted_at, :expires_at, :closed_at, :status,
             :decision_reference, :mandate_version_reference, :broker_policy_version,
             :execution_policy_version, :fee_policy_version, :reservation_id,
             :reservation_amount_text, :reservation_quantity_text, :rejection_code,
             :cancellation_reason, :idempotency_key, :execution_mode, :last_event_sequence)
            """,
            values,
        )

    def update_order(self, values: Mapping[str, Any]) -> None:
        self.execute(
            """
            UPDATE orders SET
                filled_quantity_text = :filled_quantity_text,
                remaining_quantity_text = :remaining_quantity_text,
                accepted_at = :accepted_at,
                expires_at = :expires_at,
                closed_at = :closed_at,
                status = :status,
                reservation_id = :reservation_id,
                reservation_amount_text = :reservation_amount_text,
                reservation_quantity_text = :reservation_quantity_text,
                rejection_code = :rejection_code,
                cancellation_reason = :cancellation_reason,
                last_event_sequence = :last_event_sequence
            WHERE order_id = :order_id
            """,
            values,
        )

    def insert_event(self, values: Mapping[str, Any]) -> None:
        self.execute(
            """
            INSERT INTO order_events
            (event_id, order_id, fund_id, event_sequence, event_type, previous_status,
             new_status, occurred_at, reason_code, payload_json, correlation_id)
            VALUES (:event_id, :order_id, :fund_id, :event_sequence, :event_type,
                    :previous_status, :new_status, :occurred_at, :reason_code,
                    :payload_json, :correlation_id)
            """,
            values,
        )

    def next_event_sequence(self, order_id: str) -> int:
        row = self.one(
            """
            SELECT COALESCE(MAX(event_sequence), 0) AS sequence
            FROM order_events
            WHERE order_id = :order_id
            """,
            {"order_id": order_id},
        )
        return int(row["sequence"]) + 1 if row is not None else 1

    def events(self, order_id: str) -> list[dict[str, Any]]:
        return self.many(
            "SELECT * FROM order_events WHERE order_id = :order_id ORDER BY event_sequence",
            {"order_id": order_id},
        )

    def submitted_intent(self, order_id: str) -> dict[str, Any] | None:
        row = self.one(
            """
            SELECT payload_json
            FROM order_events
            WHERE order_id = :order_id AND event_type = 'ORDER_SUBMITTED'
            ORDER BY event_sequence
            LIMIT 1
            """,
            {"order_id": order_id},
        )
        if row is None:
            return None
        payload = json.loads(str(row["payload_json"]))
        return dict(payload)

    def insert_idempotency(self, values: Mapping[str, Any]) -> None:
        self.execute(
            """
            INSERT INTO broker_idempotency_records
            (idempotency_id, fund_id, operation_type, idempotency_key, payload_hash,
             result_json, created_at)
            VALUES (:idempotency_id, :fund_id, :operation_type, :idempotency_key,
                    :payload_hash, :result_json, :created_at)
            """,
            values,
        )

    def idempotency(self, fund_id: str, operation_type: str, key: str) -> dict[str, Any] | None:
        return self.one(
            """
            SELECT * FROM broker_idempotency_records
            WHERE fund_id = :fund_id AND operation_type = :operation_type
              AND idempotency_key = :key
            """,
            {"fund_id": fund_id, "operation_type": operation_type, "key": key},
        )

    def insert_observation(self, values: Mapping[str, Any]) -> None:
        self.execute(
            """
            INSERT INTO market_observations
            (observation_id, instrument_id, listing_id, source, market_event_at, available_at,
             recorded_at, quote_currency, market_state, bid_text, ask_text, last_text,
             open_text, high_text, low_text, close_text, liquidity_text,
             consumed_liquidity_text, data_quality, execution_mode, provenance_json)
            VALUES (:observation_id, :instrument_id, :listing_id, :source, :market_event_at,
                    :available_at, :recorded_at, :quote_currency, :market_state, :bid_text,
                    :ask_text, :last_text, :open_text, :high_text, :low_text, :close_text,
                    :liquidity_text, :consumed_liquidity_text, :data_quality,
                    :execution_mode, :provenance_json)
            """,
            values,
        )

    def observation(self, observation_id: str) -> dict[str, Any] | None:
        return self.one(
            "SELECT * FROM market_observations WHERE observation_id = :observation_id",
            {"observation_id": observation_id},
        )

    def update_observation_consumed(self, observation_id: str, consumed: str) -> None:
        self.execute(
            """
            UPDATE market_observations
            SET consumed_liquidity_text = :consumed
            WHERE observation_id = :observation_id
            """,
            {"observation_id": observation_id, "consumed": consumed},
        )

    def insert_execution(self, values: Mapping[str, Any]) -> None:
        self.execute(
            """
            INSERT INTO broker_executions
            (execution_id, order_id, fund_id, fill_sequence, filled_quantity_text,
             executed_unit_price_text, gross_consideration_text, commission_text, currency,
             observation_id, market_event_at, processed_at, accounting_transaction_id,
             reservation_movement_reference, execution_policy_version, fee_policy_version,
             status)
            VALUES (:execution_id, :order_id, :fund_id, :fill_sequence, :filled_quantity_text,
                    :executed_unit_price_text, :gross_consideration_text, :commission_text,
                    :currency, :observation_id, :market_event_at, :processed_at,
                    :accounting_transaction_id, :reservation_movement_reference,
                    :execution_policy_version, :fee_policy_version, :status)
            """,
            values,
        )

    def insert_evidence(self, values: Mapping[str, Any]) -> None:
        self.execute(
            """
            INSERT INTO execution_evidence
            (evidence_id, execution_id, source, source_type, observed_at, available_at,
             accepted_at, eligible_at, recorded_at, raw_bid_text, raw_ask_text,
             raw_reference_text, slippage_ratio_text, spread_status, liquidity_assumption,
             data_quality, synthetic, payload_json)
            VALUES (:evidence_id, :execution_id, :source, :source_type, :observed_at,
                    :available_at, :accepted_at, :eligible_at, :recorded_at,
                    :raw_bid_text, :raw_ask_text, :raw_reference_text, :slippage_ratio_text,
                    :spread_status, :liquidity_assumption, :data_quality, :synthetic,
                    :payload_json)
            """,
            values,
        )

    def executions(
        self, order_id: str | None = None, fund_id: str | None = None
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: dict[str, Any] = {}
        if order_id is not None:
            clauses.append("order_id = :order_id")
            params["order_id"] = order_id
        if fund_id is not None:
            clauses.append("fund_id = :fund_id")
            params["fund_id"] = fund_id
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        return self.many(
            f"SELECT * FROM broker_executions{where} ORDER BY order_id, fill_sequence",
            params,
        )

    def orders(self, fund_id: str, status: str | None = None) -> list[dict[str, Any]]:
        clause = "fund_id = :fund_id"
        params: dict[str, Any] = {"fund_id": fund_id}
        if status is not None:
            clause += " AND status = :status"
            params["status"] = status
        return self.many(
            f"SELECT * FROM orders WHERE {clause} ORDER BY created_at, order_id", params
        )
