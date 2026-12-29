
"""Executor de integração do agente B3 com o orquestrador."""

from pydantic import ValidationError

from agente_financeiro.agents.b3.agent import (
    B3_TASK_VALIDATE,
    B3MarketAgent,
)
from agente_financeiro.agents.b3.models import B3OHLCVBar
from agente_financeiro.core.contracts import (
    ContractWarning,
    TaskRequest,
    TaskResult,
    TaskStatus,
    WarningSeverity,
)
from agente_financeiro.core.enums import DataQuality
from agente_financeiro.data.quality.models import (
    QualityFindingSeverity,
    QualityReport,
)
from agente_financeiro.data.quality.ohlcv import (
    OHLCVQualityEngine,
)
from agente_financeiro.orchestrator.models import AgentDescriptor


class B3AgentExecutor:
    """Executa o agente B3 e aplica a avaliação final de qualidade OHLCV."""

    def __init__(
        self,
        agent: B3MarketAgent,
        quality_engine: OHLCVQualityEngine | None = None,
    ) -> None:
        self._agent = agent
        self._quality_engine = (
            quality_engine
            if quality_engine is not None
            else OHLCVQualityEngine()
        )

    def execute(
        self,
        agent: AgentDescriptor,
        request: TaskRequest,
    ) -> TaskResult:
        """Despacha a tarefa e avalia o resultado OHLCV."""

        if agent.agent_id != request.agent_id:
            raise ValueError(
                "O descritor recebido não corresponde ao destino solicitado."
            )

        if agent.agent_id != "b3.market":
            raise ValueError(
                "O executor B3 não aceita outro agente."
            )

        result = self._agent.execute(request)

        if request.task_type != B3_TASK_VALIDATE:
            return result

        return self._apply_quality_assessment(result)

    def _apply_quality_assessment(
        self,
        result: TaskResult,
    ) -> TaskResult:
        """Avalia as barras produzidas pelo agente antes da entrega final."""

        if result.status not in {
            TaskStatus.SUCCESS,
            TaskStatus.PARTIAL,
        }:
            return result

        if result.result is None:
            return result

        raw_bars = result.result.get("bars")

        if not isinstance(raw_bars, (list, tuple)):
            return self._quality_evaluation_failure(
                result,
                error_type="InvalidResultStructure",
                message=(
                    "O resultado B3 não contém uma coleção válida de barras."
                ),
            )

        # A ausência de observações é tratada pelo contrato original
        # B3_NO_DATA_MATCH. Não deve ser confundida com erro estrutural.
        if not raw_bars:
            return result

        symbol = result.result.get("symbol")

        if not isinstance(symbol, str) or not symbol.strip():
            return self._quality_evaluation_failure(
                result,
                error_type="InvalidSymbol",
                message=(
                    "O resultado B3 não contém um símbolo válido "
                    "para avaliação."
                ),
            )

        try:
            bars = tuple(
                B3OHLCVBar.model_validate(bar)
                for bar in raw_bars
            )

            report = self._quality_engine.evaluate(
                symbol=symbol,
                bars=bars,
            )

        except (ValidationError, TypeError, ValueError, KeyError) as exc:
            return self._quality_evaluation_failure(
                result,
                error_type=type(exc).__name__,
                message=(
                    "Não foi possível validar estruturalmente "
                    "as observações OHLCV."
                ),
            )

        quality_warnings = self._build_quality_warnings(report)

        if report.has_errors:
            return self._build_failed_result(
                result=result,
                report=report,
                quality_warnings=quality_warnings,
            )

        result_data = dict(result.result)
        result_data["quality_report"] = report.model_dump(mode="json")

        sources = tuple(
            source.model_copy(
                update={"quality": report.quality}
            )
            for source in result.sources
        )

        return TaskResult(
            task_id=result.task_id,
            agent_id=result.agent_id,
            domain=result.domain,
            status=result.status,
            generated_at=result.generated_at,
            data_as_of=result.data_as_of,
            result=result_data,
            sources=sources,
            evidence_ids=result.evidence_ids,
            provenance_ids=result.provenance_ids,
            warnings=result.warnings + quality_warnings,
        )

    @staticmethod
    def _build_quality_warnings(
        report: QualityReport,
    ) -> tuple[ContractWarning, ...]:
        """Converte os achados do motor em advertências contratuais."""

        severity_mapping = {
            QualityFindingSeverity.ERROR: WarningSeverity.ERROR,
            QualityFindingSeverity.WARNING: WarningSeverity.WARNING,
            QualityFindingSeverity.INFO: WarningSeverity.INFO,
        }

        return tuple(
            ContractWarning(
                code=f"B3_QUALITY_{finding.code.value}",
                message=finding.message,
                severity=severity_mapping[finding.severity],
                details=finding.model_dump(mode="json"),
            )
            for finding in report.findings
        )

    @staticmethod
    def _build_failed_result(
        *,
        result: TaskResult,
        report: QualityReport,
        quality_warnings: tuple[ContractWarning, ...],
    ) -> TaskResult:
        """Reprova uma série com erros estruturais."""

        sources = tuple(
            source.model_copy(
                update={"quality": DataQuality.INVALID}
            )
            for source in result.sources
        )

        summary_warning = ContractWarning(
            code="B3_QUALITY_VALIDATION_FAILED",
            message=(
                "A avaliação de qualidade identificou erros "
                "estruturais nas observações OHLCV."
            ),
            severity=WarningSeverity.ERROR,
            details={
                "quality": report.quality.value,
                "observations_count": report.observations_count,
                "finding_count": len(report.findings),
            },
        )

        return TaskResult(
            task_id=result.task_id,
            agent_id=result.agent_id,
            domain=result.domain,
            status=TaskStatus.FAILED,
            generated_at=result.generated_at,
            data_as_of=result.data_as_of,
            result=None,
            sources=sources,
            evidence_ids=result.evidence_ids,
            provenance_ids=result.provenance_ids,
            warnings=(
                result.warnings
                + quality_warnings
                + (summary_warning,)
            ),
        )

    @staticmethod
    def _quality_evaluation_failure(
        result: TaskResult,
        *,
        error_type: str,
        message: str,
    ) -> TaskResult:
        """Falha fechada quando não é possível avaliar o resultado."""

        sources = tuple(
            source.model_copy(
                update={"quality": DataQuality.INVALID}
            )
            for source in result.sources
        )

        warning = ContractWarning(
            code="B3_QUALITY_EVALUATION_FAILED",
            message=message,
            severity=WarningSeverity.ERROR,
            details={
                "error_type": error_type,
            },
        )

        return TaskResult(
            task_id=result.task_id,
            agent_id=result.agent_id,
            domain=result.domain,
            status=TaskStatus.FAILED,
            generated_at=result.generated_at,
            data_as_of=result.data_as_of,
            result=None,
            sources=sources,
            evidence_ids=result.evidence_ids,
            provenance_ids=result.provenance_ids,
            warnings=result.warnings + (warning,),
        )
