from datetime import UTC, date, datetime
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest

from agente_financeiro.agents.b3.instruments.contracts import (
    B3InstrumentClass,
    B3InstrumentIdentity,
)
from agente_financeiro.agents.b3.market_summary.adapters.brapi import (
    BrapiDailySummaryAdapter,
)
from agente_financeiro.agents.b3.market_summary.providers import B3DailyMetricName


TRADING_DATE = date(2026, 12, 28)
INSTRUMENT = B3InstrumentIdentity(
    symbol="PETR4",
    instrument_class=B3InstrumentClass.EQUITY,
)


def make_bar(day: date, close: str) -> SimpleNamespace:
    return SimpleNamespace(
        trading_date=day,
        open=Decimal(close),
        high=Decimal(close) + Decimal("1"),
        low=Decimal(close) - Decimal("1"),
        close=Decimal(close),
        volume=Decimal("125000"),
    )


class FakeBrapiProvider:
    def __init__(self, bars: tuple[object, ...]) -> None:
        source = SimpleNamespace(
            namespace="brapi",
            name="brapi - API de dados financeiros",
        )
        self.metadata = SimpleNamespace(source=source, is_synthetic=False)
        self.result = SimpleNamespace(
            bars=bars,
            received_at=datetime(2026, 12, 28, 21, 0, tzinfo=UTC),
            evidence=SimpleNamespace(evidence_id=uuid4()),
            provenance=SimpleNamespace(provenance_id=uuid4()),
            payload_sha256="a" * 64,
        )
        self.requested_symbols: list[str] = []

    def get_result(self, symbol: str) -> object:
        self.requested_symbols.append(symbol)
        return self.result


def test_adapter_maps_daily_ohlcv_and_previous_close() -> None:
    provider = FakeBrapiProvider(
        (
            make_bar(date(2026, 12, 23), "75.00"),
            make_bar(TRADING_DATE, "81.65"),
        )
    )
    adapter = BrapiDailySummaryAdapter(provider)

    observations = adapter.get_observations(INSTRUMENT, TRADING_DATE)
    values = {item.metric_name: item.value for item in observations}

    assert provider.requested_symbols == ["PETR4"]
    assert values[B3DailyMetricName.OPENING_PRICE] == Decimal("81.65")
    assert values[B3DailyMetricName.HIGH_PRICE] == Decimal("82.65")
    assert values[B3DailyMetricName.LOW_PRICE] == Decimal("80.65")
    assert values[B3DailyMetricName.CLOSING_PRICE] == Decimal("81.65")
    assert values[B3DailyMetricName.PREVIOUS_CLOSE] == Decimal("75.00")
    assert values[B3DailyMetricName.TRADED_QUANTITY] == Decimal("125000")
    assert B3DailyMetricName.FINANCIAL_VOLUME not in values
    assert B3DailyMetricName.TRADE_COUNT not in values
    assert all(item.source.payload_sha256 == "a" * 64 for item in observations)
    assert all(item.is_synthetic is False for item in observations)


def test_adapter_returns_empty_when_requested_session_is_missing() -> None:
    provider = FakeBrapiProvider((make_bar(date(2026, 12, 23), "75.00"),))
    adapter = BrapiDailySummaryAdapter(provider)

    assert adapter.get_observations(INSTRUMENT, TRADING_DATE) == ()


def test_adapter_does_not_infer_previous_close_without_prior_bar() -> None:
    provider = FakeBrapiProvider((make_bar(TRADING_DATE, "81.65"),))
    adapter = BrapiDailySummaryAdapter(provider)

    observations = adapter.get_observations(INSTRUMENT, TRADING_DATE)
    metrics = {item.metric_name for item in observations}

    assert B3DailyMetricName.PREVIOUS_CLOSE not in metrics


def test_adapter_rejects_non_equity_instrument() -> None:
    provider = FakeBrapiProvider((make_bar(TRADING_DATE, "81.65"),))
    adapter = BrapiDailySummaryAdapter(provider)
    option = B3InstrumentIdentity(
        symbol="PETRA300",
        instrument_class=B3InstrumentClass.OPTION,
    )

    with pytest.raises(ValueError, match="somente para EQUITY"):
        adapter.get_observations(option, TRADING_DATE)


def test_adapter_rejects_duplicate_session_bars() -> None:
    provider = FakeBrapiProvider(
        (
            make_bar(TRADING_DATE, "81.65"),
            make_bar(TRADING_DATE, "81.70"),
        )
    )
    adapter = BrapiDailySummaryAdapter(provider)

    with pytest.raises(ValueError, match="mais de uma barra"):
        adapter.get_observations(INSTRUMENT, TRADING_DATE)
