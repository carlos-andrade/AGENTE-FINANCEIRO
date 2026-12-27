
"""Testes de integração da tarefa BDI no agente B3."""

from __future__ import annotations

from datetime import date

import httpx
import pytest

from agente_financeiro.agents.b3 import (
    B3_TASK_DERIVATIVES_SUMMARY,
    B3AgentExecutor,
    B3BDIConsolidatedTradesProvider,
    B3MarketAgent,
    FixtureOHLCVProvider,
)
from agente_financeiro.core.contracts import TaskConstraints, TaskRequest, TaskStatus
from agente_financeiro.core.enums import DataKind, DataQuality, Domain
from agente_financeiro.orchestrator.models import AgentDescriptor
from agente_financeiro.orchestrator.registry import AgentRegistry
from agente_financeiro.orchestrator.service import OrchestratorService

TRADING_DATE = date(2026, 12, 23)
TICKER = "WING27"
ISIN = "BRBMEFWIN3Z9"

CSV_WITH_TRADE = (
    "It summarizes the transactions executed in derivatives.\n"
    "\n"
    "Ticker symbol;ISIN code;Segment;Opening price;Minimum price;"
    "Maximum price;Trade average price;Last price;Oscillation;"
    "Adjusted quote;Adjusted quote tax;Previous adjusted quote tax;"
    "Reference price;Variation;Settlement value per contract (R$);"
    "Last buy order;Last sell order;Trade quantity;"
    "Financial instrument quantity;National financial volume\n"
    "WING27;BRBMEFWIN3Z9;FINANCIAL;168370;167810;169880;168765;"
    "169820;0;169820;0;0;0;0;0;0;0;4455478;13108479;442450811434\n"
).encode("utf-8-sig")

CSV_WITHOUT_TRADE = (
    "It summarizes the transactions executed in derivatives.\n"
    "\n"
    "Ticker symbol;ISIN code;Segment;Opening price;Minimum price;"
    "Maximum price;Trade average price;Last price;Oscillation;"
    "Adjusted quote;Adjusted quote tax;Previous adjusted quote tax;"
    "Reference price;Variation;Settlement value per contract (R$);"
    "Last buy order;Last sell order;Trade quantity;"
    "Financial instrument quantity;National financial volume\n"
    "No results found\n"
).encode("utf-8-sig")


def build_service(
    response_content: bytes,
) -> tuple[OrchestratorService, B3BDIConsolidatedTradesProvider]:
    """Monta o fluxo completo com transporte HTTP simulado."""

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.url.host == "arquivos.b3.com.br"
        return httpx.Response(
            200,
            content=response_content,
            headers={"content-type": "text/csv"},
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    bdi_provider = B3BDIConsolidatedTradesProvider(client=client)

    agent = B3MarketAgent(
        provider=FixtureOHLCVProvider(),
        bdi_provider=bdi_provider,
    )
    executor = B3AgentExecutor(agent)

    descriptor = AgentDescriptor(
        agent_id="b3.market",
        supported_domains=frozenset({Domain.B3}),
        supported_task_types=frozenset(
            {
                "b3.market.validate",
                B3_TASK_DERIVATIVES_SUMMARY,
            }
        ),
        enabled=True,
    )

    registry = AgentRegistry()
    registry.register(descriptor)

    service = OrchestratorService(
        registry=registry,
        executor=executor,
    )

    return service, bdi_provider


def build_request(
    *,
    trading_date: date = TRADING_DATE,
    ticker: str = TICKER,
    isin: str = ISIN,
    constraints: TaskConstraints | None = None,
) -> TaskRequest:
    """Cria uma solicitação BDI com destino explícito."""

    return TaskRequest(
        agent_id="b3.market",
        domain=Domain.B3,
        task_type=B3_TASK_DERIVATIVES_SUMMARY,
        parameters={
            "trading_date": trading_date.isoformat(),
            "ticker": ticker,
            "isin": isin,
        },
        constraints=constraints or TaskConstraints(read_only=True),
    )


def test_bdi_trade_flows_through_orchestrator() -> None:
    """Valida resposta realista, normalização e proveniência."""

    service, provider = build_service(CSV_WITH_TRADE)

    try:
        request = build_request()
        result = service.submit(request)

        assert result.status == TaskStatus.SUCCESS
        assert result.task_id == request.task_id
        assert result.agent_id == "b3.market"
        assert result.domain == Domain.B3

        assert result.result is not None
        assert result.result["ticker"] == TICKER
        assert result.result["isin"] == ISIN
        assert result.result["trading_date"] == "2026-12-23"
        assert result.result["records_returned"] == 1
        assert result.result["opening_price"] == "168370"
        assert result.result["minimum_price"] == "167810"
        assert result.result["maximum_price"] == "169880"
        assert result.result["trade_average_price"] == "168765"
        assert result.result["last_price"] == "169820"
        assert result.result["trade_quantity"] == 4_455_478
        assert result.result["financial_instrument_quantity"] == 13_108_479
        assert result.result["national_financial_volume"] == "442450811434"

        assert len(result.sources) == 1
        assert result.sources[0].data_kind == DataKind.TRADE
        assert result.sources[0].frequency.value == "daily"
        assert result.sources[0].quality == DataQuality.UNVERIFIED
        assert result.sources[0].data_as_of is None

        assert len(result.evidence_ids) == 1
        assert len(result.provenance_ids) == 1
        assert result.sources[0].evidence_ids == result.evidence_ids
        assert result.sources[0].provenance_ids == result.provenance_ids

        assert result.result["source_payload_sha256"]
        assert result.result["raw_values"]["trade_average_price"] == "168765"

    finally:
        provider.close()


def test_bdi_no_result_returns_partial_without_zero_values() -> None:
    """Ausência de linha não deve ser convertida em preço ou volume zero."""

    service, provider = build_service(CSV_WITHOUT_TRADE)

    try:
        result = service.submit(build_request())

        assert result.status == TaskStatus.PARTIAL
        assert result.result is not None
        assert result.result["records_returned"] == 0
        assert result.result["ticker"] == TICKER
        assert result.result["isin"] == ISIN
        assert "national_financial_volume" not in result.result
        assert result.warnings[0].code == "B3_BDI_NO_MATCH"
        assert len(result.evidence_ids) == 1
        assert len(result.provenance_ids) == 1
        assert len(result.sources) == 1
        assert result.sources[0].quality == DataQuality.UNVERIFIED
        assert result.sources[0].provenance_ids == result.provenance_ids
        assert len(result.result["source_payload_sha256"]) == 64

    finally:
        provider.close()


def test_bdi_max_data_age_is_rejected_without_publication_timestamp() -> None:
    """Não simula idade dos dados sem timestamp de publicação disponível."""

    service, provider = build_service(CSV_WITH_TRADE)

    try:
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

    finally:
        provider.close()


def test_bdi_query_outside_task_date_constraints_is_rejected() -> None:
    """Não consulta a fonte quando a data viola as restrições da tarefa."""

    service, provider = build_service(CSV_WITH_TRADE)

    try:
        request = build_request(
            constraints=TaskConstraints(
                date_from=date(2026, 12, 24),
                date_to=date(2026, 12, 30),
                read_only=True,
            )
        )

        result = service.submit(request)

        assert result.status == TaskStatus.REJECTED
        assert result.result is None
        assert result.warnings[0].code == "B3_BDI_DATE_OUT_OF_RANGE"

    finally:
        provider.close()


def test_bdi_task_is_rejected_when_provider_is_not_configured() -> None:
    """Não anuncia nem executa BDI sem provider configurado."""

    agent = B3MarketAgent(provider=FixtureOHLCVProvider())
    executor = B3AgentExecutor(agent)

    descriptor = AgentDescriptor(
        agent_id="b3.market",
        supported_domains=frozenset({Domain.B3}),
        supported_task_types=frozenset(
            {
                "b3.market.validate",
                B3_TASK_DERIVATIVES_SUMMARY,
            }
        ),
        enabled=True,
    )

    registry = AgentRegistry()
    registry.register(descriptor)

    service = OrchestratorService(
        registry=registry,
        executor=executor,
    )

    result = service.submit(build_request())

    assert result.status == TaskStatus.REJECTED
    assert result.result is None
    assert result.warnings[0].code == "B3_BDI_PROVIDER_UNAVAILABLE"


def test_bdi_provider_failure_returns_failed_result() -> None:
    """Falha HTTP não deve ser confundida com ausência de registros."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="Service unavailable")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    provider = B3BDIConsolidatedTradesProvider(client=client)

    agent = B3MarketAgent(
        provider=FixtureOHLCVProvider(),
        bdi_provider=provider,
    )
    executor = B3AgentExecutor(agent)

    descriptor = AgentDescriptor(
        agent_id="b3.market",
        supported_domains=frozenset({Domain.B3}),
        supported_task_types=frozenset({B3_TASK_DERIVATIVES_SUMMARY}),
        enabled=True,
    )

    registry = AgentRegistry()
    registry.register(descriptor)

    service = OrchestratorService(
        registry=registry,
        executor=executor,
    )

    try:
        result = service.submit(build_request())

        assert result.status == TaskStatus.FAILED
        assert result.result is None
        assert result.warnings[0].code == "B3_BDI_PROVIDER_FAILED"
        assert result.warnings[0].details["error_type"] == "HTTPStatusError"

    finally:
        provider.close()


def test_bdi_rejects_response_over_streaming_limit() -> None:
    """A leitura HTTP é interrompida ao ultrapassar o limite do corpo."""

    oversized_payload = (
        b"x" * (B3BDIConsolidatedTradesProvider.MAX_RESPONSE_BYTES + 1)
    )
    service, provider = build_service(oversized_payload)
    try:
        result = service.submit(build_request())
        assert result.status == TaskStatus.FAILED
        assert result.warnings[0].code == "B3_BDI_PROVIDER_FAILED"
        assert result.warnings[0].details["error_type"] == "ValueError"
    finally:
        provider.close()


def test_bdi_rejects_zip_with_excessive_uncompressed_size() -> None:
    """O parser rejeita tamanho descompactado excessivo antes da extração."""

    import io
    import zipfile

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "oversized.csv",
            b"x" * (B3BDIConsolidatedTradesProvider.MAX_UNCOMPRESSED_BYTES + 1),
        )

    with pytest.raises(ValueError, match="descompactado excede"):
        B3BDIConsolidatedTradesProvider._decode_csv(buffer.getvalue())
