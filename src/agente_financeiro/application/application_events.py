"""Eventos tipados emitidos pela camada de aplicação."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import StrEnum

from agente_financeiro.core.contracts import TaskResult


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ApplicationEventType(StrEnum):
    """Tipos de eventos operacionais da aplicação."""

    QUERY_STARTED = "query_started"
    QUERY_COMPLETED = "query_completed"
    QUERY_FAILED = "query_failed"


@dataclass(frozen=True, slots=True)
class ApplicationEvent:
    """Evento imutável de execução de uma operação da aplicação."""

    event_type: ApplicationEventType
    symbol: str
    result: TaskResult | None = None
    error: str | None = None
    occurred_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        if not isinstance(self.event_type, ApplicationEventType):
            raise TypeError("event_type deve ser ApplicationEventType.")

        if not isinstance(self.symbol, str) or not self.symbol.strip():
            raise ValueError(
                "O símbolo do evento deve ser uma string não vazia.")

        if self.event_type is ApplicationEventType.QUERY_COMPLETED:
            if not isinstance(self.result, TaskResult):
                raise ValueError(
                    "Um evento QUERY_COMPLETED exige um TaskResult."
                )
            if self.error is not None:
                raise ValueError(
                    "Um evento QUERY_COMPLETED não pode conter error."
                )

        elif self.event_type is ApplicationEventType.QUERY_FAILED:
            if not isinstance(self.error, str) or not self.error.strip():
                raise ValueError(
                    "Um evento QUERY_FAILED exige uma descrição de erro."
                )
            if self.result is not None:
                raise ValueError(
                    "Um evento QUERY_FAILED não pode conter result."
                )

        elif self.event_type is ApplicationEventType.QUERY_STARTED:
            if self.result is not None or self.error is not None:
                raise ValueError(
                    "Um evento QUERY_STARTED não pode conter result ou error."
                )

        object.__setattr__(self, "symbol", self.symbol.strip().upper())
