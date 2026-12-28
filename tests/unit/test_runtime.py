
"""Testes da composição operacional do AGENTE FINANCEIRO."""

from agente_financeiro.agents.b3 import (
    B3_AGENT_ID,
    B3_TASK_VALIDATE,
)
from agente_financeiro.core.contracts import TaskStatus
from agente_financeiro.core.enums import Domain
from agente_financeiro.runtime import (
    build_b3_demo_request,
    build_runtime,
)


def test_runtime_registers_only_the_operational_b3_agent() -> None:
    runtime = build_runtime()

    agents = runtime.registry.list_agents()

    assert len(agents) == 1
    assert agents[0].agent_id == B3_AGENT_ID
    assert agents[0].enabled is True
    assert agents[0].supported_domains == frozenset({Domain.B3})
    assert agents[0].supported_task_types == frozenset({B3_TASK_VALIDATE})


def test_b3_demo_executes_through_the_real_orchestrator() -> None:
    runtime = build_runtime()
    request = build_b3_demo_request()

    result = runtime.orchestrator.submit(request)

    assert result.status == TaskStatus.SUCCESS
    assert result.task_id == request.task_id
    assert result.agent_id == B3_AGENT_ID
    assert result.domain == Domain.B3

    assert result.result is not None
    assert result.result["symbol"] == "TEST3"
    assert result.result["records_returned"] == 3
    assert result.result["is_synthetic"] is True

    assert result.result["data_origin"] == (
        "agente-financeiro-test-fixture"
    )

    assert len(result.sources) == 1
    assert len(result.evidence_ids) == 1
    assert len(result.provenance_ids) == 1

    assert any(
        warning.code == "SYNTHETIC_FIXTURE"
        for warning in result.warnings
    )

    record = runtime.orchestrator.tracker.get(request.task_id)

    assert record.state.value == "completed"
