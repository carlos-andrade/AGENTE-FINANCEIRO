"""Factory de produção dos repositórios DuckDB."""

from __future__ import annotations

import duckdb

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
from agente_financeiro.data.persistence.duckdb.unit_of_work import (
    DuckDBRepositoryBundle,
)


def create_duckdb_repository_bundle(
    connection: duckdb.DuckDBPyConnection,
) -> DuckDBRepositoryBundle:
    """Constrói os oito repositórios sobre a mesma conexão."""

    return DuckDBRepositoryBundle(
        raw_payloads=DuckDBRawPayloadRepository(connection),
        sources=DuckDBSourceRepository(connection),
        evidences=DuckDBEvidenceRepository(connection),
        provenances=DuckDBProvenanceRepository(connection),
        collections=DuckDBCollectionRepository(connection),
        status_events=DuckDBCollectionStatusEventRepository(connection),
        observations=DuckDBObservationRepository(connection),
        quality_assessments=DuckDBQualityAssessmentRepository(connection),
    )
