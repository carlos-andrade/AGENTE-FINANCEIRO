
"""Controlador assíncrono da camada de aplicação."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from queue import Empty, SimpleQueue
from threading import RLock
from typing import Protocol

from agente_financeiro.application.application_events import (
    ApplicationEvent,
    ApplicationEventType,
)
from agente_financeiro.application.application_service import (
    ApplicationService,
)
from agente_financeiro.application.application_state import (
    ApplicationState,
)
from agente_financeiro.core.contracts import TaskResult


class _ApplicationServiceProtocol(Protocol):
    """Contrato mínimo exigido pelo controlador."""

    def query_b3_history(
        self,
        symbol: str,
        history_range: str = "1y",
    ) -> TaskResult:
        """Executa uma consulta histórica B3."""


class ApplicationController:
    """Coordena consultas assíncronas sem dependência da interface gráfica.

    A worker executa somente o serviço e publica eventos na fila.
    O estado é atualizado exclusivamente pela thread que chama
    start_query() e drain_events().
    """

    def __init__(
        self,
        service: ApplicationService | _ApplicationServiceProtocol | None = None,
    ) -> None:
        self._service = (
            service if service is not None else ApplicationService()
        )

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
        """Retorna o snapshot atual do estado operacional."""

        with self._lock:
            return self._state

    @property
    def is_closed(self) -> bool:
        """Indica se o controlador foi encerrado."""

        with self._lock:
            return self._closed

    def start_query(
        self,
        symbol: str,
        history_range: str = "1y",
    ) -> bool:
        """Inicia uma consulta em worker thread.

        Retorna False quando o controlador está encerrado ou ocupado.
        Retorna True quando a solicitação foi aceita para execução.
        """

        with self._lock:
            if self._closed or self._state.is_busy:
                return False

            self._state = self._state.begin_query(symbol)

            normalized_symbol = self._state.symbol
            if normalized_symbol is None:
                raise RuntimeError("Estado inválido: símbolo não definido.")

            self._events.put(
                ApplicationEvent(
                    event_type=ApplicationEventType.QUERY_STARTED,
                    symbol=normalized_symbol,
                )
            )

            try:
                self._executor.submit(
                    self._execute_query,
                    normalized_symbol,
                    history_range,
                )
            except RuntimeError as exc:
                self._events.put(
                    ApplicationEvent(
                        event_type=ApplicationEventType.QUERY_FAILED,
                        symbol=normalized_symbol,
                        error=f"Não foi possível iniciar a consulta: {exc}",
                    )
                )

            return True

    def _execute_query(
        self,
        symbol: str,
        history_range: str,
    ) -> None:
        """Executa o serviço na worker thread e publica o resultado."""

        try:
            result = self._service.query_b3_history(
                symbol=symbol,
                history_range=history_range,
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

    def drain_events(
        self,
        max_events: int | None = None,
    ) -> tuple[ApplicationEvent, ...]:
        """Consome eventos e atualiza o estado na thread chamadora.

        Deve ser chamado periodicamente pela thread principal da GUI.
        Não executa callbacks nem manipula widgets.
        """

        if max_events is not None and (
            not isinstance(max_events, int)
            or isinstance(max_events, bool)
            or max_events < 1
        ):
            raise ValueError(
                "max_events deve ser um inteiro positivo ou None.")

        processed: list[ApplicationEvent] = []

        with self._lock:
            while max_events is None or len(processed) < max_events:
                try:
                    event = self._events.get_nowait()
                except Empty:
                    break

                if event.event_type is ApplicationEventType.QUERY_COMPLETED:
                    if event.result is None:
                        raise RuntimeError(
                            "Evento de conclusão sem resultado."
                        )
                    self._state = self._state.finish_query(event.result)

                elif event.event_type is ApplicationEventType.QUERY_FAILED:
                    if event.error is None:
                        raise RuntimeError(
                            "Evento de falha sem descrição."
                        )
                    self._state = self._state.fail_query(event.error)

                processed.append(event)

        return tuple(processed)

    def close(self, *, wait: bool = False) -> None:
        """Encerra o controlador e impede novas consultas.

        wait=False não bloqueia a thread chamadora. Uma consulta que já
        esteja em execução poderá terminar em segundo plano.
        """

        with self._lock:
            if self._closed:
                return

            self._closed = True
            self._executor.shutdown(
                wait=wait,
                cancel_futures=True,
            )
