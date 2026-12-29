
"""Repositórios DuckDB para fontes, evidências e proveniência."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

import duckdb

from agente_financeiro.core.evidence import (
    EvidenceRecord,
    ProvenanceRecord,
    SourceReference,
)
from agente_financeiro.data.persistence.exceptions import (
    PersistenceTransactionError,
)


def _parse_datetime(value: str | None) -> datetime | None:
    """Converte timestamp textual do DuckDB para datetime."""

    if value is None:
        return None

    normalized = value.replace(" ", "T", 1)

    if normalized.endswith("+00"):
        normalized += ":00"

    return datetime.fromisoformat(normalized)


class DuckDBSourceRepository:
    """Persistência de fontes de informação."""

    def __init__(
        self,
        connection: duckdb.DuckDBPyConnection,
    ) -> None:
        self._connection = connection

    def add(self, source: SourceReference) -> None:
        if not isinstance(source, SourceReference):
            raise TypeError("source deve ser SourceReference.")

        existing = self.get(source.source_id)

        if existing is not None:
            if existing != source:
                raise PersistenceTransactionError(
                    "A fonte já existe com dados divergentes."
                )
            return

        try:
            self._connection.execute(
                """
                INSERT INTO source_references (
                    source_id,
                    namespace,
                    name,
                    publisher,
                    tier,
                    base_uri,
                    terms_uri,
                    license_reference,
                    is_active,
                    description
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    source.source_id,
                    source.namespace,
                    source.name,
                    source.publisher,
                    source.tier.value,
                    str(source.base_uri) if source.base_uri else None,
                    str(source.terms_uri) if source.terms_uri else None,
                    source.license_reference,
                    source.is_active,
                    source.description,
                ],
            )
        except duckdb.Error as exc:
            raise PersistenceTransactionError(
                "Falha ao persistir a fonte."
            ) from exc

    def get(self, source_id: UUID) -> SourceReference | None:
        try:
            row = self._connection.execute(
                """
                SELECT
                    source_id,
                    namespace,
                    name,
                    publisher,
                    tier,
                    base_uri,
                    terms_uri,
                    license_reference,
                    is_active,
                    description
                FROM source_references
                WHERE source_id = ?
                """,
                [source_id],
            ).fetchone()
        except duckdb.Error as exc:
            raise PersistenceTransactionError(
                "Falha ao consultar a fonte."
            ) from exc

        if row is None:
            return None

        return SourceReference.model_validate(
            {
                "source_id": row[0],
                "namespace": row[1],
                "name": row[2],
                "publisher": row[3],
                "tier": row[4],
                "base_uri": row[5],
                "terms_uri": row[6],
                "license_reference": row[7],
                "is_active": row[8],
                "description": row[9],
            }
        )


class DuckDBEvidenceRepository:
    """Persistência de evidências documentais e técnicas."""

    def __init__(
        self,
        connection: duckdb.DuckDBPyConnection,
    ) -> None:
        self._connection = connection

    def add(self, evidence: EvidenceRecord) -> None:
        if not isinstance(evidence, EvidenceRecord):
            raise TypeError("evidence deve ser EvidenceRecord.")

        existing = self.get(evidence.evidence_id)

        if existing is not None:
            if existing != evidence:
                raise PersistenceTransactionError(
                    "A evidência já existe com dados divergentes."
                )
            return

        try:
            self._connection.execute(
                """
                INSERT INTO evidence_records (
                    evidence_id,
                    source_id,
                    evidence_type,
                    title,
                    reference_uri,
                    source_record_id,
                    content_sha256,
                    description
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    evidence.evidence_id,
                    evidence.source_id,
                    evidence.evidence_type.value,
                    evidence.title,
                    (
                        str(evidence.reference_uri)
                        if evidence.reference_uri
                        else None
                    ),
                    evidence.source_record_id,
                    evidence.content_sha256,
                    evidence.description,
                ],
            )
        except duckdb.Error as exc:
            raise PersistenceTransactionError(
                "Falha ao persistir a evidência."
            ) from exc

    def get(self, evidence_id: UUID) -> EvidenceRecord | None:
        try:
            row = self._connection.execute(
                """
                SELECT
                    evidence_id,
                    source_id,
                    evidence_type,
                    title,
                    reference_uri,
                    source_record_id,
                    content_sha256,
                    description
                FROM evidence_records
                WHERE evidence_id = ?
                """,
                [evidence_id],
            ).fetchone()
        except duckdb.Error as exc:
            raise PersistenceTransactionError(
                "Falha ao consultar a evidência."
            ) from exc

        if row is None:
            return None

        return EvidenceRecord.model_validate(
            {
                "evidence_id": row[0],
                "source_id": row[1],
                "evidence_type": row[2],
                "title": row[3],
                "reference_uri": row[4],
                "source_record_id": row[5],
                "content_sha256": row[6],
                "description": row[7],
            }
        )


class DuckDBProvenanceRepository:
    """Persistência de registros e relacionamentos de proveniência."""

    def __init__(
        self,
        connection: duckdb.DuckDBPyConnection,
    ) -> None:
        self._connection = connection

    def add(self, provenance: ProvenanceRecord) -> None:
        if not isinstance(provenance, ProvenanceRecord):
            raise TypeError(
                "provenance deve ser ProvenanceRecord."
            )

        existing = self.get(provenance.provenance_id)

        if existing is not None:
            if existing != provenance:
                raise PersistenceTransactionError(
                    "A proveniência já existe com dados divergentes."
                )
            return

        try:
            self._connection.execute(
                """
                INSERT INTO provenance_records (
                    provenance_id,
                    source_id,
                    ingestion_method,
                    received_at,
                    source_published_at,
                    source_effective_at,
                    request_uri,
                    payload_sha256,
                    transformation_name,
                    transformation_version
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL)
                """,
                [
                    provenance.provenance_id,
                    provenance.source_id,
                    provenance.ingestion_method.value,
                    provenance.received_at,
                    provenance.source_published_at,
                    provenance.source_effective_at,
                    (
                        str(provenance.request_uri)
                        if provenance.request_uri
                        else None
                    ),
                    provenance.payload_sha256,
                ],
            )

            if (
                provenance.transformation_name is not None
                or provenance.transformation_version is not None
            ):
                self._connection.execute(
                    """
                    INSERT INTO provenance_transformations (
                        provenance_id,
                        transformation_name,
                        transformation_version
                    )
                    VALUES (?, ?, ?)
                    """,
                    [
                        provenance.provenance_id,
                        provenance.transformation_name,
                        provenance.transformation_version,
                    ],
                )

            for evidence_id in provenance.evidence_ids:
                self._connection.execute(
                    """
                    INSERT INTO provenance_evidence (
                        source_id,
                        provenance_id,
                        evidence_id
                    )
                    VALUES (?, ?, ?)
                    """,
                    [
                        provenance.source_id,
                        provenance.provenance_id,
                        evidence_id,
                    ],
                )

            for parent_id in provenance.parent_provenance_ids:
                self._connection.execute(
                    """
                    INSERT INTO provenance_parents (
                        provenance_id,
                        parent_provenance_id
                    )
                    VALUES (?, ?)
                    """,
                    [
                        provenance.provenance_id,
                        parent_id,
                    ],
                )

        except duckdb.Error as exc:
            raise PersistenceTransactionError(
                "Falha ao persistir a proveniência ou seus relacionamentos."
            ) from exc

    def get(self, provenance_id: UUID) -> ProvenanceRecord | None:
        try:
            row = self._connection.execute(
                """
                SELECT
                    p.provenance_id,
                    p.source_id,
                    p.ingestion_method,
                    CAST(p.received_at AS VARCHAR),
                    CAST(p.source_published_at AS VARCHAR),
                    CAST(p.source_effective_at AS VARCHAR),
                    p.request_uri,
                    p.payload_sha256,
                    t.transformation_name,
                    t.transformation_version
                FROM provenance_records AS p
                LEFT JOIN provenance_transformations AS t
                    ON t.provenance_id = p.provenance_id
                WHERE p.provenance_id = ?
                """,
                [provenance_id],
            ).fetchone()

            if row is None:
                return None

            evidence_rows = self._connection.execute(
                """
                SELECT evidence_id
                FROM provenance_evidence
                WHERE provenance_id = ?
                ORDER BY evidence_id
                """,
                [provenance_id],
            ).fetchall()

            parent_rows = self._connection.execute(
                """
                SELECT parent_provenance_id
                FROM provenance_parents
                WHERE provenance_id = ?
                ORDER BY parent_provenance_id
                """,
                [provenance_id],
            ).fetchall()

        except duckdb.Error as exc:
            raise PersistenceTransactionError(
                "Falha ao consultar a proveniência."
            ) from exc

        return ProvenanceRecord.model_validate(
            {
                "provenance_id": row[0],
                "source_id": row[1],
                "evidence_ids": tuple(item[0] for item in evidence_rows),
                "ingestion_method": row[2],
                "received_at": _parse_datetime(row[3]),
                "source_published_at": _parse_datetime(row[4]),
                "source_effective_at": _parse_datetime(row[5]),
                "request_uri": row[6],
                "payload_sha256": row[7],
                "transformation_name": row[8],
                "transformation_version": row[9],
                "parent_provenance_ids": tuple(
                    item[0] for item in parent_rows
                ),
            }
        )
