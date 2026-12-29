"""Unidade de trabalho transacional para DuckDB."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Self

import duckdb

from agente_financeiro.data.persistence.contracts import (
    CollectionRepository,
    ObservationRepository,
    QualityAssessmentRepository,
    UnitOfWork,
)
from agente_financeiro.data.persistence.exceptions import (
    PersistenceTransactionError,
)
from agente_financeiro.data.persistence.duckdb.connection import (
    DuckDBConnectionManager,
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

        self._repositories: DuckDBRepositoryBundle | None = None
        self._active = False
        self._finished = False

    @property
    def connection(self) -> duckdb.DuckDBPyConnection:
        """Retorna a conexão vinculada à transação ativa."""

        if not self._active:
            raise PersistenceTransactionError(
                "A conexão só está disponível dentro de uma UOW ativa."
            )

        repositories = self._repositories

        if repositories is None:
            raise PersistenceTransactionError(
                "Os repositórios da UOW não foram inicializados."
            )

        return self._connection

    @property
    def _connection(self) -> duckdb.DuckDBPyConnection:
        """Obtém a conexão mantida pelo gerenciador."""

        connection = self._connection_manager._connection

        if connection is None:
            raise PersistenceTransactionError(
                "A conexão DuckDB não está disponível."
            )

        return connection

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

        if not self._active or self._repositories is None:
            raise PersistenceTransactionError(
                "Os repositórios só estão disponíveis dentro de uma UOW ativa."
            )

        return self._repositories

    def __enter__(self) -> Self:
        """Inicia a transação e constrói os repositórios."""

        if self._active or self._finished:
            raise PersistenceTransactionError(
                "Esta unidade de trabalho não pode ser reutilizada."
            )

        connection = self._connection_manager.begin_transaction()

        try:
            self._repositories = self._repository_factory(connection)
            self._active = True
            return self

        except BaseException:
            self._connection_manager.finish_transaction(commit=False)
            raise

    def commit(self) -> None:
        """Confirma explicitamente a transação."""

        self._ensure_active()

        try:
            self._connection_manager.finish_transaction(commit=True)
        finally:
            self._active = False
            self._finished = True

    def rollback(self) -> None:
        """Reverte explicitamente a transação."""

        self._ensure_active()

        try:
            self._connection_manager.finish_transaction(commit=False)
        finally:
            self._active = False
            self._finished = True

    def _ensure_active(self) -> None:
        """Impede finalização fora de uma transação ativa."""

        if not self._active or self._finished:
            raise PersistenceTransactionError(
                "A unidade de trabalho não possui transação ativa."
            )

    def __exit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        traceback: object | None,
    ) -> bool:
        """Finaliza automaticamente a transação."""

        if not self._active:
            return False

        if exception_type is not None:
            self.rollback()
        else:
            self.commit()

        return False
