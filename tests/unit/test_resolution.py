
"""Unit tests for the conservative identity-resolution engine."""

from datetime import UTC, date, datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from agente_financeiro.core.enums import (
    Domain,
    ExternalIdentifierType,
    IdentifierEntityType,
    ResolutionResult,
)
from agente_financeiro.core.identifiers import ExternalIdentifier
from agente_financeiro.core.resolution import (
    ResolutionCandidate,
    ResolutionConflictType,
    ResolutionEngine,
    ResolutionRequest,
    ResolutionRule,
)


@pytest.fixture
def engine() -> ResolutionEngine:
    return ResolutionEngine()


@pytest.fixture
def identifier() -> ExternalIdentifier:
    return ExternalIdentifier(
        entity_id=uuid4(),
        entity_type=IdentifierEntityType.INSTRUMENT,
        identifier_type=ExternalIdentifierType.ISIN,
        value="BRPETRACNOR9",
        namespace="B3",
    )


@pytest.fixture
def evidence_id() -> UUID:
    return uuid4()


@pytest.fixture
def provenance_id() -> UUID:
    return uuid4()


def make_request(
    identifier: ExternalIdentifier,
    *,
    candidate_ids: tuple[UUID, ...] = (),
    evidence_ids: tuple[UUID, ...] = (),
    provenance_ids: tuple[UUID, ...] = (),
    candidate_search_complete: bool = True,
    requested_at: datetime | None = None,
) -> ResolutionRequest:
    if requested_at is None:
        return ResolutionRequest(
            identifier=identifier,
            domain=Domain.B3,
            reference_date=date(2026, 12, 25),
            candidate_ids=candidate_ids,
            evidence_ids=evidence_ids,
            provenance_ids=provenance_ids,
            candidate_search_complete=candidate_search_complete,
        )

    return ResolutionRequest(
        identifier=identifier,
        domain=Domain.B3,
        reference_date=date(2026, 12, 25),
        candidate_ids=candidate_ids,
        evidence_ids=evidence_ids,
        provenance_ids=provenance_ids,
        candidate_search_complete=candidate_search_complete,
        requested_at=requested_at,
    )


def make_candidate(
    identifier: ExternalIdentifier,
    *,
    candidate_id: UUID | None = None,
    entity_id: UUID | None = None,
    entity_type: IdentifierEntityType | None = None,
    domain: Domain = Domain.B3,
    supporting_evidence_ids: tuple[UUID, ...] = (),
    contradictory_evidence_ids: tuple[UUID, ...] = (),
    temporal_compatible: bool = True,
    identity_compatible: bool = True,
) -> ResolutionCandidate:
    return ResolutionCandidate(
        candidate_id=candidate_id or uuid4(),
        entity_id=entity_id or identifier.entity_id,
        entity_type=entity_type or identifier.entity_type,
        domain=domain,
        identifier_ids=(identifier.identifier_id,),
        supporting_evidence_ids=supporting_evidence_ids,
        contradictory_evidence_ids=contradictory_evidence_ids,
        temporal_compatible=temporal_compatible,
        identity_compatible=identity_compatible,
    )


def test_complete_search_without_candidates_returns_unique(
    engine: ResolutionEngine,
    identifier: ExternalIdentifier,
) -> None:
    request = make_request(identifier)

    decision = engine.resolve(request, ())

    assert decision.result == ResolutionResult.UNIQUE
    assert decision.rule_applied == ResolutionRule.NO_MATCH
    assert decision.matched_entity_id is None
    assert decision.candidate_ids == ()


def test_incomplete_search_returns_pending(
    engine: ResolutionEngine,
    identifier: ExternalIdentifier,
) -> None:
    candidate = make_candidate(identifier)
    request = make_request(
        identifier,
        candidate_ids=(candidate.candidate_id,),
        candidate_search_complete=False,
    )

    decision = engine.resolve(request, (candidate,))

    assert decision.result == ResolutionResult.MATCH_PENDING
    assert decision.rule_applied == ResolutionRule.INCOMPLETE_SEARCH
    assert decision.matched_entity_id is None


def test_strong_identifier_with_supporting_evidence_is_confirmed(
    engine: ResolutionEngine,
    identifier: ExternalIdentifier,
    evidence_id: UUID,
    provenance_id: UUID,
) -> None:
    candidate = make_candidate(
        identifier,
        supporting_evidence_ids=(evidence_id,),
    )
    request = make_request(
        identifier,
        candidate_ids=(candidate.candidate_id,),
        evidence_ids=(evidence_id,),
        provenance_ids=(provenance_id,),
    )

    decision = engine.resolve(request, (candidate,))

    assert decision.result == ResolutionResult.MATCH_CONFIRMED
    assert decision.rule_applied == ResolutionRule.OFFICIAL_IDENTIFIER
    assert decision.matched_entity_id == candidate.entity_id
    assert decision.evidence_ids == (evidence_id,)
    assert decision.provenance_ids == (provenance_id,)
    assert decision.conflicts == ()


def test_candidate_without_supporting_evidence_remains_pending(
    engine: ResolutionEngine,
    identifier: ExternalIdentifier,
) -> None:
    candidate = make_candidate(identifier)
    request = make_request(
        identifier,
        candidate_ids=(candidate.candidate_id,),
    )

    decision = engine.resolve(request, (candidate,))

    assert decision.result == ResolutionResult.MATCH_PENDING
    assert decision.rule_applied == ResolutionRule.MANUAL_REVIEW_REQUIRED
    assert decision.matched_entity_id is None


def test_identity_incompatibility_remains_pending(
    engine: ResolutionEngine,
    identifier: ExternalIdentifier,
    evidence_id: UUID,
) -> None:
    candidate = make_candidate(
        identifier,
        supporting_evidence_ids=(evidence_id,),
        identity_compatible=False,
    )
    request = make_request(
        identifier,
        candidate_ids=(candidate.candidate_id,),
        evidence_ids=(evidence_id,),
    )

    decision = engine.resolve(request, (candidate,))

    assert decision.result == ResolutionResult.MATCH_PENDING
    assert decision.rule_applied == ResolutionRule.MANUAL_REVIEW_REQUIRED
    assert decision.matched_entity_id is None


def test_contradictory_evidence_produces_conflict(
    engine: ResolutionEngine,
    identifier: ExternalIdentifier,
    evidence_id: UUID,
) -> None:
    candidate = make_candidate(
        identifier,
        contradictory_evidence_ids=(evidence_id,),
    )
    request = make_request(
        identifier,
        candidate_ids=(candidate.candidate_id,),
        evidence_ids=(evidence_id,),
    )

    decision = engine.resolve(request, (candidate,))

    assert decision.result == ResolutionResult.CONFLICT
    assert decision.rule_applied == ResolutionRule.CONFLICT_DETECTED
    assert decision.matched_entity_id is None
    assert len(decision.conflicts) == 1
    assert (
        decision.conflicts[0].conflict_type
        == ResolutionConflictType.CONTRADICTORY_EVIDENCE
    )


def test_multiple_plausible_candidates_require_human_review(
    engine: ResolutionEngine,
    identifier: ExternalIdentifier,
    evidence_id: UUID,
) -> None:
    first = make_candidate(
        identifier,
        supporting_evidence_ids=(evidence_id,),
    )
    second = make_candidate(
        identifier,
        supporting_evidence_ids=(evidence_id,),
    )
    request = make_request(
        identifier,
        candidate_ids=(first.candidate_id, second.candidate_id),
        evidence_ids=(evidence_id,),
    )

    decision = engine.resolve(request, (first, second))

    assert decision.result == ResolutionResult.MATCH_PENDING
    assert decision.rule_applied == ResolutionRule.MANUAL_REVIEW_REQUIRED
    assert decision.matched_entity_id is None
    assert len(decision.candidate_ids) == 2
    assert decision.conflicts == ()


def test_entity_type_mismatch_produces_conflict(
    engine: ResolutionEngine,
    identifier: ExternalIdentifier,
    evidence_id: UUID,
) -> None:
    candidate = make_candidate(
        identifier,
        entity_type=IdentifierEntityType.LISTING,
        supporting_evidence_ids=(evidence_id,),
    )
    request = make_request(
        identifier,
        candidate_ids=(candidate.candidate_id,),
        evidence_ids=(evidence_id,),
    )

    decision = engine.resolve(request, (candidate,))

    assert decision.result == ResolutionResult.CONFLICT
    assert any(
        conflict.conflict_type == ResolutionConflictType.ENTITY_TYPE_MISMATCH
        for conflict in decision.conflicts
    )


def test_domain_mismatch_produces_conflict(
    engine: ResolutionEngine,
    identifier: ExternalIdentifier,
    evidence_id: UUID,
) -> None:
    candidate = make_candidate(
        identifier,
        domain=Domain.INTERNATIONAL,
        supporting_evidence_ids=(evidence_id,),
    )
    request = make_request(
        identifier,
        candidate_ids=(candidate.candidate_id,),
        evidence_ids=(evidence_id,),
    )

    decision = engine.resolve(request, (candidate,))

    assert decision.result == ResolutionResult.CONFLICT
    assert any(
        conflict.conflict_type == ResolutionConflictType.DOMAIN_MISMATCH
        for conflict in decision.conflicts
    )


def test_temporal_incompatibility_produces_conflict(
    engine: ResolutionEngine,
    identifier: ExternalIdentifier,
    evidence_id: UUID,
) -> None:
    candidate = make_candidate(
        identifier,
        temporal_compatible=False,
        supporting_evidence_ids=(evidence_id,),
    )
    request = make_request(
        identifier,
        candidate_ids=(candidate.candidate_id,),
        evidence_ids=(evidence_id,),
    )

    decision = engine.resolve(request, (candidate,))

    assert decision.result == ResolutionResult.CONFLICT
    assert any(
        conflict.conflict_type == ResolutionConflictType.TEMPORAL_MISMATCH
        for conflict in decision.conflicts
    )


def test_candidate_evidence_not_declared_in_request_is_rejected(
    engine: ResolutionEngine,
    identifier: ExternalIdentifier,
    evidence_id: UUID,
) -> None:
    candidate = make_candidate(
        identifier,
        supporting_evidence_ids=(evidence_id,),
    )
    request = make_request(
        identifier,
        candidate_ids=(candidate.candidate_id,),
        evidence_ids=(),
    )

    with pytest.raises(ValueError, match="evidence references"):
        engine.resolve(request, (candidate,))


def test_duplicate_candidate_ids_are_rejected(
    engine: ResolutionEngine,
    identifier: ExternalIdentifier,
) -> None:
    candidate_id = uuid4()
    first = make_candidate(identifier, candidate_id=candidate_id)
    second = make_candidate(identifier, candidate_id=candidate_id)
    request = make_request(
        identifier,
        candidate_ids=(candidate_id,),
    )

    with pytest.raises(ValueError, match="Candidate IDs must be unique"):
        engine.resolve(request, (first, second))


def test_candidate_not_declared_in_request_is_rejected(
    engine: ResolutionEngine,
    identifier: ExternalIdentifier,
) -> None:
    candidate = make_candidate(identifier)
    request = make_request(identifier, candidate_ids=())

    with pytest.raises(ValueError, match="declared in request"):
        engine.resolve(request, (candidate,))


def test_declared_candidate_missing_from_complete_search_returns_pending(
    engine: ResolutionEngine,
    identifier: ExternalIdentifier,
    evidence_id: UUID,
) -> None:
    received_candidate = make_candidate(
        identifier,
        supporting_evidence_ids=(evidence_id,),
    )
    missing_candidate_id = uuid4()

    request = make_request(
        identifier,
        candidate_ids=(
            received_candidate.candidate_id,
            missing_candidate_id,
        ),
        evidence_ids=(evidence_id,),
        candidate_search_complete=True,
    )

    decision = engine.resolve(request, (received_candidate,))

    assert decision.result == ResolutionResult.MATCH_PENDING
    assert decision.rule_applied == ResolutionRule.INCOMPLETE_SEARCH
    assert decision.matched_entity_id is None


def test_empty_received_candidates_with_declared_candidate_returns_pending(
    engine: ResolutionEngine,
    identifier: ExternalIdentifier,
) -> None:
    request = make_request(
        identifier,
        candidate_ids=(uuid4(),),
        candidate_search_complete=True,
    )

    decision = engine.resolve(request, ())

    assert decision.result == ResolutionResult.MATCH_PENDING
    assert decision.rule_applied == ResolutionRule.INCOMPLETE_SEARCH
    assert decision.matched_entity_id is None


def test_request_normalizes_timezone_to_utc(
    identifier: ExternalIdentifier,
) -> None:
    local_timezone = timezone(timedelta(hours=-3))
    requested_at = datetime(
        2026, 12, 25, 10, 0, tzinfo=local_timezone
    )

    request = make_request(
        identifier,
        requested_at=requested_at,
    )

    assert request.requested_at.tzinfo == UTC
    assert request.requested_at.hour == 13


def test_request_rejects_naive_datetime(
    identifier: ExternalIdentifier,
) -> None:
    with pytest.raises(ValidationError):
        make_request(
            identifier,
            requested_at=datetime(2026, 12, 25, 10, 0),
        )


def test_resolution_request_is_immutable(
    identifier: ExternalIdentifier,
) -> None:
    request = make_request(identifier)

    with pytest.raises(ValidationError):
        request.domain = Domain.MACRO  # type: ignore[misc]


def test_resolution_candidate_is_immutable(
    identifier: ExternalIdentifier,
) -> None:
    candidate = make_candidate(identifier)

    with pytest.raises(ValidationError):
        candidate.domain = Domain.MACRO  # type: ignore[misc]


def test_resolution_decision_is_immutable(
    engine: ResolutionEngine,
    identifier: ExternalIdentifier,
) -> None:
    request = make_request(identifier)
    decision = engine.resolve(request, ())

    with pytest.raises(ValidationError):
        decision.rationale = "Altered rationale"  # type: ignore[misc]


def test_ticker_alone_cannot_confirm_identity(
    engine: ResolutionEngine,
    evidence_id: UUID,
) -> None:
    ticker_identifier = ExternalIdentifier(
        entity_id=uuid4(),
        entity_type=IdentifierEntityType.LISTING,
        identifier_type=ExternalIdentifierType.TICKER,
        value="PETR4",
        namespace="B3",
        scope="B3",
    )
    candidate = make_candidate(
        ticker_identifier,
        supporting_evidence_ids=(evidence_id,),
    )
    request = make_request(
        ticker_identifier,
        candidate_ids=(candidate.candidate_id,),
        evidence_ids=(evidence_id,),
    )

    decision = engine.resolve(request, (candidate,))

    assert decision.result == ResolutionResult.MATCH_PENDING
    assert decision.rule_applied == ResolutionRule.MANUAL_REVIEW_REQUIRED
    assert decision.matched_entity_id is None


def test_confirmed_decision_has_utc_timestamp(
    engine: ResolutionEngine,
    identifier: ExternalIdentifier,
    evidence_id: UUID,
) -> None:
    candidate = make_candidate(
        identifier,
        supporting_evidence_ids=(evidence_id,),
    )
    request = make_request(
        identifier,
        candidate_ids=(candidate.candidate_id,),
        evidence_ids=(evidence_id,),
    )

    decision = engine.resolve(request, (candidate,))

    assert decision.decided_at.tzinfo == UTC
