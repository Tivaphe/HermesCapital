"""Deterministic temporal selection of synthetic prices and FX."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from hermes_capital.domain.common.provenance import DataQuality
from hermes_capital.domain.instruments.classifications import AdjustmentLevel, PriceType
from hermes_capital.domain.instruments.price import Price
from hermes_capital.domain.valuation.enums import DataCategory, SelectionStatus, ValuationIssueCode
from hermes_capital.domain.valuation.fx import FxObservation
from hermes_capital.domain.valuation.policy import PriceSelectionRule, ValuationPolicy
from hermes_capital.domain.valuation.query import ValuationQuery
from hermes_capital.domain.valuation.result import PriceSelection
from hermes_capital.domain.valuation.types import ValuationIssue


@dataclass(frozen=True, slots=True)
class FxSelection:
    """Selected direct or mathematically inverse FX observation."""

    status: SelectionStatus
    observation: FxObservation | None
    issue: ValuationIssue | None = None
    inverted: bool = False

    @property
    def reference(self) -> str | None:
        return None if self.observation is None else self.observation.reference

    def convert_to(self, amount: Decimal, currency: str, target_currency: str) -> Decimal | None:
        normalized = currency.strip().upper()
        if normalized == target_currency.strip().upper():
            return amount
        if self.observation is None:
            return None
        if self.inverted:
            return self.observation.inverse().convert_amount(amount, normalized)
        return self.observation.convert_amount(amount, normalized)

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status.value,
            "observation": None if self.observation is None else self.observation.to_dict(),
            "issue": None if self.issue is None else self.issue.to_dict(),
            "inverted": self.inverted,
        }


def select_price(
    listing_id: str | None,
    category: DataCategory,
    prices: tuple[Price, ...],
    query: ValuationQuery,
    policy: ValuationPolicy,
) -> PriceSelection:
    """Select the latest admissible observation for the first configured rule."""

    all_prices = list(prices)
    relevant = [
        item for item in all_prices if listing_id is None or str(item.listing_id) == listing_id
    ]
    if not relevant:
        code = (
            ValuationIssueCode.LISTING_MISMATCH
            if listing_id is None and all_prices
            else ValuationIssueCode.PRICE_MISSING
        )
        message = (
            "Aucune observation ne correspond au listing de la position."
            if code is ValuationIssueCode.LISTING_MISMATCH
            else "Aucune observation de prix admissible n'est fournie."
        )
        return PriceSelection(
            SelectionStatus.MISSING,
            None,
            None,
            ValuationIssue(code, category, message, listing_id),
        )
    listing_ids = {str(item.listing_id) for item in relevant}
    if listing_id is None and len(listing_ids) > 1:
        return PriceSelection(
            SelectionStatus.REJECTED,
            None,
            None,
            ValuationIssue(
                ValuationIssueCode.LISTING_MISMATCH,
                category,
                "Plusieurs listings sont possibles pour une position sans listing explicite.",
            ),
        )
    rules = {
        PriceSelectionRule.CLOSE: PriceType.CLOSE,
        PriceSelectionRule.LAST: PriceType.LAST,
        PriceSelectionRule.MID: PriceType.MID,
        PriceSelectionRule.BID: PriceType.BID,
        PriceSelectionRule.REFERENCE: PriceType.REFERENCE,
    }
    future = [item for item in relevant if item.market_event_at > query.valuation_as_of]
    if future and len(future) == len(relevant):
        return PriceSelection(
            SelectionStatus.REJECTED,
            None,
            None,
            ValuationIssue(
                ValuationIssueCode.PRICE_FUTURE,
                category,
                "Toutes les observations de prix sont postérieures à la date de valorisation.",
                listing_id,
            ),
        )
    temporal = [item for item in relevant if item.market_event_at <= query.valuation_as_of]
    available: list[Price] = []
    unknown_availability = False
    for item in temporal:
        admissible = item.is_admissible_at(query.knowledge_cutoff)
        if admissible is True:
            available.append(item)
        elif admissible is None:
            unknown_availability = True
    if not available:
        code = (
            ValuationIssueCode.PRICE_NOT_ADMISSIBLE
            if unknown_availability
            else ValuationIssueCode.PRICE_FUTURE
        )
        return PriceSelection(
            SelectionStatus.REJECTED,
            None,
            None,
            ValuationIssue(
                code,
                category,
                "Le prix n'est pas démontré disponible à la cutoff de connaissance.",
                listing_id,
            ),
        )
    for rule in policy.price_priority:
        candidates = [item for item in available if item.price_type is rules[rule]]
        if not candidates:
            continue
        selected = max(
            candidates,
            key=lambda item: (
                item.market_event_at,
                item.market_data_available_at or datetime.min.replace(tzinfo=UTC),
                item.provenance.reference or "",
                item.provenance.source,
            ),
        )
        if selected.adjustment is AdjustmentLevel.UNKNOWN:
            invalid_issue = ValuationIssue(
                ValuationIssueCode.PRICE_INVALID,
                category,
                "Le niveau d'ajustement du prix est inconnu et n'est pas admissible.",
                selected.provenance.reference,
            )
            return PriceSelection(SelectionStatus.REJECTED, rule, None, invalid_issue)
        freshness = policy.freshness_for(category)
        age = query.valuation_as_of - selected.market_event_at
        stale = (
            freshness.max_age_seconds is not None
            and age.total_seconds() > freshness.max_age_seconds
        )
        if selected.provenance.quality in {DataQuality.STALE, DataQuality.INVALID}:
            stale = True
        issue = None
        status = SelectionStatus.SELECTED
        if stale:
            status = SelectionStatus.STALE
            issue = ValuationIssue(
                ValuationIssueCode.PRICE_STALE,
                category,
                "Le prix sélectionné dépasse la fraîcheur configurée ou est marqué stale.",
                selected.provenance.reference,
                affects_nav=(
                    policy.require_price_for_nav and policy.stale_handling.value == "REJECT"
                ),
            )
        return PriceSelection(status, rule, selected, issue)
    return PriceSelection(
        SelectionStatus.MISSING,
        None,
        None,
        ValuationIssue(
            ValuationIssueCode.PRICE_MISSING,
            category,
            "Aucun type de prix ne correspond à la politique versionnée.",
            listing_id,
        ),
    )


def select_fx(
    currency: str,
    target_currency: str,
    observations: tuple[FxObservation, ...],
    query: ValuationQuery,
    policy: ValuationPolicy,
) -> FxSelection:
    """Select a direct pair or its explicit inverse; cross rates are unsupported."""

    source = currency.strip().upper()
    target = target_currency.strip().upper()
    if source == target:
        return FxSelection(SelectionStatus.SELECTED, None)
    direct = [
        item
        for item in observations
        if item.base_currency == source and item.quote_currency == target
    ]
    inverse = [
        item
        for item in observations
        if item.base_currency == target and item.quote_currency == source
    ]
    candidates = [(item, False) for item in direct] + [(item, True) for item in inverse]
    if not candidates:
        return FxSelection(
            SelectionStatus.MISSING,
            None,
            ValuationIssue(
                ValuationIssueCode.FX_MISSING,
                DataCategory.FX,
                f"Aucun taux direct ou inverse {source}/{target} n'est fourni.",
                f"{source}/{target}",
            ),
        )
    future = [item for item, _ in candidates if item.observed_at > query.valuation_as_of]
    if future and len(future) == len(candidates):
        return FxSelection(
            SelectionStatus.REJECTED,
            None,
            ValuationIssue(
                ValuationIssueCode.FX_FUTURE,
                DataCategory.FX,
                "Toutes les observations FX sont postérieures à la date de valorisation.",
                f"{source}/{target}",
            ),
        )
    admissible: list[tuple[FxObservation, bool]] = []
    unknown = False
    for item, inverted in candidates:
        if item.observed_at > query.valuation_as_of:
            continue
        available = item.is_admissible_at(query.knowledge_cutoff)
        if available is True:
            admissible.append((item, inverted))
        elif available is None:
            unknown = True
    if not admissible:
        return FxSelection(
            SelectionStatus.REJECTED,
            None,
            ValuationIssue(
                ValuationIssueCode.FX_NOT_ADMISSIBLE,
                DataCategory.FX,
                "Le taux FX n'est pas démontré disponible à la cutoff.",
                f"{source}/{target}",
                details=(("availability_unknown", str(unknown).lower()),),
            ),
        )
    selected, inverted = max(
        admissible,
        key=lambda pair: (
            pair[0].observed_at,
            pair[0].available_at or datetime.min.replace(tzinfo=UTC),
            pair[0].reference or "",
            pair[0].source,
        ),
    )
    age = query.valuation_as_of - selected.observed_at
    freshness = policy.freshness_for(DataCategory.FX)
    stale = (
        freshness.max_age_seconds is not None and age.total_seconds() > freshness.max_age_seconds
    )
    if selected.quality in {DataQuality.STALE, DataQuality.INVALID}:
        stale = True
    issue = None
    status = SelectionStatus.SELECTED
    if stale:
        status = SelectionStatus.STALE
        issue = ValuationIssue(
            ValuationIssueCode.FX_STALE,
            DataCategory.FX,
            "Le taux FX sélectionné dépasse la fraîcheur configurée ou est marqué stale.",
            selected.reference,
            affects_nav=(policy.require_fx_for_nav and policy.stale_handling.value == "REJECT"),
        )
    return FxSelection(status, selected, issue, inverted)
