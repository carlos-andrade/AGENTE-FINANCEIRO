"""Testes do estado operacional da aplicação."""

from datetime import datetime, timezone

import pytest

from agente_financeiro.agents.b3 import FixtureOHLCVProvider
from agente_financeiro.application import ApplicationService, ApplicationState


def _successful_result():
    service = ApplicationService(
        provider_factory=lambda history_range: FixtureOHLCVProvider(),
    )
    return service.query_b3_history("PETR4")


def test_application_state_starts_idle() -> None:
    state = ApplicationState()

    assert state.is_busy is False
    assert state.symbol is None
    assert state.last_result is None
    assert state.last_error is None


def test_begin_query_normalizes_symbol() -> None:
    state = ApplicationState().begin_query(" petr4 ")

    assert state.is_busy is True
    assert state.symbol == "PETR4"
    assert state.last_error is None


def test_begin_query_rejects_empty_symbol() -> None:
    with pytest.raises(ValueError, match="símbolo B3"):
        ApplicationState().begin_query(" ")


def test_begin_query_rejects_concurrent_query() -> None:
    state = ApplicationState().begin_query("PETR4")

    with pytest.raises(RuntimeError, match="Já existe uma consulta"):
        state.begin_query("VALE3")


def test_finish_query_updates_state() -> None:
    initial = ApplicationState().begin_query("PETR4")
    result = _successful_result()

    finished = initial.finish_query(result)

    assert finished.is_busy is False
    assert finished.symbol == "PETR4"
    assert finished.last_result is result
    assert finished.last_error is None


def test_finish_query_requires_running_query() -> None:
    with pytest.raises(RuntimeError, match="Não existe consulta"):
        ApplicationState().finish_query(_successful_result())


def test_fail_query_updates_state() -> None:
    initial = ApplicationState().begin_query("PETR4")

    failed = initial.fail_query("Falha de conexão.")

    assert failed.is_busy is False
    assert failed.symbol == "PETR4"
    assert failed.last_error == "Falha de conexão."
    assert failed.last_result is None


def test_fail_query_rejects_empty_error() -> None:
    initial = ApplicationState().begin_query("PETR4")

    with pytest.raises(ValueError, match="descrição da falha"):
        initial.fail_query(" ")


def test_state_is_immutable() -> None:
    state = ApplicationState()

    with pytest.raises(AttributeError):
        state.is_busy = True  # type: ignore[misc]


def test_state_accepts_explicit_timestamp() -> None:
    timestamp = datetime(2026, 12, 31, 12, 0, tzinfo=timezone.utc)

    state = ApplicationState().begin_query(
        "PETR4",
        occurred_at=timestamp,
    )

    assert state.updated_at == timestamp
