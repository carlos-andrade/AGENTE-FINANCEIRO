"""Contrato de execução interna dos agentes."""

from typing import Protocol

from agente_financeiro.core.contracts import TaskRequest, TaskResult
from agente_financeiro.orchestrator.models import AgentDescriptor


class AgentExecutor(Protocol):
    """Interface para despacho de uma tarefa ao agente indicado.

    A implementação concreta será responsável por encaminhar a solicitação
    ao agente correspondente. O executor não escolhe outro agente.
    """

    def execute(
        self,
        agent: AgentDescriptor,
        request: TaskRequest,
    ) -> TaskResult:
        """Executa a tarefa e devolve o contrato de resultado."""
        ...
