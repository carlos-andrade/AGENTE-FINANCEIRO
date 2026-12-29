"""Motor determinístico de qualidade para séries OHLCV."""

from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from typing import Final

from agente_financeiro.agents.b3.models import B3OHLCVBar
from agente_financeiro.core.enums import DataQuality
from agente_financeiro.data.quality.models import (
    QualityFinding,
    QualityFindingCode,
    QualityFindingSeverity,
    QualityReport,
)


class OHLCVQualityEngine:
    """Avalia consistência estrutural e temporal observável de séries OHLCV.

    Sem um calendário oficial de negociação validado, o mecanismo não
    declara que uma série está completa. Diferenças entre datas são
    registradas como achados informativos.
    """

    _PRICE_FIELDS: Final[tuple[str, ...]] = (
        "open",
        "high",
        "low",
        "close",
    )

    def evaluate(
        self,
        *,
        symbol: str,
        bars: Sequence[B3OHLCVBar],
    ) -> QualityReport:
        """Avalia uma série e retorna um relatório imutável."""

        normalized_symbol = symbol.strip().upper()
        findings: list[QualityFinding] = []

        if not normalized_symbol:
            findings.append(
                QualityFinding(
                    code=QualityFindingCode.INVALID_SYMBOL,
                    severity=QualityFindingSeverity.ERROR,
                    message="O símbolo informado está vazio.",
                    field="symbol",
                )
            )

        if not bars:
            findings.append(
                QualityFinding(
                    code=QualityFindingCode.EMPTY_SERIES,
                    severity=QualityFindingSeverity.ERROR,
                    message="A série OHLCV não contém observações.",
                    field="bars",
                    symbol=normalized_symbol or None,
                )
            )

        self._validate_observations(
            symbol=normalized_symbol,
            bars=bars,
            findings=findings,
        )

        self._validate_dates(
            symbol=normalized_symbol,
            bars=bars,
            findings=findings,
        )

        has_errors = any(
            finding.severity == QualityFindingSeverity.ERROR
            for finding in findings
        )

        if has_errors:
            quality = DataQuality.INVALID
        else:
            # Sem calendário B3 validado, a ausência de erros estruturais
            # não autoriza classificar a série como plenamente VALID.
            quality = DataQuality.UNVERIFIED

        return QualityReport(
            symbol=normalized_symbol or "UNKNOWN",
            quality=quality,
            observations_count=len(bars),
            findings=tuple(findings),
            structural_validation_passed=not has_errors,
            calendar_validation_performed=False,
        )

    def _validate_observations(
        self,
        *,
        symbol: str,
        bars: Sequence[B3OHLCVBar],
        findings: list[QualityFinding],
    ) -> None:
        """Valida símbolo, preços, relações OHLC, volume e negócios."""

        for bar in bars:
            bar_symbol = bar.symbol.strip().upper()

            if bar_symbol != symbol:
                findings.append(
                    QualityFinding(
                        code=QualityFindingCode.SYMBOL_MISMATCH,
                        severity=QualityFindingSeverity.ERROR,
                        message=(
                            "O símbolo da observação diverge do símbolo "
                            "solicitado para avaliação."
                        ),
                        field="symbol",
                        symbol=bar_symbol,
                        trading_date=bar.trading_date.isoformat(),
                        details={
                            "expected_symbol": symbol,
                            "observed_symbol": bar_symbol,
                        },
                    )
                )

            for field_name in self._PRICE_FIELDS:
                value = getattr(bar, field_name)

                if not self._is_finite_positive(value):
                    findings.append(
                        QualityFinding(
                            code=QualityFindingCode.INVALID_OHLC_VALUE,
                            severity=QualityFindingSeverity.ERROR,
                            message=(
                                f"O campo {field_name} deve conter "
                                "um valor decimal finito e positivo."
                            ),
                            field=field_name,
                            symbol=bar_symbol,
                            trading_date=bar.trading_date.isoformat(),
                            details={"value": str(value)},
                        )
                    )

            adjusted_close = bar.adjusted_close

            if (
                adjusted_close is not None
                and not self._is_finite_positive(adjusted_close)
            ):
                findings.append(
                    QualityFinding(
                        code=QualityFindingCode.INVALID_OHLC_VALUE,
                        severity=QualityFindingSeverity.ERROR,
                        message=(
                            "O preço de fechamento ajustado deve ser "
                            "finito e positivo quando informado."
                        ),
                        field="adjusted_close",
                        symbol=bar_symbol,
                        trading_date=bar.trading_date.isoformat(),
                        details={"value": str(adjusted_close)},
                    )
                )

            if all(
                self._is_finite_positive(getattr(bar, field_name))
                for field_name in self._PRICE_FIELDS
            ):
                if (
                    bar.high < bar.low
                    or bar.low > bar.open
                    or bar.low > bar.close
                    or bar.high < bar.open
                    or bar.high < bar.close
                ):
                    findings.append(
                        QualityFinding(
                            code=QualityFindingCode.INVALID_OHLC_RELATIONSHIP,
                            severity=QualityFindingSeverity.ERROR,
                            message=(
                                "A relação entre máxima, mínima, abertura "
                                "e fechamento é inconsistente."
                            ),
                            field="ohlc",
                            symbol=bar_symbol,
                            trading_date=bar.trading_date.isoformat(),
                            details={
                                "open": str(bar.open),
                                "high": str(bar.high),
                                "low": str(bar.low),
                                "close": str(bar.close),
                            },
                        )
                    )

            if not self._is_finite_non_negative(bar.volume):
                findings.append(
                    QualityFinding(
                        code=QualityFindingCode.INVALID_VOLUME,
                        severity=QualityFindingSeverity.ERROR,
                        message=(
                            "O volume deve ser decimal finito e "
                            "não negativo."
                        ),
                        field="volume",
                        symbol=bar_symbol,
                        trading_date=bar.trading_date.isoformat(),
                        details={"value": str(bar.volume)},
                    )
                )

            if bar.trades is not None and (
                isinstance(bar.trades, bool)
                or not isinstance(bar.trades, int)
                or bar.trades < 0
            ):
                findings.append(
                    QualityFinding(
                        code=QualityFindingCode.INVALID_TRADES,
                        severity=QualityFindingSeverity.ERROR,
                        message=(
                            "A quantidade de negócios deve ser um "
                            "inteiro não negativo quando informada."
                        ),
                        field="trades",
                        symbol=bar_symbol,
                        trading_date=bar.trading_date.isoformat(),
                        details={"value": str(bar.trades)},
                    )
                )

    def _validate_dates(
        self,
        *,
        symbol: str,
        bars: Sequence[B3OHLCVBar],
        findings: list[QualityFinding],
    ) -> None:
        """Avalia duplicidade, ordenação e intervalos entre datas."""

        dates = [bar.trading_date for bar in bars]
        seen: set[date] = set()

        for trading_date in dates:
            if trading_date in seen:
                findings.append(
                    QualityFinding(
                        code=QualityFindingCode.DUPLICATE_TRADING_DATE,
                        severity=QualityFindingSeverity.ERROR,
                        message=(
                            "A série contém mais de uma observação "
                            "para a mesma data."
                        ),
                        field="trading_date",
                        symbol=symbol,
                        trading_date=trading_date.isoformat(),
                    )
                )

            seen.add(trading_date)

        if dates != sorted(dates):
            findings.append(
                QualityFinding(
                    code=QualityFindingCode.NON_CHRONOLOGICAL_SERIES,
                    severity=QualityFindingSeverity.ERROR,
                    message=(
                        "As observações não estão ordenadas "
                        "cronologicamente."
                    ),
                    field="trading_date",
                    symbol=symbol,
                )
            )

        unique_dates = sorted(set(dates))

        for previous_date, current_date in zip(
            unique_dates,
            unique_dates[1:],
            strict=False,
        ):
            calendar_days = (current_date - previous_date).days

            if calendar_days > 1:
                findings.append(
                    QualityFinding(
                        code=QualityFindingCode.CALENDAR_DATE_GAP,
                        severity=QualityFindingSeverity.INFO,
                        message=(
                            "Existe intervalo entre datas observadas. "
                            "Sem calendário de negociação validado, "
                            "isso não comprova ausência de pregões."
                        ),
                        field="trading_date",
                        symbol=symbol,
                        trading_date=current_date.isoformat(),
                        details={
                            "previous_date": previous_date.isoformat(),
                            "calendar_days_between": calendar_days,
                        },
                    )
                )

    @staticmethod
    def _is_finite_positive(value: Decimal) -> bool:
        return (
            isinstance(value, Decimal)
            and value.is_finite()
            and value > Decimal("0")
        )

    @staticmethod
    def _is_finite_non_negative(value: Decimal) -> bool:
        return (
            isinstance(value, Decimal)
            and value.is_finite()
            and value >= Decimal("0")
        )