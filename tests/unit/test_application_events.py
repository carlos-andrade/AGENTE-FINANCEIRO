"""Testes dos eventos da camada de aplicação."""

import pytest

from agente_financeiro.agents.b3 import FixtureOHLCVProvider
from agente_financeiro.application import (
    ApplicationEvent,
    ApplicationEventType,
    ApplicationService,
)


def _successful_result():
    service = ApplicationService(
        provider_factory=lambda history_range: FixtureOHLCVProvider(),
    )
    return service.query_b3_history("PETR4")


def test_query_started_event() -> None:
    event = ApplicationEvent(
        event_type=ApplicationEventType.QUERY_STARTED,
        symbol="petr4",
    )

    assert event.event_type is ApplicationEventType.QUERY_STARTED
    assert event.symbol == "PETR4"
    assert event.result is None
    assert event.error is None


def test_query_completed_event_requires_result() -> None:
    event = ApplicationEvent(
        event_type=ApplicationEventType.QUERY_COMPLETED,
        symbol="PETR4",
        result=_successful_result(),
    )

    assert event.event_type is ApplicationEventType.QUERY_COMPLETED
    assert event.result is not None


def test_query_completed_event_rejects_missing_result() -> None:
    with pytest.raises(ValueError, match="exige um TaskResult"):
        ApplicationEvent(
            event_type=ApplicationEventType.QUERY_COMPLETED,
            symbol="PETR4",
        )


def test_query_failed_event_requires_error() -> None:
    event = ApplicationEvent(
        event_type=ApplicationEventType.QUERY_FAILED,
        symbol="PETR4",
        error="Falha de conexão.",
    )

    assert event.event_type is ApplicationEventType.QUERY_FAILED
    assert event.error == "Falha de conexão."


def test_query_failed_event_rejects_missing_error() -> None:
    with pytest.raises(ValueError, match="exige uma descrição de erro"):
        ApplicationEvent(
            event_type=ApplicationEventType.QUERY_FAILED,
            symbol="PETR4",
        )


def test_query_started_rejects_result() -> None:
    with pytest.raises(ValueError, match="não pode conter result ou error"):
        ApplicationEvent(
            event_type=ApplicationEventType.QUERY_STARTED,
            symbol="PETR4",
            result=_successful_result(),
        )


def test_query_failed_rejects_result() -> None:
    with pytest.raises(ValueError, match="não pode conter result"):
        ApplicationEvent(
            event_type=ApplicationEventType.QUERY_FAILED,
            symbol="PETR4",
            error="Falha.",
            result=_successful_result(),
        )


def test_event_rejects_empty_symbol() -> None:
    with pytest.raises(ValueError, match="símbolo do evento"):
        ApplicationEvent(
            event_type=ApplicationEventType.QUERY_STARTED,
            symbol=" ",
        )


def test_event_is_immutable() -> None:
    event = ApplicationEvent(
        event_type=ApplicationEventType.QUERY_STARTED,
        symbol="PETR4",
    )

    with pytest.raises(AttributeError):
        event.symbol = "VALE3"  # type: ignore[misc]
