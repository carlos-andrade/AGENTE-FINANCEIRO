"""Interfaces independentes para os componentes de persistência."""

from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from agente_financeiro.data.persistence.models import (
    CollectionRun,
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

    def get(
        self,
        payload_sha256: str,
    ) -> RawPayloadRecord | None:
        """Recupera metadados pelo SHA-256."""


class CollectionRepository(Protocol):
    """Contrato para persistência de execuções de coleta."""

    def add(self, collection: CollectionRun) -> None:
        """Registra uma nova execução de coleta."""

    def get(self, collection_id: UUID) -> CollectionRun | None:
        """Recupera uma execução pelo identificador."""

    def list_by_symbol(
        self,
        *,
        symbol: str,
        limit: int = 100,
    ) -> Sequence[CollectionRun]:
        """Lista coletas de um instrumento."""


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

    collections: CollectionRepository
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
