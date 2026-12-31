
"""Testes de integração do serviço de ingestão OHLCV da B3."""

from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from hashlib import sha256

import pytest

from agente_financeiro.agents.b3.ingestion import (
    B3OHLCVIngestionService,
)
from agente_financeiro.agents.b3.models import (
    B3OHLCVBar,
    B3ProviderMetadata,
)
from agente_financeiro.agents.b3.providers import B3OHLCVProviderResult
from agente_financeiro.core.enums import SourceTier
from agente_financeiro.core.evidence import (
    EvidenceRecord,
    EvidenceType,
    IngestionMethod,
    ProvenanceRecord,
    SourceReference,
)
from agente_financeiro.data.persistence import (
    CollectionStatus,
    FileSystemRawPayloadStore,
)
from agente_financeiro.data.persistence.duckdb import (
    DuckDBConnectionManager,
    DuckDBUnitOfWork,
    create_duckdb_repository_bundle,
)


class StaticResultProvider:
    """Provider determinístico para integração."""

    def __init__(
        self,
        *,
        result: B3OHLCVProviderResult,
        metadata: B3ProviderMetadata,
    ) -> None:
        self._result = result
        self._metadata = metadata

    @property
    def metadata(self) -> B3ProviderMetadata:
        return self._metadata

    def get_result(self, symbol: str) -> B3OHLCVProviderResult:
        """Simula uma resposta recebida após a requisição."""

        received_at = datetime.now(UTC)

        provenance = self._result.provenance.model_copy(
            update={"received_at": received_at}
        )

        return replace(
            self._result,
            received_at=received_at,
            provenance=provenance,
        )


def build_provider(
    bars: tuple[B3OHLCVBar, ...],
) -> StaticResultProvider:
    """Constrói provider sintético com evidência e proveniência."""

    source = SourceReference(
        namespace="brapi-integration-test",
        name="Fonte sintética de integração brapi",
        publisher="AGENTE FINANCEIRO",
        tier=SourceTier.PUBLIC_SECONDARY,
        base_uri="https://brapi.dev",
    )

    documentation_evidence = EvidenceRecord(
        source_id=source.source_id,
        evidence_type=EvidenceType.PUBLICATION,
        title="Documentação sintética para teste",
        reference_uri="https://brapi.dev/docs/acoes/historico",
    )

    metadata = B3ProviderMetadata(
        source=source,
        evidence=documentation_evidence,
        is_synthetic=False,
        unit="BRL_per_share; volume_in_shares",
    )

    payload_bytes = b'{"results":[{"symbol":"PETR4"}]}'
    payload_sha256 = sha256(payload_bytes).hexdigest()

    received_at = datetime.now(UTC)
    request_uri = (
        "https://brapi.dev/api/v2/stocks/historical?symbols=PETR4"
    )

    evidence = EvidenceRecord(
        source_id=source.source_id,
        evidence_type=EvidenceType.API_RESPONSE,
        title="Resposta sintética brapi",
        reference_uri=request_uri,
        source_record_id="PETR4",
        content_sha256=payload_sha256,
    )

    provenance = ProvenanceRecord(
        source_id=source.source_id,
        evidence_ids=(evidence.evidence_id,),
        ingestion_method=IngestionMethod.API,
        received_at=received_at,
        request_uri=request_uri,
        payload_sha256=payload_sha256,
        transformation_name="brapi_historical_ohlcv_normalization",
        transformation_version="1.0.0",
    )

    result = B3OHLCVProviderResult(
        bars=bars,
        payload_bytes=payload_bytes,
        evidence=evidence,
        provenance=provenance,
        received_at=received_at,
        request_uri=request_uri,
        payload_sha256=payload_sha256,
        price_basis="provider_reported_ohlc_adjustment_may_apply",
        interval="1d",
        used_range="1y",
    )

    return StaticResultProvider(
        result=result,
        metadata=metadata,
    )


def make_bar(
    *,
    symbol: str = "PETR4",
    trading_date: date = date(2026, 1, 5),
) -> B3OHLCVBar:
    """Cria barra OHLCV válida."""

    return B3OHLCVBar(
        symbol=symbol,
        trading_date=trading_date,
        open=Decimal("35.10"),
        high=Decimal("36.20"),
        low=Decimal("34.90"),
        close=Decimal("35.80"),
        adjusted_close=Decimal("35.75"),
        volume=Decimal("12500000"),
        trades=None,
    )


@pytest.fixture
def persistence_environment(tmp_path):
    """Prepara DuckDB e armazenamento físico temporários."""

    manager = DuckDBConnectionManager(
        tmp_path / "integration.duckdb"
    )
    manager.initialize()

    payload_store = FileSystemRawPayloadStore(
        tmp_path / "raw_payloads"
    )

    def unit_of_work_factory():
        return DuckDBUnitOfWork(
            manager,
            create_duckdb_repository_bundle,
        )

    yield manager, payload_store, unit_of_work_factory

    manager.close()


def test_ingestion_persists_complete_collection(
    persistence_environment,
) -> None:
    """Valida coleta, payload, proveniência e observações."""

    _, payload_store, unit_of_work_factory = persistence_environment

    bars = (
        make_bar(trading_date=date(2026, 1, 5)),
        make_bar(trading_date=date(2026, 1, 6)),
    )

    provider = build_provider(bars)

    service = B3OHLCVIngestionService(
        provider=provider,
        payload_store=payload_store,
        unit_of_work_factory=unit_of_work_factory,
    )

    result = service.ingest("PETR4")

    assert result.final_status == CollectionStatus.PARTIAL
    assert result.observations_count == 2
    assert result.quality_report.structural_validation_passed is True
    assert result.quality_report.calendar_validation_performed is False

    stored_payload = payload_store.read(
        result.payload.payload_sha256
    )

    assert stored_payload == provider._result.payload_bytes

    with unit_of_work_factory() as unit_of_work:
        collection = unit_of_work.collections.get(
            result.collection_id
        )

        assert collection is not None
        assert collection.status == CollectionStatus.PARTIAL

        observations = unit_of_work.observations.list_by_collection(
            result.collection_id
        )

        assert len(observations) == 2
        assert observations[0].ordinal == 0
        assert observations[1].ordinal == 1

        assessments = (
            unit_of_work.quality_assessments.list_by_collection(
                result.collection_id
            )
        )

        assert len(assessments) == 1
        assert assessments[0].observations_count == 2
        assert assessments[0].structural_validation_passed is True

        events = unit_of_work.status_events.list_by_collection(
            result.collection_id
        )

        assert [event.status for event in events] == [
            CollectionStatus.RECEIVED,
            CollectionStatus.NORMALIZED,
            CollectionStatus.PARTIAL,
        ]

        payload_metadata = unit_of_work.raw_payloads.get(
            result.payload.payload_sha256
        )

        assert payload_metadata is not None
        assert payload_metadata.byte_size == len(stored_payload)


def test_ingestion_records_quality_failure(
    persistence_environment,
) -> None:
    """Valida registro de falha estrutural sem perder a avaliação."""

    _, payload_store, unit_of_work_factory = persistence_environment

    bars = (
        make_bar(
            symbol="VALE3",
            trading_date=date(2026, 1, 5),
        ),
    )

    provider = build_provider(bars)

    service = B3OHLCVIngestionService(
        provider=provider,
        payload_store=payload_store,
        unit_of_work_factory=unit_of_work_factory,
    )

    result = service.ingest("PETR4")

    assert result.final_status == CollectionStatus.FAILED
    assert result.quality_report.has_errors is True

    with unit_of_work_factory() as unit_of_work:
        collection = unit_of_work.collections.get(
            result.collection_id
        )

        assert collection is not None
        assert collection.status == CollectionStatus.FAILED
        assert collection.error_code == "OHLCV_QUALITY_INVALID"

        assessments = (
            unit_of_work.quality_assessments.list_by_collection(
                result.collection_id
            )
        )

        assert len(assessments) == 1
        assert assessments[0].quality.value == "invalid"

        events = unit_of_work.status_events.list_by_collection(
            result.collection_id
        )

        assert [event.status for event in events] == [
            CollectionStatus.RECEIVED,
            CollectionStatus.NORMALIZED,
            CollectionStatus.FAILED,
        ]
