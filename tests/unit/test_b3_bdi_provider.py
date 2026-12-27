"""Testes offline do provider B3 BDI Table API."""

import hashlib
from datetime import UTC, date, datetime
from decimal import Decimal

import httpx
import pytest

from agente_financeiro.agents.b3.bdi import (
    B3BDIConsolidatedTradesProvider,
    B3BDIQuery,
    B3BDIQueryResponse,
)

CSV = (
    b"Ticker symbol;ISIN code;Segment;Opening price;Minimum price;Maximum price;"
    b"Trade average price;Last price;Adjusted quote;Trade quantity;"
    b"Financial instrument quantity;National financial volume\n"
    b"WINZ26;BRBMEFWIN3R6;FINANCIAL;164650;164510;168300;166439;167725;"
    b"167885;6,733,975;22,527,084;749878141772\n"
    b"PETR4;BRPETRACNPR6;CASH;3000;2900;3100;3050;3075;3075;100;200;610000\n"
)


def make_provider(payload: bytes = CSV) -> B3BDIConsolidatedTradesProvider:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.url.host == "arquivos.b3.com.br"
        assert request.read()
        return httpx.Response(200, content=payload, headers={"content-type": "text/csv"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    return B3BDIConsolidatedTradesProvider(client=client)


def test_provider_returns_exact_ticker_isin_match() -> None:
    provider = make_provider()
    record = provider.get_consolidated_trade(
        B3BDIQuery(
            trading_date=date(2026, 11, 25),
            ticker="WINZ26",
            isin="BRBMEFWIN3R6",
        )
    )
    assert record is not None
    assert record.ticker == "WINZ26"
    assert record.isin == "BRBMEFWIN3R6"
    assert record.trading_date == date(2026, 11, 25)
    assert record.trade_quantity == 6_733_975
    assert record.financial_instrument_quantity == 22_527_084
    assert record.national_financial_volume == Decimal("749878141772")
    assert record.last_price == Decimal("167725")
    assert len(record.source_payload_sha256) == 64


def test_provider_does_not_match_ticker_without_exact_isin() -> None:
    provider = make_provider()
    result = provider.get_consolidated_trade(
        B3BDIQuery(
            trading_date=date(2026, 11, 25),
            ticker="WINZ26",
            isin="BRBMEFWIN3R7",
        )
    )
    assert result is None


def test_provider_rejects_html_response() -> None:
    provider = make_provider(b"<html>not csv</html>")
    with pytest.raises(ValueError, match="HTML"):
        provider.get_consolidated_trade(
            B3BDIQuery(
                trading_date=date(2026, 11, 25),
                ticker="WINZ26",
                isin="BRBMEFWIN3R6",
            )
        )


def test_provider_rejects_wrong_csv_schema() -> None:
    provider = make_provider(b"symbol;price\nWINZ26;100\n")
    with pytest.raises(ValueError, match="Schema CSV"):
        provider.get_consolidated_trade(
            B3BDIQuery(
                trading_date=date(2026, 11, 25),
                ticker="WINZ26",
                isin="BRBMEFWIN3R6",
            )
        )


def test_provider_rejects_duplicate_exact_matches() -> None:
    duplicate = CSV + (
        b"WINZ26;BRBMEFWIN3R6;FINANCIAL;164650;164510;168300;166439;"
        b"167725;167885;6,733,975;22,527,084;749878141772\n"
    )
    provider = make_provider(duplicate)
    with pytest.raises(ValueError, match="mais de uma linha"):
        provider.get_consolidated_trade(
            B3BDIQuery(
                trading_date=date(2026, 11, 25),
                ticker="WINZ26",
                isin="BRBMEFWIN3R6",
            )
        )


def test_provider_rejects_invalid_numeric_value() -> None:
    invalid = CSV.replace(b"164650", b"not-a-number", 1)
    provider = make_provider(invalid)
    with pytest.raises(ValueError, match="Campo numérico"):
        provider.get_consolidated_trade(
            B3BDIQuery(
                trading_date=date(2026, 11, 25),
                ticker="WINZ26",
                isin="BRBMEFWIN3R6",
            )
        )


def test_provider_metadata_links_source_and_evidence() -> None:
    provider = make_provider()
    assert provider.metadata.source.source_id == provider.metadata.evidence.source_id
    assert provider.metadata.source.tier.value == "official"


def _query() -> B3BDIQuery:
    return B3BDIQuery(
        trading_date=date(2026, 11, 25),
        ticker="WINZ26",
        isin="BRBMEFWIN3R6",
    )


def _provider_with_response(
    *,
    content: bytes = CSV,
    headers: dict[str, str] | None = None,
) -> B3BDIConsolidatedTradesProvider:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=content,
            headers=headers or {"content-type": "text/csv"},
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    return B3BDIConsolidatedTradesProvider(client=client)


def test_provider_query_response_records_no_match_provenance() -> None:
    no_match_payload = CSV.replace(b"WINZ26", b"ABCD26")
    provider = _provider_with_response(content=no_match_payload)
    try:
        response = provider.get_query_response(_query())
        assert response.trade is None
        assert response.payload_sha256 == hashlib.sha256(no_match_payload).hexdigest()
        assert response.provenance.payload_sha256 == response.payload_sha256
        assert response.provenance.received_at == response.received_at
        assert response.provenance.evidence_ids == (provider.metadata.evidence.evidence_id,)
    finally:
        provider.close()


def test_query_response_rejects_inconsistent_provenance_hash() -> None:
    provider = _provider_with_response()
    try:
        response = provider.get_query_response(_query())
        payload = response.model_dump()
        payload["provenance"]["payload_sha256"] = "0" * 64
        with pytest.raises(ValueError, match="hash da proveniência"):
            B3BDIQueryResponse.model_validate(payload)
    finally:
        provider.close()


def test_query_response_rejects_inconsistent_provenance_timestamp() -> None:
    provider = _provider_with_response()
    try:
        response = provider.get_query_response(_query())
        payload = response.model_dump()
        payload["provenance"]["received_at"] = datetime(2026, 1, 1, tzinfo=UTC)
        with pytest.raises(ValueError, match="timestamp da proveniência"):
            B3BDIQueryResponse.model_validate(payload)
    finally:
        provider.close()


def test_query_response_rejects_trade_with_different_payload_hash() -> None:
    provider = _provider_with_response()
    try:
        response = provider.get_query_response(_query())
        payload = response.model_dump()
        payload["trade"]["source_payload_sha256"] = "0" * 64
        with pytest.raises(ValueError, match="hash do registro"):
            B3BDIQueryResponse.model_validate(payload)
    finally:
        provider.close()


def test_provider_rejects_invalid_content_length() -> None:
    provider = _provider_with_response(headers={"content-length": "not-a-number"})
    try:
        with pytest.raises(ValueError, match="Content-Length inválido"):
            provider.get_query_response(_query())
    finally:
        provider.close()


def test_provider_rejects_content_length_over_limit() -> None:
    provider = _provider_with_response(
        headers={"content-length": str(B3BDIConsolidatedTradesProvider.MAX_RESPONSE_BYTES + 1)}
    )
    try:
        with pytest.raises(ValueError, match="limite de tamanho"):
            provider.get_query_response(_query())
    finally:
        provider.close()


def test_provider_rejects_zip_with_more_than_ten_members() -> None:
    import io
    import zipfile

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("trades.csv", CSV)
        for index in range(10):
            archive.writestr(f"metadata-{index}.txt", b"metadata")

    with pytest.raises(ValueError, match="membros em excesso"):
        B3BDIConsolidatedTradesProvider._decode_csv(buffer.getvalue())


def test_provider_rejects_zip_with_excessive_expansion_ratio() -> None:
    import io
    import zipfile

    repetitive_csv = CSV + b"\n" + (b"0" * (1024 * 1024))
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("trades.csv", repetitive_csv)

    with pytest.raises(ValueError, match="razao de expansão|razão de expansão"):
        B3BDIConsolidatedTradesProvider._decode_csv(buffer.getvalue())
