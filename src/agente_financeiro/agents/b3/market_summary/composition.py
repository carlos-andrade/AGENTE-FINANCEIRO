"""Composição dos providers para resumos diários do mercado à vista B3."""

from datetime import date
from typing import Protocol

from agente_financeiro.agents.b3.instruments.contracts import B3InstrumentClass
from agente_financeiro.agents.b3.market_summary.adapters.bdi_equities import (
    B3EquitiesDailySummaryAdapter,
)
from agente_financeiro.agents.b3.market_summary.adapters.brapi import (
    BrapiDailySummaryAdapter,
)
from agente_financeiro.agents.b3.market_summary.providers import B3DailyMetricName
from agente_financeiro.agents.b3.market_summary.service import (
    B3DailyMarketSummaryService,
)


class _FileProvider(Protocol):
    @property
    def metadata(self) -> object: ...

    def get_result(self, trading_date: date) -> object: ...


class _BrapiProvider(Protocol):
    @property
    def metadata(self) -> object: ...

    def get_result(self, symbol: str) -> object: ...


SUPPORTED_CASH_CLASSES = frozenset(
    {
        B3InstrumentClass.EQUITY,
        B3InstrumentClass.ETF,
        B3InstrumentClass.REAL_ESTATE_FUND,
        B3InstrumentClass.BDR,
    }
)


def build_b3_cash_market_summary_service(
    *,
    instrument_class: B3InstrumentClass,
    b3_file_provider: _FileProvider,
    brapi_provider: _BrapiProvider | None = None,
    expected_metrics: tuple[B3DailyMetricName, ...] = tuple(B3DailyMetricName),
) -> B3DailyMarketSummaryService:
    """Monta o serviço para uma classe de instrumento do mercado à vista.

    O provider B3 é sempre incluído. BRAPI é incluída somente para EQUITY,
    classe suportada pelo adapter BRAPI atual. Providers permanecem separados
    no serviço para que uma falha de uma fonte não descarte observações obtidas
    pela outra.

    A composição não cria clientes HTTP nem executa chamadas. O chamador mantém
    a responsabilidade pelo ciclo de vida dos providers que injetou.
    """

    if not isinstance(instrument_class, B3InstrumentClass):
        raise TypeError("instrument_class deve ser B3InstrumentClass.")
    if instrument_class not in SUPPORTED_CASH_CLASSES:
        raise ValueError("Classe fora do escopo de renda variável à vista.")
    if brapi_provider is not None and instrument_class != B3InstrumentClass.EQUITY:
        raise ValueError("BRAPI só pode ser composta para a classe EQUITY nesta versão.")

    providers = [B3EquitiesDailySummaryAdapter(b3_file_provider)]
    if brapi_provider is not None:
        providers.append(BrapiDailySummaryAdapter(brapi_provider))

    return B3DailyMarketSummaryService(
        tuple(providers),
        expected_metrics=expected_metrics,
    )
