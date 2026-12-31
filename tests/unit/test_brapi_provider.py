"""Testes unitários do provider histórico brapi."""

import hashlib
import json
from dataclasses import replace
from datetime import date
from decimal import Decimal
from typing import Callable

import brapi
import httpx
import pytest

from agente_financeiro.agents.b3.brapi import (
    BrapiOHLCVProvider,
    BrapiOHLCVProviderError,
)
from agente_financeiro.core.evidence import (
    EvidenceType,
    IngestionMethod,
)


def historical_payload(
    *,
    used_range: str = "1y",
) -> dict:
    return {
        "requestedAt": "2026-12-28T12:00:00.000Z",
        "results": [
            {
                "requestedSymbol": "PETR4",
                "symbol": "PETR4",
                "changed": False,
                "data": {
                    "usedInterval": "1d",
                    "usedRange": used_range,
                    "historicalDataPrice": [
                        {
                            "date": 1798416000,
                            "open": 35.10,
                            "high": 36.20,
                            "low": 34.90,
                            "close": 35.80,
                            "volume": 12500000,
                            "adjustedClose": 35.75,
                            "rawOpen": 35.10,
                            "rawHigh": 36.20,
                            "rawLow": 34.90,
                            "rawClose": 35.80,
                        }
                    ],
                },
            }
        ],
        "took": 100,
    }


def build_provider(
    handler: Callable[[httpx.Request], httpx.Response],
    *,
    include_raw: bool = False,
    history_range: str = "1y",
) -> BrapiOHLCVProvider:
    transport = httpx.MockTransport(handler)
    http_client = httpx.Client(transport=transport)

    sdk_client = brapi.Brapi(
        api_key="TEST_TOKEN",
        base_url="https://brapi.dev",
        max_retries=0,
        http_client=http_client,
    )

    return BrapiOHLCVProvider(
        client=sdk_client,
        include_raw=include_raw,
        range=history_range,
    )


def test_provider_returns_daily_bars_and_provenance() -> None:
    payload = historical_payload()
    payload_bytes = json.dumps(payload).encode("utf-8")

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/v2/stocks/historical"
        assert request.headers["Authorization"] == "Bearer TEST_TOKEN"
        assert request.url.params["symbols"] == "PETR4"
        assert request.url.params["interval"] == "1d"
        assert request.url.params["range"] == "1y"

        return httpx.Response(
            200,
            content=payload_bytes,
            headers={"content-type": "application/json"},
            request=request,
        )

    provider = build_provider(handler)

    try:
        result = provider.get_result("PETR4")

        assert len(result.bars) == 1

        bar = result.bars[0]

        assert bar.symbol == "PETR4"
        assert bar.trading_date == date(2026, 12, 27)
        assert bar.open == Decimal("35.1")
        assert bar.close == Decimal("35.8")
        assert bar.adjusted_close == Decimal("35.75")
        assert bar.volume == Decimal("12500000")

        assert result.price_basis == (
            "provider_reported_ohlc_adjustment_may_apply"
        )

        assert result.evidence.evidence_type == EvidenceType.API_RESPONSE
        assert result.provenance.ingestion_method == IngestionMethod.API

        assert result.payload_bytes == payload_bytes

        expected_hash = hashlib.sha256(payload_bytes).hexdigest()

        assert result.payload_sha256 == expected_hash
        assert result.provenance.payload_sha256 == expected_hash
        assert result.evidence.content_sha256 == expected_hash

        assert str(result.provenance.request_uri) == result.request_uri

    finally:
        provider.close()


def test_provider_result_rejects_payload_hash_mismatch() -> None:
    payload = historical_payload()
    payload_bytes = json.dumps(payload).encode("utf-8")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=payload_bytes,
            headers={"content-type": "application/json"},
            request=request,
        )

    provider = build_provider(handler)

    try:
        result = provider.get_result("PETR4")

        with pytest.raises(
            ValueError,
            match="SHA-256 informado não corresponde",
        ):
            replace(
                result,
                payload_bytes=b'{"tampered":true}',
            )

    finally:
        provider.close()


def test_provider_requires_raw_fields_when_include_raw_is_enabled() -> None:
    payload = historical_payload()
    payload["results"][0]["data"]["historicalDataPrice"][0]["rawClose"] = None

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=payload,
            request=request,
        )

    provider = build_provider(handler, include_raw=True)

    try:
        with pytest.raises(BrapiOHLCVProviderError):
            provider.get_result("PETR4")
    finally:
        provider.close()


@pytest.mark.parametrize("status_code", [401, 403, 429, 500])
def test_provider_rejects_http_errors(status_code: int) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status_code,
            json={"message": "Simulated API error"},
            request=request,
        )

    provider = build_provider(handler)

    try:
        with pytest.raises(BrapiOHLCVProviderError) as captured:
            provider.get_result("PETR4")

        assert captured.value.status_code == status_code
    finally:
        provider.close()


def test_provider_rejects_empty_response() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=b"",
            headers={"content-type": "application/json"},
            request=request,
        )

    provider = build_provider(handler)

    try:
        with pytest.raises(BrapiOHLCVProviderError):
            provider.get_result("PETR4")
    finally:
        provider.close()


def test_provider_rejects_invalid_json() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=b"{invalid-json",
            headers={"content-type": "application/json"},
            request=request,
        )

    provider = build_provider(handler)

    try:
        with pytest.raises(BrapiOHLCVProviderError):
            provider.get_result("PETR4")
    finally:
        provider.close()


def test_provider_rejects_missing_ohlcv_fields() -> None:
    payload = historical_payload()
    payload["results"][0]["data"]["historicalDataPrice"][0]["volume"] = None

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=payload,
            request=request,
        )

    provider = build_provider(handler)

    try:
        with pytest.raises(BrapiOHLCVProviderError):
            provider.get_result("PETR4")
    finally:
        provider.close()


def test_provider_rejects_invalid_date_window() -> None:
    with pytest.raises(ValueError):
        BrapiOHLCVProvider(
            start_date=date(2026, 12, 28),
            end_date=date(2026, 12, 1),
            api_key="TEST_ONLY",
        )


@pytest.mark.parametrize(
    ("history_range", "expected_range"),
    [
        ("5d", "5d"),
        ("1mo", "1mo"),
        ("3mo", "3mo"),
        ("6mo", "6mo"),
        ("1y", "1y"),
        ("2y", "2y"),
        ("5y", "5y"),
        ("10y", "10y"),
    ],
)
def test_provider_accepts_and_sends_supported_historical_ranges(
    history_range: str,
    expected_range: str,
) -> None:
    payload = historical_payload(used_range=expected_range)

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["range"] == expected_range
        return httpx.Response(
            200,
            json=payload,
            request=request,
        )

    provider = build_provider(
        handler,
        history_range=history_range,
    )

    try:
        result = provider.get_result("PETR4")
        assert result.used_range == expected_range
    finally:
        provider.close()


@pytest.mark.parametrize(
    "history_range",
    [
        "1d",
        "2d",
        "7d",
        "ytd",
        "max",
        "15y",
        "20y",
        "",
    ],
)
def test_provider_rejects_ranges_outside_supported_window(
    history_range: str,
) -> None:
    with pytest.raises(
        ValueError,
        match="Janela histórica não suportada",
    ):
        BrapiOHLCVProvider(
            api_key="TEST_ONLY",
            range=history_range,
        )
