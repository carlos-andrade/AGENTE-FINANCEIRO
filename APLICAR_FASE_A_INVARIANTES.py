
from __future__ import annotations
import hashlib
import shutil
from pathlib import Path

ROOT = Path.cwd()
BDI = ROOT / "src/agente_financeiro/agents/b3/bdi.py"
TESTS = ROOT / "tests/unit/test_b3_bdi_provider.py"

def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"Âncora {label!r}: esperada 1 ocorrência; encontradas {count}. Nenhum arquivo será alterado.")
    return text.replace(old, new, 1)

def main() -> None:
    for path in (BDI, TESTS):
        if not path.is_file():
            raise FileNotFoundError(f"Arquivo obrigatório não encontrado: {path}")

    bdi_text = BDI.read_text(encoding="utf-8")
    tests_text = TESTS.read_text(encoding="utf-8")

    bdi_old = '''    @field_validator("received_at")
    @classmethod
    def require_aware_received_at(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("received_at deve possuir fuso horário.")
        return value.astimezone(UTC)
'''
    bdi_new = '''    @field_validator("received_at")
    @classmethod
    def require_aware_received_at(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("received_at deve possuir fuso horário.")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def validate_response_provenance(self) -> "B3BDIQueryResponse":
        "Impede divergência entre payload, timestamp e proveniência."
        if self.provenance.payload_sha256 != self.payload_sha256:
            raise ValueError(
                "O hash da proveniência deve corresponder ao payload da resposta."
            )
        if self.provenance.received_at != self.received_at:
            raise ValueError(
                "O timestamp da proveniência deve corresponder ao recebimento da resposta."
            )
        if (
            self.trade is not None
            and self.trade.source_payload_sha256 != self.payload_sha256
        ):
            raise ValueError(
                "O hash do registro deve corresponder ao payload da resposta."
            )
        return self
'''
    tests_import_old = '''from datetime import date
from decimal import Decimal
'''
    tests_import_new = '''from datetime import UTC, date, datetime
from decimal import Decimal
'''
    tests_bdi_import_old = '''from agente_financeiro.agents.b3.bdi import (
    B3BDIConsolidatedTradesProvider,
    B3BDIQuery,
)
'''
    tests_bdi_import_new = '''from agente_financeiro.agents.b3.bdi import (
    B3BDIConsolidatedTradesProvider,
    B3BDIQuery,
    B3BDIQueryResponse,
)
'''
    tests_anchor = '''def test_provider_rejects_invalid_content_length() -> None:
'''
    tests_addition = '''def test_query_response_rejects_inconsistent_provenance_hash() -> None:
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


'''
    # Pré-validação completa: nada é escrito se qualquer âncora divergir.
    replace_once(bdi_text, bdi_old, bdi_new, "B3BDIQueryResponse validator")
    replace_once(tests_text, tests_import_old, tests_import_new, "datetime imports")
    replace_once(tests_text, tests_bdi_import_old, tests_bdi_import_new, "BDI imports")
    replace_once(tests_text, tests_anchor, tests_addition + tests_anchor, "test insertion point")

    backup_dir = ROOT / ".backup-fase-a-invariantes"
    backup_dir.mkdir(exist_ok=True)
    for path in (BDI, TESTS):
        backup = backup_dir / path.name
        if not backup.exists():
            shutil.copy2(path, backup)

    updated_bdi = replace_once(bdi_text, bdi_old, bdi_new, "B3BDIQueryResponse validator")
    updated_tests = replace_once(tests_text, tests_import_old, tests_import_new, "datetime imports")
    updated_tests = replace_once(updated_tests, tests_bdi_import_old, tests_bdi_import_new, "BDI imports")
    updated_tests = replace_once(updated_tests, tests_anchor, tests_addition + tests_anchor, "test insertion point")

    BDI.write_text(updated_bdi, encoding="utf-8", newline="\n")
    TESTS.write_text(updated_tests, encoding="utf-8", newline="\n")
    print("CORREÇÃO APLICADA.")
    print(f"bdi.py SHA256: {sha256(BDI)}")
    print(f"test_b3_bdi_provider.py SHA256: {sha256(TESTS)}")
    print(f"Backups: {backup_dir}")
    print("Nenhum commit ou push foi realizado.")

if __name__ == "__main__":
    main()
