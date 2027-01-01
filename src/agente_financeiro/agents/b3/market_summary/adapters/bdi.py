"""Adapter BDI para observações do resumo diário de derivativos B3."""

from datetime import date
from typing import Protocol

from agente_financeiro.agents.b3.bdi import (
    B3BDIQuery,
    B3BDIQueryResponse,
    B3BDIResponseStatus,
)
from agente_financeiro.agents.b3.instruments.contracts import (
    B3InstrumentClass,
    B3InstrumentIdentity,
)
from agente_financeiro.agents.b3.market_summary.models import B3MetricSource
from agente_financeiro.agents.b3.market_summary.providers import (
    B3DailyMetricName,
    B3MetricObservation,
)


class _BdiProvider(Protocol):
    """Contrato mínimo do provider BDI já existente."""

    @property
    def metadata(self) -> object: ...

    def get_query_response(self, query: B3BDIQuery) -> B3BDIQueryResponse: ...


class BdiDailySummaryAdapter:
    """Adapta a tabela oficial BDI de negócios consolidados de derivativos.

    O adapter aceita somente OPTION, FUTURE e COMMODITY, exige ISIN e não
    interpreta trade_quantity como número de negócios: essa semântica não é
    estabelecida pelo contrato normalizado atual.
    """

    PRICE_UNIT = "contract_price"
    QUANTITY_UNIT = "financial_instrument_units"
    FINANCIAL_VOLUME_UNIT = "BRL"

    SUPPORTED_CLASSES = frozenset(
        {
            B3InstrumentClass.OPTION,
            B3InstrumentClass.FUTURE,
            B3InstrumentClass.COMMODITY,
        }
    )

    def __init__(self, provider: _BdiProvider) -> None:
        if not callable(getattr(provider, "get_query_response", None)):
            raise TypeError("provider deve implementar get_query_response().")
        if not hasattr(provider, "metadata"):
            raise TypeError("provider deve expor metadata.")
        self._provider = provider

    @property
    def provider_name(self) -> str:
        return "b3-bdi-derivatives-daily-summary"

    def get_observations(
        self,
        instrument: B3InstrumentIdentity,
        trading_date: date,
    ) -> tuple[B3MetricObservation, ...]:
        if not isinstance(instrument, B3InstrumentIdentity):
            raise TypeError("instrument deve ser B3InstrumentIdentity.")
        if not isinstance(trading_date, date):
            raise TypeError("trading_date deve ser date.")
        if instrument.instrument_class not in self.SUPPORTED_CLASSES:
            raise ValueError(
                "O adapter BDI está habilitado somente para OPTION, FUTURE e COMMODITY."
            )
        if not instrument.isin:
            raise ValueError("O adapter BDI exige ISIN para identificar o instrumento.")

        query = B3BDIQuery(
            trading_date=trading_date,
            ticker=instrument.symbol,
            isin=instrument.isin,
        )
        response = self._provider.get_query_response(query)

        if not isinstance(response, B3BDIQueryResponse):
            raise TypeError("Provider BDI deve retornar B3BDIQueryResponse.")
        if response.status != B3BDIResponseStatus.MATCH_FOUND:
            return ()
        trade = response.trade
        if trade is None:
            raise ValueError("Resposta MATCH_FOUND não contém negócio consolidado.")
        if (
            trade.trading_date != trading_date
            or trade.ticker != instrument.symbol
            or trade.isin != instrument.isin
        ):
            raise ValueError("Registro BDI diverge do instrumento ou pregão solicitado.")
        if trade.source_payload_sha256 != response.payload_sha256:
            raise ValueError("Hash do registro diverge do payload da resposta.")

        metadata = self._provider.metadata
        source = getattr(metadata, "source", None)
        evidence = getattr(metadata, "evidence", None)
        provenance = response.provenance
        if source is None or evidence is None:
            raise ValueError("Metadados BDI não contêm fonte e evidência.")
        evidence_ids = getattr(provenance, "evidence_ids", ())
        provenance_id = getattr(provenance, "provenance_id", None)
        source_id = getattr(source, "source_id", None)
        provenance_source_id = getattr(provenance, "source_id", None)
        evidence_source_id = getattr(evidence, "source_id", None)
        evidence_id = getattr(evidence, "evidence_id", None)
        if (
            not evidence_ids
            or not provenance_id
            or source_id is None
            or provenance_source_id != source_id
            or evidence_source_id != source_id
            or evidence_id not in evidence_ids
        ):
            raise ValueError("Resposta BDI não contém rastreabilidade consistente.")

        common = {
            "instrument": instrument,
            "trading_date": trading_date,
            "source_namespace": source.namespace,
            "source_name": source.name,
            "observed_at": response.received_at,
            "evidence_id": str(evidence_id),
            "provenance_id": str(provenance_id),
            "payload_sha256": response.payload_sha256,
            "is_synthetic": False,
        }

        fields = (
            (B3DailyMetricName.OPENING_PRICE, trade.opening_price, self.PRICE_UNIT),
            (B3DailyMetricName.HIGH_PRICE, trade.maximum_price, self.PRICE_UNIT),
            (B3DailyMetricName.LOW_PRICE, trade.minimum_price, self.PRICE_UNIT),
            (B3DailyMetricName.CLOSING_PRICE, trade.last_price, self.PRICE_UNIT),
            (
                B3DailyMetricName.TRADED_QUANTITY,
                trade.financial_instrument_quantity,
                self.QUANTITY_UNIT,
            ),
            (
                B3DailyMetricName.FINANCIAL_VOLUME,
                trade.national_financial_volume,
                self.FINANCIAL_VOLUME_UNIT,
            ),
        )

        return tuple(
            self._observation(
                metric=metric,
                value=value,
                unit=unit,
                **common,
            )
            for metric, value, unit in fields
            if value is not None
        )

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
        source = B3MetricSource(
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
            source=source,
            is_synthetic=is_synthetic,
        )
