"""Strict PAPER order request schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field, StrictStr

from hermes_capital.api.schemas.common import MoneyInput, QuantityInput, StrictApiModel


class OrderRequest(StrictApiModel):
    """Client order intent; execution and accounting fields are intentionally absent."""

    account_id: StrictStr = Field(min_length=1, max_length=140)
    instrument_id: StrictStr = Field(min_length=1, max_length=140)
    listing_id: StrictStr = Field(min_length=1, max_length=140)
    side: Literal["BUY", "SELL"]
    order_type: Literal["MARKET", "LIMIT"]
    quantity: QuantityInput
    limit_price: MoneyInput | None = None
    reservation_price: MoneyInput | None = None
    time_in_force: Literal["DAY", "GTC", "GTD"] = "DAY"
    expires_at: datetime | None = None
    decision_reference: StrictStr = Field(default="api-synthetic-decision", max_length=200)
    session_id: StrictStr | None = Field(default=None, max_length=140)
    mandate_version: StrictStr = Field(default="synthetic-mandate-v1", max_length=120)
    purpose: StrictStr = Field(default="synthetic-paper-trading", max_length=200)


class OrderPreviewRequest(OrderRequest):
    """Non-mutating preview request sharing the exact order grammar."""

    pass


class CancellationRequest(StrictApiModel):
    """Optional safe cancellation reason."""

    reason: StrictStr = Field(default="api-requested synthetic cancellation", max_length=200)
