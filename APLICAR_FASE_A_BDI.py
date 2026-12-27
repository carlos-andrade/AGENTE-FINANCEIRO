
from __future__ import annotations
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FILES = {
    "bdi": ROOT / "src/agente_financeiro/agents/b3/bdi.py",
    "agent": ROOT / "src/agente_financeiro/agents/b3/agent.py",
    "integration_tests": ROOT / "tests/integration/test_b3_bdi_agent_flow.py",
}
EXPECTED = {
    "bdi": "068e01805e9e85b7c8df77a76ba08622c6f98deb94b2c375e5485ba6e9a9e074",
    "agent": "5e40eb359b17eef2d90f17d31ccd4a097ebb5469216270c68b70e30a0a2025bc",
    "integration_tests": "d9d85694ca6271f16f04651c7114cd639e27a415fbea5d2baedee41a1aff43c5",
}

def replace_once(s, old, new, label):
    n = s.count(old)
    if n != 1:
        raise RuntimeError(f"Âncora {label}: {n} ocorrências; esperado 1. Nenhum arquivo alterado.")
    return s.replace(old, new, 1)

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def bdi_transform(s):
    s = replace_once(
        s,
        "class B3BDIProviderProtocol(Protocol):\n"
        "    @property\n"
        "    def metadata(self) -> B3BDIProviderMetadata: ...\n\n"
        "    def get_consolidated_trade(\n"
        "        self,\n"
        "        query: B3BDIQuery,\n"
        "    ) -> B3BDIConsolidatedTrade | None: ...\n\n"
        "    def create_provenance(\n",
        "class B3BDIQueryResponse(BaseModel):\n"
        "    # Resultado auditável inclusive quando não há correspondência.\n"
        "    model_config = ConfigDict(extra=\"forbid\", frozen=True)\n"
        "    trade: B3BDIConsolidatedTrade | None\n"
        "    payload_sha256: str = Field(pattern=r\"^[0-9a-f]{64}$\")\n"
        "    received_at: datetime\n"
        "    provenance: ProvenanceRecord\n\n"
        "    @field_validator(\"received_at\")\n"
        "    @classmethod\n"
        "    def require_aware_received_at(cls, value: datetime) -> datetime:\n"
        "        if value.tzinfo is None or value.utcoffset() is None:\n"
        "            raise ValueError(\"received_at deve possuir fuso horário.\")\n"
        "        return value.astimezone(UTC)\n\n\n"
        "class B3BDIProviderProtocol(Protocol):\n"
        "    @property\n"
        "    def metadata(self) -> B3BDIProviderMetadata: ...\n\n"
        "    def get_query_response(\n"
        "        self, query: B3BDIQuery,\n"
        "    ) -> B3BDIQueryResponse: ...\n\n"
        "    def get_consolidated_trade(\n"
        "        self, query: B3BDIQuery,\n"
        "    ) -> B3BDIConsolidatedTrade | None: ...\n\n"
        "    def create_provenance(\n",
        "response model/protocol",
    )
    start = s.index("    def get_consolidated_trade(\n", s.index("class B3BDIConsolidatedTradesProvider"))
    end = s.index("    @staticmethod\n    def _decode_csv", start)
    method = '''    def get_query_response(
        self,
        query: B3BDIQuery,
    ) -> B3BDIQueryResponse:
        payload = {
            "Name": BDI_TRADES_TABLE,
            "Date": query.trading_date.isoformat(),
            "FinalDate": query.trading_date.isoformat(),
        }
        owns_client = self._client is None
        client = self._client or httpx.Client(timeout=self._timeout_seconds)
        body = bytearray()
        try:
            with client.stream(
                "POST",
                BDI_TABLE_API_URL,
                json=payload,
                headers={
                    "Accept": "text/csv,application/zip,application/octet-stream,*/*",
                    "User-Agent": "AGENTE-FINANCEIRO/1.0 (read-only research)",
                },
            ) as response:
                response.raise_for_status()
                content_length = response.headers.get("content-length")
                if content_length is not None:
                    try:
                        declared_length = int(content_length)
                    except ValueError as exc:
                        raise ValueError("Content-Length inválido na resposta BDI.") from exc
                    if declared_length < 0 or declared_length > self.MAX_RESPONSE_BYTES:
                        raise ValueError("Resposta BDI excede o limite de tamanho configurado.")
                for chunk in response.iter_bytes():
                    if chunk:
                        if len(body) + len(chunk) > self.MAX_RESPONSE_BYTES:
                            raise ValueError("Resposta BDI excede o limite de tamanho configurado.")
                        body.extend(chunk)
        finally:
            if owns_client:
                client.close()

        raw = bytes(body)
        received_at = datetime.now(UTC)
        rows = self._decode_csv(raw)
        payload_sha256 = hashlib.sha256(raw).hexdigest()
        matches = [
            row for row in rows
            if self._header_value(row, "Ticker symbol", "Ticker", "Codigo", "Código") == query.ticker
            and self._header_value(row, "ISIN code", "ISIN") == query.isin
        ]
        if len(matches) > 1:
            raise ValueError("BDI retornou mais de uma linha para o mesmo ticker/ISIN/data.")
        trade = (
            self._build_record(matches[0], query=query, payload_sha256=payload_sha256)
            if matches else None
        )
        provenance = self.create_provenance(
            payload_sha256=payload_sha256,
            received_at=received_at,
        )
        return B3BDIQueryResponse(
            trade=trade,
            payload_sha256=payload_sha256,
            received_at=received_at,
            provenance=provenance,
        )

    def get_consolidated_trade(
        self,
        query: B3BDIQuery,
    ) -> B3BDIConsolidatedTrade | None:
        return self.get_query_response(query).trade

'''
    s = s[:start] + method + s[end:]
    s = replace_once(
        s,
        "        if zipfile.is_zipfile(io.BytesIO(raw)):\n"
        "            with zipfile.ZipFile(io.BytesIO(raw)) as archive:\n"
        "                members = [\n"
        "                    name\n"
        "                    for name in archive.namelist()\n"
        "                    if name.lower().endswith(\".csv\")\n"
        "                ]\n\n"
        "                if len(members) != 1:\n"
        "                    raise ValueError(\"ZIP BDI não contém exatamente um CSV.\")\n\n"
        "                content = archive.read(members[0])\n",
        "        if zipfile.is_zipfile(io.BytesIO(raw)):\n"
        "            with zipfile.ZipFile(io.BytesIO(raw)) as archive:\n"
        "                infos = archive.infolist()\n"
        "                if len(infos) > 10:\n"
        "                    raise ValueError(\"ZIP BDI contém membros em excesso.\")\n"
        "                members = [i for i in infos if i.filename.lower().endswith(\".csv\")]\n"
        "                if len(members) != 1:\n"
        "                    raise ValueError(\"ZIP BDI não contém exatamente um CSV.\")\n"
        "                info = members[0]\n"
        "                if info.file_size > B3BDIConsolidatedTradesProvider.MAX_UNCOMPRESSED_BYTES:\n"
        "                    raise ValueError(\"CSV descompactado excede o limite configurado.\")\n"
        "                if info.compress_size == 0 and info.file_size > 0:\n"
        "                    raise ValueError(\"ZIP BDI possui tamanho comprimido inválido.\")\n"
        "                if info.compress_size and info.file_size / info.compress_size > 200:\n"
        "                    raise ValueError(\"ZIP BDI excede a razão de expansão permitida.\")\n"
        "                extracted = bytearray()\n"
        "                with archive.open(info, \"r\") as member:\n"
        "                    while True:\n"
        "                        chunk = member.read(1024 * 1024)\n"
        "                        if not chunk:\n"
        "                            break\n"
        "                        if len(extracted) + len(chunk) > B3BDIConsolidatedTradesProvider.MAX_UNCOMPRESSED_BYTES:\n"
        "                            raise ValueError(\"CSV descompactado excede o limite configurado.\")\n"
        "                        extracted.extend(chunk)\n"
        "                content = bytes(extracted)\n",
        "bounded zip",
    )
    s = replace_once(
        s,
        "    MAX_RESPONSE_BYTES = 25 * 1024 * 1024\n",
        "    MAX_RESPONSE_BYTES = 25 * 1024 * 1024\n    MAX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024\n",
        "size limits",
    )
    return s

def agent_transform(s):
    s = replace_once(
        s,
        "from agente_financeiro.agents.b3.bdi import (\n    B3BDIProviderMetadata,\n",
        "from agente_financeiro.agents.b3.bdi import (\n    BDI_TABLE_API_URL,\n    BDI_TRADES_TABLE,\n    B3BDIProviderMetadata,\n",
        "endpoint import",
    )
    start = s.index("        try:\n            trade = self._bdi_provider.get_consolidated_trade(query)")
    end = s.index("        result_data = {\n", start)
    replacement = '''        try:
            query_response = self._bdi_provider.get_query_response(query)
        except Exception as exc:
            return self._failed_result(
                request,
                code="B3_BDI_PROVIDER_FAILED",
                message="A consulta ao provider BDI falhou.",
                error_type=type(exc).__name__,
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
                    "source_payload_sha256": query_response.payload_sha256,
                },
                sources=(data_reference,),
                evidence_ids=(evidence_id,),
                provenance_ids=(provenance.provenance_id,),
                warnings=(
                    ContractWarning(
                        code="B3_BDI_NO_MATCH",
                        message=(
                            "A BDI não retornou registro para a combinação "
                            "de data, ticker e ISIN solicitada. "
                            "Isso não comprova ausência de negociação."
                        ),
                        severity=WarningSeverity.WARNING,
                        details={
                            "trading_date": query.trading_date.isoformat(),
                            "ticker": query.ticker,
                            "isin": query.isin,
                        },
                    ),
                ),
            )

'''
    s = s[:start] + replacement + s[end:]
    return s.replace(
        '"source_payload_sha256": trade.source_payload_sha256,',
        '"source_payload_sha256": query_response.payload_sha256,',
        1,
    )

def tests_transform(s):
    s = replace_once(
        s,
        "from datetime import date\\n\\nimport httpx\\n",
        "from datetime import date\\n\\nimport httpx\\nimport pytest\\n",
        "pytest import",
    )
    s = replace_once(
        s,
        "    B3BDIConsolidatedTradesProvider,\\n",
        "    B3BDIConsolidatedTradesProvider,\\n    B3BDIQuery,\\n",
        "BDI query import",
    )
    s = replace_once(
        s,
        "        assert len(result.evidence_ids) == 1\n"
        "        assert result.provenance_ids == ()\n"
        "        assert result.sources == ()\n",
        "        assert len(result.evidence_ids) == 1\n"
        "        assert len(result.provenance_ids) == 1\n"
        "        assert len(result.sources) == 1\n"
        "        assert result.sources[0].quality == DataQuality.UNVERIFIED\n"
        "        assert result.sources[0].provenance_ids == result.provenance_ids\n"
        "        assert len(result.result[\"source_payload_sha256\"]) == 64\n",
        "no match test",
    )
    s += '''

def test_bdi_provider_records_provenance_for_no_match() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=CSV_WITHOUT_TRADE)
    client = httpx.Client(transport=httpx.MockTransport(handler))
    provider = B3BDIConsolidatedTradesProvider(client=client)
    try:
        response = provider.get_query_response(
            B3BDIQuery(trading_date=TRADING_DATE, ticker=TICKER, isin=ISIN)
        )
        assert response.trade is None
        assert len(response.payload_sha256) == 64
        assert response.provenance.payload_sha256 == response.payload_sha256
        assert response.provenance.received_at == response.received_at
    finally:
        provider.close()


def test_bdi_provider_rejects_response_over_streaming_limit() -> None:
    payload = b"x" * (B3BDIConsolidatedTradesProvider.MAX_RESPONSE_BYTES + 1)
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=payload)
    client = httpx.Client(transport=httpx.MockTransport(handler))
    provider = B3BDIConsolidatedTradesProvider(client=client)
    try:
        with pytest.raises(ValueError, match="limite de tamanho"):
            provider.get_query_response(
                B3BDIQuery(trading_date=TRADING_DATE, ticker=TICKER, isin=ISIN)
            )
    finally:
        provider.close()


def test_bdi_provider_rejects_zip_with_excessive_uncompressed_size() -> None:
    import io
    import zipfile
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "oversized.csv",
            b"Ticker symbol;ISIN code\\\\n" + b"A" * (
                B3BDIConsolidatedTradesProvider.MAX_UNCOMPRESSED_BYTES + 1
            ),
        )
    with pytest.raises(ValueError, match="descompactado excede"):
        B3BDIConsolidatedTradesProvider._decode_csv(buffer.getvalue())
'''
    return s

def main():
    for key, path in FILES.items():
        if not path.is_file():
            raise FileNotFoundError(f"Arquivo não encontrado: {path}")
        actual = digest(path)
        if actual != EXPECTED[key]:
            raise RuntimeError(
                f"SHA divergente em {path}: esperado {EXPECTED[key]}, atual {actual}. "
                "Nenhum arquivo alterado."
            )
    originals = {k: p.read_text(encoding="utf-8") for k, p in FILES.items()}
    updated = {
        "bdi": bdi_transform(originals["bdi"]),
        "agent": agent_transform(originals["agent"]),
        "integration_tests": tests_transform(originals["integration_tests"]),
    }
    for key, content in updated.items():
        compile(content, str(FILES[key]), "exec")
    written = []
    try:
        for key, path in FILES.items():
            path.write_text(updated[key], encoding="utf-8", newline="\n")
            written.append(key)
    except Exception:
        for key in written:
            FILES[key].write_text(originals[key], encoding="utf-8", newline="\n")
        raise
    print("Correção aplicada localmente; nenhum commit ou push executado.")
    for key, path in FILES.items():
        print(f"{path}: {digest(path)}")

if __name__ == "__main__":
    main()
