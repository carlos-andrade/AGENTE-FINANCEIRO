"""Testes de criação, integridade e versionamento do schema DuckDB."""

from pathlib import Path
from uuid import uuid4

import duckdb
import pytest

from agente_financeiro.data.persistence.duckdb.migrations.runner import (
    Migration,
    MigrationError,
    apply_migrations,
)


@pytest.fixture
def connection():
    """Disponibiliza banco DuckDB isolado em memória."""

    database = duckdb.connect(":memory:")

    try:
        yield database
    finally:
        database.close()


def test_initial_migration_is_applied(connection) -> None:
    versions = apply_migrations(connection)

    assert versions == (1,)


def test_migration_creates_expected_tables(connection) -> None:
    apply_migrations(connection)

    rows = connection.execute(
        """
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'main'
        """
    ).fetchall()

    tables = {row[0] for row in rows}

    expected = {
        "schema_migrations",
        "source_references",
        "raw_payloads",
        "evidence_records",
        "provenance_records",
        "provenance_evidence",
        "provenance_parents",
        "collection_runs",
        "collection_status_events",
        "ohlcv_observations",
        "quality_assessments",
        "quality_findings",
    }

    assert expected.issubset(tables)


def test_second_execution_does_not_repeat_migration(connection) -> None:
    first = apply_migrations(connection)
    second = apply_migrations(connection)

    assert first == (1,)
    assert second == ()


def test_migration_history_contains_checksum(connection) -> None:
    apply_migrations(connection)

    row = connection.execute(
        """
        SELECT version, name, checksum_sha256
        FROM schema_migrations
        WHERE version = 1
        """
    ).fetchone()

    assert row is not None
    assert row[0] == 1
    assert row[1] == "initial_auditable_persistence_schema"
    assert len(row[2]) == 64


def test_modified_applied_migration_is_rejected(connection) -> None:
    apply_migrations(connection)

    connection.execute(
        """
        UPDATE schema_migrations
        SET checksum_sha256 = ?
        WHERE version = 1
        """,
        ["0" * 64],
    )

    with pytest.raises(MigrationError, match="conteúdo"):
        apply_migrations(connection)


def test_unknown_applied_migration_is_rejected(connection) -> None:
    apply_migrations(connection)

    connection.execute(
        """
        INSERT INTO schema_migrations (
            version,
            name,
            checksum_sha256
        )
        VALUES (?, ?, ?)
        """,
        [2, "unknown_migration", "a" * 64],
    )

    with pytest.raises(MigrationError, match="desconhecidas"):
        apply_migrations(connection)


def test_migration_failure_rolls_back_ddl(connection) -> None:
    def failing_migration(database: duckdb.DuckDBPyConnection) -> None:
        database.execute(
            """
            CREATE TABLE temporary_migration_table (
                id INTEGER PRIMARY KEY
            )
            """
        )

        raise RuntimeError("Falha intencional de teste.")

    migration = Migration(
        version=1,
        name="failing_test_migration",
        source_path=Path(__file__).resolve(),
        apply=failing_migration,
    )

    with pytest.raises(MigrationError, match="Falha ao aplicar"):
        apply_migrations(connection, (migration,))

    rows = connection.execute(
        """
        SELECT table_name
        FROM information_schema.tables
        WHERE table_name = 'temporary_migration_table'
        """
    ).fetchall()

    assert rows == []

    history = connection.execute(
        """
        SELECT COUNT(*)
        FROM schema_migrations
        WHERE version = 1
        """
    ).fetchone()

    assert history is not None
    assert history[0] == 0


def test_migration_rejects_version_gap(connection) -> None:
    migration = Migration(
        version=2,
        name="invalid_version",
        source_path=Path(__file__).resolve(),
        apply=lambda database: None,
    )

    with pytest.raises(MigrationError, match="lacunas"):
        apply_migrations(connection, (migration,))


def test_migration_rejects_duplicate_versions(connection) -> None:
    source = Path(__file__).resolve()

    migrations = (
        Migration(
            version=1,
            name="first",
            source_path=source,
            apply=lambda database: None,
        ),
        Migration(
            version=1,
            name="second",
            source_path=source,
            apply=lambda database: None,
        ),
    )

    with pytest.raises(MigrationError, match="duplicadas"):
        apply_migrations(connection, migrations)


def test_evidence_rejects_nonexistent_source(connection) -> None:
    apply_migrations(connection)

    with pytest.raises(duckdb.ConstraintException):
        connection.execute(
            """
            INSERT INTO evidence_records (
                evidence_id,
                source_id,
                evidence_type,
                title
            )
            VALUES (?, ?, ?, ?)
            """,
            [
                str(uuid4()),
                str(uuid4()),
                "API_RESPONSE",
                "Evidência sem fonte cadastrada",
            ],
        )


def test_ohlcv_rejects_invalid_price_relationship(connection) -> None:
    apply_migrations(connection)

    source_id = uuid4()
    evidence_id = uuid4()
    provenance_id = uuid4()
    collection_id = uuid4()
    payload_hash = "a" * 64

    connection.execute(
        """
        INSERT INTO source_references (
            source_id,
            namespace,
            name,
            tier,
            is_active
        )
        VALUES (?, ?, ?, ?, ?)
        """,
        [str(source_id), "test", "Fonte de teste", "internal", True],
    )

    connection.execute(
        """
        INSERT INTO raw_payloads (
            payload_sha256,
            storage_uri,
            media_type,
            byte_size,
            created_at
        )
        VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
        """,
        [
            payload_hash,
            "file:///tmp/test.payload",
            "application/json",
            10,
        ],
    )

    connection.execute(
        """
        INSERT INTO evidence_records (
            evidence_id,
            source_id,
            evidence_type,
            title
        )
        VALUES (?, ?, ?, ?)
        """,
        [
            str(evidence_id),
            str(source_id),
            "API_RESPONSE",
            "Evidência de teste",
        ],
    )

    connection.execute(
        """
        INSERT INTO provenance_records (
            provenance_id,
            source_id,
            ingestion_method,
            received_at,
            payload_sha256
        )
        VALUES (?, ?, ?, CURRENT_TIMESTAMP, ?)
        """,
        [
            str(provenance_id),
            str(source_id),
            "API",
            payload_hash,
        ],
    )

    connection.execute(
        """
        INSERT INTO collection_runs (
            collection_id,
            source_id,
            evidence_id,
            provenance_id,
            payload_sha256,
            request_uri,
            symbol,
            interval,
            price_basis,
            parser_version,
            requested_at,
            received_at,
            status
        )
        VALUES (
            ?, ?, ?, ?, ?,
            'https://example.com/data',
            'PETR4',
            '1d',
            'adjusted',
            '1.0.0',
            CURRENT_TIMESTAMP,
            CURRENT_TIMESTAMP,
            'received'
        )
        """,
        [
            str(collection_id),
            str(source_id),
            str(evidence_id),
            str(provenance_id),
            payload_hash,
        ],
    )

    with pytest.raises(duckdb.ConstraintException):
        connection.execute(
            """
            INSERT INTO ohlcv_observations (
                observation_id,
                collection_id,
                symbol,
                trading_date,
                open,
                high,
                low,
                close,
                volume,
                price_basis,
                ordinal
            )
            VALUES (
                ?, ?, 'PETR4', DATE '2026-12-28',
                35.10, 34.00, 34.90, 35.80,
                1000, 'adjusted', 0
            )
            """,
            [
                str(uuid4()),
                str(collection_id),
            ],
        )
