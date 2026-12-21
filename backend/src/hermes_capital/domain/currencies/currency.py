"""Recognized ISO-like settlement currencies."""

from __future__ import annotations

from dataclasses import dataclass

from hermes_capital.domain.common.exceptions import InvariantViolation


@dataclass(frozen=True, slots=True)
class Currency:
    """A registered settlement currency, not a cryptoasset."""

    code: str
    name: str
    settlement_decimals: int

    def __post_init__(self) -> None:
        code = self.code.strip().upper()
        if len(code) != 3 or not code.isascii() or not code.isalpha():
            raise InvariantViolation("Currency code must contain three ASCII letters")
        if not self.name.strip():
            raise InvariantViolation("Currency name is required")
        if not 0 <= self.settlement_decimals <= 18:
            raise InvariantViolation("Settlement decimals must be between 0 and 18")
        object.__setattr__(self, "code", code)
        object.__setattr__(self, "name", self.name.strip())

    def to_dict(self) -> dict[str, object]:
        return {
            "code": self.code,
            "name": self.name,
            "settlement_decimals": self.settlement_decimals,
        }
