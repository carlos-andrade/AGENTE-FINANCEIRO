"""Executor de integração do agente B3 com o orquestrador."""

from agente_financeiro.agents.b3.agent import B3MarketAgent
from agente_financeiro.core.contracts import TaskRequest, TaskResult
from agente_financeiro.orchestrator.models import AgentDescriptor


class B3AgentExecutor:
    """Implementa o protocolo AgentExecutor para o agente B3."""

    def __init__(self, agent: B3MarketAgent) -> None:
        self._agent = agent

    def execute(
        self,
        agent: AgentDescriptor,
        request: TaskRequest,
    ) -> TaskResult:
        """Despacha somente para o agente B3 explicitamente registrado."""

        if agent.agent_id != request.agent_id:
            raise ValueError(
                "O descritor recebido não corresponde ao destino solicitado."
            )

        if agent.agent_id != "b3.market":
            raise ValueError("O executor B3 não aceita outro agente.")

        return self._agent.execute(request)
