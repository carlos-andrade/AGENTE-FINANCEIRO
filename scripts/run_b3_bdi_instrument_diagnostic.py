"""Diagnóstico dos instrumentos retornados pela B3 BDI em datas selecionadas.

Faz uma requisição por data, lista os pares ticker/ISIN efetivamente presentes
no payload e compara separadamente ticker e ISIN com o universo configurado.
Não altera dados, não envia ordens e não persiste payload bruto.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import httpx

from agente_financeiro.agents.b3.bdi import (
    BDI_TABLE_API_URL,
    BDI_TRADES_TABLE,
    B3BDIConsolidatedTradesProvider,
)

TARGETS = (
    {"ticker": "WING26", "isin": "BRBMEFWIN3K1"},
    {"ticker": "WINJ26", "isin": "BRBMEFWIN3N5"},
    {"ticker": "WINM26", "isin": "BRBMEFWIN3O3"},
    {"ticker": "WINQ26", "isin": "BRBMEFWIN3P0"},
    {"ticker": "WINV26", "isin": "BRBMEFWIN3Q8"},
    {"ticker": "WINZ26", "isin": "BRBMEFWIN3R6"},
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dates",
        nargs="+",
        type=date.fromisoformat,
        default=[
            date(2026, 12, 21),
            date(2026, 12, 22),
            date(2026, 12, 23),
        ],
        help="Datas ISO YYYY-MM-DD. Padrão: 21, 22 e 23/12/2026.",
    )
    parser.add_argument("--delay-seconds", type=float, default=2.0)
    parser.add_argument("--timeout-seconds", type=float, default=45.0)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/exports/b3_bdi_instrument_diagnostic"),
    )
    args = parser.parse_args()
    if args.delay_seconds < 0:
        parser.error("--delay-seconds não pode ser negativo.")
    if args.timeout_seconds <= 0:
        parser.error("--timeout-seconds deve ser positivo.")
    if not args.dates:
        parser.error("Informe ao menos uma data.")
    if len(set(args.dates)) != len(args.dates):
        parser.error("Datas duplicadas não são permitidas.")
    return args


def fetch_payload(
    client: httpx.Client, trading_date: date
) -> tuple[bytes, datetime]:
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
            if (
                declared < 0
                or declared > B3BDIConsolidatedTradesProvider.MAX_RESPONSE_BYTES
            ):
                raise ValueError("Resposta BDI excede o limite configurado.")
        for chunk in response.iter_bytes(chunk_size=1024 * 1024):
            if not chunk:
                continue
            if (
                len(body) + len(chunk)
                > B3BDIConsolidatedTradesProvider.MAX_RESPONSE_BYTES
            ):
                raise ValueError("Resposta BDI excede o limite configurado.")
            body.extend(chunk)
    return bytes(body), datetime.now(UTC)


def normalized_value(row: dict[str, str], *headers: str) -> str:
    return (
        B3BDIConsolidatedTradesProvider._header_value(row, *headers) or ""
    ).strip().upper()


def inspect_rows(rows: list[dict[str, str]]) -> dict[str, Any]:
    pair_counts: Counter[tuple[str, str]] = Counter()
    ticker_counts: Counter[str] = Counter()
    isin_counts: Counter[str] = Counter()
    header_names = sorted(
        {str(key).strip() for row in rows for key in row if key is not None}
    )

    for row in rows:
        ticker = normalized_value(
            row, "Ticker symbol", "Ticker", "Codigo", "Código"
        )
        isin = normalized_value(row, "ISIN code", "ISIN")
        if ticker or isin:
            pair_counts[(ticker, isin)] += 1
        if ticker:
            ticker_counts[ticker] += 1
        if isin:
            isin_counts[isin] += 1

    targets = []
    for target in TARGETS:
        ticker = target["ticker"]
        isin = target["isin"]
        exact = pair_counts.get((ticker, isin), 0)
        by_ticker = ticker_counts.get(ticker, 0)
        by_isin = isin_counts.get(isin, 0)
        targets.append(
            {
                "ticker": ticker,
                "configured_isin": isin,
                "exact_pair_rows": exact,
                "ticker_rows_any_isin": by_ticker,
                "isin_rows_any_ticker": by_isin,
                "observed_isins_for_ticker": sorted(
                    observed_isin
                    for observed_ticker, observed_isin in pair_counts
                    if observed_ticker == ticker and observed_isin
                ),
                "observed_tickers_for_isin": sorted(
                    observed_ticker
                    for observed_ticker, observed_isin in pair_counts
                    if observed_isin == isin and observed_ticker
                ),
            }
        )

    instruments = [
        {"ticker": ticker, "isin": isin, "rows": count}
        for (ticker, isin), count in sorted(pair_counts.items())
    ]
    return {
        "rows_in_payload": len(rows),
        "header_names": header_names,
        "distinct_ticker_count": len(ticker_counts),
        "distinct_isin_count": len(isin_counts),
        "distinct_ticker_isin_pairs": len(pair_counts),
        "instruments": instruments,
        "target_comparison": targets,
    }


def main() -> int:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    provider = B3BDIConsolidatedTradesProvider(
        timeout_seconds=args.timeout_seconds
    )
    reports: list[dict[str, Any]] = []
    print("Diagnóstico B3 BDI — descoberta de instrumentos")
    print(f"Endpoint: {BDI_TABLE_API_URL}")
    print(f"Tabela: {BDI_TRADES_TABLE}")
    print(f"Datas: {', '.join(item.isoformat() for item in args.dates)}")
    try:
        with httpx.Client(timeout=args.timeout_seconds) as client:
            for index, trading_date in enumerate(args.dates, start=1):
                try:
                    raw, received_at = fetch_payload(client, trading_date)
                    import hashlib

                    digest = hashlib.sha256(raw).hexdigest()
                    rows = provider._decode_csv(raw)
                    inspected = inspect_rows(rows)
                    content_status = (
                        "CONTENT_SUCCESS" if rows else "EMPTY_RESPONSE"
                    )
                    report = {
                        "trading_date": trading_date.isoformat(),
                        "transport_status": "TRANSPORT_SUCCESS",
                        "content_status": content_status,
                        "status": content_status,
                        "received_at": received_at.isoformat(),
                        "payload_sha256": digest,
                        **inspected,
                    }
                    reports.append(report)
                    print(
                        f"\n[{index}/{len(args.dates)}] {trading_date} "
                        f"rows={len(rows)} "
                        f"instruments={inspected['distinct_ticker_isin_pairs']} "
                        f"sha256={digest}"
                    )
                    print("Correspondência dos contratos configurados:")
                    for item in inspected["target_comparison"]:
                        print(
                            f"  {item['ticker']}: exact={item['exact_pair_rows']} "
                            f"ticker_only={item['ticker_rows_any_isin']} "
                            f"isin_only={item['isin_rows_any_ticker']} "
                            f"observed_isins={item['observed_isins_for_ticker']}"
                        )
                    print("Primeiros 30 pares ticker/ISIN encontrados:")
                    for instrument in inspected["instruments"][:30]:
                        print(
                            f"  {instrument['ticker'] or '<SEM TICKER>'} | "
                            f"{instrument['isin'] or '<SEM ISIN>'} | "
                            f"rows={instrument['rows']}"
                        )
                except Exception as exc:
                    reports.append(
                        {
                            "trading_date": trading_date.isoformat(),
                            "status": "FAILED",
                            "error_type": type(exc).__name__,
                            "error": str(exc)[:500],
                        }
                    )
                    print(
                        f"\n[{index}/{len(args.dates)}] {trading_date} "
                        f"FAILED {type(exc).__name__}: {exc}"
                    )
                if index < len(args.dates) and args.delay_seconds:
                    time.sleep(args.delay_seconds)
    finally:
        provider.close()

    output = {
        "generated_at": datetime.now(UTC).isoformat(),
        "endpoint": BDI_TABLE_API_URL,
        "table": BDI_TRADES_TABLE,
        "configured_targets": list(TARGETS),
        "reports": reports,
        "limitations": [
            "Diagnóstico identifica apenas os pares presentes no payload recebido.",
            "Ticker ou ISIN isolado não certifica a identidade do instrumento.",
            "NO_MATCH não comprova ausência de pregão nem ausência de negociação.",
            "Payload bruto não é persistido; SHA-256 identifica os bytes recebidos.",
        ],
    }
    output_path = args.output_dir / "instrument_diagnostic.json"
    output_path.write_text(
        json.dumps(output, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"\nRelatório JSON: {output_path.resolve()}")
    return 0 if all(item["status"] == "SUCCESS" for item in reports) else 2


if __name__ == "__main__":
    sys.exit(main())
