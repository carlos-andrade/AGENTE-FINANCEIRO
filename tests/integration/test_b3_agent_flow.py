
"""Testes de integração e robustez do fluxo do agente B3."""

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from agente_financeiro.agents.b3 import (
    B3AgentExecutor,
    B3MarketAgent,
    B3OHLCVBar,
    FixtureOHLCVProvider,
)
from agente_financeiro.agents.b3.models import B3ProviderMetadata
from agente_financeiro.core.contracts import (
    TaskConstraints,
    TaskRequest,
    TaskStatus,
)
from agente_financeiro.core.enums import Domain
from agente_financeiro.orchestrator.models import AgentDescriptor
from agente_financeiro.orchestrator.registry import AgentRegistry
from agente_financeiro.orchestrator.service import OrchestratorService


class StaticProvider:
    """Provider controlável para testes de dados adversariais."""

    def __init__(
        self,
        bars: object,
        *,
        raises: bool = False,
    ) -> None:
        self._bars = bars
        self._raises = raises
        self._metadata = FixtureOHLCVProvider().metadata

    @property
    def metadata(self) -> B3ProviderMetadata:
        return self._metadata

    def get_bars(self, symbol: str) -> tuple[B3OHLCVBar, ...]:
        if self._raises:
            raise RuntimeError("Falha simulada do provider.")

        return self._bars


def build_service(
    provider: object | None = None,
) -> OrchestratorService:
    """Monta o ambiente de execução B3 para integração."""

    selected_provider = (
        provider
        if provider is not None
        else FixtureOHLCVProvider()
    )

    agent = B3MarketAgent(selected_provider)
    executor = B3AgentExecutor(agent)

    descriptor = AgentDescriptor(
        agent_id="b3.market",
        supported_domains=frozenset({Domain.B3}),
        supported_task_types=frozenset({"b3.market.validate"}),
        enabled=True,
    )

    registry = AgentRegistry()
    registry.register(descriptor)

    return OrchestratorService(
        registry=registry,
        executor=executor,
    )


def build_request(
    symbol: str = "TEST3",
    constraints: TaskConstraints | None = None,
) -> TaskRequest:
    """Cria uma solicitação B3 padronizada para os testes."""

    return TaskRequest(
        agent_id="b3.market",
        domain=Domain.B3,
        task_type="b3.market.validate",
        parameters={"symbol": symbol},
        constraints=constraints or TaskConstraints(read_only=True),
    )


def make_bar(
    *,
    symbol: str = "TEST3",
    trading_date: date = date(2026, 1, 5),
) -> B3OHLCVBar:
    """Cria uma barra sintética válida."""

    return B3OHLCVBar(
        symbol=symbol,
        trading_date=trading_date,
        open=Decimal("100.00"),
        high=Decimal("105.00"),
        low=Decimal("99.00"),
        close=Decimal("103.00"),
        volume=Decimal("150000"),
        trades=1200,
    )


def test_b3_agent_executes_through_orchestrator() -> None:
    """Valida o caminho TaskRequest -> Orchestrator -> B3 -> TaskResult."""

    service = build_service()
    request = build_request(
        constraints=TaskConstraints(
            date_from=date(2026, 1, 5),
            date_to=date(2026, 1, 7),
            require_evidence=True,
            read_only=True,
        )
    )

    result = service.submit(request)

    assert result.status == TaskStatus.SUCCESS
    assert result.agent_id == "b3.market"
    assert result.domain == Domain.B3
    assert result.task_id == request.task_id

    assert result.result is not None
    assert result.result["symbol"] == "TEST3"
    assert result.result["records_returned"] == 3
    assert result.result["data_origin"] == (
        "agente-financeiro-test-fixture"
    )
    assert result.result["market_data"] is False

    assert len(result.sources) == 1
    assert len(result.evidence_ids) == 1
    assert len(result.provenance_ids) == 1

    assert result.sources[0].evidence_ids == result.evidence_ids
    assert result.sources[0].provenance_ids == result.provenance_ids

    assert result.warnings[0].code == "SYNTHETIC_FIXTURE"


def test_b3_agent_respects_date_constraints() -> None:
    """Confirma o filtro temporal da solicitação."""

    service = build_service()
    request = build_request(
        constraints=TaskConstraints(
            date_from=date(2026, 1, 6),
            date_to=date(2026, 1, 6),
            read_only=True,
        )
    )

    result = service.submit(request)

    assert result.status == TaskStatus.SUCCESS
    assert result.result is not None
    assert result.result["records_returned"] == 1

    bars = result.result["bars"]

    assert len(bars) == 1
    assert bars[0]["trading_date"] == "2026-01-06"


def test_reference_date_limits_observations() -> None:
    """reference_date deve funcionar como limite superior inclusivo."""

    service = build_service()
    request = build_request(
        constraints=TaskConstraints(
            reference_date=date(2026, 1, 6),
            read_only=True,
        )
    )

    result = service.submit(request)

    assert result.status == TaskStatus.SUCCESS
    assert result.result is not None
    assert result.result["records_returned"] == 2

    bars = result.result["bars"]

    assert bars[-1]["trading_date"] == "2026-01-06"


def test_conflicting_reference_date_is_rejected() -> None:
    """Impede intervalo posterior à data de referência."""

    service = build_service()
    request = build_request(
        constraints=TaskConstraints(
            date_from=date(2026, 1, 7),
            reference_date=date(2026, 1, 6),
            read_only=True,
        )
    )

    result = service.submit(request)

    assert result.status == TaskStatus.REJECTED
    assert result.result is None
    assert result.warnings[0].code == (
        "B3_DATE_CONSTRAINT_CONFLICT"
    )


def test_max_data_age_is_rejected_without_source_timestamp() -> None:
    """Não simula precisão temporal que o provider não fornece."""

    service = build_service()
    request = build_request(
        constraints=TaskConstraints(
            max_data_age_seconds=60,
            read_only=True,
        )
    )

    result = service.submit(request)

    assert result.status == TaskStatus.REJECTED
    assert result.result is None
    assert result.warnings[0].code == (
        "B3_AGE_CONSTRAINT_UNSUPPORTED"
    )


def test_b3_agent_returns_partial_when_symbol_has_no_data() -> None:
    """Ausência de registros não deve ser convertida em volume zero."""

    service = build_service()
    request = build_request(symbol="PETR4")

    result = service.submit(request)

    assert result.status == TaskStatus.PARTIAL
    assert result.result is not None
    assert result.result["records_returned"] == 0
    assert result.result["bars"] == []
    assert result.warnings[0].code == "B3_NO_DATA_MATCH"

    assert len(result.evidence_ids) == 1
    assert len(result.provenance_ids) == 1


def test_provider_exception_returns_failed_result() -> None:
    """Falha operacional não deve escapar como exceção de negócio."""

    provider = StaticProvider((), raises=True)
    service = build_service(provider)

    result = service.submit(build_request())

    assert result.status == TaskStatus.FAILED
    assert result.result is None
    assert result.warnings[0].code == (
        "B3_PROVIDER_INVALID_DATA"
    )
    assert result.warnings[0].details["error_type"] == (
        "RuntimeError"
    )


def test_provider_rejects_symbol_mismatch() -> None:
    """Não aceita observação de outro instrumento."""

    provider = StaticProvider((make_bar(symbol="PETR4"),))
    service = build_service(provider)

    result = service.submit(build_request(symbol="TEST3"))

    assert result.status == TaskStatus.FAILED
    assert result.result is None


def test_provider_rejects_duplicate_trading_dates() -> None:
    """Não aceita duas barras do mesmo instrumento na mesma data."""

    bar = make_bar()
    provider = StaticProvider((bar, bar))
    service = build_service(provider)

    result = service.submit(build_request())

    assert result.status == TaskStatus.FAILED
    assert result.result is None


def test_provider_rejects_non_tuple_response() -> None:
    """O contrato do provider exige uma tupla."""

    provider = StaticProvider([make_bar()])
    service = build_service(provider)

    result = service.submit(build_request())

    assert result.status == TaskStatus.FAILED
    assert result.result is None


def test_provider_rejects_invalid_record_type() -> None:
    """Não aceita objetos que não sejam B3OHLCVBar."""

    provider = StaticProvider(({"symbol": "TEST3"},))
    service = build_service(provider)

    result = service.submit(build_request())

    assert result.status == TaskStatus.FAILED
    assert result.result is None


def test_ohlcv_rejects_non_finite_decimal() -> None:
    """Não aceita NaN como preço."""

    with pytest.raises(ValidationError):
        B3OHLCVBar(
            symbol="TEST3",
            trading_date=date(2026, 1, 5),
            open=Decimal("NaN"),
            high=Decimal("105"),
            low=Decimal("99"),
            close=Decimal("103"),
            volume=Decimal("100"),
        )


def test_ohlcv_rejects_infinite_volume() -> None:
    """Não aceita volume infinito."""

    with pytest.raises(ValidationError):
        B3OHLCVBar(
            symbol="TEST3",
            trading_date=date(2026, 1, 5),
            open=Decimal("100"),
            high=Decimal("105"),
            low=Decimal("99"),
            close=Decimal("103"),
            volume=Decimal("Infinity"),
        )


def test_ohlcv_rejects_negative_volume() -> None:
    """Não aceita volume negativo."""

    with pytest.raises(ValidationError):
        B3OHLCVBar(
            symbol="TEST3",
            trading_date=date(2026, 1, 5),
            open=Decimal("100"),
            high=Decimal("105"),
            low=Decimal("99"),
            close=Decimal("103"),
            volume=Decimal("-1"),
        )


def test_ohlcv_rejects_negative_trade_count() -> None:
    """Não aceita quantidade negativa de negócios."""

    with pytest.raises(ValidationError):
        B3OHLCVBar(
            symbol="TEST3",
            trading_date=date(2026, 1, 5),
            open=Decimal("100"),
            high=Decimal("105"),
            low=Decimal("99"),
            close=Decimal("103"),
            volume=Decimal("100"),
            trades=-1,
        )
