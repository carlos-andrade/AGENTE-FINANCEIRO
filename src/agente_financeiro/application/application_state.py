"""Estado operacional imutável da camada de aplicação."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

from agente_financeiro.core.contracts import TaskResult


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True, slots=True)
class ApplicationState:
    """Snapshot imutável do estado operacional da aplicação."""

    is_busy: bool = False
    symbol: str | None = None
    last_result: TaskResult | None = None
    last_error: str | None = None
    updated_at: datetime = field(default_factory=_utc_now)

    def begin_query(
        self,
        symbol: str,
        *,
        occurred_at: datetime | None = None,
    ) -> ApplicationState:
        """Registra o início de uma consulta."""

        if not isinstance(symbol, str) or not symbol.strip():
            raise ValueError("O símbolo B3 deve ser uma string não vazia.")

        if self.is_busy:
            raise RuntimeError("Já existe uma consulta em execução.")

        return ApplicationState(
            is_busy=True,
            symbol=symbol.strip().upper(),
            last_result=self.last_result,
            last_error=None,
            updated_at=occurred_at or _utc_now(),
        )

    def finish_query(
        self,
        result: TaskResult,
        *,
        occurred_at: datetime | None = None,
    ) -> ApplicationState:
        """Registra o resultado de uma consulta concluída."""

        if not isinstance(result, TaskResult):
            raise TypeError(
                "O resultado deve ser uma instância de TaskResult.")

        if not self.is_busy:
            raise RuntimeError(
                "Não existe consulta em execução para concluir.")

        return ApplicationState(
            is_busy=False,
            symbol=self.symbol,
            last_result=result,
            last_error=None,
            updated_at=occurred_at or _utc_now(),
        )

    def fail_query(
        self,
        error: str,
        *,
        occurred_at: datetime | None = None,
    ) -> ApplicationState:
        """Registra uma falha ocorrida durante a consulta."""

        if not isinstance(error, str) or not error.strip():
            raise ValueError(
                "A descrição da falha deve ser uma string não vazia.")

        if not self.is_busy:
            raise RuntimeError(
                "Não existe consulta em execução para encerrar.")

        return ApplicationState(
            is_busy=False,
            symbol=self.symbol,
            last_result=self.last_result,
            last_error=error.strip(),
            updated_at=occurred_at or _utc_now(),
        )
