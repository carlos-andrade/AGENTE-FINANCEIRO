from __future__ import annotations

import duckdb
import pytest

from agente_financeiro.data.persistence.filesystem import (
    FileSystemRawPayloadStore,
)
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
    """Cria a tabela mínima necessária para os testes."""
    with duckdb.connect(str(database_path)) as connection:
        connection.execute(
            """
            CREATE TABLE raw_payloads (
                payload_sha256 VARCHAR PRIMARY KEY,
                storage_uri VARCHAR NOT NULL,
                byte_size BIGINT NOT NULL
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
    """Insere os metadados de um payload no DuckDB."""
    with duckdb.connect(str(database_path)) as connection:
        connection.execute(
            """
            INSERT INTO raw_payloads (
                payload_sha256,
                storage_uri,
                byte_size
            )
            VALUES (?, ?, ?)
            """,
            [payload_sha256, storage_uri, byte_size],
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

    # Simula corrupção física do conteúdo.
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
    # Banco válido, mas sem a tabela raw_payloads.
    with duckdb.connect(str(database_path)):
        pass

    service = create_service(database_path, payload_store)

    with pytest.raises(
        RuntimeError,
        match="Não foi possível consultar a tabela raw_payloads",
    ) as exc_info:
        service.reconcile()

    # Confirma que o RuntimeError preservou a exceção original.
    assert isinstance(exc_info.value.__cause__, duckdb.CatalogException)
