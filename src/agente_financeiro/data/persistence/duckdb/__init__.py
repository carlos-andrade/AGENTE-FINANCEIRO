"""Infraestrutura DuckDB da camada de persistência."""

from agente_financeiro.data.persistence.duckdb.connection import (
    DuckDBConnectionManager,
)
from agente_financeiro.data.persistence.duckdb.migrations.runner import (
    Migration,
    MigrationError,
    apply_migrations,
)

__all__ = [
    "DuckDBConnectionManager",
    "Migration",
    "MigrationError",
    "apply_migrations",
]
