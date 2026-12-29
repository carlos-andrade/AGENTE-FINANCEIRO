"""Modelos de domínio para dados de mercado B3."""

from datetime import date
from decimal import Decimal
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from agente_financeiro.core.evidence import (
    EvidenceRecord,
    SourceReference,
)


class B3DomainModel(BaseModel):
    """Configuração comum dos modelos B3."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        str_strip_whitespace=True,
    )


class B3MarketQuery(B3DomainModel):
    """Consulta de barras OHLCV por instrumento."""

    symbol: str = Field(
        min_length=3,
        max_length=16,
        pattern=r"^[A-Z0-9]+$",
    )

    @field_validator("symbol", mode="before")
    @classmethod
    def normalize_symbol(cls, value: object) -> object:
        """Normaliza o símbolo antes das restrições do campo."""

        if isinstance(value, str):
            return value.upper()

        return value


class B3OHLCVBar(B3DomainModel):
    """Barra OHLCV diária com precisão decimal."""

    symbol: str = Field(
        min_length=3,
        max_length=16,
        pattern=r"^[A-Z0-9]+$",
    )

    trading_date: date

    open: Decimal = Field(gt=0)
    high: Decimal = Field(gt=0)
    low: Decimal = Field(gt=0)
    close: Decimal = Field(gt=0)

    adjusted_close: Decimal | None = Field(default=None, gt=0)

    volume: Decimal = Field(ge=0)
    trades: int | None = Field(default=None, ge=0, strict=True)

    @field_validator("symbol", mode="before")
    @classmethod
    def normalize_symbol(cls, value: object) -> object:
        """Normaliza o símbolo antes das restrições do campo."""

        if isinstance(value, str):
            return value.upper()

        return value

    @field_validator(
        "open",
        "high",
        "low",
        "close",
        "adjusted_close",
        "volume",
    )
    @classmethod
    def validate_finite_decimal(
        cls,
        value: Decimal | None,
    ) -> Decimal | None:
        """Rejeita valores decimais não finitos."""

        if value is not None and not value.is_finite():
            raise ValueError("O valor decimal deve ser finito.")

        return value

    @model_validator(mode="after")
    def validate_ohlc_consistency(self) -> Self:
        """Valida a relação matemática entre os preços OHLC."""

        if self.high < self.low:
            raise ValueError("high não pode ser inferior a low.")

        if not self.low <= self.open <= self.high:
            raise ValueError("open deve estar entre low e high.")

        if not self.low <= self.close <= self.high:
            raise ValueError("close deve estar entre low e high.")

        return self


class B3ProviderMetadata(B3DomainModel):
    """Identificação da fonte, evidência e natureza dos dados."""

    source: SourceReference
    evidence: EvidenceRecord

    is_synthetic: bool = True
    unit: str = Field(
        default="synthetic_price_units",
        min_length=1,
        max_length=64,
    )

    @model_validator(mode="after")
    def validate_source_evidence_relation(self) -> Self:
        """Garante que a evidência pertença à fonte declarada."""

        if self.source.source_id != self.evidence.source_id:
            raise ValueError("A evidência deve pertencer à fonte declarada.")

        return self