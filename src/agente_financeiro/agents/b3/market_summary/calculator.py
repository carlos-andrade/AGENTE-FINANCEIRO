"""Cálculos determinísticos do resumo diário B3."""

from decimal import ROUND_HALF_UP, Decimal

from agente_financeiro.agents.b3.instruments.contracts import (
    B3InstrumentIdentity,
    B3InstrumentTerms,
)
from agente_financeiro.agents.b3.market_summary.models import B3DailyMarketSummary, B3MetricSource

_PERCENT_QUANTUM = Decimal("0.01")


def _percentage(numerator: Decimal, denominator: Decimal) -> Decimal:
    if denominator <= 0:
        raise ValueError("O denominador percentual deve ser positivo.")
    return ((numerator / denominator) * Decimal("100")).quantize(
        _PERCENT_QUANTUM, rounding=ROUND_HALF_UP
    )


def build_daily_market_summary(
    *,
    instrument: B3InstrumentIdentity,
    trading_date,
    opening_price: Decimal | None = None,
    high_price: Decimal | None = None,
    low_price: Decimal | None = None,
    closing_price: Decimal | None = None,
    previous_close: Decimal | None = None,
    financial_volume: Decimal | None = None,
    traded_quantity: Decimal | None = None,
    trade_count: int | None = None,
    terms: B3InstrumentTerms | None = None,
    metric_sources: tuple[B3MetricSource, ...] = (),
    is_synthetic: bool,
) -> B3DailyMarketSummary:
    """Calcula somente métricas matematicamente suportadas pelos dados recebidos."""
    amplitude = None
    if high_price is not None and low_price is not None:
        amplitude = high_price - low_price

    variation_pct = None
    amplitude_pct = None
    if closing_price is not None and previous_close is not None:
        variation_pct = _percentage(closing_price - previous_close, previous_close)
    if amplitude is not None and previous_close is not None:
        amplitude_pct = _percentage(amplitude, previous_close)

    return B3DailyMarketSummary(
        instrument=instrument,
        trading_date=trading_date,
        opening_price=opening_price,
        high_price=high_price,
        low_price=low_price,
        closing_price=closing_price,
        previous_close=previous_close,
        financial_volume=financial_volume,
        traded_quantity=traded_quantity,
        trade_count=trade_count,
        variation_pct=variation_pct,
        amplitude=amplitude,
        amplitude_pct=amplitude_pct,
        terms=terms,
        metric_sources=metric_sources,
        is_synthetic=is_synthetic,
    )
