"""Repositórios de persistência implementados sobre DuckDB."""

from agente_financeiro.data.persistence.duckdb.repositories.collections import (
    DuckDBCollectionRepository,
    DuckDBCollectionStatusEventRepository,
    DuckDBObservationRepository,
    DuckDBQualityAssessmentRepository,
)
from agente_financeiro.data.persistence.duckdb.repositories.evidence import (
    DuckDBEvidenceRepository,
    DuckDBProvenanceRepository,
    DuckDBSourceRepository,
)
from agente_financeiro.data.persistence.duckdb.repositories.raw_payload import (
    DuckDBRawPayloadRepository,
)

__all__ = [
    "DuckDBCollectionRepository",
    "DuckDBCollectionStatusEventRepository",
    "DuckDBEvidenceRepository",
    "DuckDBObservationRepository",
    "DuckDBProvenanceRepository",
    "DuckDBQualityAssessmentRepository",
    "DuckDBRawPayloadRepository",
    "DuckDBSourceRepository",
]
