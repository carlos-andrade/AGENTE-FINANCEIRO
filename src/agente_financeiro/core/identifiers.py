
"""Modelos de identidade para entidades e representações financeiras.

Este módulo separa:
- Identidade interna do instrumento.
- Identidade do mercado.
- Listagem do instrumento em determinado mercado.
- Identificadores externos associados às entidades.

Não implementa persistência nem resolução automática de identidade.
"""

from datetime import date
from uuid import UUID, uuid4

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationInfo,
    field_validator,
    model_validator,
)

from agente_financeiro.core.enums import (
    AssetClass,
    Domain,
    ExternalIdentifierType,
    IdentifierEntityType,
    InstrumentType,
)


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


class MarketIdentity(BaseModel):
    """Identidade interna de um mercado ou venue de negociação."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        validate_assignment=True,
    )

    market_id: UUID = Field(default_factory=uuid4)

    name: str = Field(min_length=1, max_length=256)
    mic: str | None = Field(default=None, min_length=4, max_length=4)
    country_code: str | None = Field(default=None, min_length=2, max_length=2)

    @field_validator("mic")
    @classmethod
    def normalize_mic(cls, value: str | None) -> str | None:
        """Normaliza o Market Identifier Code."""
        if value is None:
            return None

        normalized = value.upper()

        if not normalized.isalnum():
            raise ValueError(
                "MIC deve conter somente caracteres alfanuméricos."
            )

        return normalized

    @field_validator("country_code")
    @classmethod
    def normalize_country_code(cls, value: str | None) -> str | None:
        """Normaliza o código do país."""
        if value is None:
            return None

        normalized = value.upper()

        if not normalized.isalpha():
            raise ValueError(
                "O código do país deve conter somente letras."
            )

        return normalized


class ListingIdentity(BaseModel):
    """Representação negociável de um instrumento em determinado mercado."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        validate_assignment=True,
    )

    listing_id: UUID = Field(default_factory=uuid4)
    instrument_id: UUID
    market_id: UUID | None = None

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
        """Exige uma referência ao mercado da listagem."""
        if (
            self.market_id is None
            and self.exchange is None
            and self.mic is None
        ):
            raise ValueError(
                "A listagem deve informar market_id, exchange ou MIC."
            )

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

        identifier_type = info.data.get("identifier_type")

        if identifier_type in {
            ExternalIdentifierType.ISIN,
            ExternalIdentifierType.MIC,
            ExternalIdentifierType.NETWORK_CODE,
        }:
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

            if (
                len(self.value) != 12
                or not self.value.isalnum()
            ):
                raise ValueError(
                    "ISIN deve possuir 12 caracteres alfanuméricos."
                )

        elif self.identifier_type == ExternalIdentifierType.TICKER:
            if self.entity_type != IdentifierEntityType.LISTING:
                raise ValueError("Ticker deve identificar uma listagem.")

            if self.scope is None:
                raise ValueError("Ticker exige um escopo de mercado.")

        elif self.identifier_type == ExternalIdentifierType.MIC:
            if self.entity_type != IdentifierEntityType.MARKET:
                raise ValueError("MIC deve identificar um mercado.")

            if len(self.value) != 4 or not self.value.isalnum():
                raise ValueError(
                    "MIC deve possuir quatro caracteres alfanuméricos."
                )

        elif self.identifier_type == ExternalIdentifierType.SERIES_CODE:
            if self.entity_type != IdentifierEntityType.ECONOMIC_SERIES:
                raise ValueError(
                    "Código de série deve identificar uma série econômica."
                )

        elif self.identifier_type == ExternalIdentifierType.CONTRACT:
            if self.entity_type != IdentifierEntityType.CRYPTO_CONTRACT:
                raise ValueError(
                    "Identificador de contrato deve identificar "
                    "um contrato cripto."
                )

            if self.scope is None:
                raise ValueError(
                    "Contrato cripto exige identificação da rede."
                )

        elif self.identifier_type == ExternalIdentifierType.BLOCKCHAIN_ADDRESS:
            if self.entity_type not in {
                IdentifierEntityType.CRYPTO_CONTRACT,
                IdentifierEntityType.CRYPTO_WALLET,
            }:
                raise ValueError(
                    "Endereço blockchain deve identificar um contrato "
                    "ou uma carteira."
                )

            if self.scope is None:
                raise ValueError(
                    "Endereço blockchain exige identificação da rede."
                )

        elif self.identifier_type == ExternalIdentifierType.NETWORK_CODE:
            if self.entity_type != IdentifierEntityType.CRYPTO_NETWORK:
                raise ValueError(
                    "Código de rede deve identificar uma rede cripto."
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
