
"""Validação manual, somente leitura, do provider BDI contra a API B3."""

from __future__ import annotations

import argparse
import sys
from datetime import date
from decimal import Decimal

from agente_financeiro.agents.b3.bdi import (
    B3BDIQuery,
    B3BDIConsolidatedTradesProvider,
)


def format_value(value: Decimal | int | None) -> str:
    return "não informado" if value is None else str(value)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Valida o provider BDI contra a API oficial da B3."
    )
    parser.add_argument("--date", default="2026-11-25")
    parser.add_argument("--ticker", default="WINZ26")
    parser.add_argument("--isin", default="BRBMEFWIN3R6")
    args = parser.parse_args()

    try:
        query = B3BDIQuery(
            trading_date=date.fromisoformat(args.date),
            ticker=args.ticker,
            isin=args.isin,
        )
    except ValueError as exc:
        print(f"Parâmetros inválidos: {exc}", file=sys.stderr)
        return 2

    provider = B3BDIConsolidatedTradesProvider()

    try:
        print("Consultando a B3 BDI Table API...")
        print(f"Pregão: {query.trading_date}")
        print(f"Ticker: {query.ticker}")
        print(f"ISIN: {query.isin}")

        trade = provider.get_consolidated_trade(query)

        if trade is None:
            print(
                "\nCONSULTA CONCLUÍDA: nenhum registro exato "
                "foi retornado para ticker/ISIN/data."
            )
            print(
                "Isso não comprova ausência de negociação. "
                "Verifique a disponibilidade da tabela e os parâmetros."
            )
            return 3

        print("\nREGISTRO ENCONTRADO")
        print(f"Ticker: {trade.ticker}")
        print(f"ISIN: {trade.isin}")
        print(f"Pregão: {trade.trading_date}")
        print(f"Segmento: {trade.segment or 'não informado'}")
        print(f"Preço de abertura: {format_value(trade.opening_price)}")
        print(f"Preço mínimo: {format_value(trade.minimum_price)}")
        print(f"Preço máximo: {format_value(trade.maximum_price)}")
        print(
            "Preço médio informado pela BDI: "
            f"{format_value(trade.trade_average_price)}"
        )
        print(f"Último preço: {format_value(trade.last_price)}")
        print(f"Quantidade de negócios: {format_value(trade.trade_quantity)}")
        print(
            "Quantidade de instrumentos: "
            f"{format_value(trade.financial_instrument_quantity)}"
        )
        print(
            "Volume financeiro nacional: "
            f"{format_value(trade.national_financial_volume)}"
        )
        print(f"SHA-256 do payload: {trade.source_payload_sha256}")
        print(f"Endpoint: {trade.source_endpoint}")
        print(f"Tabela: {trade.table_name}")
        print("\nVALIDAÇÃO CONCLUÍDA: registro real recebido e normalizado.")

        return 0

    except Exception as exc:
        print(
            f"\nFALHA NA CONSULTA BDI: {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        return 1

    finally:
        provider.close()


if __name__ == "__main__":
    raise SystemExit(main())
