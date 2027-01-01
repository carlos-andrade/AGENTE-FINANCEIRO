"""Testes offline do adapter BDI de resumo diário."""

from datetime import UTC, date, datetime
from decimal import Decimal
from types import SimpleNamespace

import pytest

from agente_financeiro.agents.b3.bdi import (
    B3BDIConsolidatedTrade,
    B3BDIQuery,
    B3BDIQueryResponse,
    B3BDIResponseStatus,
)
from agente_financeiro.agents.b3.instruments.contracts import (
    B3InstrumentClass,
    B3InstrumentIdentity,
)
from agente_financeiro.agents.b3.market_summary.adapters.bdi import (
    BdiDailySummaryAdapter,
)
from agente_financeiro.core.enums import SourceTier
from agente_financeiro.core.evidence import (
    EvidenceRecord,
    EvidenceType,
    IngestionMethod,
    ProvenanceRecord,
    SourceReference,
)

TRADING_DATE = date(2026, 11, 25)
PAYLOAD_HASH = "a" * 64
TICKER = "WINZ26"
ISIN = "BRBMEFWIN3R6"


def make_instrument(
    instrument_class: B3InstrumentClass = B3InstrumentClass.FUTURE,
) -> B3InstrumentIdentity:
    return B3InstrumentIdentity(
        symbol=TICKER,
        instrument_class=instrument_class,
        isin=ISIN,
    )


def make_response(
    *,
    trading_date: date = TRADING_DATE,
    ticker: str = TICKER,
    isin: str = ISIN,
    status: B3BDIResponseStatus = B3BDIResponseStatus.MATCH_FOUND,
    include_optional: bool = True,
) -> B3BDIQueryResponse:
    observed_at = datetime(2026, 11, 26, 12, 0, tzinfo=UTC)
    source = SourceReference(
        namespace="b3-bdi",
        name="B3 BDI Table API — ConsolidatedTradesDerivatives",
        publisher="B3 S.A.",
        tier=SourceTier.OFFICIAL,
        base_uri="https://arquivos.b3.com.br/",
    )
    evidence = EvidenceRecord(
        source_id=source.source_id,
        evidence_type=EvidenceType.API_RESPONSE,
        title="Resposta BDI",
        reference_uri="https://arquivos.b3.com.br/bdi/table/export/csv?lang=en-us",
    )
    provenance = ProvenanceRecord(
        source_id=source.source_id,
        evidence_ids=(evidence.evidence_id,),
        ingestion_method=IngestionMethod.API,
        received_at=observed_at,
        request_uri="https://arquivos.b3.com.br/bdi/table/export/csv?lang=en-us",
        payload_sha256=PAYLOAD_HASH,
    )
    trade = None
    if status == B3BDIResponseStatus.MATCH_FOUND:
        trade = B3BDIConsolidatedTrade(
            trading_date=trading_date,
            ticker=ticker,
            isin=isin,
            opening_price=Decimal("164650"),
            minimum_price=Decimal("164510"),
            maximum_price=Decimal("168300"),
            last_price=Decimal("167725"),
            financial_instrument_quantity=22527084 if include_optional else None,
            national_financial_volume=Decimal("749878141772")
            if include_optional
            else None,
            source_payload_sha256=PAYLOAD_HASH,
        )
    return B3BDIQueryResponse(
        trade=trade,
        status=status,
        row_count=1 if status != B3BDIResponseStatus.EMPTY_RESPONSE else 0,
        payload_sha256=PAYLOAD_HASH,
        received_at=observed_at,
        provenance=provenance,
    )


class FakeProvider:
    def __init__(self, response: B3BDIQueryResponse) -> None:
        source = SourceReference(
            source_id=response.provenance.source_id,
            namespace="b3-bdi",
            name="B3 BDI Table API — ConsolidatedTradesDerivatives",
            publisher="B3 S.A.",
            tier=SourceTier.OFFICIAL,
            base_uri="https://arquivos.b3.com.br/",
        )
        evidence = EvidenceRecord(
            evidence_id=response.provenance.evidence_ids[0],
            source_id=source.source_id,
            evidence_type=EvidenceType.API_RESPONSE,
            title="Resposta BDI",
            reference_uri="https://arquivos.b3.com.br/bdi/table/export/csv?lang=en-us",
        )
        self.metadata = SimpleNamespace(source=source, evidence=evidence)
        self.response = response
        self.queries: list[B3BDIQuery] = []

    def get_query_response(self, query: B3BDIQuery) -> B3BDIQueryResponse:
        self.queries.append(query)
        return self.response


def test_maps_derivative_fields_and_preserves_lineage() -> None:
    provider = FakeProvider(make_response())
    adapter = BdiDailySummaryAdapter(provider)
    observations = adapter.get_observations(make_instrument(), TRADING_DATE)

    by_name = {item.metric_name: item for item in observations}
    expected_names = {
        "opening_price",
        "high_price",
        "low_price",
        "closing_price",
        "traded_quantity",
        "financial_volume",
    }
    assert {name.value for name in by_name} == expected_names

    expected_values = {
        "opening_price": Decimal("164650"),
        "high_price": Decimal("168300"),
        "low_price": Decimal("164510"),
        "closing_price": Decimal("167725"),
        "traded_quantity": 22527084,
        "financial_volume": Decimal("749878141772"),
    }
    for metric_name, expected_value in expected_values.items():
        observation = next(
            item for item in observations if item.metric_name.value == metric_name
        )
        assert observation.value == expected_value

    assert all(item.is_synthetic is False for item in observations)
    assert all(
        item.source.payload_sha256 == PAYLOAD_HASH for item in observations
    )
    expected_evidence_id = str(provider.response.provenance.evidence_ids[0])
    assert all(
        item.source.evidence_id == expected_evidence_id for item in observations
    )
    expected_provenance_id = str(provider.response.provenance.provenance_id)
    assert all(
        item.source.provenance_id == expected_provenance_id
        for item in observations
    )
    assert provider.queries == [
        B3BDIQuery(trading_date=TRADING_DATE, ticker=TICKER, isin=ISIN)
    ]


def test_rejects_non_derivative_instrument_class() -> None:
    adapter = BdiDailySummaryAdapter(FakeProvider(make_response()))
    with pytest.raises(ValueError, match="somente para OPTION"):
        adapter.get_observations(
            make_instrument(B3InstrumentClass.EQUITY),
            TRADING_DATE,
        )


def test_requires_isin() -> None:
    adapter = BdiDailySummaryAdapter(FakeProvider(make_response()))
    instrument = B3InstrumentIdentity(
        symbol=TICKER,
        instrument_class=B3InstrumentClass.FUTURE,
    )
    with pytest.raises(ValueError, match="exige ISIN"):
        adapter.get_observations(instrument, TRADING_DATE)


@pytest.mark.parametrize(
    ("response_date", "response_ticker", "response_isin"),
    [
        (date(2026, 11, 24), TICKER, ISIN),
        (TRADING_DATE, "WING26", ISIN),
        (TRADING_DATE, TICKER, "BRBMEFWIN3R7"),
    ],
)
def test_rejects_response_for_different_identity_or_date(
    response_date: date,
    response_ticker: str,
    response_isin: str,
) -> None:
    provider = FakeProvider(
        make_response(
            trading_date=response_date,
            ticker=response_ticker,
            isin=response_isin,
        )
    )
    adapter = BdiDailySummaryAdapter(provider)
    with pytest.raises(ValueError, match="diverge"):
        adapter.get_observations(make_instrument(), TRADING_DATE)


def test_no_match_returns_no_observations() -> None:
    provider = FakeProvider(make_response(status=B3BDIResponseStatus.NO_MATCH))
    adapter = BdiDailySummaryAdapter(provider)
    assert adapter.get_observations(make_instrument(), TRADING_DATE) == ()


def test_missing_metrics_are_not_fabricated() -> None:
    provider = FakeProvider(make_response(include_optional=False))
    adapter = BdiDailySummaryAdapter(provider)
    observations = adapter.get_observations(make_instrument(), TRADING_DATE)
    names = {item.metric_name.value for item in observations}
    assert "financial_volume" not in names
    assert "traded_quantity" not in names


def test_adapter_does_not_map_trade_quantity_to_trade_count() -> None:
    response = make_response()
    trade = response.trade.model_copy(update={"trade_quantity": 6733975})
    response = response.model_copy(update={"trade": trade})
    adapter = BdiDailySummaryAdapter(FakeProvider(response))
    observations = adapter.get_observations(make_instrument(), TRADING_DATE)
    assert all(item.metric_name.value !=
               "trade_count" for item in observations)
