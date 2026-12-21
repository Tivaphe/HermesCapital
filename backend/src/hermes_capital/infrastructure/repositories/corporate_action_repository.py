"""Persistence adapter for the append-only M07 corporate-action tables."""

# ruff: noqa: E501

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from sqlalchemy import Connection, text


class CorporateActionRepository:
    """Small SQL adapter; it never writes M03 or M04 tables."""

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

    def insert_revision(self, values: Mapping[str, Any]) -> None:
        self.execute(
            """
            INSERT INTO corporate_action_revisions
            (action_id, revision, instrument_id, listing_id, instrument_class, action_type,
             status, support_level, announcement_at, ex_date, record_date, payment_date,
             effective_at, known_at, system_available_at, processed_at, recorded_at,
             income_kind, gross_amount_text, gross_currency, withholding_mode,
             withholding_amount_text, withholding_currency, withholding_rate_text,
             fraction_policy, cash_in_lieu_price_text, cash_in_lieu_currency,
             ratio_numerator_text, ratio_denominator_text, new_instrument_id, new_listing_id,
             source, source_reference, provenance_observed_at, provenance_published_at,
             provider_revision, payload_hash, payload_json)
            VALUES
            (:action_id, :revision, :instrument_id, :listing_id, :instrument_class, :action_type,
             :status, :support_level, :announcement_at, :ex_date, :record_date, :payment_date,
             :effective_at, :known_at, :system_available_at, :processed_at, :recorded_at,
             :income_kind, :gross_amount_text, :gross_currency, :withholding_mode,
             :withholding_amount_text, :withholding_currency, :withholding_rate_text,
             :fraction_policy, :cash_in_lieu_price_text, :cash_in_lieu_currency,
             :ratio_numerator_text, :ratio_denominator_text, :new_instrument_id, :new_listing_id,
             :source, :source_reference, :provenance_observed_at, :provenance_published_at,
             :provider_revision, :payload_hash, :payload_json)
            """,
            values,
        )

    def revision(self, action_id: str, revision: int) -> dict[str, Any] | None:
        return self.one(
            """
            SELECT * FROM corporate_action_revisions
            WHERE action_id = :action_id AND revision = :revision
            """,
            {"action_id": action_id, "revision": revision},
        )

    def revisions(self, action_id: str) -> list[dict[str, Any]]:
        return self.many(
            """
            SELECT * FROM corporate_action_revisions
            WHERE action_id = :action_id ORDER BY revision
            """,
            {"action_id": action_id},
        )

    def current(self, action_id: str) -> dict[str, Any] | None:
        return self.one(
            """
            SELECT * FROM corporate_action_revisions
            WHERE action_id = :action_id
            ORDER BY revision DESC LIMIT 1
            """,
            {"action_id": action_id},
        )

    def all_current(self, *, instrument_id: str | None = None) -> list[dict[str, Any]]:
        where = ""
        params: dict[str, Any] = {}
        if instrument_id is not None:
            where = "WHERE r.instrument_id = :instrument_id"
            params["instrument_id"] = instrument_id
        return self.many(
            f"""
            SELECT r.* FROM corporate_action_revisions r
            JOIN (
                SELECT action_id, MAX(revision) AS revision
                FROM corporate_action_revisions GROUP BY action_id
            ) latest ON latest.action_id = r.action_id AND latest.revision = r.revision
            {where}
            ORDER BY r.effective_at, r.action_id
            """,
            params,
        )

    def processing_by_key(
        self,
        fund_id: str,
        account_id: str,
        action_id: str,
        revision: int,
        operation_type: str,
        idempotency_key: str,
    ) -> dict[str, Any] | None:
        return self.one(
            """
            SELECT * FROM corporate_action_processing
            WHERE fund_id = :fund_id AND account_id = :account_id
              AND action_id = :action_id AND revision = :revision
              AND operation_type = :operation_type AND idempotency_key = :idempotency_key
            """,
            {
                "fund_id": fund_id,
                "account_id": account_id,
                "action_id": action_id,
                "revision": revision,
                "operation_type": operation_type,
                "idempotency_key": idempotency_key,
            },
        )

    def processing_for_action(
        self, fund_id: str, account_id: str, action_id: str, revision: int
    ) -> list[dict[str, Any]]:
        return self.many(
            """
            SELECT * FROM corporate_action_processing
            WHERE fund_id = :fund_id AND account_id = :account_id
              AND action_id = :action_id AND revision = :revision
            ORDER BY recorded_at, processing_id
            """,
            {
                "fund_id": fund_id,
                "account_id": account_id,
                "action_id": action_id,
                "revision": revision,
            },
        )

    def processing_history(
        self,
        fund_id: str,
        account_id: str,
        action_id: str,
        operation_type: str,
        before_revision: int,
    ) -> list[dict[str, Any]]:
        return self.many(
            """
            SELECT * FROM corporate_action_processing
            WHERE fund_id = :fund_id AND account_id = :account_id
              AND action_id = :action_id AND operation_type = :operation_type
              AND revision < :before_revision
            ORDER BY revision, recorded_at, processing_id
            """,
            {
                "fund_id": fund_id,
                "account_id": account_id,
                "action_id": action_id,
                "operation_type": operation_type,
                "before_revision": before_revision,
            },
        )

    def insert_processing(self, values: Mapping[str, Any]) -> None:
        self.execute(
            """
            INSERT INTO corporate_action_processing
            (processing_id, action_id, revision, fund_id, account_id, operation_type, status,
             idempotency_key, payload_hash, ledger_transaction_id, result_json, error_code,
             error_message, processed_at, recorded_at)
            VALUES
            (:processing_id, :action_id, :revision, :fund_id, :account_id, :operation_type,
             :status, :idempotency_key, :payload_hash, :ledger_transaction_id, :result_json,
             :error_code, :error_message, :processed_at, :recorded_at)
            """,
            values,
        )

    def entitlement(
        self, fund_id: str, account_id: str, action_id: str, revision: int
    ) -> dict[str, Any] | None:
        return self.one(
            """
            SELECT * FROM corporate_action_entitlements
            WHERE fund_id = :fund_id AND account_id = :account_id
              AND action_id = :action_id AND revision = :revision
            """,
            {
                "fund_id": fund_id,
                "account_id": account_id,
                "action_id": action_id,
                "revision": revision,
            },
        )

    def entitlement_by_id(self, entitlement_id: str) -> dict[str, Any] | None:
        return self.one(
            "SELECT * FROM corporate_action_entitlements WHERE entitlement_id = :id",
            {"id": entitlement_id},
        )

    def entitlements(self, fund_id: str, account_id: str | None = None) -> list[dict[str, Any]]:
        where = "fund_id = :fund_id"
        params: dict[str, Any] = {"fund_id": fund_id}
        if account_id is not None:
            where += " AND account_id = :account_id"
            params["account_id"] = account_id
        return self.many(
            f"SELECT * FROM corporate_action_entitlements WHERE {where} ORDER BY recorded_at, entitlement_id",
            params,
        )

    def insert_entitlement(self, values: Mapping[str, Any]) -> None:
        self.execute(
            """
            INSERT INTO corporate_action_entitlements
            (entitlement_id, action_id, revision, fund_id, account_id, instrument_id, listing_id,
             rights_as_of, holding_quantity_text, gross_amount_text, withholding_amount_text,
             net_amount_text, currency, accounting_gross_text, accounting_withholding_text,
             accounting_net_text, fx_observation_reference, status, accrual_transaction_id,
             recorded_at)
            VALUES
            (:entitlement_id, :action_id, :revision, :fund_id, :account_id, :instrument_id,
             :listing_id, :rights_as_of, :holding_quantity_text, :gross_amount_text,
             :withholding_amount_text, :net_amount_text, :currency, :accounting_gross_text,
             :accounting_withholding_text, :accounting_net_text, :fx_observation_reference,
             :status, :accrual_transaction_id, :recorded_at)
            """,
            values,
        )

    def payments(self, entitlement_id: str) -> list[dict[str, Any]]:
        return self.many(
            """
            SELECT * FROM corporate_action_payments
            WHERE entitlement_id = :entitlement_id ORDER BY recorded_at, payment_id
            """,
            {"entitlement_id": entitlement_id},
        )

    def payment_by_key(self, entitlement_id: str, idempotency_key: str) -> dict[str, Any] | None:
        return self.one(
            """
            SELECT * FROM corporate_action_payments
            WHERE entitlement_id = :entitlement_id AND idempotency_key = :idempotency_key
            """,
            {"entitlement_id": entitlement_id, "idempotency_key": idempotency_key},
        )

    def insert_payment(self, values: Mapping[str, Any]) -> None:
        self.execute(
            """
            INSERT INTO corporate_action_payments
            (payment_id, entitlement_id, action_id, revision, fund_id, account_id,
             settlement_amount_text, accounting_amount_text, currency,
             fx_observation_reference, status, ledger_transaction_id, idempotency_key,
             paid_at, recorded_at)
            VALUES
            (:payment_id, :entitlement_id, :action_id, :revision, :fund_id, :account_id,
             :settlement_amount_text, :accounting_amount_text, :currency,
             :fx_observation_reference, :status, :ledger_transaction_id, :idempotency_key,
             :paid_at, :recorded_at)
            """,
            values,
        )

    def counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for name in (
            "corporate_action_revisions",
            "corporate_action_processing",
            "corporate_action_entitlements",
            "corporate_action_payments",
        ):
            row = self.one(f"SELECT COUNT(*) AS count FROM {name}")
            counts[name] = 0 if row is None else int(row["count"])
        return counts
