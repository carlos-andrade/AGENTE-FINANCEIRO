
"""Execução controlada e verificável de migrations DuckDB."""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

import duckdb


class MigrationError(RuntimeError):
    """Erro de integridade ou execução do controle de migrations."""


@dataclass(frozen=True, slots=True)
class Migration:
    """Define uma migration imutável."""

    version: int
    name: str
    source_path: Path
    apply: Callable[[duckdb.DuckDBPyConnection], None]


def _migration_checksum(migration: Migration) -> str:
    """Calcula o SHA-256 do arquivo original da migration."""

    try:
        content = migration.source_path.read_bytes()
    except OSError as exc:
        raise MigrationError(
            f"Não foi possível ler a migration {migration.name}."
        ) from exc

    return hashlib.sha256(content).hexdigest()


def _validate_migration_set(
    migrations: Sequence[Migration],
) -> tuple[Migration, ...]:
    """Valida a sequência e a identidade das migrations."""

    ordered = tuple(sorted(migrations, key=lambda item: item.version))

    versions = [item.version for item in ordered]
    names = [item.name for item in ordered]

    if any(version < 1 for version in versions):
        raise MigrationError(
            "A versão de uma migration deve ser maior que zero."
        )

    if len(versions) != len(set(versions)):
        raise MigrationError(
            "Existem versões de migration duplicadas."
        )

    if len(names) != len(set(names)):
        raise MigrationError(
            "Existem nomes de migration duplicados."
        )

    expected_versions = list(range(1, len(ordered) + 1))

    if versions != expected_versions:
        raise MigrationError(
            "A sequência de migrations deve começar em 1 "
            "e não pode possuir lacunas."
        )

    for migration in ordered:
        if not migration.name.strip():
            raise MigrationError(
                "Uma migration não pode possuir nome vazio."
            )

        if not migration.source_path.is_file():
            raise MigrationError(
                f"Arquivo da migration inexistente: {migration.name}."
            )

    return ordered


def _create_migration_table(
    connection: duckdb.DuckDBPyConnection,
) -> None:
    """Cria a tabela de controle sem alterar registros existentes."""

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version BIGINT PRIMARY KEY,
            name VARCHAR NOT NULL UNIQUE,
            checksum_sha256 VARCHAR NOT NULL,
            applied_at TIMESTAMPTZ NOT NULL
                DEFAULT CURRENT_TIMESTAMP,

            CHECK (version > 0),
            CHECK (length(checksum_sha256) = 64)
        )
        """
    )


def _read_applied_migrations(
    connection: duckdb.DuckDBPyConnection,
) -> dict[int, tuple[str, str]]:
    """Retorna versão, nome e checksum das migrations aplicadas."""

    rows = connection.execute(
        """
        SELECT version, name, checksum_sha256
        FROM schema_migrations
        ORDER BY version
        """
    ).fetchall()

    return {
        int(version): (str(name), str(checksum))
        for version, name, checksum in rows
    }


def apply_migrations(
    connection: duckdb.DuckDBPyConnection,
    migrations: Sequence[Migration] | None = None,
) -> tuple[int, ...]:
    """Aplica migrations pendentes e valida as já executadas.

    Cada migration possui sua própria transação.

    Uma migration aplicada nunca poderá ser modificada sem que
    o sistema detecte a divergência de checksum.
    """

    if migrations is None:
        from .versions.v0001_initial_schema import (
            MIGRATION as initial_migration,
        )
        from .versions.v0002_schema_alignment import (
            MIGRATION as alignment_migration,
        )

        migrations = (
            initial_migration,
            alignment_migration,
        )

    ordered = _validate_migration_set(migrations)

    try:
        _create_migration_table(connection)
    except duckdb.Error as exc:
        raise MigrationError(
            "Não foi possível inicializar o controle de migrations."
        ) from exc

    applied = _read_applied_migrations(connection)

    known_versions = {migration.version for migration in ordered}

    unknown_versions = set(applied) - known_versions

    if unknown_versions:
        raise MigrationError(
            "O banco contém versões de migration desconhecidas: "
            f"{sorted(unknown_versions)}."
        )

    newly_applied: list[int] = []

    for migration in ordered:
        checksum = _migration_checksum(migration)

        existing = applied.get(migration.version)

        if existing is not None:
            existing_name, existing_checksum = existing

            if existing_name != migration.name:
                raise MigrationError(
                    "O nome de uma migration aplicada foi alterado: "
                    f"versão {migration.version}."
                )

            if existing_checksum != checksum:
                raise MigrationError(
                    "O conteúdo de uma migration aplicada foi alterado: "
                    f"versão {migration.version}."
                )

            continue

        try:
            connection.execute("BEGIN TRANSACTION")

            migration.apply(connection)

            connection.execute(
                """
                INSERT INTO schema_migrations (
                    version,
                    name,
                    checksum_sha256
                )
                VALUES (?, ?, ?)
                """,
                [
                    migration.version,
                    migration.name,
                    checksum,
                ],
            )

            connection.execute("COMMIT")

        except BaseException as exc:
            try:
                connection.execute("ROLLBACK")
            except duckdb.Error:
                pass

            if isinstance(exc, MigrationError):
                raise

            raise MigrationError(
                "Falha ao aplicar migration "
                f"{migration.version}: {migration.name}."
            ) from exc

        newly_applied.append(migration.version)

    return tuple(newly_applied)
