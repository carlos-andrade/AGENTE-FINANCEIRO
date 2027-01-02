"""Eventos tipados emitidos pela camada de aplicação."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum

from agente_financeiro.agents.b3.market_summary.service import B3DailyMarketSummaryResult
from agente_financeiro.core.contracts import TaskResult


def _utc_now() -> datetime:
    return datetime.now(UTC)


class ApplicationEventType(StrEnum):
    """Tipos de eventos operacionais da aplicação."""

    QUERY_STARTED = "query_started"
    QUERY_COMPLETED = "query_completed"
    QUERY_FAILED = "query_failed"
    DAILY_SUMMARY_STARTED = "daily_summary_started"
    DAILY_SUMMARY_COMPLETED = "daily_summary_completed"
    DAILY_SUMMARY_FAILED = "daily_summary_failed"


@dataclass(frozen=True, slots=True)
class ApplicationEvent:
    """Evento imutável de execução de uma operação da aplicação."""

    event_type: ApplicationEventType
    symbol: str
    result: TaskResult | None = None
    error: str | None = None
    daily_summary_result: B3DailyMarketSummaryResult | None = None
    occurred_at: datetime = field(default_factory=_utc_now)

    def __post_init__(self) -> None:
        if not isinstance(self.event_type, ApplicationEventType):
            raise TypeError("event_type deve ser ApplicationEventType.")
        if not isinstance(self.symbol, str) or not self.symbol.strip():
            raise ValueError("O símbolo do evento deve ser uma string não vazia.")

        failed = {
            ApplicationEventType.QUERY_FAILED,
            ApplicationEventType.DAILY_SUMMARY_FAILED,
        }
        started = {
            ApplicationEventType.QUERY_STARTED,
            ApplicationEventType.DAILY_SUMMARY_STARTED,
        }

        if self.event_type is ApplicationEventType.QUERY_COMPLETED:
            if not isinstance(self.result, TaskResult):
                raise ValueError("Um evento QUERY_COMPLETED exige um TaskResult.")
            if self.error is not None or self.daily_summary_result is not None:
                raise ValueError("Evento histórico contém campos incompatíveis.")
        elif self.event_type is ApplicationEventType.DAILY_SUMMARY_COMPLETED:
            if not isinstance(self.daily_summary_result, B3DailyMarketSummaryResult):
                raise ValueError(
                    "Um evento DAILY_SUMMARY_COMPLETED exige "
                    "B3DailyMarketSummaryResult."
                )
            if self.result is not None or self.error is not None:
                raise ValueError("Evento diário contém campos incompatíveis.")
        elif self.event_type in failed:
            if not isinstance(self.error, str) or not self.error.strip():
                raise ValueError("Evento de falha exige uma descrição de erro.")
            if self.result is not None or self.daily_summary_result is not None:
                raise ValueError("Evento de falha não pode conter resultados.")
        elif self.event_type in started:
            if (
                self.result is not None
                or self.error is not None
                or self.daily_summary_result is not None
            ):
                # Mantém a mensagem legada para QUERY_STARTED.
                if self.event_type is ApplicationEventType.QUERY_STARTED:
                    raise ValueError(
                        "Evento QUERY_STARTED não pode conter result ou error."
                    )
                raise ValueError(
                    "Evento DAILY_SUMMARY_STARTED não pode conter resultados ou erro."
                )

        object.__setattr__(self, "symbol", self.symbol.strip().upper())
