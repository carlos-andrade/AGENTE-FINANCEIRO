"""Unidade de trabalho transacional para DuckDB."""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass
from typing import Self

import duckdb

from agente_financeiro.data.persistence.contracts import (
    CollectionRepository,
    CollectionStatusEventRepository,
    EvidenceRepository,
    ObservationRepository,
    ProvenanceRepository,
    QualityAssessmentRepository,
    RawPayloadRepository,
    SourceRepository,
)
from agente_financeiro.data.persistence.duckdb.connection import (
    DuckDBConnectionManager,
)
from agente_financeiro.data.persistence.exceptions import (
    PersistenceTransactionError,
)


@dataclass(frozen=True, slots=True)
class DuckDBRepositoryBundle:
    """Conjunto de repositórios vinculados à mesma conexão."""

    raw_payloads: RawPayloadRepository
    sources: SourceRepository
    evidences: EvidenceRepository
    provenances: ProvenanceRepository

    collections: CollectionRepository
    status_events: CollectionStatusEventRepository
    observations: ObservationRepository
    quality_assessments: QualityAssessmentRepository


RepositoryFactory = Callable[
    [duckdb.DuckDBPyConnection],
    DuckDBRepositoryBundle,
]


class DuckDBUnitOfWork:
    """Coordena repositórios dentro de uma única transação DuckDB."""

    def __init__(
        self,
        connection_manager: DuckDBConnectionManager,
        repository_factory: RepositoryFactory,
    ) -> None:
        self._connection_manager = connection_manager
        self._repository_factory = repository_factory

        self._connection: duckdb.DuckDBPyConnection | None = None
        self._repositories: DuckDBRepositoryBundle | None = None

        self._active = False
        self._finished = False
        self._owner_thread: int | None = None

    @property
    def connection(self) -> duckdb.DuckDBPyConnection:
        self._ensure_active()

        if self._connection is None:
            raise PersistenceTransactionError(
                "A conexão DuckDB não está disponível na UOW."
            )

        return self._connection

    @property
    def raw_payloads(self) -> RawPayloadRepository:
        return self._get_repositories().raw_payloads

    @property
    def sources(self) -> SourceRepository:
        return self._get_repositories().sources

    @property
    def evidences(self) -> EvidenceRepository:
        return self._get_repositories().evidences

    @property
    def provenances(self) -> ProvenanceRepository:
        return self._get_repositories().provenances

    @property
    def collections(self) -> CollectionRepository:
        return self._get_repositories().collections

    @property
    def status_events(self) -> CollectionStatusEventRepository:
        return self._get_repositories().status_events

    @property
    def observations(self) -> ObservationRepository:
        return self._get_repositories().observations

    @property
    def quality_assessments(self) -> QualityAssessmentRepository:
        return self._get_repositories().quality_assessments

    def _get_repositories(self) -> DuckDBRepositoryBundle:
        self._ensure_active()

        if self._repositories is None:
            raise PersistenceTransactionError(
                "Os repositórios da UOW não foram inicializados."
            )

        return self._repositories

    def __enter__(self) -> Self:
        if self._active or self._finished:
            raise PersistenceTransactionError(
                "Esta unidade de trabalho não pode ser reutilizada."
            )

        connection = self._connection_manager.begin_transaction()

        self._connection = connection
        self._owner_thread = threading.get_ident()

        try:
            self._repositories = self._repository_factory(connection)
            self._active = True
            return self

        except BaseException as original_error:
            try:
                self._connection_manager.finish_transaction(commit=False)
            except BaseException as rollback_error:
                original_error.add_note(
                    "Também ocorreu uma falha ao reverter a transação "
                    f"durante a inicialização da UOW: {rollback_error!r}"
                )
            finally:
                self._clear_state()

            raise

    def commit(self) -> None:
        self._ensure_active()

        try:
            self._connection_manager.finish_transaction(commit=True)
        finally:
            self._clear_state()

    def rollback(self) -> None:
        self._ensure_active()

        try:
            self._connection_manager.finish_transaction(commit=False)
        finally:
            self._clear_state()

    def _ensure_active(self) -> None:
        if not self._active or self._finished:
            raise PersistenceTransactionError(
                "A unidade de trabalho não possui transação ativa."
            )

        if self._owner_thread != threading.get_ident():
            raise PersistenceTransactionError(
                "A unidade de trabalho só pode ser utilizada "
                "pela thread que iniciou a transação."
            )

    def _clear_state(self) -> None:
        self._active = False
        self._finished = True
        self._connection = None
        self._repositories = None
        self._owner_thread = None

    def __exit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        traceback: object | None,
    ) -> bool:
        if not self._active:
            return False

        self._ensure_active()

        if exception_type is not None:
            self.rollback()
        else:
            self.commit()

        return False
