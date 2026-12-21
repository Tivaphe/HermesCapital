"""Persistence boundary for immutable M05 valuation evidence."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any

from sqlalchemy import Connection, text

from hermes_capital.domain.common.time import ensure_aware_utc
from hermes_capital.domain.valuation.result import ValuationResult


class ValuationSnapshotRepository:
    """Insert-only repository; it never writes M03 ledger or M04 broker tables."""

    def __init__(self, connection: Connection) -> None:
        self.connection = connection

    def get(self, snapshot_id: str) -> dict[str, Any] | None:
        row = (
            self.connection.execute(
                text("SELECT * FROM valuation_snapshots WHERE snapshot_id = :snapshot_id"),
                {"snapshot_id": snapshot_id},
            )
            .mappings()
            .first()
        )
        if row is None:
            return None
        return self._with_evidence(dict(row))

    def latest(self, fund_id: str) -> dict[str, Any] | None:
        row = (
            self.connection.execute(
                text(
                    "SELECT * FROM valuation_snapshots "
                    "WHERE fund_id = :fund_id ORDER BY valuation_as_of DESC, created_at DESC "
                    "LIMIT 1"
                ),
                {"fund_id": fund_id},
            )
            .mappings()
            .first()
        )
        return None if row is None else self._with_evidence(dict(row))

    def list_for_fund(
        self, fund_id: str, *, limit: int = 50, after_created_at: str | None = None
    ) -> list[dict[str, Any]]:
        statement = (
            "SELECT * FROM valuation_snapshots WHERE fund_id = :fund_id "
            "AND (:after_created_at IS NULL OR created_at < :after_created_at) "
            "ORDER BY created_at DESC, snapshot_id DESC LIMIT :limit"
        )
        rows = self.connection.execute(
            text(statement),
            {"fund_id": fund_id, "after_created_at": after_created_at, "limit": limit},
        ).mappings()
        return [self._with_evidence(dict(row)) for row in rows]

    def _with_evidence(self, payload: dict[str, Any]) -> dict[str, Any]:
        evidence = self.connection.execute(
            text(
                "SELECT * FROM valuation_evidence "
                "WHERE snapshot_id = :snapshot_id ORDER BY evidence_kind, reference"
            ),
            {"snapshot_id": payload["snapshot_id"]},
        ).mappings()
        payload["evidence"] = [dict(item) for item in evidence]
        return payload

    def insert(self, result: ValuationResult, created_at: datetime) -> str:
        """Persist one immutable result or verify an exact idempotent replay."""

        snapshot_id = result.generated_snapshot_id or result.snapshot.snapshot_id
        payload = json.dumps(
            result.to_dict(), ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
        existing = self.get(snapshot_id)
        if existing is not None:
            if existing["result_json"] != payload:
                raise ValueError("An immutable valuation snapshot cannot be overwritten")
            return snapshot_id
        recorded_at = ensure_aware_utc(created_at).isoformat().replace("+00:00", "Z")
        self.connection.execute(
            text(
                """
                INSERT INTO valuation_snapshots
                (snapshot_id, request_id, experiment_id, fund_id, valuation_as_of,
                 knowledge_cutoff, generated_at, accounting_revision, base_currency,
                 policy_id, policy_version, algorithm_version, status, completeness,
                 nav_text, gross_assets_text, result_json, created_at)
                VALUES
                (:snapshot_id, :request_id, :experiment_id, :fund_id, :valuation_as_of,
                 :knowledge_cutoff, :generated_at, :accounting_revision, :base_currency,
                 :policy_id, :policy_version, :algorithm_version, :status, :completeness,
                 :nav_text, :gross_assets_text, :result_json, :created_at)
                """
            ),
            {
                "snapshot_id": snapshot_id,
                "request_id": result.query.request_id,
                "experiment_id": result.query.experiment_id,
                "fund_id": result.query.fund_id,
                "valuation_as_of": self._timestamp(result.query.valuation_as_of),
                "knowledge_cutoff": self._timestamp(result.query.knowledge_cutoff),
                "generated_at": self._timestamp(result.query.generated_at),
                "accounting_revision": result.accounting.accounting_revision,
                "base_currency": result.policy.base_currency,
                "policy_id": result.policy.policy_id,
                "policy_version": result.policy.version,
                "algorithm_version": result.policy.algorithm_version,
                "status": result.status.value,
                "completeness": result.completeness.value,
                "nav_text": None if result.nav is None else str(result.nav.amount),
                "gross_assets_text": (
                    None if result.gross_assets is None else str(result.gross_assets.amount)
                ),
                "result_json": payload,
                "created_at": recorded_at,
            },
        )
        for kind, reference, evidence_payload in self._evidence(result):
            evidence_id = hashlib.sha256(f"{snapshot_id}|{kind}|{reference}".encode()).hexdigest()
            self.connection.execute(
                text(
                    """
                    INSERT INTO valuation_evidence
                    (evidence_id, snapshot_id, evidence_kind, reference, payload_json)
                    VALUES (:evidence_id, :snapshot_id, :evidence_kind, :reference, :payload_json)
                    """
                ),
                {
                    "evidence_id": evidence_id,
                    "snapshot_id": snapshot_id,
                    "evidence_kind": kind,
                    "reference": reference,
                    "payload_json": json.dumps(
                        evidence_payload,
                        ensure_ascii=False,
                        sort_keys=True,
                        separators=(",", ":"),
                    ),
                },
            )
        return snapshot_id

    @staticmethod
    def _timestamp(value: datetime) -> str:
        return ensure_aware_utc(value).isoformat().replace("+00:00", "Z")

    @staticmethod
    def _evidence(result: ValuationResult) -> list[tuple[str, str, dict[str, Any]]]:
        evidence: dict[tuple[str, str], dict[str, Any]] = {}
        for position in result.positions:
            price = position.price_selection.price
            if price is not None and price.provenance.reference is not None:
                evidence[("PRICE", price.provenance.reference)] = price.to_dict()
        for item in result.cash:
            if item.fx_reference is not None:
                evidence[("FX", item.fx_reference)] = {"reference": item.fx_reference}
        for position in result.positions:
            if position.fx_reference is not None:
                evidence[("FX", position.fx_reference)] = {"reference": position.fx_reference}
        return [
            (kind, reference, evidence_payload)
            for (kind, reference), evidence_payload in sorted(evidence.items())
        ]
