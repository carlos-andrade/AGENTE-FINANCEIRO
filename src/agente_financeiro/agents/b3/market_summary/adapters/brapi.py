"""Adapter BRAPI para observações do resumo diário B3."""

from datetime import date
from typing import Protocol

from agente_financeiro.agents.b3.instruments.contracts import (
    B3InstrumentClass,
    B3InstrumentIdentity,
)
from agente_financeiro.agents.b3.market_summary.models import B3MetricSource
from agente_financeiro.agents.b3.market_summary.providers import (
    B3DailyMetricName,
    B3MetricObservation,
)


class _BrapiResultProvider(Protocol):
    """Parte do contrato BRAPI consumida pelo adapter."""

    @property
    def metadata(self) -> object: ...

    def get_result(self, symbol: str) -> object: ...


class BrapiDailySummaryAdapter:
    """Converte barras BRAPI em observações canônicas de resumo diário.

    Escopo inicial deliberadamente restrito a ações (EQUITY).
    Não calcula volume financeiro nem número de negócios.
    Não fecha o provider injetado: seu ciclo de vida pertence ao chamador.
    """

    PRICE_UNIT = "BRL_per_share"
    QUANTITY_UNIT = "shares"

    def __init__(self, provider: _BrapiResultProvider) -> None:
        if not callable(getattr(provider, "get_result", None)):
            raise TypeError("provider deve implementar get_result().")
        if not hasattr(provider, "metadata"):
            raise TypeError("provider deve expor metadata.")
        self._provider = provider

    @property
    def provider_name(self) -> str:
        """Identificador estável do provider adaptado."""
        return "brapi-daily-summary"

    def get_observations(
        self,
        instrument: B3InstrumentIdentity,
        trading_date: date,
    ) -> tuple[B3MetricObservation, ...]:
        """Retorna métricas BRAPI do pregão exato solicitado."""

        if not isinstance(instrument, B3InstrumentIdentity):
            raise TypeError("instrument deve ser B3InstrumentIdentity.")
        if not isinstance(trading_date, date):
            raise TypeError("trading_date deve ser date.")
        if instrument.instrument_class != B3InstrumentClass.EQUITY:
            raise ValueError(
                "O adapter BRAPI está habilitado somente para EQUITY nesta versão."
            )

        result = self._provider.get_result(instrument.symbol)
        bars = getattr(result, "bars", None)
        if not isinstance(bars, tuple):
            raise TypeError("Resultado BRAPI deve conter bars como tupla.")

        matching = tuple(bar for bar in bars if bar.trading_date == trading_date)
        if len(matching) > 1:
            raise ValueError("BRAPI retornou mais de uma barra para o pregão solicitado.")
        if not matching:
            return ()

        bar = matching[0]
        prior_bars = tuple(
            bar_item for bar_item in bars if bar_item.trading_date < trading_date
        )
        previous_close = (
            max(prior_bars, key=lambda item: item.trading_date).close
            if prior_bars
            else None
        )

        metadata = self._provider.metadata
        source = getattr(metadata, "source", None)
        is_synthetic = getattr(metadata, "is_synthetic", None)
        if source is None or not isinstance(is_synthetic, bool):
            raise TypeError("Metadados BRAPI não atendem ao contrato esperado.")

        received_at = getattr(result, "received_at", None)
        evidence = getattr(result, "evidence", None)
        provenance = getattr(result, "provenance", None)
        payload_sha256 = getattr(result, "payload_sha256", None)
        if received_at is None or evidence is None or provenance is None:
            raise ValueError("Resultado BRAPI não contém rastreabilidade completa.")

        evidence_id = getattr(evidence, "evidence_id", None)
        provenance_id = getattr(provenance, "provenance_id", None)
        if evidence_id is None or provenance_id is None:
            raise ValueError(
                "Resultado BRAPI não contém IDs de evidência e proveniência."
            )

        common = {
            "instrument": instrument,
            "trading_date": trading_date,
            "source_namespace": source.namespace,
            "source_name": source.name,
            "observed_at": received_at,
            "evidence_id": str(evidence_id),
            "provenance_id": str(provenance_id),
            "payload_sha256": payload_sha256,
            "is_synthetic": is_synthetic,
        }

        observations = [
            self._observation(
                metric=B3DailyMetricName.OPENING_PRICE,
                value=bar.open,
                unit=self.PRICE_UNIT,
                **common,
            ),
            self._observation(
                metric=B3DailyMetricName.HIGH_PRICE,
                value=bar.high,
                unit=self.PRICE_UNIT,
                **common,
            ),
            self._observation(
                metric=B3DailyMetricName.LOW_PRICE,
                value=bar.low,
                unit=self.PRICE_UNIT,
                **common,
            ),
            self._observation(
                metric=B3DailyMetricName.CLOSING_PRICE,
                value=bar.close,
                unit=self.PRICE_UNIT,
                **common,
            ),
            self._observation(
                metric=B3DailyMetricName.TRADED_QUANTITY,
                value=bar.volume,
                unit=self.QUANTITY_UNIT,
                **common,
            ),
        ]

        if previous_close is not None:
            observations.append(
                self._observation(
                    metric=B3DailyMetricName.PREVIOUS_CLOSE,
                    value=previous_close,
                    unit=self.PRICE_UNIT,
                    **common,
                )
            )

        return tuple(observations)

    @staticmethod
    def _observation(
        *,
        instrument: B3InstrumentIdentity,
        trading_date: date,
        metric: B3DailyMetricName,
        value: object,
        unit: str,
        source_namespace: str,
        source_name: str,
        observed_at: object,
        evidence_id: str,
        provenance_id: str,
        payload_sha256: str,
        is_synthetic: bool,
    ) -> B3MetricObservation:
        metric_source = B3MetricSource(
            metric_name=metric.value,
            source_namespace=source_namespace,
            source_name=source_name,
            unit=unit,
            observed_at=observed_at,
            evidence_id=evidence_id,
            provenance_id=provenance_id,
            payload_sha256=payload_sha256,
        )
        return B3MetricObservation(
            instrument=instrument,
            trading_date=trading_date,
            metric_name=metric,
            value=value,
            unit=unit,
            source=metric_source,
            is_synthetic=is_synthetic,
        )
