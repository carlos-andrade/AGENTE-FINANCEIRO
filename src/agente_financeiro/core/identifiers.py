
"""Modelos de identidade para entidades e representações financeiras.

Este módulo separa:
- Identidade interna do instrumento.
- Listagem do instrumento em um mercado.
- Identificadores externos associados às entidades.

Não implementa persistência nem resolução automática de identidade.
"""

from datetime import date
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationInfo,
    field_validator,
    model_validator,
)

from agente_financeiro.core.enums import AssetClass, Domain, InstrumentType


class IdentifierEntityType(StrEnum):
    """Tipos de entidades que podem receber identificadores externos."""

    INSTRUMENT = "instrument"
    LISTING = "listing"
    ECONOMIC_SERIES = "economic_series"
    CRYPTO_ASSET = "crypto_asset"


class ExternalIdentifierType(StrEnum):
    """Categorias de identificadores emitidos por fontes externas."""

    ISIN = "isin"
    OFFICIAL = "official"
    PROVIDER = "provider"
    TICKER = "ticker"
    SERIES_CODE = "series_code"
    CONTRACT = "contract"
    BLOCKCHAIN_ADDRESS = "blockchain_address"


class InstrumentIdentity(BaseModel):
    """Identidade interna e persistente de um instrumento financeiro."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        validate_assignment=True,
    )

    instrument_id: UUID = Field(default_factory=uuid4)

    domain: Domain
    asset_class: AssetClass
    instrument_type: InstrumentType

    canonical_name: str = Field(min_length=1, max_length=256)
    issuer: str | None = Field(default=None, max_length=256)


class ListingIdentity(BaseModel):
    """Representação negociável de um instrumento em determinado mercado."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        validate_assignment=True,
    )

    listing_id: UUID = Field(default_factory=uuid4)
    instrument_id: UUID

    symbol: str = Field(min_length=1, max_length=64)
    exchange: str | None = Field(default=None, max_length=128)
    mic: str | None = Field(default=None, min_length=4, max_length=4)

    quote_currency: str | None = Field(
        default=None,
        min_length=3,
        max_length=3,
    )

    @field_validator("symbol")
    @classmethod
    def validate_symbol(cls, value: str) -> str:
        """Preserva o símbolo original, removendo espaços externos."""
        normalized = value.strip()

        if not normalized:
            raise ValueError("O símbolo não pode ser vazio.")

        return normalized

    @field_validator("mic")
    @classmethod
    def normalize_mic(cls, value: str | None) -> str | None:
        """Normaliza o formato textual do MIC."""
        if value is None:
            return None

        normalized = value.upper()

        if not normalized.isalnum():
            raise ValueError(
                "MIC deve conter somente caracteres alfanuméricos."
            )

        return normalized

    @field_validator("quote_currency")
    @classmethod
    def normalize_currency(cls, value: str | None) -> str | None:
        """Normaliza o formato textual do código da moeda."""
        if value is None:
            return None

        normalized = value.upper()

        if not normalized.isalpha():
            raise ValueError(
                "A moeda deve utilizar caracteres alfabéticos."
            )

        return normalized

    @model_validator(mode="after")
    def validate_market_context(self) -> "ListingIdentity":
        """Exige ao menos uma referência identificável ao mercado."""
        if self.exchange is None and self.mic is None:
            raise ValueError("A listagem deve informar exchange ou MIC.")

        return self


class ExternalIdentifier(BaseModel):
    """Identificador externo associado a uma entidade específica."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        validate_assignment=True,
    )

    identifier_id: UUID = Field(default_factory=uuid4)

    entity_id: UUID
    entity_type: IdentifierEntityType

    identifier_type: ExternalIdentifierType
    value: str = Field(min_length=1, max_length=256)

    namespace: str = Field(min_length=1, max_length=128)
    scope: str | None = Field(default=None, max_length=256)

    valid_from: date | None = None
    valid_until: date | None = None

    @field_validator("value")
    @classmethod
    def validate_value(
        cls,
        value: str,
        info: ValidationInfo,
    ) -> str:
        """Valida e normaliza o valor conforme o tipo do identificador."""
        normalized = value.strip()

        if not normalized:
            raise ValueError(
                "O valor do identificador não pode ser vazio."
            )

        if info.data.get("identifier_type") == ExternalIdentifierType.ISIN:
            return normalized.upper()

        return normalized

    @field_validator("namespace")
    @classmethod
    def normalize_namespace(cls, value: str) -> str:
        """Normaliza o espaço de nomes da fonte."""
        normalized = value.strip().lower()

        if not normalized:
            raise ValueError("O namespace não pode ser vazio.")

        return normalized

    @field_validator("scope")
    @classmethod
    def normalize_scope(cls, value: str | None) -> str | None:
        """Normaliza o escopo quando informado."""
        if value is None:
            return None

        normalized = value.strip()

        if not normalized:
            raise ValueError(
                "O escopo não pode ser vazio quando informado."
            )

        return normalized

    @model_validator(mode="after")
    def validate_identifier_context(self) -> "ExternalIdentifier":
        """Verifica compatibilidade entre tipo e entidade."""

        if self.identifier_type == ExternalIdentifierType.ISIN:
            if self.entity_type != IdentifierEntityType.INSTRUMENT:
                raise ValueError("ISIN deve identificar um instrumento.")

            if len(self.value) != 12 or not self.value.isalnum():
                raise ValueError(
                    "ISIN deve possuir 12 caracteres alfanuméricos."
                )

        elif self.identifier_type == ExternalIdentifierType.TICKER:
            if self.entity_type != IdentifierEntityType.LISTING:
                raise ValueError("Ticker deve identificar uma listagem.")

            if self.scope is None:
                raise ValueError("Ticker exige um escopo de mercado.")

        elif self.identifier_type == ExternalIdentifierType.SERIES_CODE:
            if self.entity_type != IdentifierEntityType.ECONOMIC_SERIES:
                raise ValueError(
                    "Código de série deve identificar uma série econômica."
                )

        elif (
            self.identifier_type == ExternalIdentifierType.BLOCKCHAIN_ADDRESS
        ):
            if self.entity_type != IdentifierEntityType.CRYPTO_ASSET:
                raise ValueError(
                    "Endereço blockchain deve identificar um ativo cripto."
                )

            if self.scope is None:
                raise ValueError(
                    "Endereço blockchain exige identificação da rede."
                )

        if (
            self.valid_from is not None
            and self.valid_until is not None
            and self.valid_until < self.valid_from
        ):
            raise ValueError(
                "O fim da validade não pode anteceder o início."
            )

        return self
