"""Coleta BDI diária para seis vencimentos WIN com uma requisição por data.

A consulta baixa a tabela ConsolidatedTradesDerivatives uma vez por data e
extrai os seis instrumentos por correspondência exata de ticker + ISIN.

Este executor é uma ferramenta de validação de coleta em lote. Ele usa o
parser/normalizador já existente do provider BDI, mas ainda não passa cada
registro pelo OrchestratorService. Não envia ordens nem altera contas.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import time
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx

from agente_financeiro.agents.b3.bdi import (
    BDI_TABLE_API_URL,
    BDI_TRADES_TABLE,
    B3BDIConsolidatedTradesProvider,
    B3BDIQuery,
)
from agente_financeiro.core.enums import SourceTier
from agente_financeiro.core.evidence import (
    EvidenceRecord,
    EvidenceType,
    IngestionMethod,
    ProvenanceRecord,
    SourceReference,
)

SOURCE_NAMESPACE = uuid.UUID("cc70f6b6-6a53-4db4-b3f2-4c0a3f07d8d1")
CONTRACTS = (
    {"ticker": "WING26", "isin": "BRBMEFWIN3K1"},
    {"ticker": "WINJ26", "isin": "BRBMEFWIN3N5"},
    {"ticker": "WINM26", "isin": "BRBMEFWIN3O3"},
    {"ticker": "WINQ26", "isin": "BRBMEFWIN3P0"},
    {"ticker": "WINV26", "isin": "BRBMEFWIN3Q8"},
    {"ticker": "WINZ26", "isin": "BRBMEFWIN3R6"},
)
CSV_FIELDS = (
    "trading_date", "ticker", "isin", "status", "segment",
    "opening_price", "minimum_price", "maximum_price",
    "trade_average_price", "last_price", "trade_quantity",
    "financial_instrument_quantity", "national_financial_volume",
    "source_payload_sha256", "source_id", "evidence_id",
    "provenance_id", "received_at", "warning_code", "error_type", "error",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from", dest="date_from", type=date.fromisoformat,
                        default=date(2026, 1, 1))
    parser.add_argument("--to", dest="date_to", type=date.fromisoformat,
                        default=date(2026, 12, 28))
    parser.add_argument("--output-dir", type=Path,
                        default=Path("data/exports/b3_bdi_multi_contract_history"))
    parser.add_argument("--delay-seconds", type=float, default=1.0)
    parser.add_argument("--timeout-seconds", type=float, default=45.0)
    parser.add_argument("--max-days", type=int, default=370)
    args = parser.parse_args()
    if args.date_from > args.date_to:
        parser.error("--from não pode ser posterior a --to.")
    if args.delay_seconds < 0:
        parser.error("--delay-seconds não pode ser negativo.")
    if args.timeout_seconds <= 0:
        parser.error("--timeout-seconds deve ser positivo.")
    if (args.date_to - args.date_from).days + 1 > args.max_days:
        parser.error(f"Intervalo excede --max-days={args.max_days}.")
    return args


def dates_between(start: date, end: date):
    current = start
    while current <= end:
        yield current
        current += timedelta(days=1)


def stable_source_id() -> uuid.UUID:
    return uuid.uuid5(SOURCE_NAMESPACE, "b3-bdi-consolidated-trades-derivatives")


def fetch_payload(client: httpx.Client, trading_date: date) -> tuple[bytes, datetime]:
    body = bytearray()
    request_data = {
        "Name": BDI_TRADES_TABLE,
        "Date": trading_date.isoformat(),
        "FinalDate": trading_date.isoformat(),
    }
    with client.stream(
        "POST",
        BDI_TABLE_API_URL,
        json=request_data,
        headers={
            "Accept": "text/csv,application/zip,application/octet-stream,*/*",
            "User-Agent": "AGENTE-FINANCEIRO/1.0 (read-only research)",
        },
    ) as response:
        response.raise_for_status()
        content_length = response.headers.get("content-length")
        if content_length is not None:
            try:
                declared = int(content_length)
            except ValueError as exc:
                raise ValueError("Content-Length inválido na resposta BDI.") from exc
            if declared < 0 or declared > B3BDIConsolidatedTradesProvider.MAX_RESPONSE_BYTES:
                raise ValueError("Resposta BDI excede o limite configurado.")
        for chunk in response.iter_bytes(chunk_size=1024 * 1024):
            if not chunk:
                continue
            if len(body) + len(chunk) > B3BDIConsolidatedTradesProvider.MAX_RESPONSE_BYTES:
                raise ValueError("Resposta BDI excede o limite configurado.")
            body.extend(chunk)
    return bytes(body), datetime.now(UTC)


def make_evidence(
    source_id: uuid.UUID, trading_date: date, digest: str
) -> EvidenceRecord:
    return EvidenceRecord(
        source_id=source_id,
        evidence_type=EvidenceType.API_RESPONSE,
        title=f"B3 BDI ConsolidatedTradesDerivatives — {trading_date.isoformat()}",
        reference_uri=BDI_TABLE_API_URL,
        source_record_id=trading_date.isoformat(),
        content_sha256=digest,
        description="Resposta diária integral recebida da B3 BDI; hash dos bytes recebidos.",
    )


def serialize_trade(trade: Any, evidence_id: uuid.UUID,
                    provenance_id: uuid.UUID, source_id: uuid.UUID,
                    received_at: datetime) -> dict[str, Any]:
    return {
        "trading_date": trade.trading_date.isoformat(),
        "ticker": trade.ticker,
        "isin": trade.isin,
        "status": "SUCCESS",
        "segment": trade.segment,
        "opening_price": str(trade.opening_price) if trade.opening_price is not None else None,
        "minimum_price": str(trade.minimum_price) if trade.minimum_price is not None else None,
        "maximum_price": str(trade.maximum_price) if trade.maximum_price is not None else None,
        "trade_average_price": (
            str(trade.trade_average_price)
            if trade.trade_average_price is not None
            else None
        ),
        "last_price": str(trade.last_price) if trade.last_price is not None else None,
        "trade_quantity": trade.trade_quantity,
        "financial_instrument_quantity": trade.financial_instrument_quantity,
        "national_financial_volume": (
            str(trade.national_financial_volume)
            if trade.national_financial_volume is not None else None
        ),
        "source_payload_sha256": trade.source_payload_sha256,
        "source_id": str(source_id),
        "evidence_id": str(evidence_id),
        "provenance_id": str(provenance_id),
        "received_at": received_at.isoformat(),
        "warning_code": None,
    }


def main() -> int:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    source_id = stable_source_id()
    source = SourceReference(
        source_id=source_id,
        namespace="b3-bdi",
        name="B3 BDI Table API — ConsolidatedTradesDerivatives",
        publisher="B3 S.A. — Brasil, Bolsa, Balcão",
        tier=SourceTier.OFFICIAL,
        base_uri="https://arquivos.b3.com.br/",
        description="Tabela oficial BDI de negócios consolidados de derivativos.",
    )

    # O provider existente fornece o parser CSV/ZIP e a normalização de campos.
    parser_provider = B3BDIConsolidatedTradesProvider(timeout_seconds=args.timeout_seconds)
    records: list[dict[str, Any]] = []
    daily_audit: list[dict[str, Any]] = []
    counts = {
        contract["ticker"]: {"SUCCESS": 0, "NO_MATCH": 0, "FAILED": 0}
        for contract in CONTRACTS
    }
    started_at = datetime.now(UTC)
    dates = list(dates_between(args.date_from, args.date_to))

    try:
        with httpx.Client(timeout=args.timeout_seconds) as client:
            for index, trading_date in enumerate(dates, start=1):
                try:
                    raw, received_at = fetch_payload(client, trading_date)
                    digest = hashlib.sha256(raw).hexdigest()
                    rows = parser_provider._decode_csv(raw)
                    evidence = make_evidence(source_id, trading_date, digest)
                    provenance = ProvenanceRecord(
                        source_id=source_id,
                        evidence_ids=(evidence.evidence_id,),
                        ingestion_method=IngestionMethod.API,
                        received_at=received_at,
                        request_uri=BDI_TABLE_API_URL,
                        payload_sha256=digest,
                        transformation_name="b3_bdi_multi_contract_normalization",
                        transformation_version="1.0.0",
                    )
                    matched: set[str] = set()
                    for contract in CONTRACTS:
                        matches = [
                            row for row in rows
                            if parser_provider._header_value(
                                row, "Ticker symbol", "Ticker", "Codigo", "Código"
                            ) == contract["ticker"]
                            and parser_provider._header_value(row, "ISIN code", "ISIN")
                            == contract["isin"]
                        ]
                        if len(matches) > 1:
                            raise ValueError(
                                f"Mais de uma linha para {contract['ticker']} / {contract['isin']}."
                            )
                        if matches:
                            query = B3BDIQuery(
                                trading_date=trading_date,
                                ticker=contract["ticker"],
                                isin=contract["isin"],
                            )
                            trade = parser_provider._build_record(
                                matches[0], query=query, payload_sha256=digest
                            )
                            record = serialize_trade(
                                trade, evidence.evidence_id, provenance.provenance_id,
                                source_id, received_at
                            )
                            records.append(record)
                            counts[contract["ticker"]]["SUCCESS"] += 1
                            matched.add(contract["ticker"])
                        else:
                            counts[contract["ticker"]]["NO_MATCH"] += 1
                            records.append({
                                "trading_date": trading_date.isoformat(),
                                "ticker": contract["ticker"],
                                "isin": contract["isin"],
                                "status": "NO_MATCH",
                                "source_payload_sha256": digest,
                                "source_id": str(source_id),
                                "evidence_id": str(evidence.evidence_id),
                                "provenance_id": str(provenance.provenance_id),
                                "received_at": received_at.isoformat(),
                                "warning_code": "B3_BDI_NO_MATCH",
                            })
                    daily_audit.append({
                        "trading_date": trading_date.isoformat(),
                        "status": "SUCCESS",
                        "payload_sha256": digest,
                        "received_at": received_at.isoformat(),
                        "rows_in_payload": len(rows),
                        "matched_contracts": sorted(matched),
                        "evidence_id": str(evidence.evidence_id),
                        "provenance_id": str(provenance.provenance_id),
                    })
                    print(
                        f"[{index}/{len(dates)}] {trading_date} "
                        f"rows={len(rows)} matched={len(matched)}/6 sha256={digest}"
                    )
                except Exception as exc:
                    daily_audit.append({
                        "trading_date": trading_date.isoformat(),
                        "status": "FAILED",
                        "error_type": type(exc).__name__,
                        "error": str(exc)[:500],
                    })
                    for contract in CONTRACTS:
                        counts[contract["ticker"]]["FAILED"] += 1
                        records.append({
                            "trading_date": trading_date.isoformat(),
                            "ticker": contract["ticker"],
                            "isin": contract["isin"],
                            "status": "FAILED",
                            "warning_code": "B3_BDI_QUERY_FAILED",
                            "error_type": type(exc).__name__,
                            "error": str(exc)[:500],
                        })
                    print(
                        f"[{index}/{len(dates)}] {trading_date} FAILED "
                        f"{type(exc).__name__}: {exc}"
                    )
                if index < len(dates) and args.delay_seconds:
                    time.sleep(args.delay_seconds)
    finally:
        parser_provider.close()

    finished_at = datetime.now(UTC)
    csv_path = args.output_dir / "history_all_contracts.csv"
    json_path = args.output_dir / "history_all_contracts.json"
    manifest_path = args.output_dir / "manifest.json"
    with csv_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(records)

    for contract in CONTRACTS:
        ticker = contract["ticker"]
        contract_path = args.output_dir / f"{ticker}.csv"
        with contract_path.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(row for row in records if row["ticker"] == ticker)

    report = {
        "manifest_version": "1.0.0",
        "generated_at": finished_at.isoformat(),
        "started_at": started_at.isoformat(),
        "finished_at": finished_at.isoformat(),
        "read_only": True,
        "source": {
            "source_id": str(source_id),
            "namespace": source.namespace,
            "name": source.name,
            "publisher": source.publisher,
            "endpoint": BDI_TABLE_API_URL,
            "table": BDI_TRADES_TABLE,
        },
        "query": {
            "from": args.date_from.isoformat(),
            "to": args.date_to.isoformat(),
            "calendar_days": len(dates),
            "requests_expected": len(dates),
            "requests_made": len(daily_audit),
            "requests_per_calendar_day": 1,
        },
        "contracts": list(CONTRACTS),
        "counts_by_contract": counts,
        "limitations": [
            "NO_MATCH não comprova ausência de pregão nem ausência de negociação.",
            (
                "ISINs são correspondências configuradas e devem ser confirmadas "
                "no cadastro B3 por data."
            ),
            (
                "Payload bruto não é persistido; SHA-256 identifica os bytes recebidos, "
                "mas não autentica sozinho a origem."
            ),
            (
                "A consulta em lote não percorre o OrchestratorService; é um executor "
                "de validação de aquisição."
            ),
            (
                "Campos EOD não representam tape intradiário, agressor, Cumulative Delta, "
                "VWAP intradiário ou TWAP."
            ),
        ],
        "daily_audit": daily_audit,
        "records": records,
    }
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    manifest = {key: value for key, value in report.items() if key != "records"}
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    total_failed = sum(item["status"] == "FAILED" for item in daily_audit)
    print("\nColeta concluída.")
    print(json.dumps(counts, ensure_ascii=False, indent=2))
    print(f"CSV: {csv_path.resolve()}")
    print(f"JSON: {json_path.resolve()}")
    print(f"Manifesto: {manifest_path.resolve()}")
    return 0 if total_failed == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
