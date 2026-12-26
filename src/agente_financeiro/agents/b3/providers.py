"""Providers de dados de mercado do domínio B3."""

from datetime import date
from decimal import Decimal
from typing import Protocol

from agente_financeiro.agents.b3.models import B3OHLCVBar


class B3OHLCVProvider(Protocol):
    """Interface de leitura de dados OHLCV."""

    def get_bars(
        self,
        symbol: str,
    ) -> tuple[B3OHLCVBar, ...]:
        """Retorna barras diárias do instrumento solicitado."""
        ...


class FixtureOHLCVProvider:
    """Provider determinístico com dados exclusivamente sintéticos.

    Estes registros existem para validar a execução do agente.
    Não representam cotações reais ou históricas da B3.
    """

    FIXTURE_SYMBOL = "TEST3"

    def __init__(self) -> None:
        self._bars = (
            B3OHLCVBar(
                symbol=self.FIXTURE_SYMBOL,
                trading_date=date(2026, 1, 5),
                open=Decimal("100.00"),
                high=Decimal("105.00"),
                low=Decimal("99.00"),
                close=Decimal("103.00"),
                volume=Decimal("150000"),
                trades=1200,
            ),
            B3OHLCVBar(
                symbol=self.FIXTURE_SYMBOL,
                trading_date=date(2026, 1, 6),
                open=Decimal("103.00"),
                high=Decimal("106.00"),
                low=Decimal("101.00"),
                close=Decimal("104.50"),
                volume=Decimal("175000"),
                trades=1450,
            ),
            B3OHLCVBar(
                symbol=self.FIXTURE_SYMBOL,
                trading_date=date(2026, 1, 7),
                open=Decimal("104.50"),
                high=Decimal("108.00"),
                low=Decimal("103.50"),
                close=Decimal("107.00"),
                volume=Decimal("190000"),
                trades=1600,
            ),
        )

    def get_bars(
        self,
        symbol: str,
    ) -> tuple[B3OHLCVBar, ...]:
        """Retorna os registros sintéticos do instrumento."""

        if symbol != self.FIXTURE_SYMBOL:
            return ()

        return self._bars
