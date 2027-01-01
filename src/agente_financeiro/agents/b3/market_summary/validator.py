"""Validações semânticas para resumos diários B3."""

from agente_financeiro.agents.b3.market_summary.models import B3DailyMarketSummary


def missing_market_metrics(summary: B3DailyMarketSummary) -> tuple[str, ...]:
    """Retorna métricas ausentes sem fabricar valores."""
    required = (
        "opening_price", "high_price", "low_price", "closing_price",
        "financial_volume", "traded_quantity", "trade_count",
    )
    return tuple(name for name in required if getattr(summary, name) is None)


def validate_metric_source_coverage(summary: B3DailyMarketSummary) -> tuple[str, ...]:
    """Lista métricas preenchidas sem referência de fonte correspondente."""
    populated = {
        name for name in (
            "opening_price", "high_price", "low_price", "closing_price",
            "previous_close", "financial_volume", "traded_quantity", "trade_count",
        ) if getattr(summary, name) is not None
    }
    sourced = {item.metric_name for item in summary.metric_sources}
    return tuple(sorted(populated - sourced))
