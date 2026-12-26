"""Registro em memória dos agentes disponíveis."""

from threading import RLock

from agente_financeiro.orchestrator.models import AgentDescriptor


class AgentRegistryError(Exception):
    """Erro relacionado ao registro de agentes."""


class DuplicateAgentError(AgentRegistryError):
    """Identificador de agente já registrado."""


class AgentNotFoundError(AgentRegistryError):
    """Agente não encontrado no registro."""


class AgentRegistry:
    """Registro thread-safe de descritores de agentes.

    O registro mantém somente metadados. Não instancia agentes,
    não executa tarefas e não realiza persistência.
    """

    def __init__(self) -> None:
        self._agents: dict[str, AgentDescriptor] = {}
        self._lock = RLock()

    def register(self, agent: AgentDescriptor) -> None:
        """Registra um agente sem permitir sobrescrita acidental."""

        if not isinstance(agent, AgentDescriptor):
            raise TypeError(
                "agent deve ser uma instância de AgentDescriptor."
            )

        with self._lock:
            if agent.agent_id in self._agents:
                raise DuplicateAgentError(
                    f"O agente {agent.agent_id!r} já está registrado."
                )
            self._agents[agent.agent_id] = agent

    def unregister(self, agent_id: str) -> AgentDescriptor:
        """Remove e devolve um agente registrado."""

        if not isinstance(agent_id, str):
            raise TypeError("agent_id deve ser uma string.")

        with self._lock:
            try:
                return self._agents.pop(agent_id)
            except KeyError as exc:
                raise AgentNotFoundError(
                    f"O agente {agent_id!r} não está registrado."
                ) from exc

    def get(self, agent_id: str) -> AgentDescriptor:
        """Obtém um agente pelo identificador exato."""

        if not isinstance(agent_id, str):
            raise TypeError("agent_id deve ser uma string.")

        with self._lock:
            try:
                return self._agents[agent_id]
            except KeyError as exc:
                raise AgentNotFoundError(
                    f"O agente {agent_id!r} não está registrado."
                ) from exc

    def contains(self, agent_id: str) -> bool:
        """Verifica se um identificador está registrado."""

        if not isinstance(agent_id, str):
            raise TypeError("agent_id deve ser uma string.")

        with self._lock:
            return agent_id in self._agents

    def list_agents(self) -> tuple[AgentDescriptor, ...]:
        """Retorna uma fotografia imutável dos agentes registrados."""

        with self._lock:
            return tuple(
                self._agents[agent_id]
                for agent_id in sorted(self._agents)
            )

    def __len__(self) -> int:
        with self._lock:
            return len(self._agents)
