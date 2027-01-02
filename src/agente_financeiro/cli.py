"""Interface de linha de comando do AGENTE FINANCEIRO."""

import argparse
import importlib.metadata
import logging
import os
import sys
from collections.abc import Sequence
from datetime import date
from logging.handlers import RotatingFileHandler
from pathlib import Path

from agente_financeiro import __version__
from agente_financeiro.agents.b3.brapi import (
    BRAPI_RANGES,
    BrapiOHLCVProvider,
    BrapiOHLCVProviderError,
)
from agente_financeiro.agents.b3.instruments.contracts import B3InstrumentClass
from agente_financeiro.agents.b3.market_summary.service import (
    B3DailyMarketSummaryResult,
    B3DailySummaryStatus,
)
from agente_financeiro.application.application_service import ApplicationService
from agente_financeiro.core.contracts import (
    ContractWarning,
    TaskResult,
    TaskStatus,
)
from agente_financeiro.core.enums import Domain
from agente_financeiro.presentation import (
    print_b3_result_table,
    print_key_value_table,
    print_provenance_table,
    print_table,
    print_task_table,
    print_warnings_table,
)
from agente_financeiro.runtime import (
    build_b3_demo_request,
    build_b3_history_request,
    build_runtime,
)

LOGGER = logging.getLogger("agente_financeiro")

SUPPORTED_DAILY_CLASSES = (
    "equity",
    "etf",
    "real_estate_fund",
    "bdr",
)


def _resource_root() -> Path:
    """Localiza os recursos da aplicação no código-fonte ou executável."""

    if getattr(sys, "frozen", False):
        bundle_directory = getattr(sys, "_MEIPASS", None)
        if bundle_directory:
            return Path(bundle_directory)

    return Path(__file__).resolve().parents[2]


def _log_directory() -> Path:
    """Define um diretório de logs gravável pelo usuário."""

    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        return Path(local_app_data) / "AGENTE-FINANCEIRO" / "logs"

    return Path.home() / ".agente-financeiro" / "logs"


def _configure_logging() -> None:
    """Configura log rotativo sem impedir a inicialização do aplicativo."""

    if LOGGER.handlers:
        return

    try:
        log_directory = _log_directory()
        log_directory.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(
            log_directory / "agente-financeiro.log",
            maxBytes=2_000_000,
            backupCount=5,
            encoding="utf-8",
        )
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
            )
        )
        LOGGER.addHandler(handler)
        LOGGER.setLevel(logging.INFO)
    except OSError as exc:
        print(
            "AVISO: não foi possível inicializar os logs: "
            f"{type(exc).__name__}.",
            file=sys.stderr,
        )


def _print_warning(warning: ContractWarning) -> None:
    """Exibe uma advertência individual."""

    print_warnings_table((warning,))


def _print_task_summary(result: TaskResult) -> None:
    """Exibe a identificação estruturada de uma execução."""

    print_task_table(result)


def _print_execution_diagnostics(result: TaskResult) -> None:
    """Exibe advertências e referências de rastreabilidade."""

    print_warnings_table(result.warnings)
    print_provenance_table(result)


def run_doctor() -> int:
    """Executa verificações básicas do ambiente e da composição."""

    print("\n=== DIAGNÓSTICO DO AGENTE FINANCEIRO ===")
    checks: list[tuple[str, bool, str]] = []
    python_supported = sys.version_info >= (3, 12) and sys.version_info < (3, 14)
    checks.append(("Versão do Python", python_supported, sys.version.split()[0]))

    resource_root = _resource_root()
    for relative_path in (
        Path("config") / "settings.yaml",
        Path("config") / "sources.yaml",
    ):
        full_path = resource_root / relative_path
        file_exists = full_path.is_file()
        checks.append(
            (
                str(relative_path),
                file_exists,
                "arquivo encontrado" if file_exists else "arquivo ausente",
            )
        )

    try:
        runtime = build_runtime()
        registered_agents = runtime.registry.list_agents()
        runtime_valid = (
            len(registered_agents) == 1
            and registered_agents[0].agent_id == "b3.market"
        )
        checks.append(
            (
                "Composição do runtime B3",
                runtime_valid,
                f"{len(registered_agents)} agente(s) registrado(s)",
            )
        )
    except Exception as exc:
        checks.append(
            (
                "Composição do runtime B3",
                False,
                f"falha: {type(exc).__name__}",
            )
        )
        LOGGER.exception("Falha ao verificar a composição do runtime.")

    print_table(
        title="VERIFICAÇÕES DO AMBIENTE",
        headers=("STATUS", "VERIFICAÇÃO", "DETALHE"),
        rows=[
            ("OK" if successful else "FALHA", description, detail)
            for description, successful, detail in checks
        ],
    )

    try:
        pyinstaller_version = importlib.metadata.version("pyinstaller")
        print(f"\n[INFO] PyInstaller: {pyinstaller_version}")
    except importlib.metadata.PackageNotFoundError:
        print(
            "\n[INFO] PyInstaller não instalado. "
            "Necessário somente para construir o executável."
        )

    if all(successful for _, successful, _ in checks):
        print("\nDiagnóstico concluído sem falhas.")
        print("Este diagnóstico não representa homologação de fontes externas.")
        return 0

    print("\nDiagnóstico concluído com falhas.")
    return 1


def run_agents() -> int:
    """Exibe somente os agentes realmente registrados."""

    print("\n=== AGENTES REGISTRADOS ===")
    runtime = build_runtime()
    agents = runtime.registry.list_agents()

    if not agents:
        print("Nenhum agente registrado.")
        return 0

    rows = []
    for agent in agents:
        domains = sorted(domain.value for domain in agent.supported_domains)
        task_types = sorted(agent.supported_task_types)
        rows.append(
            (
                agent.agent_id,
                "Sim" if agent.enabled else "Não",
                ", ".join(domains),
                ", ".join(task_types),
            )
        )

    print_table(
        title="AGENTES OPERACIONAIS",
        headers=("IDENTIFICADOR", "HABILITADO", "DOMÍNIOS", "TIPOS DE TAREFA"),
        rows=rows,
    )

    implemented_domains = {
        domain for agent in agents for domain in agent.supported_domains
    }
    planned_domains = {
        Domain.B3,
        Domain.INTERNATIONAL,
        Domain.MACRO,
        Domain.CRYPTO,
    }
    pending_domains = sorted(
        domain.value for domain in planned_domains - implemented_domains
    )
    if pending_domains:
        print("\nDomínios sem agente operacional nesta composição:")
        for domain in pending_domains:
            print(f"- {domain}")

    return 0


def run_b3_demo() -> int:
    """Executa o fluxo B3 utilizando exclusivamente dados sintéticos."""

    print("\n=== DEMONSTRAÇÃO DO AGENTE B3 ===")
    print("ATENÇÃO: TODOS OS DADOS DESTA EXECUÇÃO SÃO SINTÉTICOS.")
    print("NÃO UTILIZE ESTES VALORES PARA DECISÕES DE INVESTIMENTO.\n")
    runtime = build_runtime()
    request = build_b3_demo_request()
    result = runtime.orchestrator.submit(request)
    _print_task_summary(result)

    if result.status != TaskStatus.SUCCESS:
        print("\nA demonstração não foi concluída com sucesso.")
        _print_execution_diagnostics(result)
        LOGGER.error("Demonstração B3 encerrada com status %s.", result.status.value)
        return 1

    if result.result is None or result.result.get("is_synthetic") is not True:
        print("\nFALHA DE INTEGRIDADE: a origem sintética não foi confirmada.")
        LOGGER.error("Resultado B3 sem confirmação de origem sintética.")
        return 1

    print("\n=== RESULTADO SINTÉTICO ===")
    print_b3_result_table(result)
    _print_execution_diagnostics(result)
    LOGGER.info(
        "Demonstração B3 concluída. task_id=%s records=%s synthetic=true",
        result.task_id,
        result.result["records_returned"],
    )
    print("\nDemonstração concluída.")
    print("Origem confirmada: fixture interna sintética.")
    return 0


def run_b3_history(symbol: str, history_range: str = "1y") -> int:
    """Consulta histórico diário real pela API brapi."""

    print("\n=== CONSULTA HISTÓRICA B3 — BRAPI ===")
    print("Fonte: brapi.dev")
    print("Classificação: fonte pública secundária.")
    print("Esta consulta não representa conexão oficial da B3.\n")
    provider: BrapiOHLCVProvider | None = None

    try:
        provider = BrapiOHLCVProvider(range=history_range)
        source_metadata = provider.metadata
        runtime = build_runtime(provider=provider)
        request = build_b3_history_request(symbol)
        result = runtime.orchestrator.submit(request)
    except BrapiOHLCVProviderError as exc:
        print(f"\nERRO BRAPI: {type(exc).__name__}: {exc}")
        if exc.status_code is not None:
            print(f"HTTP status: {exc.status_code}")
        LOGGER.error(
            "Falha na inicialização ou consulta brapi: %s",
            type(exc).__name__,
        )
        return 1
    finally:
        if provider is not None:
            provider.close()

    _print_task_summary(result)
    print_warnings_table(result.warnings)
    if result.result is None:
        print("\nA consulta não produziu um resultado utilizável.")
        LOGGER.error(
            "Consulta histórica sem resultado. task_id=%s status=%s",
            result.task_id,
            result.status.value,
        )
        return 1

    print("\n=== RESULTADO DA CONSULTA ===")
    print_b3_result_table(result)
    print("\n=== RASTREABILIDADE ===")
    print_key_value_table(
        "IDENTIFICAÇÃO DA FONTE",
        {
            "Fonte": source_metadata.source.publisher,
            "Classificação": source_metadata.source.tier,
            "Namespace": source_metadata.source.namespace,
            "Evidências": len(result.evidence_ids),
            "Proveniências": len(result.provenance_ids),
        },
    )
    print_provenance_table(result)

    if result.status != TaskStatus.SUCCESS:
        print("\nA consulta não foi concluída integralmente.")
        LOGGER.error(
            "Consulta histórica encerrada sem sucesso. "
            "task_id=%s status=%s",
            result.task_id,
            result.status.value,
        )
        return 1

    required_fields = (
        "source_request_uri",
        "source_payload_sha256",
        "source_received_at",
        "price_basis",
        "provider_interval",
    )
    missing_fields = [
        field for field in required_fields if not result.result.get(field)
    ]
    payload_hash = result.result.get("source_payload_sha256")
    valid_hash = (
        isinstance(payload_hash, str)
        and len(payload_hash) == 64
        and all(character in "0123456789abcdef" for character in payload_hash)
    )
    source_identity_valid = (
        bool(result.sources)
        and result.sources[0].source_id == source_metadata.source.source_id
    )
    integrity_valid = (
        result.result.get("data_origin") == source_metadata.source.namespace
        and result.result.get("is_synthetic") is False
        and not missing_fields
        and valid_hash
        and source_identity_valid
        and bool(result.evidence_ids)
        and bool(result.provenance_ids)
    )

    if not integrity_valid:
        print("\nFALHA DE INTEGRIDADE DA CONSULTA.")
        if missing_fields:
            print("Metadados ausentes: " + ", ".join(missing_fields))
        if not valid_hash:
            print("Hash SHA-256 ausente ou inválido.")
        if not source_identity_valid:
            print("Identidade da fonte não confirmada.")
        if not result.evidence_ids:
            print("Nenhuma evidência foi registrada.")
        if not result.provenance_ids:
            print("Nenhuma proveniência foi registrada.")
        LOGGER.error(
            "Consulta brapi sem integridade confirmada. task_id=%s",
            result.task_id,
        )
        return 1

    LOGGER.info(
        "Consulta histórica brapi concluída. task_id=%s symbol=%s records=%s",
        result.task_id,
        result.result["symbol"],
        result.result["records_returned"],
    )
    print("\nConsulta histórica concluída.")
    print("Origem confirmada: brapi.dev.")
    print("Hash da resposta e proveniência registrados.")
    return 0


def _print_daily_summary_result(result: B3DailyMarketSummaryResult) -> None:
    """Apresenta resumo, reconciliação, falhas e proveniência."""

    print("\n=== RESUMO DIÁRIO B3 ===")
    print_key_value_table(
        "IDENTIFICAÇÃO",
        {
            "Símbolo": result.instrument.symbol,
            "Classe": result.instrument.instrument_class.value,
            "ISIN": result.instrument.isin or "Não informado",
            "Data do pregão": result.trading_date.isoformat(),
            "Status": result.status.value.upper(),
        },
    )

    if result.summary is None:
        print("\nNenhum resumo consolidado disponível.")
    else:
        summary = result.summary
        metrics = {
            "Abertura": summary.opening_price,
            "Máxima": summary.high_price,
            "Mínima": summary.low_price,
            "Fechamento": summary.closing_price,
            "Fechamento anterior": summary.previous_close,
            "Variação (%)": summary.variation_pct,
            "Amplitude": summary.amplitude,
            "Amplitude (%)": summary.amplitude_pct,
            "Volume financeiro": summary.financial_volume,
            "Quantidade negociada": summary.traded_quantity,
            "Número de negócios": summary.trade_count,
        }
        print_key_value_table(
            "MÉTRICAS DO PREGÃO",
            {
                name: str(value) if value is not None else "Não disponível"
                for name, value in metrics.items()
            },
        )

    reconciliation = result.reconciliation
    print("\n=== MÉTRICAS CONSOLIDADAS ===")
    if reconciliation.consolidated:
        print_table(
            title="RECONCILIAÇÃO",
            headers=("MÉTRICA", "VALOR", "UNIDADE", "FONTES"),
            rows=[
                (
                    item.metric_name.value,
                    str(item.value),
                    item.unit,
                    ", ".join(
                        observation.source.source_name
                        for observation in item.sources
                    ),
                )
                for item in reconciliation.consolidated
            ],
        )
    else:
        print("Nenhuma métrica foi consolidada.")

    print("\n=== CONFLITOS ===")
    if reconciliation.conflicts:
        print_table(
            title="MÉTRICAS DIVERGENTES",
            headers=("MÉTRICA", "MOTIVO", "OBSERVAÇÕES"),
            rows=[
                (
                    conflict.metric_name.value,
                    conflict.reason,
                    " | ".join(
                        f"{observation.source.source_name}: "
                        f"{observation.value} {observation.unit}"
                        for observation in conflict.observations
                    ),
                )
                for conflict in reconciliation.conflicts
            ],
        )
    else:
        print("Nenhum conflito identificado.")

    if reconciliation.missing_metrics:
        print("\nMétricas ausentes na reconciliação:")
        for metric in reconciliation.missing_metrics:
            print(f"- {metric.value}")

    for heading, values in (
        ("Métricas ausentes no resumo", result.missing_summary_metrics),
        ("Métricas sem cobertura de proveniência", result.missing_source_coverage),
    ):
        if values:
            print(f"\n{heading}:")
            for value in values:
                print(f"- {value}")

    print("\n=== FALHAS DOS PROVIDERS ===")
    if result.provider_failures:
        for failure in result.provider_failures:
            print(f"- {failure.provider_name}: {failure.error_type}")
    else:
        print("Nenhuma falha registrada.")

    print("\n=== EVIDÊNCIAS E PROVENIÊNCIA ===")
    sources = result.summary.metric_sources if result.summary is not None else ()
    if sources:
        print_table(
            title="FONTES DAS MÉTRICAS",
            headers=(
                "MÉTRICA",
                "FONTE",
                "NAMESPACE",
                "EVIDÊNCIA",
                "PROVENIÊNCIA",
                "SHA-256",
            ),
            rows=[
                (
                    source.metric_name,
                    source.source_name,
                    source.source_namespace,
                    source.evidence_id or "Não disponível",
                    source.provenance_id or "Não disponível",
                    source.payload_sha256 or "Não disponível",
                )
                for source in sources
            ],
        )
    else:
        print("Nenhuma referência de fonte disponível.")

    if result.warnings:
        print("\n=== ADVERTÊNCIAS ===")
        for warning in result.warnings:
            print(f"- {warning}")


def run_b3_daily_market_summary(
    *,
    symbol: str,
    instrument_class: str,
    trading_date: str,
    isin: str,
) -> int:
    """Consulta resumo diário multifonte por meio da camada de aplicação."""

    print("\n=== CONSULTA DIÁRIA MULTIFONTE B3 ===")
    try:
        parsed_date = date.fromisoformat(trading_date)
        parsed_class = B3InstrumentClass(instrument_class)
        if parsed_class.value not in SUPPORTED_DAILY_CLASSES:
            raise ValueError("Classe fora do escopo de renda variável à vista.")

        service = ApplicationService()
        result = service.query_b3_daily_market_summary(
            symbol=symbol,
            instrument_class=parsed_class,
            trading_date=parsed_date,
            isin=isin,
        )
        _print_daily_summary_result(result)
        LOGGER.info(
            "Consulta diária B3 concluída. symbol=%s date=%s status=%s",
            symbol,
            parsed_date.isoformat(),
            result.status.value,
        )
        return 0 if result.status == B3DailySummaryStatus.COMPLETE else 1
    except (ValueError, TypeError) as exc:
        print(f"\nERRO DE PARÂMETROS: {exc}", file=sys.stderr)
        LOGGER.warning(
            "Parâmetros inválidos na consulta diária B3: %s",
            type(exc).__name__,
        )
        return 1
    except Exception as exc:
        print(
            f"\nERRO NA CONSULTA DIÁRIA: {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        LOGGER.exception("Falha na consulta diária multifonte B3.")
        return 1


def _build_parser() -> argparse.ArgumentParser:
    """Constrói o parser dos comandos da aplicação."""

    parser = argparse.ArgumentParser(
        prog="AGENTE-FINANCEIRO",
        description="Sistema de inteligência financeira multiagente.",
    )
    commands = parser.add_mutually_exclusive_group()
    commands.add_argument(
        "--doctor",
        action="store_true",
        help="Executa o diagnóstico do ambiente.",
    )
    commands.add_argument(
        "--agents",
        action="store_true",
        help="Lista os agentes efetivamente registrados.",
    )
    commands.add_argument(
        "--demo-b3",
        action="store_true",
        help="Executa a demonstração B3 com dados sintéticos.",
    )
    commands.add_argument(
        "--b3-history",
        metavar="SYMBOL",
        help="Consulta histórico diário real de um ativo pela brapi.",
    )
    commands.add_argument(
        "--b3-daily-summary",
        metavar="SYMBOL",
        help="Consulta resumo diário multifonte de um instrumento B3.",
    )
    parser.add_argument(
        "--b3-range",
        choices=sorted(BRAPI_RANGES),
        default=None,
        help="Janela histórica brapi. Padrão: 1y.",
    )
    parser.add_argument(
        "--b3-class",
        choices=SUPPORTED_DAILY_CLASSES,
        default=None,
        help="Classe do instrumento para o resumo diário.",
    )
    parser.add_argument(
        "--b3-date",
        metavar="YYYY-MM-DD",
        default=None,
        help="Data exata do pregão para o resumo diário.",
    )
    parser.add_argument(
        "--b3-isin",
        metavar="ISIN",
        default=None,
        help="ISIN de 12 caracteres do instrumento.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def _interactive_menu() -> int:
    """Apresenta o menu interativo no terminal."""

    while True:
        print("\n" + "=" * 58)
        print("              AGENTE FINANCEIRO")
        print("=" * 58)
        print("1. Diagnóstico do sistema")
        print("2. Listar agentes registrados")
        print("3. Executar demonstração B3 sintética")
        print("4. Consultar histórico B3 pela brapi")
        print("5. Consultar resumo diário multifonte B3")
        print("0. Encerrar")
        print("=" * 58)
        try:
            option = input("Selecione uma opção: ").strip()
        except EOFError:
            print("\nEntrada encerrada.")
            return 0

        if option == "0":
            print("Encerrando o AGENTE FINANCEIRO.")
            return 0
        if option == "1":
            run_doctor()
        elif option == "2":
            run_agents()
        elif option == "3":
            run_b3_demo()
        elif option == "4":
            try:
                symbol = input("Informe o símbolo B3: ").strip()
                history_range = input("Janela histórica [1y]: ").strip() or "1y"
            except EOFError:
                print("\nEntrada encerrada.")
                return 0
            if not symbol:
                print("O símbolo não pode ser vazio.")
            elif history_range not in BRAPI_RANGES:
                print("Janela histórica não suportada.")
            else:
                run_b3_history(symbol=symbol, history_range=history_range)
        elif option == "5":
            try:
                symbol = input("Símbolo B3: ").strip()
                instrument_class = input(
                    "Classe [equity/etf/real_estate_fund/bdr]: "
                ).strip()
                trading_date = input("Data [YYYY-MM-DD]: ").strip()
                isin = input("ISIN: ").strip()
            except EOFError:
                print("\nEntrada encerrada.")
                return 0
            run_b3_daily_market_summary(
                symbol=symbol,
                instrument_class=instrument_class,
                trading_date=trading_date,
                isin=isin,
            )
        else:
            print("Opção inválida.")

        try:
            input("\nPressione ENTER para continuar...")
        except EOFError:
            return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Ponto de entrada da CLI."""

    arguments = list(sys.argv[1:] if argv is None else argv)
    if not arguments:
        _configure_logging()
        try:
            return _interactive_menu()
        except KeyboardInterrupt:
            print("\nExecução interrompida pelo usuário.")
            return 130
        except Exception as exc:
            LOGGER.exception("Erro não tratado durante o menu.")
            print(f"ERRO: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1

    parser = _build_parser()
    options = parser.parse_args(arguments)

    if options.b3_range is not None and options.b3_history is None:
        parser.error("--b3-range exige --b3-history.")

    daily_parameters = (options.b3_class, options.b3_date, options.b3_isin)
    if options.b3_daily_summary is None and any(
        value is not None for value in daily_parameters
    ):
        parser.error(
            "--b3-class, --b3-date e --b3-isin exigem --b3-daily-summary."
        )
    if options.b3_daily_summary is not None:
        missing = [
            name
            for name, value in (
                ("--b3-class", options.b3_class),
                ("--b3-date", options.b3_date),
                ("--b3-isin", options.b3_isin),
            )
            if value is None
        ]
        if missing:
            parser.error(
                "O comando --b3-daily-summary exige: " + ", ".join(missing) + "."
            )
        if options.b3_range is not None:
            parser.error("--b3-range não pode ser combinado com --b3-daily-summary.")

    _configure_logging()
    try:
        if options.doctor:
            return run_doctor()
        if options.agents:
            return run_agents()
        if options.demo_b3:
            return run_b3_demo()
        if options.b3_history:
            return run_b3_history(
                symbol=options.b3_history,
                history_range=options.b3_range or "1y",
            )
        if options.b3_daily_summary:
            return run_b3_daily_market_summary(
                symbol=options.b3_daily_summary,
                instrument_class=options.b3_class,
                trading_date=options.b3_date,
                isin=options.b3_isin,
            )
        parser.print_help()
        return 0
    except KeyboardInterrupt:
        print("\nExecução interrompida pelo usuário.")
        return 130
    except Exception as exc:
        LOGGER.exception("Erro não tratado durante a execução.")
        print(f"ERRO: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
