
"""Componentes de apresentação tabular do AGENTE FINANCEIRO."""

from collections.abc import Mapping, Sequence
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from uuid import UUID

from agente_financeiro.agents.b3.models import B3OHLCVBar
from agente_financeiro.core.contracts import (
    ContractWarning,
    TaskResult,
)


def _normalize(value: object) -> str:
    """Converte valores em texto legível e determinístico."""

    if value is None:
        return "—"

    if isinstance(value, bool):
        return "Sim" if value else "Não"

    if isinstance(value, Enum):
        return str(value.value)

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    if isinstance(value, Decimal):
        return format(value, "f")

    if isinstance(value, UUID):
        return str(value)

    if isinstance(value, Mapping):
        items = sorted(value.items(), key=lambda item: str(item[0]))
        return "; ".join(
            f"{key}: {_normalize(item)}"
            for key, item in items
        ) or "—"

    if isinstance(value, (set, frozenset)):
        normalized = sorted(_normalize(item) for item in value)
        return ", ".join(normalized) or "—"

    if isinstance(value, (list, tuple)):
        return ", ".join(_normalize(item) for item in value) or "—"

    return str(value)


def print_table(
    title: str,
    headers: Sequence[str],
    rows: Sequence[Sequence[object]],
) -> None:
    """Exibe tabela alinhada no terminal."""

    if not headers:
        raise ValueError("A tabela deve possuir pelo menos uma coluna.")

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

    widths = [len(header) for header in normalized_headers]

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
    values: Mapping[str, object],
) -> None:
    """Exibe informações em duas colunas."""

    print_table(
        title=title,
        headers=("CAMPO", "VALOR"),
        rows=[
            (key, value)
            for key, value in values.items()
        ],
    )


def print_ohlcv_table(
    bars: Sequence[B3OHLCVBar | Mapping[str, object]],
) -> None:
    """Exibe candles OHLCV preservando a precisão dos valores."""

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
        if isinstance(bar, B3OHLCVBar):
            values = (
                bar.trading_date,
                bar.symbol,
                bar.open,
                bar.high,
                bar.low,
                bar.close,
                bar.adjusted_close,
                bar.volume,
                bar.trades,
            )
        else:
            values = (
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

        rows.append(values)

    print_table(
        title="HISTÓRICO OHLCV",
        headers=headers,
        rows=rows,
    )


def print_task_table(result: TaskResult) -> None:
    """Exibe o resumo estruturado de uma execução."""

    print_key_value_table(
        "IDENTIFICAÇÃO DA EXECUÇÃO",
        {
            "Task ID": result.task_id,
            "Agente": result.agent_id,
            "Domínio": result.domain,
            "Status": result.status,
            "Gerado em": result.generated_at,
            "Dados até": result.data_as_of,
        },
    )


def print_warnings_table(
    warnings: Sequence[ContractWarning],
) -> None:
    """Exibe advertências e diagnósticos em formato tabular."""

    if not warnings:
        print("\nNenhuma advertência registrada.")
        return

    rows = []

    for warning in warnings:
        details = warning.details

        rows.append(
            (
                warning.severity,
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


def print_provenance_table(result: TaskResult) -> None:
    """Exibe as referências de dados e a rastreabilidade disponível."""

    rows = []

    for source in result.sources:
        rows.append(
            (
                source.source_id,
                source.data_kind,
                source.frequency,
                source.quality,
                source.data_as_of,
                source.published_at,
                source.collected_at,
                source.unit,
                source.currency,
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
                "PUBLICADO EM",
                "COLETADO EM",
                "UNIDADE",
                "MOEDA",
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


def print_b3_result_table(result: TaskResult) -> None:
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

    if isinstance(bars, (list, tuple)) and bars:
        print_ohlcv_table(bars)

    raw_values = data.get("raw_values")

    if isinstance(raw_values, Mapping) and raw_values:
        print_key_value_table(
            "VALORES BRUTOS BDI",
            raw_values,
        )
