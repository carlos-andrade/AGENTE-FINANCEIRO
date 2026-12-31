
"""Testes da camada de aplicação do AGENTE FINANCEIRO."""

import pytest

from agente_financeiro.agents.b3 import FixtureOHLCVProvider
from agente_financeiro.application import ApplicationService
from agente_financeiro.core.contracts import TaskStatus


def test_application_service_executes_b3_history_through_runtime() -> None:
    created_ranges: list[str] = []

    def provider_factory(history_range: str) -> FixtureOHLCVProvider:
        created_ranges.append(history_range)
        return FixtureOHLCVProvider()

    service = ApplicationService(
        provider_factory=provider_factory,
    )

    result = service.query_b3_history(
        symbol="TEST3",
        history_range="1y",
    )

    assert created_ranges == ["1y"]
    assert result.status == TaskStatus.SUCCESS
    assert result.agent_id == "b3.market"
    assert result.result is not None
    assert result.result["symbol"] == "TEST3"
    assert result.result["is_synthetic"] is True
    assert result.result["records_returned"] == 3


def test_application_service_rejects_empty_symbol() -> None:
    factory_called = False

    def provider_factory(history_range: str) -> FixtureOHLCVProvider:
        nonlocal factory_called
        factory_called = True
        return FixtureOHLCVProvider()

    service = ApplicationService(
        provider_factory=provider_factory,
    )

    with pytest.raises(ValueError, match="símbolo B3"):
        service.query_b3_history(" ")

    assert factory_called is False


def test_application_service_rejects_unsupported_range() -> None:
    factory_called = False

    def provider_factory(history_range: str) -> FixtureOHLCVProvider:
        nonlocal factory_called
        factory_called = True
        return FixtureOHLCVProvider()

    service = ApplicationService(
        provider_factory=provider_factory,
    )

    with pytest.raises(ValueError, match="Janela histórica não suportada"):
        service.query_b3_history(
            symbol="PETR4",
            history_range="15y",
        )

    assert factory_called is False


def test_application_service_normalizes_symbol_in_request() -> None:
    service = ApplicationService(
        provider_factory=lambda history_range: FixtureOHLCVProvider(),
    )

    result = service.query_b3_history(
        symbol="test3",
        history_range="1y",
    )

    assert result.result is not None
    assert result.result["symbol"] == "TEST3"
