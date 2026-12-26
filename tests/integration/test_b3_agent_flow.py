"""Testes de integração do fluxo completo do agente B3."""

from datetime import date

from agente_financeiro.agents.b3 import (
    B3AgentExecutor,
    B3MarketAgent,
    FixtureOHLCVProvider,
)
from agente_financeiro.core.contracts import (
    TaskConstraints,
    TaskRequest,
    TaskStatus,
)
from agente_financeiro.core.enums import Domain
from agente_financeiro.orchestrator.models import AgentDescriptor
from agente_financeiro.orchestrator.registry import AgentRegistry
from agente_financeiro.orchestrator.service import OrchestratorService


def build_service() -> OrchestratorService:
    """Monta o ambiente de execução B3 para integração."""

    provider = FixtureOHLCVProvider()
    agent = B3MarketAgent(provider)
    executor = B3AgentExecutor(agent)

    descriptor = AgentDescriptor(
        agent_id="b3.market",
        supported_domains=frozenset({Domain.B3}),
        supported_task_types=frozenset({"b3.market.validate"}),
        enabled=True,
    )

    registry = AgentRegistry()
    registry.register(descriptor)

    return OrchestratorService(
        registry=registry,
        executor=executor,
    )


def test_b3_agent_executes_through_orchestrator() -> None:
    """Valida o caminho TaskRequest -> Orchestrator -> B3 -> TaskResult."""

    service = build_service()

    request = TaskRequest(
        agent_id="b3.market",
        domain=Domain.B3,
        task_type="b3.market.validate",
        parameters={"symbol": "TEST3"},
        constraints=TaskConstraints(
            date_from=date(2026, 1, 5),
            date_to=date(2026, 1, 7),
            require_evidence=True,
            read_only=True,
        ),
    )

    result = service.submit(request)

    assert result.status == TaskStatus.SUCCESS
    assert result.agent_id == "b3.market"
    assert result.domain == Domain.B3
    assert result.task_id == request.task_id

    assert result.result is not None
    assert result.result["symbol"] == "TEST3"
    assert result.result["records_returned"] == 3
    assert result.result["data_origin"] == "synthetic_internal_fixture"
    assert result.result["market_data"] is False

    assert len(result.sources) == 1
    assert len(result.evidence_ids) == 1
    assert len(result.provenance_ids) == 1

    assert result.sources[0].evidence_ids == result.evidence_ids
    assert result.sources[0].provenance_ids == result.provenance_ids

    assert result.warnings[0].code == "SYNTHETIC_FIXTURE"


def test_b3_agent_respects_date_constraints() -> None:
    """Confirma o filtro temporal da solicitação."""

    service = build_service()

    request = TaskRequest(
        agent_id="b3.market",
        domain=Domain.B3,
        task_type="b3.market.validate",
        parameters={"symbol": "TEST3"},
        constraints=TaskConstraints(
            date_from=date(2026, 1, 6),
            date_to=date(2026, 1, 6),
            read_only=True,
        ),
    )

    result = service.submit(request)

    assert result.status == TaskStatus.SUCCESS
    assert result.result is not None
    assert result.result["records_returned"] == 1

    bars = result.result["bars"]

    assert len(bars) == 1
    assert bars[0]["trading_date"] == "2026-01-06"


def test_b3_agent_returns_partial_when_symbol_has_no_data() -> None:
    """Ausência de registros não deve ser convertida em volume zero."""

    service = build_service()

    request = TaskRequest(
        agent_id="b3.market",
        domain=Domain.B3,
        task_type="b3.market.validate",
        parameters={"symbol": "PETR4"},
    )

    result = service.submit(request)

    assert result.status == TaskStatus.PARTIAL
    assert result.result is not None
    assert result.result["records_returned"] == 0
    assert result.result["bars"] == []

    assert result.warnings[0].code == "B3_NO_DATA_MATCH"
