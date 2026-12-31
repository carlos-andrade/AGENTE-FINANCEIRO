
"""Testes dos componentes de apresentação tabular."""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import pytest

from agente_financeiro.core.contracts import (
    ContractWarning,
    DataReference,
    TaskResult,
    TaskStatus,
    WarningSeverity,
)
from agente_financeiro.core.enums import (
    DataKind,
    DataQuality,
    Domain,
)
from agente_financeiro.presentation import (
    _normalize,
    print_b3_result_table,
    print_key_value_table,
    print_ohlcv_table,
    print_provenance_table,
    print_table,
    print_task_table,
    print_warnings_table,
)


def build_result(
    *,
    sources: tuple[DataReference, ...] = (),
    warnings: tuple[ContractWarning, ...] = (),
    result_data: dict | None = None,
) -> TaskResult:
    return TaskResult(
        task_id=uuid4(),
        agent_id="b3.market",
        domain=Domain.B3,
        status=TaskStatus.SUCCESS,
        generated_at=datetime.now(UTC),
        result=result_data or {"symbol": "PETR4"},
        sources=sources,
        evidence_ids=(uuid4(),),
        provenance_ids=(uuid4(),),
        warnings=warnings,
    )


def test_normalize_none() -> None:
    assert _normalize(None) == "—"


def test_normalize_boolean() -> None:
    assert _normalize(True) == "Sim"
    assert _normalize(False) == "Não"


def test_normalize_decimal_preserves_precision() -> None:
    value = Decimal("123.450000")
    assert _normalize(value) == "123.450000"


def test_normalize_datetime_uses_iso_format() -> None:
    value = datetime(2026, 12, 31, 12, 30, tzinfo=UTC)
    assert _normalize(value) == "2026-12-31T12:30:00+00:00"


def test_normalize_set_is_deterministic() -> None:
    assert _normalize({"c", "a", "b"}) == "a, b, c"


def test_normalize_mapping_is_deterministic() -> None:
    assert _normalize({"z": 1, "a": 2}) == "a: 2; z: 1"


def test_print_table_rejects_empty_headers() -> None:
    with pytest.raises(ValueError, match="pelo menos uma coluna"):
        print_table("VAZIA", (), ())


def test_print_table_rejects_inconsistent_rows() -> None:
    with pytest.raises(ValueError, match="mesmo número de colunas"):
        print_table(
            "TESTE",
            ("A", "B"),
            ((1,),),
        )


def test_print_table_renders_rows(capsys) -> None:
    print_table(
        "TESTE",
        ("ATIVO", "PREÇO"),
        (("PETR4", Decimal("35.1200")),),
    )

    output = capsys.readouterr().out

    assert "PETR4" in output
    assert "35.1200" in output


def test_print_key_value_table(capsys) -> None:
    print_key_value_table(
        "RESUMO",
        {"Ativo": "PETR4", "Volume": Decimal("1000.25")},
    )

    output = capsys.readouterr().out

    assert "PETR4" in output
    assert "1000.25" in output


def test_print_ohlcv_table_preserves_optional_values(capsys) -> None:
    print_ohlcv_table(
        [
            {
                "trading_date": "2026-12-30",
                "symbol": "PETR4",
                "open": "35.10",
                "high": "35.50",
                "low": "34.90",
                "close": "35.20",
                "adjusted_close": None,
                "volume": "1234567.89",
                "trades": None,
            }
        ]
    )

    output = capsys.readouterr().out

    assert "35.20" in output
    assert "1234567.89" in output
    assert "NEGÓCIOS" in output
    assert "—" in output


def test_print_task_table(capsys) -> None:
    result = build_result()

    print_task_table(result)

    output = capsys.readouterr().out

    assert "IDENTIFICAÇÃO DA EXECUÇÃO" in output
    assert "b3.market" in output
    assert "success" in output


def test_print_warnings_table_without_warnings(capsys) -> None:
    print_warnings_table(())

    assert "Nenhuma advertência registrada." in capsys.readouterr().out


def test_print_warnings_table_with_diagnostics(capsys) -> None:
    warning = ContractWarning(
        code="B3_PROVIDER_INVALID_DATA",
        message="Falha na consulta.",
        severity=WarningSeverity.ERROR,
        details={
            "http_status_code": 404,
            "cause_type": "NotFoundError",
        },
    )

    print_warnings_table((warning,))

    output = capsys.readouterr().out

    assert "B3_PROVIDER_INVALID_DATA" in output
    assert "404" in output
    assert "NotFoundError" in output


def test_print_provenance_handles_missing_frequency(capsys) -> None:
    source = DataReference(
        source_id=uuid4(),
        data_kind=DataKind.OHLCV,
        frequency=None,
        quality=DataQuality.UNVERIFIED,
        collected_at=datetime.now(UTC),
    )

    result = build_result(sources=(source,))

    print_provenance_table(result)

    output = capsys.readouterr().out

    assert "FONTES DE DADOS" in output
    assert "unverified" in output
    assert "FREQUÊNCIA" in output
    assert "—" in output


def test_print_provenance_without_sources(capsys) -> None:
    result = build_result()

    print_provenance_table(result)

    output = capsys.readouterr().out

    assert "RASTREABILIDADE" in output
    assert "Evidências" in output
    assert "Proveniências" in output


def test_print_b3_result_without_payload(capsys) -> None:
    result = TaskResult(
        task_id=uuid4(),
        agent_id="b3.market",
        domain=Domain.B3,
        status=TaskStatus.FAILED,
        result=None,
    )

    print_b3_result_table(result)

    assert "Nenhum resultado de mercado disponível." in (
        capsys.readouterr().out
    )


def test_print_b3_result_with_payload(capsys) -> None:
    result = build_result(
        result_data={
            "symbol": "PETR4",
            "frequency": "daily",
            "records_returned": 1,
            "data_origin": "brapi",
            "is_synthetic": False,
            "bars": [
                {
                    "trading_date": "2026-12-30",
                    "symbol": "PETR4",
                    "open": "35.10",
                    "high": "35.50",
                    "low": "34.90",
                    "close": "35.20",
                    "adjusted_close": "35.20",
                    "volume": "1000000",
                    "trades": None,
                }
            ],
            "source_payload_sha256": "a" * 64,
        }
    )

    print_b3_result_table(result)

    output = capsys.readouterr().out

    assert "RESUMO DO RESULTADO B3" in output
    assert "HISTÓRICO OHLCV" in output
    assert "PETR4" in output
    assert "brapi" in output
