"""Testes offline do provider B3 BDI Table API."""

from datetime import date
from decimal import Decimal

import httpx
import pytest

from agente_financeiro.agents.b3.bdi import (
    B3BDIConsolidatedTradesProvider,
    B3BDIQuery,
)

CSV = (
    "Ticker symbol;ISIN code;Segment;Opening price;Minimum price;Maximum price;"
    "Trade average price;Last price;Adjusted quote;Trade quantity;"
    "Financial instrument quantity;National financial volume\n"
    "WINZ26;BRBMEFWIN3R6;FINANCIAL;164650;164510;168300;166439;167725;"
    "167885;6,733,975;22,527,084;749878141772\n"
    "PETR4;BRPETRACNPR6;CASH;3000;2900;3100;3050;3075;3075;100;200;610000\n"
).encode()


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
        "WINZ26;BRBMEFWIN3R6;FINANCIAL;164650;164510;168300;166439;"
        "167725;167885;6,733,975;22,527,084;749878141772\n"
    ).encode()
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
