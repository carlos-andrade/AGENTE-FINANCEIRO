
"""Testes de integração do motor de qualidade com o executor B3."""

from datetime import date
from decimal import Decimal

from agente_financeiro.agents.b3 import (
    B3OHLCVBar,
    FixtureOHLCVProvider,
)
from agente_financeiro.core.contracts import TaskStatus
from agente_financeiro.core.enums import DataQuality
from agente_financeiro.runtime import (
    build_b3_history_request,
    build_runtime,
)


class GapFixtureProvider(FixtureOHLCVProvider):
    """Fixture com intervalo entre datas observadas."""

    def __init__(self) -> None:
        super().__init__()

        self._bars = (
            B3OHLCVBar(
                symbol="TEST3",
                trading_date=date(2026, 1, 5),
                open=Decimal("100"),
                high=Decimal("105"),
                low=Decimal("99"),
                close=Decimal("103"),
                volume=Decimal("150000"),
            ),
            B3OHLCVBar(
                symbol="TEST3",
                trading_date=date(2026, 1, 8),
                open=Decimal("103"),
                high=Decimal("106"),
                low=Decimal("101"),
                close=Decimal("104"),
                volume=Decimal("175000"),
            ),
        )


class InvalidFixtureProvider(FixtureOHLCVProvider):
    """Fixture artificialmente inconsistente para teste de segurança."""

    def __init__(self) -> None:
        super().__init__()

        invalid_bar = B3OHLCVBar.model_construct(
            symbol="TEST3",
            trading_date=date(2026, 1, 5),
            open=Decimal("100"),
            high=Decimal("95"),
            low=Decimal("99"),
            close=Decimal("101"),
            adjusted_close=None,
            volume=Decimal("150000"),
            trades=None,
        )

        self._bars = (invalid_bar,)


def test_runtime_includes_quality_report() -> None:
    runtime = build_runtime()

    result = runtime.orchestrator.submit(
        build_b3_history_request("TEST3")
    )

    assert result.status == TaskStatus.SUCCESS
    assert result.result is not None

    assert result.sources[0].quality == DataQuality.UNVERIFIED

    quality_report = result.result["quality_report"]

    assert quality_report["quality"] == "unverified"
    assert quality_report["structural_validation_passed"] is True
    assert quality_report["calendar_validation_performed"] is False
    assert quality_report["observations_count"] == 3


def test_calendar_gap_is_informational() -> None:
    runtime = build_runtime(
        provider=GapFixtureProvider()
    )

    result = runtime.orchestrator.submit(
        build_b3_history_request("TEST3")
    )

    assert result.status == TaskStatus.SUCCESS
    assert result.result is not None

    assert result.sources[0].quality == DataQuality.UNVERIFIED

    findings = result.result["quality_report"]["findings"]

    assert any(
        finding["code"] == "CALENDAR_DATE_GAP"
        for finding in findings
    )

    assert any(
        warning.code == "B3_QUALITY_CALENDAR_DATE_GAP"
        for warning in result.warnings
    )


def test_structurally_invalid_bars_fail_closed() -> None:
    runtime = build_runtime(
        provider=InvalidFixtureProvider()
    )

    result = runtime.orchestrator.submit(
        build_b3_history_request("TEST3")
    )

    assert result.status == TaskStatus.FAILED
    assert result.result is None

    assert result.sources[0].quality == DataQuality.INVALID

    assert any(
        warning.code == "B3_QUALITY_EVALUATION_FAILED"
        for warning in result.warnings
    )


def test_empty_provider_result_preserves_partial_status() -> None:
    runtime = build_runtime()

    result = runtime.orchestrator.submit(
        build_b3_history_request("MISSING")
    )

    assert result.status == TaskStatus.PARTIAL
    assert result.result is not None
    assert result.result["records_returned"] == 0
    assert "quality_report" not in result.result
