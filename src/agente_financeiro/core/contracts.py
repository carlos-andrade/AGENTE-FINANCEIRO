
"""Contratos versionados de comunicação do AGENTE FINANCEIRO.

Define os envelopes de solicitação e resultado compartilhados entre
orquestrador, agentes de domínio e componentes internos.

Este módulo não executa tarefas, não realiza coleta e não implementa
persistência.
"""

from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Literal, cast
from uuid import UUID, uuid4

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    field_validator,
    model_validator,
)

from agente_financeiro.core.enums import (
    DataFrequency,
    DataKind,
    DataQuality,
    Domain,
)

CONTRACT_VERSION = "1.0"


class FrozenDict(dict):
    """Dicionário com operações normais de alteração bloqueadas."""

    def __init__(self, *args: object, **kwargs: object) -> None:
        dict.__init__(self, *args, **kwargs)

    @staticmethod
    def _immutable(*args: object, **kwargs: object) -> None:
        raise TypeError("Este dicionário é imutável.")

    __setitem__ = _immutable
    __delitem__ = _immutable
    clear = _immutable
    pop = _immutable
    popitem = _immutable
    setdefault = _immutable
    update = _immutable
    __ior__ = _immutable


class FrozenList(list):
    """Lista com operações normais de alteração bloqueadas."""

    def __init__(self, values: object = ()) -> None:
        list.__init__(self, values)

    @staticmethod
    def _immutable(*args: object, **kwargs: object) -> None:
        raise TypeError("Esta lista é imutável.")

    __setitem__ = _immutable
    __delitem__ = _immutable
    __iadd__ = _immutable
    __imul__ = _immutable
    append = _immutable
    clear = _immutable
    extend = _immutable
    insert = _immutable
    pop = _immutable
    remove = _immutable
    reverse = _immutable
    sort = _immutable


def freeze_json(value: object) -> object:
    """Cria uma cópia recursivamente protegida de uma estrutura JSON."""

    if isinstance(value, dict):
        return FrozenDict(
            {
                key: freeze_json(item)
                for key, item in value.items()
            }
        )

    if isinstance(value, (list, tuple)):
        return FrozenList(
            freeze_json(item)
            for item in value
        )

    return value


def freeze_json_mapping(
    value: dict[str, JsonValue],
) -> dict[str, JsonValue]:
    """Produz uma cópia protegida de um objeto JSON."""

    return cast(
        dict[str, JsonValue],
        freeze_json(value),
    )


def normalize_datetime(value: datetime) -> datetime:
    """Rejeita timestamps sem fuso e normaliza os demais para UTC."""

    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(
            "O timestamp deve possuir informação explícita de fuso horário."
        )

    return value.astimezone(UTC)


class ContractBaseModel(BaseModel):
    """Configuração comum dos contratos."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        str_strip_whitespace=True,
    )


class TaskStatus(StrEnum):
    """Estados terminais de uma tarefa executada."""

    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"
    REJECTED = "rejected"


class WarningSeverity(StrEnum):
    """Severidade de uma advertência produzida durante o processamento."""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


class TaskConstraints(ContractBaseModel):
    """Limites e condições aplicáveis à execução de uma tarefa."""

    date_from: date | None = None
    date_to: date | None = None
    reference_date: date | None = None

    max_data_age_seconds: int | None = Field(
        default=None,
        ge=0,
    )

    require_evidence: bool = True
    allow_estimates: bool = False

    # A V1.0 é exclusivamente de leitura.
    read_only: Literal[True] = True

    @model_validator(mode="after")
    def validate_date_interval(self) -> "TaskConstraints":
        """Impede intervalos temporais invertidos."""

        if (
            self.date_from is not None
            and self.date_to is not None
            and self.date_to < self.date_from
        ):
            raise ValueError(
                "date_to não pode ser anterior a date_from."
            )

        return self


class TaskRequest(ContractBaseModel):
    """Envelope de entrada enviado a um agente."""

    contract_version: Literal["1.0"] = CONTRACT_VERSION

    task_id: UUID = Field(default_factory=uuid4)
    parent_task_id: UUID | None = None

    agent_id: str = Field(
        min_length=2,
        max_length=64,
        pattern=r"^[a-z][a-z0-9._-]+$",
    )

    domain: Domain

    task_type: str = Field(
        min_length=2,
        max_length=128,
        pattern=r"^[a-z][a-z0-9._-]+$",
    )

    requested_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC)
    )

    parameters: dict[str, JsonValue] = Field(default_factory=dict)

    constraints: TaskConstraints = Field(
        default_factory=TaskConstraints
    )

    @field_validator("requested_at")
    @classmethod
    def normalize_requested_at(cls, value: datetime) -> datetime:
        return normalize_datetime(value)

    @field_validator("parameters")
    @classmethod
    def freeze_parameters(
        cls,
        value: dict[str, JsonValue],
    ) -> dict[str, JsonValue]:
        return freeze_json_mapping(value)

    @model_validator(mode="after")
    def validate_parent_task(self) -> "TaskRequest":
        """Impede que uma tarefa seja sua própria tarefa pai."""

        if self.parent_task_id == self.task_id:
            raise ValueError(
                "Uma tarefa não pode ser sua própria tarefa pai."
            )

        return self


class DataReference(ContractBaseModel):
    """Referência rastreável a dados utilizados por um agente."""

    reference_id: UUID = Field(default_factory=uuid4)

    source_id: UUID

    data_kind: DataKind

    data_as_of: datetime | None = None
    published_at: datetime | None = None

    collected_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC)
    )

    frequency: DataFrequency | None = None

    unit: str | None = Field(
        default=None,
        min_length=1,
        max_length=64,
    )

    currency: str | None = Field(
        default=None,
        min_length=3,
        max_length=3,
        pattern=r"^[A-Z]{3}$",
    )

    quality: DataQuality = DataQuality.UNVERIFIED

    evidence_ids: tuple[UUID, ...] = ()
    provenance_ids: tuple[UUID, ...] = ()

    @field_validator(
        "data_as_of",
        "published_at",
        "collected_at",
    )
    @classmethod
    def normalize_timestamps(
        cls,
        value: datetime | None,
    ) -> datetime | None:
        if value is None:
            return None

        return normalize_datetime(value)

    @field_validator("evidence_ids", "provenance_ids")
    @classmethod
    def reject_duplicate_references(
        cls,
        value: tuple[UUID, ...],
    ) -> tuple[UUID, ...]:
        if len(value) != len(set(value)):
            raise ValueError(
                "Referências duplicadas não são permitidas."
            )

        return value


class ContractWarning(ContractBaseModel):
    """Advertência estruturada produzida durante uma execução."""

    code: str = Field(
        min_length=2,
        max_length=64,
        pattern=r"^[A-Z][A-Z0-9_]+$",
    )

    message: str = Field(
        min_length=1,
        max_length=2000,
    )

    severity: WarningSeverity = WarningSeverity.WARNING

    details: dict[str, JsonValue] = Field(default_factory=dict)

    @field_validator("details")
    @classmethod
    def freeze_details(
        cls,
        value: dict[str, JsonValue],
    ) -> dict[str, JsonValue]:
        return freeze_json_mapping(value)


class TaskResult(ContractBaseModel):
    """Envelope de saída produzido por um agente."""

    contract_version: Literal["1.0"] = CONTRACT_VERSION

    task_id: UUID
    agent_id: str = Field(
        min_length=2,
        max_length=64,
        pattern=r"^[a-z][a-z0-9._-]+$",
    )

    domain: Domain
    status: TaskStatus

    generated_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC)
    )

    data_as_of: datetime | None = None

    # Resultado estruturado. Não utilizar texto livre como contrato.
    result: dict[str, JsonValue] | None = None

    sources: tuple[DataReference, ...] = ()

    evidence_ids: tuple[UUID, ...] = ()
    provenance_ids: tuple[UUID, ...] = ()

    warnings: tuple[ContractWarning, ...] = ()

    @field_validator("generated_at", "data_as_of")
    @classmethod
    def normalize_timestamps(
        cls,
        value: datetime | None,
    ) -> datetime | None:
        if value is None:
            return None

        return normalize_datetime(value)

    @field_validator("result")
    @classmethod
    def freeze_result(
        cls,
        value: dict[str, JsonValue] | None,
    ) -> dict[str, JsonValue] | None:
        if value is None:
            return None

        return freeze_json_mapping(value)

    @field_validator("evidence_ids", "provenance_ids")
    @classmethod
    def reject_duplicate_references(
        cls,
        value: tuple[UUID, ...],
    ) -> tuple[UUID, ...]:
        if len(value) != len(set(value)):
            raise ValueError(
                "Referências duplicadas não são permitidas."
            )

        return value

    @model_validator(mode="after")
    def validate_result_consistency(self) -> "TaskResult":
        """Garante coerência entre estado e conteúdo do resultado."""

        if self.status in {
            TaskStatus.SUCCESS,
            TaskStatus.PARTIAL,
        }:
            if self.result is None:
                raise ValueError(
                    "Resultados SUCCESS e PARTIAL exigem conteúdo estruturado."
                )

        if self.status in {
            TaskStatus.FAILED,
            TaskStatus.REJECTED,
        }:
            if self.result is not None:
                raise ValueError(
                    "Resultados FAILED e REJECTED não podem conter "
                    "resultado de negócio."
                )

        return self
