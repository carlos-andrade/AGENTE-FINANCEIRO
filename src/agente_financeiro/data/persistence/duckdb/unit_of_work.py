
"""Unidade de trabalho transacional para DuckDB."""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass
from typing import Self

import duckdb

from agente_financeiro.data.persistence.contracts import (
    CollectionRepository,
    ObservationRepository,
    QualityAssessmentRepository,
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

    collections: CollectionRepository
    observations: ObservationRepository
    quality_assessments: QualityAssessmentRepository


RepositoryFactory = Callable[
    [duckdb.DuckDBPyConnection],
    DuckDBRepositoryBundle,
]


class DuckDBUnitOfWork:
    """Coordena repositórios dentro de uma única transação DuckDB.

    A fábrica deve construir todos os repositórios utilizando a conexão
    recebida. Não deve abrir conexões independentes.

    A UOW adota commit automático quando o contexto termina sem exceção.
    Se ocorrer uma exceção, executa rollback.

    Também permite commit ou rollback explícito.
    """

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
        """Retorna a conexão vinculada à transação ativa."""

        self._ensure_active()

        if self._connection is None:
            raise PersistenceTransactionError(
                "A conexão DuckDB não está disponível na UOW."
            )

        return self._connection

    @property
    def collections(self) -> CollectionRepository:
        """Retorna o repositório de coletas."""

        return self._get_repositories().collections

    @property
    def observations(self) -> ObservationRepository:
        """Retorna o repositório de observações."""

        return self._get_repositories().observations

    @property
    def quality_assessments(self) -> QualityAssessmentRepository:
        """Retorna o repositório de avaliações de qualidade."""

        return self._get_repositories().quality_assessments

    def _get_repositories(self) -> DuckDBRepositoryBundle:
        """Valida o acesso aos repositórios."""

        self._ensure_active()

        if self._repositories is None:
            raise PersistenceTransactionError(
                "Os repositórios da UOW não foram inicializados."
            )

        return self._repositories

    def __enter__(self) -> Self:
        """Inicia a transação e constrói os repositórios."""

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
        """Confirma explicitamente a transação."""

        self._ensure_active()

        try:
            self._connection_manager.finish_transaction(commit=True)
        finally:
            self._clear_state()

    def rollback(self) -> None:
        """Reverte explicitamente a transação."""

        self._ensure_active()

        try:
            self._connection_manager.finish_transaction(commit=False)
        finally:
            self._clear_state()

    def _ensure_active(self) -> None:
        """Valida estado e propriedade da thread."""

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
        """Limpa referências locais após a finalização."""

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
        """Finaliza automaticamente a transação."""

        if not self._active:
            return False

        self._ensure_active()

        if exception_type is not None:
            self.rollback()
        else:
            self.commit()

        return False
