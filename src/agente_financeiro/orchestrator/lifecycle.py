"""Rastreamento em memória do ciclo de vida das tarefas."""

from dataclasses import dataclass
from datetime import UTC, datetime
from threading import RLock
from uuid import UUID

from agente_financeiro.orchestrator.models import OrchestrationState


class LifecycleError(Exception):
    """Erro de transição ou rastreamento do ciclo de vida."""


@dataclass(frozen=True, slots=True)
class ExecutionRecord:
    """Registro imutável do estado observado de uma execução."""

    task_id: UUID
    state: OrchestrationState
    created_at: datetime
    updated_at: datetime
    history: tuple[OrchestrationState, ...]


_ALLOWED_TRANSITIONS: dict[
    OrchestrationState,
    frozenset[OrchestrationState],
] = {
    OrchestrationState.RECEIVED: frozenset({
        OrchestrationState.VALIDATING,
        OrchestrationState.CANCELLED,
    }),
    OrchestrationState.VALIDATING: frozenset({
        OrchestrationState.ROUTING,
        OrchestrationState.REJECTED,
        OrchestrationState.FAILED,
        OrchestrationState.CANCELLED,
    }),
    OrchestrationState.ROUTING: frozenset({
        OrchestrationState.DISPATCHED,
        OrchestrationState.REJECTED,
        OrchestrationState.FAILED,
        OrchestrationState.CANCELLED,
    }),
    OrchestrationState.DISPATCHED: frozenset({
        OrchestrationState.RUNNING,
        OrchestrationState.FAILED,
        OrchestrationState.CANCELLED,
    }),
    OrchestrationState.RUNNING: frozenset({
        OrchestrationState.RESULT_RECEIVED,
        OrchestrationState.FAILED,
        OrchestrationState.CANCELLED,
    }),
    OrchestrationState.RESULT_RECEIVED: frozenset({
        OrchestrationState.RESULT_VALIDATING,
        OrchestrationState.FAILED,
    }),
    OrchestrationState.RESULT_VALIDATING: frozenset({
        OrchestrationState.COMPLETED,
        OrchestrationState.PARTIAL,
        OrchestrationState.FAILED,
        OrchestrationState.REJECTED,
    }),
}


class ExecutionTracker:
    """Mantém histórico em memória, com transições atômicas e validadas."""

    def __init__(self) -> None:
        self._records: dict[UUID, ExecutionRecord] = {}
        self._lock = RLock()

    @staticmethod
    def _validate_task_id(task_id: UUID) -> None:
        if not isinstance(task_id, UUID):
            raise TypeError("task_id deve ser uma instância de UUID.")

    def start(self, task_id: UUID) -> ExecutionRecord:
        """Cria o registro inicial de uma tarefa."""

        self._validate_task_id(task_id)
        now = datetime.now(UTC)

        with self._lock:
            if task_id in self._records:
                raise LifecycleError(
                    f"A tarefa {task_id} já possui registro de execução."
                )

            record = ExecutionRecord(
                task_id=task_id,
                state=OrchestrationState.RECEIVED,
                created_at=now,
                updated_at=now,
                history=(OrchestrationState.RECEIVED,),
            )
            self._records[task_id] = record
            return record

    def transition(
        self,
        task_id: UUID,
        new_state: OrchestrationState,
    ) -> ExecutionRecord:
        """Aplica uma transição permitida e registra o histórico."""

        self._validate_task_id(task_id)
        if not isinstance(new_state, OrchestrationState):
            raise TypeError(
                "new_state deve ser uma instância de OrchestrationState."
            )

        with self._lock:
            try:
                current = self._records[task_id]
            except KeyError as exc:
                raise LifecycleError(
                    f"A tarefa {task_id} não possui registro."
                ) from exc

            allowed = _ALLOWED_TRANSITIONS.get(current.state, frozenset())
            if new_state not in allowed:
                raise LifecycleError(
                    f"Transição inválida: {current.state.value} "
                    f"-> {new_state.value}."
                )

            record = ExecutionRecord(
                task_id=task_id,
                state=new_state,
                created_at=current.created_at,
                updated_at=datetime.now(UTC),
                history=(*current.history, new_state),
            )
            self._records[task_id] = record
            return record

    def get(self, task_id: UUID) -> ExecutionRecord:
        """Obtém o registro atual de uma tarefa."""

        self._validate_task_id(task_id)
        with self._lock:
            try:
                return self._records[task_id]
            except KeyError as exc:
                raise LifecycleError(
                    f"A tarefa {task_id} não possui registro."
                ) from exc

    def list_records(self) -> tuple[ExecutionRecord, ...]:
        """Retorna os registros ordenados por criação."""

        with self._lock:
            return tuple(
                sorted(
                    self._records.values(),
                    key=lambda record: (record.created_at, str(record.task_id)),
                )
            )
