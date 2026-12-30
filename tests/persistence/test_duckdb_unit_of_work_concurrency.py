
"""Testes de concorrência da unidade de trabalho DuckDB."""

from __future__ import annotations

import threading
from pathlib import Path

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


def create_repository_bundle(
    connection: duckdb.DuckDBPyConnection,
) -> DuckDBRepositoryBundle:
    """Cria um bundle mínimo para testar o ciclo transacional."""

    return DuckDBRepositoryBundle(
        raw_payloads=object(),
        sources=object(),
        evidences=object(),
        provenances=object(),
        collections=object(),
        observations=object(),
        quality_assessments=object(),
        status_events=object(),
    )


def test_transactions_are_serialized_between_threads(
    tmp_path: Path,
) -> None:
    """A segunda thread só entra após a primeira finalizar."""

    manager = DuckDBConnectionManager(
        tmp_path / "concurrency.duckdb",
    )

    first_uow = DuckDBUnitOfWork(
        manager,
        create_repository_bundle,
    )

    second_attempting = threading.Event()
    second_entered = threading.Event()
    second_finished = threading.Event()

    worker_errors: list[BaseException] = []

    def second_worker() -> None:
        try:
            second_attempting.set()

            with DuckDBUnitOfWork(
                manager,
                create_repository_bundle,
            ):
                second_entered.set()

            second_finished.set()

        except BaseException as exc:
            worker_errors.append(exc)

    worker: threading.Thread | None = None

    try:
        with first_uow:
            assert manager.transaction_active

            worker = threading.Thread(
                target=second_worker,
                name="duckdb-uow-second-worker",
            )
            worker.start()

            assert second_attempting.wait(timeout=5)

            # A segunda thread não deve entrar enquanto a primeira
            # mantiver a transação aberta.
            assert not second_entered.wait(timeout=0.2)

        assert second_entered.wait(timeout=5)
        assert second_finished.wait(timeout=5)

        worker.join(timeout=5)

        assert not worker.is_alive()
        assert worker_errors == []
        assert not manager.transaction_active

    finally:
        if worker is not None and worker.is_alive():
            worker.join(timeout=5)

        manager.close()


def test_uow_rejects_commit_from_another_thread(
    tmp_path: Path,
) -> None:
    """Outra thread não pode finalizar a UOW proprietária."""

    manager = DuckDBConnectionManager(
        tmp_path / "thread_owner.duckdb",
    )

    uow = DuckDBUnitOfWork(
        manager,
        create_repository_bundle,
    )

    worker_errors: list[BaseException] = []

    def foreign_commit() -> None:
        try:
            uow.commit()
        except BaseException as exc:
            worker_errors.append(exc)

    worker: threading.Thread | None = None

    try:
        with uow:
            worker = threading.Thread(
                target=foreign_commit,
                name="duckdb-uow-foreign-commit",
            )
            worker.start()
            worker.join(timeout=5)

            assert not worker.is_alive()
            assert len(worker_errors) == 1
            assert isinstance(
                worker_errors[0],
                PersistenceTransactionError,
            )
            assert manager.transaction_active

        assert not manager.transaction_active

    finally:
        if worker is not None and worker.is_alive():
            worker.join(timeout=5)

        manager.close()


def test_uow_rejects_rollback_from_another_thread(
    tmp_path: Path,
) -> None:
    """Outra thread não pode reverter a UOW proprietária."""

    manager = DuckDBConnectionManager(
        tmp_path / "thread_owner_rollback.duckdb",
    )

    uow = DuckDBUnitOfWork(
        manager,
        create_repository_bundle,
    )

    worker_errors: list[BaseException] = []

    def foreign_rollback() -> None:
        try:
            uow.rollback()
        except BaseException as exc:
            worker_errors.append(exc)

    worker: threading.Thread | None = None

    try:
        with uow:
            worker = threading.Thread(
                target=foreign_rollback,
                name="duckdb-uow-foreign-rollback",
            )
            worker.start()
            worker.join(timeout=5)

            assert not worker.is_alive()
            assert len(worker_errors) == 1
            assert isinstance(
                worker_errors[0],
                PersistenceTransactionError,
            )
            assert manager.transaction_active

        assert not manager.transaction_active

    finally:
        if worker is not None and worker.is_alive():
            worker.join(timeout=5)

        manager.close()


def test_uow_connection_is_unavailable_after_commit(
    tmp_path: Path,
) -> None:
    """A UOW não disponibiliza a conexão após finalizar."""

    manager = DuckDBConnectionManager(
        tmp_path / "connection_lifecycle.duckdb",
    )

    uow = DuckDBUnitOfWork(
        manager,
        create_repository_bundle,
    )

    try:
        with uow:
            connection = uow.connection
            assert connection is not None

        with pytest.raises(PersistenceTransactionError):
            _ = uow.connection

        assert not manager.transaction_active

    finally:
        manager.close()


def test_uow_connection_is_unavailable_after_rollback(
    tmp_path: Path,
) -> None:
    """A UOW não disponibiliza a conexão após rollback explícito."""

    manager = DuckDBConnectionManager(
        tmp_path / "rollback_lifecycle.duckdb",
    )

    uow = DuckDBUnitOfWork(
        manager,
        create_repository_bundle,
    )

    try:
        with uow:
            assert uow.connection is not None
            uow.rollback()

        with pytest.raises(PersistenceTransactionError):
            _ = uow.connection

        assert not manager.transaction_active

    finally:
        manager.close()


def test_repository_access_is_rejected_from_another_thread(
    tmp_path: Path,
) -> None:
    """Acesso aos repositórios é restrito à thread proprietária."""

    manager = DuckDBConnectionManager(
        tmp_path / "repository_thread_owner.duckdb",
    )

    uow = DuckDBUnitOfWork(
        manager,
        create_repository_bundle,
    )

    worker_errors: list[BaseException] = []

    def foreign_access() -> None:
        try:
            _ = uow.status_events
        except BaseException as exc:
            worker_errors.append(exc)

    worker: threading.Thread | None = None

    try:
        with uow:
            worker = threading.Thread(
                target=foreign_access,
                name="duckdb-uow-foreign-repository-access",
            )
            worker.start()
            worker.join(timeout=5)

            assert not worker.is_alive()
            assert len(worker_errors) == 1
            assert isinstance(
                worker_errors[0],
                PersistenceTransactionError,
            )
            assert manager.transaction_active

        assert not manager.transaction_active

    finally:
        if worker is not None and worker.is_alive():
            worker.join(timeout=5)

        manager.close()
