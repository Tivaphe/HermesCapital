"""Immutable, owner-controlled investment mandates."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from hermes_capital.domain.common.exceptions import InvariantViolation
from hermes_capital.domain.common.identifiers import MandateId, PolicyId
from hermes_capital.domain.common.time import ensure_aware_utc
from hermes_capital.domain.instruments.classifications import InstrumentType


class InvestmentStyle(StrEnum):
    OPPORTUNISTIC_LONG_TERM = "OPPORTUNISTIC_LONG_TERM"
    LONG_TERM = "LONG_TERM"
    VALUE = "VALUE"
    GROWTH = "GROWTH"
    QUALITY = "QUALITY"
    INCOME = "INCOME"
    BALANCED = "BALANCED"
    OPPORTUNISTIC = "OPPORTUNISTIC"
    CUSTOM = "CUSTOM"


@dataclass(frozen=True, slots=True)
class AbsoluteRestrictions:
    """V1 restrictions that no strategy or profile can override."""

    paper_only: bool = True
    margin: bool = False
    direct_short_selling: bool = False
    direct_leverage: bool = False
    futures: bool = False
    options: bool = False
    external_deposits: bool = False
    external_withdrawals: bool = False

    def __post_init__(self) -> None:
        if not self.paper_only:
            raise InvariantViolation("Hermes Capital V1 is paper-only")
        for name in (
            "margin",
            "direct_short_selling",
            "direct_leverage",
            "futures",
            "options",
            "external_deposits",
            "external_withdrawals",
        ):
            if getattr(self, name):
                raise InvariantViolation(f"Absolute restriction cannot be enabled in V1: {name}")

    def to_dict(self) -> dict[str, bool]:
        return {
            "paper_only": self.paper_only,
            "margin": self.margin,
            "direct_short_selling": self.direct_short_selling,
            "direct_leverage": self.direct_leverage,
            "futures": self.futures,
            "options": self.options,
            "external_deposits": self.external_deposits,
            "external_withdrawals": self.external_withdrawals,
        }


@dataclass(frozen=True, slots=True)
class StrategicPermissions:
    """Capabilities the future manager may exercise within the mandate."""

    asset_selection: bool = True
    allocation: bool = True
    research: bool = True
    learning: bool = True
    strategy_revision: bool = True
    working_memory_management: bool = True
    modify_source_code: bool = False
    modify_accounting: bool = False
    modify_tax_rules: bool = False
    modify_risk_limits: bool = False
    modify_own_permissions: bool = False
    access_private_benchmarks: bool = False

    def __post_init__(self) -> None:
        for name in (
            "modify_source_code",
            "modify_accounting",
            "modify_tax_rules",
            "modify_risk_limits",
            "modify_own_permissions",
            "access_private_benchmarks",
        ):
            if getattr(self, name):
                raise InvariantViolation(f"Manager permission cannot be enabled: {name}")

    def to_dict(self) -> dict[str, bool]:
        return {
            field: getattr(self, field)
            for field in (
                "asset_selection",
                "allocation",
                "research",
                "learning",
                "strategy_revision",
                "working_memory_management",
                "modify_source_code",
                "modify_accounting",
                "modify_tax_rules",
                "modify_risk_limits",
                "modify_own_permissions",
                "access_private_benchmarks",
            )
        }


@dataclass(frozen=True, slots=True)
class InvestmentUniverse:
    """Allowed instrument categories, not a final purchase authorization."""

    instrument_types: frozenset[InstrumentType]
    allow_crypto: bool = True
    allow_fractional: bool = True
    allow_hedging: bool = True
    allow_cash: bool = True

    @classmethod
    def default(cls) -> InvestmentUniverse:
        return cls(
            instrument_types=frozenset(
                {
                    InstrumentType.EQUITY,
                    InstrumentType.ETF,
                    InstrumentType.CRYPTO_ASSET,
                    InstrumentType.REIT,
                    InstrumentType.ETC,
                    InstrumentType.ETN,
                    InstrumentType.OTHER_LISTED_PRODUCT,
                }
            )
        )

    def allows(self, instrument_type: InstrumentType) -> bool:
        if instrument_type is InstrumentType.CRYPTO_ASSET and not self.allow_crypto:
            return False
        return instrument_type in self.instrument_types

    def to_dict(self) -> dict[str, object]:
        return {
            "instrument_types": sorted(item.value for item in self.instrument_types),
            "allow_crypto": self.allow_crypto,
            "allow_fractional": self.allow_fractional,
            "allow_hedging": self.allow_hedging,
            "allow_cash": self.allow_cash,
        }


@dataclass(frozen=True, slots=True)
class InvestmentMandate:
    """Immutable owner mandate; new versions never mutate previous versions."""

    mandate_id: MandateId
    version: int
    effective_from: datetime
    owner_authority: str
    objective: str
    philosophy: InvestmentStyle = InvestmentStyle.OPPORTUNISTIC_LONG_TERM
    horizon: str = "long_term"
    universe: InvestmentUniverse = field(default_factory=InvestmentUniverse.default)
    risk_policy_id: PolicyId | None = None
    sustainability_policy_id: PolicyId | None = None
    cost_policy_id: PolicyId | None = None
    constraints: tuple[str, ...] = ()
    permissions: StrategicPermissions = field(default_factory=StrategicPermissions)
    restrictions: AbsoluteRestrictions = field(default_factory=AbsoluteRestrictions)
    previous_mandate_id: MandateId | None = None
    change_reason: str | None = None

    def __post_init__(self) -> None:
        if self.version < 1:
            raise InvariantViolation("Mandate version must be positive")
        if (
            not self.owner_authority.strip()
            or not self.objective.strip()
            or not self.horizon.strip()
        ):
            raise InvariantViolation("Mandate owner, objective and horizon are required")
        effective = ensure_aware_utc(self.effective_from)
        if any(not constraint.strip() for constraint in self.constraints):
            raise InvariantViolation("Mandate constraints cannot be empty")
        if self.version == 1 and self.previous_mandate_id is not None:
            raise InvariantViolation("Mandate version 1 cannot reference a previous version")
        if self.version > 1 and self.previous_mandate_id is None:
            raise InvariantViolation("Later mandate versions require a previous_mandate_id")
        object.__setattr__(self, "effective_from", effective)
        object.__setattr__(self, "owner_authority", self.owner_authority.strip())
        object.__setattr__(self, "objective", self.objective.strip())
        object.__setattr__(self, "horizon", self.horizon.strip())
        object.__setattr__(self, "constraints", tuple(item.strip() for item in self.constraints))

    def to_dict(self) -> dict[str, object]:
        return {
            "mandate_id": str(self.mandate_id),
            "version": self.version,
            "effective_from": self.effective_from.isoformat().replace("+00:00", "Z"),
            "owner_authority": self.owner_authority,
            "objective": self.objective,
            "philosophy": self.philosophy.value,
            "horizon": self.horizon,
            "universe": self.universe.to_dict(),
            "risk_policy_id": None if self.risk_policy_id is None else str(self.risk_policy_id),
            "sustainability_policy_id": (
                None
                if self.sustainability_policy_id is None
                else str(self.sustainability_policy_id)
            ),
            "cost_policy_id": None if self.cost_policy_id is None else str(self.cost_policy_id),
            "constraints": list(self.constraints),
            "permissions": self.permissions.to_dict(),
            "restrictions": self.restrictions.to_dict(),
            "previous_mandate_id": (
                None if self.previous_mandate_id is None else str(self.previous_mandate_id)
            ),
            "change_reason": self.change_reason,
        }
