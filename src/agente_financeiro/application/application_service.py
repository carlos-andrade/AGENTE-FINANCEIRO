
"""Camada de aplicação entre interfaces e o runtime operacional."""

from __future__ import annotations

from collections.abc import Callable

from agente_financeiro.agents.b3.brapi import (
    BRAPI_RANGES,
    BrapiOHLCVProvider,
)
from agente_financeiro.agents.b3.providers import B3OHLCVProvider
from agente_financeiro.core.contracts import TaskResult
from agente_financeiro.runtime import (
    build_b3_history_request,
    build_runtime,
)


ProviderFactory = Callable[[str], B3OHLCVProvider]


def _create_brapi_provider(history_range: str) -> B3OHLCVProvider:
    """Cria o provider real usando a configuração do ambiente."""

    return BrapiOHLCVProvider(range=history_range)


class ApplicationService:
    """Expõe operações de aplicação sem acoplar a interface ao runtime.

    Cada consulta cria uma composição isolada e encerra o provider
    ao final da execução. A interface deve chamar este serviço
    fora da thread principal do Tkinter.
    """

    def __init__(
        self,
        provider_factory: ProviderFactory | None = None,
    ) -> None:
        self._provider_factory = (
            provider_factory
            if provider_factory is not None
            else _create_brapi_provider
        )

    def query_b3_history(
        self,
        symbol: str,
        history_range: str = "1y",
    ) -> TaskResult:
        """Consulta histórico diário B3 pela fonte secundária BRAPI."""

        if not isinstance(symbol, str) or not symbol.strip():
            raise ValueError("O símbolo B3 deve ser uma string não vazia.")

        if history_range not in BRAPI_RANGES:
            raise ValueError(
                f"Janela histórica não suportada: {history_range}."
            )

        provider = self._provider_factory(history_range)

        try:
            runtime = build_runtime(provider=provider)
            request = build_b3_history_request(symbol)

            return runtime.orchestrator.submit(request)

        finally:
            close = getattr(provider, "close", None)

            if callable(close):
                close()
