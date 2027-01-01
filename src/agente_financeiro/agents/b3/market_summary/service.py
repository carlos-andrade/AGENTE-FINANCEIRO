"""Serviço de integração multifonte para o resumo diário B3."""

from datetime import date
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from agente_financeiro.agents.b3.instruments.contracts import (
    B3InstrumentIdentity,
    B3InstrumentTerms,
)
from agente_financeiro.agents.b3.market_summary.calculator import (
    build_daily_market_summary,
)
from agente_financeiro.agents.b3.market_summary.models import (
    B3DailyMarketSummary,
    B3MetricSource,
)
from agente_financeiro.agents.b3.market_summary.providers import (
    B3DailyMetricName,
    B3DailySummaryProvider,
    B3MetricObservation,
)
from agente_financeiro.agents.b3.market_summary.reconciliation import (
    B3MetricReconciliation,
    reconcile_metric_observations,
)
from agente_financeiro.agents.b3.market_summary.validator import (
    missing_market_metrics,
    validate_metric_source_coverage,
)


class B3ProviderFailure(BaseModel):
    """Falha de provider sem expor mensagens potencialmente sensíveis."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    provider_name: str = Field(min_length=1, max_length=160)
    error_type: str = Field(min_length=1, max_length=160)


class B3DailySummaryStatus(StrEnum):
    COMPLETE = "complete"
    PARTIAL = "partial"
    CONFLICTED = "conflicted"
    UNAVAILABLE = "unavailable"
    INVALID = "invalid"


class B3DailyMarketSummaryResult(BaseModel):
    """Resultado operacional, incluindo resumo, reconciliação e falhas."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    instrument: B3InstrumentIdentity
    trading_date: date
    status: B3DailySummaryStatus
    summary: B3DailyMarketSummary | None = None
    reconciliation: B3MetricReconciliation
    provider_failures: tuple[B3ProviderFailure, ...] = ()
    missing_summary_metrics: tuple[str, ...] = ()
    missing_source_coverage: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()


class B3DailyMarketSummaryService:
    """Coordena providers, reconcilia observações e calcula o resumo diário."""

    def __init__(
        self,
        providers: tuple[B3DailySummaryProvider, ...],
        *,
        expected_metrics: tuple[B3DailyMetricName, ...] = tuple(B3DailyMetricName),
    ) -> None:
        if not isinstance(providers, tuple):
            raise TypeError("providers deve ser uma tupla.")
        if any(not callable(getattr(provider, "get_observations", None)) for provider in providers):
            raise TypeError("Todos os providers devem implementar get_observations().")
        if any(not isinstance(provider.provider_name, str) or not provider.provider_name.strip()
               for provider in providers):
            raise ValueError("Todo provider deve possuir provider_name não vazio.")
        names = tuple(provider.provider_name.strip() for provider in providers)
        if len(names) != len(set(names)):
            raise ValueError("provider_name deve ser único em cada serviço.")
        if not isinstance(expected_metrics, tuple):
            raise TypeError("expected_metrics deve ser uma tupla.")
        if any(not isinstance(metric, B3DailyMetricName) for metric in expected_metrics):
            raise TypeError("expected_metrics contém métrica inválida.")
        if len(expected_metrics) != len(set(expected_metrics)):
            raise ValueError("expected_metrics não pode conter duplicatas.")

        self._providers = providers
        self._expected_metrics = expected_metrics

    def build(
        self,
        *,
        instrument: B3InstrumentIdentity,
        trading_date: date,
        terms: B3InstrumentTerms | None = None,
    ) -> B3DailyMarketSummaryResult:
        """Coleta, valida escopo, reconcilia e calcula um resumo auditável."""

        if not isinstance(instrument, B3InstrumentIdentity):
            raise TypeError("instrument deve ser B3InstrumentIdentity.")
        if not isinstance(trading_date, date):
            raise TypeError("trading_date deve ser date.")
        if terms is not None and not isinstance(terms, B3InstrumentTerms):
            raise TypeError("terms deve ser B3InstrumentTerms ou None.")

        observations: list[B3MetricObservation] = []
        failures: list[B3ProviderFailure] = []
        warnings: list[str] = []

        for provider in self._providers:
            provider_name = provider.provider_name.strip()
            try:
                batch = provider.get_observations(instrument, trading_date)
                if not isinstance(batch, tuple):
                    raise TypeError("Provider retornou coleção diferente de tupla.")
                for observation in batch:
                    if not isinstance(observation, B3MetricObservation):
                        raise TypeError("Provider retornou observação de tipo inválido.")
                    if (
                        observation.instrument != instrument
                        or observation.trading_date != trading_date
                    ):
                        raise ValueError(
                            "Provider retornou observação fora do instrumento ou pregão solicitado."
                        )
                observations.extend(batch)
            except Exception as exc:
                failures.append(
                    B3ProviderFailure(
                        provider_name=provider_name,
                        error_type=type(exc).__name__,
                    )
                )
                warnings.append(
                    f"Falha de coleta no provider '{provider_name}' "
                    f"({type(exc).__name__}); mensagem omitida."
                )

        reconciliation = reconcile_metric_observations(
            tuple(observations),
            expected_metrics=self._expected_metrics,
        )

        if reconciliation.conflicts:
            return B3DailyMarketSummaryResult(
                instrument=instrument,
                trading_date=trading_date,
                status=B3DailySummaryStatus.CONFLICTED,
                reconciliation=reconciliation,
                provider_failures=tuple(failures),
                warnings=tuple(warnings),
            )

        consolidated = {
            item.metric_name: item
            for item in reconciliation.consolidated
        }
        synthetic_values = {item.sources[0].is_synthetic for item in consolidated.values()}

        if len(synthetic_values) > 1:
            warnings.append(
                "Métricas consolidadas misturam dados sintéticos e não sintéticos; "
                "resumo único bloqueado."
            )
            return B3DailyMarketSummaryResult(
                instrument=instrument,
                trading_date=trading_date,
                status=B3DailySummaryStatus.INVALID,
                reconciliation=reconciliation,
                provider_failures=tuple(failures),
                warnings=tuple(warnings),
            )

        if not consolidated:
            return B3DailyMarketSummaryResult(
                instrument=instrument,
                trading_date=trading_date,
                status=B3DailySummaryStatus.UNAVAILABLE,
                reconciliation=reconciliation,
                provider_failures=tuple(failures),
                warnings=tuple(warnings),
            )

        def metric_value(name: B3DailyMetricName) -> object:
            item = consolidated.get(name)
            return item.value if item is not None else None

        sources: tuple[B3MetricSource, ...] = tuple(
            source
            for item in reconciliation.consolidated
            for source in (observation.source for observation in item.sources)
        )
        is_synthetic = next(iter(synthetic_values))

        summary = build_daily_market_summary(
            instrument=instrument,
            trading_date=trading_date,
            opening_price=metric_value(B3DailyMetricName.OPENING_PRICE),
            high_price=metric_value(B3DailyMetricName.HIGH_PRICE),
            low_price=metric_value(B3DailyMetricName.LOW_PRICE),
            closing_price=metric_value(B3DailyMetricName.CLOSING_PRICE),
            previous_close=metric_value(B3DailyMetricName.PREVIOUS_CLOSE),
            financial_volume=metric_value(B3DailyMetricName.FINANCIAL_VOLUME),
            traded_quantity=metric_value(B3DailyMetricName.TRADED_QUANTITY),
            trade_count=metric_value(B3DailyMetricName.TRADE_COUNT),
            terms=terms,
            metric_sources=sources,
            is_synthetic=is_synthetic,
        )

        missing = missing_market_metrics(summary)
        missing_coverage = validate_metric_source_coverage(summary)
        if missing_coverage:
            warnings.append("Existem métricas preenchidas sem cobertura de fonte.")
        if failures:
            warnings.append("Um ou mais providers falharam; resultado parcial.")

        status = (
            B3DailySummaryStatus.COMPLETE
            if not missing and not failures and not missing_coverage
            else B3DailySummaryStatus.PARTIAL
        )

        return B3DailyMarketSummaryResult(
            instrument=instrument,
            trading_date=trading_date,
            status=status,
            summary=summary,
            reconciliation=reconciliation,
            provider_failures=tuple(failures),
            missing_summary_metrics=missing,
            missing_source_coverage=missing_coverage,
            warnings=tuple(warnings),
        )
