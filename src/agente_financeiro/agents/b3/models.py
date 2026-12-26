"""Modelos de domínio para dados de mercado B3."""

from datetime import date
from decimal import Decimal
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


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

    volume: Decimal = Field(ge=0)
    trades: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_ohlc_consistency(self) -> Self:
        """Valida a coerência matemática dos preços."""

        if self.high < self.low:
            raise ValueError("high não pode ser inferior a low.")

        if not self.low <= self.open <= self.high:
            raise ValueError("open deve estar entre low e high.")

        if not self.low <= self.close <= self.high:
            raise ValueError("close deve estar entre low e high.")

        return self
