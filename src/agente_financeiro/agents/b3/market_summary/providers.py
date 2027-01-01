"""Contratos de coleta para métricas do resumo diário B3."""

from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from agente_financeiro.agents.b3.instruments.contracts import B3InstrumentIdentity
from agente_financeiro.agents.b3.market_summary.models import B3MetricSource


class B3DailyMetricName(StrEnum):
    """Nomes canônicos das métricas aceitas no resumo diário."""

    OPENING_PRICE = "opening_price"
    HIGH_PRICE = "high_price"
    LOW_PRICE = "low_price"
    CLOSING_PRICE = "closing_price"
    PREVIOUS_CLOSE = "previous_close"
    FINANCIAL_VOLUME = "financial_volume"
    TRADED_QUANTITY = "traded_quantity"
    TRADE_COUNT = "trade_count"


class B3MetricObservation(BaseModel):
    """Observação individual de uma métrica, preservando sua origem."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    instrument: B3InstrumentIdentity
    trading_date: date
    metric_name: B3DailyMetricName
    value: Decimal | int
    unit: str = Field(min_length=1, max_length=64)
    source: B3MetricSource
    is_synthetic: bool

    @field_validator("value", mode="before")
    @classmethod
    def validate_numeric_value(cls, value: object) -> object:
        if isinstance(value, bool):
            raise ValueError("Métrica não pode ser booleana.")
        if isinstance(value, Decimal) and not value.is_finite():
            raise ValueError("Métrica decimal deve ser finita.")
        if isinstance(value, float):
            raise ValueError("Float não é aceito; use Decimal.")
        return value

    @model_validator(mode="after")
    def validate_source_identity(self) -> "B3MetricObservation":
        if self.source.metric_name != self.metric_name.value:
            raise ValueError("source.metric_name diverge de metric_name.")
        if self.source.unit != self.unit:
            raise ValueError("source.unit diverge de unit.")
        if self.metric_name == B3DailyMetricName.TRADE_COUNT:
            if not isinstance(self.value, int) or self.value < 0:
                raise ValueError("trade_count exige inteiro não negativo.")
        elif isinstance(self.value, int):
            if self.value < 0:
                raise ValueError("Métrica quantitativa não pode ser negativa.")
        elif self.value < 0 and self.metric_name in {
            B3DailyMetricName.FINANCIAL_VOLUME,
            B3DailyMetricName.TRADED_QUANTITY,
        }:
            raise ValueError("Volume e quantidade não podem ser negativos.")
        return self


class B3DailySummaryProvider(Protocol):
    """Interface de leitura de observações diárias normalizadas."""

    @property
    def provider_name(self) -> str:
        """Identificador estável do provider."""
        ...

    def get_observations(
        self,
        instrument: B3InstrumentIdentity,
        trading_date: date,
    ) -> tuple[B3MetricObservation, ...]:
        """Retorna observações para instrumento e pregão exatos."""
        ...
