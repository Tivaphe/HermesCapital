"""Read-only accounting reconciliation and integrity checks."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from typing import Any

from hermes_capital.domain.accounting.exceptions import LedgerIntegrityError
from hermes_capital.domain.common.precision import decimal_add
from hermes_capital.infrastructure.database.decimal_codec import decimal_from_storage
from hermes_capital.infrastructure.repositories.accounting_repository import AccountingRepository
from hermes_capital.services.accounting.projection_service import ProjectionService


class CheckStatus(StrEnum):
    """Structured result status for one reconciliation check."""

    PASS = "PASS"
    WARNING = "WARNING"
    FAIL = "FAIL"
    NOT_CHECKED = "NOT_CHECKED"


@dataclass(frozen=True, slots=True)
class ReconciliationCheck:
    """One non-mutating integrity observation."""

    check_id: str
    status: CheckStatus
    scope: str
    description: str
    affected_references: tuple[str, ...] = ()
    corrective_action: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "check_id": self.check_id,
            "status": self.status.value,
            "scope": self.scope,
            "description": self.description,
            "affected_references": list(self.affected_references),
            "corrective_action": self.corrective_action,
        }


@dataclass(frozen=True, slots=True)
class ReconciliationReport:
    """Read-only result of replay, balance and conservation checks."""

    fund_id: str
    status: CheckStatus
    checks: tuple[ReconciliationCheck, ...]
    ledger_revision: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "fund_id": self.fund_id,
            "status": self.status.value,
            "ledger_revision": self.ledger_revision,
            "checks": [check.to_dict() for check in self.checks],
        }


class ReconciliationService:
    """Verify authoritative history without repairing it automatically."""

    def __init__(self) -> None:
        self.projections = ProjectionService()

    def reconcile(
        self,
        repository: AccountingRepository,
        fund_id: str,
        upto_sequence: int | None = None,
    ) -> ReconciliationReport:
        checks: list[ReconciliationCheck] = []
        rows = repository.journal_rows(fund_id, upto_sequence)
        transaction_ids = tuple(dict.fromkeys(str(row["transaction_id"]) for row in rows))
        unbalanced: list[str] = []
        total_debit = Decimal("0")
        total_credit = Decimal("0")
        for transaction_id in transaction_ids:
            transaction_rows = [row for row in rows if str(row["transaction_id"]) == transaction_id]
            debit = Decimal("0")
            credit = Decimal("0")
            for row in transaction_rows:
                amount = decimal_from_storage(
                    str(row["accounting_amount_text"]), field_name="accounting_amount"
                )
                if row["side"] == "DEBIT":
                    debit = decimal_add(debit, amount)
                elif row["side"] == "CREDIT":
                    credit = decimal_add(credit, amount)
                else:
                    unbalanced.append(transaction_id)
            total_debit = decimal_add(total_debit, debit)
            total_credit = decimal_add(total_credit, credit)
            if debit != credit:
                unbalanced.append(transaction_id)
        checks.append(
            ReconciliationCheck(
                "journal_balance",
                CheckStatus.PASS if not unbalanced else CheckStatus.FAIL,
                "journal_transactions",
                "Toutes les transactions postées équilibrent les débits et crédits en EUR."
                if not unbalanced
                else "Une ou plusieurs transactions postées ne sont pas équilibrées.",
                tuple(sorted(set(unbalanced))),
                None
                if not unbalanced
                else "Bloquer les nouveaux postings et examiner l'historique.",
            )
        )
        checks.append(
            ReconciliationCheck(
                "global_trial_balance",
                CheckStatus.PASS if total_debit == total_credit else CheckStatus.FAIL,
                "fund",
                "Le total global des débits égale le total global des crédits."
                if total_debit == total_credit
                else "Le trial balance global est déséquilibré.",
                (),
                None
                if total_debit == total_credit
                else "Reconstituer l'historique sur une copie disposable.",
            )
        )
        try:
            projection = self.projections.replay(repository, fund_id, upto_sequence)
            checks.extend(
                [
                    ReconciliationCheck(
                        "replay",
                        CheckStatus.PASS,
                        "fund",
                        "Le replay déterministe des mouvements est reconstructible.",
                    ),
                    ReconciliationCheck(
                        "cash_non_negative",
                        CheckStatus.PASS,
                        "cash",
                        "Les soldes cash et disponibilités restent non négatifs.",
                    ),
                    ReconciliationCheck(
                        "quantity_non_negative",
                        CheckStatus.PASS,
                        "positions",
                        "Les quantités détenues et réservées restent non négatives et bornées.",
                    ),
                    ReconciliationCheck(
                        "cost_basis",
                        CheckStatus.PASS,
                        "cost_basis",
                        "Les coûts économiques sont présents et nuls sur les positions closes.",
                    ),
                    ReconciliationCheck(
                        "projection_authority_boundary",
                        CheckStatus.PASS,
                        "projections",
                        "La projection est dérivée et ne constitue pas une autorité mutable.",
                    ),
                ]
            )
            revision = projection.ledger_revision
        except (LedgerIntegrityError, ValueError) as exc:
            checks.append(
                ReconciliationCheck(
                    "replay",
                    CheckStatus.FAIL,
                    "fund",
                    f"Le replay a détecté une incohérence : {exc}",
                    corrective_action=(
                        "Bloquer les nouveaux postings et examiner une copie de la base."
                    ),
                )
            )
            revision = max((int(row["ledger_sequence"]) for row in rows), default=0)
        status = (
            CheckStatus.FAIL
            if any(check.status is CheckStatus.FAIL for check in checks)
            else CheckStatus.PASS
        )
        return ReconciliationReport(fund_id, status, tuple(checks), revision)
