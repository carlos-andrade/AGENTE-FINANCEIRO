"""Schema inicial da persistência auditável do AGENTE FINANCEIRO."""

from pathlib import Path

import duckdb

from agente_financeiro.data.persistence.duckdb.migrations.runner import (
    Migration,
)

VERSION = 1
NAME = "initial_auditable_persistence_schema"


DDL_STATEMENTS = (
    """
    CREATE TABLE source_references (
        source_id UUID PRIMARY KEY,
        namespace VARCHAR NOT NULL,
        name VARCHAR NOT NULL,
        publisher VARCHAR,
        tier VARCHAR NOT NULL,
        base_uri VARCHAR,
        terms_uri VARCHAR,
        license_reference VARCHAR,
        is_active BOOLEAN NOT NULL,
        description VARCHAR,

        CHECK (length(namespace) BETWEEN 2 AND 128),
        CHECK (length(name) BETWEEN 1 AND 256),
        CHECK (
            tier IN (
                'official',
                'licensed_provider',
                'public_secondary',
                'internal'
            )
        )
    )
    """,
    """
    CREATE TABLE raw_payloads (
        payload_sha256 VARCHAR PRIMARY KEY,
        storage_uri VARCHAR NOT NULL,
        media_type VARCHAR NOT NULL,
        byte_size UBIGINT NOT NULL,
        compression VARCHAR,
        created_at TIMESTAMPTZ NOT NULL,

        CHECK (length(payload_sha256) = 64),
        CHECK (length(storage_uri) BETWEEN 1 AND 2048),
        CHECK (length(media_type) BETWEEN 1 AND 128)
    )
    """,
    """
    CREATE TABLE evidence_records (
        evidence_id UUID PRIMARY KEY,
        source_id UUID NOT NULL,
        evidence_type VARCHAR NOT NULL,
        title VARCHAR NOT NULL,
        reference_uri VARCHAR,
        source_record_id VARCHAR,
        content_sha256 VARCHAR,
        description VARCHAR,

        UNIQUE (source_id, evidence_id),

        FOREIGN KEY (source_id)
            REFERENCES source_references(source_id),

        CHECK (length(title) BETWEEN 1 AND 512),
        CHECK (
            evidence_type IN (
                'OFFICIAL_DOCUMENT',
                'DATASET',
                'API_RESPONSE',
                'PROVIDER_RECORD',
                'PUBLICATION',
                'INTERNAL_RECORD',
                'OTHER'
            )
        ),
        CHECK (
            content_sha256 IS NULL
            OR length(content_sha256) = 64
        )
    )
    """,
    """
    CREATE TABLE provenance_records (
        provenance_id UUID PRIMARY KEY,
        source_id UUID NOT NULL,
        ingestion_method VARCHAR NOT NULL,
        received_at TIMESTAMPTZ NOT NULL,
        source_published_at TIMESTAMPTZ,
        source_effective_at TIMESTAMPTZ,
        request_uri VARCHAR,
        payload_sha256 VARCHAR,
        transformation_name VARCHAR,
        transformation_version VARCHAR,

        UNIQUE (source_id, provenance_id),

        FOREIGN KEY (source_id)
            REFERENCES source_references(source_id),

        FOREIGN KEY (payload_sha256)
            REFERENCES raw_payloads(payload_sha256),

        CHECK (
            ingestion_method IN (
                'MANUAL',
                'API',
                'FILE_IMPORT',
                'WEB_COLLECTION',
                'DATABASE_IMPORT',
                'INTERNAL_PROCESS'
            )
        ),
        CHECK (
            transformation_name IS NOT NULL
            OR transformation_version IS NULL
        ),
        CHECK (
            transformation_version IS NOT NULL
            OR transformation_name IS NULL
        )
    )
    """,
    """
    CREATE TABLE provenance_evidence (
        source_id UUID NOT NULL,
        provenance_id UUID NOT NULL,
        evidence_id UUID NOT NULL,

        PRIMARY KEY (provenance_id, evidence_id),

        FOREIGN KEY (source_id, provenance_id)
            REFERENCES provenance_records(source_id, provenance_id),

        FOREIGN KEY (source_id, evidence_id)
            REFERENCES evidence_records(source_id, evidence_id)
    )
    """,
    """
    CREATE TABLE provenance_parents (
        provenance_id UUID NOT NULL,
        parent_provenance_id UUID NOT NULL,

        PRIMARY KEY (provenance_id, parent_provenance_id),

        FOREIGN KEY (provenance_id)
            REFERENCES provenance_records(provenance_id),

        FOREIGN KEY (parent_provenance_id)
            REFERENCES provenance_records(provenance_id),

        CHECK (provenance_id <> parent_provenance_id)
    )
    """,
    """
    CREATE TABLE collection_runs (
        collection_id UUID PRIMARY KEY,
        source_id UUID NOT NULL,
        evidence_id UUID,
        provenance_id UUID,
        payload_sha256 VARCHAR,
        request_uri VARCHAR NOT NULL,
        symbol VARCHAR NOT NULL,
        interval VARCHAR NOT NULL,
        price_basis VARCHAR NOT NULL,
        parser_version VARCHAR NOT NULL,
        requested_at TIMESTAMPTZ NOT NULL,
        received_at TIMESTAMPTZ,
        status VARCHAR NOT NULL,
        error_code VARCHAR,
        error_message VARCHAR,

        FOREIGN KEY (source_id)
            REFERENCES source_references(source_id),

        FOREIGN KEY (source_id, evidence_id)
            REFERENCES evidence_records(source_id, evidence_id),

        FOREIGN KEY (source_id, provenance_id)
            REFERENCES provenance_records(source_id, provenance_id),

        FOREIGN KEY (payload_sha256)
            REFERENCES raw_payloads(payload_sha256),

        CHECK (length(request_uri) BETWEEN 1 AND 2048),
        CHECK (length(symbol) BETWEEN 1 AND 32),
        CHECK (length(interval) BETWEEN 1 AND 32),
        CHECK (length(price_basis) BETWEEN 1 AND 128),
        CHECK (length(parser_version) BETWEEN 1 AND 64),

        CHECK (
            regexp_full_match(symbol, '[A-Z0-9._-]+')
        ),

        CHECK (
            status IN (
                'received',
                'normalized',
                'validated',
                'partial',
                'failed'
            )
        ),

        CHECK (
            (
                payload_sha256 IS NULL
                AND evidence_id IS NULL
                AND provenance_id IS NULL
                AND received_at IS NULL
            )
            OR
            (
                payload_sha256 IS NOT NULL
                AND evidence_id IS NOT NULL
                AND provenance_id IS NOT NULL
                AND received_at IS NOT NULL
            )
        ),

        CHECK (
            received_at IS NULL
            OR received_at >= requested_at
        ),

        CHECK (
            (
                status = 'failed'
                AND error_code IS NOT NULL
                AND error_message IS NOT NULL
            )
            OR
            (
                status <> 'failed'
                AND error_code IS NULL
                AND error_message IS NULL
            )
        ),

        CHECK (
            status = 'failed'
            OR payload_sha256 IS NOT NULL
        )
    )
    """,
    """
    CREATE TABLE collection_status_events (
        event_id UUID PRIMARY KEY,
        collection_id UUID NOT NULL,
        sequence_no UBIGINT NOT NULL,
        status VARCHAR NOT NULL,
        occurred_at TIMESTAMPTZ NOT NULL,
        error_code VARCHAR,
        error_message VARCHAR,

        UNIQUE (collection_id, sequence_no),

        FOREIGN KEY (collection_id)
            REFERENCES collection_runs(collection_id),

        CHECK (
            status IN (
                'received',
                'normalized',
                'validated',
                'partial',
                'failed'
            )
        )
    )
    """,
    """
    CREATE TABLE ohlcv_observations (
        observation_id UUID PRIMARY KEY,
        collection_id UUID NOT NULL,
        symbol VARCHAR NOT NULL,
        trading_date DATE NOT NULL,

        open DECIMAL(38, 18) NOT NULL,
        high DECIMAL(38, 18) NOT NULL,
        low DECIMAL(38, 18) NOT NULL,
        close DECIMAL(38, 18) NOT NULL,

        adjusted_close DECIMAL(38, 18),
        volume DECIMAL(38, 18) NOT NULL,
        trades BIGINT,

        price_basis VARCHAR NOT NULL,
        ordinal UINTEGER NOT NULL,

        UNIQUE (collection_id, ordinal),
        UNIQUE (collection_id, trading_date),

        FOREIGN KEY (collection_id)
            REFERENCES collection_runs(collection_id),

        CHECK (
            regexp_full_match(symbol, '[A-Z0-9._-]+')
        ),

        CHECK (open > 0),
        CHECK (high > 0),
        CHECK (low > 0),
        CHECK (close > 0),

        CHECK (
            adjusted_close IS NULL
            OR adjusted_close > 0
        ),

        CHECK (volume >= 0),
        CHECK (trades IS NULL OR trades >= 0),

        CHECK (high >= low),
        CHECK (open BETWEEN low AND high),
        CHECK (close BETWEEN low AND high),

        CHECK (length(price_basis) BETWEEN 1 AND 128)
    )
    """,
    """
    CREATE TABLE quality_assessments (
        assessment_id UUID PRIMARY KEY,
        collection_id UUID NOT NULL,
        engine_name VARCHAR NOT NULL,
        engine_version VARCHAR NOT NULL,
        assessed_at TIMESTAMPTZ NOT NULL,
        quality VARCHAR NOT NULL,
        observations_count UBIGINT NOT NULL,
        structural_validation_passed BOOLEAN NOT NULL,
        calendar_validation_performed BOOLEAN NOT NULL,

        FOREIGN KEY (collection_id)
            REFERENCES collection_runs(collection_id),

        CHECK (length(engine_name) BETWEEN 1 AND 128),
        CHECK (length(engine_version) BETWEEN 1 AND 64),

        CHECK (
            quality IN (
                'valid',
                'incomplete',
                'delayed',
                'suspect',
                'invalid',
                'unverified'
            )
        )
    )
    """,
    """
    CREATE TABLE quality_findings (
        finding_id UUID PRIMARY KEY,
        assessment_id UUID NOT NULL,
        code VARCHAR NOT NULL,
        severity VARCHAR NOT NULL,
        message VARCHAR NOT NULL,
        field VARCHAR,
        symbol VARCHAR,
        trading_date VARCHAR,
        details_json JSON NOT NULL,

        FOREIGN KEY (assessment_id)
            REFERENCES quality_assessments(assessment_id),

        CHECK (
            code IN (
                'EMPTY_SERIES',
                'INVALID_SYMBOL',
                'SYMBOL_MISMATCH',
                'INVALID_OHLC_VALUE',
                'INVALID_OHLC_RELATIONSHIP',
                'INVALID_VOLUME',
                'INVALID_TRADES',
                'DUPLICATE_TRADING_DATE',
                'NON_CHRONOLOGICAL_SERIES',
                'CALENDAR_DATE_GAP'
            )
        ),

        CHECK (
            severity IN ('error', 'warning', 'info')
        ),

        CHECK (length(message) BETWEEN 1 AND 2000)
    )
    """,
)


def apply(connection: duckdb.DuckDBPyConnection) -> None:
    """Cria todas as estruturas da versão inicial."""

    for statement in DDL_STATEMENTS:
        connection.execute(statement)


MIGRATION = Migration(
    version=VERSION,
    name=NAME,
    source_path=Path(__file__).resolve(),
    apply=apply,
)
