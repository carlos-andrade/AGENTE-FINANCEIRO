"""Modelos auditáveis para resumos diários de instrumentos B3."""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from agente_financeiro.agents.b3.instruments.contracts import (
    B3InstrumentIdentity,
    B3InstrumentTerms,
)


class B3MetricSource(BaseModel):
    """Rastreabilidade de uma métrica recebida de uma fonte."""

    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)

    metric_name: str = Field(min_length=1, max_length=64)
    source_namespace: str = Field(min_length=1, max_length=64)
    source_name: str = Field(min_length=1, max_length=160)
    unit: str = Field(min_length=1, max_length=64)
    observed_at: datetime
    evidence_id: str | None = Field(default=None, max_length=128)
    provenance_id: str | None = Field(default=None, max_length=128)
    payload_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")

    @field_validator("observed_at")
    @classmethod
    def require_aware_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("observed_at deve possuir fuso horário.")
        return value.astimezone(UTC)


class B3DailyMarketSummary(BaseModel):
    """Resumo diário comum; métricas ausentes permanecem None."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    instrument: B3InstrumentIdentity
    trading_date: date
    opening_price: Decimal | None = Field(default=None, gt=0)
    high_price: Decimal | None = Field(default=None, gt=0)
    low_price: Decimal | None = Field(default=None, gt=0)
    closing_price: Decimal | None = Field(default=None, gt=0)
    previous_close: Decimal | None = Field(default=None, gt=0)
    financial_volume: Decimal | None = Field(default=None, ge=0)
    traded_quantity: Decimal | None = Field(default=None, ge=0)
    trade_count: int | None = Field(default=None, ge=0, strict=True)
    variation_pct: Decimal | None = None
    amplitude: Decimal | None = Field(default=None, ge=0)
    amplitude_pct: Decimal | None = None
    terms: B3InstrumentTerms | None = None
    metric_sources: tuple[B3MetricSource, ...] = ()
    is_synthetic: bool

    @field_validator(
        "opening_price",
        "high_price",
        "low_price",
        "closing_price",
        "previous_close",
        "financial_volume",
        "traded_quantity",
        "variation_pct",
        "amplitude",
        "amplitude_pct",
    )
    @classmethod
    def validate_finite_decimals(cls, value: Decimal | None) -> Decimal | None:
        if value is not None and not value.is_finite():
            raise ValueError("Métricas decimais devem ser finitas.")
        return value

    @model_validator(mode="after")
    def validate_price_consistency(self) -> Self:
        prices = (self.opening_price, self.high_price, self.low_price, self.closing_price)
        if all(value is not None for value in prices):
            opening, high, low, closing = prices
            assert (
                opening is not None and high is not None and low is not None and closing is not None
            )
            if high < low:
                raise ValueError("high_price não pode ser inferior a low_price.")
            if not low <= opening <= high:
                raise ValueError("opening_price deve estar entre low_price e high_price.")
            if not low <= closing <= high:
                raise ValueError("closing_price deve estar entre low_price e high_price.")
        if (
            self.amplitude is not None
            and self.high_price is not None
            and self.low_price is not None
        ):
            if self.amplitude != self.high_price - self.low_price:
                raise ValueError("amplitude deve ser igual a high_price - low_price.")
        return self
