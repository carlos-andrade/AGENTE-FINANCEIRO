
"""Repositório DuckDB para metadados de payloads brutos."""

from __future__ import annotations

import re
from datetime import datetime

import duckdb

from agente_financeiro.data.persistence.exceptions import (
    ImmutablePayloadConflictError,
    PersistenceTransactionError,
)
from agente_financeiro.data.persistence.models import RawPayloadRecord


class DuckDBRawPayloadRepository:
    """Persiste metadados de payloads brutos no DuckDB.

    O conteúdo físico permanece sob responsabilidade do
    FileSystemRawPayloadStore.

    Este repositório:
    - Não abre conexões.
    - Não inicia nem finaliza transações.
    - Não atualiza registros existentes.
    - Aceita repetição idempotente de metadados idênticos.
    - Rejeita divergência para um SHA-256 já registrado.
    """

    def __init__(
        self,
        connection: duckdb.DuckDBPyConnection,
    ) -> None:
        self._connection = connection

    def add(self, payload: RawPayloadRecord) -> None:
        """Registra metadados sem permitir sobrescrita."""

        if not isinstance(payload, RawPayloadRecord):
            raise TypeError(
                "payload deve ser uma instância de RawPayloadRecord."
            )

        existing = self.get(payload.payload_sha256)

        if existing is not None:
            if existing != payload:
                raise ImmutablePayloadConflictError(
                    "O SHA-256 já está registrado com metadados "
                    "divergentes. O registro existente não será alterado."
                )

            return

        try:
            self._connection.execute(
                """
                INSERT INTO raw_payloads (
                    payload_sha256,
                    storage_uri,
                    media_type,
                    byte_size,
                    compression,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    payload.payload_sha256,
                    payload.storage_uri,
                    payload.media_type,
                    payload.byte_size,
                    payload.compression,
                    payload.created_at,
                ],
            )

        except duckdb.Error as exc:
            raise PersistenceTransactionError(
                "Não foi possível registrar os metadados "
                "do payload bruto no DuckDB."
            ) from exc

    def get(
        self,
        payload_sha256: str,
    ) -> RawPayloadRecord | None:
        """Recupera os metadados pelo SHA-256."""

        try:
            row = self._connection.execute(
                """
                SELECT
                    payload_sha256,
                    storage_uri,
                    media_type,
                    byte_size,
                    compression,
                    CAST(created_at AS VARCHAR)
                FROM raw_payloads
                WHERE payload_sha256 = ?
                """,
                [payload_sha256],
            ).fetchone()

        except duckdb.Error as exc:
            raise PersistenceTransactionError(
                "Não foi possível consultar os metadados "
                "do payload bruto no DuckDB."
            ) from exc

        if row is None:
            return None

        timestamp_text = row[5].replace(" ", "T", 1)

        # DuckDB pode apresentar o UTC como +00.
        # datetime.fromisoformat exige o offset completo +00:00.
        timestamp_text = re.sub(
            r"([+-]\d{2})$",
            r"\1:00",
            timestamp_text,
        )

        try:
            created_at = datetime.fromisoformat(timestamp_text)
        except ValueError as exc:
            raise PersistenceTransactionError(
                "O DuckDB retornou um timestamp inválido "
                "para os metadados do payload bruto."
            ) from exc

        return RawPayloadRecord.model_validate(
            {
                "payload_sha256": row[0],
                "storage_uri": row[1],
                "media_type": row[2],
                "byte_size": row[3],
                "compression": row[4],
                "created_at": created_at,
            }
        )
