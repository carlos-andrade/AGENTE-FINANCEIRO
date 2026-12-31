
from __future__ import annotations

import os
from pathlib import Path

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
def payload_root(tmp_path: Path) -> Path:
    return tmp_path / "raw_payloads"


@pytest.fixture
def payload_store(payload_root: Path) -> FileSystemRawPayloadStore:
    return FileSystemRawPayloadStore(payload_root)


@pytest.fixture
def database_path(tmp_path: Path) -> Path:
    return tmp_path / "reconciliation.duckdb"


@pytest.fixture
def service(
    database_path: Path,
    payload_store: FileSystemRawPayloadStore,
) -> RawPayloadReconciliationService:
    return RawPayloadReconciliationService(
        database_path=database_path,
        payload_store=payload_store,
    )


def create_database(database_path: Path) -> None:
    """Cria o banco e a estrutura esperada pela reconciliação."""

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


def test_safe_reader_accepts_regular_file(
    tmp_path: Path,
) -> None:
    root = tmp_path / "root"
    root.mkdir()

    payload_path = root / "payload.payload"
    payload_path.write_bytes(b"valid-payload")

    result = RawPayloadReconciliationService._read_regular_file_safely(
        path=payload_path,
        root=root,
    )

    assert result == b"valid-payload"


def test_safe_reader_rejects_symbolic_link(
    tmp_path: Path,
) -> None:
    root = tmp_path / "root"
    root.mkdir()

    external_file = tmp_path / "external.payload"
    external_file.write_bytes(b"external-content")

    symbolic_link = root / "payload.payload"

    try:
        symbolic_link.symlink_to(external_file)
    except (OSError, NotImplementedError):
        pytest.skip(
            "O sistema operacional não permite criar links simbólicos "
            "neste ambiente de teste."
        )

    with pytest.raises(OSError):
        RawPayloadReconciliationService._read_regular_file_safely(
            path=symbolic_link,
            root=root,
        )


def test_safe_reader_rejects_directory(
    tmp_path: Path,
) -> None:
    root = tmp_path / "root"
    root.mkdir()

    directory = root / "payload.payload"
    directory.mkdir()

    with pytest.raises(OSError):
        RawPayloadReconciliationService._read_regular_file_safely(
            path=directory,
            root=root,
        )


def test_safe_reader_rejects_file_outside_root(
    tmp_path: Path,
) -> None:
    root = tmp_path / "root"
    root.mkdir()

    external_file = tmp_path / "external.payload"
    external_file.write_bytes(b"external-content")

    with pytest.raises(OSError):
        RawPayloadReconciliationService._read_regular_file_safely(
            path=external_file,
            root=root,
        )


def test_safe_reader_rejects_symbolic_link_ancestor(
    tmp_path: Path,
) -> None:
    root = tmp_path / "root"
    root.mkdir()

    external_directory = tmp_path / "external"
    external_directory.mkdir()

    external_file = external_directory / "payload.payload"
    external_file.write_bytes(b"external-content")

    symbolic_directory = root / "linked-directory"

    try:
        symbolic_directory.symlink_to(
            external_directory,
            target_is_directory=True,
        )
    except (OSError, NotImplementedError):
        pytest.skip(
            "O sistema operacional não permite criar links simbólicos "
            "neste ambiente de teste."
        )

    candidate = symbolic_directory / "payload.payload"

    with pytest.raises(OSError):
        RawPayloadReconciliationService._read_regular_file_safely(
            path=candidate,
            root=root,
        )


def test_safe_reader_detects_replacement_between_lstat_and_open(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = tmp_path / "root"
    root.mkdir()

    payload_path = root / "payload.payload"
    payload_path.write_bytes(b"original-content")

    external_file = tmp_path / "external.payload"
    external_file.write_bytes(b"external-content")

    original_open = os.open
    replacement_performed = False

    def replacing_open(
        path: str | bytes | os.PathLike[str],
        flags: int,
        *args: object,
        **kwargs: object,
    ) -> int:
        nonlocal replacement_performed

        if (
            Path(path) == payload_path
            and not replacement_performed
        ):
            replacement_performed = True
            payload_path.unlink()

            try:
                payload_path.symlink_to(external_file)
            except (OSError, NotImplementedError):
                pytest.skip(
                    "O sistema operacional não permite criar links "
                    "simbólicos neste ambiente de teste."
                )

        return original_open(
            path,
            flags,
            *args,
            **kwargs,
        )

    monkeypatch.setattr(os, "open", replacing_open)

    with pytest.raises(OSError):
        RawPayloadReconciliationService._read_regular_file_safely(
            path=payload_path,
            root=root,
        )

    assert replacement_performed is True


def test_safe_reader_rejects_non_regular_descriptor(
    tmp_path: Path,
) -> None:
    root = tmp_path / "root"
    root.mkdir()

    payload_path = root / "payload.payload"
    payload_path.write_bytes(b"regular-content")

    result = RawPayloadReconciliationService._read_regular_file_safely(
        path=payload_path,
        root=root,
    )

    assert result == b"regular-content"


def test_reconciliation_reports_symbolic_link_as_invalid_object(
    database_path: Path,
    payload_store: FileSystemRawPayloadStore,
    tmp_path: Path,
) -> None:
    # A reconciliação abre o DuckDB em modo read_only.
    # Portanto, o banco precisa existir antes da execução.
    create_database(database_path)

    service = RawPayloadReconciliationService(
        database_path=database_path,
        payload_store=payload_store,
    )

    external_file = tmp_path / "external.payload"
    external_file.write_bytes(b"external-content")

    payload_hash = "a" * 64

    target_directory = (
        payload_store.root
        / payload_hash[:2]
        / payload_hash[2:4]
    )

    target_directory.mkdir(parents=True)

    symbolic_link = (
        target_directory
        / f"{payload_hash}.payload"
    )

    try:
        symbolic_link.symlink_to(external_file)
    except (OSError, NotImplementedError):
        pytest.skip(
            "O sistema operacional não permite criar links simbólicos "
            "neste ambiente de teste."
        )

    report = service.reconcile()

    assert report.is_consistent is False
    assert report.count(ReconciliationStatus.INVALID_OBJECT) == 1
    assert report.physical_files_scanned == 1
