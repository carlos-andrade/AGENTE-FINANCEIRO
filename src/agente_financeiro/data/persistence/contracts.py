
"""Interfaces independentes para os componentes de persistência."""

from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from agente_financeiro.core.evidence import (
    EvidenceRecord,
    ProvenanceRecord,
    SourceReference,
)
from agente_financeiro.data.persistence.models import (
    CollectionRun,
    CollectionStatusEvent,
    OHLCVObservation,
    PersistedQualityAssessment,
    RawPayloadRecord,
)


class RawPayloadStore(Protocol):
    """Contrato para armazenamento físico de payloads brutos."""

    def store(
        self,
        *,
        payload: bytes,
        media_type: str,
    ) -> RawPayloadRecord:
        """Armazena conteúdo bruto e retorna seus metadados."""

    def read(self, payload_sha256: str) -> bytes:
        """Recupera o conteúdo pelo hash SHA-256."""


class RawPayloadRepository(Protocol):
    """Contrato para persistência dos metadados de payloads."""

    def add(self, payload: RawPayloadRecord) -> None:
        """Registra metadados sem permitir sobrescrita."""

    def get(self, payload_sha256: str) -> RawPayloadRecord | None:
        """Recupera metadados pelo SHA-256."""

    def list_all(self) -> Sequence[RawPayloadRecord]:
        """Lista todos os metadados em ordem determinística."""


class SourceRepository(Protocol):
    """Contrato para persistência de fontes."""

    def add(self, source: SourceReference) -> None:
        """Registra uma fonte."""

    def get(self, source_id: UUID) -> SourceReference | None:
        """Recupera uma fonte pelo identificador."""


class EvidenceRepository(Protocol):
    """Contrato para persistência de evidências."""

    def add(self, evidence: EvidenceRecord) -> None:
        """Registra uma evidência."""

    def get(self, evidence_id: UUID) -> EvidenceRecord | None:
        """Recupera uma evidência pelo identificador."""


class ProvenanceRepository(Protocol):
    """Contrato para persistência de proveniência."""

    def add(self, provenance: ProvenanceRecord) -> None:
        """Registra proveniência e seus relacionamentos."""

    def get(self, provenance_id: UUID) -> ProvenanceRecord | None:
        """Recupera proveniência e seus relacionamentos."""


class CollectionRepository(Protocol):
    """Contrato para persistência de execuções de coleta."""

    def add(self, collection: CollectionRun) -> None:
        """Registra uma nova execução de coleta.

        A implementação deve registrar automaticamente o evento inicial
        RECEIVED na mesma transação da criação da coleta.

        O registro-base da coleta deve preservar os dados originais
        da execução. O estado corrente é obtido pelo histórico de
        CollectionStatusEvent, quando disponível.
        """

    def get(self, collection_id: UUID) -> CollectionRun | None:
        """Recupera uma execução pelo identificador.

        O estado retornado deve refletir o último evento persistido
        no histórico de estados da coleta.
        """

    def list_by_symbol(
        self,
        *,
        symbol: str,
        limit: int = 100,
    ) -> Sequence[CollectionRun]:
        """Lista coletas de um instrumento."""


class CollectionStatusEventRepository(Protocol):
    """Contrato para persistência append-only dos estados das coletas."""

    def add(self, event: CollectionStatusEvent) -> None:
        """Registra uma transição válida de estado.

        A implementação deve:

        - rejeitar a criação manual de eventos RECEIVED;
        - validar a sequência consecutiva dos eventos;
        - validar as transições permitidas pela máquina de estados;
        - impedir transições a partir de estados terminais;
        - validar a ordem cronológica dos eventos;
        - exigir payload, evidência, proveniência e received_at
          antes de permitir a saída de RECEIVED para NORMALIZED;
        - permitir a transição para FAILED conforme as regras
          da máquina de estados;
        - inserir o novo evento sem sobrescrever eventos anteriores;
        - manter o histórico append-only;
        - utilizar o último evento persistido como fonte de verdade
          para determinar o estado corrente da coleta.

        A implementação não deve atualizar a linha-base de
        collection_runs durante uma transição de estado.

        A inserção do evento deve participar da mesma transação
        da unidade de trabalho (UnitOfWork), garantindo atomicidade
        com as demais operações transacionais.
        """

    def list_by_collection(
        self,
        collection_id: UUID,
    ) -> Sequence[CollectionStatusEvent]:
        """Lista o histórico de estados de uma coleta.

        Os eventos devem ser retornados em ordem crescente
        de sequence_no, preservando a sequência histórica.
        """


class ObservationRepository(Protocol):
    """Contrato para persistência de observações OHLCV."""

    def add_many(
        self,
        observations: Sequence[OHLCVObservation],
    ) -> None:
        """Registra observações vinculadas às respectivas coletas."""

    def list_by_collection(
        self,
        collection_id: UUID,
    ) -> Sequence[OHLCVObservation]:
        """Lista as observações de uma coleta."""


class QualityAssessmentRepository(Protocol):
    """Contrato para persistência de avaliações de qualidade."""

    def add(self, assessment: PersistedQualityAssessment) -> None:
        """Registra uma nova avaliação de qualidade."""

    def list_by_collection(
        self,
        collection_id: UUID,
    ) -> Sequence[PersistedQualityAssessment]:
        """Lista avaliações de uma coleta."""


class UnitOfWork(Protocol):
    """Contrato para coordenar operações transacionais."""

    raw_payloads: RawPayloadRepository
    sources: SourceRepository
    evidences: EvidenceRepository
    provenances: ProvenanceRepository

    collections: CollectionRepository
    status_events: CollectionStatusEventRepository
    observations: ObservationRepository
    quality_assessments: QualityAssessmentRepository

    def __enter__(self) -> "UnitOfWork":
        """Inicia ou disponibiliza uma unidade de trabalho."""

    def __exit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        traceback: object | None,
    ) -> bool | None:
        """Finaliza a unidade de trabalho."""

    def commit(self) -> None:
        """Confirma a transação."""

    def rollback(self) -> None:
        """Reverte a transação."""
