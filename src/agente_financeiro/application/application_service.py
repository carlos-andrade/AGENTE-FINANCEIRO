"""Camada de aplicação entre interfaces e o runtime operacional."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, timedelta

from agente_financeiro.agents.b3.brapi import (
    BRAPI_RANGES,
    BrapiOHLCVProvider,
)
from agente_financeiro.agents.b3.instruments.contracts import (
    B3InstrumentClass,
    B3InstrumentIdentity,
)
from agente_financeiro.agents.b3.market_summary.b3_equities_file_provider import (
    B3TradeInformationFileProvider,
)
from agente_financeiro.agents.b3.market_summary.composition import (
    SUPPORTED_CASH_CLASSES,
    build_b3_cash_market_summary_service,
)
from agente_financeiro.agents.b3.market_summary.service import (
    B3DailyMarketSummaryResult,
)
from agente_financeiro.agents.b3.providers import B3OHLCVProvider
from agente_financeiro.core.contracts import TaskResult
from agente_financeiro.runtime import (
    build_b3_history_request,
    build_runtime,
)

ProviderFactory = Callable[[str], B3OHLCVProvider]
B3FileProviderFactory = Callable[[], B3TradeInformationFileProvider]
BrapiSummaryProviderFactory = Callable[[date], B3OHLCVProvider]


def _create_brapi_provider(history_range: str) -> B3OHLCVProvider:
    """Cria o provider real usando a configuração do ambiente."""

    return BrapiOHLCVProvider(range=history_range)


def _create_b3_file_provider() -> B3TradeInformationFileProvider:
    """Cria o provider HTTP da B3 para o arquivo diário consolidado."""

    return B3TradeInformationFileProvider()


def _create_brapi_summary_provider(trading_date: date) -> B3OHLCVProvider:
    """Obtém janela suficiente para o pregão solicitado e o fechamento anterior."""

    return BrapiOHLCVProvider(
        start_date=trading_date - timedelta(days=14),
        end_date=trading_date,
    )


class ApplicationService:
    """Expõe operações de aplicação sem acoplar a interface ao runtime.

    Cada consulta cria uma composição isolada e encerra os providers que criou.
    A interface deve chamar os métodos de consulta fora da thread principal.
    """

    def __init__(
        self,
        provider_factory: ProviderFactory | None = None,
        *,
        b3_file_provider_factory: B3FileProviderFactory | None = None,
        brapi_summary_provider_factory: BrapiSummaryProviderFactory | None = None,
    ) -> None:
        self._provider_factory = (
            provider_factory
            if provider_factory is not None
            else _create_brapi_provider
        )
        self._b3_file_provider_factory = (
            b3_file_provider_factory
            if b3_file_provider_factory is not None
            else _create_b3_file_provider
        )
        self._brapi_summary_provider_factory = (
            brapi_summary_provider_factory
            if brapi_summary_provider_factory is not None
            else _create_brapi_summary_provider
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

    def query_b3_daily_market_summary(
        self,
        *,
        symbol: str,
        instrument_class: B3InstrumentClass,
        trading_date: date,
        isin: str,
    ) -> B3DailyMarketSummaryResult:
        """Consulta e reconcilia o resumo diário de instrumento à vista B3.

        O provider BRAPI é criado somente para EQUITY. Os providers são
        encerrados mesmo quando a composição ou a coleta falha.
        """

        if not isinstance(symbol, str) or not symbol.strip():
            raise ValueError("O símbolo B3 deve ser uma string não vazia.")
        if not isinstance(instrument_class, B3InstrumentClass):
            raise TypeError("instrument_class deve ser B3InstrumentClass.")
        if instrument_class not in SUPPORTED_CASH_CLASSES:
            raise ValueError("Classe fora do escopo de renda variável à vista.")
        if not isinstance(trading_date, date):
            raise TypeError("trading_date deve ser date.")
        if not isinstance(isin, str) or len(isin.strip()) != 12:
            raise ValueError("ISIN deve conter exatamente 12 caracteres.")

        instrument = B3InstrumentIdentity(
            symbol=symbol.strip().upper(),
            instrument_class=instrument_class,
            isin=isin.strip().upper(),
        )

        b3_provider = self._b3_file_provider_factory()
        brapi_provider: B3OHLCVProvider | None = None

        try:
            if instrument_class is B3InstrumentClass.EQUITY:
                brapi_provider = self._brapi_summary_provider_factory(
                    trading_date
                )

            service = build_b3_cash_market_summary_service(
                instrument_class=instrument_class,
                b3_file_provider=b3_provider,
                brapi_provider=brapi_provider,
            )
            return service.build(
                instrument=instrument,
                trading_date=trading_date,
            )
        finally:
            for provider in (brapi_provider, b3_provider):
                close = getattr(provider, "close", None)
                if callable(close):
                    close()
