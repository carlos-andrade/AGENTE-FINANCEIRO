"""Testes do gerenciamento de conexões DuckDB."""

import duckdb
import pytest

from agente_financeiro.data.persistence.exceptions import (
    PersistenceTransactionError,
)
from agente_financeiro.data.persistence.duckdb.connection import (
    DuckDBConnectionManager,
)


def test_manager_connection_is_lazy(tmp_path):
    database_path = tmp_path / "database.duckdb"

    manager = DuckDBConnectionManager(database_path)

    assert manager.is_open is False
    assert database_path.exists() is False

    manager.open()

    assert manager.is_open is True
    assert database_path.exists() is True

    manager.close()

    assert manager.is_open is False


def test_manager_initialize_applies_migrations(tmp_path):
    database_path = tmp_path / "database.duckdb"

    manager = DuckDBConnectionManager(database_path)

    applied = manager.initialize()

    assert applied == (1,)
    assert manager.is_open is True

    second_application = manager.initialize()

    assert second_application == ()

    manager.close()


def test_manager_reopens_persistent_database(tmp_path):
    database_path = tmp_path / "database.duckdb"

    manager = DuckDBConnectionManager(database_path)
    manager.initialize()

    manager.close()
    manager.open()

    connection = manager._connection

    assert connection is not None

    rows = connection.execute(
        """
        SELECT version
        FROM schema_migrations
        ORDER BY version
        """
    ).fetchall()

    assert rows == [(1,)]

    manager.close()


def test_manager_rejects_transaction_in_read_only_mode(tmp_path):
    database_path = tmp_path / "database.duckdb"

    writer = DuckDBConnectionManager(database_path)
    writer.initialize()
    writer.close()

    reader = DuckDBConnectionManager(
        database_path,
        read_only=True,
    )

    reader.open()

    with pytest.raises(PersistenceTransactionError):
        reader.begin_transaction()

    reader.close()


def test_manager_rejects_close_during_active_transaction(tmp_path):
    database_path = tmp_path / "database.duckdb"

    manager = DuckDBConnectionManager(database_path)
    manager.initialize()

    manager.begin_transaction()

    with pytest.raises(PersistenceTransactionError):
        manager.close()

    manager.finish_transaction(commit=False)
    manager.close()


def test_manager_rejects_nested_transaction(tmp_path):
    database_path = tmp_path / "database.duckdb"

    manager = DuckDBConnectionManager(database_path)
    manager.initialize()

    manager.begin_transaction()

    with pytest.raises(PersistenceTransactionError):
        manager.begin_transaction()

    assert manager.transaction_active is True

    manager.finish_transaction(commit=False)
    manager.close()


def test_manager_transaction_is_rolled_back_when_requested(tmp_path):
    database_path = tmp_path / "database.duckdb"

    manager = DuckDBConnectionManager(database_path)
    manager.initialize()

    connection = manager.begin_transaction()

    connection.execute(
        """
        CREATE TABLE transaction_probe (
            value INTEGER NOT NULL
        )
        """
    )

    manager.finish_transaction(commit=False)

    assert manager.transaction_active is False

    connection = manager._connection

    assert connection is not None

    result = connection.execute(
        """
        SELECT COUNT(*)
        FROM information_schema.tables
        WHERE table_name = 'transaction_probe'
        """
    ).fetchone()

    assert result == (0,)

    manager.close()


def test_manager_transaction_commit_persists_changes(tmp_path):
    database_path = tmp_path / "database.duckdb"

    manager = DuckDBConnectionManager(database_path)
    manager.initialize()

    connection = manager.begin_transaction()

    connection.execute(
        """
        CREATE TABLE transaction_probe (
            value INTEGER NOT NULL
        )
        """
    )

    connection.execute(
        "INSERT INTO transaction_probe VALUES (42)"
    )

    manager.finish_transaction(commit=True)

    connection = manager._connection

    assert connection is not None

    result = connection.execute(
        "SELECT value FROM transaction_probe"
    ).fetchone()

    assert result == (42,)

    manager.close()
