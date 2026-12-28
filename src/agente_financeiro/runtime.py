
"""Composição inicial do runtime operacional do AGENTE FINANCEIRO."""

from dataclasses import dataclass

from agente_financeiro.agents.b3 import (
    B3_AGENT_ID,
    B3_TASK_VALIDATE,
    B3AgentExecutor,
    B3MarketAgent,
    FixtureOHLCVProvider,
)
from agente_financeiro.core.contracts import TaskConstraints, TaskRequest
from agente_financeiro.core.enums import Domain
from agente_financeiro.orchestrator import (
    AgentDescriptor,
    AgentRegistry,
    OrchestratorService,
)


@dataclass(frozen=True, slots=True)
class ApplicationRuntime:
    """Componentes efetivamente inicializados pela aplicação."""

    registry: AgentRegistry
    orchestrator: OrchestratorService


def build_runtime() -> ApplicationRuntime:
    """Constrói a composição operacional disponível nesta versão.

    O único fluxo registrado nesta composição é o demonstrador B3,
    utilizando dados sintéticos do FixtureOHLCVProvider.

    Não registra agentes de domínios ainda não implementados.
    Não estabelece conexões externas.
    """

    provider = FixtureOHLCVProvider()
    b3_agent = B3MarketAgent(provider=provider)
    b3_executor = B3AgentExecutor(agent=b3_agent)

    descriptor = AgentDescriptor(
        agent_id=B3_AGENT_ID,
        supported_domains=frozenset({Domain.B3}),
        supported_task_types=frozenset({B3_TASK_VALIDATE}),
        enabled=True,
    )

    registry = AgentRegistry()
    registry.register(descriptor)

    orchestrator = OrchestratorService(
        registry=registry,
        executor=b3_executor,
    )

    return ApplicationRuntime(
        registry=registry,
        orchestrator=orchestrator,
    )


def build_b3_demo_request() -> TaskRequest:
    """Cria uma solicitação somente leitura para a fixture B3."""

    return TaskRequest(
        agent_id=B3_AGENT_ID,
        domain=Domain.B3,
        task_type=B3_TASK_VALIDATE,
        parameters={
            "symbol": FixtureOHLCVProvider.FIXTURE_SYMBOL,
        },
        constraints=TaskConstraints(
            require_evidence=True,
            allow_estimates=False,
            read_only=True,
        ),
    )
