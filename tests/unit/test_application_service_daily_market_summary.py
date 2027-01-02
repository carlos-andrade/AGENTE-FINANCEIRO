from datetime import date
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from agente_financeiro.agents.b3.instruments.contracts import B3InstrumentClass
from agente_financeiro.agents.b3.market_summary.service import (
    B3DailyMarketSummaryResult,
    B3DailySummaryStatus,
)
from agente_financeiro.application.application_service import ApplicationService

TRADING_DATE = date(2026, 12, 28)


class FakeProvider:
    def __init__(self) -> None:
        self.closed = False

    def close(self) -> None:
        self.closed = True


def make_result() -> B3DailyMarketSummaryResult:
    from agente_financeiro.agents.b3.instruments.contracts import (
        B3InstrumentIdentity,
    )
    from agente_financeiro.agents.b3.market_summary.reconciliation import (
        B3MetricReconciliation,
    )

    return B3DailyMarketSummaryResult(
        instrument=B3InstrumentIdentity(
            symbol="PETR4",
            instrument_class=B3InstrumentClass.EQUITY,
            isin="BRPETRACNPR6",
        ),
        trading_date=TRADING_DATE,
        status=B3DailySummaryStatus.UNAVAILABLE,
        reconciliation=B3MetricReconciliation(
            consolidated=(),
            conflicts=(),
            missing_metrics=(),
        ),
    )


def test_daily_summary_uses_both_providers_for_equity() -> None:
    b3 = FakeProvider()
    brapi = FakeProvider()
    expected = make_result()

    service = ApplicationService(
        b3_file_provider_factory=lambda: b3,
        brapi_summary_provider_factory=lambda trading_date: brapi,
    )

    with patch(
        "agente_financeiro.application.application_service."
        "build_b3_cash_market_summary_service"
    ) as compose:
        compose.return_value.build.return_value = expected

        result = service.query_b3_daily_market_summary(
            symbol="petr4",
            instrument_class=B3InstrumentClass.EQUITY,
            trading_date=TRADING_DATE,
            isin="BRPETRACNPR6",
        )

    assert result is expected
    compose.assert_called_once()
    assert compose.call_args.kwargs["brapi_provider"] is brapi
    assert b3.closed
    assert brapi.closed


def test_daily_summary_does_not_create_brapi_for_etf() -> None:
    b3 = FakeProvider()
    brapi_factory_calls: list[date] = []
    service = ApplicationService(
        b3_file_provider_factory=lambda: b3,
        brapi_summary_provider_factory=lambda trading_date: (
            brapi_factory_calls.append(trading_date) or FakeProvider()
        ),
    )

    with patch(
        "agente_financeiro.application.application_service."
        "build_b3_cash_market_summary_service"
    ) as compose:
        compose.return_value.build.return_value = make_result()
        service.query_b3_daily_market_summary(
            symbol="BOVA11",
            instrument_class=B3InstrumentClass.ETF,
            trading_date=TRADING_DATE,
            isin="BRBOVACTF001",
        )

    assert brapi_factory_calls == []
    assert compose.call_args.kwargs["brapi_provider"] is None
    assert b3.closed


@pytest.mark.parametrize(
    ("kwargs", "error"),
    [
        (
            {
                "symbol": "",
                "instrument_class": B3InstrumentClass.EQUITY,
                "trading_date": TRADING_DATE,
                "isin": "BRPETRACNPR6",
            },
            ValueError,
        ),
        (
            {
                "symbol": "PETR4",
                "instrument_class": B3InstrumentClass.OPTION,
                "trading_date": TRADING_DATE,
                "isin": "BRPETRACNPR6",
            },
            ValueError,
        ),
        (
            {
                "symbol": "PETR4",
                "instrument_class": B3InstrumentClass.EQUITY,
                "trading_date": "2026-12-28",
                "isin": "BRPETRACNPR6",
            },
            TypeError,
        ),
        (
            {
                "symbol": "PETR4",
                "instrument_class": B3InstrumentClass.EQUITY,
                "trading_date": TRADING_DATE,
                "isin": "INVALID",
            },
            ValueError,
        ),
    ],
)
def test_daily_summary_rejects_invalid_input(kwargs: dict, error: type[Exception]) -> None:
    service = ApplicationService(
        b3_file_provider_factory=FakeProvider,
        brapi_summary_provider_factory=lambda trading_date: FakeProvider(),
    )

    with pytest.raises(error):
        service.query_b3_daily_market_summary(**kwargs)
