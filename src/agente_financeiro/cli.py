"""Interface de linha de comando do AGENTE FINANCEIRO."""

import argparse
import importlib.metadata
import json
import logging
import os
import sys
from collections.abc import Sequence
from logging.handlers import RotatingFileHandler
from pathlib import Path

from agente_financeiro import __version__
from agente_financeiro.core.contracts import TaskStatus
from agente_financeiro.core.enums import Domain
from agente_financeiro.runtime import (
    build_b3_demo_request,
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
            f"AVISO: não foi possível inicializar os logs: {exc}",
            file=sys.stderr,
        )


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

    for description, successful, detail in checks:
        status = "OK" if successful else "FALHA"
        print(f"[{status}] {description}: {detail}")

    try:
        pyinstaller_version = importlib.metadata.version("pyinstaller")
        print(f"[INFO] PyInstaller: {pyinstaller_version}")

    except importlib.metadata.PackageNotFoundError:
        print(
            "[INFO] PyInstaller não instalado. "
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

    for agent in agents:
        domains = sorted(
            domain.value for domain in agent.supported_domains
        )
        task_types = sorted(agent.supported_task_types)

        print(f"\nIdentificador: {agent.agent_id}")
        print(f"Habilitado: {'Sim' if agent.enabled else 'Não'}")
        print(f"Domínios: {', '.join(domains)}")
        print(f"Tarefas: {', '.join(task_types)}")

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

    print(f"Task ID: {result.task_id}")
    print(f"Agente: {result.agent_id}")
    print(f"Domínio: {result.domain.value}")
    print(f"Status: {result.status.value}")

    if result.status != TaskStatus.SUCCESS:
        print("\nA demonstração não foi concluída com sucesso.")

        for warning in result.warnings:
            print(
                f"[{warning.severity.value}] "
                f"{warning.code}: {warning.message}"
            )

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

    print(
        json.dumps(
            result.result,
            ensure_ascii=False,
            indent=2,
            default=str,
        )
    )

    print("\n=== RASTREABILIDADE ===")
    print(f"Evidências: {len(result.evidence_ids)}")
    print(f"Proveniências: {len(result.provenance_ids)}")

    for warning in result.warnings:
        print(
            f"[{warning.severity.value}] "
            f"{warning.code}: {warning.message}"
        )

    LOGGER.info(
        "Demonstração B3 concluída. task_id=%s records=%s synthetic=true",
        result.task_id,
        result.result["records_returned"],
    )

    print("\nDemonstração concluída.")
    print("Origem confirmada: fixture interna sintética.")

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
        print("3. Executar demonstração B3")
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

    _configure_logging()

    try:
        if options.doctor:
            return run_doctor()

        if options.agents:
            return run_agents()

        if options.demo_b3:
            return run_b3_demo()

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