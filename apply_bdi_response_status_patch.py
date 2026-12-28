from pathlib import Path

def replace_once(path, old, new):
    text = path.read_text(encoding='utf-8')
    if old not in text:
        raise SystemExit(f'Bloco esperado não encontrado em {path}; nenhuma substituição feita.')
    path.write_text(text.replace(old, new, 1), encoding='utf-8')

bdi = Path('src/agente_financeiro/agents/b3/bdi.py')
content = bdi.read_text(encoding='utf-8')
if 'from enum import Enum' not in content:
    content = content.replace('import zipfile\n', 'import zipfile\nfrom enum import Enum\n', 1)
bdi.write_text(content, encoding='utf-8')
replace_once(bdi, 'class B3BDIQueryResponse(BaseModel):\n    """Resposta auditável de consulta, inclusive sem correspondência."""\n\n    model_config = ConfigDict(extra="forbid", frozen=True)\n\n    trade: B3BDIConsolidatedTrade | None\n    payload_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")\n    received_at: datetime\n    provenance: ProvenanceRecord\n', 'class B3BDIResponseStatus(str, Enum):\n    """Estado semântico do conteúdo retornado pela BDI."""\n\n    MATCH_FOUND = "MATCH_FOUND"\n    NO_MATCH = "NO_MATCH"\n    EMPTY_RESPONSE = "EMPTY_RESPONSE"\n\n\nclass B3BDIQueryResponse(BaseModel):\n    """Resposta auditável; transporte e conteúdo possuem estados distintos."""\n\n    model_config = ConfigDict(extra="forbid", frozen=True)\n\n    trade: B3BDIConsolidatedTrade | None\n    status: B3BDIResponseStatus\n    row_count: int = Field(ge=0)\n    payload_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")\n    received_at: datetime\n    provenance: ProvenanceRecord\n')
replace_once(bdi, '        trade = (\n            self._build_record(matches[0], query=query, payload_sha256=payload_sha256)\n            if matches\n            else None\n        )\n        provenance = self.create_provenance(\n', '        trade = (\n            self._build_record(matches[0], query=query, payload_sha256=payload_sha256)\n            if matches\n            else None\n        )\n        if not rows:\n            status = B3BDIResponseStatus.EMPTY_RESPONSE\n        elif trade is not None:\n            status = B3BDIResponseStatus.MATCH_FOUND\n        else:\n            status = B3BDIResponseStatus.NO_MATCH\n        provenance = self.create_provenance(\n')
replace_once(bdi, '        return B3BDIQueryResponse(\n            trade=trade,\n            payload_sha256=payload_sha256,\n', '        return B3BDIQueryResponse(\n            trade=trade,\n            status=status,\n            row_count=len(rows),\n            payload_sha256=payload_sha256,\n')
replace_once(bdi, '        if (\n            self.trade is not None\n            and self.trade.source_payload_sha256 != self.payload_sha256\n        ):\n', '        if self.status == B3BDIResponseStatus.EMPTY_RESPONSE and self.row_count != 0:\n            raise ValueError("EMPTY_RESPONSE exige row_count igual a zero.")\n        if self.status == B3BDIResponseStatus.MATCH_FOUND:\n            if self.trade is None or self.row_count == 0:\n                raise ValueError("MATCH_FOUND exige registro e conteúdo não vazio.")\n        if self.status == B3BDIResponseStatus.NO_MATCH:\n            if self.trade is not None or self.row_count == 0:\n                raise ValueError("NO_MATCH exige conteúdo não vazio e sem registro.")\n        if (\n            self.trade is not None\n            and self.trade.source_payload_sha256 != self.payload_sha256\n        ):\n')

diagnostic = Path('scripts/run_b3_bdi_instrument_diagnostic.py')
replace_once(diagnostic, '                    report = {\n                        "trading_date": trading_date.isoformat(),\n                        "status": "SUCCESS",\n', '                    content_status = (\n                        "CONTENT_SUCCESS" if rows else "EMPTY_RESPONSE"\n                    )\n                    report = {\n                        "trading_date": trading_date.isoformat(),\n                        "transport_status": "TRANSPORT_SUCCESS",\n                        "content_status": content_status,\n                        "status": content_status,\n')
print('Patch aplicado. Execute Ruff, py_compile e os testes antes de aceitar.')
