"""Testes offline do provider HTTP do arquivo consolidado de equities B3."""

import hashlib
import json
from datetime import date

import httpx
import pytest

from agente_financeiro.agents.b3.market_summary.b3_equities_file_provider import (
    B3_FILE_NAME,
    B3_REQUEST_NAME_URL,
    B3TradeInformationFileProvider,
)

TRADING_DATE = date(2026, 12, 28)
CSV = (
    b"Status do Arquivo: Final\n"
    b"RPT_DT;TCKR_SYMB;ISIN;SGMT_NM;MIN_PRIC;MAX_PRIC;TRAD_AVRG_PRIC;LAST_PRIC;"
    b"OSCN_PCTG;ADJSTD_QT;ADJSTD_QT_TAX;REF_PRIC;TRAD_QTY;FIN_INSTRM_QTY;NTL_FIN_VOL\n"
    b"2026-12-28;PETR4;BRPETRACNPR6;CASH;36,10;37,20;36,75;37,00;1,20;0;0;36,56;100;1000;37000,00\n"
)


def make_provider(
    *,
    token_body: bytes | None = None,
    file_body: bytes = CSV,
    file_headers: dict[str, str] | None = None,
) -> tuple[B3TradeInformationFileProvider, list[httpx.Request]]:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path.endswith("/requestname"):
            return httpx.Response(
                200,
                content=(
                    token_body
                    if token_body is not None
                    else json.dumps({"token": "temporary-token"}).encode()
                ),
                headers={"content-type": "application/json"},
            )
        return httpx.Response(
            200,
            content=file_body,
            headers=file_headers or {"content-type": "text/csv"},
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    return B3TradeInformationFileProvider(client=client), requests


def test_provider_downloads_file_with_two_step_token_flow() -> None:
    provider, requests = make_provider()
    try:
        result = provider.get_result(TRADING_DATE)
    finally:
        provider.close()

    assert len(requests) == 2
    assert requests[0].method == "GET"
    assert str(requests[0].url).startswith(B3_REQUEST_NAME_URL)
    assert requests[0].url.params["fileName"] == B3_FILE_NAME
    assert requests[0].url.params["date"] == TRADING_DATE.isoformat()
    assert requests[0].url.params["recaptchaToken"] == ""
    assert requests[1].method == "GET"
    assert requests[1].url.path == "/api/download/"
    assert requests[1].url.params["token"] == "temporary-token"
    assert result.payload_bytes == CSV
    assert result.payload_sha256 == hashlib.sha256(CSV).hexdigest()
    assert result.evidence.content_sha256 == result.payload_sha256
    assert result.provenance.payload_sha256 == result.payload_sha256
    assert result.evidence.evidence_id in result.provenance.evidence_ids
    assert "temporary-token" not in result.request_uri
    assert "temporary-token" not in result.download_uri


def test_provider_metadata_links_source_and_evidence() -> None:
    provider, _ = make_provider()
    try:
        assert provider.metadata.source.source_id == provider.metadata.evidence.source_id
        assert provider.metadata.source.tier.value == "official"
    finally:
        provider.close()


@pytest.mark.parametrize(
    "token_body",
    [b"", b"not-json", b"{}", b'{"token":""}', b'{"token":12}'],
)
def test_provider_rejects_invalid_token_response(token_body: bytes) -> None:
    provider, _ = make_provider(token_body=token_body)
    try:
        with pytest.raises(ValueError, match="token|JSON|vazia"):
            provider.get_result(TRADING_DATE)
    finally:
        provider.close()


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        (b"", "vazio"),
        (b"Status do Arquivo: Parcial\nheader", "Final"),
        (b"<html>blocked</html>", "Final"),
        (b"\xff", "UTF-8"),
    ],
)
def test_provider_rejects_non_final_or_invalid_file(payload: bytes, message: str) -> None:
    provider, _ = make_provider(file_body=payload)
    try:
        with pytest.raises(ValueError, match=message):
            provider.get_result(TRADING_DATE)
    finally:
        provider.close()


def test_provider_rejects_declared_file_size_over_limit() -> None:
    provider, _ = make_provider(
        file_headers={
            "content-type": "text/csv",
            "content-length": str(B3TradeInformationFileProvider.MAX_FILE_RESPONSE_BYTES + 1),
        }
    )
    try:
        with pytest.raises(ValueError, match="limite de tamanho"):
            provider.get_result(TRADING_DATE)
    finally:
        provider.close()


def test_provider_rejects_invalid_date_type() -> None:
    provider, _ = make_provider()
    try:
        with pytest.raises(TypeError, match="trading_date"):
            provider.get_result("2026-12-28")  # type: ignore[arg-type]
    finally:
        provider.close()


def test_provider_does_not_close_injected_client_on_request() -> None:
    provider, _ = make_provider()
    client = provider._client
    provider.get_result(TRADING_DATE)
    assert client is not None and not client.is_closed
    provider.close()
    assert client.is_closed
