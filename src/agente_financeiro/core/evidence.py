
"""Modelos de proveniência e evidências do AGENTE FINANCEIRO.

Este módulo separa:
- Fonte responsável por fornecer ou publicar uma informação.
- Evidência documental ou técnica que sustenta uma informação.
- Proveniência do recebimento e processamento dos dados.
- Avaliação contextual da evidência.

Não implementa persistência, coleta, validação externa de fontes
ou resolução automática de identidade.
"""

from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    ValidationInfo,
    field_validator,
)

from agente_financeiro.core.enums import SourceTier


class EvidenceType(StrEnum):
    """Natureza da evidência utilizada."""

    OFFICIAL_DOCUMENT = "OFFICIAL_DOCUMENT"
    DATASET = "DATASET"
    API_RESPONSE = "API_RESPONSE"
    PROVIDER_RECORD = "PROVIDER_RECORD"
    PUBLICATION = "PUBLICATION"
    INTERNAL_RECORD = "INTERNAL_RECORD"
    OTHER = "OTHER"


class IngestionMethod(StrEnum):
    """Método pelo qual a informação foi recebida."""

    MANUAL = "MANUAL"
    API = "API"
    FILE_IMPORT = "FILE_IMPORT"
    WEB_COLLECTION = "WEB_COLLECTION"
    DATABASE_IMPORT = "DATABASE_IMPORT"
    INTERNAL_PROCESS = "INTERNAL_PROCESS"


class ValidationMethod(StrEnum):
    """Método utilizado para avaliar uma evidência."""

    NONE = "NONE"
    SCHEMA = "SCHEMA"
    CHECKSUM = "CHECKSUM"
    SOURCE_SIGNATURE = "SOURCE_SIGNATURE"
    CROSS_REFERENCE = "CROSS_REFERENCE"
    MANUAL_REVIEW = "MANUAL_REVIEW"


class EvidenceOutcome(StrEnum):
    """Resultado da avaliação contextual de uma evidência."""

    SUPPORTING = "SUPPORTING"
    CONTRADICTORY = "CONTRADICTORY"
    INCONCLUSIVE = "INCONCLUSIVE"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class ConfidenceLevel(StrEnum):
    """Grau de confiança atribuído à avaliação."""

    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class EvidenceBaseModel(BaseModel):
    """Configuração comum dos modelos de evidência."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        str_strip_whitespace=True,
    )


def normalize_aware_datetime(value: datetime) -> datetime:
    """Rejeita datetimes sem fuso e normaliza os demais para UTC."""

    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(
            "Datetime deve possuir informação de fuso horário."
        )

    return value.astimezone(UTC)


def validate_sha256(value: str | None) -> str | None:
    """Valida e normaliza um hash SHA-256 hexadecimal."""

    if value is None:
        return None

    normalized = value.lower()

    if len(normalized) != 64:
        raise ValueError(
            "SHA-256 deve possuir exatamente 64 caracteres."
        )

    if any(
        character not in "0123456789abcdef"
        for character in normalized
    ):
        raise ValueError(
            "SHA-256 deve conter somente caracteres hexadecimais."
        )

    return normalized


class SourceReference(EvidenceBaseModel):
    """Identificação e classificação de uma fonte de informação."""

    source_id: UUID = Field(default_factory=uuid4)

    namespace: str = Field(min_length=2, max_length=128)
    name: str = Field(min_length=1, max_length=256)
    publisher: str | None = Field(default=None, max_length=256)

    tier: SourceTier

    base_uri: HttpUrl | None = None
    terms_uri: HttpUrl | None = None
    license_reference: str | None = Field(
        default=None,
        max_length=512,
    )

    is_active: bool = True
    description: str | None = Field(
        default=None,
        max_length=2000,
    )

    @field_validator("namespace")
    @classmethod
    def normalize_namespace(cls, value: str) -> str:
        """Normaliza o namespace da fonte."""

        normalized = value.lower()

        if not normalized.replace("-", "").replace("_", "").isalnum():
            raise ValueError(
                "Namespace deve conter somente letras, números, "
                "hífen ou underscore."
            )

        return normalized


class EvidenceRecord(EvidenceBaseModel):
    """Referência a um documento, registro ou conteúdo comprobatório."""

    evidence_id: UUID = Field(default_factory=uuid4)
    source_id: UUID

    evidence_type: EvidenceType

    title: str = Field(min_length=1, max_length=512)
    reference_uri: HttpUrl | None = None
    source_record_id: str | None = Field(
        default=None,
        max_length=256,
    )

    content_sha256: str | None = None

    description: str | None = Field(
        default=None,
        max_length=2000,
    )

    @field_validator("content_sha256")
    @classmethod
    def normalize_content_hash(
        cls,
        value: str | None,
    ) -> str | None:
        """Valida o hash do conteúdo da evidência."""

        return validate_sha256(value)


class ProvenanceRecord(EvidenceBaseModel):
    """Registro de origem, recebimento e processamento de uma informação."""

    provenance_id: UUID = Field(default_factory=uuid4)

    source_id: UUID
    evidence_ids: tuple[UUID, ...] = ()

    ingestion_method: IngestionMethod

    received_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC)
    )

    source_published_at: datetime | None = None
    source_effective_at: datetime | None = None

    request_uri: HttpUrl | None = None
    payload_sha256: str | None = None

    transformation_name: str | None = Field(
        default=None,
        max_length=256,
    )
    transformation_version: str | None = Field(
        default=None,
        max_length=64,
    )

    parent_provenance_ids: tuple[UUID, ...] = ()

    @field_validator(
        "received_at",
        "source_published_at",
        "source_effective_at",
    )
    @classmethod
    def normalize_timestamps(
        cls,
        value: datetime | None,
    ) -> datetime | None:
        """Normaliza os timestamps para UTC e rejeita valores naive."""

        if value is None:
            return None

        return normalize_aware_datetime(value)

    @field_validator("payload_sha256")
    @classmethod
    def normalize_payload_hash(
        cls,
        value: str | None,
    ) -> str | None:
        """Valida o hash do conteúdo recebido."""

        return validate_sha256(value)

    @field_validator(
        "evidence_ids",
        "parent_provenance_ids",
    )
    @classmethod
    def reject_duplicate_references(
        cls,
        value: tuple[UUID, ...],
    ) -> tuple[UUID, ...]:
        """Impede referências duplicadas no mesmo registro."""

        if len(value) != len(set(value)):
            raise ValueError(
                "Referências duplicadas não são permitidas."
            )

        return value

    @field_validator("parent_provenance_ids")
    @classmethod
    def reject_self_reference(
        cls,
        value: tuple[UUID, ...],
        info: ValidationInfo,
    ) -> tuple[UUID, ...]:
        """Impede autorreferência direta na cadeia de proveniência."""

        provenance_id = info.data.get("provenance_id")

        if provenance_id is not None and provenance_id in value:
            raise ValueError(
                "Um registro não pode referenciar a si próprio "
                "como origem."
            )

        return value


class EvidenceAssessment(EvidenceBaseModel):
    """Avaliação rastreável de uma evidência em determinado contexto."""

    assessment_id: UUID = Field(default_factory=uuid4)

    evidence_id: UUID

    outcome: EvidenceOutcome
    confidence: ConfidenceLevel

    validation_method: ValidationMethod

    assessed_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC)
    )

    assessed_by: str = Field(
        min_length=1,
        max_length=128,
    )
    rationale: str = Field(
        min_length=1,
        max_length=2000,
    )

    @field_validator("assessed_at")
    @classmethod
    def normalize_assessment_timestamp(
        cls,
        value: datetime,
    ) -> datetime:
        """Normaliza a data da avaliação para UTC."""

        return normalize_aware_datetime(value)
