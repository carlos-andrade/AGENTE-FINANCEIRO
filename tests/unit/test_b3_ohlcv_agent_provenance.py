
"""Testes de integração entre provider OHLCV e agente B3."""

import hashlib
from datetime import UTC, date, datetime
from decimal import Decimal

from agente_financeiro.agents.b3 import (
    B3MarketAgent,
    B3OHLCVBar,
    B3OHLCVProviderResult,
)
from agente_financeiro.agents.b3.models import B3ProviderMetadata
from agente_financeiro.core.contracts import (
    TaskConstraints,
    TaskRequest,
    TaskStatus,
)
from agente_financeiro.core.enums import Domain, SourceTier
from agente_financeiro.core.evidence import (
    EvidenceRecord,
    EvidenceType,
    IngestionMethod,
    ProvenanceRecord,
    SourceReference,
)

PAYLOAD_BYTES = (
    b'{"symbol":"PETR4","date":"2026-12-28",'
    b'"open":35.10,"high":36.20,"low":34.90,"close":35.80}'
)
PAYLOAD_SHA256 = hashlib.sha256(PAYLOAD_BYTES).hexdigest()

REQUEST_URI = "https://brapi.dev/api/v2/stocks/historical"


class EnrichedOHLCVProvider:
    """Provider controlado com envelope completo de proveniência."""

    def __init__(self, *, mismatched_source: bool = False) -> None:
        source = SourceReference(
            namespace="brapi",
            name="brapi API",
            publisher="brapi.dev",
            tier=SourceTier.PUBLIC_SECONDARY,
            base_uri="https://brapi.dev",
        )

        self._metadata = B3ProviderMetadata(
            source=source,
            evidence=EvidenceRecord(
                source_id=source.source_id,
                evidence_type=EvidenceType.PUBLICATION,
                title="Documentação da API brapi",
                reference_uri="https://brapi.dev/docs/acoes/historico",
            ),
            is_synthetic=False,
            unit="BRL_per_share; volume_in_shares",
        )

        self._result_source = (
            SourceReference(
                namespace="other-provider",
                name="Other provider",
                tier=SourceTier.PUBLIC_SECONDARY,
            )
            if mismatched_source
            else source
        )

        self._received_at = datetime(2026, 12, 29, 10, 0, tzinfo=UTC)

        self._evidence = EvidenceRecord(
            source_id=self._result_source.source_id,
            evidence_type=EvidenceType.API_RESPONSE,
            title="Resposta histórica PETR4",
            reference_uri=REQUEST_URI,
            content_sha256=PAYLOAD_SHA256,
        )

        self._provenance = ProvenanceRecord(
            source_id=self._result_source.source_id,
            evidence_ids=(self._evidence.evidence_id,),
            ingestion_method=IngestionMethod.API,
            received_at=self._received_at,
            request_uri=REQUEST_URI,
            payload_sha256=PAYLOAD_SHA256,
            transformation_name="brapi_historical_ohlcv_normalization",
            transformation_version="1.0.0",
        )

        self._bars = (
            B3OHLCVBar(
                symbol="PETR4",
                trading_date=date(2026, 12, 28),
                open=Decimal("35.10"),
                high=Decimal("36.20"),
                low=Decimal("34.90"),
                close=Decimal("35.80"),
                adjusted_close=Decimal("35.75"),
                volume=Decimal("12500000"),
            ),
        )

    @property
    def metadata(self) -> B3ProviderMetadata:
        return self._metadata

    def get_bars(self, symbol: str) -> tuple[B3OHLCVBar, ...]:
        return self._bars if symbol == "PETR4" else ()

    def get_result(self, symbol: str) -> B3OHLCVProviderResult:
        if symbol != "PETR4":
            raise ValueError("Símbolo não suportado no teste.")

        return B3OHLCVProviderResult(
            bars=self._bars,
            payload_bytes=PAYLOAD_BYTES,
            evidence=self._evidence,
            provenance=self._provenance,
            received_at=self._received_at,
            request_uri=REQUEST_URI,
            payload_sha256=PAYLOAD_SHA256,
            price_basis="provider_reported_ohlc_adjustment_may_apply",
            interval="1d",
            used_range="1y",
        )


def build_request() -> TaskRequest:
    return TaskRequest(
        agent_id="b3.market",
        domain=Domain.B3,
        task_type="b3.market.validate",
        parameters={"symbol": "PETR4"},
        constraints=TaskConstraints(
            require_evidence=True,
            allow_estimates=False,
            read_only=True,
        ),
    )


def test_agent_preserves_external_evidence_and_provenance() -> None:
    provider = EnrichedOHLCVProvider()
    agent = B3MarketAgent(provider=provider)

    request = build_request()
    result = agent.execute(request)

    assert result.status == TaskStatus.SUCCESS
    assert result.result is not None

    assert result.result["symbol"] == "PETR4"
    assert result.result["is_synthetic"] is False
    assert result.result["source_request_uri"] == REQUEST_URI
    assert result.result["source_payload_sha256"] == PAYLOAD_SHA256
    assert result.result["source_received_at"] == (
        provider._received_at.isoformat()
    )
    assert result.result["price_basis"] == (
        "provider_reported_ohlc_adjustment_may_apply"
    )

    assert result.result["bars"][0]["adjusted_close"] == "35.75"

    assert result.evidence_ids == (provider._evidence.evidence_id,)
    assert result.provenance_ids == (provider._provenance.provenance_id,)

    assert result.sources[0].source_id == provider.metadata.source.source_id
    assert result.sources[0].evidence_ids == result.evidence_ids
    assert result.sources[0].provenance_ids == result.provenance_ids
    assert result.sources[0].collected_at == provider._received_at

    assert provider._provenance.ingestion_method == IngestionMethod.API


def test_agent_rejects_provider_result_from_another_source() -> None:
    provider = EnrichedOHLCVProvider(mismatched_source=True)
    agent = B3MarketAgent(provider=provider)

    result = agent.execute(build_request())

    assert result.status == TaskStatus.FAILED
    assert result.result is None
    assert result.warnings[0].code == "B3_PROVIDER_INVALID_DATA"
    assert result.warnings[0].details["error_type"] == "ValueError"
