
"""Agente de consulta e validação de dados de mercado B3."""

from datetime import UTC, datetime, time
from typing import Any

from pydantic import ValidationError

from agente_financeiro.agents.b3.bdi import (
    BDI_TABLE_API_URL,
    BDI_TRADES_TABLE,
    B3BDIProviderMetadata,
    B3BDIProviderProtocol,
    B3BDIQuery,
)
from agente_financeiro.agents.b3.models import (
    B3MarketQuery,
    B3OHLCVBar,
    B3ProviderMetadata,
)
from agente_financeiro.agents.b3.providers import (
    B3OHLCVProvider,
    B3OHLCVProviderResult,
)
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
    EvidenceRecord,
    IngestionMethod,
    ProvenanceRecord,
)
from agente_financeiro.data.quality import OHLCVQualityEngine

B3_AGENT_ID = "b3.market"
B3_TASK_VALIDATE = "b3.market.validate"
B3_TASK_DERIVATIVES_SUMMARY = "b3.market.derivatives_summary"


class B3MarketAgent:
    """Executa consultas B3 OHLCV e resumos consolidados de derivativos."""

    def __init__(
        self,
        provider: B3OHLCVProvider,
        bdi_provider: B3BDIProviderProtocol | None = None,
    ) -> None:
        self._provider = provider
        metadata = provider.metadata

        if not isinstance(metadata, B3ProviderMetadata):
            raise TypeError(
                "O provider OHLCV deve fornecer B3ProviderMetadata."
            )

        self._metadata = metadata
        self._bdi_provider = bdi_provider
        self._bdi_metadata: B3BDIProviderMetadata | None = None

        self._quality_engine = OHLCVQualityEngine()

        if bdi_provider is not None:
            bdi_metadata = bdi_provider.metadata

            if not isinstance(bdi_metadata, B3BDIProviderMetadata):
                raise TypeError(
                    "O provider BDI deve fornecer B3BDIProviderMetadata."
                )

            self._bdi_metadata = bdi_metadata

    def execute(self, request: TaskRequest) -> TaskResult:
        """Despacha somente tarefas explicitamente suportadas."""

        if request.agent_id != B3_AGENT_ID:
            raise ValueError(
                "agent_id incompatível com B3MarketAgent."
            )

        if request.domain != Domain.B3:
            raise ValueError(
                "Domínio incompatível com B3MarketAgent."
            )

        if request.task_type == B3_TASK_VALIDATE:
            return self._execute_ohlcv(request)

        if request.task_type == B3_TASK_DERIVATIVES_SUMMARY:
            return self._execute_derivatives_summary(request)

        raise ValueError("Tipo de tarefa não suportado.")

    def _execute_ohlcv(self, request: TaskRequest) -> TaskResult:
        """Executa consulta OHLCV, preserva proveniência e avalia qualidade."""

        try:
            query = B3MarketQuery.model_validate(
                request.parameters
            )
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
            (
                raw_bars,
                evidence,
                provenance,
                received_at,
                provider_result,
            ) = self._load_ohlcv_observation(query.symbol)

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

            quality_report = self._quality_engine.evaluate(
                symbol=query.symbol,
                bars=filtered_bars,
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
                details=self._exception_diagnostics(exc),
            )

        ordered_bars = tuple(
            sorted(
                filtered_bars,
                key=lambda bar: bar.trading_date,
            )
        )

        generated_at = datetime.now(UTC)
        evidence_id = evidence.evidence_id
        provenance_id = provenance.provenance_id

        provider_details = self._serialize_provider_details(
            provider_result
        )

        quality_details = quality_report.model_dump(
            mode="json"
        )

        if not ordered_bars:
            data_reference = DataReference(
                source_id=self._metadata.source.source_id,
                data_kind=DataKind.OHLCV,
                data_as_of=None,
                collected_at=received_at,
                frequency=DataFrequency.DAILY,
                unit=self._metadata.unit,
                quality=quality_report.quality,
                evidence_ids=(evidence_id,),
                provenance_ids=(provenance_id,),
            )

            result_data: dict[str, Any] = {
                "symbol": query.symbol,
                "frequency": "daily",
                "bars": [],
                "records_returned": 0,
                "data_origin": self._metadata.source.namespace,
                "is_synthetic": self._metadata.is_synthetic,
                "quality_report": quality_details,
            }

            if provider_details is not None:
                result_data.update(provider_details)

            return TaskResult(
                task_id=request.task_id,
                agent_id=B3_AGENT_ID,
                domain=Domain.B3,
                status=TaskStatus.PARTIAL,
                generated_at=generated_at,
                result=result_data,
                sources=(data_reference,),
                evidence_ids=(evidence_id,),
                provenance_ids=(provenance_id,),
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
                            "quality": quality_report.quality.value,
                        },
                    ),
                ),
            )

        last_trading_date = ordered_bars[-1].trading_date

        data_as_of = datetime.combine(
            last_trading_date,
            time.min,
            tzinfo=UTC,
        )

        data_reference = DataReference(
            source_id=self._metadata.source.source_id,
            data_kind=DataKind.OHLCV,
            data_as_of=data_as_of,
            collected_at=received_at,
            frequency=DataFrequency.DAILY,
            unit=self._metadata.unit,
            quality=quality_report.quality,
            evidence_ids=(evidence_id,),
            provenance_ids=(provenance_id,),
        )

        warnings: tuple[ContractWarning, ...] = ()

        if quality_report.quality == DataQuality.INVALID:
            finding_codes = sorted(
                {
                    finding.code.value
                    for finding in quality_report.findings
                    if finding.severity.value == "error"
                }
            )

            warnings = (
                ContractWarning(
                    code="B3_OHLCV_QUALITY_INVALID",
                    message=(
                        "O motor de qualidade identificou erros "
                        "estruturais nos dados OHLCV."
                    ),
                    severity=WarningSeverity.ERROR,
                    details={
                        "finding_codes": finding_codes,
                        "findings_count": len(
                            quality_report.findings
                        ),
                        "structural_validation_passed": (
                            quality_report.structural_validation_passed
                        ),
                        "calendar_validation_performed": (
                            quality_report.calendar_validation_performed
                        ),
                    },
                ),
            )

        elif self._metadata.is_synthetic:
            warnings = (
                ContractWarning(
                    code="SYNTHETIC_FIXTURE",
                    message=(
                        "Dados sintéticos de teste. "
                        "Não utilizar em análises de mercado."
                    ),
                    severity=WarningSeverity.INFO,
                ),
            )

        result_data = {
            "symbol": query.symbol,
            "frequency": "daily",
            "records_returned": len(ordered_bars),
            "data_origin": self._metadata.source.namespace,
            "is_synthetic": self._metadata.is_synthetic,
            "quality_report": quality_details,
            "bars": [
                self._serialize_bar(bar)
                for bar in ordered_bars
            ],
        }

        if provider_details is not None:
            result_data.update(provider_details)

        return TaskResult(
            task_id=request.task_id,
            agent_id=B3_AGENT_ID,
            domain=Domain.B3,
            status=(
                TaskStatus.FAILED
                if quality_report.quality == DataQuality.INVALID
                else TaskStatus.SUCCESS
            ),
            generated_at=generated_at,
            data_as_of=data_as_of,
            result=result_data,
            sources=(data_reference,),
            evidence_ids=(evidence_id,),
            provenance_ids=(provenance_id,),
            warnings=warnings,
        )

    def _load_ohlcv_observation(
        self,
        symbol: str,
    ) -> tuple[
        tuple[B3OHLCVBar, ...],
        EvidenceRecord,
        ProvenanceRecord,
        datetime,
        B3OHLCVProviderResult | None,
    ]:
        """Obtém barras e preserva a proveniência do provider."""

        get_result = getattr(
            self._provider,
            "get_result",
            None,
        )

        if callable(get_result):
            provider_result = get_result(symbol)

            if not isinstance(
                provider_result,
                B3OHLCVProviderResult,
            ):
                raise TypeError(
                    "O método get_result() deve retornar "
                    "B3OHLCVProviderResult."
                )

            if (
                provider_result.evidence.source_id
                != self._metadata.source.source_id
            ):
                raise ValueError(
                    "A evidência retornada pertence a outra fonte."
                )

            if (
                provider_result.provenance.source_id
                != self._metadata.source.source_id
            ):
                raise ValueError(
                    "A proveniência retornada pertence a outra fonte."
                )

            if (
                provider_result.evidence.evidence_id
                not in provider_result.provenance.evidence_ids
            ):
                raise ValueError(
                    "A proveniência não referencia a evidência retornada."
                )

            return (
                provider_result.bars,
                provider_result.evidence,
                provider_result.provenance,
                provider_result.received_at,
                provider_result,
            )

        raw_bars = self._provider.get_bars(symbol)
        received_at = datetime.now(UTC)
        evidence = self._metadata.evidence

        provenance = self._create_ohlcv_provenance(
            received_at=received_at,
            evidence=evidence,
        )

        return (
            raw_bars,
            evidence,
            provenance,
            received_at,
            None,
        )

    def _create_ohlcv_provenance(
        self,
        received_at: datetime,
        evidence: EvidenceRecord,
    ) -> ProvenanceRecord:
        """Cria proveniência para providers sem resultado enriquecido."""

        return ProvenanceRecord(
            source_id=self._metadata.source.source_id,
            evidence_ids=(evidence.evidence_id,),
            ingestion_method=IngestionMethod.INTERNAL_PROCESS,
            received_at=received_at,
            transformation_name="b3_ohlcv_provider_validation",
            transformation_version="1.3.0",
        )

    @staticmethod
    def _serialize_provider_details(
        provider_result: B3OHLCVProviderResult | None,
    ) -> dict[str, str] | None:
        """Serializa metadados técnicos sem expor credenciais."""

        if provider_result is None:
            return None

        return {
            "source_request_uri": provider_result.request_uri,
            "source_payload_sha256": provider_result.payload_sha256,
            "source_received_at": (
                provider_result.received_at.isoformat()
            ),
            "price_basis": provider_result.price_basis,
            "provider_interval": provider_result.interval,
            "provider_used_range": provider_result.used_range,
        }

    @staticmethod
    def _exception_diagnostics(
        exception: Exception,
    ) -> dict[str, object]:
        """Extrai diagnóstico técnico sem expor dados sensíveis."""

        details: dict[str, object] = {
            "exception_type": type(exception).__name__,
        }

        status_code = getattr(
            exception,
            "status_code",
            None,
        )

        if not isinstance(status_code, int):
            response = getattr(
                exception,
                "response",
                None,
            )
            status_code = getattr(
                response,
                "status_code",
                None,
            )

        if isinstance(status_code, int):
            details["http_status_code"] = status_code

        cause = exception.__cause__

        if cause is not None:
            details["cause_type"] = type(cause).__name__

        if type(exception).__name__ == "BrapiOHLCVProviderError":
            details["provider_message"] = str(exception)

        return details

    def _execute_derivatives_summary(
        self,
        request: TaskRequest,
    ) -> TaskResult:
        """Consulta um registro consolidado diário de derivativo na BDI."""

        if (
            self._bdi_provider is None
            or self._bdi_metadata is None
        ):
            return self._rejected_result(
                request,
                code="B3_BDI_PROVIDER_UNAVAILABLE",
                message=(
                    "O provider BDI não foi configurado neste agente."
                ),
                details={
                    "task_type": B3_TASK_DERIVATIVES_SUMMARY
                },
            )

        try:
            query = B3BDIQuery.model_validate(
                request.parameters
            )
        except ValidationError as exc:
            return self._rejected_result(
                request,
                code="B3_BDI_QUERY_INVALID",
                message="Os parâmetros da consulta BDI são inválidos.",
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

        if constraints.max_data_age_seconds is not None:
            return self._rejected_result(
                request,
                code="B3_AGE_CONSTRAINT_UNSUPPORTED",
                message=(
                    "A BDI não fornece timestamp de publicação "
                    "suficiente para validar max_data_age_seconds."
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

        if (
            constraints.date_from is not None
            and query.trading_date < constraints.date_from
        ) or (
            upper_date is not None
            and query.trading_date > upper_date
        ):
            return self._rejected_result(
                request,
                code="B3_BDI_DATE_OUT_OF_RANGE",
                message=(
                    "A data de negociação solicitada está fora "
                    "das restrições temporais da tarefa."
                ),
                details={
                    "trading_date": query.trading_date.isoformat(),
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
            )

        generated_at = datetime.now(UTC)
        metadata = self._bdi_metadata
        evidence_id = metadata.evidence.evidence_id

        try:
            query_response = (
                self._bdi_provider.get_query_response(query)
            )
        except Exception as exc:
            return self._failed_result(
                request,
                code="B3_BDI_PROVIDER_FAILED",
                message="A consulta ao provider BDI falhou.",
                error_type=type(exc).__name__,
                details=self._exception_diagnostics(exc),
            )

        provenance = query_response.provenance
        trade = query_response.trade

        data_reference = DataReference(
            source_id=metadata.source.source_id,
            data_kind=DataKind.TRADE,
            data_as_of=None,
            collected_at=query_response.received_at,
            frequency=DataFrequency.DAILY,
            quality=DataQuality.UNVERIFIED,
            evidence_ids=(evidence_id,),
            provenance_ids=(provenance.provenance_id,),
        )

        if trade is None:
            return TaskResult(
                task_id=request.task_id,
                agent_id=B3_AGENT_ID,
                domain=Domain.B3,
                status=TaskStatus.PARTIAL,
                generated_at=generated_at,
                result={
                    "trading_date": query.trading_date.isoformat(),
                    "ticker": query.ticker,
                    "isin": query.isin,
                    "records_returned": 0,
                    "data_origin": metadata.source.namespace,
                    "table_name": BDI_TRADES_TABLE,
                    "source_endpoint": BDI_TABLE_API_URL,
                    "source_payload_sha256": (
                        query_response.payload_sha256
                    ),
                },
                sources=(data_reference,),
                evidence_ids=(evidence_id,),
                provenance_ids=(provenance.provenance_id,),
                warnings=(
                    ContractWarning(
                        code="B3_BDI_NO_MATCH",
                        message=(
                            "A BDI não retornou registro para a "
                            "combinação de data, ticker e ISIN "
                            "solicitada. Isso não comprova ausência "
                            "de negociação."
                        ),
                        severity=WarningSeverity.WARNING,
                        details={
                            "trading_date": (
                                query.trading_date.isoformat()
                            ),
                            "ticker": query.ticker,
                            "isin": query.isin,
                        },
                    ),
                ),
            )

        result_data = {
            "trading_date": trade.trading_date.isoformat(),
            "ticker": trade.ticker,
            "isin": trade.isin,
            "segment": trade.segment,
            "frequency": "daily",
            "records_returned": 1,
            "data_origin": metadata.source.namespace,
            "table_name": trade.table_name,
            "source_endpoint": trade.source_endpoint,
            "source_payload_sha256": (
                query_response.payload_sha256
            ),
            "opening_price": (
                str(trade.opening_price)
                if trade.opening_price is not None
                else None
            ),
            "minimum_price": (
                str(trade.minimum_price)
                if trade.minimum_price is not None
                else None
            ),
            "maximum_price": (
                str(trade.maximum_price)
                if trade.maximum_price is not None
                else None
            ),
            "trade_average_price": (
                str(trade.trade_average_price)
                if trade.trade_average_price is not None
                else None
            ),
            "last_price": (
                str(trade.last_price)
                if trade.last_price is not None
                else None
            ),
            "trade_quantity": trade.trade_quantity,
            "financial_instrument_quantity": (
                trade.financial_instrument_quantity
            ),
            "national_financial_volume": (
                str(trade.national_financial_volume)
                if trade.national_financial_volume is not None
                else None
            ),
            "raw_values": {
                "opening_price": trade.opening_price_raw,
                "minimum_price": trade.minimum_price_raw,
                "maximum_price": trade.maximum_price_raw,
                "trade_average_price": (
                    trade.trade_average_price_raw
                ),
                "last_price": trade.last_price_raw,
                "trade_quantity": trade.trade_quantity_raw,
                "financial_instrument_quantity": (
                    trade.financial_instrument_quantity_raw
                ),
                "national_financial_volume": (
                    trade.national_financial_volume_raw
                ),
            },
        }

        return TaskResult(
            task_id=request.task_id,
            agent_id=B3_AGENT_ID,
            domain=Domain.B3,
            status=TaskStatus.SUCCESS,
            generated_at=generated_at,
            result=result_data,
            sources=(data_reference,),
            evidence_ids=(evidence_id,),
            provenance_ids=(provenance.provenance_id,),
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
                    "O provider retornou símbolo diferente do solicitado."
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
            "adjusted_close": (
                str(bar.adjusted_close)
                if bar.adjusted_close is not None
                else None
            ),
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
        details: dict[str, object] | None = None,
    ) -> TaskResult:
        """Produz falha operacional com diagnóstico estruturado."""

        warning_details: dict[str, object] = {
            "error_type": error_type,
        }

        if details:
            warning_details.update(details)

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
                    details=warning_details,
                ),
            ),
        )
