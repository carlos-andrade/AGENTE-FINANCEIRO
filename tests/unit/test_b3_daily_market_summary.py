from datetime import date
from decimal import Decimal

import pytest

from agente_financeiro.agents.b3.instruments.contracts import (
    B3InstrumentClass,
    B3InstrumentIdentity,
)
from agente_financeiro.agents.b3.market_summary import (
    build_daily_market_summary,
    missing_market_metrics,
    validate_metric_source_coverage,
)


def instrument() -> B3InstrumentIdentity:
    return B3InstrumentIdentity(symbol="PETR4", instrument_class=B3InstrumentClass.EQUITY)


def test_calculates_daily_variation_and_amplitude() -> None:
    summary = build_daily_market_summary(
        instrument=instrument(),
        trading_date=date(2026, 12, 28),
        opening_price=Decimal("76.51"),
        high_price=Decimal("82.97"),
        low_price=Decimal("76.13"),
        closing_price=Decimal("81.65"),
        previous_close=Decimal("77.11"),
        financial_volume=Decimal("378390000"),
        traded_quantity=Decimal("4780000"),
        trade_count=70448,
        is_synthetic=False,
    )
    assert summary.variation_pct == Decimal("5.89")
    assert summary.amplitude == Decimal("6.84")
    assert summary.amplitude_pct == Decimal("8.87")
    assert missing_market_metrics(summary) == ()


def test_missing_fields_are_not_fabricated() -> None:
    summary = build_daily_market_summary(
        instrument=instrument(),
        trading_date=date(2026, 12, 28),
        opening_price=Decimal("10"),
        high_price=Decimal("12"),
        low_price=Decimal("9"),
        closing_price=Decimal("11"),
        is_synthetic=False,
    )
    assert summary.financial_volume is None
    assert summary.trade_count is None
    assert summary.variation_pct is None
    assert "financial_volume" in missing_market_metrics(summary)
    assert "trade_count" in missing_market_metrics(summary)


def test_summary_rejects_inconsistent_amplitude() -> None:
    from agente_financeiro.agents.b3.market_summary.models import B3DailyMarketSummary

    with pytest.raises(ValueError, match="amplitude"):
        B3DailyMarketSummary(
            instrument=instrument(),
            trading_date=date(2026, 12, 28),
            high_price=Decimal("12"),
            low_price=Decimal("9"),
            amplitude=Decimal("2"),
            is_synthetic=False,
        )


def test_metric_source_coverage_reports_unreferenced_values() -> None:
    summary = build_daily_market_summary(
        instrument=instrument(),
        trading_date=date(2026, 12, 28),
        closing_price=Decimal("11"),
        is_synthetic=False,
    )
    assert validate_metric_source_coverage(summary) == ("closing_price",)
