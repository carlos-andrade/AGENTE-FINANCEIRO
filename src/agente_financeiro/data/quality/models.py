"""Contratos imutáveis para achados e relatórios de qualidade."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from agente_financeiro.core.enums import DataQuality


class QualityFindingSeverity(StrEnum):
    """Severidade de um achado de qualidade."""

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class QualityFindingCode(StrEnum):
    """Códigos estáveis para classificação de achados."""

    EMPTY_SERIES = "EMPTY_SERIES"
    INVALID_SYMBOL = "INVALID_SYMBOL"
    SYMBOL_MISMATCH = "SYMBOL_MISMATCH"
    INVALID_OHLC_VALUE = "INVALID_OHLC_VALUE"
    INVALID_OHLC_RELATIONSHIP = "INVALID_OHLC_RELATIONSHIP"
    INVALID_VOLUME = "INVALID_VOLUME"
    INVALID_TRADES = "INVALID_TRADES"
    DUPLICATE_TRADING_DATE = "DUPLICATE_TRADING_DATE"
    NON_CHRONOLOGICAL_SERIES = "NON_CHRONOLOGICAL_SERIES"
    CALENDAR_DATE_GAP = "CALENDAR_DATE_GAP"


class QualityFinding(BaseModel):
    """Achado individual produzido por um mecanismo de qualidade."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        str_strip_whitespace=True,
    )

    code: QualityFindingCode
    severity: QualityFindingSeverity
    message: str = Field(min_length=1)
    field: str | None = None
    symbol: str | None = None
    trading_date: str | None = None
    details: dict[str, str | int | float | bool | None] = Field(
        default_factory=dict
    )


class QualityReport(BaseModel):
    """Resultado consolidado da avaliação de uma série OHLCV."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        str_strip_whitespace=True,
    )

    symbol: str = Field(min_length=1)
    quality: DataQuality
    observations_count: int = Field(ge=0)
    findings: tuple[QualityFinding, ...] = ()
    structural_validation_passed: bool
    calendar_validation_performed: bool = False

    @property
    def has_errors(self) -> bool:
        """Indica se existe ao menos um achado impeditivo."""

        return any(
            finding.severity == QualityFindingSeverity.ERROR
            for finding in self.findings
        )

    @property
    def has_warnings(self) -> bool:
        """Indica se existe ao menos um alerta."""

        return any(
            finding.severity == QualityFindingSeverity.WARNING
            for finding in self.findings
        )

    @property
    def is_structurally_valid(self) -> bool:
        """Indica se a estrutura passou nas validações implementadas."""

        return self.structural_validation_passed and not self.has_errors