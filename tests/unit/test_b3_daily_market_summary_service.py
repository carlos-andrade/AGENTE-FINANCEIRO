from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from agente_financeiro.agents.b3.instruments.contracts import (
    B3InstrumentClass,
    B3InstrumentIdentity,
)
from agente_financeiro.agents.b3.market_summary.models import B3MetricSource
from agente_financeiro.agents.b3.market_summary.providers import (
    B3DailyMetricName,
    B3MetricObservation,
)
from agente_financeiro.agents.b3.market_summary.service import (
    B3DailyMarketSummaryService,
    B3DailySummaryStatus,
)


INSTRUMENT = B3InstrumentIdentity(
    symbol="PETR4",
    instrument_class=B3InstrumentClass.EQUITY,
)
TRADING_DATE = date(2026, 12, 28)


def observation(
    metric: B3DailyMetricName,
    value: Decimal | int,
    *,
    namespace: str = "provider-a",
    unit: str | None = None,
    synthetic: bool = False,
) -> B3MetricObservation:
    resolved_unit = unit or (
        "trades" if metric == B3DailyMetricName.TRADE_COUNT
        else "BRL" if metric in {
            B3DailyMetricName.OPENING_PRICE,
            B3DailyMetricName.HIGH_PRICE,
            B3DailyMetricName.LOW_PRICE,
            B3DailyMetricName.CLOSING_PRICE,
            B3DailyMetricName.PREVIOUS_CLOSE,
            B3DailyMetricName.FINANCIAL_VOLUME,
        }
        else "shares"
    )
    return B3MetricObservation(
        instrument=INSTRUMENT,
        trading_date=TRADING_DATE,
        metric_name=metric,
        value=value,
        unit=resolved_unit,
        source=B3MetricSource(
            metric_name=metric.value,
            source_namespace=namespace,
            source_name=f"Fonte {namespace}",
            unit=resolved_unit,
            observed_at=datetime(2026, 12, 28, 21, 0, tzinfo=UTC),
        ),
        is_synthetic=synthetic,
    )


class StaticProvider:
    def __init__(self, name: str, items: tuple[B3MetricObservation, ...]) -> None:
        self._name = name
        self._items = items

    @property
    def provider_name(self) -> str:
        return self._name

    def get_observations(
        self,
        instrument: B3InstrumentIdentity,
        trading_date: date,
    ) -> tuple[B3MetricObservation, ...]:
        return self._items


class FailingProvider:
    @property
    def provider_name(self) -> str:
        return "provider-failing"

    def get_observations(
        self,
        instrument: B3InstrumentIdentity,
        trading_date: date,
    ) -> tuple[B3MetricObservation, ...]:
        raise RuntimeError("mensagem potencialmente sensível")


def full_observations() -> tuple[B3MetricObservation, ...]:
    return (
        observation(B3DailyMetricName.OPENING_PRICE, Decimal("76.51")),
        observation(B3DailyMetricName.HIGH_PRICE, Decimal("82.97")),
        observation(B3DailyMetricName.LOW_PRICE, Decimal("76.13")),
        observation(B3DailyMetricName.CLOSING_PRICE, Decimal("81.65")),
        observation(B3DailyMetricName.PREVIOUS_CLOSE, Decimal("77.11")),
        observation(B3DailyMetricName.FINANCIAL_VOLUME, Decimal("378390000")),
        observation(B3DailyMetricName.TRADED_QUANTITY, Decimal("4780000")),
        observation(B3DailyMetricName.TRADE_COUNT, 70448),
    )


def test_service_builds_complete_summary_from_one_provider() -> None:
    service = B3DailyMarketSummaryService(
        (StaticProvider("provider-a", full_observations()),)
    )

    result = service.build(instrument=INSTRUMENT, trading_date=TRADING_DATE)

    assert result.status == B3DailySummaryStatus.COMPLETE
    assert result.summary is not None
    assert result.summary.opening_price == Decimal("76.51")
    assert result.summary.high_price == Decimal("82.97")
    assert result.summary.low_price == Decimal("76.13")
    assert result.summary.closing_price == Decimal("81.65")
    assert result.summary.financial_volume == Decimal("378390000")
    assert result.summary.trade_count == 70448
    assert result.summary.amplitude == Decimal("6.84")
    assert result.summary.variation_pct == Decimal("5.89")
    assert result.missing_summary_metrics == ()


def test_service_reconciles_matching_sources() -> None:
    first = observation(B3DailyMetricName.CLOSING_PRICE, Decimal("81.65"))
    second = observation(
        B3DailyMetricName.CLOSING_PRICE,
        Decimal("81.65"),
        namespace="provider-b",
    )
    service = B3DailyMarketSummaryService(
        (
            StaticProvider("provider-a", (first,)),
            StaticProvider("provider-b", (second,)),
        ),
        expected_metrics=(B3DailyMetricName.CLOSING_PRICE,),
    )

    result = service.build(instrument=INSTRUMENT, trading_date=TRADING_DATE)

    assert result.status == B3DailySummaryStatus.PARTIAL
    assert result.summary is not None
    assert len(result.summary.metric_sources) == 2


def test_service_blocks_conflicting_sources() -> None:
    service = B3DailyMarketSummaryService(
        (
            StaticProvider(
                "provider-a",
                (observation(B3DailyMetricName.CLOSING_PRICE, Decimal("81.65")),),
            ),
            StaticProvider(
                "provider-b",
                (
                    observation(
                        B3DailyMetricName.CLOSING_PRICE,
                        Decimal("81.70"),
                        namespace="provider-b",
                    ),
                ),
            ),
        ),
        expected_metrics=(B3DailyMetricName.CLOSING_PRICE,),
    )

    result = service.build(instrument=INSTRUMENT, trading_date=TRADING_DATE)

    assert result.status == B3DailySummaryStatus.CONFLICTED
    assert result.summary is None
    assert len(result.reconciliation.conflicts) == 1


def test_service_records_provider_failure_and_returns_partial_data() -> None:
    service = B3DailyMarketSummaryService(
        (
            StaticProvider(
                "provider-a",
                (observation(B3DailyMetricName.CLOSING_PRICE, Decimal("81.65")),),
            ),
            FailingProvider(),
        ),
        expected_metrics=(B3DailyMetricName.CLOSING_PRICE,),
    )

    result = service.build(instrument=INSTRUMENT, trading_date=TRADING_DATE)

    assert result.status == B3DailySummaryStatus.PARTIAL
    assert result.summary is not None
    assert len(result.provider_failures) == 1
    assert result.provider_failures[0].error_type == "RuntimeError"
    assert "mensagem potencialmente sensível" not in str(result)


def test_service_rejects_mixed_synthetic_nature() -> None:
    items = (
        observation(
            B3DailyMetricName.OPENING_PRICE,
            Decimal("76.51"),
            synthetic=True,
        ),
        observation(
            B3DailyMetricName.CLOSING_PRICE,
            Decimal("81.65"),
            synthetic=False,
        ),
    )
    service = B3DailyMarketSummaryService(
        (StaticProvider("provider-a", items),),
        expected_metrics=(
            B3DailyMetricName.OPENING_PRICE,
            B3DailyMetricName.CLOSING_PRICE,
        ),
    )

    result = service.build(instrument=INSTRUMENT, trading_date=TRADING_DATE)

    assert result.status == B3DailySummaryStatus.INVALID
    assert result.summary is None


def test_service_rejects_observation_outside_requested_scope() -> None:
    other_instrument = B3InstrumentIdentity(
        symbol="VALE3",
        instrument_class=B3InstrumentClass.EQUITY,
    )
    wrong = B3MetricObservation(
        instrument=other_instrument,
        trading_date=TRADING_DATE,
        metric_name=B3DailyMetricName.CLOSING_PRICE,
        value=Decimal("62.00"),
        unit="BRL",
        source=B3MetricSource(
            metric_name="closing_price",
            source_namespace="provider-a",
            source_name="Fonte A",
            unit="BRL",
            observed_at=datetime(2026, 12, 28, 21, 0, tzinfo=UTC),
        ),
        is_synthetic=False,
    )
    service = B3DailyMarketSummaryService(
        (StaticProvider("provider-a", (wrong,)),),
        expected_metrics=(B3DailyMetricName.CLOSING_PRICE,),
    )

    result = service.build(instrument=INSTRUMENT, trading_date=TRADING_DATE)

    assert result.status == B3DailySummaryStatus.UNAVAILABLE
    assert result.provider_failures[0].error_type == "ValueError"


def test_service_rejects_duplicate_provider_names() -> None:
    provider = StaticProvider("same", ())
    with pytest.raises(ValueError, match="único"):
        B3DailyMarketSummaryService((provider, provider))


def test_service_rejects_non_tuple_providers() -> None:
    with pytest.raises(TypeError, match="tupla"):
        B3DailyMarketSummaryService([])  # type: ignore[arg-type]
