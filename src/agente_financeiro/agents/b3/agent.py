"""Agente de validação de dados de mercado B3."""

from datetime import UTC, datetime, time

from pydantic import ValidationError

from agente_financeiro.agents.b3.models import (
    B3MarketQuery,
    B3OHLCVBar,
)
from agente_financeiro.agents.b3.providers import B3OHLCVProvider
from agente_financeiro.core.contracts import (
    ContractWarning,
    DataReference,
    TaskRequest,
    TaskResult,
    TaskStatus,
    WarningSeverity,
)
from agente_financeiro.core.enums import (
    DataFrequency,
    DataKind,
    DataQuality,
    Domain,
    SourceTier,
)
from agente_financeiro.core.evidence import (
    EvidenceRecord,
    EvidenceType,
    IngestionMethod,
    ProvenanceRecord,
    SourceReference,
)

B3_AGENT_ID = "b3.market"
B3_TASK_VALIDATE = "b3.market.validate"


class B3MarketAgent:
    """Executa consultas e validações de dados OHLCV."""

    def __init__(self, provider: B3OHLCVProvider) -> None:
        self._provider = provider

        self._source = SourceReference(
            namespace="agente-financeiro-test-fixture",
            name="Fixture interna sintética OHLCV",
            publisher="AGENTE FINANCEIRO",
            tier=SourceTier.INTERNAL,
            description=(
                "Fonte exclusivamente destinada a testes "
                "determinísticos do agente B3."
            ),
        )

        self._evidence = EvidenceRecord(
            source_id=self._source.source_id,
            evidence_type=EvidenceType.INTERNAL_RECORD,
            title="Fixture sintética OHLCV versão 1.0.0",
            description=(
                "Registros artificiais. Não representam "
                "observações reais de mercado."
            ),
        )

    def execute(self, request: TaskRequest) -> TaskResult:
        """Executa a validação de uma consulta OHLCV."""

        if request.agent_id != B3_AGENT_ID:
            raise ValueError("agent_id incompatível com B3MarketAgent.")

        if request.domain != Domain.B3:
            raise ValueError("Domínio incompatível com B3MarketAgent.")

        if request.task_type != B3_TASK_VALIDATE:
            raise ValueError("Tipo de tarefa não suportado.")

        try:
            query = B3MarketQuery.model_validate(request.parameters)
        except ValidationError as exc:
            return self._rejected_result(
                request,
                code="B3_QUERY_INVALID",
                message="Os parâmetros da consulta B3 são inválidos.",
                details={"validation_errors": exc.errors()},
            )

        try:
            bars = self._provider.get_bars(query.symbol)

            filtered_bars = tuple(
                bar
                for bar in bars
                if self._within_constraints(bar, request)
            )

        except Exception as exc:
            return TaskResult(
                task_id=request.task_id,
                agent_id=B3_AGENT_ID,
                domain=Domain.B3,
                status=TaskStatus.FAILED,
                result=None,
                warnings=(
                    ContractWarning(
                        code="B3_PROVIDER_FAILURE",
                        message="Falha durante a leitura do provider B3.",
                        details={"error_type": type(exc).__name__},
                    ),
                ),
            )

        ordered_bars = tuple(
            sorted(
                filtered_bars,
                key=lambda bar: bar.trading_date,
            )
        )

        if not ordered_bars:
            return TaskResult(
                task_id=request.task_id,
                agent_id=B3_AGENT_ID,
                domain=Domain.B3,
                status=TaskStatus.PARTIAL,
                result={
                    "symbol": query.symbol,
                    "frequency": "daily",
                    "bars": [],
                    "records_returned": 0,
                    "data_origin": "synthetic_internal_fixture",
                },
                warnings=(
                    ContractWarning(
                        code="B3_NO_DATA_MATCH",
                        message=(
                            "Nenhum registro foi encontrado "
                            "para a consulta solicitada."
                        ),
                        severity=WarningSeverity.WARNING,
                    ),
                ),
            )

        generated_at = datetime.now(UTC)

        provenance = ProvenanceRecord(
            source_id=self._source.source_id,
            evidence_ids=(self._evidence.evidence_id,),
            ingestion_method=IngestionMethod.INTERNAL_PROCESS,
            received_at=generated_at,
            source_effective_at=datetime.combine(
                ordered_bars[-1].trading_date,
                time.min,
                tzinfo=UTC,
            ),
            transformation_name="fixture_ohlcv_provider",
            transformation_version="1.0.0",
        )

        data_reference = DataReference(
            source_id=self._source.source_id,
            data_kind=DataKind.OHLCV,
            data_as_of=datetime.combine(
                ordered_bars[-1].trading_date,
                time.min,
                tzinfo=UTC,
            ),
            collected_at=generated_at,
            frequency=DataFrequency.DAILY,
            unit="synthetic_price_units",
            quality=DataQuality.VALID,
            evidence_ids=(self._evidence.evidence_id,),
            provenance_ids=(provenance.provenance_id,),
        )

        return TaskResult(
            task_id=request.task_id,
            agent_id=B3_AGENT_ID,
            domain=Domain.B3,
            status=TaskStatus.SUCCESS,
            generated_at=generated_at,
            data_as_of=data_reference.data_as_of,
            result={
                "symbol": query.symbol,
                "frequency": "daily",
                "records_returned": len(ordered_bars),
                "data_origin": "synthetic_internal_fixture",
                "market_data": False,
                "bars": [
                    self._serialize_bar(bar)
                    for bar in ordered_bars
                ],
            },
            sources=(data_reference,),
            evidence_ids=(self._evidence.evidence_id,),
            provenance_ids=(provenance.provenance_id,),
            warnings=(
                ContractWarning(
                    code="SYNTHETIC_FIXTURE",
                    message=(
                        "Dados sintéticos de teste. "
                        "Não utilizar em análises de mercado."
                    ),
                    severity=WarningSeverity.INFO,
                ),
            ),
        )

    @staticmethod
    def _within_constraints(
        bar: B3OHLCVBar,
        request: TaskRequest,
    ) -> bool:
        """Aplica o intervalo temporal da solicitação."""

        constraints = request.constraints

        if (
            constraints.date_from is not None
            and bar.trading_date < constraints.date_from
        ):
            return False

        if (
            constraints.date_to is not None
            and bar.trading_date > constraints.date_to
        ):
            return False

        return True

    @staticmethod
    def _serialize_bar(bar: B3OHLCVBar) -> dict[str, object]:
        """Serializa valores sem perder precisão decimal."""

        return {
            "symbol": bar.symbol,
            "trading_date": bar.trading_date.isoformat(),
            "open": str(bar.open),
            "high": str(bar.high),
            "low": str(bar.low),
            "close": str(bar.close),
            "volume": str(bar.volume),
            "trades": bar.trades,
        }

    @staticmethod
    def _rejected_result(
        request: TaskRequest,
        code: str,
        message: str,
        details: dict[str, object],
    ) -> TaskResult:
        """Produz rejeição estruturada de uma consulta."""

        return TaskResult(
            task_id=request.task_id,
            agent_id=B3_AGENT_ID,
            domain=Domain.B3,
            status=TaskStatus.REJECTED,
            result=None,
            warnings=(
                ContractWarning(
                    code=code,
                    message=message,
                    severity=WarningSeverity.ERROR,
                    details=details,
                ),
            ),
        )
