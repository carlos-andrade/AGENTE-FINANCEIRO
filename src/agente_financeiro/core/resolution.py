
"""Conservative identity-resolution engine.

The engine evaluates supplied candidates and evidence references.
It performs no I/O, persistence, external lookup, or entity mutation.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from agente_financeiro.core.enums import (
    Domain,
    ExternalIdentifierType,
    IdentifierEntityType,
    ResolutionResult,
)
from agente_financeiro.core.evidence import normalize_aware_datetime
from agente_financeiro.core.identifiers import ExternalIdentifier


class ResolutionRule(StrEnum):
    """Rule applied to produce a resolution decision."""

    OFFICIAL_IDENTIFIER = "OFFICIAL_IDENTIFIER"
    MARKET_IDENTIFIER = "MARKET_IDENTIFIER"
    PROVIDER_IDENTIFIER = "PROVIDER_IDENTIFIER"
    COMPLEMENTARY_ATTRIBUTES = "COMPLEMENTARY_ATTRIBUTES"
    NO_MATCH = "NO_MATCH"
    INCOMPLETE_SEARCH = "INCOMPLETE_SEARCH"
    CONFLICT_DETECTED = "CONFLICT_DETECTED"
    MANUAL_REVIEW_REQUIRED = "MANUAL_REVIEW_REQUIRED"


class ResolutionConflictType(StrEnum):
    """Types of identity-resolution conflicts."""

    IDENTIFIER_COLLISION = "IDENTIFIER_COLLISION"
    ENTITY_TYPE_MISMATCH = "ENTITY_TYPE_MISMATCH"
    DOMAIN_MISMATCH = "DOMAIN_MISMATCH"
    TEMPORAL_MISMATCH = "TEMPORAL_MISMATCH"
    ISSUER_MISMATCH = "ISSUER_MISMATCH"
    MARKET_MISMATCH = "MARKET_MISMATCH"
    CONTRACT_MISMATCH = "CONTRACT_MISMATCH"
    METHODOLOGY_MISMATCH = "METHODOLOGY_MISMATCH"
    NETWORK_MISMATCH = "NETWORK_MISMATCH"
    CURRENCY_MISMATCH = "CURRENCY_MISMATCH"
    CONTRADICTORY_EVIDENCE = "CONTRADICTORY_EVIDENCE"
    MULTIPLE_CANDIDATES = "MULTIPLE_CANDIDATES"


class ResolutionBaseModel(BaseModel):
    """Shared immutable configuration for resolution models."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        str_strip_whitespace=True,
    )


class ResolutionRequest(ResolutionBaseModel):
    """Request to resolve an external identifier."""

    request_id: UUID = Field(default_factory=uuid4)
    identifier: ExternalIdentifier
    domain: Domain
    reference_date: date
    candidate_ids: tuple[UUID, ...]
    evidence_ids: tuple[UUID, ...]
    provenance_ids: tuple[UUID, ...]
    candidate_search_complete: bool
    requested_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC)
    )

    @field_validator("requested_at")
    @classmethod
    def validate_requested_at(cls, value: datetime) -> datetime:
        return normalize_aware_datetime(value)

    @model_validator(mode="after")
    def validate_unique_references(self) -> ResolutionRequest:
        for field_name in ("candidate_ids", "evidence_ids", "provenance_ids"):
            values = getattr(self, field_name)
            if len(values) != len(set(values)):
                raise ValueError(
                    f"{field_name} cannot contain duplicate UUIDs")
        return self


class ResolutionCandidate(ResolutionBaseModel):
    """Candidate entity and its supplied identity evidence."""

    candidate_id: UUID
    entity_id: UUID
    entity_type: IdentifierEntityType
    domain: Domain
    identifier_ids: tuple[UUID, ...]
    supporting_evidence_ids: tuple[UUID, ...]
    contradictory_evidence_ids: tuple[UUID, ...]
    temporal_compatible: bool
    identity_compatible: bool

    @model_validator(mode="after")
    def validate_candidate_references(self) -> ResolutionCandidate:
        for field_name in (
            "identifier_ids",
            "supporting_evidence_ids",
            "contradictory_evidence_ids",
        ):
            values = getattr(self, field_name)
            if len(values) != len(set(values)):
                raise ValueError(
                    f"{field_name} cannot contain duplicate UUIDs")

        overlap = set(self.supporting_evidence_ids) & set(
            self.contradictory_evidence_ids
        )
        if overlap:
            raise ValueError(
                "An evidence record cannot be both supporting and contradictory"
            )

        return self


class ResolutionConflict(ResolutionBaseModel):
    """Explicitly identified conflict during resolution."""

    conflict_id: UUID = Field(default_factory=uuid4)
    conflict_type: ResolutionConflictType
    candidate_ids: tuple[UUID, ...]
    evidence_ids: tuple[UUID, ...]
    description: str
    detected_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC)
    )

    @field_validator("detected_at")
    @classmethod
    def validate_detected_at(cls, value: datetime) -> datetime:
        return normalize_aware_datetime(value)

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str) -> str:
        if not value:
            raise ValueError("description cannot be empty")
        return value


class ResolutionDecision(ResolutionBaseModel):
    """Immutable result of an identity-resolution evaluation."""

    decision_id: UUID = Field(default_factory=uuid4)
    request_id: UUID
    result: ResolutionResult
    matched_entity_id: UUID | None
    rule_applied: ResolutionRule
    candidate_ids: tuple[UUID, ...]
    evidence_ids: tuple[UUID, ...]
    provenance_ids: tuple[UUID, ...]
    conflicts: tuple[ResolutionConflict, ...]
    rationale: str
    decided_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC)
    )

    @field_validator("decided_at")
    @classmethod
    def validate_decided_at(cls, value: datetime) -> datetime:
        return normalize_aware_datetime(value)

    @field_validator("rationale")
    @classmethod
    def validate_rationale(cls, value: str) -> str:
        if not value:
            raise ValueError("rationale cannot be empty")
        return value

    @model_validator(mode="after")
    def validate_decision_consistency(self) -> ResolutionDecision:
        if self.result == ResolutionResult.MATCH_CONFIRMED:
            if self.matched_entity_id is None:
                raise ValueError(
                    "MATCH_CONFIRMED requires matched_entity_id"
                )
            if self.conflicts:
                raise ValueError(
                    "MATCH_CONFIRMED cannot contain unresolved conflicts"
                )
        elif self.matched_entity_id is not None:
            raise ValueError(
                "Only MATCH_CONFIRMED can contain matched_entity_id"
            )

        return self


class ResolutionEngine:
    """Stateless, conservative identity-resolution engine."""

    _OFFICIAL_TYPES = {
        ExternalIdentifierType.ISIN,
        ExternalIdentifierType.OFFICIAL,
        ExternalIdentifierType.SERIES_CODE,
        ExternalIdentifierType.CONTRACT,
        ExternalIdentifierType.BLOCKCHAIN_ADDRESS,
    }

    def resolve(
        self,
        request: ResolutionRequest,
        candidates: tuple[ResolutionCandidate, ...],
    ) -> ResolutionDecision:
        """Evaluate candidates and return an auditable decision."""

        candidate_ids = tuple(
            candidate.candidate_id for candidate in candidates)

        if len(candidate_ids) != len(set(candidate_ids)):
            raise ValueError("Candidate IDs must be unique")

        declared_candidate_ids = set(request.candidate_ids)
        supplied_candidate_ids = set(candidate_ids)

        if not supplied_candidate_ids.issubset(declared_candidate_ids):
            raise ValueError(
                "Every supplied candidate must be declared in request.candidate_ids"
            )

        for candidate in candidates:
            referenced_evidence = (
                set(candidate.supporting_evidence_ids)
                | set(candidate.contradictory_evidence_ids)
            )
            if not referenced_evidence.issubset(set(request.evidence_ids)):
                raise ValueError(
                    "Candidate evidence references must belong to request.evidence_ids"
                )

        matching_candidates = tuple(
            candidate
            for candidate in candidates
            if request.identifier.identifier_id in candidate.identifier_ids
        )

        conflicts: list[ResolutionConflict] = []

        for candidate in matching_candidates:
            if candidate.entity_type != request.identifier.entity_type:
                conflicts.append(
                    self._conflict(
                        ResolutionConflictType.ENTITY_TYPE_MISMATCH,
                        candidate,
                        "Candidate entity type differs from the identifier entity type.",
                    )
                )

            if candidate.domain != request.domain:
                conflicts.append(
                    self._conflict(
                        ResolutionConflictType.DOMAIN_MISMATCH,
                        candidate,
                        "Candidate domain differs from the requested domain.",
                    )
                )

            if not candidate.temporal_compatible:
                conflicts.append(
                    self._conflict(
                        ResolutionConflictType.TEMPORAL_MISMATCH,
                        candidate,
                        "Candidate is not temporally compatible with the reference date.",
                    )
                )

            if candidate.contradictory_evidence_ids:
                conflicts.append(
                    ResolutionConflict(
                        conflict_type=ResolutionConflictType.CONTRADICTORY_EVIDENCE,
                        candidate_ids=(candidate.candidate_id,),
                        evidence_ids=candidate.contradictory_evidence_ids,
                        description=(
                            "The candidate contains contradictory evidence."
                        ),
                    )
                )

        if conflicts:
            return self._decision(
                request=request,
                result=ResolutionResult.CONFLICT,
                rule=ResolutionRule.CONFLICT_DETECTED,
                candidates=matching_candidates,
                conflicts=tuple(conflicts),
                rationale=(
                    "Conflicting identity, domain, temporal, or evidence conditions "
                    "prevent automatic resolution."
                ),
            )

        if not request.candidate_search_complete:
            return self._decision(
                request=request,
                result=ResolutionResult.MATCH_PENDING,
                rule=ResolutionRule.INCOMPLETE_SEARCH,
                candidates=matching_candidates,
                rationale=(
                    "Candidate search is incomplete. No definitive resolution "
                    "is permitted."
                ),
            )

        if supplied_candidate_ids != declared_candidate_ids:
            return self._decision(
                request=request,
                result=ResolutionResult.MATCH_PENDING,
                rule=ResolutionRule.INCOMPLETE_SEARCH,
                candidates=matching_candidates,
                rationale=(
                    "The supplied candidate set does not match the candidate IDs "
                    "declared in the request. Confirmation is blocked."
                ),
            )

        if not matching_candidates:
            return self._decision(
                request=request,
                result=ResolutionResult.UNIQUE,
                rule=ResolutionRule.NO_MATCH,
                candidates=(),
                rationale=(
                    "The complete candidate search returned no candidate associated "
                    "with the requested identifier."
                ),
            )

        eligible_candidates = tuple(
            candidate
            for candidate in matching_candidates
            if candidate.identity_compatible
            and candidate.temporal_compatible
            and candidate.supporting_evidence_ids
        )

        if len(eligible_candidates) > 1:
            return self._decision(
                request=request,
                result=ResolutionResult.MATCH_PENDING,
                rule=ResolutionRule.MANUAL_REVIEW_REQUIRED,
                candidates=eligible_candidates,
                rationale=(
                    "Multiple plausible candidates remain. Their coexistence does "
                    "not by itself prove an identifier collision. Human review is "
                    "required."
                ),
            )

        if not eligible_candidates:
            return self._decision(
                request=request,
                result=ResolutionResult.MATCH_PENDING,
                rule=ResolutionRule.MANUAL_REVIEW_REQUIRED,
                candidates=matching_candidates,
                rationale=(
                    "No candidate satisfies all identity, temporal, and evidence "
                    "requirements. Human review is required."
                ),
            )

        candidate = eligible_candidates[0]

        if not self._is_strong_contextual_identifier(request.identifier):
            return self._decision(
                request=request,
                result=ResolutionResult.MATCH_PENDING,
                rule=ResolutionRule.MANUAL_REVIEW_REQUIRED,
                candidates=(candidate,),
                rationale=(
                    "The identifier is not sufficiently strong and contextualized "
                    "for automatic confirmation."
                ),
            )

        rule = self._rule_for_identifier(request.identifier.identifier_type)

        return self._decision(
            request=request,
            result=ResolutionResult.MATCH_CONFIRMED,
            rule=rule,
            candidates=(candidate,),
            matched_entity_id=candidate.entity_id,
            rationale=(
                "Exactly one candidate satisfies identity and temporal compatibility, "
                "has supporting evidence, contains no contradictory evidence, and "
                "was evaluated after a complete and consistent candidate search."
            ),
        )

    @classmethod
    def _is_strong_contextual_identifier(
        cls,
        identifier: ExternalIdentifier,
    ) -> bool:
        """Check whether the identifier type and its context allow confirmation."""

        identifier_type = identifier.identifier_type

        if identifier_type not in cls._OFFICIAL_TYPES:
            return False

        if identifier_type == ExternalIdentifierType.ISIN:
            return True

        if identifier_type == ExternalIdentifierType.OFFICIAL:
            return bool(identifier.namespace and identifier.scope)

        if identifier_type in {
            ExternalIdentifierType.SERIES_CODE,
            ExternalIdentifierType.CONTRACT,
            ExternalIdentifierType.BLOCKCHAIN_ADDRESS,
        }:
            return bool(identifier.namespace and identifier.scope)

        return False

    @staticmethod
    def _rule_for_identifier(
        identifier_type: ExternalIdentifierType,
    ) -> ResolutionRule:
        if identifier_type in {
            ExternalIdentifierType.ISIN,
            ExternalIdentifierType.OFFICIAL,
            ExternalIdentifierType.SERIES_CODE,
            ExternalIdentifierType.CONTRACT,
            ExternalIdentifierType.BLOCKCHAIN_ADDRESS,
        }:
            return ResolutionRule.OFFICIAL_IDENTIFIER

        if identifier_type == ExternalIdentifierType.TICKER:
            return ResolutionRule.MARKET_IDENTIFIER

        return ResolutionRule.PROVIDER_IDENTIFIER

    @staticmethod
    def _conflict(
        conflict_type: ResolutionConflictType,
        candidate: ResolutionCandidate,
        description: str,
    ) -> ResolutionConflict:
        return ResolutionConflict(
            conflict_type=conflict_type,
            candidate_ids=(candidate.candidate_id,),
            evidence_ids=(
                candidate.supporting_evidence_ids
                + candidate.contradictory_evidence_ids
            ),
            description=description,
        )

    @staticmethod
    def _decision(
        request: ResolutionRequest,
        result: ResolutionResult,
        rule: ResolutionRule,
        candidates: tuple[ResolutionCandidate, ...],
        rationale: str,
        conflicts: tuple[ResolutionConflict, ...] = (),
        matched_entity_id: UUID | None = None,
    ) -> ResolutionDecision:
        candidate_evidence_ids = {
            evidence_id
            for candidate in candidates
            for evidence_id in (
                candidate.supporting_evidence_ids
                + candidate.contradictory_evidence_ids
            )
        }

        return ResolutionDecision(
            request_id=request.request_id,
            result=result,
            matched_entity_id=matched_entity_id,
            rule_applied=rule,
            candidate_ids=tuple(
                candidate.candidate_id for candidate in candidates
            ),
            evidence_ids=tuple(
                evidence_id
                for evidence_id in request.evidence_ids
                if evidence_id in candidate_evidence_ids
            ),
            provenance_ids=request.provenance_ids,
            conflicts=conflicts,
            rationale=rationale,
        )
