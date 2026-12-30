
"""Modelos imutáveis da persistência de dados financeiros."""

from datetime import UTC, date, datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from agente_financeiro.core.contracts import freeze_json_mapping
from agente_financeiro.core.enums import DataQuality
from agente_financeiro.core.evidence import validate_sha256
from agente_financeiro.data.quality.models import (
    QualityFindingCode,
    QualityFindingSeverity,
)


class PersistenceModel(BaseModel):
    """Configuração comum dos modelos de persistência."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        str_strip_whitespace=True,
    )


def normalize_persistence_datetime(value: datetime) -> datetime:
    """Rejeita timestamps sem fuso e normaliza para UTC."""

    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(
            "O timestamp deve possuir informação explícita de fuso horário."
        )

    return value.astimezone(UTC)


def normalize_symbol(value: object) -> object:
    """Normaliza símbolos textuais antes das restrições do Pydantic."""

    if isinstance(value, str):
        return value.upper()

    return value


class CollectionStatus(StrEnum):
    """Estados do ciclo de vida de uma coleta."""

    RECEIVED = "received"
    NORMALIZED = "normalized"
    VALIDATED = "validated"
    PARTIAL = "partial"
    FAILED = "failed"


class CollectionStatusEvent(PersistenceModel):
    """Evento imutável de transição do ciclo de vida de uma coleta."""

    event_id: UUID = Field(default_factory=uuid4)
    collection_id: UUID

    sequence_no: int = Field(ge=1)

    status: CollectionStatus

    occurred_at: datetime

    error_code: str | None = Field(
        default=None,
        max_length=64,
    )

    error_message: str | None = Field(
        default=None,
        max_length=2000,
    )

    @field_validator("occurred_at")
    @classmethod
    def normalize_occurred_at(cls, value: datetime) -> datetime:
        """Normaliza o instante do evento para UTC."""

        return normalize_persistence_datetime(value)

    @model_validator(mode="after")
    def validate_event_consistency(self) -> "CollectionStatusEvent":
        """Valida a coerência dos campos conforme o estado."""

        if self.status == CollectionStatus.FAILED:
            if not self.error_code or not self.error_message:
                raise ValueError(
                    "Um evento FAILED exige error_code e error_message."
                )

        elif self.error_code is not None or self.error_message is not None:
            raise ValueError(
                "Campos de erro somente são permitidos "
                "em eventos FAILED."
            )

        return self


class RawPayloadRecord(PersistenceModel):
    """Metadados de um payload bruto armazenado."""

    payload_sha256: str

    storage_uri: str = Field(min_length=1, max_length=2048)
    media_type: str = Field(min_length=1, max_length=128)
    byte_size: int = Field(ge=0)

    compression: str | None = Field(default=None, max_length=32)

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC)
    )

    @field_validator("payload_sha256")
    @classmethod
    def validate_payload_hash(cls, value: str) -> str:
        """Valida o identificador SHA-256 do payload."""

        normalized = validate_sha256(value)

        if normalized is None:
            raise ValueError("payload_sha256 é obrigatório.")

        return normalized

    @field_validator("created_at")
    @classmethod
    def normalize_created_at(cls, value: datetime) -> datetime:
        """Normaliza o instante de criação."""

        return normalize_persistence_datetime(value)


class CollectionRun(PersistenceModel):
    """Registro de uma execução individual de coleta."""

    collection_id: UUID = Field(default_factory=uuid4)

    source_id: UUID

    evidence_id: UUID | None = None
    provenance_id: UUID | None = None

    payload_sha256: str | None = None

    request_uri: str = Field(min_length=1, max_length=2048)

    symbol: str = Field(
        min_length=1,
        max_length=32,
        pattern=r"^[A-Z0-9._-]+$",
    )

    interval: str = Field(min_length=1, max_length=32)
    price_basis: str = Field(min_length=1, max_length=128)
    parser_version: str = Field(min_length=1, max_length=64)

    requested_at: datetime
    received_at: datetime | None = None

    status: CollectionStatus = CollectionStatus.RECEIVED

    error_code: str | None = Field(default=None, max_length=64)
    error_message: str | None = Field(default=None, max_length=2000)

    @field_validator("symbol", mode="before")
    @classmethod
    def normalize_collection_symbol(cls, value: object) -> object:
        """Normaliza o símbolo antes da validação do padrão."""

        return normalize_symbol(value)

    @field_validator("payload_sha256")
    @classmethod
    def validate_payload_hash(cls, value: str | None) -> str | None:
        """Valida o hash associado à coleta."""

        return validate_sha256(value)

    @field_validator("requested_at", "received_at")
    @classmethod
    def normalize_timestamps(
        cls,
        value: datetime | None,
    ) -> datetime | None:
        """Normaliza os timestamps da coleta."""

        if value is None:
            return None

        return normalize_persistence_datetime(value)

    @model_validator(mode="after")
    def validate_collection_consistency(self) -> "CollectionRun":
        """Verifica coerência temporal e dos campos de evidência."""

        has_payload = self.payload_sha256 is not None
        has_evidence = self.evidence_id is not None
        has_provenance = self.provenance_id is not None
        has_received_at = self.received_at is not None

        if len(
            {
                has_payload,
                has_evidence,
                has_provenance,
                has_received_at,
            }
        ) != 1:
            raise ValueError(
                "Payload, evidência, proveniência e recebimento "
                "devem estar presentes ou ausentes em conjunto."
            )

        if (
            self.received_at is not None
            and self.received_at < self.requested_at
        ):
            raise ValueError(
                "received_at não pode ser anterior a requested_at."
            )

        if self.status == CollectionStatus.FAILED:
            if not self.error_code or not self.error_message:
                raise ValueError(
                    "Uma coleta FAILED exige error_code e error_message."
                )

        elif self.error_code is not None or self.error_message is not None:
            raise ValueError(
                "Campos de erro somente podem ser informados "
                "para uma coleta FAILED."
            )

        if self.status != CollectionStatus.FAILED and not has_payload:
            raise ValueError(
                "Uma coleta não FAILED exige payload e proveniência."
            )

        return self


class OHLCVObservation(PersistenceModel):
    """Observação OHLCV normalizada vinculada a uma coleta."""

    observation_id: UUID = Field(default_factory=uuid4)
    collection_id: UUID

    symbol: str = Field(
        min_length=1,
        max_length=32,
        pattern=r"^[A-Z0-9._-]+$",
    )

    trading_date: date

    open: Decimal = Field(gt=0)
    high: Decimal = Field(gt=0)
    low: Decimal = Field(gt=0)
    close: Decimal = Field(gt=0)

    adjusted_close: Decimal | None = Field(default=None, gt=0)

    volume: Decimal = Field(ge=0)
    trades: int | None = Field(default=None, ge=0, strict=True)

    price_basis: str = Field(min_length=1, max_length=128)
    ordinal: int = Field(ge=0)

    @field_validator("symbol", mode="before")
    @classmethod
    def normalize_observation_symbol(cls, value: object) -> object:
        """Normaliza o símbolo antes da validação do padrão."""

        return normalize_symbol(value)

    @field_validator(
        "open",
        "high",
        "low",
        "close",
        "adjusted_close",
        "volume",
    )
    @classmethod
    def validate_finite_decimals(
        cls,
        value: Decimal | None,
    ) -> Decimal | None:
        """Rejeita valores decimais não finitos."""

        if value is not None and not value.is_finite():
            raise ValueError("O valor decimal deve ser finito.")

        return value

    @model_validator(mode="after")
    def validate_ohlc_relationship(self) -> "OHLCVObservation":
        """Garante a relação matemática entre os preços OHLC."""

        if self.high < self.low:
            raise ValueError("high não pode ser inferior a low.")

        if not self.low <= self.open <= self.high:
            raise ValueError("open deve estar entre low e high.")

        if not self.low <= self.close <= self.high:
            raise ValueError("close deve estar entre low e high.")

        return self


class PersistedQualityFinding(PersistenceModel):
    """Achado individual de uma avaliação persistida."""

    finding_id: UUID = Field(default_factory=uuid4)

    code: QualityFindingCode
    severity: QualityFindingSeverity

    message: str = Field(min_length=1, max_length=2000)
    field: str | None = Field(default=None, max_length=128)
    symbol: str | None = Field(default=None, max_length=32)
    trading_date: str | None = Field(default=None, max_length=32)

    details: dict[str, str | int | float | bool | None] = Field(
        default_factory=dict
    )

    @field_validator("details")
    @classmethod
    def freeze_details(
        cls,
        value: dict[str, str | int | float | bool | None],
    ) -> dict[str, str | int | float | bool | None]:
        """Protege o conteúdo interno contra alterações."""

        return freeze_json_mapping(value)


class PersistedQualityAssessment(PersistenceModel):
    """Avaliação de qualidade associada a uma coleta."""

    assessment_id: UUID = Field(default_factory=uuid4)
    collection_id: UUID

    engine_name: str = Field(min_length=1, max_length=128)
    engine_version: str = Field(min_length=1, max_length=64)

    assessed_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC)
    )

    quality: DataQuality
    observations_count: int = Field(ge=0)

    structural_validation_passed: bool
    calendar_validation_performed: bool = False

    findings: tuple[PersistedQualityFinding, ...] = ()

    @field_validator("assessed_at")
    @classmethod
    def normalize_assessed_at(cls, value: datetime) -> datetime:
        """Normaliza o timestamp da avaliação."""

        return normalize_persistence_datetime(value)
