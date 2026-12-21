"""Configurable cost assumptions, without an execution engine."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from hermes_capital.domain.common.exceptions import InvariantViolation
from hermes_capital.domain.common.percentages import Rate
from hermes_capital.domain.common.precision import ensure_decimal


@dataclass(frozen=True, slots=True)
class CostPolicy:
    """Simulation assumptions for future commissions and slippage."""

    policy_id: str
    version: int
    stocks_rate: Rate
    etfs_rate: Rate
    crypto_rate: Rate
    forex_rate: Rate
    stocks_slippage: Rate
    etfs_slippage: Rate
    crypto_slippage: Rate
    fixed_commission: Decimal = Decimal("0")
    minimum_commission: Decimal = Decimal("0")
    maximum_commission: Decimal | None = None
    currency: str = "EUR"

    def __post_init__(self) -> None:
        if self.version < 1:
            raise InvariantViolation("Cost policy version must be positive")
        for field_name in ("fixed_commission", "minimum_commission", "maximum_commission"):
            value = getattr(self, field_name)
            if value is not None:
                validated = ensure_decimal(value, field_name=field_name)
                if validated < 0:
                    raise InvariantViolation(f"{field_name} cannot be negative")
                object.__setattr__(self, field_name, validated)
        if (
            self.maximum_commission is not None
            and self.maximum_commission < self.minimum_commission
        ):
            raise InvariantViolation("maximum_commission cannot be below minimum_commission")
        currency = self.currency.strip().upper()
        if len(currency) != 3 or not currency.isascii() or not currency.isalpha():
            raise InvariantViolation("Cost policy currency must be a three-letter code")
        object.__setattr__(self, "currency", currency)

    @classmethod
    def defaults(cls, policy_id: str, version: int = 1) -> CostPolicy:
        return cls(
            policy_id=policy_id,
            version=version,
            stocks_rate=Rate.from_ratio("0.0010"),
            etfs_rate=Rate.from_ratio("0.0010"),
            crypto_rate=Rate.from_ratio("0.0020"),
            forex_rate=Rate.from_ratio("0.0015"),
            stocks_slippage=Rate.from_ratio("0.0005"),
            etfs_slippage=Rate.from_ratio("0.0005"),
            crypto_slippage=Rate.from_ratio("0.0010"),
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "policy_id": self.policy_id,
            "version": self.version,
            "stocks_rate": self.stocks_rate.to_dict(),
            "etfs_rate": self.etfs_rate.to_dict(),
            "crypto_rate": self.crypto_rate.to_dict(),
            "forex_rate": self.forex_rate.to_dict(),
            "stocks_slippage": self.stocks_slippage.to_dict(),
            "etfs_slippage": self.etfs_slippage.to_dict(),
            "crypto_slippage": self.crypto_slippage.to_dict(),
            "fixed_commission": str(self.fixed_commission),
            "minimum_commission": str(self.minimum_commission),
            "maximum_commission": (
                None if self.maximum_commission is None else str(self.maximum_commission)
            ),
            "currency": self.currency,
        }
