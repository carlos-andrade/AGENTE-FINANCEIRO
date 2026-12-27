"""Coleta histórica diária B3 BDI pelo fluxo completo do agente/orquestrador.

Exemplo:
python scripts/run_b3_bdi_history.py `
  --from 2026-12-01 `
  --to 2026-12-23 `
  --ticker WING27 `
  --isin BRBMEFWIN3Z9

Gera:
- b3_bdi_history.csv: uma linha por data consultada;
- b3_bdi_history.json: resumo e detalhes auditáveis por consulta.

A coleta é serial. NO_MATCH não significa ausência de negociação.
O script não persiste payload bruto nem executa operações financeiras.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time as time_module
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from agente_financeiro.agents.b3 import (
    B3_TASK_DERIVATIVES_SUMMARY,
    B3AgentExecutor,
    B3BDIConsolidatedTradesProvider,
    B3MarketAgent,
    FixtureOHLCVProvider,
)
from agente_financeiro.core.contracts import TaskConstraints, TaskRequest
from agente_financeiro.core.enums import Domain
from agente_financeiro.orchestrator.models import AgentDescriptor
from agente_financeiro.orchestrator.registry import AgentRegistry
from agente_financeiro.orchestrator.service import OrchestratorService

CSV_FIELDS = [
    "trading_date",
    "status",
    "records_returned",
    "ticker",
    "isin",
    "segment",
    "opening_price",
    "minimum_price",
    "maximum_price",
    "trade_average_price",
    "last_price",
    "trade_quantity",
    "financial_instrument_quantity",
    "national_financial_volume",
    "source_payload_sha256",
    "source_id",
    "evidence_ids",
    "provenance_ids",
    "warning_codes",
    "error_type",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Executa coleta histórica diária da B3 BDI pelo agente B3."
    )
    parser.add_argument("--from", dest="date_from",
                        required=True, type=date.fromisoformat)
    parser.add_argument("--to", dest="date_to",
                        required=True, type=date.fromisoformat)
    parser.add_argument("--ticker", required=True)
    parser.add_argument("--isin", required=True)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/exports/b3_bdi_history"),
    )
    parser.add_argument(
        "--delay-seconds",
        type=float,
        default=1.0,
        help="Pausa entre consultas; padrão: 1 segundo.",
    )
    parser.add_argument(
        "--timeout-seconds",
        type=float,
        default=30.0,
        help="Timeout HTTP por consulta; padrão: 30 segundos.",
    )
    args = parser.parse_args()

    if args.date_from > args.date_to:
        parser.error("--from não pode ser posterior a --to.")
    if args.delay_seconds < 0:
        parser.error("--delay-seconds não pode ser negativo.")
    if args.timeout_seconds <= 0:
        parser.error("--timeout-seconds deve ser positivo.")

    args.ticker = args.ticker.strip().upper()
    args.isin = args.isin.strip().upper()
    return args


def calendar_dates(start: date, end: date):
    current = start
    while current <= end:
        yield current
        current += timedelta(days=1)


def build_service(
    provider: B3BDIConsolidatedTradesProvider,
) -> OrchestratorService:
    agent = B3MarketAgent(
        provider=FixtureOHLCVProvider(),
        bdi_provider=provider,
    )
    executor = B3AgentExecutor(agent)

    descriptor = AgentDescriptor(
        agent_id="b3.market",
        supported_domains=frozenset({Domain.B3}),
        supported_task_types=frozenset(
            {
                "b3.market.validate",
                B3_TASK_DERIVATIVES_SUMMARY,
            }
        ),
        enabled=True,
    )
    registry = AgentRegistry()
    registry.register(descriptor)

    return OrchestratorService(registry=registry, executor=executor)


def warning_codes(result: Any) -> list[str]:
    return [warning.code for warning in result.warnings]


def serialize_result(
    trading_date: date,
    result: Any,
    source_id: str,
) -> dict[str, Any]:
    payload = result.result or {}
    warnings = warning_codes(result)

    status_value = str(result.status.value).upper()
    if status_value == "SUCCESS":
        classification = "SUCCESS"
    elif status_value == "PARTIAL":
        classification = "NO_MATCH" if "B3_BDI_NO_MATCH" in warnings else "PARTIAL"
    elif status_value == "FAILED":
        classification = "FAILED"
    elif status_value == "REJECTED":
        classification = "REJECTED"
    else:
        classification = status_value

    return {
        "trading_date": trading_date.isoformat(),
        "status": classification,
        "records_returned": payload.get("records_returned", 0),
        "ticker": payload.get("ticker"),
        "isin": payload.get("isin"),
        "segment": payload.get("segment"),
        "opening_price": payload.get("opening_price"),
        "minimum_price": payload.get("minimum_price"),
        "maximum_price": payload.get("maximum_price"),
        "trade_average_price": payload.get("trade_average_price"),
        "last_price": payload.get("last_price"),
        "trade_quantity": payload.get("trade_quantity"),
        "financial_instrument_quantity": payload.get(
            "financial_instrument_quantity"
        ),
        "national_financial_volume": payload.get("national_financial_volume"),
        "source_payload_sha256": payload.get("source_payload_sha256"),
        "source_id": source_id,
        "evidence_ids": [str(item) for item in result.evidence_ids],
        "provenance_ids": [str(item) for item in result.provenance_ids],
        "warning_codes": warnings,
        "error_type": (
            result.warnings[0].details.get("error_type")
            if str(result.status.value).upper() == "FAILED" and result.warnings
            else None
        ),
        "task_id": str(result.task_id),
        "generated_at": result.generated_at.isoformat(),
        "data_quality": (
            result.sources[0].quality.value if result.sources else None
        ),
        "data_as_of": (
            result.data_as_of.isoformat() if result.data_as_of else None
        ),
        "warnings": [
            {
                "code": warning.code,
                "message": warning.message,
                "severity": warning.severity.value,
                "details": warning.details,
            }
            for warning in result.warnings
        ],
        "result": payload,
    }


def main() -> int:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    csv_path = args.output_dir / "b3_bdi_history.csv"
    json_path = args.output_dir / "b3_bdi_history.json"

    provider = B3BDIConsolidatedTradesProvider(
        timeout_seconds=args.timeout_seconds
    )
    service = build_service(provider)
    source_id = str(provider.metadata.source.source_id)
    evidence_id = str(provider.metadata.evidence.evidence_id)

    records: list[dict[str, Any]] = []
    dates = list(calendar_dates(args.date_from, args.date_to))
    started_at = datetime.now(UTC)

    print(f"Instrumento: {args.ticker} | ISIN: {args.isin}")
    print(f"Intervalo: {args.date_from} até {args.date_to}")
    print(f"Dias de calendário consultados: {len(dates)}")
    print(f"Source ID (estável nesta execução): {source_id}")
    print("Iniciando consultas seriais pela camada de orquestração...")

    try:
        for index, trading_date in enumerate(dates, start=1):
            request = TaskRequest(
                agent_id="b3.market",
                domain=Domain.B3,
                task_type=B3_TASK_DERIVATIVES_SUMMARY,
                parameters={
                    "trading_date": trading_date.isoformat(),
                    "ticker": args.ticker,
                    "isin": args.isin,
                },
                constraints=TaskConstraints(
                    date_from=trading_date,
                    date_to=trading_date,
                    read_only=True,
                ),
            )

            result = service.submit(request)
            record = serialize_result(trading_date, result, source_id)
            records.append(record)

            print(
                f"[{index}/{len(dates)}] {trading_date.isoformat()} "
                f"{record['status']} "
                f"records={record['records_returned']} "
                f"hash={record['source_payload_sha256'] or '-'}"
            )

            if index < len(dates) and args.delay_seconds:
                time_module.sleep(args.delay_seconds)
    finally:
        provider.close()

    finished_at = datetime.now(UTC)

    with csv_path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for record in records:
            row = {field: record.get(field) for field in CSV_FIELDS}
            for field in ("evidence_ids", "provenance_ids", "warning_codes"):
                row[field] = json.dumps(row[field], ensure_ascii=False)
            writer.writerow(row)

    counts = {
        status: sum(1 for item in records if item["status"] == status)
        for status in ("SUCCESS", "NO_MATCH", "PARTIAL", "FAILED", "REJECTED")
    }
    report = {
        "report_version": "1.0.0",
        "generated_at": finished_at.isoformat(),
        "started_at": started_at.isoformat(),
        "finished_at": finished_at.isoformat(),
        "duration_seconds": (finished_at - started_at).total_seconds(),
        "agent_id": "b3.market",
        "task_type": B3_TASK_DERIVATIVES_SUMMARY,
        "execution_path": (
            "TaskRequest -> OrchestratorService -> B3AgentExecutor "
            "-> B3MarketAgent -> B3BDIConsolidatedTradesProvider"
        ),
        "read_only": True,
        "instrument": {"ticker": args.ticker, "isin": args.isin},
        "requested_interval": {
            "from": args.date_from.isoformat(),
            "to": args.date_to.isoformat(),
            "calendar_days": len(dates),
        },
        "query_policy": {
            "mode": "serial",
            "delay_seconds": args.delay_seconds,
            "weekends_and_holidays": (
                "Consultados como dias de calendário; NO_MATCH não prova "
                "ausência de pregão nem ausência de negociação."
            ),
            "raw_payload_persisted": False,
        },
        "source": {
            "source_id": source_id,
            "evidence_id": evidence_id,
            "namespace": provider.metadata.source.namespace,
            "name": provider.metadata.source.name,
            "publisher": provider.metadata.source.publisher,
            "endpoint": str(provider.metadata.evidence.reference_uri),
            "table": "ConsolidatedTradesDerivatives",
        },
        "summary": {
            "queries": len(records),
            "counts_by_status": counts,
            "unique_payload_hashes": len(
                {
                    item["source_payload_sha256"]
                    for item in records
                    if item["source_payload_sha256"]
                }
            ),
        },
        "limitations": [
            "NO_MATCH não equivale a dia sem pregão ou ausência de negociação.",
            "A consulta BDI diária não fornece tape intradiário, agressor, "
            "Cumulative Delta, VWAP intradiário ou TWAP.",
            "Os campos numéricos permanecem sem unidade/escala inferida "
            "quando o contrato não as declara.",
            "trade_average_price não foi reinterpretado como VWAP intradiário.",
            "last_price não foi reinterpretado como fechamento OHLC.",
            "O payload bruto não é persistido; o SHA-256 identifica os bytes "
            "recebidos, mas não autentica sozinho a origem.",
        ],
        "records": records,
    }

    json_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, default=str) + "\n",
        encoding="utf-8",
    )

    print("\nColeta concluída.")
    print("Resumo:", json.dumps(counts, ensure_ascii=False))
    print(f"CSV:  {csv_path.resolve()}")
    print(f"JSON: {json_path.resolve()}")

    return 0 if counts["FAILED"] == 0 and counts["REJECTED"] == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
