"""Financial instrument identity and optional structural metadata."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from hermes_capital.domain.common.exceptions import InvariantViolation
from hermes_capital.domain.common.identifiers import InstrumentId
from hermes_capital.domain.common.provenance import Provenance
from hermes_capital.domain.common.time import ensure_aware_utc
from hermes_capital.domain.instruments.classifications import (
    DistributionPolicy,
    ExposureClass,
    HedgingStatus,
    InstrumentStatus,
    InstrumentType,
    ReplicationMethod,
)
from hermes_capital.domain.instruments.eligibility import Eligibility
from hermes_capital.domain.instruments.identifiers import InstrumentIdentifiers


class CryptoAssetKind(StrEnum):
    NATIVE = "NATIVE"
    TOKEN = "TOKEN"
    WRAPPED = "WRAPPED"
    STABLECOIN = "STABLECOIN"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True, slots=True)
class CryptoAssetMetadata:
    """Identity metadata for a cryptoasset; no wallet or custody capability."""

    symbol: str
    network: str | None = None
    contract_address: str | None = None
    kind: CryptoAssetKind = CryptoAssetKind.UNKNOWN
    technical_decimals: int | None = None

    def __post_init__(self) -> None:
        if not self.symbol.strip():
            raise InvariantViolation("Cryptoasset symbol is required")
        kind = self.kind if isinstance(self.kind, CryptoAssetKind) else CryptoAssetKind(self.kind)
        if self.technical_decimals is not None and not 0 <= self.technical_decimals <= 36:
            raise InvariantViolation("Crypto technical decimals must be between 0 and 36")
        if (
            kind in {CryptoAssetKind.TOKEN, CryptoAssetKind.WRAPPED, CryptoAssetKind.STABLECOIN}
            and not self.network
        ):
            raise InvariantViolation("Token-like cryptoassets require a network")
        object.__setattr__(self, "kind", kind)
        object.__setattr__(self, "symbol", self.symbol.strip().upper())
        if self.network is not None:
            object.__setattr__(self, "network", self.network.strip())
        if self.contract_address is not None:
            object.__setattr__(self, "contract_address", self.contract_address.strip())

    def to_dict(self) -> dict[str, object]:
        return {
            "symbol": self.symbol,
            "network": self.network,
            "contract_address": self.contract_address,
            "kind": self.kind.value,
            "technical_decimals": self.technical_decimals,
        }


@dataclass(frozen=True, slots=True)
class InverseProductMetadata:
    """Description of a path-dependent inverse or leveraged product."""

    target_exposure: ExposureClass
    direction: int
    reset_frequency: str
    path_dependent: bool
    objective: str

    def __post_init__(self) -> None:
        if self.direction not in {-1, 1}:
            raise InvariantViolation("Inverse-product direction must be -1 or 1")
        if not self.reset_frequency.strip() or not self.objective.strip():
            raise InvariantViolation("Inverse-product reset frequency and objective are required")

    def to_dict(self) -> dict[str, object]:
        return {
            "target_exposure": self.target_exposure.value,
            "direction": self.direction,
            "reset_frequency": self.reset_frequency,
            "path_dependent": self.path_dependent,
            "objective": self.objective,
        }


@dataclass(frozen=True, slots=True)
class FinancialInstrument:
    """Stable identity shared by one or more venue-specific listings."""

    instrument_id: InstrumentId
    name: str
    instrument_type: InstrumentType
    identifiers: InstrumentIdentifiers = InstrumentIdentifiers()
    short_name: str | None = None
    issuer: str | None = None
    sector: str | None = None
    industry: str | None = None
    issuer_country: str | None = None
    domicile_country: str | None = None
    reference_currency: str | None = None
    exposure_classes: frozenset[ExposureClass] = frozenset({ExposureClass.UNKNOWN})
    distribution_policy: DistributionPolicy = DistributionPolicy.UNKNOWN
    replication_method: ReplicationMethod = ReplicationMethod.UNKNOWN
    currency_hedging: HedgingStatus = HedgingStatus.UNKNOWN
    status: InstrumentStatus = InstrumentStatus.UNKNOWN
    created_at: datetime | None = None
    metadata_provenance: tuple[Provenance, ...] = ()
    eligibility: tuple[Eligibility, ...] = ()
    crypto: CryptoAssetMetadata | None = None
    inverse_product: InverseProductMetadata | None = None

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise InvariantViolation("Instrument name is required")
        if not self.exposure_classes:
            raise InvariantViolation("Instrument exposure classes cannot be empty")
        if self.instrument_type is InstrumentType.CRYPTO_ASSET and self.crypto is None:
            raise InvariantViolation("Crypto instruments require crypto metadata")
        if self.instrument_type is not InstrumentType.CRYPTO_ASSET and self.crypto is not None:
            raise InvariantViolation("Crypto metadata is only valid for crypto instruments")
        if self.inverse_product is not None and self.instrument_type is InstrumentType.CRYPTO_ASSET:
            raise InvariantViolation("Inverse-product metadata is not valid for crypto instruments")
        if self.created_at is not None:
            object.__setattr__(self, "created_at", ensure_aware_utc(self.created_at))
        if self.reference_currency is not None:
            currency = self.reference_currency.strip().upper()
            if len(currency) != 3 or not currency.isascii() or not currency.isalpha():
                raise InvariantViolation("reference_currency must be a three-letter code")
            object.__setattr__(self, "reference_currency", currency)
        object.__setattr__(self, "name", self.name.strip())
        if self.short_name is not None:
            object.__setattr__(self, "short_name", self.short_name.strip())
        if self.issuer is not None:
            object.__setattr__(self, "issuer", self.issuer.strip())
        if self.metadata_provenance:
            object.__setattr__(self, "metadata_provenance", tuple(self.metadata_provenance))
        object.__setattr__(self, "exposure_classes", frozenset(self.exposure_classes))
        object.__setattr__(self, "eligibility", tuple(self.eligibility))

    @property
    def is_historical(self) -> bool:
        return self.status in {
            InstrumentStatus.SUSPENDED,
            InstrumentStatus.DELISTED,
            InstrumentStatus.MATURED,
        }

    def with_status(self, status: InstrumentStatus) -> FinancialInstrument:
        return FinancialInstrument(
            instrument_id=self.instrument_id,
            name=self.name,
            instrument_type=self.instrument_type,
            identifiers=self.identifiers,
            short_name=self.short_name,
            issuer=self.issuer,
            sector=self.sector,
            industry=self.industry,
            issuer_country=self.issuer_country,
            domicile_country=self.domicile_country,
            reference_currency=self.reference_currency,
            exposure_classes=self.exposure_classes,
            distribution_policy=self.distribution_policy,
            replication_method=self.replication_method,
            currency_hedging=self.currency_hedging,
            status=status,
            created_at=self.created_at,
            metadata_provenance=self.metadata_provenance,
            eligibility=self.eligibility,
            crypto=self.crypto,
            inverse_product=self.inverse_product,
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "instrument_id": str(self.instrument_id),
            "name": self.name,
            "short_name": self.short_name,
            "instrument_type": self.instrument_type.value,
            "identifiers": self.identifiers.to_dict(),
            "issuer": self.issuer,
            "sector": self.sector,
            "industry": self.industry,
            "issuer_country": self.issuer_country,
            "domicile_country": self.domicile_country,
            "reference_currency": self.reference_currency,
            "exposure_classes": sorted(item.value for item in self.exposure_classes),
            "distribution_policy": self.distribution_policy.value,
            "replication_method": self.replication_method.value,
            "currency_hedging": self.currency_hedging.value,
            "status": self.status.value,
            "created_at": None if self.created_at is None else self.created_at.isoformat(),
            "metadata_provenance": [item.to_dict() for item in self.metadata_provenance],
            "eligibility": list(self.eligibility),
            "crypto": None if self.crypto is None else self.crypto.to_dict(),
            "inverse_product": None
            if self.inverse_product is None
            else self.inverse_product.to_dict(),
        }
