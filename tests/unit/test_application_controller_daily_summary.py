"""Testes do fluxo assíncrono de resumo diário multifonte."""

from datetime import date
from threading import Event, get_ident
from time import monotonic, sleep

from agente_financeiro.agents.b3.instruments.contracts import B3InstrumentClass
from agente_financeiro.agents.b3.market_summary.service import (
    B3DailyMarketSummaryResult,
    B3DailySummaryStatus,
)
from agente_financeiro.application import ApplicationController, ApplicationEventType

TRADING_DATE = date(2026, 12, 28)


def _result(status: B3DailySummaryStatus) -> B3DailyMarketSummaryResult:
    from agente_financeiro.agents.b3.instruments.contracts import B3InstrumentIdentity
    from agente_financeiro.agents.b3.market_summary.reconciliation import B3MetricReconciliation

    return B3DailyMarketSummaryResult(
        instrument=B3InstrumentIdentity(
            symbol="PETR4",
            instrument_class=B3InstrumentClass.EQUITY,
            isin="BRPETRACNPR6",
        ),
        trading_date=TRADING_DATE,
        status=status,
        reconciliation=B3MetricReconciliation(
            consolidated=(), conflicts=(), missing_metrics=()
        ),
    )


def _wait_terminal(controller: ApplicationController, timeout: float = 3.0):
    deadline = monotonic() + timeout
    events = []
    while monotonic() < deadline:
        events.extend(controller.drain_events())
        if any(
            event.event_type in (
                ApplicationEventType.DAILY_SUMMARY_COMPLETED,
                ApplicationEventType.DAILY_SUMMARY_FAILED,
            )
            for event in events
        ):
            return tuple(events)
        sleep(0.01)
    raise TimeoutError("Resumo diário não produziu evento terminal.")


def test_daily_summary_runs_in_worker_and_preserves_result_status() -> None:
    expected = _result(B3DailySummaryStatus.CONFLICTED)
    worker_ids = []

    class Service:
        def query_b3_daily_market_summary(self, **kwargs):
            worker_ids.append(get_ident())
            return expected

    controller = ApplicationController(service=Service())
    try:
        main_id = get_ident()
        assert controller.start_daily_summary(
            symbol="petr4",
            instrument_class=B3InstrumentClass.EQUITY,
            trading_date=TRADING_DATE,
            isin="BRPETRACNPR6",
        )
        events = _wait_terminal(controller)
        assert events[0].event_type is ApplicationEventType.DAILY_SUMMARY_STARTED
        assert events[-1].event_type is ApplicationEventType.DAILY_SUMMARY_COMPLETED
        assert worker_ids and worker_ids[0] != main_id
        assert events[-1].daily_summary_result is expected
        assert events[-1].daily_summary_result.status is B3DailySummaryStatus.CONFLICTED
        assert controller.state.last_daily_summary_result is expected
        assert controller.state.is_busy is False
    finally:
        controller.close(wait=True)


def test_daily_summary_preserves_all_domain_statuses() -> None:
    for status in B3DailySummaryStatus:
        expected = _result(status)

        class Service:
            def __init__(self, result):
                self._result = result

            def query_b3_daily_market_summary(self, **kwargs):
                return self._result

        controller = ApplicationController(service=Service(expected))
        try:
            assert controller.start_daily_summary(
                symbol="PETR4",
                instrument_class=B3InstrumentClass.EQUITY,
                trading_date=TRADING_DATE,
                isin="BRPETRACNPR6",
            )
            _wait_terminal(controller)
            assert controller.state.last_daily_summary_result is expected
            assert controller.state.last_daily_summary_result.status is status
        finally:
            controller.close(wait=True)


def test_daily_summary_worker_failure_is_reported() -> None:
    class Service:
        def query_b3_daily_market_summary(self, **kwargs):
            raise RuntimeError("falha simulada")

    controller = ApplicationController(service=Service())
    try:
        assert controller.start_daily_summary(
            symbol="PETR4",
            instrument_class=B3InstrumentClass.EQUITY,
            trading_date=TRADING_DATE,
            isin="BRPETRACNPR6",
        )
        events = _wait_terminal(controller)
        assert events[-1].event_type is ApplicationEventType.DAILY_SUMMARY_FAILED
        assert "RuntimeError: falha simulada" in events[-1].error
        assert controller.state.is_busy is False
        assert controller.state.last_error == "RuntimeError: falha simulada"
    finally:
        controller.close(wait=True)


def test_daily_summary_rejects_second_operation_while_busy() -> None:
    entered = Event()
    release = Event()

    class Service:
        def query_b3_daily_market_summary(self, **kwargs):
            entered.set()
            assert release.wait(timeout=3)
            return _result(B3DailySummaryStatus.PARTIAL)

    controller = ApplicationController(service=Service())
    try:
        assert controller.start_daily_summary(
            symbol="PETR4",
            instrument_class=B3InstrumentClass.EQUITY,
            trading_date=TRADING_DATE,
            isin="BRPETRACNPR6",
        )
        assert entered.wait(timeout=2)
        assert not controller.start_daily_summary(
            symbol="VALE3",
            instrument_class=B3InstrumentClass.EQUITY,
            trading_date=TRADING_DATE,
            isin="BRLRENACNOR1",
        )
    finally:
        release.set()
        controller.close(wait=True)


def test_state_changes_only_when_events_are_drained() -> None:
    entered = Event()
    release = Event()
    main_id = get_ident()
    worker_ids = []

    class Service:
        def query_b3_daily_market_summary(self, **kwargs):
            worker_ids.append(get_ident())
            entered.set()
            assert release.wait(timeout=3)
            return _result(B3DailySummaryStatus.PARTIAL)

    controller = ApplicationController(service=Service())
    try:
        assert controller.start_daily_summary(
            symbol="PETR4",
            instrument_class=B3InstrumentClass.EQUITY,
            trading_date=TRADING_DATE,
            isin="BRPETRACNPR6",
        )
        assert entered.wait(timeout=2)
        started = controller.drain_events(max_events=1)
        assert started[0].event_type is ApplicationEventType.DAILY_SUMMARY_STARTED
        assert controller.state.is_busy
        release.set()
        deadline = monotonic() + 3
        while monotonic() < deadline:
            if controller._events.qsize() > 0:
                break
            sleep(0.01)
        assert controller.state.is_busy
        terminal = controller.drain_events()
        assert terminal[-1].event_type is ApplicationEventType.DAILY_SUMMARY_COMPLETED
        assert not controller.state.is_busy
        assert worker_ids and worker_ids[0] != main_id
    finally:
        release.set()
        controller.close(wait=True)
