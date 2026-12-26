
"""Agente de validação de dados de mercado B3."""

from datetime import UTC, datetime, time
from uuid import UUID

from pydantic import ValidationError

from agente_financeiro.agents.b3.models import (
    B3MarketQuery,
    B3OHLCVBar,
    B3ProviderMetadata,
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
)
from agente_financeiro.core.evidence import (
    IngestionMethod,
    ProvenanceRecord,
)

B3_AGENT_ID = "b3.market"
B3_TASK_VALIDATE = "b3.market.validate"


class B3MarketAgent:
    """Executa consultas e validações de dados OHLCV."""

    def __init__(self, provider: B3OHLCVProvider) -> None:
        self._provider = provider

        metadata = provider.metadata

        if not isinstance(metadata, B3ProviderMetadata):
            raise TypeError(
                "O provider deve fornecer B3ProviderMetadata."
            )

        self._metadata = metadata

    def execute(self, request: TaskRequest) -> TaskResult:
        """Executa a validação de uma consulta OHLCV."""

        if request.agent_id != B3_AGENT_ID:
            raise ValueError(
                "agent_id incompatível com B3MarketAgent."
            )

        if request.domain != Domain.B3:
            raise ValueError(
                "Domínio incompatível com B3MarketAgent."
            )

        if request.task_type != B3_TASK_VALIDATE:
            raise ValueError("Tipo de tarefa não suportado.")

        try:
            query = B3MarketQuery.model_validate(request.parameters)
        except ValidationError as exc:
            return self._rejected_result(
                request,
                code="B3_QUERY_INVALID",
                message="Os parâmetros da consulta B3 são inválidos.",
                details={
                    "validation_errors": [
                        {
                            "location": ".".join(
                                str(part) for part in error["loc"]
                            ),
                            "type": error["type"],
                        }
                        for error in exc.errors()
                    ]
                },
            )

        constraints = request.constraints

        # Barras diárias possuem uma data de negociação, mas não
        # necessariamente o instante de publicação ou atualização.
        # Não é correto simular precisão de segundos com meia-noite UTC.
        if constraints.max_data_age_seconds is not None:
            return self._rejected_result(
                request,
                code="B3_AGE_CONSTRAINT_UNSUPPORTED",
                message=(
                    "O provider atual não fornece timestamps "
                    "suficientes para validar max_data_age_seconds."
                ),
                details={
                    "constraint": "max_data_age_seconds",
                    "available_granularity": "daily_date",
                },
            )

        upper_date = constraints.date_to

        if constraints.reference_date is not None:
            if (
                upper_date is None
                or constraints.reference_date < upper_date
            ):
                upper_date = constraints.reference_date

        if (
            constraints.date_from is not None
            and upper_date is not None
            and constraints.date_from > upper_date
        ):
            return self._rejected_result(
                request,
                code="B3_DATE_CONSTRAINT_CONFLICT",
                message=(
                    "O intervalo solicitado é incompatível "
                    "com reference_date."
                ),
                details={
                    "date_from": constraints.date_from.isoformat(),
                    "effective_date_to": upper_date.isoformat(),
                },
            )

        try:
            raw_bars = self._provider.get_bars(query.symbol)

            self._validate_provider_bars(
                raw_bars,
                requested_symbol=query.symbol,
            )

            filtered_bars = tuple(
                bar
                for bar in raw_bars
                if (
                    constraints.date_from is None
                    or bar.trading_date >= constraints.date_from
                )
                and (
                    upper_date is None
                    or bar.trading_date <= upper_date
                )
            )

        except Exception as exc:
            return self._failed_result(
                request,
                code="B3_PROVIDER_INVALID_DATA",
                message=(
                    "O provider falhou ou retornou dados "
                    "incompatíveis com o contrato B3."
                ),
                error_type=type(exc).__name__,
            )

        ordered_bars = tuple(
            sorted(
                filtered_bars,
                key=lambda bar: bar.trading_date,
            )
        )

        generated_at = datetime.now(UTC)
        provenance = self._create_provenance(generated_at)

        evidence_id = self._metadata.evidence.evidence_id

        if not ordered_bars:
            return TaskResult(
                task_id=request.task_id,
                agent_id=B3_AGENT_ID,
                domain=Domain.B3,
                status=TaskStatus.PARTIAL,
                generated_at=generated_at,
                result={
                    "symbol": query.symbol,
                    "frequency": "daily",
                    "bars": [],
                    "records_returned": 0,
                    "data_origin": self._metadata.source.namespace,
                    "market_data": False,
                },
                evidence_ids=(evidence_id,),
                provenance_ids=(provenance.provenance_id,),
                warnings=(
                    ContractWarning(
                        code="B3_NO_DATA_MATCH",
                        message=(
                            "O provider não retornou observações "
                            "para o instrumento solicitado. "
                            "Isso não comprova que o instrumento "
                            "não exista."
                        ),
                        severity=WarningSeverity.WARNING,
                        details={
                            "symbol": query.symbol,
                            "date_from": (
                                constraints.date_from.isoformat()
                                if constraints.date_from
                                else None
                            ),
                            "effective_date_to": (
                                upper_date.isoformat()
                                if upper_date
                                else None
                            ),
                        },
                    ),
                ),
            )

        last_trading_date = ordered_bars[-1].trading_date

        # DataReference exige datetime. Para barras diárias, o contrato
        # representa a data de negociação à meia-noite UTC. Isso não
        # significa que a fonte publicou o dado nesse instante.
        data_as_of = datetime.combine(
            last_trading_date,
            time.min,
            tzinfo=UTC,
        )

        data_reference = DataReference(
            source_id=self._metadata.source.source_id,
            data_kind=DataKind.OHLCV,
            data_as_of=data_as_of,
            collected_at=generated_at,
            frequency=DataFrequency.DAILY,
            unit="synthetic_price_units",
            quality=DataQuality.VALID,
            evidence_ids=(evidence_id,),
            provenance_ids=(provenance.provenance_id,),
        )

        return TaskResult(
            task_id=request.task_id,
            agent_id=B3_AGENT_ID,
            domain=Domain.B3,
            status=TaskStatus.SUCCESS,
            generated_at=generated_at,
            data_as_of=data_as_of,
            result={
                "symbol": query.symbol,
                "frequency": "daily",
                "records_returned": len(ordered_bars),
                "data_origin": self._metadata.source.namespace,
                "market_data": False,
                "bars": [
                    self._serialize_bar(bar)
                    for bar in ordered_bars
                ],
            },
            sources=(data_reference,),
            evidence_ids=(evidence_id,),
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

    def _create_provenance(
        self,
        received_at: datetime,
    ) -> ProvenanceRecord:
        """Cria proveniência vinculada à fonte e à evidência."""

        return ProvenanceRecord(
            source_id=self._metadata.source.source_id,
            evidence_ids=(self._metadata.evidence.evidence_id,),
            ingestion_method=IngestionMethod.INTERNAL_PROCESS,
            received_at=received_at,
            transformation_name="b3_ohlcv_provider_validation",
            transformation_version="1.1.0",
        )

    @staticmethod
    def _validate_provider_bars(
        bars: object,
        requested_symbol: str,
    ) -> None:
        """Valida estrutura, identidade e unicidade das observações."""

        if not isinstance(bars, tuple):
            raise TypeError(
                "O provider deve retornar uma tupla de B3OHLCVBar."
            )

        seen_dates: set[object] = set()

        for bar in bars:
            if not isinstance(bar, B3OHLCVBar):
                raise TypeError(
                    "O provider retornou um registro "
                    "que não é B3OHLCVBar."
                )

            if bar.symbol != requested_symbol:
                raise ValueError(
                    "O provider retornou símbolo diferente "
                    "do solicitado."
                )

            if bar.trading_date in seen_dates:
                raise ValueError(
                    "O provider retornou datas de negociação duplicadas."
                )

            seen_dates.add(bar.trading_date)

    @staticmethod
    def _serialize_bar(
        bar: B3OHLCVBar,
    ) -> dict[str, str | int | None]:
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

    @staticmethod
    def _failed_result(
        request: TaskRequest,
        code: str,
        message: str,
        error_type: str,
    ) -> TaskResult:
        """Produz falha operacional sem expor detalhes internos."""

        return TaskResult(
            task_id=request.task_id,
            agent_id=B3_AGENT_ID,
            domain=Domain.B3,
            status=TaskStatus.FAILED,
            result=None,
            warnings=(
                ContractWarning(
                    code=code,
                    message=message,
                    severity=WarningSeverity.ERROR,
                    details={"error_type": error_type},
                ),
            ),
        )
