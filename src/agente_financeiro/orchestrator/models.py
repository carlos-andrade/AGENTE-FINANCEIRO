"""Modelos internos da orquestração de agentes."""

import re
from dataclasses import dataclass
from enum import StrEnum

from agente_financeiro.core.enums import Domain

_AGENT_ID_PATTERN = re.compile(r"^[a-z][a-z0-9._-]+$")
_TASK_TYPE_PATTERN = re.compile(r"^[a-z][a-z0-9._-]+$")


class OrchestrationState(StrEnum):
    RECEIVED = "received"
    VALIDATING = "validating"
    REJECTED = "rejected"
    ROUTING = "routing"
    DISPATCHED = "dispatched"
    RUNNING = "running"
    RESULT_RECEIVED = "result_received"
    RESULT_VALIDATING = "result_validating"
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass(frozen=True, slots=True)
class AgentDescriptor:
    agent_id: str
    supported_domains: frozenset[Domain]
    supported_task_types: frozenset[str]
    enabled: bool = True

    def __post_init__(self) -> None:
        if not isinstance(self.agent_id, str):
            raise TypeError("agent_id deve ser uma string.")
        if not 2 <= len(self.agent_id) <= 64:
            raise ValueError("agent_id deve possuir entre 2 e 64 caracteres.")
        if _AGENT_ID_PATTERN.fullmatch(self.agent_id) is None:
            raise ValueError("agent_id possui formato inválido.")
        if not isinstance(self.supported_domains, frozenset):
            raise TypeError("supported_domains deve ser um frozenset.")
        if not isinstance(self.supported_task_types, frozenset):
            raise TypeError("supported_task_types deve ser um frozenset.")
        if not self.supported_domains:
            raise ValueError("O agente deve declarar ao menos um domínio.")
        if not self.supported_task_types:
            raise ValueError(
                "O agente deve declarar ao menos um tipo de tarefa.")
        if not all(isinstance(domain, Domain) for domain in self.supported_domains):
            raise TypeError("supported_domains contém domínio inválido.")
        for task_type in self.supported_task_types:
            if not isinstance(task_type, str):
                raise TypeError("Tipos de tarefa devem ser strings.")
            if not 2 <= len(task_type) <= 128:
                raise ValueError(
                    "Tipo de tarefa deve possuir entre 2 e 128 caracteres.")
            if _TASK_TYPE_PATTERN.fullmatch(task_type) is None:
                raise ValueError(f"Tipo de tarefa inválido: {task_type!r}")
        if not isinstance(self.enabled, bool):
            raise TypeError("enabled deve ser booleano.")


@dataclass(frozen=True, slots=True)
class RoutingDecision:
    agent: AgentDescriptor
    task_id: str
    accepted: bool = True

    def __post_init__(self) -> None:
        if not isinstance(self.agent, AgentDescriptor):
            raise TypeError("agent deve ser uma instância de AgentDescriptor.")
        if not isinstance(self.task_id, str) or not self.task_id.strip():
            raise ValueError("task_id deve ser uma string não vazia.")
        if not isinstance(self.accepted, bool):
            raise TypeError("accepted deve ser booleano.")
