
"""Serviço coordenador da orquestração de agentes."""

from agente_financeiro.core.contracts import (
    ContractWarning,
    TaskRequest,
    TaskResult,
    TaskStatus,
)
from agente_financeiro.orchestrator.executor import AgentExecutor
from agente_financeiro.orchestrator.lifecycle import ExecutionTracker
from agente_financeiro.orchestrator.models import (
    AgentDescriptor,
    OrchestrationState,
)
from agente_financeiro.orchestrator.registry import AgentRegistry
from agente_financeiro.orchestrator.routing import RoutingError, RoutingPolicy


class OrchestratorService:
    """Coordena validação, roteamento, execução e encerramento.

    A implementação é síncrona e mantém o rastreamento em memória.

    Não realiza persistência, retries, timeout, execução concorrente
    ou chamadas externas.

    O agente de destino é sempre aquele explicitamente indicado
    em TaskRequest.agent_id.
    """

    def __init__(
        self,
        registry: AgentRegistry,
        executor: AgentExecutor,
        tracker: ExecutionTracker | None = None,
    ) -> None:
        self._registry = registry
        self._executor = executor
        self._tracker = tracker if tracker is not None else ExecutionTracker()
        self._routing = RoutingPolicy(registry)

    @property
    def tracker(self) -> ExecutionTracker:
        """Expõe o rastreador para consulta operacional e testes."""

        return self._tracker

    def submit(self, request: TaskRequest) -> TaskResult:
        """Processa uma solicitação usando seu agent_id explícito.

        Etapas:
            1. Registra o recebimento.
            2. Valida a solicitação.
            3. Valida o agente explicitamente solicitado.
            4. Despacha a execução.
            5. Recebe e valida a identidade do resultado.
            6. Registra o estado terminal.
        """

        self._tracker.start(request.task_id)

        self._tracker.transition(
            request.task_id,
            OrchestrationState.VALIDATING,
        )

        self._tracker.transition(
            request.task_id,
            OrchestrationState.ROUTING,
        )

        try:
            decision = self._routing.resolve(request)

        except RoutingError as exc:
            self._tracker.transition(
                request.task_id,
                OrchestrationState.REJECTED,
            )

            return self._build_result(
                request=request,
                status=TaskStatus.REJECTED,
                warning=ContractWarning(
                    code="ROUTING_REJECTED",
                    message=(
                        "A solicitação não passou pela política "
                        "de roteamento."
                    ),
                    details={
                        "reason": str(exc),
                        "error_type": type(exc).__name__,
                    },
                ),
            )

        self._tracker.transition(
            request.task_id,
            OrchestrationState.DISPATCHED,
        )

        self._tracker.transition(
            request.task_id,
            OrchestrationState.RUNNING,
        )

        try:
            result = self._executor.execute(
                decision.agent,
                request,
            )

        except Exception as exc:
            self._tracker.transition(
                request.task_id,
                OrchestrationState.FAILED,
            )

            return self._build_result(
                request=request,
                status=TaskStatus.FAILED,
                warning=ContractWarning(
                    code="AGENT_EXECUTION_FAILED",
                    message=(
                        "O executor não conseguiu concluir a tarefa."
                    ),
                    details={
                        "error_type": type(exc).__name__,
                    },
                ),
            )

        self._tracker.transition(
            request.task_id,
            OrchestrationState.RESULT_RECEIVED,
        )

        self._tracker.transition(
            request.task_id,
            OrchestrationState.RESULT_VALIDATING,
        )

        validation_error = self._validate_result_identity(
            request=request,
            result=result,
            agent=decision.agent,
        )

        if validation_error is not None:
            self._tracker.transition(
                request.task_id,
                OrchestrationState.FAILED,
            )

            return self._build_result(
                request=request,
                status=TaskStatus.FAILED,
                warning=ContractWarning(
                    code="RESULT_IDENTITY_MISMATCH",
                    message=(
                        "O resultado não corresponde à solicitação original."
                    ),
                    details={
                        "reason": validation_error,
                    },
                ),
            )

        terminal_state = self._terminal_state(result.status)

        self._tracker.transition(
            request.task_id,
            terminal_state,
        )

        return result

    @staticmethod
    def _validate_result_identity(
        request: TaskRequest,
        result: TaskResult,
        agent: AgentDescriptor,
    ) -> str | None:
        """Valida a correspondência entre solicitação e resultado."""

        if not isinstance(result, TaskResult):
            return "O executor não devolveu um objeto TaskResult."

        if result.task_id != request.task_id:
            return "task_id divergente."

        if result.agent_id != request.agent_id:
            return "agent_id divergente em relação à solicitação."

        if result.agent_id != agent.agent_id:
            return "agent_id divergente em relação ao agente despachado."

        if result.domain != request.domain:
            return "domain divergente."

        return None

    @staticmethod
    def _terminal_state(status: TaskStatus) -> OrchestrationState:
        """Traduz o estado terminal do contrato para o ciclo de vida."""

        mapping = {
            TaskStatus.SUCCESS: OrchestrationState.COMPLETED,
            TaskStatus.PARTIAL: OrchestrationState.PARTIAL,
            TaskStatus.FAILED: OrchestrationState.FAILED,
            TaskStatus.REJECTED: OrchestrationState.REJECTED,
        }

        return mapping[status]

    @staticmethod
    def _build_result(
        request: TaskRequest,
        status: TaskStatus,
        warning: ContractWarning,
    ) -> TaskResult:
        """Constrói um resultado operacional sem conteúdo de negócio."""

        return TaskResult(
            task_id=request.task_id,
            agent_id=request.agent_id,
            domain=request.domain,
            status=status,
            result=None,
            warnings=(warning,),
        )
