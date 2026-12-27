
from __future__ import annotations

import hashlib
import urllib.request
from pathlib import Path

REPOSITORY = "carlos-andrade/AGENTE-FINANCEIRO"
BRANCH = "main"
ROOT = Path(__file__).resolve().parent

FILES = {
    "src/agente_financeiro/agents/b3/bdi.py": "6fbb31f21dad452d9ce4cf97fda58ec16b01e70d18fe5ec04adfeb1b5a8a04be",
    "src/agente_financeiro/agents/b3/agent.py": "f8ffa3f9d341898a1af1b9d2518558c60a9af772750ac323ca1e490444c5df87",
    "tests/integration/test_b3_agent_flow.py": "0c092fb70c74570533c2bc0d2ed4aab4736573bc57a1949b21f2bc10f43d8361",
    "tests/integration/test_b3_bdi_agent_flow.py": "4dfcb2c31dc285ba245660ec437feb9542c7ef1673f579ab9ab1f9176ba7534a",
}


def fetch_verified(path: str, expected_sha: str) -> str:
    # Usa a API de conteúdo do GitHub, que informa o SHA do blob
    # e entrega o conteúdo Base64 do mesmo objeto.
    from base64 import b64decode
    import json

    url = (
        f"https://api.github.com/repos/{REPOSITORY}/contents/{path}"
        f"?ref={BRANCH}"
    )
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "AGENTE-FINANCEIRO-maintenance/1.1",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))

    actual_sha = payload.get("sha")
    if actual_sha != expected_sha:
        raise RuntimeError(
            f"SHA divergente para {path}: "
            f"esperado {expected_sha}, recebido {actual_sha}. "
            "Nenhum arquivo foi alterado."
        )

    if payload.get("encoding") != "base64":
        raise RuntimeError(
            f"GitHub não retornou Base64 para {path}. "
            "Nenhum arquivo foi alterado."
        )

    raw = b64decode(payload["content"], validate=False)
    return raw.decode("utf-8")


def replace_once(content: str, old: str, new: str, path: str) -> str:
    count = content.count(old)
    if count != 1:
        raise RuntimeError(
            f"Âncora de edição em {path} deveria ocorrer uma vez; "
            f"ocorreu {count}. Nenhum arquivo foi alterado."
        )
    return content.replace(old, new, 1)


def main() -> None:
    # Baixa e valida todos os arquivos antes de qualquer escrita.
    contents = {path: fetch_verified(path, sha) for path, sha in FILES.items()}

    path = "src/agente_financeiro/agents/b3/bdi.py"
    contents[path] = replace_once(
        contents[path],
        "    def get_consolidated_trade(\n"
        "        self,\n"
        "        query: B3BDIQuery,\n"
        "    ) -> B3BDIConsolidatedTrade | None: ...\n",
        "    def get_consolidated_trade(\n"
        "        self,\n"
        "        query: B3BDIQuery,\n"
        "    ) -> B3BDIConsolidatedTrade | None: ...\n\n"
        "    def create_provenance(\n"
        "        self,\n"
        "        *,\n"
        "        payload_sha256: str,\n"
        "        request_uri: str = BDI_TABLE_API_URL,\n"
        "        received_at: datetime | None = None,\n"
        "    ) -> ProvenanceRecord: ...\n",
        path,
    )

    path = "src/agente_financeiro/agents/b3/agent.py"
    contents[path] = replace_once(
        contents[path],
        "        constraints = request.constraints\n"
        "        upper_date = constraints.date_to\n\n"
        "        if constraints.reference_date is not None:\n",
        "        constraints = request.constraints\n\n"
        "        if constraints.max_data_age_seconds is not None:\n"
        "            return self._rejected_result(\n"
        "                request,\n"
        "                code=\"B3_AGE_CONSTRAINT_UNSUPPORTED\",\n"
        "                message=(\n"
        "                    \"A BDI não fornece timestamp de publicação \"\n"
        "                    \"suficiente para validar max_data_age_seconds.\"\n"
        "                ),\n"
        "                details={\n"
        "                    \"constraint\": \"max_data_age_seconds\",\n"
        "                    \"available_granularity\": \"daily_date\",\n"
        "                },\n"
        "            )\n\n"
        "        upper_date = constraints.date_to\n\n"
        "        if constraints.reference_date is not None:\n",
        path,
    )

    path = "tests/integration/test_b3_agent_flow.py"
    contents[path] = replace_once(
        contents[path],
        '    assert result.result["market_data"] is False\n',
        '    assert result.result["is_synthetic"] is True\n',
        path,
    )

    path = "tests/integration/test_b3_bdi_agent_flow.py"
    content = contents[path]
    content = replace_once(content, "from decimal import Decimal\n\n", "", path)
    content = replace_once(content, "import pytest\n", "", path)
    content = replace_once(
        content,
        "from agente_financeiro.agents.b3 import (\n"
        "    B3AgentExecutor,\n"
        "    B3MarketAgent,\n"
        "    B3BDIConsolidatedTradesProvider,\n",
        "from agente_financeiro.agents.b3 import (\n"
        "    B3BDIConsolidatedTradesProvider,\n"
        "    B3AgentExecutor,\n"
        "    B3MarketAgent,\n",
        path,
    )
    content = replace_once(
        content,
        "from agente_financeiro.core.enums import DataKind, Domain, DataQuality\n",
        "from agente_financeiro.core.enums import DataKind, DataQuality, Domain\n",
        path,
    )
    anchor = "def test_bdi_query_outside_task_date_constraints_is_rejected() -> None:\n"
    new_test = (
        "def test_bdi_max_data_age_is_rejected_without_publication_timestamp() -> None:\n"
        '    """Não simula idade dos dados sem timestamp de publicação disponível."""\n\n'
        "    service, provider = build_service(CSV_WITH_TRADE)\n\n"
        "    try:\n"
        "        request = build_request(\n"
        "            constraints=TaskConstraints(\n"
        "                max_data_age_seconds=60,\n"
        "                read_only=True,\n"
        "            )\n"
        "        )\n\n"
        "        result = service.submit(request)\n\n"
        "        assert result.status == TaskStatus.REJECTED\n"
        "        assert result.result is None\n"
        "        assert result.warnings[0].code == (\n"
        '            "B3_AGE_CONSTRAINT_UNSUPPORTED"\n'
        "        )\n\n"
        "    finally:\n"
        "        provider.close()\n\n\n"
    )
    contents[path] = replace_once(content, anchor, new_test + anchor, path)

    for relative_path, content in contents.items():
        destination = ROOT / relative_path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(content, encoding="utf-8", newline="\n")
        print(f"Atualizado: {relative_path}")

    print("\nCorreção aplicada. Nenhum commit foi criado.")


if __name__ == "__main__":
    main()
