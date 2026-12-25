
"""Testes unitários dos modelos de proveniência e evidências."""

from datetime import UTC, datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from agente_financeiro.core.enums import SourceTier
from agente_financeiro.core.evidence import (
    ConfidenceLevel,
    EvidenceAssessment,
    EvidenceOutcome,
    EvidenceRecord,
    EvidenceType,
    IngestionMethod,
    ProvenanceRecord,
    SourceReference,
    ValidationMethod,
)

VALID_SHA256 = "a" * 64
INVALID_SHA256_LENGTH = "a" * 63
INVALID_SHA256_CHARACTER = "g" * 64


def create_source(**overrides: object) -> SourceReference:
    """Cria uma fonte válida para os testes."""

    data: dict[str, object] = {
        "namespace": "bcb",
        "name": "Banco Central do Brasil",
        "publisher": "Banco Central do Brasil",
        "tier": next(iter(SourceTier)),
        "base_uri": "https://www.bcb.gov.br",
    }
    data.update(overrides)

    return SourceReference.model_validate(data)


def create_evidence(**overrides: object) -> EvidenceRecord:
    """Cria uma evidência válida para os testes."""

    data: dict[str, object] = {
        "source_id": uuid4(),
        "evidence_type": EvidenceType.OFFICIAL_DOCUMENT,
        "title": "Relatório oficial",
        "reference_uri": "https://example.com/report.pdf",
        "content_sha256": VALID_SHA256,
    }
    data.update(overrides)

    return EvidenceRecord.model_validate(data)


def create_provenance(**overrides: object) -> ProvenanceRecord:
    """Cria um registro de proveniência válido para os testes."""

    data: dict[str, object] = {
        "source_id": uuid4(),
        "ingestion_method": IngestionMethod.API,
        "payload_sha256": VALID_SHA256,
    }
    data.update(overrides)

    return ProvenanceRecord.model_validate(data)


def create_assessment(**overrides: object) -> EvidenceAssessment:
    """Cria uma avaliação válida para os testes."""

    data: dict[str, object] = {
        "evidence_id": uuid4(),
        "outcome": EvidenceOutcome.SUPPORTING,
        "confidence": ConfidenceLevel.HIGH,
        "validation_method": ValidationMethod.CROSS_REFERENCE,
        "assessed_by": "evidence-test",
        "rationale": "Evidência compatível com a informação analisada.",
    }
    data.update(overrides)

    return EvidenceAssessment.model_validate(data)


# ---------------------------------------------------------------------
# SourceReference
# ---------------------------------------------------------------------


def test_source_generates_uuid() -> None:
    source = create_source()

    assert isinstance(source.source_id, UUID)


def test_source_generates_distinct_uuids() -> None:
    first = create_source()
    second = create_source()

    assert first.source_id != second.source_id


def test_source_normalizes_namespace() -> None:
    source = create_source(namespace="  BCB_Official  ")

    assert source.namespace == "bcb_official"


def test_source_accepts_hyphen_in_namespace() -> None:
    source = create_source(namespace="market-data")

    assert source.namespace == "market-data"


def test_source_rejects_invalid_namespace() -> None:
    with pytest.raises(ValidationError):
        create_source(namespace="bcb/official")


def test_source_rejects_empty_name() -> None:
    with pytest.raises(ValidationError):
        create_source(name="   ")


def test_source_accepts_optional_fields_as_absent() -> None:
    source = create_source(
        publisher=None,
        base_uri=None,
        terms_uri=None,
        license_reference=None,
        description=None,
    )

    assert source.publisher is None
    assert source.base_uri is None
    assert source.terms_uri is None


def test_source_rejects_invalid_base_uri() -> None:
    with pytest.raises(ValidationError):
        create_source(base_uri="not-a-valid-uri")


def test_source_is_immutable() -> None:
    source = create_source()

    with pytest.raises(ValidationError):
        source.name = "Nome alterado"  # type: ignore[misc]


def test_source_rejects_undeclared_fields() -> None:
    with pytest.raises(ValidationError):
        create_source(unexpected_field="value")


# ---------------------------------------------------------------------
# EvidenceRecord
# ---------------------------------------------------------------------


def test_evidence_generates_uuid() -> None:
    evidence = create_evidence()

    assert isinstance(evidence.evidence_id, UUID)


def test_evidence_references_source() -> None:
    source_id = uuid4()
    evidence = create_evidence(source_id=source_id)

    assert evidence.source_id == source_id


def test_evidence_accepts_valid_sha256() -> None:
    evidence = create_evidence(content_sha256=VALID_SHA256)

    assert evidence.content_sha256 == VALID_SHA256


def test_evidence_normalizes_sha256_to_lowercase() -> None:
    evidence = create_evidence(content_sha256="A" * 64)

    assert evidence.content_sha256 == "a" * 64


def test_evidence_rejects_invalid_sha256_length() -> None:
    with pytest.raises(ValidationError):
        create_evidence(content_sha256=INVALID_SHA256_LENGTH)


def test_evidence_rejects_non_hexadecimal_sha256() -> None:
    with pytest.raises(ValidationError):
        create_evidence(content_sha256=INVALID_SHA256_CHARACTER)


def test_evidence_accepts_missing_sha256() -> None:
    evidence = create_evidence(content_sha256=None)

    assert evidence.content_sha256 is None


def test_evidence_rejects_invalid_reference_uri() -> None:
    with pytest.raises(ValidationError):
        create_evidence(reference_uri="invalid-uri")


def test_evidence_is_immutable() -> None:
    evidence = create_evidence()

    with pytest.raises(ValidationError):
        evidence.title = "Título alterado"  # type: ignore[misc]


def test_evidence_rejects_undeclared_fields() -> None:
    with pytest.raises(ValidationError):
        create_evidence(unexpected_field="value")


# ---------------------------------------------------------------------
# ProvenanceRecord
# ---------------------------------------------------------------------


def test_provenance_generates_uuid() -> None:
    provenance = create_provenance()

    assert isinstance(provenance.provenance_id, UUID)


def test_provenance_generates_received_at_in_utc() -> None:
    provenance = create_provenance()

    assert provenance.received_at.tzinfo == UTC


def test_provenance_normalizes_received_at_to_utc() -> None:
    original = datetime(
        2026,
        12,
        25,
        12,
        0,
        tzinfo=UTC,
    )
    offset_datetime = original.astimezone(
        timezone(timedelta(hours=-3))
    )

    provenance = create_provenance(received_at=offset_datetime)

    assert provenance.received_at == original
    assert provenance.received_at.tzinfo == UTC


def test_provenance_rejects_naive_received_at() -> None:
    with pytest.raises(ValidationError):
        create_provenance(
            received_at=datetime(2026, 12, 25, 12, 0)
        )


def test_provenance_rejects_naive_source_published_at() -> None:
    with pytest.raises(ValidationError):
        create_provenance(
            source_published_at=datetime(2026, 12, 25, 12, 0)
        )


def test_provenance_rejects_naive_source_effective_at() -> None:
    with pytest.raises(ValidationError):
        create_provenance(
            source_effective_at=datetime(2026, 12, 25, 12, 0)
        )


def test_provenance_accepts_optional_timestamps_as_absent() -> None:
    provenance = create_provenance()

    assert provenance.source_published_at is None
    assert provenance.source_effective_at is None


def test_provenance_rejects_duplicate_evidence_references() -> None:
    evidence_id = uuid4()

    with pytest.raises(ValidationError):
        create_provenance(
            evidence_ids=(evidence_id, evidence_id)
        )


def test_provenance_rejects_duplicate_parent_references() -> None:
    parent_id = uuid4()

    with pytest.raises(ValidationError):
        create_provenance(
            parent_provenance_ids=(parent_id, parent_id)
        )


def test_provenance_rejects_direct_self_reference() -> None:
    provenance_id = uuid4()

    with pytest.raises(ValidationError):
        create_provenance(
            provenance_id=provenance_id,
            parent_provenance_ids=(provenance_id,),
        )


def test_provenance_accepts_distinct_parent_references() -> None:
    first_parent = uuid4()
    second_parent = uuid4()

    provenance = create_provenance(
        parent_provenance_ids=(first_parent, second_parent)
    )

    assert provenance.parent_provenance_ids == (
        first_parent,
        second_parent,
    )


def test_provenance_normalizes_payload_sha256() -> None:
    provenance = create_provenance(payload_sha256="B" * 64)

    assert provenance.payload_sha256 == "b" * 64


def test_provenance_rejects_invalid_payload_sha256() -> None:
    with pytest.raises(ValidationError):
        create_provenance(
            payload_sha256=INVALID_SHA256_LENGTH
        )


def test_provenance_is_immutable() -> None:
    provenance = create_provenance()

    with pytest.raises(ValidationError):
        # type: ignore[misc]
        provenance.ingestion_method = IngestionMethod.MANUAL


def test_provenance_rejects_undeclared_fields() -> None:
    with pytest.raises(ValidationError):
        create_provenance(unexpected_field="value")


# ---------------------------------------------------------------------
# EvidenceAssessment
# ---------------------------------------------------------------------


def test_assessment_generates_uuid() -> None:
    assessment = create_assessment()

    assert isinstance(assessment.assessment_id, UUID)


def test_assessment_references_evidence() -> None:
    evidence_id = uuid4()
    assessment = create_assessment(evidence_id=evidence_id)

    assert assessment.evidence_id == evidence_id


def test_assessment_generates_timestamp_in_utc() -> None:
    assessment = create_assessment()

    assert assessment.assessed_at.tzinfo == UTC


def test_assessment_normalizes_timestamp_to_utc() -> None:
    original = datetime(
        2026,
        12,
        25,
        12,
        0,
        tzinfo=UTC,
    )
    offset_datetime = original.astimezone(
        timezone(timedelta(hours=-3))
    )

    assessment = create_assessment(assessed_at=offset_datetime)

    assert assessment.assessed_at == original
    assert assessment.assessed_at.tzinfo == UTC


def test_assessment_rejects_naive_timestamp() -> None:
    with pytest.raises(ValidationError):
        create_assessment(
            assessed_at=datetime(2026, 12, 25, 12, 0)
        )


def test_assessment_rejects_empty_assessed_by() -> None:
    with pytest.raises(ValidationError):
        create_assessment(assessed_by="   ")


def test_assessment_rejects_empty_rationale() -> None:
    with pytest.raises(ValidationError):
        create_assessment(rationale="   ")


def test_assessment_accepts_contradictory_evidence() -> None:
    assessment = create_assessment(
        outcome=EvidenceOutcome.CONTRADICTORY,
        confidence=ConfidenceLevel.HIGH,
    )

    assert assessment.outcome == EvidenceOutcome.CONTRADICTORY
    assert assessment.confidence == ConfidenceLevel.HIGH


def test_assessment_is_immutable() -> None:
    assessment = create_assessment()

    with pytest.raises(ValidationError):
        assessment.confidence = ConfidenceLevel.LOW  # type: ignore[misc]


def test_assessment_rejects_undeclared_fields() -> None:
    with pytest.raises(ValidationError):
        create_assessment(unexpected_field="value")
