"""Executa uma consulta real BDI através do agente e do orquestrador."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date

from agente_financeiro.agents.b3 import (
    B3_AGENT_ID,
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


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Executa o Agente B3 através do orquestrador."
    )
    parser.add_argument("--date", default="2026-12-23")
    parser.add_argument("--ticker", default="WING27")
    parser.add_argument("--isin", default="BRBMEFWIN3Z9")
    args = parser.parse_args()

    try:
        trading_date = date.fromisoformat(args.date)

        constraints = TaskConstraints(
            date_from=trading_date,
            date_to=trading_date,
            read_only=True,
        )

        request = TaskRequest(
            agent_id=B3_AGENT_ID,
            domain=Domain.B3,
            task_type=B3_TASK_DERIVATIVES_SUMMARY,
            parameters={
                "trading_date": trading_date.isoformat(),
                "ticker": args.ticker,
                "isin": args.isin,
            },
            constraints=constraints,
        )

    except ValueError as exc:
        print(f"Parâmetros inválidos: {exc}", file=sys.stderr)
        return 2

    provider = B3BDIConsolidatedTradesProvider()

    try:
        agent = B3MarketAgent(
            provider=FixtureOHLCVProvider(),
            bdi_provider=provider,
        )

        executor = B3AgentExecutor(agent)

        descriptor = AgentDescriptor(
            agent_id=B3_AGENT_ID,
            supported_domains=frozenset({Domain.B3}),
            supported_task_types=frozenset({
                B3_TASK_DERIVATIVES_SUMMARY,
            }),
            enabled=True,
        )

        registry = AgentRegistry()
        registry.register(descriptor)

        orchestrator = OrchestratorService(
            registry=registry,
            executor=executor,
        )

        print("=" * 72)
        print("AGENTE DE MERCADO B3 — EXECUÇÃO REAL")
        print("=" * 72)
        print(f"Data solicitada: {trading_date}")
        print(f"Ticker: {args.ticker}")
        print(f"ISIN: {args.isin}")
        print("Rota: TaskRequest -> Orchestrator -> B3AgentExecutor")
        print("Fonte: B3 BDI Table API")
        print("Modo: somente leitura")

        result = orchestrator.submit(request)

        print("\nRESULTADO ESTRUTURADO")
        print(json.dumps(
            result.model_dump(mode="json"),
            ensure_ascii=False,
            indent=2,
        ))

        print("\nESTADO FINAL:", result.status.value)

        if result.status.value == "success":
            return 0
        if result.status.value == "partial":
            return 3
        if result.status.value == "rejected":
            return 4
        return 1

    except Exception as exc:
        print(
            f"\nERRO DE EXECUÇÃO: {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        return 1

    finally:
        provider.close()


if __name__ == "__main__":
    raise SystemExit(main())
