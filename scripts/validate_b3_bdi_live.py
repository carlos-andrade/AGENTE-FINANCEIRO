
"""Validação real do provider BDI contra a API da B3."""

from __future__ import annotations

import argparse
import sys
from datetime import date

from agente_financeiro.agents.b3.bdi import (
    B3BDIQuery,
    B3BDIConsolidatedTradesProvider,
)

DEFAULT_DATE = "2026-12-23"
DEFAULT_TICKER = "WING27"
DEFAULT_ISIN = "BRBMEFWIN3Z9"


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Valida o provider BDI contra a API oficial da B3."
    )
    parser.add_argument("--date", default=DEFAULT_DATE)
    parser.add_argument("--ticker", default=DEFAULT_TICKER)
    parser.add_argument("--isin", default=DEFAULT_ISIN)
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
        print("VALIDAÇÃO REAL DO PROVIDER BDI")
        print(f"Pregão: {query.trading_date}")
        print(f"Ticker: {query.ticker}")
        print(f"ISIN: {query.isin}")
        print(f"Tabela: ConsolidatedTradesDerivatives")

        trade = provider.get_consolidated_trade(query)

        if trade is None:
            print("\nRESPOSTA VÁLIDA: nenhum registro encontrado.")
            print("A resposta foi interpretada sem erro de schema.")
            print("O caminho positivo ainda não foi validado.")
            return 3

        print("\nREGISTRO REAL ENCONTRADO")
        print(f"Ticker: {trade.ticker}")
        print(f"ISIN: {trade.isin}")
        print(f"Pregão: {trade.trading_date}")
        print(f"Segmento: {trade.segment}")
        print(f"Abertura: {trade.opening_price}")
        print(f"Mínima: {trade.minimum_price}")
        print(f"Máxima: {trade.maximum_price}")
        print(f"Preço médio BDI: {trade.trade_average_price}")
        print(f"Último preço: {trade.last_price}")
        print(f"Quantidade de negócios: {trade.trade_quantity}")
        print(
            "Quantidade de instrumentos: "
            f"{trade.financial_instrument_quantity}"
        )
        print(
            "Volume financeiro nacional: "
            f"{trade.national_financial_volume}"
        )
        print(f"SHA-256: {trade.source_payload_sha256}")

        print("\nCAMINHO POSITIVO VALIDADO.")
        return 0

    except Exception as exc:
        print(
            f"\nFALHA: {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        return 1

    finally:
        provider.close()


if __name__ == "__main__":
    raise SystemExit(main())
