"""Testes unitários do pacote de orquestração."""

from uuid import uuid4

import pytest

from agente_financeiro.core.contracts import (
    TaskRequest,
    TaskResult,
    TaskStatus,
)
from agente_financeiro.core.enums import Domain
from agente_financeiro.orchestrator import (
    AgentDescriptor,
    AgentDisabledError,
    AgentRegistry,
    DuplicateAgentError,
    ExecutionTracker,
    LifecycleError,
    OrchestrationState,
    OrchestratorService,
    RoutingError,
    RoutingPolicy,
    UnsupportedDomainError,
    UnsupportedTaskTypeError,
)
from agente_financeiro.orchestrator.models import RoutingDecision


def create_agent(**overrides: object) -> AgentDescriptor:
    values: dict[str, object] = {
        "agent_id": "b3.market",
        "supported_domains": frozenset({Domain.B3}),
        "supported_task_types": frozenset({"market.snapshot"}),
        "enabled": True,
    }
    values.update(overrides)
    return AgentDescriptor(**values)  # type: ignore[arg-type]


def create_request(**overrides: object) -> TaskRequest:
    values: dict[str, object] = {
        "agent_id": "b3.market",
        "domain": Domain.B3,
        "task_type": "market.snapshot",
    }
    values.update(overrides)
    return TaskRequest.model_validate(values)


class SuccessfulExecutor:
    def execute(
        self,
        agent: AgentDescriptor,
        request: TaskRequest,
    ) -> TaskResult:
        return TaskResult(
            task_id=request.task_id,
            agent_id=agent.agent_id,
            domain=request.domain,
            status=TaskStatus.SUCCESS,
            result={"message": "ok"},
        )


class RejectedExecutor:
    def execute(
        self,
        agent: AgentDescriptor,
        request: TaskRequest,
    ) -> TaskResult:
        return TaskResult(
            task_id=request.task_id,
            agent_id=agent.agent_id,
            domain=request.domain,
            status=TaskStatus.REJECTED,
            result=None,
        )


class FailingExecutor:
    def execute(
        self,
        agent: AgentDescriptor,
        request: TaskRequest,
    ) -> TaskResult:
        raise RuntimeError("Falha simulada.")


class MismatchedTaskExecutor:
    def execute(
        self,
        agent: AgentDescriptor,
        request: TaskRequest,
    ) -> TaskResult:
        return TaskResult(
            task_id=uuid4(),
            agent_id=agent.agent_id,
            domain=request.domain,
            status=TaskStatus.SUCCESS,
            result={"message": "resultado divergente"},
        )


class MismatchedAgentExecutor:
    def execute(
        self,
        agent: AgentDescriptor,
        request: TaskRequest,
    ) -> TaskResult:
        return TaskResult(
            task_id=request.task_id,
            agent_id="macro.market",
            domain=request.domain,
            status=TaskStatus.SUCCESS,
            result={"message": "agente divergente"},
        )


class MismatchedDomainExecutor:
    def execute(
        self,
        agent: AgentDescriptor,
        request: TaskRequest,
    ) -> TaskResult:
        return TaskResult(
            task_id=request.task_id,
            agent_id=agent.agent_id,
            domain=Domain.MACRO,
            status=TaskStatus.SUCCESS,
            result={"message": "domínio divergente"},
        )


class InvalidObjectExecutor:
    def execute(
        self,
        agent: AgentDescriptor,
        request: TaskRequest,
    ) -> object:
        return {"status": "success"}


# AgentDescriptor

def test_agent_descriptor_accepts_valid_configuration() -> None:
    agent = create_agent()
    assert agent.agent_id == "b3.market"
    assert Domain.B3 in agent.supported_domains


def test_agent_descriptor_rejects_empty_domains() -> None:
    with pytest.raises(ValueError):
        create_agent(supported_domains=frozenset())


def test_agent_descriptor_rejects_empty_task_types() -> None:
    with pytest.raises(ValueError):
        create_agent(supported_task_types=frozenset())


def test_agent_descriptor_rejects_mutable_domain_set() -> None:
    with pytest.raises(TypeError, match="frozenset"):
        create_agent(supported_domains={Domain.B3})


def test_agent_descriptor_rejects_mutable_task_type_set() -> None:
    with pytest.raises(TypeError, match="frozenset"):
        create_agent(supported_task_types={"market.snapshot"})


def test_agent_descriptor_rejects_invalid_agent_id() -> None:
    with pytest.raises(ValueError, match="formato"):
        create_agent(agent_id="B3 MARKET")


def test_agent_descriptor_rejects_invalid_task_type() -> None:
    with pytest.raises(ValueError, match="Tipo de tarefa inválido"):
        create_agent(supported_task_types=frozenset({"Market Snapshot"}))


def test_agent_descriptor_rejects_invalid_domain_type() -> None:
    with pytest.raises(TypeError, match="domínio inválido"):
        create_agent(supported_domains=frozenset({"B3"}))


def test_agent_descriptor_rejects_non_boolean_enabled() -> None:
    with pytest.raises(TypeError, match="booleano"):
        create_agent(enabled=1)


def test_agent_descriptor_is_frozen() -> None:
    agent = create_agent()
    with pytest.raises(AttributeError):
        agent.enabled = False  # type: ignore[misc]


# RoutingDecision

def test_routing_decision_accepts_valid_configuration() -> None:
    agent = create_agent()
    decision = RoutingDecision(agent=agent, task_id=str(uuid4()))
    assert decision.agent == agent
    assert decision.accepted is True


def test_routing_decision_rejects_invalid_agent() -> None:
    with pytest.raises(TypeError, match="AgentDescriptor"):
        RoutingDecision(agent="b3.market", task_id=str(uuid4()))  # type: ignore[arg-type]


def test_routing_decision_rejects_empty_task_id() -> None:
    with pytest.raises(ValueError, match="task_id"):
        RoutingDecision(agent=create_agent(), task_id=" ")


# AgentRegistry

def test_registry_registers_and_retrieves_agent() -> None:
    registry = AgentRegistry()
    agent = create_agent()
    registry.register(agent)
    assert registry.get(agent.agent_id) == agent
    assert registry.contains(agent.agent_id)
    assert len(registry) == 1


def test_registry_rejects_non_agent_descriptor() -> None:
    registry = AgentRegistry()
    with pytest.raises(TypeError, match="AgentDescriptor"):
        registry.register("b3.market")  # type: ignore[arg-type]
    assert len(registry) == 0


def test_registry_rejects_duplicate_agent() -> None:
    registry = AgentRegistry()
    agent = create_agent()
    registry.register(agent)
    with pytest.raises(DuplicateAgentError):
        registry.register(agent)


def test_registry_rejects_unknown_agent() -> None:
    registry = AgentRegistry()
    with pytest.raises(RoutingError):
        RoutingPolicy(registry).resolve(create_request())


def test_registry_unregisters_agent() -> None:
    registry = AgentRegistry()
    agent = create_agent()
    registry.register(agent)
    removed = registry.unregister(agent.agent_id)
    assert removed == agent
    assert not registry.contains(agent.agent_id)


def test_registry_list_is_deterministic() -> None:
    registry = AgentRegistry()
    registry.register(create_agent(agent_id="macro.market"))
    registry.register(create_agent(agent_id="b3.market"))
    assert tuple(agent.agent_id for agent in registry.list_agents()) == (
        "b3.market",
        "macro.market",
    )


# RoutingPolicy

def test_routing_accepts_explicit_compatible_agent() -> None:
    registry = AgentRegistry()
    registry.register(create_agent())
    decision = RoutingPolicy(registry).resolve(create_request())
    assert decision.accepted
    assert decision.agent.agent_id == "b3.market"


def test_routing_rejects_disabled_agent() -> None:
    registry = AgentRegistry()
    registry.register(create_agent(enabled=False))
    with pytest.raises(AgentDisabledError):
        RoutingPolicy(registry).resolve(create_request())


def test_routing_rejects_unsupported_domain() -> None:
    registry = AgentRegistry()
    registry.register(create_agent(supported_domains=frozenset({Domain.MACRO})))
    with pytest.raises(UnsupportedDomainError):
        RoutingPolicy(registry).resolve(create_request())


def test_routing_rejects_unsupported_task_type() -> None:
    registry = AgentRegistry()
    registry.register(
        create_agent(supported_task_types=frozenset({"market.history"}))
    )
    with pytest.raises(UnsupportedTaskTypeError):
        RoutingPolicy(registry).resolve(create_request())


# ExecutionTracker

def test_tracker_starts_with_received_state() -> None:
    tracker = ExecutionTracker()
    task_id = uuid4()
    record = tracker.start(task_id)
    assert record.state == OrchestrationState.RECEIVED
    assert record.history == (OrchestrationState.RECEIVED,)


def test_tracker_accepts_valid_transitions() -> None:
    tracker = ExecutionTracker()
    task_id = uuid4()
    tracker.start(task_id)
    tracker.transition(task_id, OrchestrationState.VALIDATING)
    record = tracker.transition(task_id, OrchestrationState.ROUTING)
    assert record.state == OrchestrationState.ROUTING
    assert record.history == (
        OrchestrationState.RECEIVED,
        OrchestrationState.VALIDATING,
        OrchestrationState.ROUTING,
    )


def test_tracker_accepts_rejected_result_transition() -> None:
    tracker = ExecutionTracker()
    task_id = uuid4()
    tracker.start(task_id)
    tracker.transition(task_id, OrchestrationState.VALIDATING)
    tracker.transition(task_id, OrchestrationState.ROUTING)
    tracker.transition(task_id, OrchestrationState.DISPATCHED)
    tracker.transition(task_id, OrchestrationState.RUNNING)
    tracker.transition(task_id, OrchestrationState.RESULT_RECEIVED)
    tracker.transition(task_id, OrchestrationState.RESULT_VALIDATING)
    record = tracker.transition(task_id, OrchestrationState.REJECTED)
    assert record.state == OrchestrationState.REJECTED


def test_tracker_rejects_non_uuid_task_id() -> None:
    tracker = ExecutionTracker()
    with pytest.raises(TypeError, match="UUID"):
        tracker.start("not-a-uuid")  # type: ignore[arg-type]


def test_tracker_rejects_non_enum_state() -> None:
    tracker = ExecutionTracker()
    task_id = uuid4()
    tracker.start(task_id)
    with pytest.raises(TypeError, match="OrchestrationState"):
        tracker.transition(task_id, "completed")  # type: ignore[arg-type]


def test_tracker_rejects_invalid_transition() -> None:
    tracker = ExecutionTracker()
    task_id = uuid4()
    tracker.start(task_id)
    with pytest.raises(LifecycleError):
        tracker.transition(task_id, OrchestrationState.COMPLETED)


def test_tracker_rejects_duplicate_start() -> None:
    tracker = ExecutionTracker()
    task_id = uuid4()
    tracker.start(task_id)
    with pytest.raises(LifecycleError):
        tracker.start(task_id)


# OrchestratorService

def build_service(executor: object) -> OrchestratorService:
    registry = AgentRegistry()
    registry.register(create_agent())
    return OrchestratorService(
        registry=registry,
        executor=executor,  # type: ignore[arg-type]
    )


def test_service_completes_successful_execution() -> None:
    service = build_service(SuccessfulExecutor())
    request = create_request()
    result = service.submit(request)
    assert result.status == TaskStatus.SUCCESS
    assert result.task_id == request.task_id
    assert service.tracker.get(request.task_id).state == OrchestrationState.COMPLETED


def test_service_rejects_unregistered_agent() -> None:
    service = OrchestratorService(
        registry=AgentRegistry(),
        executor=SuccessfulExecutor(),
    )
    request = create_request()
    result = service.submit(request)
    assert result.status == TaskStatus.REJECTED
    assert result.warnings[0].code == "ROUTING_REJECTED"
    assert service.tracker.get(request.task_id).state == OrchestrationState.REJECTED


def test_service_converts_executor_exception_to_failed_result() -> None:
    service = build_service(FailingExecutor())
    request = create_request()
    result = service.submit(request)
    assert result.status == TaskStatus.FAILED
    assert result.warnings[0].code == "AGENT_EXECUTION_FAILED"
    assert service.tracker.get(request.task_id).state == OrchestrationState.FAILED


def test_service_accepts_agent_rejected_result_and_closes_lifecycle() -> None:
    service = build_service(RejectedExecutor())
    request = create_request()
    result = service.submit(request)
    assert result.status == TaskStatus.REJECTED
    assert result.result is None
    record = service.tracker.get(request.task_id)
    assert record.state == OrchestrationState.REJECTED
    assert record.history[-2:] == (
        OrchestrationState.RESULT_VALIDATING,
        OrchestrationState.REJECTED,
    )


@pytest.mark.parametrize(
    ("executor", "expected_reason"),
    [
        (MismatchedTaskExecutor(), "task_id divergente."),
        (
            MismatchedAgentExecutor(),
            "agent_id divergente em relação à solicitação.",
        ),
        (MismatchedDomainExecutor(), "domain divergente."),
        (InvalidObjectExecutor(), "O executor não devolveu um objeto TaskResult."),
    ],
)
def test_service_rejects_inconsistent_executor_result(
    executor: object,
    expected_reason: str,
) -> None:
    service = build_service(executor)
    request = create_request()
    result = service.submit(request)
    assert result.status == TaskStatus.FAILED
    assert result.warnings[0].code == "RESULT_IDENTITY_MISMATCH"
    assert result.warnings[0].details["reason"] == expected_reason
    assert service.tracker.get(request.task_id).state == OrchestrationState.FAILED
