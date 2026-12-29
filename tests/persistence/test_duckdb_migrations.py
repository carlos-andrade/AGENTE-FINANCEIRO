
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
from agente_financeiro.data.persistence.duckdb.migrations.versions.v0001_initial_schema import (
    MIGRATION as INITIAL_MIGRATION,
)


@pytest.fixture
def connection():
    """Disponibiliza banco DuckDB isolado em memória."""

    database = duckdb.connect(":memory:")

    try:
        yield database
    finally:
        database.close()


def insert_source(
    connection: duckdb.DuckDBPyConnection,
    *,
    namespace: str = "test",
) -> object:
    """Insere e retorna o identificador de uma fonte válida."""

    source_id = uuid4()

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
        [
            str(source_id),
            namespace,
            "Fonte de teste",
            "internal",
            True,
        ],
    )

    return source_id


def insert_provenance(
    connection: duckdb.DuckDBPyConnection,
    *,
    source_id: object,
    transformation_name: str | None = None,
    transformation_version: str | None = None,
) -> object:
    """Insere um registro de proveniência válido na V0001."""

    provenance_id = uuid4()

    connection.execute(
        """
        INSERT INTO provenance_records (
            provenance_id,
            source_id,
            ingestion_method,
            received_at,
            transformation_name,
            transformation_version
        )
        VALUES (?, ?, ?, CURRENT_TIMESTAMP, ?, ?)
        """,
        [
            str(provenance_id),
            str(source_id),
            "API",
            transformation_name,
            transformation_version,
        ],
    )

    return provenance_id


def test_initial_migration_is_applied(
    connection: duckdb.DuckDBPyConnection,
) -> None:
    """Aplica V0001 e V0002 na inicialização."""

    versions = apply_migrations(connection)

    assert versions == (1, 2)


def test_migration_creates_expected_tables(
    connection: duckdb.DuckDBPyConnection,
) -> None:
    """Verifica todas as tabelas previstas no schema."""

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
        "provenance_transformations",
        "provenance_evidence",
        "provenance_parents",
        "collection_runs",
        "collection_status_events",
        "ohlcv_observations",
        "quality_assessments",
        "quality_findings",
    }

    assert expected.issubset(tables)


def test_second_execution_does_not_repeat_migration(
    connection: duckdb.DuckDBPyConnection,
) -> None:
    """A segunda execução não reaplica migrations."""

    first = apply_migrations(connection)
    second = apply_migrations(connection)

    assert first == (1, 2)
    assert second == ()


def test_migration_history_contains_checksums(
    connection: duckdb.DuckDBPyConnection,
) -> None:
    """Verifica histórico e checksum das duas migrations."""

    apply_migrations(connection)

    rows = connection.execute(
        """
        SELECT version, name, checksum_sha256
        FROM schema_migrations
        ORDER BY version
        """
    ).fetchall()

    assert len(rows) == 2

    assert rows[0][0] == 1
    assert rows[0][1] == "initial_auditable_persistence_schema"
    assert len(rows[0][2]) == 64

    assert rows[1][0] == 2
    assert rows[1][1] == "provenance_transformation_schema_alignment"
    assert len(rows[1][2]) == 64


def test_modified_applied_migration_is_rejected(
    connection: duckdb.DuckDBPyConnection,
) -> None:
    """Rejeita alteração de checksum de migration aplicada."""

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


def test_unknown_applied_migration_is_rejected(
    connection: duckdb.DuckDBPyConnection,
) -> None:
    """Rejeita versões registradas que não existem no código."""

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
        [3, "unknown_migration", "a" * 64],
    )

    with pytest.raises(MigrationError, match="desconhecidas"):
        apply_migrations(connection)


def test_migration_failure_rolls_back_ddl(
    connection: duckdb.DuckDBPyConnection,
) -> None:
    """Uma migration com falha não deixa DDL parcialmente aplicado."""

    def failing_migration(
        database: duckdb.DuckDBPyConnection,
    ) -> None:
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


def test_migration_rejects_version_gap(
    connection: duckdb.DuckDBPyConnection,
) -> None:
    """Rejeita sequência de migrations com lacuna."""

    migration = Migration(
        version=2,
        name="invalid_version",
        source_path=Path(__file__).resolve(),
        apply=lambda database: None,
    )

    with pytest.raises(MigrationError, match="lacunas"):
        apply_migrations(connection, (migration,))


def test_migration_rejects_duplicate_versions(
    connection: duckdb.DuckDBPyConnection,
) -> None:
    """Rejeita migrations com versões duplicadas."""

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


def test_evidence_rejects_nonexistent_source(
    connection: duckdb.DuckDBPyConnection,
) -> None:
    """Impede evidência vinculada a fonte inexistente."""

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


def test_ohlcv_rejects_invalid_price_relationship(
    connection: duckdb.DuckDBPyConnection,
) -> None:
    """Rejeita OHLC com high inferior a low."""

    apply_migrations(connection)

    source_id = insert_source(connection)
    evidence_id = uuid4()
    provenance_id = uuid4()
    collection_id = uuid4()
    payload_hash = "a" * 64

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
        INSERT INTO provenance_evidence (
            source_id,
            provenance_id,
            evidence_id
        )
        VALUES (?, ?, ?)
        """,
        [
            str(source_id),
            str(provenance_id),
            str(evidence_id),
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


def test_v2_preserves_legacy_transformation_metadata(
    connection: duckdb.DuckDBPyConnection,
) -> None:
    """V0002 preserva metadados existentes na nova estrutura."""

    apply_migrations(
        connection,
        (INITIAL_MIGRATION,),
    )

    source_id = insert_source(
        connection,
        namespace="legacy",
    )

    provenance_id = insert_provenance(
        connection,
        source_id=source_id,
        transformation_name="legacy-parser",
        transformation_version="1.0.0",
    )

    versions = apply_migrations(connection)

    assert versions == (2,)

    migrated = connection.execute(
        """
        SELECT transformation_name, transformation_version
        FROM provenance_transformations
        WHERE provenance_id = ?
        """,
        [str(provenance_id)],
    ).fetchone()

    assert migrated == ("legacy-parser", "1.0.0")

    legacy = connection.execute(
        """
        SELECT transformation_name, transformation_version
        FROM provenance_records
        WHERE provenance_id = ?
        """,
        [str(provenance_id)],
    ).fetchone()

    assert legacy == ("legacy-parser", "1.0.0")


@pytest.mark.parametrize(
    ("transformation_name", "transformation_version"),
    [
        ("parser", None),
        (None, "2.0.0"),
        ("parser", "2.0.0"),
    ],
)
def test_v2_accepts_independent_transformation_fields(
    connection: duckdb.DuckDBPyConnection,
    transformation_name: str | None,
    transformation_version: str | None,
) -> None:
    """A nova tabela aceita os campos de transformação independentes."""

    apply_migrations(connection)

    source_id = insert_source(
        connection,
        namespace="transformation",
    )

    provenance_id = insert_provenance(
        connection,
        source_id=source_id,
    )

    connection.execute(
        """
        INSERT INTO provenance_transformations (
            provenance_id,
            transformation_name,
            transformation_version
        )
        VALUES (?, ?, ?)
        """,
        [
            str(provenance_id),
            transformation_name,
            transformation_version,
        ],
    )

    row = connection.execute(
        """
        SELECT transformation_name, transformation_version
        FROM provenance_transformations
        WHERE provenance_id = ?
        """,
        [str(provenance_id)],
    ).fetchone()

    assert row == (
        transformation_name,
        transformation_version,
    )


def test_v2_rejects_empty_transformation_metadata(
    connection: duckdb.DuckDBPyConnection,
) -> None:
    """A nova estrutura rejeita registro sem metadados de transformação."""

    apply_migrations(connection)

    source_id = insert_source(
        connection,
        namespace="empty-transformation",
    )

    provenance_id = insert_provenance(
        connection,
        source_id=source_id,
    )

    with pytest.raises(duckdb.ConstraintException):
        connection.execute(
            """
            INSERT INTO provenance_transformations (
                provenance_id,
                transformation_name,
                transformation_version
            )
            VALUES (?, NULL, NULL)
            """,
            [str(provenance_id)],
        )


def test_v2_rejects_nonexistent_provenance(
    connection: duckdb.DuckDBPyConnection,
) -> None:
    """A nova tabela respeita a FK para provenance_records."""

    apply_migrations(connection)

    with pytest.raises(duckdb.ConstraintException):
        connection.execute(
            """
            INSERT INTO provenance_transformations (
                provenance_id,
                transformation_name,
                transformation_version
            )
            VALUES (?, ?, ?)
            """,
            [
                str(uuid4()),
                "parser",
                "1.0.0",
            ],
        )


def test_v2_rejects_duplicate_provenance_transformation(
    connection: duckdb.DuckDBPyConnection,
) -> None:
    """Cada proveniência pode ter apenas um registro de transformação."""

    apply_migrations(connection)

    source_id = insert_source(
        connection,
        namespace="duplicate-transformation",
    )

    provenance_id = insert_provenance(
        connection,
        source_id=source_id,
    )

    connection.execute(
        """
        INSERT INTO provenance_transformations (
            provenance_id,
            transformation_name,
            transformation_version
        )
        VALUES (?, ?, ?)
        """,
        [
            str(provenance_id),
            "parser",
            "1.0.0",
        ],
    )

    with pytest.raises(duckdb.ConstraintException):
        connection.execute(
            """
            INSERT INTO provenance_transformations (
                provenance_id,
                transformation_name,
                transformation_version
            )
            VALUES (?, ?, ?)
            """,
            [
                str(provenance_id),
                "other-parser",
                "2.0.0",
            ],
        )


def test_v2_migration_is_atomic(
    connection: duckdb.DuckDBPyConnection,
) -> None:
    """Falha na V0002 não deixa a tabela ou histórico parcialmente criado."""

    apply_migrations(
        connection,
        (INITIAL_MIGRATION,),
    )

    def failing_alignment(
        database: duckdb.DuckDBPyConnection,
    ) -> None:
        database.execute(
            """
            CREATE TABLE temporary_alignment_table (
                id INTEGER PRIMARY KEY
            )
            """
        )

        raise RuntimeError("Falha intencional na V0002.")

    failing_migration = Migration(
        version=2,
        name="failing_alignment_test",
        source_path=Path(__file__).resolve(),
        apply=failing_alignment,
    )

    with pytest.raises(MigrationError, match="Falha ao aplicar"):
        apply_migrations(
            connection,
            (
                INITIAL_MIGRATION,
                failing_migration,
            ),
        )

    temporary_table = connection.execute(
        """
        SELECT COUNT(*)
        FROM information_schema.tables
        WHERE table_name = 'temporary_alignment_table'
        """
    ).fetchone()

    assert temporary_table is not None
    assert temporary_table[0] == 0

    history = connection.execute(
        """
        SELECT COUNT(*)
        FROM schema_migrations
        WHERE version = 2
        """
    ).fetchone()

    assert history is not None
    assert history[0] == 0

    transformation_table = connection.execute(
        """
        SELECT COUNT(*)
        FROM information_schema.tables
        WHERE table_name = 'provenance_transformations'
        """
    ).fetchone()

    assert transformation_table is not None
    assert transformation_table[0] == 0


def test_v2_preserves_provenance_foreign_key_relationships(
    connection: duckdb.DuckDBPyConnection,
) -> None:
    """A migration preserva os relacionamentos de proveniência."""

    apply_migrations(connection)

    source_id = insert_source(
        connection,
        namespace="relationship",
    )

    parent_id = insert_provenance(
        connection,
        source_id=source_id,
    )

    child_id = insert_provenance(
        connection,
        source_id=source_id,
    )

    connection.execute(
        """
        INSERT INTO provenance_parents (
            provenance_id,
            parent_provenance_id
        )
        VALUES (?, ?)
        """,
        [
            str(child_id),
            str(parent_id),
        ],
    )

    row = connection.execute(
        """
        SELECT provenance_id, parent_provenance_id
        FROM provenance_parents
        WHERE provenance_id = ?
        """,
        [str(child_id)],
    ).fetchone()

    assert row == (
        child_id,
        parent_id,
    )
