"""Infraestrutura DuckDB da camada de persistência."""

from agente_financeiro.data.persistence.duckdb.connection import (
    DuckDBConnectionManager,
)
from agente_financeiro.data.persistence.duckdb.migrations.runner import (
    Migration,
    MigrationError,
    apply_migrations,
)
from agente_financeiro.data.persistence.duckdb.unit_of_work import (
    DuckDBRepositoryBundle,
    DuckDBUnitOfWork,
)

__all__ = [
    "DuckDBConnectionManager",
    "DuckDBRepositoryBundle",
    "DuckDBUnitOfWork",
    "Migration",
    "MigrationError",
    "apply_migrations",
]
