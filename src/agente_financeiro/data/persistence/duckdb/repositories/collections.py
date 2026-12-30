
from __future__ import annotations

import json
import re
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

import duckdb

from agente_financeiro.data.persistence.exceptions import (
    DuplicateCollectionError,
    DuplicateObservationError,
    PersistenceTransactionError,
    ReferentialIntegrityError,
)
from agente_financeiro.data.persistence.models import (
    CollectionRun,
    CollectionStatus,
    CollectionStatusEvent,
    OHLCVObservation,
    PersistedQualityAssessment,
    PersistedQualityFinding,
)


def _parse_datetime(value: str | None) -> datetime | None:
    """Converte timestamp textual retornado pelo DuckDB."""

    if value is None:
        return None

    normalized = value.replace(" ", "T", 1)
    normalized = re.sub(r"([+-]\d{2})$", r"\1:00", normalized)

    try:
        return datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise PersistenceTransactionError(
            "O DuckDB retornou um timestamp inválido."
        ) from exc


def _collection_from_row(row: tuple[object, ...]) -> CollectionRun:
    """Converte uma linha SQL em CollectionRun."""

    return CollectionRun.model_validate(
        {
            "collection_id": row[0],
            "source_id": row[1],
            "evidence_id": row[2],
            "provenance_id": row[3],
            "payload_sha256": row[4],
            "request_uri": row[5],
            "symbol": row[6],
            "interval": row[7],
            "price_basis": row[8],
            "parser_version": row[9],
            "requested_at": _parse_datetime(row[10]),
            "received_at": _parse_datetime(row[11]),
            "status": row[12],
            "error_code": row[13],
            "error_message": row[14],
        }
    )


def _validate_collection_integrity(
    connection: duckdb.DuckDBPyConnection,
    collection: CollectionRun,
) -> None:
    """
    Valida os vínculos semânticos das referências de uma coleta.

    A validação não cria, altera ou corrige registros relacionados.

    Uma coleta FAILED sem resposta recebida pode ser persistida
    sem payload, evidência e proveniência.

    Quando os dados de resposta estão presentes, todos os vínculos
    precisam corresponder aos registros persistidos.
    """

    references = (
        collection.payload_sha256,
        collection.evidence_id,
        collection.provenance_id,
        collection.received_at,
    )

    if all(value is None for value in references):
        return

    if any(value is None for value in references):
        raise ReferentialIntegrityError(
            "A coleta possui referências incompletas: payload, "
            "evidência, proveniência e received_at devem estar "
            "todos presentes ou todos ausentes."
        )

    try:
        provenance = connection.execute(
            """
            SELECT
                source_id,
                payload_sha256
            FROM provenance_records
            WHERE provenance_id = ?
            """,
            [collection.provenance_id],
        ).fetchone()

        if provenance is None:
            raise ReferentialIntegrityError(
                "A proveniência informada pela coleta não existe."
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
                "O SHA-256 do payload da coleta diverge do SHA-256 "
                "registrado na proveniência."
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
                "A evidência informada pela coleta não existe."
            )

        if evidence[0] != collection.source_id:
            raise ReferentialIntegrityError(
                "A evidência pertence a uma fonte diferente "
                "da fonte informada na coleta."
            )

        evidence_relation = connection.execute(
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

        if evidence_relation is None or not evidence_relation[0]:
            raise ReferentialIntegrityError(
                "A evidência da coleta não está vinculada "
                "à proveniência informada."
            )

        raw_payload = connection.execute(
            """
            SELECT 1
            FROM raw_payloads
            WHERE payload_sha256 = ?
            """,
            [collection.payload_sha256],
        ).fetchone()

        if raw_payload is None:
            raise ReferentialIntegrityError(
                "O payload bruto referenciado pela coleta não existe."
            )

    except ReferentialIntegrityError:
        raise
    except duckdb.Error as exc:
        raise PersistenceTransactionError(
            "Falha ao validar a integridade semântica da coleta."
        ) from exc


_COLLECTION_SELECT = """
    SELECT
        collection_runs.collection_id,
        collection_runs.source_id,
        collection_runs.evidence_id,
        collection_runs.provenance_id,
        collection_runs.payload_sha256,
        collection_runs.request_uri,
        collection_runs.symbol,
        collection_runs.interval,
        collection_runs.price_basis,
        collection_runs.parser_version,
        CAST(collection_runs.requested_at AS VARCHAR),
        CAST(collection_runs.received_at AS VARCHAR),

        COALESCE(
            (
                SELECT events.status
                FROM collection_status_events AS events
                WHERE
                    events.collection_id =
                    collection_runs.collection_id
                ORDER BY events.sequence_no DESC
                LIMIT 1
            ),
            collection_runs.status
        ) AS status,

        COALESCE(
            (
                SELECT events.error_code
                FROM collection_status_events AS events
                WHERE
                    events.collection_id =
                    collection_runs.collection_id
                ORDER BY events.sequence_no DESC
                LIMIT 1
            ),
            collection_runs.error_code
        ) AS error_code,

        COALESCE(
            (
                SELECT events.error_message
                FROM collection_status_events AS events
                WHERE
                    events.collection_id =
                    collection_runs.collection_id
                ORDER BY events.sequence_no DESC
                LIMIT 1
            ),
            collection_runs.error_message
        ) AS error_message

    FROM collection_runs
"""


class DuckDBCollectionRepository:
    """Persistência imutável dos dados-base das coletas."""

    def __init__(
        self,
        connection: duckdb.DuckDBPyConnection,
    ) -> None:
        self._connection = connection

    def add(self, collection: CollectionRun) -> None:
        """Registra a coleta e seu evento inicial atomicamente."""

        if not isinstance(collection, CollectionRun):
            raise TypeError("collection deve ser CollectionRun.")

        if collection.status not in (
            CollectionStatus.RECEIVED,
            CollectionStatus.FAILED,
        ):
            raise ValueError(
                "Uma coleta nova deve iniciar em RECEIVED ou FAILED."
            )

        if self.get(collection.collection_id) is not None:
            raise DuplicateCollectionError(
                "A coleta já está registrada."
            )

        _validate_collection_integrity(
            self._connection,
            collection,
        )

        try:
            self._connection.execute(
                """
                INSERT INTO collection_runs (
                    collection_id,
                    source_id,
                    evidence_id,
                    provenance_id,
                    payload_sha256,
                    request_uri,
                    symbol,
                    interval,
                    price_basis,
                    parser_version,
                    requested_at,
                    received_at,
                    status,
                    error_code,
                    error_message
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    collection.collection_id,
                    collection.source_id,
                    collection.evidence_id,
                    collection.provenance_id,
                    collection.payload_sha256,
                    collection.request_uri,
                    collection.symbol,
                    collection.interval,
                    collection.price_basis,
                    collection.parser_version,
                    collection.requested_at,
                    collection.received_at,
                    collection.status.value,
                    collection.error_code,
                    collection.error_message,
                ],
            )

            initial_event = CollectionStatusEvent(
                collection_id=collection.collection_id,
                sequence_no=1,
                status=CollectionStatus.RECEIVED,
                occurred_at=(
                    collection.received_at or collection.requested_at
                ),
            )

            self._insert_event(initial_event)

            if collection.status == CollectionStatus.FAILED:
                failed_event = CollectionStatusEvent(
                    collection_id=collection.collection_id,
                    sequence_no=2,
                    status=CollectionStatus.FAILED,
                    occurred_at=(
                        collection.received_at or collection.requested_at
                    ),
                    error_code=collection.error_code,
                    error_message=collection.error_message,
                )
                self._insert_event(failed_event)

        except duckdb.Error as exc:
            raise PersistenceTransactionError(
                "Falha ao registrar a coleta e seu histórico inicial."
            ) from exc

    def _insert_event(self, event: CollectionStatusEvent) -> None:
        """Insere evento sem iniciar transação própria."""

        self._connection.execute(
            """
            INSERT INTO collection_status_events (
                event_id,
                collection_id,
                sequence_no,
                status,
                occurred_at,
                error_code,
                error_message
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                event.event_id,
                event.collection_id,
                event.sequence_no,
                event.status.value,
                event.occurred_at,
                event.error_code,
                event.error_message,
            ],
        )

    def get(self, collection_id: UUID) -> CollectionRun | None:
        """Recupera uma coleta pelo identificador."""

        try:
            row = self._connection.execute(
                _COLLECTION_SELECT
                + " WHERE collection_runs.collection_id = ?",
                [collection_id],
            ).fetchone()
        except duckdb.Error as exc:
            raise PersistenceTransactionError(
                "Falha ao consultar a coleta."
            ) from exc

        return None if row is None else _collection_from_row(row)

    def list_by_symbol(
        self,
        *,
        symbol: str,
        limit: int = 100,
    ) -> tuple[CollectionRun, ...]:
        """Lista coletas por símbolo, da mais recente para a mais antiga."""

        normalized_symbol = symbol.strip().upper()

        if not normalized_symbol:
            raise ValueError("symbol não pode ser vazio.")

        if limit < 1:
            raise ValueError("limit deve ser maior que zero.")

        try:
            rows = self._connection.execute(
                _COLLECTION_SELECT
                + """
                WHERE collection_runs.symbol = ?
                ORDER BY
                    collection_runs.requested_at DESC,
                    collection_runs.collection_id DESC
                LIMIT ?
                """,
                [normalized_symbol, limit],
            ).fetchall()
        except duckdb.Error as exc:
            raise PersistenceTransactionError(
                "Falha ao listar coletas por símbolo."
            ) from exc

        return tuple(_collection_from_row(row) for row in rows)


class DuckDBCollectionStatusEventRepository:
    """Persistência append-only e validação das transições de estado."""

    _ALLOWED_TRANSITIONS = {
        CollectionStatus.RECEIVED: {
            CollectionStatus.NORMALIZED,
            CollectionStatus.FAILED,
        },
        CollectionStatus.NORMALIZED: {
            CollectionStatus.VALIDATED,
            CollectionStatus.PARTIAL,
            CollectionStatus.FAILED,
        },
        CollectionStatus.VALIDATED: set(),
        CollectionStatus.PARTIAL: set(),
        CollectionStatus.FAILED: set(),
    }

    def __init__(
        self,
        connection: duckdb.DuckDBPyConnection,
    ) -> None:
        self._connection = connection

    def add(self, event: CollectionStatusEvent) -> None:
        """
        Registra uma transição exclusivamente por inserção de evento.

        O estado atual da coleta é derivado do último evento persistido.
        A linha-base de collection_runs não é atualizada.
        """

        if not isinstance(event, CollectionStatusEvent):
            raise TypeError("event deve ser CollectionStatusEvent.")

        if event.status == CollectionStatus.RECEIVED:
            raise ValueError(
                "RECEIVED é criado automaticamente com a coleta."
            )

        try:
            collection_row = self._connection.execute(
                _COLLECTION_SELECT
                + " WHERE collection_runs.collection_id = ?",
                [event.collection_id],
            ).fetchone()

            if collection_row is None:
                raise ReferentialIntegrityError(
                    "A coleta associada ao evento não existe."
                )

            collection = _collection_from_row(collection_row)

            previous_event = self._connection.execute(
                """
                SELECT
                    sequence_no,
                    status,
                    CAST(occurred_at AS VARCHAR)
                FROM collection_status_events
                WHERE collection_id = ?
                ORDER BY sequence_no DESC
                LIMIT 1
                """,
                [event.collection_id],
            ).fetchone()

            if previous_event is None:
                raise PersistenceTransactionError(
                    "A coleta não possui evento inicial."
                )

            previous_sequence = int(previous_event[0])
            previous_status = CollectionStatus(previous_event[1])
            previous_timestamp = _parse_datetime(previous_event[2])

            if collection.status != previous_status:
                raise PersistenceTransactionError(
                    "O estado atual da coleta diverge do último evento "
                    "registrado no histórico."
                )

            if event.sequence_no != previous_sequence + 1:
                raise PersistenceTransactionError(
                    "A sequência do evento não é consecutiva."
                )

            if (
                event.status
                not in self._ALLOWED_TRANSITIONS[previous_status]
            ):
                raise PersistenceTransactionError(
                    f"Transição inválida: {previous_status.value} "
                    f"para {event.status.value}."
                )

            if (
                previous_timestamp is not None
                and event.occurred_at < previous_timestamp
            ):
                raise PersistenceTransactionError(
                    "O evento não pode anteceder o evento anterior."
                )

            if (
                previous_status == CollectionStatus.RECEIVED
                and event.status != CollectionStatus.FAILED
                and (
                    collection.payload_sha256 is None
                    or collection.evidence_id is None
                    or collection.provenance_id is None
                    or collection.received_at is None
                )
            ):
                raise PersistenceTransactionError(
                    "A coleta precisa possuir payload, evidência, "
                    "proveniência e received_at antes de sair de RECEIVED."
                )

            # O histórico é append-only.
            #
            # NÃO atualizar collection_runs.
            #
            # No DuckDB, atualizar uma linha-pai referenciada por
            # foreign keys pode provocar ConstraintException.
            #
            # O estado atual é calculado por _COLLECTION_SELECT,
            # usando o último evento da collection_status_events.

            self._connection.execute(
                """
                INSERT INTO collection_status_events (
                    event_id,
                    collection_id,
                    sequence_no,
                    status,
                    occurred_at,
                    error_code,
                    error_message
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    event.event_id,
                    event.collection_id,
                    event.sequence_no,
                    event.status.value,
                    event.occurred_at,
                    event.error_code,
                    event.error_message,
                ],
            )

        except (PersistenceTransactionError, ReferentialIntegrityError):
            raise
        except duckdb.Error as exc:
            raise PersistenceTransactionError(
                "Falha ao registrar a transição da coleta."
            ) from exc

    def list_by_collection(
        self,
        collection_id: UUID,
    ) -> tuple[CollectionStatusEvent, ...]:
        """Lista eventos em ordem cronológica de sequência."""

        try:
            rows = self._connection.execute(
                """
                SELECT
                    event_id,
                    collection_id,
                    sequence_no,
                    status,
                    CAST(occurred_at AS VARCHAR),
                    error_code,
                    error_message
                FROM collection_status_events
                WHERE collection_id = ?
                ORDER BY sequence_no
                """,
                [collection_id],
            ).fetchall()
        except duckdb.Error as exc:
            raise PersistenceTransactionError(
                "Falha ao consultar o histórico da coleta."
            ) from exc

        return tuple(
            CollectionStatusEvent.model_validate(
                {
                    "event_id": row[0],
                    "collection_id": row[1],
                    "sequence_no": row[2],
                    "status": row[3],
                    "occurred_at": _parse_datetime(row[4]),
                    "error_code": row[5],
                    "error_message": row[6],
                }
            )
            for row in rows
        )


class DuckDBObservationRepository:
    """Persistência de observações OHLCV."""

    def __init__(
        self,
        connection: duckdb.DuckDBPyConnection,
    ) -> None:
        self._connection = connection

    def add_many(
        self,
        observations: tuple[OHLCVObservation, ...]
        | list[OHLCVObservation],
    ) -> None:
        """Insere observações sem sobrescrever dados existentes."""

        if not observations:
            return

        seen_ids: set[UUID] = set()
        seen_dates: set[tuple[UUID, date]] = set()
        seen_ordinals: set[tuple[UUID, int]] = set()

        for observation in observations:
            if not isinstance(observation, OHLCVObservation):
                raise TypeError(
                    "Todos os elementos devem ser OHLCVObservation."
                )

            date_key = (
                observation.collection_id,
                observation.trading_date,
            )
            ordinal_key = (
                observation.collection_id,
                observation.ordinal,
            )

            if (
                observation.observation_id in seen_ids
                or date_key in seen_dates
                or ordinal_key in seen_ordinals
            ):
                raise DuplicateObservationError(
                    "O lote contém observações duplicadas."
                )

            seen_ids.add(observation.observation_id)
            seen_dates.add(date_key)
            seen_ordinals.add(ordinal_key)

        try:
            for observation in observations:
                existing = self._connection.execute(
                    """
                    SELECT
                        collection_id,
                        symbol,
                        trading_date,
                        open,
                        high,
                        low,
                        close,
                        adjusted_close,
                        volume,
                        trades,
                        price_basis,
                        ordinal
                    FROM ohlcv_observations
                    WHERE observation_id = ?
                    """,
                    [observation.observation_id],
                ).fetchone()

                if existing is not None:
                    raise DuplicateObservationError(
                        "O identificador da observação já existe."
                    )

                try:
                    self._connection.execute(
                        """
                        INSERT INTO ohlcv_observations (
                            observation_id,
                            collection_id,
                            symbol,
                            trading_date,
                            open,
                            high,
                            low,
                            close,
                            adjusted_close,
                            volume,
                            trades,
                            price_basis,
                            ordinal
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        [
                            observation.observation_id,
                            observation.collection_id,
                            observation.symbol,
                            observation.trading_date,
                            observation.open,
                            observation.high,
                            observation.low,
                            observation.close,
                            observation.adjusted_close,
                            observation.volume,
                            observation.trades,
                            observation.price_basis,
                            observation.ordinal,
                        ],
                    )
                except duckdb.ConstraintException as exc:
                    raise DuplicateObservationError(
                        "A observação viola uma restrição de unicidade "
                        "ou integridade do schema."
                    ) from exc

        except (DuplicateObservationError, ReferentialIntegrityError):
            raise
        except duckdb.Error as exc:
            raise PersistenceTransactionError(
                "Falha ao persistir observações OHLCV."
            ) from exc

    def list_by_collection(
        self,
        collection_id: UUID,
    ) -> tuple[OHLCVObservation, ...]:
        """Lista observações em ordem ordinal."""

        try:
            rows = self._connection.execute(
                """
                SELECT
                    observation_id,
                    collection_id,
                    symbol,
                    trading_date,
                    open,
                    high,
                    low,
                    close,
                    adjusted_close,
                    volume,
                    trades,
                    price_basis,
                    ordinal
                FROM ohlcv_observations
                WHERE collection_id = ?
                ORDER BY ordinal
                """,
                [collection_id],
            ).fetchall()
        except duckdb.Error as exc:
            raise PersistenceTransactionError(
                "Falha ao consultar observações OHLCV."
            ) from exc

        return tuple(
            OHLCVObservation.model_validate(
                {
                    "observation_id": row[0],
                    "collection_id": row[1],
                    "symbol": row[2],
                    "trading_date": row[3],
                    "open": Decimal(str(row[4])),
                    "high": Decimal(str(row[5])),
                    "low": Decimal(str(row[6])),
                    "close": Decimal(str(row[7])),
                    "adjusted_close": (
                        None
                        if row[8] is None
                        else Decimal(str(row[8]))
                    ),
                    "volume": Decimal(str(row[9])),
                    "trades": row[10],
                    "price_basis": row[11],
                    "ordinal": row[12],
                }
            )
            for row in rows
        )


class DuckDBQualityAssessmentRepository:
    """Persistência de avaliações de qualidade e respectivos achados."""

    def __init__(
        self,
        connection: duckdb.DuckDBPyConnection,
    ) -> None:
        self._connection = connection

    def add(self, assessment: PersistedQualityAssessment) -> None:
        """Insere avaliação e achados na mesma transação."""

        if not isinstance(assessment, PersistedQualityAssessment):
            raise TypeError(
                "assessment deve ser PersistedQualityAssessment."
            )

        try:
            existing = self._connection.execute(
                """
                SELECT collection_id
                FROM quality_assessments
                WHERE assessment_id = ?
                """,
                [assessment.assessment_id],
            ).fetchone()

            if existing is not None:
                raise PersistenceTransactionError(
                    "O identificador da avaliação já existe."
                )

            self._connection.execute(
                """
                INSERT INTO quality_assessments (
                    assessment_id,
                    collection_id,
                    engine_name,
                    engine_version,
                    assessed_at,
                    quality,
                    observations_count,
                    structural_validation_passed,
                    calendar_validation_performed
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    assessment.assessment_id,
                    assessment.collection_id,
                    assessment.engine_name,
                    assessment.engine_version,
                    assessment.assessed_at,
                    assessment.quality.value,
                    assessment.observations_count,
                    assessment.structural_validation_passed,
                    assessment.calendar_validation_performed,
                ],
            )

            for finding in assessment.findings:
                self._connection.execute(
                    """
                    INSERT INTO quality_findings (
                        finding_id,
                        assessment_id,
                        code,
                        severity,
                        message,
                        field,
                        symbol,
                        trading_date,
                        details_json
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, CAST(? AS JSON))
                    """,
                    [
                        finding.finding_id,
                        assessment.assessment_id,
                        finding.code.value,
                        finding.severity.value,
                        finding.message,
                        finding.field,
                        finding.symbol,
                        finding.trading_date,
                        json.dumps(
                            dict(finding.details),
                            ensure_ascii=False,
                            allow_nan=False,
                            separators=(",", ":"),
                        ),
                    ],
                )

        except PersistenceTransactionError:
            raise
        except duckdb.ConstraintException as exc:
            raise ReferentialIntegrityError(
                "A avaliação ou um achado viola uma restrição "
                "de integridade ou unicidade."
            ) from exc
        except (duckdb.Error, TypeError, ValueError) as exc:
            raise PersistenceTransactionError(
                "Falha ao persistir avaliação de qualidade."
            ) from exc

    def list_by_collection(
        self,
        collection_id: UUID,
    ) -> tuple[PersistedQualityAssessment, ...]:
        """Recupera avaliações e achados de uma coleta."""

        try:
            assessment_rows = self._connection.execute(
                """
                SELECT
                    assessment_id,
                    collection_id,
                    engine_name,
                    engine_version,
                    CAST(assessed_at AS VARCHAR),
                    quality,
                    observations_count,
                    structural_validation_passed,
                    calendar_validation_performed
                FROM quality_assessments
                WHERE collection_id = ?
                ORDER BY assessed_at, assessment_id
                """,
                [collection_id],
            ).fetchall()

            assessments: list[PersistedQualityAssessment] = []

            for row in assessment_rows:
                finding_rows = self._connection.execute(
                    """
                    SELECT
                        finding_id,
                        code,
                        severity,
                        message,
                        field,
                        symbol,
                        trading_date,
                        CAST(details_json AS VARCHAR)
                    FROM quality_findings
                    WHERE assessment_id = ?
                    ORDER BY finding_id
                    """,
                    [row[0]],
                ).fetchall()

                findings = tuple(
                    PersistedQualityFinding.model_validate(
                        {
                            "finding_id": finding_row[0],
                            "code": finding_row[1],
                            "severity": finding_row[2],
                            "message": finding_row[3],
                            "field": finding_row[4],
                            "symbol": finding_row[5],
                            "trading_date": finding_row[6],
                            "details": json.loads(finding_row[7]),
                        }
                    )
                    for finding_row in finding_rows
                )

                assessments.append(
                    PersistedQualityAssessment.model_validate(
                        {
                            "assessment_id": row[0],
                            "collection_id": row[1],
                            "engine_name": row[2],
                            "engine_version": row[3],
                            "assessed_at": _parse_datetime(row[4]),
                            "quality": row[5],
                            "observations_count": row[6],
                            "structural_validation_passed": row[7],
                            "calendar_validation_performed": row[8],
                            "findings": findings,
                        }
                    )
                )

            return tuple(assessments)

        except duckdb.Error as exc:
            raise PersistenceTransactionError(
                "Falha ao consultar avaliações de qualidade."
            ) from exc
