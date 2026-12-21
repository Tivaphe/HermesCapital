"""Valuation HTTP request schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import Field, StrictStr

from hermes_capital.api.schemas.common import StrictApiModel


class ValuationComputeRequest(StrictApiModel):
    """Historical valuation context; prices and FX cannot be injected by clients."""

    valuation_as_of: datetime
    knowledge_cutoff: datetime
    accounting_revision: int | None = Field(default=None, ge=1)
    valuation_policy: StrictStr = Field(default="valuation-default", max_length=120)
    persist: bool = True
