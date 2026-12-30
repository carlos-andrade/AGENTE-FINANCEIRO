
"""Testes dos repositórios DuckDB de fontes, evidências e proveniência."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from agente_financeiro.core.enums import SourceTier
from agente_financeiro.core.evidence import (
    EvidenceRecord,
    EvidenceType,
    IngestionMethod,
    ProvenanceRecord,
    SourceReference,
)
from agente_financeiro.data.persistence.duckdb.connection import (
    DuckDBConnectionManager,
)
from agente_financeiro.data.persistence.duckdb.factory import (
    create_duckdb_repository_bundle,
)
from agente_financeiro.data.persistence.duckdb.unit_of_work import (
    DuckDBUnitOfWork,
)
from agente_financeiro.data.persistence.exceptions import (
    PersistenceTransactionError,
)


@pytest.fixture
def repository_context(tmp_path):
    """Disponibiliza os repositórios reais sobre uma conexão DuckDB."""

    manager = DuckDBConnectionManager(
        tmp_path / "evidence_repositories.duckdb"
    )
    manager.initialize()

    connection = manager._connection

    assert connection is not None

    bundle = create_duckdb_repository_bundle(connection)

    context = {
        "manager": manager,
        "connection": connection,
        "bundle": bundle,
        "sources": bundle.sources,
        "evidences": bundle.evidences,
        "provenances": bundle.provenances,
        "raw_payloads": bundle.raw_payloads,
    }

    yield context

    manager.close()


def persist(manager, operation) -> None:
    """Executa uma operação em transação e garante rollback em falhas."""

    manager.begin_transaction()

    try:
        operation()
    except BaseException:
        manager.finish_transaction(commit=False)
        raise
    else:
        manager.finish_transaction(commit=True)


def make_source(
    *,
    source_id=None,
    namespace="test-provider",
    name="Test Provider",
) -> SourceReference:
    """Cria uma fonte válida para os testes."""

    return SourceReference(
        source_id=source_id or uuid4(),
        namespace=namespace,
        name=name,
        publisher="Test Publisher",
        tier=SourceTier.OFFICIAL,
        base_uri="https://example.com",
        terms_uri="https://example.com/terms",
        license_reference="TEST-LICENSE",
        is_active=True,
        description="Fonte utilizada exclusivamente nos testes.",
    )


def make_evidence(
    source_id,
    *,
    evidence_id=None,
    title="Test Evidence",
    content_sha256=None,
) -> EvidenceRecord:
    """Cria uma evidência válida para os testes."""

    return EvidenceRecord(
        evidence_id=evidence_id or uuid4(),
        source_id=source_id,
        evidence_type=EvidenceType.API_RESPONSE,
        title=title,
        reference_uri="https://example.com/data",
        source_record_id="record-001",
        content_sha256=content_sha256,
        description="Evidência utilizada exclusivamente nos testes.",
    )


def make_provenance(
    source_id,
    *,
    provenance_id=None,
    evidence_ids=(),
    parent_provenance_ids=(),
    payload_sha256=None,
    transformation_name=None,
    transformation_version=None,
    received_at=None,
) -> ProvenanceRecord:
    """Cria um registro de proveniência válido para os testes."""

    return ProvenanceRecord(
        provenance_id=provenance_id or uuid4(),
        source_id=source_id,
        evidence_ids=tuple(evidence_ids),
        ingestion_method=IngestionMethod.API,
        received_at=received_at or datetime(
            2026,
            12,
            30,
            10,
            0,
            tzinfo=UTC,
        ),
        source_published_at=datetime(
            2026,
            12,
            30,
            9,
            0,
            tzinfo=UTC,
        ),
        source_effective_at=datetime(
            2026,
            12,
            30,
            9,
            30,
            tzinfo=UTC,
        ),
        request_uri="https://example.com/data",
        payload_sha256=payload_sha256,
        transformation_name=transformation_name,
        transformation_version=transformation_version,
        parent_provenance_ids=tuple(parent_provenance_ids),
    )


def test_source_add_and_get(repository_context) -> None:
    """Uma fonte persistida deve ser recuperada integralmente."""

    sources = repository_context["sources"]
    manager = repository_context["manager"]

    source = make_source()

    persist(
        manager,
        lambda: sources.add(source),
    )

    assert sources.get(source.source_id) == source


def test_source_get_returns_none_for_unknown_id(
    repository_context,
) -> None:
    """Identificador desconhecido deve retornar None."""

    result = repository_context["sources"].get(uuid4())

    assert result is None


def test_source_add_same_record_is_idempotent(
    repository_context,
) -> None:
    """Repetir a mesma fonte não deve criar duplicidade."""

    sources = repository_context["sources"]
    manager = repository_context["manager"]
    source = make_source()

    def operation() -> None:
        sources.add(source)
        sources.add(source)

    persist(manager, operation)

    assert sources.get(source.source_id) == source

    count = repository_context["connection"].execute(
        """
        SELECT COUNT(*)
        FROM source_references
        WHERE source_id = ?
        """,
        [source.source_id],
    ).fetchone()

    assert count == (1,)


def test_source_add_rejects_divergent_record_for_same_id(
    repository_context,
) -> None:
    """Uma fonte existente não pode ser sobrescrita."""

    sources = repository_context["sources"]
    manager = repository_context["manager"]

    original = make_source()

    persist(
        manager,
        lambda: sources.add(original),
    )

    conflicting = make_source(
        source_id=original.source_id,
        name="Different Provider",
    )

    with pytest.raises(
        PersistenceTransactionError,
        match="dados divergentes",
    ):
        persist(
            manager,
            lambda: sources.add(conflicting),
        )

    assert sources.get(original.source_id) == original


def test_evidence_add_and_get(repository_context) -> None:
    """Uma evidência persistida deve ser recuperada integralmente."""

    sources = repository_context["sources"]
    evidences = repository_context["evidences"]
    manager = repository_context["manager"]

    source = make_source()
    evidence = make_evidence(source.source_id)

    def operation() -> None:
        sources.add(source)
        evidences.add(evidence)

    persist(manager, operation)

    assert evidences.get(evidence.evidence_id) == evidence


def test_evidence_get_returns_none_for_unknown_id(
    repository_context,
) -> None:
    """Evidência desconhecida deve retornar None."""

    result = repository_context["evidences"].get(uuid4())

    assert result is None


def test_evidence_add_same_record_is_idempotent(
    repository_context,
) -> None:
    """Repetir a mesma evidência não deve criar duplicidade."""

    sources = repository_context["sources"]
    evidences = repository_context["evidences"]
    manager = repository_context["manager"]

    source = make_source()
    evidence = make_evidence(source.source_id)

    def operation() -> None:
        sources.add(source)
        evidences.add(evidence)
        evidences.add(evidence)

    persist(manager, operation)

    assert evidences.get(evidence.evidence_id) == evidence

    count = repository_context["connection"].execute(
        """
        SELECT COUNT(*)
        FROM evidence_records
        WHERE evidence_id = ?
        """,
        [evidence.evidence_id],
    ).fetchone()

    assert count == (1,)


def test_evidence_add_rejects_divergent_record_for_same_id(
    repository_context,
) -> None:
    """Uma evidência existente não pode ser sobrescrita."""

    sources = repository_context["sources"]
    evidences = repository_context["evidences"]
    manager = repository_context["manager"]

    source = make_source()
    original = make_evidence(source.source_id)

    persist(
        manager,
        lambda: (
            sources.add(source),
            evidences.add(original),
        ),
    )

    conflicting = make_evidence(
        source.source_id,
        evidence_id=original.evidence_id,
        title="Different Evidence",
    )

    with pytest.raises(
        PersistenceTransactionError,
        match="dados divergentes",
    ):
        persist(
            manager,
            lambda: evidences.add(conflicting),
        )

    assert evidences.get(original.evidence_id) == original


def test_evidence_add_rejects_unknown_source(
    repository_context,
) -> None:
    """A FK deve impedir evidência vinculada a fonte inexistente."""

    evidence = make_evidence(uuid4())

    with pytest.raises(
        PersistenceTransactionError,
        match="Falha ao persistir a evidência",
    ):
        persist(
            repository_context["manager"],
            lambda: repository_context["evidences"].add(evidence),
        )

    assert (
        repository_context["evidences"].get(evidence.evidence_id)
        is None
    )


def test_provenance_add_and_get_without_relationships(
    repository_context,
) -> None:
    """Proveniência sem relacionamentos deve ser recuperada integralmente."""

    sources = repository_context["sources"]
    provenances = repository_context["provenances"]
    manager = repository_context["manager"]

    source = make_source()
    provenance = make_provenance(source.source_id)

    def operation() -> None:
        sources.add(source)
        provenances.add(provenance)

    persist(manager, operation)

    assert provenances.get(provenance.provenance_id) == provenance


def test_provenance_get_returns_none_for_unknown_id(
    repository_context,
) -> None:
    """Proveniência desconhecida deve retornar None."""

    result = repository_context["provenances"].get(uuid4())

    assert result is None


def test_provenance_add_same_record_is_idempotent(
    repository_context,
) -> None:
    """Repetir a mesma proveniência não deve duplicar registros."""

    sources = repository_context["sources"]
    provenances = repository_context["provenances"]
    manager = repository_context["manager"]

    source = make_source()
    provenance = make_provenance(source.source_id)

    def operation() -> None:
        sources.add(source)
        provenances.add(provenance)
        provenances.add(provenance)

    persist(manager, operation)

    assert provenances.get(provenance.provenance_id) == provenance

    count = repository_context["connection"].execute(
        """
        SELECT COUNT(*)
        FROM provenance_records
        WHERE provenance_id = ?
        """,
        [provenance.provenance_id],
    ).fetchone()

    assert count == (1,)


def test_provenance_add_rejects_divergent_record_for_same_id(
    repository_context,
) -> None:
    """Uma proveniência existente não pode ser sobrescrita."""

    sources = repository_context["sources"]
    provenances = repository_context["provenances"]
    manager = repository_context["manager"]

    source = make_source()
    original = make_provenance(source.source_id)

    def operation() -> None:
        sources.add(source)
        provenances.add(original)

    persist(manager, operation)

    conflicting = make_provenance(
        source.source_id,
        provenance_id=original.provenance_id,
        transformation_name="different-transformation",
    )

    with pytest.raises(
        PersistenceTransactionError,
        match="dados divergentes",
    ):
        persist(
            manager,
            lambda: provenances.add(conflicting),
        )

    assert provenances.get(original.provenance_id) == original


@pytest.mark.parametrize(
    ("transformation_name", "transformation_version"),
    [
        ("normalize-ohlcv", None),
        (None, "2.1.0"),
        ("normalize-ohlcv", "2.1.0"),
    ],
)
def test_provenance_preserves_transformation_metadata(
    repository_context,
    transformation_name,
    transformation_version,
) -> None:
    """V0002 deve permitir cada metadado de transformação isoladamente."""

    sources = repository_context["sources"]
    provenances = repository_context["provenances"]
    manager = repository_context["manager"]

    source = make_source()

    provenance = make_provenance(
        source.source_id,
        transformation_name=transformation_name,
        transformation_version=transformation_version,
    )

    def operation() -> None:
        sources.add(source)
        provenances.add(provenance)

    persist(manager, operation)

    recovered = provenances.get(provenance.provenance_id)

    assert recovered == provenance
    assert recovered is not None
    assert recovered.transformation_name == transformation_name
    assert recovered.transformation_version == transformation_version


def test_provenance_persists_evidence_relationship(
    repository_context,
) -> None:
    """A relação de evidência deve sobreviver à gravação e leitura."""

    sources = repository_context["sources"]
    evidences = repository_context["evidences"]
    provenances = repository_context["provenances"]
    manager = repository_context["manager"]

    source = make_source()
    evidence = make_evidence(source.source_id)

    provenance = make_provenance(
        source.source_id,
        evidence_ids=(evidence.evidence_id,),
    )

    def operation() -> None:
        sources.add(source)
        evidences.add(evidence)
        provenances.add(provenance)

    persist(manager, operation)

    recovered = provenances.get(provenance.provenance_id)

    assert recovered == provenance
    assert recovered is not None
    assert recovered.evidence_ids == (evidence.evidence_id,)


def test_provenance_rejects_evidence_from_another_source(
    repository_context,
) -> None:
    """A FK composta deve impedir evidência de fonte diferente."""

    sources = repository_context["sources"]
    evidences = repository_context["evidences"]
    provenances = repository_context["provenances"]
    manager = repository_context["manager"]

    source_a = make_source()
    source_b = make_source(
        namespace="other-provider",
        name="Other Provider",
    )

    evidence_b = make_evidence(source_b.source_id)

    provenance_a = make_provenance(
        source_a.source_id,
        evidence_ids=(evidence_b.evidence_id,),
    )

    def operation() -> None:
        sources.add(source_a)
        sources.add(source_b)
        evidences.add(evidence_b)
        provenances.add(provenance_a)

    with pytest.raises(
        PersistenceTransactionError,
        match="Falha ao persistir a proveniência",
    ):
        persist(manager, operation)

    assert provenances.get(provenance_a.provenance_id) is None


def test_provenance_persists_parent_relationship(
    repository_context,
) -> None:
    """A relação com proveniência-pai deve ser preservada."""

    sources = repository_context["sources"]
    provenances = repository_context["provenances"]
    manager = repository_context["manager"]

    source = make_source()

    parent = make_provenance(source.source_id)

    child = make_provenance(
        source.source_id,
        parent_provenance_ids=(parent.provenance_id,),
        received_at=parent.received_at + timedelta(seconds=1),
    )

    def operation() -> None:
        sources.add(source)
        provenances.add(parent)
        provenances.add(child)

    persist(manager, operation)

    recovered = provenances.get(child.provenance_id)

    assert recovered == child
    assert recovered is not None
    assert recovered.parent_provenance_ids == (parent.provenance_id,)


def test_provenance_rejects_unknown_parent(
    repository_context,
) -> None:
    """A FK deve impedir relação com proveniência-pai inexistente."""

    sources = repository_context["sources"]
    provenances = repository_context["provenances"]
    manager = repository_context["manager"]

    source = make_source()

    provenance = make_provenance(
        source.source_id,
        parent_provenance_ids=(uuid4(),),
    )

    def operation() -> None:
        sources.add(source)
        provenances.add(provenance)

    with pytest.raises(
        PersistenceTransactionError,
        match="Falha ao persistir a proveniência",
    ):
        persist(manager, operation)

    assert provenances.get(provenance.provenance_id) is None


def test_provenance_rejects_unknown_source(
    repository_context,
) -> None:
    """A FK deve impedir proveniência vinculada a fonte inexistente."""

    provenance = make_provenance(uuid4())

    with pytest.raises(
        PersistenceTransactionError,
        match="Falha ao persistir a proveniência",
    ):
        persist(
            repository_context["manager"],
            lambda: repository_context["provenances"].add(provenance),
        )

    assert (
        repository_context["provenances"].get(
            provenance.provenance_id
        )
        is None
    )


def test_provenance_composite_write_rolls_back_partial_relationships(
    repository_context,
) -> None:
    """
    Falha após inserir uma relação válida deve permitir rollback integral.

    A primeira evidência existe e é inserida. A segunda não existe e
    provoca falha de FK. O registro principal e a primeira relação
    devem desaparecer após o rollback da UOW.
    """

    sources = repository_context["sources"]
    evidences = repository_context["evidences"]
    provenances = repository_context["provenances"]
    manager = repository_context["manager"]
    connection = repository_context["connection"]

    source = make_source()
    valid_evidence = make_evidence(source.source_id)
    missing_evidence_id = uuid4()

    provenance = make_provenance(
        source.source_id,
        evidence_ids=(
            valid_evidence.evidence_id,
            missing_evidence_id,
        ),
        transformation_name="atomicity-test",
    )

    persist(
        manager,
        lambda: (
            sources.add(source),
            evidences.add(valid_evidence),
        ),
    )

    manager.begin_transaction()

    try:
        with pytest.raises(
            PersistenceTransactionError,
            match="Falha ao persistir a proveniência",
        ):
            provenances.add(provenance)
    finally:
        manager.finish_transaction(commit=False)

    assert provenances.get(provenance.provenance_id) is None

    provenance_count = connection.execute(
        """
        SELECT COUNT(*)
        FROM provenance_records
        WHERE provenance_id = ?
        """,
        [provenance.provenance_id],
    ).fetchone()

    transformation_count = connection.execute(
        """
        SELECT COUNT(*)
        FROM provenance_transformations
        WHERE provenance_id = ?
        """,
        [provenance.provenance_id],
    ).fetchone()

    relationship_count = connection.execute(
        """
        SELECT COUNT(*)
        FROM provenance_evidence
        WHERE provenance_id = ?
        """,
        [provenance.provenance_id],
    ).fetchone()

    assert provenance_count == (0,)
    assert transformation_count == (0,)
    assert relationship_count == (0,)

    assert evidences.get(valid_evidence.evidence_id) == valid_evidence


def test_repository_bundle_uses_same_connection(
    repository_context,
) -> None:
    """Os repositórios devem compartilhar a conexão do gerenciador."""

    connection = repository_context["connection"]
    bundle = repository_context["bundle"]

    assert bundle.sources._connection is connection
    assert bundle.evidences._connection is connection
    assert bundle.provenances._connection is connection
    assert bundle.raw_payloads._connection is connection
    assert bundle.collections._connection is connection
    assert bundle.status_events._connection is connection
    assert bundle.observations._connection is connection
    assert bundle.quality_assessments._connection is connection


def test_unit_of_work_exposes_evidence_repositories_on_same_connection(
    tmp_path,
) -> None:
    """A UOW deve fornecer os repositórios sobre sua conexão transacional."""

    manager = DuckDBConnectionManager(
        tmp_path / "evidence_uow.duckdb"
    )
    manager.initialize()

    try:
        with DuckDBUnitOfWork(
            manager,
            create_duckdb_repository_bundle,
        ) as uow:
            connection = uow.connection

            assert uow.sources._connection is connection
            assert uow.evidences._connection is connection
            assert uow.provenances._connection is connection

            source = make_source()
            evidence = make_evidence(source.source_id)
            provenance = make_provenance(
                source.source_id,
                evidence_ids=(evidence.evidence_id,),
            )

            uow.sources.add(source)
            uow.evidences.add(evidence)
            uow.provenances.add(provenance)

        with DuckDBUnitOfWork(
            manager,
            create_duckdb_repository_bundle,
        ) as uow:
            assert uow.sources.get(source.source_id) == source
            assert uow.evidences.get(evidence.evidence_id) == evidence
            assert (
                uow.provenances.get(provenance.provenance_id)
                == provenance
            )

    finally:
        manager.close()


def test_unit_of_work_rolls_back_source_evidence_and_provenance(
    tmp_path,
) -> None:
    """Uma exceção na UOW deve reverter os três níveis de persistência."""

    manager = DuckDBConnectionManager(
        tmp_path / "evidence_uow_rollback.duckdb"
    )
    manager.initialize()

    source = make_source()
    evidence = make_evidence(source.source_id)
    provenance = make_provenance(
        source.source_id,
        evidence_ids=(evidence.evidence_id,),
    )

    try:
        with pytest.raises(
            ValueError,
            match="rollback integrado",
        ):
            with DuckDBUnitOfWork(
                manager,
                create_duckdb_repository_bundle,
            ) as uow:
                uow.sources.add(source)
                uow.evidences.add(evidence)
                uow.provenances.add(provenance)

                raise ValueError("rollback integrado")

        with DuckDBUnitOfWork(
            manager,
            create_duckdb_repository_bundle,
        ) as uow:
            assert uow.sources.get(source.source_id) is None
            assert uow.evidences.get(evidence.evidence_id) is None
            assert uow.provenances.get(provenance.provenance_id) is None

    finally:
        manager.close()
