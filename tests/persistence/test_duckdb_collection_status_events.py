
"""Testes do repositório DuckDB de eventos de estado das coletas."""

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from agente_financeiro.data.persistence.duckdb.connection import (
    DuckDBConnectionManager,
)
from agente_financeiro.data.persistence.duckdb.repositories import (
    DuckDBCollectionRepository,
    DuckDBCollectionStatusEventRepository,
)
from agente_financeiro.data.persistence.exceptions import (
    PersistenceTransactionError,
    ReferentialIntegrityError,
)
from agente_financeiro.data.persistence.models import (
    CollectionRun,
    CollectionStatus,
    CollectionStatusEvent,
)


@pytest.fixture
def repository_context(tmp_path):
    """Disponibiliza os repositórios sobre uma conexão DuckDB."""

    manager = DuckDBConnectionManager(
        tmp_path / "collection_status_events.duckdb"
    )
    manager.initialize()

    connection = manager._connection

    assert connection is not None

    context = {
        "manager": manager,
        "connection": connection,
        "collections": DuckDBCollectionRepository(connection),
        "status_events": DuckDBCollectionStatusEventRepository(
            connection
        ),
    }

    yield context

    manager.close()


def persist(manager, operation) -> None:
    """Executa uma operação dentro de uma transação gerenciada."""

    manager.begin_transaction()

    try:
        operation()
    except BaseException:
        manager.finish_transaction(commit=False)
        raise
    else:
        manager.finish_transaction(commit=True)


def create_dependencies(
    connection,
    *,
    requested_at: datetime,
    payload_sha256: str = "a" * 64,
    link_evidence: bool = True,
) -> dict[str, UUID | str | datetime]:
    """Cria fonte, payload, evidência e proveniência para os testes."""

    received_at = requested_at + timedelta(seconds=1)

    source_id = uuid4()
    evidence_id = uuid4()
    provenance_id = uuid4()

    connection.execute(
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
            source_id,
            "test",
            "Test Source",
            "Test Publisher",
            "official",
            None,
            None,
            None,
            True,
            "Fonte utilizada nos testes.",
        ],
    )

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
            f"file:///test/{uuid4()}.payload",
            "application/json",
            128,
            None,
            received_at,
        ],
    )

    connection.execute(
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
            evidence_id,
            source_id,
            "API_RESPONSE",
            "Resposta de teste",
            None,
            None,
            payload_sha256,
            "Evidência utilizada nos testes.",
        ],
    )

    connection.execute(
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
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            provenance_id,
            source_id,
            "API",
            received_at,
            None,
            None,
            "https://example.test/data",
            payload_sha256,
            None,
            None,
        ],
    )

    if link_evidence:
        connection.execute(
            """
            INSERT INTO provenance_evidence (
                source_id,
                provenance_id,
                evidence_id
            )
            VALUES (?, ?, ?)
            """,
            [
                source_id,
                provenance_id,
                evidence_id,
            ],
        )

    return {
        "source_id": source_id,
        "evidence_id": evidence_id,
        "provenance_id": provenance_id,
        "payload_sha256": payload_sha256,
        "received_at": received_at,
    }


def create_collection(
    repository_context,
    *,
    status: CollectionStatus = CollectionStatus.RECEIVED,
    collection_id: UUID | None = None,
    requested_at: datetime | None = None,
) -> CollectionRun:
    """Cria dependências e registra uma coleta válida."""

    manager = repository_context["manager"]
    connection = repository_context["connection"]
    collections = repository_context["collections"]

    now = datetime.now(UTC).replace(microsecond=0)

    requested = requested_at or now
    identifier = collection_id or uuid4()

    dependencies: dict[str, UUID | str | datetime] = {}

    def operation() -> None:
        dependencies.update(
            create_dependencies(
                connection,
                requested_at=requested,
            )
        )

        collection = CollectionRun(
            collection_id=identifier,
            source_id=dependencies["source_id"],
            evidence_id=dependencies["evidence_id"],
            provenance_id=dependencies["provenance_id"],
            payload_sha256=dependencies["payload_sha256"],
            request_uri="https://example.test/data",
            symbol="PETR4",
            interval="1d",
            price_basis="unadjusted",
            parser_version="1.0.0",
            requested_at=requested,
            received_at=dependencies["received_at"],
            status=status,
            error_code=(
                "TEST_FAILURE"
                if status == CollectionStatus.FAILED
                else None
            ),
            error_message=(
                "Falha simulada"
                if status == CollectionStatus.FAILED
                else None
            ),
        )

        collections.add(collection)

    persist(manager, operation)

    result = collections.get(identifier)

    assert result is not None

    return result


def make_event(
    collection_id: UUID,
    *,
    sequence_no: int,
    status: CollectionStatus,
    occurred_at: datetime,
) -> CollectionStatusEvent:
    """Cria um evento válido para os testes."""

    failed = status == CollectionStatus.FAILED

    return CollectionStatusEvent(
        collection_id=collection_id,
        sequence_no=sequence_no,
        status=status,
        occurred_at=occurred_at,
        error_code="TEST_FAILURE" if failed else None,
        error_message="Falha simulada" if failed else None,
    )


def test_collection_creation_records_initial_received_event(
    repository_context,
) -> None:
    """A criação da coleta deve registrar RECEIVED automaticamente."""

    collection = create_collection(repository_context)

    events = repository_context["status_events"].list_by_collection(
        collection.collection_id
    )

    assert len(events) == 1

    event = events[0]

    assert event.collection_id == collection.collection_id
    assert event.sequence_no == 1
    assert event.status == CollectionStatus.RECEIVED
    assert event.error_code is None
    assert event.error_message is None


def test_collection_creation_failed_records_received_and_failed(
    repository_context,
) -> None:
    """Uma coleta que falha inicialmente mantém os dois eventos."""

    collection = create_collection(
        repository_context,
        status=CollectionStatus.FAILED,
    )

    events = repository_context["status_events"].list_by_collection(
        collection.collection_id
    )

    assert len(events) == 2

    assert events[0].sequence_no == 1
    assert events[0].status == CollectionStatus.RECEIVED

    assert events[1].sequence_no == 2
    assert events[1].status == CollectionStatus.FAILED
    assert events[1].error_code == "TEST_FAILURE"
    assert events[1].error_message == "Falha simulada"

    current = repository_context["collections"].get(
        collection.collection_id
    )

    assert current is not None
    assert current.status == CollectionStatus.FAILED
    assert current.error_code == "TEST_FAILURE"
    assert current.error_message == "Falha simulada"


def test_received_transitions_to_normalized(
    repository_context,
) -> None:
    """RECEIVED pode avançar para NORMALIZED."""

    collection = create_collection(repository_context)

    event = make_event(
        collection.collection_id,
        sequence_no=2,
        status=CollectionStatus.NORMALIZED,
        occurred_at=collection.received_at + timedelta(seconds=1),
    )

    persist(
        repository_context["manager"],
        lambda: repository_context["status_events"].add(event),
    )

    updated = repository_context["collections"].get(
        collection.collection_id
    )

    assert updated is not None
    assert updated.status == CollectionStatus.NORMALIZED

    events = repository_context["status_events"].list_by_collection(
        collection.collection_id
    )

    assert [item.status for item in events] == [
        CollectionStatus.RECEIVED,
        CollectionStatus.NORMALIZED,
    ]


@pytest.mark.parametrize(
    "target_status",
    [
        CollectionStatus.VALIDATED,
        CollectionStatus.PARTIAL,
        CollectionStatus.FAILED,
    ],
)
def test_normalized_transitions_to_allowed_terminal_states(
    repository_context,
    target_status,
) -> None:
    """NORMALIZED pode avançar para VALIDATED, PARTIAL ou FAILED."""

    collection = create_collection(repository_context)

    normalized_at = (
        collection.received_at + timedelta(seconds=1)
    )

    normalized_event = make_event(
        collection.collection_id,
        sequence_no=2,
        status=CollectionStatus.NORMALIZED,
        occurred_at=normalized_at,
    )

    target_event = make_event(
        collection.collection_id,
        sequence_no=3,
        status=target_status,
        occurred_at=normalized_at + timedelta(seconds=1),
    )

    def operation() -> None:
        repository_context["status_events"].add(normalized_event)
        repository_context["status_events"].add(target_event)

    persist(repository_context["manager"], operation)

    updated = repository_context["collections"].get(
        collection.collection_id
    )

    assert updated is not None
    assert updated.status == target_status

    events = repository_context["status_events"].list_by_collection(
        collection.collection_id
    )

    assert [item.status for item in events] == [
        CollectionStatus.RECEIVED,
        CollectionStatus.NORMALIZED,
        target_status,
    ]

    if target_status == CollectionStatus.FAILED:
        assert updated.error_code == "TEST_FAILURE"
        assert updated.error_message == "Falha simulada"
    else:
        assert updated.error_code is None
        assert updated.error_message is None


def test_repository_rejects_manual_received_event(
    repository_context,
) -> None:
    """RECEIVED não pode ser inserido manualmente."""

    collection = create_collection(repository_context)

    event = make_event(
        collection.collection_id,
        sequence_no=2,
        status=CollectionStatus.RECEIVED,
        occurred_at=collection.received_at + timedelta(seconds=1),
    )

    with pytest.raises(ValueError, match="RECEIVED"):
        repository_context["status_events"].add(event)


def test_repository_rejects_non_consecutive_sequence(
    repository_context,
) -> None:
    """A sequência deve ser exatamente a anterior mais um."""

    collection = create_collection(repository_context)

    event = make_event(
        collection.collection_id,
        sequence_no=3,
        status=CollectionStatus.NORMALIZED,
        occurred_at=collection.received_at + timedelta(seconds=1),
    )

    with pytest.raises(
        PersistenceTransactionError,
        match="sequência",
    ):
        persist(
            repository_context["manager"],
            lambda: repository_context["status_events"].add(event),
        )

    events = repository_context["status_events"].list_by_collection(
        collection.collection_id
    )

    assert len(events) == 1


@pytest.mark.parametrize(
    "target_status",
    [
        CollectionStatus.VALIDATED,
        CollectionStatus.PARTIAL,
    ],
)
def test_repository_rejects_invalid_received_transition(
    repository_context,
    target_status,
) -> None:
    """RECEIVED não pode avançar diretamente para estado terminal."""

    collection = create_collection(repository_context)

    event = make_event(
        collection.collection_id,
        sequence_no=2,
        status=target_status,
        occurred_at=collection.received_at + timedelta(seconds=1),
    )

    with pytest.raises(
        PersistenceTransactionError,
        match="Transição inválida",
    ):
        persist(
            repository_context["manager"],
            lambda: repository_context["status_events"].add(event),
        )

    updated = repository_context["collections"].get(
        collection.collection_id
    )

    assert updated is not None
    assert updated.status == CollectionStatus.RECEIVED


def test_repository_uses_latest_event_as_current_collection_state(
    repository_context,
) -> None:
    """
    O último evento determina o estado atual sem atualizar collection_runs.
    """

    collection = create_collection(repository_context)

    connection = repository_context["connection"]
    manager = repository_context["manager"]
    status_events = repository_context["status_events"]
    collections = repository_context["collections"]

    event = make_event(
        collection.collection_id,
        sequence_no=2,
        status=CollectionStatus.NORMALIZED,
        occurred_at=collection.received_at + timedelta(seconds=1),
    )

    persist(
        manager,
        lambda: status_events.add(event),
    )

    base_row = connection.execute(
        """
        SELECT
            status,
            error_code,
            error_message
        FROM collection_runs
        WHERE collection_id = ?
        """,
        [collection.collection_id],
    ).fetchone()

    assert base_row is not None

    # A linha-base não é atualizada pela transição.
    assert base_row[0] == CollectionStatus.RECEIVED.value
    assert base_row[1] is None
    assert base_row[2] is None

    # O repositório apresenta o estado corrente derivado do histórico.
    current = collections.get(collection.collection_id)

    assert current is not None
    assert current.status == CollectionStatus.NORMALIZED
    assert current.error_code is None
    assert current.error_message is None

    history = status_events.list_by_collection(
        collection.collection_id
    )

    assert [item.sequence_no for item in history] == [1, 2]

    assert [item.status for item in history] == [
        CollectionStatus.RECEIVED,
        CollectionStatus.NORMALIZED,
    ]


@pytest.mark.parametrize(
    "terminal_status",
    [
        CollectionStatus.VALIDATED,
        CollectionStatus.PARTIAL,
        CollectionStatus.FAILED,
    ],
)
def test_terminal_state_rejects_further_transitions(
    repository_context,
    terminal_status,
) -> None:
    """Estados terminais não permitem novas transições."""

    if terminal_status == CollectionStatus.FAILED:
        collection = create_collection(
            repository_context,
            status=CollectionStatus.FAILED,
        )
        next_sequence = 3
    else:
        collection = create_collection(repository_context)

        normalized_at = (
            collection.received_at + timedelta(seconds=1)
        )

        events = [
            make_event(
                collection.collection_id,
                sequence_no=2,
                status=CollectionStatus.NORMALIZED,
                occurred_at=normalized_at,
            ),
            make_event(
                collection.collection_id,
                sequence_no=3,
                status=terminal_status,
                occurred_at=normalized_at + timedelta(seconds=1),
            ),
        ]

        def operation() -> None:
            for event in events:
                repository_context["status_events"].add(event)

        persist(repository_context["manager"], operation)

        next_sequence = 4

    next_event = make_event(
        collection.collection_id,
        sequence_no=next_sequence,
        status=CollectionStatus.NORMALIZED,
        occurred_at=collection.received_at + timedelta(minutes=1),
    )

    with pytest.raises(
        PersistenceTransactionError,
        match="Transição inválida",
    ):
        persist(
            repository_context["manager"],
            lambda: repository_context["status_events"].add(
                next_event
            ),
        )

    updated = repository_context["collections"].get(
        collection.collection_id
    )

    assert updated is not None
    assert updated.status == terminal_status


def test_repository_rejects_event_before_previous_timestamp(
    repository_context,
) -> None:
    """O timestamp de uma transição não pode regredir."""

    collection = create_collection(repository_context)

    event = make_event(
        collection.collection_id,
        sequence_no=2,
        status=CollectionStatus.NORMALIZED,
        occurred_at=collection.received_at - timedelta(seconds=1),
    )

    with pytest.raises(
        PersistenceTransactionError,
        match="anteceder",
    ):
        persist(
            repository_context["manager"],
            lambda: repository_context["status_events"].add(event),
        )

    events = repository_context["status_events"].list_by_collection(
        collection.collection_id
    )

    assert len(events) == 1


def test_repository_rejects_event_for_unknown_collection(
    repository_context,
) -> None:
    """Não é possível registrar evento de coleta inexistente."""

    event = make_event(
        uuid4(),
        sequence_no=2,
        status=CollectionStatus.NORMALIZED,
        occurred_at=datetime.now(UTC),
    )

    with pytest.raises(ReferentialIntegrityError):
        persist(
            repository_context["manager"],
            lambda: repository_context["status_events"].add(event),
        )


def test_transition_rollback_preserves_collection_and_history(
    repository_context,
) -> None:
    """Rollback deve reverter a inserção do evento."""

    collection = create_collection(repository_context)

    event = make_event(
        collection.collection_id,
        sequence_no=2,
        status=CollectionStatus.NORMALIZED,
        occurred_at=collection.received_at + timedelta(seconds=1),
    )

    manager = repository_context["manager"]
    status_events = repository_context["status_events"]

    manager.begin_transaction()

    status_events.add(event)

    manager.finish_transaction(commit=False)

    updated = repository_context["collections"].get(
        collection.collection_id
    )

    assert updated is not None
    assert updated.status == CollectionStatus.RECEIVED

    events = status_events.list_by_collection(
        collection.collection_id
    )

    assert len(events) == 1
    assert events[0].status == CollectionStatus.RECEIVED


def test_event_history_is_returned_in_sequence_order(
    repository_context,
) -> None:
    """O histórico deve preservar a ordem sequencial dos eventos."""

    collection = create_collection(repository_context)

    normalized_at = (
        collection.received_at + timedelta(seconds=1)
    )

    events_to_add = [
        make_event(
            collection.collection_id,
            sequence_no=2,
            status=CollectionStatus.NORMALIZED,
            occurred_at=normalized_at,
        ),
        make_event(
            collection.collection_id,
            sequence_no=3,
            status=CollectionStatus.VALIDATED,
            occurred_at=normalized_at + timedelta(seconds=1),
        ),
    ]

    def operation() -> None:
        for event in events_to_add:
            repository_context["status_events"].add(event)

    persist(repository_context["manager"], operation)

    history = repository_context["status_events"].list_by_collection(
        collection.collection_id
    )

    assert [event.sequence_no for event in history] == [1, 2, 3]

    assert [event.status for event in history] == [
        CollectionStatus.RECEIVED,
        CollectionStatus.NORMALIZED,
        CollectionStatus.VALIDATED,
    ]


def test_repository_uses_same_connection_as_manager(
    repository_context,
) -> None:
    """O repositório deve compartilhar a conexão gerenciada."""

    connection = repository_context["connection"]

    assert repository_context["collections"]._connection is connection
    assert repository_context["status_events"]._connection is connection


def test_collection_accepts_matching_payload_and_provenance(
    repository_context,
) -> None:
    """Payload e proveniência com o mesmo SHA-256 são aceitos."""

    collection = create_collection(repository_context)

    assert collection.payload_sha256 == "a" * 64


def test_collection_rejects_payload_hash_mismatch(
    repository_context,
) -> None:
    """O SHA-256 da coleta deve corresponder ao da proveniência."""

    manager = repository_context["manager"]
    connection = repository_context["connection"]
    collections = repository_context["collections"]

    original = create_collection(repository_context)

    invalid_collection = CollectionRun(
        collection_id=uuid4(),
        source_id=original.source_id,
        evidence_id=original.evidence_id,
        provenance_id=original.provenance_id,
        payload_sha256="b" * 64,
        request_uri=original.request_uri,
        symbol=original.symbol,
        interval=original.interval,
        price_basis=original.price_basis,
        parser_version=original.parser_version,
        requested_at=original.requested_at,
        received_at=original.received_at,
        status=CollectionStatus.RECEIVED,
    )

    with pytest.raises(
        ReferentialIntegrityError,
        match="SHA-256",
    ):
        persist(
            manager,
            lambda: collections.add(invalid_collection),
        )

    assert collections.get(invalid_collection.collection_id) is None

    event_count = connection.execute(
        """
        SELECT COUNT(*)
        FROM collection_status_events
        WHERE collection_id = ?
        """,
        [invalid_collection.collection_id],
    ).fetchone()[0]

    assert event_count == 0


def test_collection_rejects_evidence_not_linked_to_provenance(
    repository_context,
) -> None:
    """A evidência precisa estar vinculada à proveniência da coleta."""

    manager = repository_context["manager"]
    connection = repository_context["connection"]
    collections = repository_context["collections"]

    original = create_collection(repository_context)

    def remove_relation() -> None:
        connection.execute(
            """
            DELETE FROM provenance_evidence
            WHERE provenance_id = ?
              AND evidence_id = ?
            """,
            [
                original.provenance_id,
                original.evidence_id,
            ],
        )

    persist(manager, remove_relation)

    invalid_collection = CollectionRun(
        collection_id=uuid4(),
        source_id=original.source_id,
        evidence_id=original.evidence_id,
        provenance_id=original.provenance_id,
        payload_sha256=original.payload_sha256,
        request_uri=original.request_uri,
        symbol=original.symbol,
        interval=original.interval,
        price_basis=original.price_basis,
        parser_version=original.parser_version,
        requested_at=original.requested_at,
        received_at=original.received_at,
        status=CollectionStatus.RECEIVED,
    )

    with pytest.raises(
        ReferentialIntegrityError,
        match="não está vinculada",
    ):
        persist(
            manager,
            lambda: collections.add(invalid_collection),
        )

    assert collections.get(invalid_collection.collection_id) is None

    event_count = connection.execute(
        """
        SELECT COUNT(*)
        FROM collection_status_events
        WHERE collection_id = ?
        """,
        [invalid_collection.collection_id],
    ).fetchone()[0]

    assert event_count == 0


def test_failed_collection_without_received_payload_is_accepted(
    repository_context,
) -> None:
    """Uma falha anterior à resposta não exige payload ou evidência."""

    manager = repository_context["manager"]
    connection = repository_context["connection"]
    collections = repository_context["collections"]
    status_events = repository_context["status_events"]

    source_id = uuid4()
    collection_id = uuid4()
    requested_at = datetime.now(UTC).replace(microsecond=0)

    def operation() -> None:
        connection.execute(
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
                source_id,
                "test",
                "Test Source",
                "Test Publisher",
                "official",
                None,
                None,
                None,
                True,
                "Fonte utilizada nos testes.",
            ],
        )

        collection = CollectionRun(
            collection_id=collection_id,
            source_id=source_id,
            evidence_id=None,
            provenance_id=None,
            payload_sha256=None,
            request_uri="https://example.test/data",
            symbol="PETR4",
            interval="1d",
            price_basis="unadjusted",
            parser_version="1.0.0",
            requested_at=requested_at,
            received_at=None,
            status=CollectionStatus.FAILED,
            error_code="PROVIDER_UNAVAILABLE",
            error_message="O provider não respondeu.",
        )

        collections.add(collection)

    persist(manager, operation)

    result = collections.get(collection_id)

    assert result is not None
    assert result.status == CollectionStatus.FAILED
    assert result.payload_sha256 is None
    assert result.evidence_id is None
    assert result.provenance_id is None
    assert result.received_at is None

    history = status_events.list_by_collection(collection_id)

    assert [event.status for event in history] == [
        CollectionStatus.RECEIVED,
        CollectionStatus.FAILED,
    ]


def test_collection_integrity_failure_rolls_back_base_and_events(
    repository_context,
) -> None:
    """Falha semântica não pode deixar coleta ou eventos parciais."""

    manager = repository_context["manager"]
    connection = repository_context["connection"]
    collections = repository_context["collections"]

    requested_at = datetime.now(UTC).replace(microsecond=0)

    dependencies: dict[str, UUID | str | datetime] = {}
    collection_id = uuid4()

    def operation() -> None:
        dependencies.update(
            create_dependencies(
                connection,
                requested_at=requested_at,
                link_evidence=False,
            )
        )

        invalid_collection = CollectionRun(
            collection_id=collection_id,
            source_id=dependencies["source_id"],
            evidence_id=dependencies["evidence_id"],
            provenance_id=dependencies["provenance_id"],
            payload_sha256=dependencies["payload_sha256"],
            request_uri="https://example.test/data",
            symbol="PETR4",
            interval="1d",
            price_basis="unadjusted",
            parser_version="1.0.0",
            requested_at=requested_at,
            received_at=dependencies["received_at"],
            status=CollectionStatus.RECEIVED,
        )

        collections.add(invalid_collection)

    with pytest.raises(
        ReferentialIntegrityError,
        match="não está vinculada",
    ):
        persist(manager, operation)

    assert collections.get(collection_id) is None

    collection_count = connection.execute(
        """
        SELECT COUNT(*)
        FROM collection_runs
        WHERE collection_id = ?
        """,
        [collection_id],
    ).fetchone()[0]

    event_count = connection.execute(
        """
        SELECT COUNT(*)
        FROM collection_status_events
        WHERE collection_id = ?
        """,
        [collection_id],
    ).fetchone()[0]

    assert collection_count == 0
    assert event_count == 0

    # As dependências criadas na mesma transação também devem
    # ter sido revertidas.
    if dependencies:
        provenance_count = connection.execute(
            """
            SELECT COUNT(*)
            FROM provenance_records
            WHERE provenance_id = ?
            """,
            [dependencies["provenance_id"]],
        ).fetchone()[0]

        assert provenance_count == 0
