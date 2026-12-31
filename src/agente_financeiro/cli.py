
"""Interface de linha de comando do AGENTE FINANCEIRO."""

import argparse
import importlib.metadata
import logging
import os
import sys
from collections.abc import Sequence
from logging.handlers import RotatingFileHandler
from pathlib import Path

from agente_financeiro import __version__
from agente_financeiro.agents.b3.brapi import (
    BRAPI_RANGES,
    BrapiOHLCVProvider,
    BrapiOHLCVProviderError,
)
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
    print_task_table,
    print_warnings_table,
)
from agente_financeiro.runtime import (
    build_b3_demo_request,
    build_b3_history_request,
    build_runtime,
)

LOGGER = logging.getLogger("agente_financeiro")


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

    python_supported = (
        sys.version_info >= (3, 12)
        and sys.version_info < (3, 14)
    )

    checks.append(
        (
            "Versão do Python",
            python_supported,
            sys.version.split()[0],
        )
    )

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

        LOGGER.exception(
            "Falha ao verificar a composição do runtime."
        )

    rows = [
        (
            "OK" if successful else "FALHA",
            description,
            detail,
        )
        for description, successful, detail in checks
    ]

    print_key_value_table(
        "VERIFICAÇÕES DO AMBIENTE",
        {
            description: (
                f"{'OK' if successful else 'FALHA'} — {detail}"
            )
            for description, successful, detail in checks
        },
    )

    try:
        pyinstaller_version = importlib.metadata.version("pyinstaller")
        print(f"\n[INFO] PyInstaller: {pyinstaller_version}")

    except importlib.metadata.PackageNotFoundError:
        print(
            "\n[INFO] PyInstaller não instalado. "
            "Necessário somente para construir o executável."
        )

    successful_checks = all(
        successful for _, successful, _ in checks
    )

    if successful_checks:
        print("\nDiagnóstico concluído sem falhas.")
        print(
            "Este diagnóstico não representa homologação "
            "de fontes externas."
        )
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
        domains = sorted(
            domain.value for domain in agent.supported_domains
        )
        task_types = sorted(agent.supported_task_types)

        rows.append(
            (
                agent.agent_id,
                "Sim" if agent.enabled else "Não",
                ", ".join(domains),
                ", ".join(task_types),
            )
        )

    from agente_financeiro.presentation import print_table

    print_table(
        title="AGENTES OPERACIONAIS",
        headers=(
            "IDENTIFICADOR",
            "HABILITADO",
            "DOMÍNIOS",
            "TIPOS DE TAREFA",
        ),
        rows=rows,
    )

    implemented_domains = {
        domain
        for agent in agents
        for domain in agent.supported_domains
    }

    planned_domains = {
        Domain.B3,
        Domain.INTERNATIONAL,
        Domain.MACRO,
        Domain.CRYPTO,
    }

    pending_domains = sorted(
        domain.value
        for domain in planned_domains - implemented_domains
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

        LOGGER.error(
            "Demonstração B3 encerrada com status %s.",
            result.status.value,
        )

        return 1

    if result.result is None or result.result.get("is_synthetic") is not True:
        print(
            "\nFALHA DE INTEGRIDADE: "
            "a origem sintética não foi confirmada."
        )
        LOGGER.error(
            "Resultado B3 sem confirmação de origem sintética."
        )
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


def run_b3_history(
    symbol: str,
    history_range: str = "1y",
) -> int:
    """Consulta histórico diário real pela API brapi."""

    print("\n=== CONSULTA HISTÓRICA B3 — BRAPI ===")
    print("Fonte: brapi.dev")
    print("Classificação: fonte pública secundária.")
    print("Esta consulta não representa conexão oficial da B3.\n")

    provider: BrapiOHLCVProvider | None = None

    try:
        provider = BrapiOHLCVProvider(
            range=history_range,
        )

        source_metadata = provider.metadata

        runtime = build_runtime(provider=provider)
        request = build_b3_history_request(symbol)

        result = runtime.orchestrator.submit(request)

    except BrapiOHLCVProviderError as exc:
        print(
            "\nERRO BRAPI: "
            f"{type(exc).__name__}: {exc}"
        )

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
        field
        for field in required_fields
        if not result.result.get(field)
    ]

    payload_hash = result.result.get("source_payload_sha256")

    valid_hash = (
        isinstance(payload_hash, str)
        and len(payload_hash) == 64
        and all(
            character in "0123456789abcdef"
            for character in payload_hash
        )
    )

    source_identity_valid = (
        bool(result.sources)
        and result.sources[0].source_id
        == source_metadata.source.source_id
    )

    integrity_valid = (
        result.result.get("data_origin")
        == source_metadata.source.namespace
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
            print(
                "Metadados ausentes: "
                + ", ".join(missing_fields)
            )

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
        (
            "Consulta histórica brapi concluída. "
            "task_id=%s symbol=%s records=%s"
        ),
        result.task_id,
        result.result["symbol"],
        result.result["records_returned"],
    )

    print("\nConsulta histórica concluída.")
    print("Origem confirmada: brapi.dev.")
    print("Hash da resposta e proveniência registrados.")

    return 0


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

    parser.add_argument(
        "--b3-range",
        choices=sorted(BRAPI_RANGES),
        default=None,
        help="Janela histórica brapi. Padrão: 1y.",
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
                history_range = (
                    input("Janela histórica [1y]: ").strip() or "1y"
                )

            except EOFError:
                print("\nEntrada encerrada.")
                return 0

            if not symbol:
                print("O símbolo não pode ser vazio.")

            elif history_range not in BRAPI_RANGES:
                print("Janela histórica não suportada.")

            else:
                run_b3_history(
                    symbol=symbol,
                    history_range=history_range,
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

            print(
                f"ERRO: {type(exc).__name__}: {exc}",
                file=sys.stderr,
            )

            return 1

    parser = _build_parser()
    options = parser.parse_args(arguments)

    if options.b3_range is not None and options.b3_history is None:
        parser.error("--b3-range exige --b3-history.")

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

        parser.print_help()
        return 0

    except KeyboardInterrupt:
        print("\nExecução interrompida pelo usuário.")
        return 130

    except Exception as exc:
        LOGGER.exception("Erro não tratado durante a execução.")

        print(
            f"ERRO: {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )

        return 1
