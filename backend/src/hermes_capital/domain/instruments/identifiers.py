"""External identifiers with explicit validation."""

from __future__ import annotations

from dataclasses import dataclass

from hermes_capital.domain.common.exceptions import InvariantViolation


def _isin_check_digit(value: str) -> str:
    expanded = "".join(
        str(ord(character) - 55) if character.isalpha() else character for character in value[:11]
    )
    digits = [int(character) for character in expanded]
    total = 0
    for index, digit in enumerate(reversed(digits)):
        factor = 2 if index % 2 == 0 else 1
        product = digit * factor
        total += product // 10 + product % 10
    return str((10 - total % 10) % 10)


@dataclass(frozen=True, slots=True)
class ISIN:
    """ISO 6166-shaped identifier with a Luhn check digit."""

    value: str

    def __post_init__(self) -> None:
        normalized = self.value.strip().upper()
        if len(normalized) != 12 or not normalized.isalnum() or not normalized.isascii():
            raise InvariantViolation("ISIN must contain 12 ASCII alphanumeric characters")
        if not normalized[:2].isalpha() or not normalized[2:].isalnum():
            raise InvariantViolation("ISIN country prefix or body is invalid")
        if not normalized[-1].isdigit() or _isin_check_digit(normalized) != normalized[-1]:
            raise InvariantViolation("ISIN check digit is invalid")
        object.__setattr__(self, "value", normalized)

    def __str__(self) -> str:
        return self.value

    def to_dict(self) -> str:
        return self.value


@dataclass(frozen=True, slots=True)
class InstrumentIdentifiers:
    """Stable external identifiers without using symbols as identity."""

    isin: ISIN | None = None
    provider_symbols: tuple[tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        providers = [provider for provider, _ in self.provider_symbols]
        if any(
            not provider.strip() or not symbol.strip() for provider, symbol in self.provider_symbols
        ):
            raise InvariantViolation("Provider identifiers require non-empty provider and symbol")
        if len(providers) != len(set(providers)):
            raise InvariantViolation("Provider symbols must have unique providers")
        object.__setattr__(
            self,
            "provider_symbols",
            tuple((provider.strip(), symbol.strip()) for provider, symbol in self.provider_symbols),
        )

    def symbol_for(self, provider: str) -> str | None:
        return next((symbol for name, symbol in self.provider_symbols if name == provider), None)

    def to_dict(self) -> dict[str, object]:
        return {
            "isin": None if self.isin is None else self.isin.value,
            "provider_symbols": {provider: symbol for provider, symbol in self.provider_symbols},
        }
