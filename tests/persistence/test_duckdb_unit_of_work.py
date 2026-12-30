
"""Testes da unidade de trabalho DuckDB."""

import duckdb
import pytest

from agente_financeiro.data.persistence.duckdb.connection import (
    DuckDBConnectionManager,
)
from agente_financeiro.data.persistence.duckdb.unit_of_work import (
    DuckDBRepositoryBundle,
    DuckDBUnitOfWork,
)
from agente_financeiro.data.persistence.exceptions import (
    PersistenceTransactionError,
)


class ProbeCollectionRepository:
    """Repositório de teste que utiliza a conexão da UOW."""

    def __init__(
        self,
        connection: duckdb.DuckDBPyConnection,
    ) -> None:
        self._connection = connection

    def create_table(self) -> None:
        self._connection.execute(
            """
            CREATE TABLE IF NOT EXISTS uow_probe (
                value INTEGER NOT NULL
            )
            """
        )

    def insert(self, value: int) -> None:
        self._connection.execute(
            "INSERT INTO uow_probe VALUES (?)",
            [value],
        )


def repository_factory(
    connection: duckdb.DuckDBPyConnection,
) -> DuckDBRepositoryBundle:
    """Cria os repositórios sobre a conexão transacional recebida."""

    return DuckDBRepositoryBundle(
        raw_payloads=object(),
        sources=object(),
        evidences=object(),
        provenances=object(),
        collections=ProbeCollectionRepository(connection),
        observations=object(),
        quality_assessments=object(),
        status_events=object(),
    )


def create_initialized_manager(
    tmp_path,
) -> DuckDBConnectionManager:
    """Cria um gerenciador com schema inicial aplicado."""

    manager = DuckDBConnectionManager(
        tmp_path / "database.duckdb"
    )
    manager.initialize()

    return manager


def test_uow_commits_when_context_finishes_without_exception(
    tmp_path,
) -> None:
    manager = create_initialized_manager(tmp_path)

    try:
        with DuckDBUnitOfWork(
            manager,
            repository_factory,
        ) as uow:
            uow.collections.create_table()
            uow.collections.insert(100)

        assert manager.transaction_active is False

        connection = manager._connection

        assert connection is not None

        result = connection.execute(
            "SELECT value FROM uow_probe"
        ).fetchall()

        assert result == [(100,)]

    finally:
        manager.close()


def test_uow_rolls_back_when_context_finishes_with_exception(
    tmp_path,
) -> None:
    manager = create_initialized_manager(tmp_path)

    try:
        with pytest.raises(ValueError, match="Falha simulada"):
            with DuckDBUnitOfWork(
                manager,
                repository_factory,
            ) as uow:
                uow.collections.create_table()
                uow.collections.insert(100)

                raise ValueError("Falha simulada")

        assert manager.transaction_active is False

        connection = manager._connection

        assert connection is not None

        result = connection.execute(
            """
            SELECT COUNT(*)
            FROM information_schema.tables
            WHERE table_name = 'uow_probe'
            """
        ).fetchone()

        assert result == (0,)

    finally:
        manager.close()


def test_uow_supports_explicit_commit(tmp_path) -> None:
    manager = create_initialized_manager(tmp_path)

    try:
        with DuckDBUnitOfWork(
            manager,
            repository_factory,
        ) as uow:
            uow.collections.create_table()
            uow.collections.insert(200)

            uow.commit()

        assert manager.transaction_active is False

        connection = manager._connection

        assert connection is not None

        result = connection.execute(
            "SELECT value FROM uow_probe"
        ).fetchall()

        assert result == [(200,)]

    finally:
        manager.close()


def test_uow_supports_explicit_rollback(tmp_path) -> None:
    manager = create_initialized_manager(tmp_path)

    try:
        with DuckDBUnitOfWork(
            manager,
            repository_factory,
        ) as uow:
            uow.collections.create_table()
            uow.collections.insert(300)

            uow.rollback()

        assert manager.transaction_active is False

        connection = manager._connection

        assert connection is not None

        result = connection.execute(
            """
            SELECT COUNT(*)
            FROM information_schema.tables
            WHERE table_name = 'uow_probe'
            """
        ).fetchone()

        assert result == (0,)

    finally:
        manager.close()


def test_uow_rejects_repository_access_outside_context(
    tmp_path,
) -> None:
    manager = create_initialized_manager(tmp_path)

    try:
        uow = DuckDBUnitOfWork(
            manager,
            repository_factory,
        )

        with pytest.raises(PersistenceTransactionError):
            _ = uow.collections

        with pytest.raises(PersistenceTransactionError):
            _ = uow.status_events

    finally:
        manager.close()


def test_uow_exposes_all_repository_interfaces_inside_context(
    tmp_path,
) -> None:
    manager = create_initialized_manager(tmp_path)

    try:
        with DuckDBUnitOfWork(
            manager,
            repository_factory,
        ) as uow:
            assert uow.raw_payloads is not None
            assert uow.sources is not None
            assert uow.evidences is not None
            assert uow.provenances is not None
            assert uow.collections is not None
            assert uow.observations is not None
            assert uow.quality_assessments is not None
            assert uow.status_events is not None

    finally:
        manager.close()


def test_uow_rejects_nested_unit_of_work(tmp_path) -> None:
    manager = create_initialized_manager(tmp_path)

    try:
        with DuckDBUnitOfWork(
            manager,
            repository_factory,
        ):
            with pytest.raises(PersistenceTransactionError):
                with DuckDBUnitOfWork(
                    manager,
                    repository_factory,
                ):
                    pass

        assert manager.transaction_active is False

    finally:
        manager.close()


def test_uow_rolls_back_when_repository_factory_fails(
    tmp_path,
) -> None:
    manager = create_initialized_manager(tmp_path)

    def failing_factory(
        connection: duckdb.DuckDBPyConnection,
    ) -> DuckDBRepositoryBundle:
        connection.execute(
            """
            CREATE TABLE factory_probe (
                value INTEGER NOT NULL
            )
            """
        )

        raise RuntimeError(
            "Falha na construção dos repositórios"
        )

    try:
        with pytest.raises(
            RuntimeError,
            match="Falha na construção dos repositórios",
        ):
            with DuckDBUnitOfWork(
                manager,
                failing_factory,
            ):
                pass

        assert manager.transaction_active is False

        connection = manager._connection

        assert connection is not None

        result = connection.execute(
            """
            SELECT COUNT(*)
            FROM information_schema.tables
            WHERE table_name = 'factory_probe'
            """
        ).fetchone()

        assert result == (0,)

    finally:
        manager.close()


def test_uow_cannot_be_reused_after_completion(tmp_path) -> None:
    manager = create_initialized_manager(tmp_path)

    try:
        uow = DuckDBUnitOfWork(
            manager,
            repository_factory,
        )

        with uow:
            pass

        with pytest.raises(PersistenceTransactionError):
            with uow:
                pass

    finally:
        manager.close()
