
"""Testes do repositório DuckDB de payloads brutos."""

from datetime import UTC, datetime

import pytest

from agente_financeiro.data.persistence.duckdb.connection import (
    DuckDBConnectionManager,
)
from agente_financeiro.data.persistence.duckdb.repositories import (
    DuckDBRawPayloadRepository,
)
from agente_financeiro.data.persistence.exceptions import (
    ImmutablePayloadConflictError,
)
from agente_financeiro.data.persistence.models import RawPayloadRecord


def make_payload(
    *,
    payload_sha256: str = "a" * 64,
    storage_uri: str = "file:///raw/aa/bb/payload.payload",
    media_type: str = "application/json",
    byte_size: int = 1024,
    compression: str | None = None,
    created_at: datetime | None = None,
) -> RawPayloadRecord:
    """Cria metadados válidos para os testes."""

    return RawPayloadRecord(
        payload_sha256=payload_sha256,
        storage_uri=storage_uri,
        media_type=media_type,
        byte_size=byte_size,
        compression=compression,
        created_at=created_at or datetime(
            2026,
            12,
            29,
            15,
            0,
            tzinfo=UTC,
        ),
    )


@pytest.fixture
def repository_context(tmp_path):
    """Disponibiliza gerenciador e repositório DuckDB."""

    manager = DuckDBConnectionManager(
        tmp_path / "database.duckdb"
    )
    manager.initialize()

    connection = manager._connection

    assert connection is not None

    repository = DuckDBRawPayloadRepository(connection)

    yield manager, repository

    manager.close()


def persist(
    manager: DuckDBConnectionManager,
    operation,
) -> None:
    """Executa uma operação dentro de uma transação gerenciada."""

    manager.begin_transaction()

    try:
        operation()
    except BaseException:
        manager.finish_transaction(commit=False)
        raise
    else:
        manager.finish_transaction(commit=True)


def test_add_and_get_payload(repository_context) -> None:
    manager, repository = repository_context
    payload = make_payload()

    persist(
        manager,
        lambda: repository.add(payload),
    )

    result = repository.get(payload.payload_sha256)

    assert result == payload


def test_get_returns_none_for_unknown_hash(repository_context) -> None:
    _, repository = repository_context

    result = repository.get("b" * 64)

    assert result is None


def test_add_same_payload_is_idempotent(repository_context) -> None:
    manager, repository = repository_context
    payload = make_payload()

    def operation() -> None:
        repository.add(payload)
        repository.add(payload)

    persist(manager, operation)

    result = repository.get(payload.payload_sha256)

    assert result == payload

    connection = manager._connection

    assert connection is not None

    count = connection.execute(
        """
        SELECT COUNT(*)
        FROM raw_payloads
        WHERE payload_sha256 = ?
        """,
        [payload.payload_sha256],
    ).fetchone()

    assert count == (1,)


def test_add_rejects_divergent_metadata_for_same_hash(
    repository_context,
) -> None:
    manager, repository = repository_context

    original = make_payload()

    persist(
        manager,
        lambda: repository.add(original),
    )

    conflicting = make_payload(
        payload_sha256=original.payload_sha256,
        media_type="application/octet-stream",
    )

    with pytest.raises(ImmutablePayloadConflictError):
        persist(
            manager,
            lambda: repository.add(conflicting),
        )

    assert repository.get(original.payload_sha256) == original


def test_add_does_not_overwrite_existing_storage_uri(
    repository_context,
) -> None:
    manager, repository = repository_context

    original = make_payload()

    persist(
        manager,
        lambda: repository.add(original),
    )

    conflicting = make_payload(
        payload_sha256=original.payload_sha256,
        storage_uri="file:///different/location.payload",
    )

    with pytest.raises(ImmutablePayloadConflictError):
        persist(
            manager,
            lambda: repository.add(conflicting),
        )

    assert repository.get(original.payload_sha256) == original


def test_add_preserves_compression_metadata(
    repository_context,
) -> None:
    manager, repository = repository_context

    payload = make_payload(
        compression="gzip",
    )

    persist(
        manager,
        lambda: repository.add(payload),
    )

    result = repository.get(payload.payload_sha256)

    assert result is not None
    assert result.compression == "gzip"


def test_add_preserves_zero_byte_size(repository_context) -> None:
    manager, repository = repository_context

    payload = make_payload(byte_size=0)

    persist(
        manager,
        lambda: repository.add(payload),
    )

    result = repository.get(payload.payload_sha256)

    assert result is not None
    assert result.byte_size == 0


def test_transaction_rollback_does_not_persist_payload(
    repository_context,
) -> None:
    manager, repository = repository_context
    payload = make_payload()

    manager.begin_transaction()

    repository.add(payload)

    manager.finish_transaction(commit=False)

    assert repository.get(payload.payload_sha256) is None


def test_repository_does_not_open_an_independent_connection(
    repository_context,
) -> None:
    manager, repository = repository_context

    connection = manager._connection

    assert connection is not None

    assert repository._connection is connection


def test_list_all_returns_payloads_in_sha256_order(
    repository_context,
) -> None:
    """Lista payloads em ordem determinística de SHA-256."""

    manager, repository = repository_context

    payload_b = make_payload(
        payload_sha256="b" * 64,
        storage_uri="file:///raw/bb/bb/payload.payload",
    )

    payload_a = make_payload(
        payload_sha256="a" * 64,
        storage_uri="file:///raw/aa/aa/payload.payload",
    )

    def operation() -> None:
        repository.add(payload_b)
        repository.add(payload_a)

    persist(manager, operation)

    result = repository.list_all()

    assert isinstance(result, tuple)
    assert result == (payload_a, payload_b)


def test_list_all_returns_empty_sequence_when_no_payload_exists(
    repository_context,
) -> None:
    """Retorna sequência vazia quando não existem payloads."""

    _, repository = repository_context

    result = repository.list_all()

    assert result == ()
    assert isinstance(result, tuple)
