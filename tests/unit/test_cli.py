
"""Testes da interface de linha de comando."""

from agente_financeiro import cli


def test_doctor_returns_success(capsys) -> None:
    result = cli.run_doctor()

    captured = capsys.readouterr()

    assert result == 0
    assert "Diagnóstico concluído sem falhas." in captured.out


def test_agents_command_lists_only_registered_b3(capsys) -> None:
    result = cli.run_agents()

    captured = capsys.readouterr()

    assert result == 0
    assert "b3.market" in captured.out
    assert "international" in captured.out
    assert "macro" in captured.out
    assert "crypto" in captured.out


def test_b3_demo_identifies_synthetic_data(capsys) -> None:
    result = cli.run_b3_demo()

    captured = capsys.readouterr()

    assert result == 0
    assert "TODOS OS DADOS DESTA EXECUÇÃO SÃO SINTÉTICOS" in captured.out
    assert "agente-financeiro-test-fixture" in captured.out
    assert "SYNTHETIC_FIXTURE" in captured.out
    assert '"is_synthetic": true' in captured.out


def test_main_dispatches_demo_command(monkeypatch, capsys) -> None:
    monkeypatch.setattr(cli, "_configure_logging", lambda: None)

    result = cli.main(["--demo-b3"])

    captured = capsys.readouterr()

    assert result == 0
    assert "Demonstração concluída." in captured.out
