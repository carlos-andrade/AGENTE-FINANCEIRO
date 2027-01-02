"""Testes da interface de linha de comando."""

from datetime import date
from types import SimpleNamespace

import pytest

from agente_financeiro import cli
from agente_financeiro.agents.b3.market_summary.service import B3DailySummaryStatus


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

    def fake_run_b3_history(symbol: str, history_range: str) -> int:
        calls.append((symbol, history_range))
        return 0

    monkeypatch.setattr(cli, "run_b3_history", fake_run_b3_history)
    result = cli.main(["--b3-history", "PETR4", "--b3-range", "6mo"])
    assert result == 0
    assert calls == [("PETR4", "6mo")]


def test_brapi_history_uses_default_range(monkeypatch) -> None:
    monkeypatch.setattr(cli, "_configure_logging", lambda: None)
    calls: list[tuple[str, str]] = []

    def fake_run_b3_history(symbol: str, history_range: str) -> int:
        calls.append((symbol, history_range))
        return 0

    monkeypatch.setattr(cli, "run_b3_history", fake_run_b3_history)
    result = cli.main(["--b3-history", "PETR4"])
    assert result == 0
    assert calls == [("PETR4", "1y")]


def test_b3_range_requires_history(monkeypatch) -> None:
    monkeypatch.setattr(cli, "_configure_logging", lambda: None)
    with pytest.raises(SystemExit) as captured:
        cli.main(["--doctor", "--b3-range", "6mo"])
    assert captured.value.code == 2


def test_demo_and_history_are_mutually_exclusive() -> None:
    parser = cli._build_parser()
    with pytest.raises(SystemExit):
        parser.parse_args(["--demo-b3", "--b3-history", "PETR4"])


def test_daily_summary_dispatches_all_explicit_parameters(monkeypatch) -> None:
    monkeypatch.setattr(cli, "_configure_logging", lambda: None)
    calls: list[tuple[str, str, str, str]] = []

    def fake_run(
        *, symbol: str, instrument_class: str, trading_date: str, isin: str
    ) -> int:
        calls.append((symbol, instrument_class, trading_date, isin))
        return 0

    monkeypatch.setattr(cli, "run_b3_daily_market_summary", fake_run)
    result = cli.main(
        [
            "--b3-daily-summary", "PETR4",
            "--b3-class", "equity",
            "--b3-date", "2026-12-30",
            "--b3-isin", "BRPETRACNPR6",
        ]
    )
    assert result == 0
    assert calls == [("PETR4", "equity", "2026-12-30", "BRPETRACNPR6")]


@pytest.mark.parametrize(
    "arguments",
    [
        ["--b3-daily-summary", "PETR4"],
        ["--b3-daily-summary", "PETR4", "--b3-class", "equity"],
        [
            "--b3-daily-summary", "PETR4",
            "--b3-class", "equity",
            "--b3-date", "2026-12-30",
        ],
    ],
)
def test_daily_summary_requires_all_parameters(monkeypatch, arguments) -> None:
    monkeypatch.setattr(cli, "_configure_logging", lambda: None)
    with pytest.raises(SystemExit) as captured:
        cli.main(arguments)
    assert captured.value.code == 2


def test_daily_parameters_require_daily_summary(monkeypatch) -> None:
    monkeypatch.setattr(cli, "_configure_logging", lambda: None)
    with pytest.raises(SystemExit) as captured:
        cli.main(["--doctor", "--b3-class", "equity"])
    assert captured.value.code == 2


def test_daily_summary_rejects_invalid_class_in_parser() -> None:
    parser = cli._build_parser()
    with pytest.raises(SystemExit) as captured:
        parser.parse_args(
            [
                "--b3-daily-summary", "PETR4",
                "--b3-class", "future",
                "--b3-date", "2026-12-30",
                "--b3-isin", "BRPETRACNPR6",
            ]
        )
    assert captured.value.code == 2


@pytest.mark.parametrize(
    ("status", "expected_exit"),
    [
        (B3DailySummaryStatus.COMPLETE, 0),
        (B3DailySummaryStatus.PARTIAL, 1),
        (B3DailySummaryStatus.CONFLICTED, 1),
        (B3DailySummaryStatus.UNAVAILABLE, 1),
        (B3DailySummaryStatus.INVALID, 1),
    ],
)
def test_daily_summary_preserves_status_and_exit_code(
    monkeypatch, capsys, status, expected_exit
) -> None:
    result_object = SimpleNamespace(
        status=status,
        instrument=SimpleNamespace(
            symbol="PETR4",
            instrument_class=SimpleNamespace(value="equity"),
            isin="BRPETRACNPR6",
        ),
        trading_date=date(2026, 12, 30),
        summary=None,
        reconciliation=SimpleNamespace(
            consolidated=(),
            conflicts=(),
            missing_metrics=(),
        ),
        provider_failures=(),
        missing_summary_metrics=(),
        missing_source_coverage=(),
        warnings=(),
    )

    class FakeApplicationService:
        def query_b3_daily_market_summary(self, **kwargs):
            assert kwargs["symbol"] == "PETR4"
            assert kwargs["instrument_class"].value == "equity"
            assert kwargs["trading_date"] == date(2026, 12, 30)
            assert kwargs["isin"] == "BRPETRACNPR6"
            return result_object

    monkeypatch.setattr(cli, "ApplicationService", FakeApplicationService)
    monkeypatch.setattr(cli, "_print_daily_summary_result", lambda result: print(
        f"STATUS={result.status.value}"
    ))

    exit_code = cli.run_b3_daily_market_summary(
        symbol="PETR4",
        instrument_class="equity",
        trading_date="2026-12-30",
        isin="BRPETRACNPR6",
    )
    captured = capsys.readouterr()
    assert exit_code == expected_exit
    assert f"STATUS={status.value}" in captured.out


def test_daily_summary_rejects_invalid_date_without_service(monkeypatch, capsys) -> None:
    def fail_if_called():
        raise AssertionError("ApplicationService não deveria ser instanciado.")

    monkeypatch.setattr(cli, "ApplicationService", fail_if_called)
    result = cli.run_b3_daily_market_summary(
        symbol="PETR4",
        instrument_class="equity",
        trading_date="30-12-2026",
        isin="BRPETRACNPR6",
    )
    captured = capsys.readouterr()
    assert result == 1
    assert "ERRO DE PARÂMETROS" in captured.err


def test_daily_summary_rejects_invalid_isin_through_application(monkeypatch, capsys) -> None:
    class FakeApplicationService:
        def query_b3_daily_market_summary(self, **kwargs):
            raise ValueError("ISIN deve conter exatamente 12 caracteres.")

    monkeypatch.setattr(cli, "ApplicationService", FakeApplicationService)
    result = cli.run_b3_daily_market_summary(
        symbol="PETR4",
        instrument_class="equity",
        trading_date="2026-12-30",
        isin="INVALID",
    )
    captured = capsys.readouterr()
    assert result == 1
    assert "ISIN deve conter exatamente 12 caracteres" in captured.err
