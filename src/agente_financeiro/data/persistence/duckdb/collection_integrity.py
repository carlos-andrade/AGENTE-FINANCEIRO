
"""Validação semântica das referências de uma coleta DuckDB."""

from __future__ import annotations

import duckdb

from agente_financeiro.data.persistence.exceptions import (
    PersistenceTransactionError,
    ReferentialIntegrityError,
)
from agente_financeiro.data.persistence.models import CollectionRun


def validate_collection_integrity(
    connection: duckdb.DuckDBPyConnection,
    collection: CollectionRun,
) -> None:
    """
    Valida os vínculos semânticos antes de persistir uma coleta.

    Não cria, altera ou corrige registros relacionados.
    """

    if (
        collection.payload_sha256 is None
        and collection.evidence_id is None
        and collection.provenance_id is None
        and collection.received_at is None
    ):
        return

    if (
        collection.payload_sha256 is None
        or collection.evidence_id is None
        or collection.provenance_id is None
        or collection.received_at is None
    ):
        raise ReferentialIntegrityError(
            "A coleta possui referências incompletas."
        )

    try:
        provenance = connection.execute(
            """
            SELECT source_id, payload_sha256
            FROM provenance_records
            WHERE provenance_id = ?
            """,
            [collection.provenance_id],
        ).fetchone()

        if provenance is None:
            raise ReferentialIntegrityError(
                "A proveniência informada não existe."
            )

        provenance_source_id = provenance[0]
        provenance_payload_sha256 = provenance[1]

        if provenance_source_id != collection.source_id:
            raise ReferentialIntegrityError(
                "A proveniência pertence a uma fonte diferente "
                "da fonte informada na coleta."
            )

        if provenance_payload_sha256 != collection.payload_sha256:
            raise ReferentialIntegrityError(
                "O SHA-256 do payload da coleta diverge "
                "do SHA-256 registrado na proveniência."
            )

        evidence = connection.execute(
            """
            SELECT source_id
            FROM evidence_records
            WHERE evidence_id = ?
            """,
            [collection.evidence_id],
        ).fetchone()

        if evidence is None:
            raise ReferentialIntegrityError(
                "A evidência informada não existe."
            )

        if evidence[0] != collection.source_id:
            raise ReferentialIntegrityError(
                "A evidência pertence a uma fonte diferente "
                "da fonte informada na coleta."
            )

        relation = connection.execute(
            """
            SELECT EXISTS (
                SELECT 1
                FROM provenance_evidence
                WHERE provenance_id = ?
                  AND evidence_id = ?
            )
            """,
            [
                collection.provenance_id,
                collection.evidence_id,
            ],
        ).fetchone()

        if relation is None or not relation[0]:
            raise ReferentialIntegrityError(
                "A evidência da coleta não está vinculada "
                "à proveniência informada."
            )

        payload = connection.execute(
            """
            SELECT 1
            FROM raw_payloads
            WHERE payload_sha256 = ?
            """,
            [collection.payload_sha256],
        ).fetchone()

        if payload is None:
            raise ReferentialIntegrityError(
                "O payload bruto referenciado pela coleta não existe."
            )

    except ReferentialIntegrityError:
        raise
    except duckdb.Error as exc:
        raise PersistenceTransactionError(
            "Falha ao validar a integridade semântica da coleta."
        ) from exc
