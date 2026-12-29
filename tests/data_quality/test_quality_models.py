"""Testes dos contratos de qualidade de dados."""

import pytest
from pydantic import ValidationError

from agente_financeiro.core.enums import DataQuality
from agente_financeiro.data.quality.models import (
    QualityFinding,
    QualityFindingCode,
    QualityFindingSeverity,
    QualityReport,
)


def test_quality_finding_accepts_valid_contract() -> None:
    finding = QualityFinding(
        code=QualityFindingCode.CALENDAR_DATE_GAP,
        severity=QualityFindingSeverity.INFO,
        message="Intervalo entre datas observadas.",
        field="trading_date",
        symbol="PETR4",
        trading_date="2026-12-29",
        details={"calendar_days_between": 4},
    )

    assert finding.code == QualityFindingCode.CALENDAR_DATE_GAP
    assert finding.severity == QualityFindingSeverity.INFO
    assert finding.symbol == "PETR4"


def test_quality_finding_rejects_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        QualityFinding(
            code=QualityFindingCode.CALENDAR_DATE_GAP,
            severity=QualityFindingSeverity.INFO,
            message="Intervalo entre datas observadas.",
            unexpected_field="not_allowed",
        )


def test_quality_finding_is_immutable() -> None:
    finding = QualityFinding(
        code=QualityFindingCode.EMPTY_SERIES,
        severity=QualityFindingSeverity.ERROR,
        message="Série vazia.",
    )

    with pytest.raises(ValidationError):
        finding.message = "Alteração não permitida"


def test_quality_report_detects_errors_and_warnings() -> None:
    report = QualityReport(
        symbol="PETR4",
        quality=DataQuality.INVALID,
        observations_count=0,
        findings=(
            QualityFinding(
                code=QualityFindingCode.EMPTY_SERIES,
                severity=QualityFindingSeverity.ERROR,
                message="Série vazia.",
            ),
            QualityFinding(
                code=QualityFindingCode.CALENDAR_DATE_GAP,
                severity=QualityFindingSeverity.INFO,
                message="Intervalo entre datas.",
            ),
        ),
        structural_validation_passed=False,
    )

    assert report.has_errors is True
    assert report.has_warnings is False
    assert report.is_structurally_valid is False


def test_quality_report_rejects_negative_observation_count() -> None:
    with pytest.raises(ValidationError):
        QualityReport(
            symbol="PETR4",
            quality=DataQuality.INVALID,
            observations_count=-1,
            structural_validation_passed=False,
        )