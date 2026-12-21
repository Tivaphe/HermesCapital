"""Strict HTTP schemas preserving financial values as JSON strings."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr, field_validator

from hermes_capital.domain.money import Money


class StrictApiModel(BaseModel):
    """Reject unknown fields at the HTTP boundary."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class MoneyInput(StrictApiModel):
    """Input monetary value; amount must arrive as a JSON string."""

    amount: StrictStr = Field(min_length=1, max_length=80)
    currency: StrictStr = Field(min_length=3, max_length=3)

    @field_validator("currency")
    @classmethod
    def currency_code(cls, value: str) -> str:
        normalized = value.upper()
        if len(normalized) != 3 or not normalized.isascii() or not normalized.isalpha():
            raise ValueError("currency must be an uppercase ISO-like three-letter code")
        return normalized

    @field_validator("amount")
    @classmethod
    def decimal_text(cls, value: str) -> str:
        try:
            parsed = Decimal(value)
        except InvalidOperation as exc:
            raise ValueError("amount must be a finite decimal string") from exc
        if not parsed.is_finite():
            raise ValueError("amount must be finite")
        if len(value) > 80:
            raise ValueError("amount is too long")
        return value

    def to_money(self) -> Money:
        return Money(Decimal(self.amount), self.currency)


class QuantityInput(StrictApiModel):
    """Input quantity; quantity must arrive as a JSON string."""

    value: StrictStr = Field(min_length=1, max_length=80)

    @field_validator("value")
    @classmethod
    def decimal_text(cls, value: str) -> str:
        try:
            parsed = Decimal(value)
        except InvalidOperation as exc:
            raise ValueError("quantity must be a finite decimal string") from exc
        if not parsed.is_finite() or parsed <= 0:
            raise ValueError("quantity must be a positive finite decimal string")
        return value

    def to_decimal(self) -> Decimal:
        return Decimal(self.value)


class PaginationQuery(StrictApiModel):
    """Bounded cursor pagination parameters."""

    page_size: StrictInt = Field(default=50, ge=1, le=200)
    cursor: StrictStr | None = Field(default=None, max_length=120)


class MoneyOutput(StrictApiModel):
    """Output monetary value using a string amount."""

    amount: str
    currency: str


class PageMeta(StrictApiModel):
    """Stable pagination metadata."""

    page_size: int
    next_cursor: str | None = None
    count: int


class ResponseMeta(StrictApiModel):
    """Safe common response metadata."""

    api_version: Literal["v1"] = "v1"
    request_id: str
    generated_at: datetime
    quality: str | None = None
    environment: str
    simulation: bool = True


FinancialString = Annotated[str, Field(min_length=1, max_length=80)]
