"""Testes do motor de qualidade OHLCV."""

from datetime import date
from decimal import Decimal

from agente_financeiro.agents.b3.models import B3OHLCVBar
from agente_financeiro.core.enums import DataQuality
from agente_financeiro.data.quality.models import (
    QualityFindingCode,
    QualityFindingSeverity,
)
from agente_financeiro.data.quality.ohlcv import OHLCVQualityEngine


def make_bar(
    *,
    symbol: str = "PETR4",
    trading_date: date = date(2026, 12, 28),
    open_price: Decimal = Decimal("35.10"),
    high: Decimal = Decimal("36.00"),
    low: Decimal = Decimal("34.90"),
    close: Decimal = Decimal("35.80"),
    volume: Decimal = Decimal("12500000"),
    trades: int | None = None,
) -> B3OHLCVBar:
    return B3OHLCVBar(
        symbol=symbol,
        trading_date=trading_date,
        open=open_price,
        high=high,
        low=low,
        close=close,
        volume=volume,
        trades=trades,
    )


def test_structurally_consistent_series_is_unverified() -> None:
    engine = OHLCVQualityEngine()

    bars = (
        make_bar(trading_date=date(2026, 12, 28)),
        make_bar(trading_date=date(2026, 12, 29)),
    )

    report = engine.evaluate(symbol="PETR4", bars=bars)

    assert report.quality == DataQuality.UNVERIFIED
    assert report.structural_validation_passed is True
    assert report.is_structurally_valid is True
    assert report.has_errors is False
    assert report.calendar_validation_performed is False


def test_empty_series_is_invalid() -> None:
    report = OHLCVQualityEngine().evaluate(
        symbol="PETR4",
        bars=(),
    )

    assert report.quality == DataQuality.INVALID
    assert report.has_errors is True
    assert any(
        finding.code == QualityFindingCode.EMPTY_SERIES
        for finding in report.findings
    )


def test_invalid_ohlc_relationship_is_rejected() -> None:
    invalid_bar = B3OHLCVBar.model_construct(
        symbol="PETR4",
        trading_date=date(2026, 12, 28),
        open=Decimal("35.10"),
        high=Decimal("34.00"),
        low=Decimal("34.90"),
        close=Decimal("35.80"),
        adjusted_close=None,
        volume=Decimal("1000"),
        trades=None,
    )

    report = OHLCVQualityEngine().evaluate(
        symbol="PETR4",
        bars=(invalid_bar,),
    )

    assert report.quality == DataQuality.INVALID
    assert any(
        finding.code == QualityFindingCode.INVALID_OHLC_RELATIONSHIP
        for finding in report.findings
    )


def test_non_finite_ohlc_value_is_rejected() -> None:
    invalid_bar = B3OHLCVBar.model_construct(
        symbol="PETR4",
        trading_date=date(2026, 12, 28),
        open=Decimal("NaN"),
        high=Decimal("36.00"),
        low=Decimal("34.90"),
        close=Decimal("35.80"),
        adjusted_close=None,
        volume=Decimal("1000"),
        trades=None,
    )

    report = OHLCVQualityEngine().evaluate(
        symbol="PETR4",
        bars=(invalid_bar,),
    )

    assert report.quality == DataQuality.INVALID
    assert any(
        finding.code == QualityFindingCode.INVALID_OHLC_VALUE
        for finding in report.findings
    )


def test_negative_volume_is_rejected() -> None:
    invalid_bar = B3OHLCVBar.model_construct(
        symbol="PETR4",
        trading_date=date(2026, 12, 28),
        open=Decimal("35.10"),
        high=Decimal("36.00"),
        low=Decimal("34.90"),
        close=Decimal("35.80"),
        adjusted_close=None,
        volume=Decimal("-1"),
        trades=None,
    )

    report = OHLCVQualityEngine().evaluate(
        symbol="PETR4",
        bars=(invalid_bar,),
    )

    assert report.quality == DataQuality.INVALID
    assert any(
        finding.code == QualityFindingCode.INVALID_VOLUME
        for finding in report.findings
    )


def test_symbol_mismatch_is_rejected() -> None:
    bars = (
        make_bar(symbol="VALE3"),
    )

    report = OHLCVQualityEngine().evaluate(
        symbol="PETR4",
        bars=bars,
    )

    assert report.quality == DataQuality.INVALID
    assert any(
        finding.code == QualityFindingCode.SYMBOL_MISMATCH
        for finding in report.findings
    )


def test_duplicate_trading_dates_are_rejected() -> None:
    trading_date = date(2026, 12, 28)

    bars = (
        make_bar(trading_date=trading_date),
        make_bar(trading_date=trading_date),
    )

    report = OHLCVQualityEngine().evaluate(
        symbol="PETR4",
        bars=bars,
    )

    assert report.quality == DataQuality.INVALID
    assert any(
        finding.code == QualityFindingCode.DUPLICATE_TRADING_DATE
        for finding in report.findings
    )


def test_non_chronological_series_is_rejected() -> None:
    bars = (
        make_bar(trading_date=date(2026, 12, 29)),
        make_bar(trading_date=date(2026, 12, 28)),
    )

    report = OHLCVQualityEngine().evaluate(
        symbol="PETR4",
        bars=bars,
    )

    assert report.quality == DataQuality.INVALID
    assert any(
        finding.code == QualityFindingCode.NON_CHRONOLOGICAL_SERIES
        for finding in report.findings
    )


def test_calendar_date_gap_is_informational_not_blocking() -> None:
    bars = (
        make_bar(trading_date=date(2026, 12, 24)),
        make_bar(trading_date=date(2026, 12, 28)),
    )

    report = OHLCVQualityEngine().evaluate(
        symbol="PETR4",
        bars=bars,
    )

    gap_findings = [
        finding
        for finding in report.findings
        if finding.code == QualityFindingCode.CALENDAR_DATE_GAP
    ]

    assert len(gap_findings) == 1
    assert gap_findings[0].severity == QualityFindingSeverity.INFO
    assert report.has_errors is False
    assert report.quality == DataQuality.UNVERIFIED
    assert report.calendar_validation_performed is False