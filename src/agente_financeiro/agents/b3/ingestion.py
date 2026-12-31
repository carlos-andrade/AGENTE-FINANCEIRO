
"""Serviço de ingestão e persistência de histórico OHLCV da B3."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from agente_financeiro.agents.b3.models import B3MarketQuery
from agente_financeiro.agents.b3.providers import (
    B3OHLCVProviderResult,
    B3OHLCVResultProvider,
)
from agente_financeiro.data.persistence.contracts import (
    RawPayloadStore,
    UnitOfWork,
)
from agente_financeiro.data.persistence.models import (
    CollectionRun,
    CollectionStatus,
    CollectionStatusEvent,
    OHLCVObservation,
    PersistedQualityAssessment,
    PersistedQualityFinding,
    RawPayloadRecord,
)
from agente_financeiro.data.quality.models import QualityReport
from agente_financeiro.data.quality.ohlcv import OHLCVQualityEngine

PARSER_VERSION = "1.0.0"
QUALITY_ENGINE_NAME = "OHLCVQualityEngine"
QUALITY_ENGINE_VERSION = "1.0.0"
RAW_PAYLOAD_MEDIA_TYPE = "application/json"


@dataclass(frozen=True, slots=True)
class B3OHLCVIngestionResult:
    """Resultado imutável de uma ingestão OHLCV persistida."""

    collection_id: UUID
    final_status: CollectionStatus
    observations_count: int
    payload: RawPayloadRecord
    quality_report: QualityReport


class B3OHLCVIngestionService:
    """Coordena coleta, preservação, qualidade e persistência OHLCV.

    O payload original é armazenado no sistema de arquivos.
    Os metadados, observações, avaliação e eventos são persistidos
    em uma única transação DuckDB.

    O armazenamento físico do payload não participa da transação
    DuckDB. Uma falha posterior pode deixar um arquivo órfão,
    que deverá ser identificado por uma rotina de reconciliação.
    """

    def __init__(
        self,
        *,
        provider: B3OHLCVResultProvider,
        payload_store: RawPayloadStore,
        unit_of_work_factory: Callable[[], UnitOfWork],
        quality_engine: OHLCVQualityEngine | None = None,
    ) -> None:
        self._provider = provider
        self._payload_store = payload_store
        self._unit_of_work_factory = unit_of_work_factory
        self._quality_engine = quality_engine or OHLCVQualityEngine()

    def ingest(self, symbol: str) -> B3OHLCVIngestionResult:
        """Coleta, avalia e persiste uma série OHLCV."""

        query = B3MarketQuery(symbol=symbol)
        requested_at = datetime.now(UTC)

        provider_result = self._provider.get_result(query.symbol)

        self._validate_provider_result(
            provider_result=provider_result,
            requested_symbol=query.symbol,
        )

        quality_report = self._quality_engine.evaluate(
            symbol=query.symbol,
            bars=provider_result.bars,
        )

        # O arquivo físico é gravado antes da transação DuckDB.
        # O store calcula novamente o SHA-256 e verifica o conteúdo.
        payload_record = self._payload_store.store(
            payload=provider_result.payload_bytes,
            media_type=RAW_PAYLOAD_MEDIA_TYPE,
        )

        if payload_record.payload_sha256 != provider_result.payload_sha256:
            raise ValueError(
                "O SHA-256 do payload armazenado diverge "
                "do SHA-256 retornado pelo provider."
            )

        if payload_record.byte_size != len(provider_result.payload_bytes):
            raise ValueError(
                "O tamanho do payload armazenado diverge "
                "do tamanho dos bytes recebidos."
            )

        collection_id = uuid4()

        observations = self._build_observations(
            collection_id=collection_id,
            provider_result=provider_result,
        )

        collection = CollectionRun(
            collection_id=collection_id,
            source_id=self._provider.metadata.source.source_id,
            evidence_id=provider_result.evidence.evidence_id,
            provenance_id=provider_result.provenance.provenance_id,
            payload_sha256=provider_result.payload_sha256,
            request_uri=provider_result.request_uri,
            symbol=query.symbol,
            interval=provider_result.interval,
            price_basis=provider_result.price_basis,
            parser_version=PARSER_VERSION,
            requested_at=requested_at,
            received_at=provider_result.received_at,
            status=CollectionStatus.RECEIVED,
        )

        persisted_assessment = self._build_quality_assessment(
            collection_id=collection_id,
            report=quality_report,
        )

        normalized_at = self._event_timestamp(
            provider_result.received_at
        )

        final_status = self._resolve_final_status(quality_report)
        final_event_at = self._event_timestamp(normalized_at)

        with self._unit_of_work_factory() as unit_of_work:
            unit_of_work.raw_payloads.add(payload_record)

            unit_of_work.sources.add(
                self._provider.metadata.source
            )

            unit_of_work.evidences.add(
                provider_result.evidence
            )

            unit_of_work.provenances.add(
                provider_result.provenance
            )

            unit_of_work.collections.add(collection)

            unit_of_work.observations.add_many(observations)

            unit_of_work.quality_assessments.add(
                persisted_assessment
            )

            unit_of_work.status_events.add(
                CollectionStatusEvent(
                    collection_id=collection_id,
                    sequence_no=2,
                    status=CollectionStatus.NORMALIZED,
                    occurred_at=normalized_at,
                )
            )

            if final_status == CollectionStatus.FAILED:
                final_event = CollectionStatusEvent(
                    collection_id=collection_id,
                    sequence_no=3,
                    status=CollectionStatus.FAILED,
                    occurred_at=final_event_at,
                    error_code="OHLCV_QUALITY_INVALID",
                    error_message=(
                        "A avaliação estrutural identificou "
                        "achados impeditivos na série OHLCV."
                    ),
                )
            else:
                final_event = CollectionStatusEvent(
                    collection_id=collection_id,
                    sequence_no=3,
                    status=final_status,
                    occurred_at=final_event_at,
                )

            unit_of_work.status_events.add(final_event)

        return B3OHLCVIngestionResult(
            collection_id=collection_id,
            final_status=final_status,
            observations_count=len(observations),
            payload=payload_record,
            quality_report=quality_report,
        )

    def _validate_provider_result(
        self,
        *,
        provider_result: B3OHLCVProviderResult,
        requested_symbol: str,
    ) -> None:
        """Valida a coerência entre provider, fonte e resposta."""

        if not isinstance(provider_result, B3OHLCVProviderResult):
            raise TypeError(
                "O provider deve retornar B3OHLCVProviderResult."
            )

        source_id = self._provider.metadata.source.source_id

        if provider_result.evidence.source_id != source_id:
            raise ValueError(
                "A evidência não pertence à fonte declarada pelo provider."
            )

        if provider_result.provenance.source_id != source_id:
            raise ValueError(
                "A proveniência não pertence à fonte declarada pelo provider."
            )

        if (
            provider_result.evidence.evidence_id
            not in provider_result.provenance.evidence_ids
        ):
            raise ValueError(
                "A proveniência não referencia a evidência da resposta."
            )

        if (
            provider_result.provenance.payload_sha256
            != provider_result.payload_sha256
        ):
            raise ValueError(
                "A proveniência possui hash divergente do payload."
            )

        if not provider_result.request_uri:
            raise ValueError(
                "A resposta do provider não possui URI de requisição."
            )

        if any(
            not bar.symbol
            for bar in provider_result.bars
        ):
            raise ValueError(
                "A resposta contém observação sem símbolo."
            )

        # Divergências entre símbolo solicitado e observado são
        # classificadas pelo motor de qualidade, sem correção silenciosa.
        _ = requested_symbol

    @staticmethod
    def _build_observations(
        *,
        collection_id: UUID,
        provider_result: B3OHLCVProviderResult,
    ) -> tuple[OHLCVObservation, ...]:
        """Converte barras do provider em observações persistíveis."""

        return tuple(
            OHLCVObservation(
                collection_id=collection_id,
                symbol=bar.symbol,
                trading_date=bar.trading_date,
                open=bar.open,
                high=bar.high,
                low=bar.low,
                close=bar.close,
                adjusted_close=bar.adjusted_close,
                volume=bar.volume,
                trades=bar.trades,
                price_basis=provider_result.price_basis,
                ordinal=ordinal,
            )
            for ordinal, bar in enumerate(provider_result.bars)
        )

    @staticmethod
    def _build_quality_assessment(
        *,
        collection_id: UUID,
        report: QualityReport,
    ) -> PersistedQualityAssessment:
        """Converte o relatório do motor para o modelo persistível."""

        findings = tuple(
            PersistedQualityFinding(
                code=finding.code,
                severity=finding.severity,
                message=finding.message,
                field=finding.field,
                symbol=finding.symbol,
                trading_date=finding.trading_date,
                details=dict(finding.details),
            )
            for finding in report.findings
        )

        return PersistedQualityAssessment(
            collection_id=collection_id,
            engine_name=QUALITY_ENGINE_NAME,
            engine_version=QUALITY_ENGINE_VERSION,
            assessed_at=datetime.now(UTC),
            quality=report.quality,
            observations_count=report.observations_count,
            structural_validation_passed=(
                report.structural_validation_passed
            ),
            calendar_validation_performed=(
                report.calendar_validation_performed
            ),
            findings=findings,
        )

    @staticmethod
    def _resolve_final_status(
        report: QualityReport,
    ) -> CollectionStatus:
        """Traduz o resultado de qualidade para o estado da coleta."""

        if report.has_errors:
            return CollectionStatus.FAILED

        if (
            report.structural_validation_passed
            and report.calendar_validation_performed
        ):
            return CollectionStatus.VALIDATED

        return CollectionStatus.PARTIAL

    @staticmethod
    def _event_timestamp(previous: datetime) -> datetime:
        """Gera timestamp UTC não anterior ao evento precedente."""

        now = datetime.now(UTC)
        normalized_previous = previous.astimezone(UTC)

        return max(now, normalized_previous)
