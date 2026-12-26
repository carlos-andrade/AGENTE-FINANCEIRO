"""Política de roteamento explícito de tarefas."""

from agente_financeiro.core.contracts import TaskRequest
from agente_financeiro.orchestrator.models import RoutingDecision
from agente_financeiro.orchestrator.registry import (
    AgentNotFoundError,
    AgentRegistry,
)


class RoutingError(Exception):
    """Erro de validação do destino de uma tarefa."""


class AgentDisabledError(RoutingError):
    """Agente registrado, mas desabilitado."""


class UnsupportedDomainError(RoutingError):
    """Agente não suporta o domínio solicitado."""


class UnsupportedTaskTypeError(RoutingError):
    """Agente não suporta o tipo de tarefa solicitado."""


class RoutingPolicy:
    """Valida o destino explicitamente indicado em TaskRequest."""

    def __init__(self, registry: AgentRegistry) -> None:
        self._registry = registry

    def resolve(self, request: TaskRequest) -> RoutingDecision:
        """Valida o agente-alvo sem selecionar destinos alternativos."""

        try:
            agent = self._registry.get(request.agent_id)
        except AgentNotFoundError as exc:
            raise RoutingError(
                f"Agente solicitado não encontrado: {request.agent_id!r}."
            ) from exc

        if not agent.enabled:
            raise AgentDisabledError(
                f"O agente {agent.agent_id!r} está desabilitado."
            )

        if request.domain not in agent.supported_domains:
            raise UnsupportedDomainError(
                f"O agente {agent.agent_id!r} não suporta "
                f"o domínio {request.domain.value!r}."
            )

        if request.task_type not in agent.supported_task_types:
            raise UnsupportedTaskTypeError(
                f"O agente {agent.agent_id!r} não suporta "
                f"o tipo de tarefa {request.task_type!r}."
            )

        return RoutingDecision(
            agent=agent,
            task_id=str(request.task_id),
        )
