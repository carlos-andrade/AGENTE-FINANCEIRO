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
from agente_financeiro.agents.b3.market_summary.reconciliation import (
    reconcile_metric_observations,
)


def make_observation(
    metric: B3DailyMetricName,
    value: Decimal | int,
    *,
    namespace: str = "provider-a",
    unit: str = "BRL",
) -> B3MetricObservation:
    return B3MetricObservation(
        instrument=B3InstrumentIdentity(
            symbol="PETR4",
            instrument_class=B3InstrumentClass.EQUITY,
        ),
        trading_date=date(2026, 12, 28),
        metric_name=metric,
        value=value,
        unit=unit,
        source=B3MetricSource(
            metric_name=metric.value,
            source_namespace=namespace,
            source_name=f"Fonte {namespace}",
            unit=unit,
            observed_at=datetime(2026, 12, 28, 21, 0, tzinfo=UTC),
        ),
        is_synthetic=False,
    )


def test_identical_observations_are_consolidated() -> None:
    result = reconcile_metric_observations(
        (
            make_observation(B3DailyMetricName.CLOSING_PRICE, Decimal("81.65")),
            make_observation(
                B3DailyMetricName.CLOSING_PRICE,
                Decimal("81.65"),
                namespace="provider-b",
            ),
        ),
        expected_metrics=(B3DailyMetricName.CLOSING_PRICE,),
    )

    assert len(result.consolidated) == 1
    assert result.consolidated[0].value == Decimal("81.65")
    assert len(result.consolidated[0].sources) == 2
    assert result.conflicts == ()
    assert result.missing_metrics == ()


def test_divergent_values_are_not_silently_selected() -> None:
    result = reconcile_metric_observations(
        (
            make_observation(B3DailyMetricName.CLOSING_PRICE, Decimal("81.65")),
            make_observation(
                B3DailyMetricName.CLOSING_PRICE,
                Decimal("81.70"),
                namespace="provider-b",
            ),
        ),
        expected_metrics=(B3DailyMetricName.CLOSING_PRICE,),
    )

    assert result.consolidated == ()
    assert len(result.conflicts) == 1
    assert result.conflicts[0].metric_name == B3DailyMetricName.CLOSING_PRICE


def test_missing_metrics_are_reported() -> None:
    result = reconcile_metric_observations(
        (),
        expected_metrics=(
            B3DailyMetricName.FINANCIAL_VOLUME,
            B3DailyMetricName.TRADE_COUNT,
        ),
    )

    assert result.missing_metrics == (
        B3DailyMetricName.FINANCIAL_VOLUME,
        B3DailyMetricName.TRADE_COUNT,
    )


def test_different_units_create_conflict() -> None:
    result = reconcile_metric_observations(
        (
            make_observation(
                B3DailyMetricName.TRADED_QUANTITY,
                Decimal("100"),
                unit="shares",
            ),
            make_observation(
                B3DailyMetricName.TRADED_QUANTITY,
                Decimal("100"),
                namespace="provider-b",
                unit="contracts",
            ),
        ),
        expected_metrics=(B3DailyMetricName.TRADED_QUANTITY,),
    )

    assert len(result.conflicts) == 1
    assert result.consolidated == ()


def test_trade_count_requires_integer() -> None:
    with pytest.raises(ValueError, match="trade_count"):
        make_observation(
            B3DailyMetricName.TRADE_COUNT,
            Decimal("10"),
            unit="trades",
        )


def test_float_values_are_rejected() -> None:
    with pytest.raises(ValueError, match="Float"):
        make_observation(
            B3DailyMetricName.CLOSING_PRICE,
            81.65,  # type: ignore[arg-type]
        )


def test_observation_rejects_source_metric_mismatch() -> None:
    with pytest.raises(ValueError, match="metric_name"):
        B3MetricObservation(
            instrument=B3InstrumentIdentity(
                symbol="PETR4",
                instrument_class=B3InstrumentClass.EQUITY,
            ),
            trading_date=date(2026, 12, 28),
            metric_name=B3DailyMetricName.CLOSING_PRICE,
            value=Decimal("81.65"),
            unit="BRL",
            source=B3MetricSource(
                metric_name="opening_price",
                source_namespace="provider-a",
                source_name="Fonte A",
                unit="BRL",
                observed_at=datetime(2026, 12, 28, 21, 0, tzinfo=UTC),
            ),
            is_synthetic=False,
        )


def test_reconciliation_rejects_mixed_instruments() -> None:
    first = make_observation(
        B3DailyMetricName.CLOSING_PRICE,
        Decimal("81.65"),
    )
    second = B3MetricObservation(
        instrument=B3InstrumentIdentity(
            symbol="VALE3",
            instrument_class=B3InstrumentClass.EQUITY,
        ),
        trading_date=first.trading_date,
        metric_name=B3DailyMetricName.CLOSING_PRICE,
        value=Decimal("62.00"),
        unit="BRL",
        source=B3MetricSource(
            metric_name=B3DailyMetricName.CLOSING_PRICE.value,
            source_namespace="provider-b",
            source_name="Fonte provider-b",
            unit="BRL",
            observed_at=datetime(2026, 12, 28, 21, 0, tzinfo=UTC),
        ),
        is_synthetic=False,
    )

    with pytest.raises(ValueError, match="mesmo instrumento e pregão"):
        reconcile_metric_observations((first, second))
