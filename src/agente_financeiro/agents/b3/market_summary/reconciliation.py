"""Reconciliação determinística de métricas diárias B3."""

from collections import defaultdict
from decimal import Decimal
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from agente_financeiro.agents.b3.market_summary.providers import (
    B3DailyMetricName,
    B3MetricObservation,
)


class B3ConsolidatedMetric(BaseModel):
    """Métrica consolidada quando todas as observações são concordantes."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    metric_name: B3DailyMetricName
    value: Decimal | int
    unit: str = Field(min_length=1, max_length=64)
    sources: tuple[B3MetricObservation, ...] = Field(min_length=1)


class B3MetricConflict(BaseModel):
    """Divergência que impede a consolidação automática de uma métrica."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    metric_name: B3DailyMetricName
    observations: tuple[B3MetricObservation, ...] = Field(min_length=2)
    reason: str = Field(min_length=1, max_length=256)


class B3MetricReconciliation(BaseModel):
    """Resultado da reconciliação; conflitos nunca são resolvidos por preferência."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    consolidated: tuple[B3ConsolidatedMetric, ...]
    conflicts: tuple[B3MetricConflict, ...]
    missing_metrics: tuple[B3DailyMetricName, ...]

    @model_validator(mode="after")
    def prevent_metric_overlap(self) -> Self:
        accepted = {item.metric_name for item in self.consolidated}
        conflicted = {item.metric_name for item in self.conflicts}
        if accepted & conflicted:
            raise ValueError("Métrica não pode estar consolidada e em conflito.")
        return self


def reconcile_metric_observations(
    observations: tuple[B3MetricObservation, ...],
    *,
    expected_metrics: tuple[B3DailyMetricName, ...] = tuple(B3DailyMetricName),
) -> B3MetricReconciliation:
    """Consolida valores idênticos e sinaliza divergências sem escolher uma fonte."""

    if not isinstance(observations, tuple):
        raise TypeError("observations deve ser uma tupla.")

    if any(not isinstance(item, B3MetricObservation) for item in observations):
        raise TypeError("Todas as observações devem ser B3MetricObservation.")

    if observations:
        first_identity = observations[0].instrument
        first_date = observations[0].trading_date
        if any(
            item.instrument != first_identity or item.trading_date != first_date
            for item in observations
        ):
            raise ValueError(
                "Todas as observações devem pertencer ao mesmo instrumento e pregão."
            )

    groups: dict[B3DailyMetricName, list[B3MetricObservation]] = defaultdict(list)
    for observation in observations:
        groups[observation.metric_name].append(observation)

    consolidated: list[B3ConsolidatedMetric] = []
    conflicts: list[B3MetricConflict] = []

    for metric_name in sorted(groups, key=lambda item: item.value):
        items = groups[metric_name]
        first = items[0]
        values = {(item.value, item.unit, item.is_synthetic) for item in items}

        if len(values) != 1:
            conflicts.append(
                B3MetricConflict(
                    metric_name=metric_name,
                    observations=tuple(items),
                    reason=(
                        "Fontes divergentes em valor, unidade ou natureza "
                        "sintética; reconciliação automática bloqueada."
                    ),
                )
            )
            continue

        consolidated.append(
            B3ConsolidatedMetric(
                metric_name=metric_name,
                value=first.value,
                unit=first.unit,
                sources=tuple(items),
            )
        )

    present = set(groups)
    missing = tuple(
        metric for metric in expected_metrics if metric not in present
    )

    return B3MetricReconciliation(
        consolidated=tuple(consolidated),
        conflicts=tuple(conflicts),
        missing_metrics=missing,
    )
