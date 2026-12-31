"""Componentes de apresentação tabular do AGENTE FINANCEIRO."""

from collections.abc import Mapping, Sequence
from typing import Any


def _normalize(value: Any) -> str:
    """Converte valores em texto legível, sem inventar conteúdo."""

    if value is None:
        return "—"

    if isinstance(value, bool):
        return "Sim" if value else "Não"

    if isinstance(value, Mapping):
        return "; ".join(
            f"{key}: {_normalize(item)}"
            for key, item in value.items()
        )

    if isinstance(value, (list, tuple, set)):
        if not value:
            return "—"
        return ", ".join(_normalize(item) for item in value)

    return str(value)


def print_table(
    title: str,
    headers: Sequence[str],
    rows: Sequence[Sequence[Any]],
) -> None:
    """Exibe tabela alinhada no terminal."""

    normalized_headers = [_normalize(value) for value in headers]

    normalized_rows = [
        [_normalize(value) for value in row]
        for row in rows
    ]

    column_count = len(normalized_headers)

    if any(len(row) != column_count for row in normalized_rows):
        raise ValueError(
            "Todas as linhas devem possuir o mesmo número de colunas."
        )

    widths = [
        len(header)
        for header in normalized_headers
    ]

    for row in normalized_rows:
        for index, value in enumerate(row):
            widths[index] = max(widths[index], len(value))

    separator = "+-" + "-+-".join(
        "-" * width for width in widths
    ) + "-+"

    print(f"\n=== {title} ===")
    print(separator)

    print(
        "| "
        + " | ".join(
            header.ljust(widths[index])
            for index, header in enumerate(normalized_headers)
        )
        + " |"
    )

    print(separator)

    for row in normalized_rows:
        print(
            "| "
            + " | ".join(
                value.ljust(widths[index])
                for index, value in enumerate(row)
            )
            + " |"
        )

    print(separator)


def print_key_value_table(
    title: str,
    values: Mapping[str, Any],
) -> None:
    """Exibe informações de diagnóstico em duas colunas."""

    print_table(
        title=title,
        headers=("CAMPO", "VALOR"),
        rows=[
            (key, value)
            for key, value in values.items()
        ],
    )


def print_ohlcv_table(
    bars: Sequence[Mapping[str, Any]],
) -> None:
    """Exibe candles OHLCV serializados pelo contrato B3."""

    headers = (
        "DATA",
        "ATIVO",
        "ABERTURA",
        "MÁXIMA",
        "MÍNIMA",
        "FECHAMENTO",
        "AJUSTADO",
        "VOLUME",
        "NEGÓCIOS",
    )

    rows = []

    for bar in bars:
        rows.append(
            (
                bar.get("trading_date"),
                bar.get("symbol"),
                bar.get("open"),
                bar.get("high"),
                bar.get("low"),
                bar.get("close"),
                bar.get("adjusted_close"),
                bar.get("volume"),
                bar.get("trades"),
            )
        )

    print_table(
        title="HISTÓRICO OHLCV",
        headers=headers,
        rows=rows,
    )


def print_task_table(result: Any) -> None:
    """Exibe o resumo estruturado de uma execução."""

    print_key_value_table(
        "IDENTIFICAÇÃO DA EXECUÇÃO",
        {
            "Task ID": result.task_id,
            "Agente": result.agent_id,
            "Domínio": result.domain.value,
            "Status": result.status.value,
            "Gerado em": result.generated_at,
            "Dados até": result.data_as_of,
        },
    )


def print_warnings_table(warnings: Sequence[Any]) -> None:
    """Exibe advertências e diagnósticos em formato tabular."""

    if not warnings:
        print("\nNenhuma advertência registrada.")
        return

    rows = []

    for warning in warnings:
        details = warning.details

        rows.append(
            (
                warning.severity.value,
                warning.code,
                warning.message,
                details.get("error_type"),
                details.get("exception_type"),
                details.get("http_status_code"),
                details.get("cause_type"),
                details.get("provider_message"),
            )
        )

    print_table(
        title="DIAGNÓSTICO E ADVERTÊNCIAS",
        headers=(
            "NÍVEL",
            "CÓDIGO",
            "MENSAGEM",
            "ERRO",
            "EXCEÇÃO",
            "HTTP",
            "CAUSA",
            "MENSAGEM DO PROVIDER",
        ),
        rows=rows,
    )


def print_provenance_table(result: Any) -> None:
    """Exibe a rastreabilidade disponível no resultado."""

    rows = []

    for source in result.sources:
        rows.append(
            (
                source.source_id,
                source.data_kind.value,
                source.frequency.value,
                source.quality.value,
                source.data_as_of,
                source.collected_at,
            )
        )

    if rows:
        print_table(
            title="FONTES DE DADOS",
            headers=(
                "FONTE",
                "TIPO",
                "FREQUÊNCIA",
                "QUALIDADE",
                "DATA DOS DADOS",
                "COLETADO EM",
            ),
            rows=rows,
        )

    print_key_value_table(
        "RASTREABILIDADE",
        {
            "Evidências": len(result.evidence_ids),
            "IDs de evidência": result.evidence_ids,
            "Proveniências": len(result.provenance_ids),
            "IDs de proveniência": result.provenance_ids,
        },
    )


def print_b3_result_table(result: Any) -> None:
    """Apresenta o resultado B3 conforme os dados efetivamente recebidos."""

    if result.result is None:
        print("\nNenhum resultado de mercado disponível.")
        return

    data = result.result

    print_key_value_table(
        "RESUMO DO RESULTADO B3",
        {
            "Ativo": data.get("symbol"),
            "Frequência": data.get("frequency"),
            "Registros retornados": data.get("records_returned"),
            "Origem": data.get("data_origin"),
            "Dados sintéticos": data.get("is_synthetic"),
            "Base de preços": data.get("price_basis"),
            "Intervalo do provider": data.get("provider_interval"),
            "Janela utilizada": data.get("provider_used_range"),
            "Recebido em": data.get("source_received_at"),
            "SHA-256": data.get("source_payload_sha256"),
        },
    )

    bars = data.get("bars", [])

    if bars:
        print_ohlcv_table(bars)

    if data.get("raw_values"):
        print_key_value_table(
            "VALORES BRUTOS BDI",
            data["raw_values"],
        )
