
"""Testes do armazenamento bruto imutável em sistema de arquivos."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest

from agente_financeiro.data.persistence.exceptions import (
    ImmutablePayloadConflictError,
    PayloadIntegrityError,
    PayloadNotFoundError,
    PersistenceTransactionError,
)
from agente_financeiro.data.persistence.filesystem import (
    FileSystemRawPayloadStore,
)


def expected_path(root: Path, payload: bytes) -> Path:
    """Calcula o endereço esperado de um payload."""

    payload_hash = hashlib.sha256(payload).hexdigest()

    return (
        root
        / payload_hash[:2]
        / payload_hash[2:4]
        / f"{payload_hash}.payload"
    )


def test_store_creates_content_addressed_payload(
    tmp_path: Path,
) -> None:
    store = FileSystemRawPayloadStore(tmp_path)
    payload = b'{"symbol":"PETR4","close":"35.80"}'

    record = store.store(
        payload=payload,
        media_type="application/json",
    )

    destination = expected_path(tmp_path, payload)

    assert destination.is_file()
    assert destination.read_bytes() == payload
    assert record.payload_sha256 == hashlib.sha256(payload).hexdigest()
    assert record.byte_size == len(payload)
    assert record.media_type == "application/json"
    assert record.compression is None
    assert record.storage_uri == destination.as_uri()


def test_read_returns_original_payload(
    tmp_path: Path,
) -> None:
    store = FileSystemRawPayloadStore(tmp_path)
    payload = b'{"source":"brapi","status":"received"}'

    record = store.store(
        payload=payload,
        media_type="application/json",
    )

    recovered = store.read(record.payload_sha256)

    assert recovered == payload
    assert hashlib.sha256(recovered).hexdigest() == record.payload_sha256


def test_store_deduplicates_identical_payloads(
    tmp_path: Path,
) -> None:
    store = FileSystemRawPayloadStore(tmp_path)
    payload = b"identical-payload"

    first = store.store(
        payload=payload,
        media_type="application/octet-stream",
    )

    second = store.store(
        payload=payload,
        media_type="application/octet-stream",
    )

    destination = expected_path(tmp_path, payload)

    assert first.payload_sha256 == second.payload_sha256
    assert first.storage_uri == second.storage_uri
    assert destination.is_file()

    payload_files = list(tmp_path.rglob("*.payload"))

    assert len(payload_files) == 1


def test_store_does_not_overwrite_existing_payload(
    tmp_path: Path,
) -> None:
    store = FileSystemRawPayloadStore(tmp_path)
    payload = b"immutable-original"

    first = store.store(
        payload=payload,
        media_type="application/octet-stream",
    )

    destination = expected_path(tmp_path, payload)
    original_content = destination.read_bytes()

    second = store.store(
        payload=payload,
        media_type="application/octet-stream",
    )

    assert second.payload_sha256 == first.payload_sha256
    assert destination.read_bytes() == original_content


def test_store_preserves_empty_payload(
    tmp_path: Path,
) -> None:
    store = FileSystemRawPayloadStore(tmp_path)

    record = store.store(
        payload=b"",
        media_type="application/octet-stream",
    )

    assert record.byte_size == 0
    assert store.read(record.payload_sha256) == b""


def test_store_rejects_non_bytes_payload(
    tmp_path: Path,
) -> None:
    store = FileSystemRawPayloadStore(tmp_path)

    with pytest.raises(TypeError):
        store.store(
            payload=bytearray(b"payload"),  # type: ignore[arg-type]
            media_type="application/octet-stream",
        )


@pytest.mark.parametrize(
    "media_type",
    [
        "",
        " ",
        "x" * 129,
    ],
)
def test_store_rejects_invalid_media_type(
    tmp_path: Path,
    media_type: str,
) -> None:
    store = FileSystemRawPayloadStore(tmp_path)

    with pytest.raises(ValueError):
        store.store(
            payload=b"payload",
            media_type=media_type,
        )


def test_read_rejects_invalid_sha256(
    tmp_path: Path,
) -> None:
    store = FileSystemRawPayloadStore(tmp_path)

    with pytest.raises(PayloadIntegrityError):
        store.read("invalid-hash")


def test_read_rejects_missing_payload(
    tmp_path: Path,
) -> None:
    store = FileSystemRawPayloadStore(tmp_path)

    valid_hash = hashlib.sha256(b"missing").hexdigest()

    with pytest.raises(PayloadNotFoundError):
        store.read(valid_hash)


def test_read_detects_corrupted_payload(
    tmp_path: Path,
) -> None:
    store = FileSystemRawPayloadStore(tmp_path)
    payload = b"original-content"

    record = store.store(
        payload=payload,
        media_type="application/octet-stream",
    )

    destination = expected_path(tmp_path, payload)
    destination.write_bytes(b"corrupted-content")

    with pytest.raises(PayloadIntegrityError):
        store.read(record.payload_sha256)


def test_store_rejects_corrupted_existing_object(
    tmp_path: Path,
) -> None:
    store = FileSystemRawPayloadStore(tmp_path)
    payload = b"expected-content"

    destination = expected_path(tmp_path, payload)
    destination.parent.mkdir(parents=True)
    destination.write_bytes(b"different-content")

    with pytest.raises(PayloadIntegrityError):
        store.store(
            payload=payload,
            media_type="application/octet-stream",
        )

    assert destination.read_bytes() == b"different-content"


def test_store_rejects_non_regular_existing_object(
    tmp_path: Path,
) -> None:
    store = FileSystemRawPayloadStore(tmp_path)
    payload = b"expected-content"

    destination = expected_path(tmp_path, payload)
    destination.mkdir(parents=True)

    with pytest.raises(ImmutablePayloadConflictError):
        store.store(
            payload=payload,
            media_type="application/octet-stream",
        )

    assert destination.is_dir()


def test_store_cleans_temporary_file_after_success(
    tmp_path: Path,
) -> None:
    store = FileSystemRawPayloadStore(tmp_path)

    store.store(
        payload=b"temporary-cleanup-success",
        media_type="application/octet-stream",
    )

    temporary_files = list(tmp_path.rglob(".payload-*.tmp"))

    assert temporary_files == []


def test_store_cleans_temporary_file_after_promotion_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = FileSystemRawPayloadStore(tmp_path)

    def fail_link(
        source: str | Path,
        destination: str | Path,
    ) -> None:
        raise OSError("Falha simulada na promoção.")

    monkeypatch.setattr(
        "agente_financeiro.data.persistence.filesystem.os.link",
        fail_link,
    )

    with pytest.raises(PersistenceTransactionError):
        store.store(
            payload=b"promotion-failure",
            media_type="application/octet-stream",
        )

    temporary_files = list(tmp_path.rglob(".payload-*.tmp"))
    payload_files = list(tmp_path.rglob("*.payload"))

    assert temporary_files == []
    assert payload_files == []


def test_store_creates_required_directory_structure(
    tmp_path: Path,
) -> None:
    root = tmp_path / "nested" / "raw"
    store = FileSystemRawPayloadStore(root)

    payload = b"directory-structure"

    record = store.store(
        payload=payload,
        media_type="application/octet-stream",
    )

    destination = expected_path(root, payload)

    assert root.is_dir()
    assert destination.is_file()
    assert record.storage_uri == destination.as_uri()


def test_read_rejects_directory_at_payload_address(
    tmp_path: Path,
) -> None:
    store = FileSystemRawPayloadStore(tmp_path)
    payload = b"not-a-regular-file"

    payload_hash = hashlib.sha256(payload).hexdigest()
    destination = expected_path(tmp_path, payload)
    destination.mkdir(parents=True)

    with pytest.raises(PayloadIntegrityError):
        store.read(payload_hash)


def test_read_rejects_symbolic_link(
    tmp_path: Path,
) -> None:
    store = FileSystemRawPayloadStore(tmp_path)

    payload = b"expected-payload"
    payload_hash = hashlib.sha256(payload).hexdigest()

    destination = expected_path(tmp_path, payload)
    destination.parent.mkdir(parents=True)

    external_file = tmp_path / "external.payload"
    external_file.write_bytes(payload)

    try:
        destination.symlink_to(external_file)
    except (OSError, NotImplementedError):
        pytest.skip(
            "O sistema operacional não permite criar links simbólicos."
        )

    with pytest.raises(PayloadIntegrityError):
        store.read(payload_hash)


def test_read_detects_replacement_between_lstat_and_open(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = FileSystemRawPayloadStore(tmp_path)

    payload = b"expected-payload"
    payload_hash = hashlib.sha256(payload).hexdigest()

    destination = expected_path(tmp_path, payload)
    destination.parent.mkdir(parents=True)
    destination.write_bytes(payload)

    external_file = tmp_path / "external.payload"
    external_file.write_bytes(payload)

    original_open = os.open
    replacement_performed = False

    def replacing_open(
        path: str | bytes | os.PathLike[str],
        flags: int,
        *args: object,
        **kwargs: object,
    ) -> int:
        nonlocal replacement_performed

        if Path(path) == destination and not replacement_performed:
            replacement_performed = True
            destination.unlink()

            try:
                destination.symlink_to(external_file)
            except (OSError, NotImplementedError):
                pytest.skip(
                    "O sistema operacional não permite criar links simbólicos."
                )

        return original_open(
            path,
            flags,
            *args,
            **kwargs,
        )

    monkeypatch.setattr(os, "open", replacing_open)

    with pytest.raises(PayloadIntegrityError):
        store.read(payload_hash)

    assert replacement_performed is True


def test_store_rejects_symbolic_link_at_existing_address(
    tmp_path: Path,
) -> None:
    store = FileSystemRawPayloadStore(tmp_path)

    payload = b"expected-payload"
    destination = expected_path(tmp_path, payload)

    destination.parent.mkdir(parents=True)

    external_file = tmp_path / "external.payload"
    external_file.write_bytes(payload)

    try:
        destination.symlink_to(external_file)
    except (OSError, NotImplementedError):
        pytest.skip(
            "O sistema operacional não permite criar links simbólicos."
        )

    with pytest.raises(ImmutablePayloadConflictError):
        store.store(
            payload=payload,
            media_type="application/octet-stream",
        )


def test_read_detects_corruption_after_safe_open(
    tmp_path: Path,
) -> None:
    store = FileSystemRawPayloadStore(tmp_path)

    original_payload = b"original-content"

    record = store.store(
        payload=original_payload,
        media_type="application/octet-stream",
    )

    destination = expected_path(tmp_path, original_payload)
    destination.write_bytes(b"corrupted-content")

    with pytest.raises(PayloadIntegrityError):
        store.read(record.payload_sha256)


def test_store_preserves_existing_payload_after_deduplication(
    tmp_path: Path,
) -> None:
    store = FileSystemRawPayloadStore(tmp_path)

    payload = b"immutable-payload"

    first = store.store(
        payload=payload,
        media_type="application/octet-stream",
    )

    second = store.store(
        payload=payload,
        media_type="application/octet-stream",
    )

    destination = expected_path(tmp_path, payload)

    assert first.payload_sha256 == second.payload_sha256
    assert destination.read_bytes() == payload
    assert store.read(first.payload_sha256) == payload
