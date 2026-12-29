
"""Repositórios de persistência implementados sobre DuckDB."""

from agente_financeiro.data.persistence.duckdb.repositories.evidence import (
    DuckDBEvidenceRepository,
    DuckDBProvenanceRepository,
    DuckDBSourceRepository,
)
from agente_financeiro.data.persistence.duckdb.repositories.raw_payload import (
    DuckDBRawPayloadRepository,
)

__all__ = [
    "DuckDBEvidenceRepository",
    "DuckDBProvenanceRepository",
    "DuckDBRawPayloadRepository",
    "DuckDBSourceRepository",
]
