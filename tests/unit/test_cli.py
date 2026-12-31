
"""Testes da interface de linha de comando."""

import pytest

from agente_financeiro import cli


def test_doctor_returns_success(capsys) -> None:
    result = cli.run_doctor()

    captured = capsys.readouterr()

    assert result == 0
    assert "Diagnóstico concluído sem falhas." in captured.out
    assert "VERIFICAÇÕES DO AMBIENTE" in captured.out


def test_agents_command_lists_only_registered_b3(capsys) -> None:
    result = cli.run_agents()

    captured = capsys.readouterr()

    assert result == 0
    assert "b3.market" in captured.out
    assert "international" in captured.out
    assert "macro" in captured.out
    assert "crypto" in captured.out
    assert "AGENTES OPERACIONAIS" in captured.out


def test_b3_demo_identifies_synthetic_data(capsys) -> None:
    result = cli.run_b3_demo()

    captured = capsys.readouterr()

    assert result == 0
    assert "TODOS OS DADOS DESTA EXECUÇÃO SÃO SINTÉTICOS" in captured.out
    assert "agente-financeiro-test-fixture" in captured.out
    assert "SYNTHETIC_FIXTURE" in captured.out
    assert "RESUMO DO RESULTADO B3" in captured.out
    assert "Dados sintéticos" in captured.out
    assert "RASTREABILIDADE" in captured.out


def test_main_dispatches_demo_command(monkeypatch, capsys) -> None:
    monkeypatch.setattr(cli, "_configure_logging", lambda: None)

    result = cli.main(["--demo-b3"])

    captured = capsys.readouterr()

    assert result == 0
    assert "Demonstração concluída." in captured.out


def test_main_dispatches_brapi_history_command(monkeypatch) -> None:
    monkeypatch.setattr(cli, "_configure_logging", lambda: None)

    calls: list[tuple[str, str]] = []

    def fake_run_b3_history(
        symbol: str,
        history_range: str,
    ) -> int:
        calls.append((symbol, history_range))
        return 0

    monkeypatch.setattr(
        cli,
        "run_b3_history",
        fake_run_b3_history,
    )

    result = cli.main(
        [
            "--b3-history",
            "PETR4",
            "--b3-range",
            "6mo",
        ]
    )

    assert result == 0
    assert calls == [("PETR4", "6mo")]


def test_brapi_history_uses_default_range(monkeypatch) -> None:
    monkeypatch.setattr(cli, "_configure_logging", lambda: None)

    calls: list[tuple[str, str]] = []

    def fake_run_b3_history(
        symbol: str,
        history_range: str,
    ) -> int:
        calls.append((symbol, history_range))
        return 0

    monkeypatch.setattr(
        cli,
        "run_b3_history",
        fake_run_b3_history,
    )

    result = cli.main(
        [
            "--b3-history",
            "PETR4",
        ]
    )

    assert result == 0
    assert calls == [("PETR4", "1y")]


def test_b3_range_requires_history(monkeypatch) -> None:
    monkeypatch.setattr(cli, "_configure_logging", lambda: None)

    with pytest.raises(SystemExit) as captured:
        cli.main(
            [
                "--doctor",
                "--b3-range",
                "6mo",
            ]
        )

    assert captured.value.code == 2


def test_demo_and_history_are_mutually_exclusive() -> None:
    parser = cli._build_parser()

    with pytest.raises(SystemExit):
        parser.parse_args(
            [
                "--demo-b3",
                "--b3-history",
                "PETR4",
            ]
        )
