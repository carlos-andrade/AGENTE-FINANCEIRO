"""Infraestrutura DuckDB da camada de persistência."""

from agente_financeiro.data.persistence.duckdb.connection import (
    DuckDBConnectionManager,
)
from agente_financeiro.data.persistence.duckdb.factory import (
    create_duckdb_repository_bundle,
)
from agente_financeiro.data.persistence.duckdb.migrations.runner import (
    Migration,
    MigrationError,
    apply_migrations,
)
from agente_financeiro.data.persistence.duckdb.repositories import (
    DuckDBCollectionRepository,
    DuckDBCollectionStatusEventRepository,
    DuckDBEvidenceRepository,
    DuckDBObservationRepository,
    DuckDBProvenanceRepository,
    DuckDBQualityAssessmentRepository,
    DuckDBRawPayloadRepository,
    DuckDBSourceRepository,
)
from agente_financeiro.data.persistence.duckdb.unit_of_work import (
    DuckDBRepositoryBundle,
    DuckDBUnitOfWork,
)

__all__ = [
    "DuckDBCollectionRepository",
    "DuckDBCollectionStatusEventRepository",
    "DuckDBConnectionManager",
    "DuckDBEvidenceRepository",
    "DuckDBObservationRepository",
    "DuckDBProvenanceRepository",
    "DuckDBQualityAssessmentRepository",
    "DuckDBRawPayloadRepository",
    "DuckDBRepositoryBundle",
    "DuckDBSourceRepository",
    "DuckDBUnitOfWork",
    "Migration",
    "MigrationError",
    "apply_migrations",
    "create_duckdb_repository_bundle",
]
