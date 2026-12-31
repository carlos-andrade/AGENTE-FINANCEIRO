
from __future__ import annotations

from datetime import UTC, datetime

import duckdb
import pytest

from agente_financeiro.data.persistence.filesystem import (
    FileSystemRawPayloadStore,
)
from agente_financeiro.data.persistence.models import RawPayloadRecord
from agente_financeiro.data.persistence.reconciliation import (
    RawPayloadReconciliationService,
    ReconciliationStatus,
)


@pytest.fixture
def payload_root(tmp_path):
    return tmp_path / "raw_payloads"


@pytest.fixture
def payload_store(payload_root):
    return FileSystemRawPayloadStore(payload_root)


@pytest.fixture
def database_path(tmp_path):
    return tmp_path / "reconciliation.duckdb"


def create_database(database_path):
    """Cria a tabela completa de metadados de payloads."""

    with duckdb.connect(str(database_path)) as connection:
        connection.execute(
            """
            CREATE TABLE raw_payloads (
                payload_sha256 VARCHAR PRIMARY KEY,
                storage_uri VARCHAR NOT NULL,
                media_type VARCHAR NOT NULL,
                byte_size UBIGINT NOT NULL,
                compression VARCHAR,
                created_at TIMESTAMPTZ NOT NULL
            )
            """
        )


def insert_database_record(
    database_path,
    *,
    payload_sha256: str,
    storage_uri: str,
    byte_size: int,
):
    """Insere metadados compatíveis com o repositório DuckDB."""

    with duckdb.connect(str(database_path)) as connection:
        connection.execute(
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
                payload_sha256,
                storage_uri,
                "application/octet-stream",
                byte_size,
                None,
                datetime.now(UTC),
            ],
        )


def create_service(database_path, payload_store):
    return RawPayloadReconciliationService(
        database_path=database_path,
        payload_store=payload_store,
    )


def test_reconciliation_identifies_consistent_payload(
    database_path,
    payload_store,
):
    create_database(database_path)

    payload = b"original-payload-content"

    stored_record = payload_store.store(
        payload=payload,
        media_type="application/octet-stream",
    )

    insert_database_record(
        database_path,
        payload_sha256=stored_record.payload_sha256,
        storage_uri=stored_record.storage_uri,
        byte_size=stored_record.byte_size,
    )

    service = create_service(database_path, payload_store)

    report = service.reconcile()

    assert report.is_consistent is True
    assert report.scan_errors == ()
    assert report.physical_files_scanned == 1
    assert report.count(ReconciliationStatus.CONSISTENT) == 1
    assert report.count(ReconciliationStatus.ORPHAN_FILE) == 0
    assert report.count(ReconciliationStatus.MISSING_FILE) == 0
    assert report.count(ReconciliationStatus.HASH_MISMATCH) == 0
    assert report.count(ReconciliationStatus.SIZE_MISMATCH) == 0


def test_reconciliation_detects_orphan_file(
    database_path,
    payload_store,
):
    create_database(database_path)

    payload_store.store(
        payload=b"orphan-payload",
        media_type="application/octet-stream",
    )

    service = create_service(database_path, payload_store)

    report = service.reconcile()

    assert report.is_consistent is False
    assert report.count(ReconciliationStatus.ORPHAN_FILE) == 1
    assert report.count(ReconciliationStatus.CONSISTENT) == 0


def test_reconciliation_detects_missing_physical_file(
    database_path,
    payload_store,
):
    create_database(database_path)

    payload = b"payload-without-physical-file"

    stored_record = payload_store.store(
        payload=payload,
        media_type="application/octet-stream",
    )

    insert_database_record(
        database_path,
        payload_sha256=stored_record.payload_sha256,
        storage_uri=stored_record.storage_uri,
        byte_size=stored_record.byte_size,
    )

    payload_path = (
        payload_store.root
        / stored_record.payload_sha256[:2]
        / stored_record.payload_sha256[2:4]
        / f"{stored_record.payload_sha256}.payload"
    )

    payload_path.unlink()

    service = create_service(database_path, payload_store)

    report = service.reconcile()

    assert report.is_consistent is False
    assert report.count(ReconciliationStatus.MISSING_FILE) == 1
    assert report.count(ReconciliationStatus.CONSISTENT) == 0


def test_reconciliation_detects_hash_mismatch(
    database_path,
    payload_store,
):
    create_database(database_path)

    payload = b"original-payload-content"

    stored_record = payload_store.store(
        payload=payload,
        media_type="application/octet-stream",
    )

    insert_database_record(
        database_path,
        payload_sha256=stored_record.payload_sha256,
        storage_uri=stored_record.storage_uri,
        byte_size=stored_record.byte_size,
    )

    payload_path = (
        payload_store.root
        / stored_record.payload_sha256[:2]
        / stored_record.payload_sha256[2:4]
        / f"{stored_record.payload_sha256}.payload"
    )

    payload_path.write_bytes(b"modified-payload-content")

    service = create_service(database_path, payload_store)

    report = service.reconcile()

    assert report.is_consistent is False
    assert report.count(ReconciliationStatus.HASH_MISMATCH) == 1
    assert report.count(ReconciliationStatus.CONSISTENT) == 0


def test_reconciliation_detects_size_mismatch(
    database_path,
    payload_store,
):
    create_database(database_path)

    payload = b"payload-size-validation"

    stored_record = payload_store.store(
        payload=payload,
        media_type="application/octet-stream",
    )

    insert_database_record(
        database_path,
        payload_sha256=stored_record.payload_sha256,
        storage_uri=stored_record.storage_uri,
        byte_size=stored_record.byte_size + 1,
    )

    service = create_service(database_path, payload_store)

    report = service.reconcile()

    assert report.is_consistent is False
    assert report.count(ReconciliationStatus.SIZE_MISMATCH) == 1
    assert report.count(ReconciliationStatus.CONSISTENT) == 0


def test_reconciliation_detects_invalid_physical_object(
    database_path,
    payload_store,
):
    create_database(database_path)

    invalid_directory = (
        payload_store.root
        / "ab"
        / "cd"
        / "invalid-object.payload"
    )

    invalid_directory.mkdir(parents=True)

    service = create_service(database_path, payload_store)

    report = service.reconcile()

    assert report.is_consistent is False
    assert report.count(ReconciliationStatus.INVALID_OBJECT) == 1


def test_reconciliation_ignores_temporary_files(
    database_path,
    payload_store,
):
    create_database(database_path)

    temporary_directory = payload_store.root / "ab" / "cd"
    temporary_directory.mkdir(parents=True)

    temporary_file = temporary_directory / ".payload-test.tmp"
    temporary_file.write_bytes(b"temporary-content")

    service = create_service(database_path, payload_store)

    report = service.reconcile()

    assert report.is_consistent is True
    assert report.scan_errors == ()
    assert report.temporary_files_ignored == 1
    assert report.count(ReconciliationStatus.CONSISTENT) == 0
    assert report.count(ReconciliationStatus.ORPHAN_FILE) == 0
    assert report.count(ReconciliationStatus.INVALID_OBJECT) == 0


def test_reconciliation_accepts_empty_stores(
    database_path,
    payload_store,
):
    create_database(database_path)

    service = create_service(database_path, payload_store)

    report = service.reconcile()

    assert report.is_consistent is True
    assert report.scan_errors == ()
    assert report.findings == ()


def test_reconciliation_fails_when_database_table_is_missing(
    database_path,
    payload_store,
):
    with duckdb.connect(str(database_path)):
        pass

    service = create_service(database_path, payload_store)

    with pytest.raises(
        RuntimeError,
        match="Não foi possível consultar os metadados",
    ) as exc_info:
        service.reconcile()

    assert exc_info.value.__cause__ is not None
    assert isinstance(
        exc_info.value.__cause__.__cause__,
        duckdb.CatalogException,
    )


def test_reconciliation_detects_storage_uri_mismatch(
    database_path,
    payload_store,
):
    create_database(database_path)

    stored_record = payload_store.store(
        payload=b"payload-uri-mismatch",
        media_type="application/octet-stream",
    )

    insert_database_record(
        database_path,
        payload_sha256=stored_record.payload_sha256,
        storage_uri="file:///different/location/payload.payload",
        byte_size=stored_record.byte_size,
    )

    service = create_service(database_path, payload_store)

    report = service.reconcile()

    assert report.is_consistent is False
    assert report.count(
        ReconciliationStatus.STORAGE_URI_MISMATCH
    ) == 1


def test_reconciliation_loads_records_using_repository_contract(
    database_path,
    payload_store,
):
    create_database(database_path)

    first = RawPayloadRecord(
        payload_sha256="a" * 64,
        storage_uri="file:///raw/a.payload",
        media_type="application/octet-stream",
        byte_size=10,
        created_at=datetime.now(UTC),
    )

    second = RawPayloadRecord(
        payload_sha256="b" * 64,
        storage_uri="file:///raw/b.payload",
        media_type="application/octet-stream",
        byte_size=20,
        created_at=datetime.now(UTC),
    )

    with duckdb.connect(str(database_path)) as connection:
        for record in (second, first):
            connection.execute(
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
                    record.payload_sha256,
                    record.storage_uri,
                    record.media_type,
                    record.byte_size,
                    record.compression,
                    record.created_at,
                ],
            )

    service = create_service(database_path, payload_store)

    records = service._load_database_records()

    assert tuple(records) == ("a" * 64, "b" * 64)
    assert records["a" * 64] == first
    assert records["b" * 64] == second
