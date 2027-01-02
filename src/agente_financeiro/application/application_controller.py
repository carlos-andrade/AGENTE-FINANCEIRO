"""Controlador assíncrono da camada de aplicação."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import date
from queue import Empty, SimpleQueue
from threading import RLock
from typing import Protocol

from agente_financeiro.agents.b3.instruments.contracts import B3InstrumentClass
from agente_financeiro.agents.b3.market_summary.service import B3DailyMarketSummaryResult
from agente_financeiro.application.application_events import (
    ApplicationEvent,
    ApplicationEventType,
)
from agente_financeiro.application.application_service import ApplicationService
from agente_financeiro.application.application_state import ApplicationState
from agente_financeiro.core.contracts import TaskResult


class _ApplicationServiceProtocol(Protocol):
    def query_b3_history(
        self, symbol: str, history_range: str = "1y"
    ) -> TaskResult: ...

    def query_b3_daily_market_summary(
        self,
        *,
        symbol: str,
        instrument_class: B3InstrumentClass,
        trading_date: date,
        isin: str,
    ) -> B3DailyMarketSummaryResult: ...


class ApplicationController:
    """Coordena consultas assíncronas; estado só muda ao drenar eventos."""

    def __init__(
        self,
        service: ApplicationService | _ApplicationServiceProtocol | None = None,
    ) -> None:
        self._service = service if service is not None else ApplicationService()
        self._executor = ThreadPoolExecutor(
            max_workers=1,
            thread_name_prefix="agente-financeiro",
        )
        self._events: SimpleQueue[ApplicationEvent] = SimpleQueue()
        self._state = ApplicationState()
        self._lock = RLock()
        self._closed = False

    @property
    def state(self) -> ApplicationState:
        with self._lock:
            return self._state

    @property
    def is_closed(self) -> bool:
        with self._lock:
            return self._closed

    def _submit(self, symbol: str, event: ApplicationEvent, worker, *args) -> bool:
        with self._lock:
            if self._closed or self._state.is_busy:
                return False
            self._state = self._state.begin_query(symbol)
            self._events.put(event)
            try:
                self._executor.submit(worker, self._state.symbol, *args)
            except RuntimeError as exc:
                self._events.put(
                    ApplicationEvent(
                        event_type=ApplicationEventType.QUERY_FAILED,
                        symbol=self._state.symbol or symbol,
                        error=f"Não foi possível iniciar a consulta: {exc}",
                    )
                )
            return True

    def start_query(self, symbol: str, history_range: str = "1y") -> bool:
        """Inicia consulta histórica BRAPI."""
        normalized = symbol.strip().upper() if isinstance(symbol, str) else symbol
        return self._submit(
            symbol,
            ApplicationEvent(
                event_type=ApplicationEventType.QUERY_STARTED,
                symbol=normalized,
            ),
            self._execute_query,
            history_range,
        )

    def start_daily_summary(
        self,
        *,
        symbol: str,
        instrument_class: B3InstrumentClass,
        trading_date: date,
        isin: str,
    ) -> bool:
        """Inicia consulta multifonte sem converter o resultado em TaskResult."""
        normalized = symbol.strip().upper() if isinstance(symbol, str) else symbol
        return self._submit(
            symbol,
            ApplicationEvent(
                event_type=ApplicationEventType.DAILY_SUMMARY_STARTED,
                symbol=normalized,
            ),
            self._execute_daily_summary,
            instrument_class,
            trading_date,
            isin,
        )

    def _execute_query(self, symbol: str, history_range: str) -> None:
        try:
            result = self._service.query_b3_history(
                symbol=symbol, history_range=history_range
            )
        except Exception as exc:
            self._events.put(
                ApplicationEvent(
                    event_type=ApplicationEventType.QUERY_FAILED,
                    symbol=symbol,
                    error=f"{type(exc).__name__}: {exc}",
                )
            )
            return
        self._events.put(
            ApplicationEvent(
                event_type=ApplicationEventType.QUERY_COMPLETED,
                symbol=symbol,
                result=result,
            )
        )

    def _execute_daily_summary(
        self,
        symbol: str,
        instrument_class: B3InstrumentClass,
        trading_date: date,
        isin: str,
    ) -> None:
        try:
            result = self._service.query_b3_daily_market_summary(
                symbol=symbol,
                instrument_class=instrument_class,
                trading_date=trading_date,
                isin=isin,
            )
        except Exception as exc:
            self._events.put(
                ApplicationEvent(
                    event_type=ApplicationEventType.DAILY_SUMMARY_FAILED,
                    symbol=symbol,
                    error=f"{type(exc).__name__}: {exc}",
                )
            )
            return
        self._events.put(
            ApplicationEvent(
                event_type=ApplicationEventType.DAILY_SUMMARY_COMPLETED,
                symbol=symbol,
                daily_summary_result=result,
            )
        )

    def drain_events(
        self, max_events: int | None = None
    ) -> tuple[ApplicationEvent, ...]:
        """Consome eventos e atualiza estado na thread chamadora."""
        if max_events is not None and (
            not isinstance(max_events, int)
            or isinstance(max_events, bool)
            or max_events < 1
        ):
            raise ValueError("max_events deve ser um inteiro positivo ou None.")

        processed: list[ApplicationEvent] = []
        with self._lock:
            while max_events is None or len(processed) < max_events:
                try:
                    event = self._events.get_nowait()
                except Empty:
                    break
                if event.event_type is ApplicationEventType.QUERY_COMPLETED:
                    if event.result is None:
                        raise RuntimeError("Evento de conclusão sem resultado.")
                    self._state = self._state.finish_query(event.result)
                elif event.event_type is ApplicationEventType.DAILY_SUMMARY_COMPLETED:
                    if event.daily_summary_result is None:
                        raise RuntimeError("Evento diário sem resultado.")
                    self._state = self._state.finish_daily_summary(
                        event.daily_summary_result
                    )
                elif event.event_type in (
                    ApplicationEventType.QUERY_FAILED,
                    ApplicationEventType.DAILY_SUMMARY_FAILED,
                ):
                    if event.error is None:
                        raise RuntimeError("Evento de falha sem descrição.")
                    self._state = self._state.fail_query(event.error)
                processed.append(event)
        return tuple(processed)

    def close(self, *, wait: bool = False) -> None:
        """Impede novas consultas; wait=False não bloqueia a thread chamadora."""
        with self._lock:
            if self._closed:
                return
            self._closed = True
            self._executor.shutdown(wait=wait, cancel_futures=True)
