
"""Testes do controlador assíncrono da aplicação."""

from threading import Event, get_ident
from time import monotonic, sleep

import pytest

from agente_financeiro.agents.b3 import FixtureOHLCVProvider
from agente_financeiro.application import (
    ApplicationController,
    ApplicationEventType,
    ApplicationService,
)


def _service() -> ApplicationService:
    return ApplicationService(
        provider_factory=lambda history_range: FixtureOHLCVProvider(),
    )


def _wait_for_terminal_events(
    controller: ApplicationController,
    timeout: float = 3.0,
):
    deadline = monotonic() + timeout
    collected = []

    while monotonic() < deadline:
        collected.extend(controller.drain_events())

        if any(
            event.event_type
            in (
                ApplicationEventType.QUERY_COMPLETED,
                ApplicationEventType.QUERY_FAILED,
            )
            for event in collected
        ):
            return tuple(collected)

        sleep(0.01)

    raise TimeoutError("A consulta não produziu evento terminal no prazo.")


def test_controller_executes_query_asynchronously() -> None:
    controller = ApplicationController(service=_service())

    try:
        main_thread_id = get_ident()
        worker_thread_ids: list[int] = []

        class RecordingService:
            def query_b3_history(
                self,
                symbol: str,
                history_range: str = "1y",
            ):
                worker_thread_ids.append(get_ident())
                return _service().query_b3_history(symbol, history_range)

        controller.close()
        controller = ApplicationController(service=RecordingService())

        assert controller.start_query("PETR4") is True

        events = _wait_for_terminal_events(controller)

        assert worker_thread_ids
        assert worker_thread_ids[0] != main_thread_id
        assert events[0].event_type is ApplicationEventType.QUERY_STARTED
        assert events[-1].event_type is ApplicationEventType.QUERY_COMPLETED
        assert controller.state.is_busy is False
        assert controller.state.symbol == "PETR4"
        assert controller.state.last_result is not None
        assert controller.state.last_error is None
    finally:
        controller.close(wait=True)


def test_controller_rejects_second_query_while_busy() -> None:
    entered = Event()
    release = Event()

    class BlockingService:
        def query_b3_history(
            self,
            symbol: str,
            history_range: str = "1y",
        ):
            entered.set()
            if not release.wait(timeout=3):
                raise TimeoutError("Liberação do teste não recebida.")
            return _service().query_b3_history(symbol, history_range)

    controller = ApplicationController(service=BlockingService())

    try:
        assert controller.start_query("PETR4") is True
        assert entered.wait(timeout=2)

        assert controller.start_query("VALE3") is False
        assert controller.state.symbol == "PETR4"
        assert controller.state.is_busy is True
    finally:
        release.set()
        controller.close(wait=True)


def test_controller_publishes_worker_exception_as_failure_event() -> None:
    class FailingService:
        def query_b3_history(
            self,
            symbol: str,
            history_range: str = "1y",
        ):
            raise RuntimeError("Falha simulada.")

    controller = ApplicationController(service=FailingService())

    try:
        assert controller.start_query("PETR4") is True

        events = _wait_for_terminal_events(controller)

        assert events[0].event_type is ApplicationEventType.QUERY_STARTED
        assert events[-1].event_type is ApplicationEventType.QUERY_FAILED
        assert "RuntimeError: Falha simulada." in events[-1].error
        assert controller.state.is_busy is False
        assert controller.state.last_error == "RuntimeError: Falha simulada."
    finally:
        controller.close(wait=True)


def test_controller_does_not_update_state_before_draining_events() -> None:
    entered = Event()
    release = Event()

    class BlockingService:
        def query_b3_history(
            self,
            symbol: str,
            history_range: str = "1y",
        ):
            entered.set()
            if not release.wait(timeout=3):
                raise TimeoutError("Liberação do teste não recebida.")
            return _service().query_b3_history(symbol, history_range)

    controller = ApplicationController(service=BlockingService())

    try:
        assert controller.start_query("PETR4") is True
        assert entered.wait(timeout=2)

        started_events = controller.drain_events(max_events=1)

        assert len(started_events) == 1
        assert started_events[0].event_type is ApplicationEventType.QUERY_STARTED
        assert controller.state.is_busy is True
        assert controller.state.last_result is None

        release.set()
        terminal_events = _wait_for_terminal_events(controller)

        assert terminal_events[-1].event_type is ApplicationEventType.QUERY_COMPLETED
        assert controller.state.is_busy is False
        assert controller.state.last_result is not None
    finally:
        release.set()
        controller.close(wait=True)


def test_controller_rejects_query_after_close() -> None:
    controller = ApplicationController(service=_service())

    controller.close()

    assert controller.is_closed is True
    assert controller.start_query("PETR4") is False


def test_controller_close_is_idempotent() -> None:
    controller = ApplicationController(service=_service())

    controller.close()
    controller.close()

    assert controller.is_closed is True


def test_controller_rejects_invalid_max_events() -> None:
    controller = ApplicationController(service=_service())

    try:
        with pytest.raises(ValueError, match="max_events"):
            controller.drain_events(max_events=0)

        with pytest.raises(ValueError, match="max_events"):
            controller.drain_events(max_events=-1)
    finally:
        controller.close(wait=True)


def test_controller_rejects_boolean_max_events() -> None:
    controller = ApplicationController(service=_service())

    try:
        with pytest.raises(ValueError, match="max_events"):
            controller.drain_events(max_events=True)
    finally:
        controller.close(wait=True)
