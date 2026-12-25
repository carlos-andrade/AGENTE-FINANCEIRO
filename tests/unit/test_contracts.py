
"""Testes unitários dos contratos de comunicação."""

from datetime import UTC, date, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from agente_financeiro.core.contracts import (
    CONTRACT_VERSION,
    ContractWarning,
    DataReference,
    TaskConstraints,
    TaskRequest,
    TaskResult,
    TaskStatus,
    WarningSeverity,
)
from agente_financeiro.core.enums import (
    DataFrequency,
    DataKind,
    DataQuality,
    Domain,
)


def create_request(**overrides: object) -> TaskRequest:
    data: dict[str, object] = {
        "agent_id": "b3.market",
        "domain": Domain.B3,
        "task_type": "market.snapshot",
    }
    data.update(overrides)
    return TaskRequest.model_validate(data)


def create_result(**overrides: object) -> TaskResult:
    data: dict[str, object] = {
        "task_id": uuid4(),
        "agent_id": "b3.market",
        "domain": Domain.B3,
        "status": TaskStatus.SUCCESS,
        "result": {"symbol": "PETR4", "price": 38.50},
    }
    data.update(overrides)
    return TaskResult.model_validate(data)


def create_data_reference(**overrides: object) -> DataReference:
    data: dict[str, object] = {
        "source_id": uuid4(),
        "data_kind": DataKind.OHLCV,
        "frequency": DataFrequency.DAILY,
        "unit": "BRL",
        "currency": "BRL",
        "quality": DataQuality.VALID,
    }
    data.update(overrides)
    return DataReference.model_validate(data)


# TaskRequest


def test_request_generates_uuid() -> None:
    request = create_request()
    assert request.task_id is not None


def test_request_uses_contract_version() -> None:
    assert create_request().contract_version == CONTRACT_VERSION


def test_request_generates_utc_timestamp() -> None:
    request = create_request()
    assert request.requested_at.tzinfo == UTC


def test_request_normalizes_timezone() -> None:
    timestamp = datetime.fromisoformat(
        "2026-12-25T13:00:00+03:00"
    )

    request = create_request(requested_at=timestamp)

    assert request.requested_at == datetime(
        2026, 12, 25, 10, 0, tzinfo=UTC
    )


def test_request_rejects_naive_timestamp() -> None:
    with pytest.raises(ValidationError):
        create_request(
            requested_at=datetime(2026, 12, 25, 10, 0)
        )


def test_request_rejects_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        create_request(unknown_field="value")


def test_request_rejects_invalid_agent_id() -> None:
    with pytest.raises(ValidationError):
        create_request(agent_id="B3 Agent")


def test_request_is_immutable() -> None:
    request = create_request()

    with pytest.raises(ValidationError):
        request.agent_id = "macro.agent"  # type: ignore[misc]


def test_request_rejects_itself_as_parent() -> None:
    task_id = uuid4()

    with pytest.raises(ValidationError):
        create_request(
            task_id=task_id,
            parent_task_id=task_id,
        )


def test_request_parameters_are_deeply_immutable() -> None:
    request = create_request(
        parameters={
            "nested": {
                "value": "original",
                "items": [1, 2, 3],
            }
        }
    )

    with pytest.raises(TypeError):
        request.parameters["new_key"] = "value"

    with pytest.raises(TypeError):
        request.parameters["nested"]["value"] = "alterado"

    with pytest.raises(TypeError):
        request.parameters["nested"]["items"][0] = 99


def test_request_parameters_are_detached_from_input() -> None:
    original = {
        "nested": {
            "items": [1, 2],
        }
    }

    request = create_request(parameters=original)

    original["nested"]["items"].append(3)

    assert request.parameters["nested"]["items"] == [1, 2]


# TaskConstraints


def test_constraints_accept_valid_date_interval() -> None:
    constraints = TaskConstraints(
        date_from=date(2026, 1, 1),
        date_to=date(2026, 12, 31),
    )

    assert constraints.date_from == date(2026, 1, 1)


def test_constraints_reject_inverted_date_interval() -> None:
    with pytest.raises(ValidationError):
        TaskConstraints(
            date_from=date(2026, 12, 31),
            date_to=date(2026, 1, 1),
        )


def test_constraints_are_read_only() -> None:
    with pytest.raises(ValidationError):
        TaskConstraints.model_validate(
            {"read_only": False}
        )


def test_constraints_reject_negative_max_data_age() -> None:
    with pytest.raises(ValidationError):
        TaskConstraints(max_data_age_seconds=-1)


# DataReference


def test_data_reference_generates_uuid() -> None:
    reference = create_data_reference()
    assert reference.reference_id is not None


def test_data_reference_generates_collection_timestamp() -> None:
    reference = create_data_reference()
    assert reference.collected_at.tzinfo == UTC


def test_data_reference_normalizes_timestamp() -> None:
    timestamp = datetime.fromisoformat(
        "2026-12-25T13:00:00+03:00"
    )

    reference = create_data_reference(
        data_as_of=timestamp
    )

    assert reference.data_as_of == datetime(
        2026, 12, 25, 10, 0, tzinfo=UTC
    )


def test_data_reference_rejects_naive_timestamp() -> None:
    with pytest.raises(ValidationError):
        create_data_reference(
            data_as_of=datetime(2026, 12, 25, 10, 0)
        )


def test_data_reference_rejects_duplicate_evidence() -> None:
    evidence_id = uuid4()

    with pytest.raises(ValidationError):
        create_data_reference(
            evidence_ids=(evidence_id, evidence_id)
        )


def test_data_reference_rejects_duplicate_provenance() -> None:
    provenance_id = uuid4()

    with pytest.raises(ValidationError):
        create_data_reference(
            provenance_ids=(provenance_id, provenance_id)
        )


def test_data_reference_rejects_invalid_currency() -> None:
    with pytest.raises(ValidationError):
        create_data_reference(currency="REAL")


# ContractWarning


def test_warning_accepts_structured_details() -> None:
    warning = ContractWarning(
        code="STALE_DATA",
        message="Dados fora da janela de atualização.",
        severity=WarningSeverity.WARNING,
        details={"age_seconds": 3600},
    )

    assert warning.details["age_seconds"] == 3600


def test_warning_rejects_invalid_code() -> None:
    with pytest.raises(ValidationError):
        ContractWarning(
            code="stale data",
            message="Código inválido.",
        )


def test_warning_details_are_deeply_immutable() -> None:
    warning = ContractWarning(
        code="STALE_DATA",
        message="Dados desatualizados.",
        details={
            "metadata": {
                "labels": ["old", "unverified"],
            }
        },
    )

    with pytest.raises(TypeError):
        warning.details["new_key"] = "value"

    with pytest.raises(TypeError):
        warning.details["metadata"]["labels"][0] = "verified"


# TaskResult


def test_success_result_requires_payload() -> None:
    with pytest.raises(ValidationError):
        create_result(result=None)


def test_partial_result_requires_payload() -> None:
    with pytest.raises(ValidationError):
        create_result(
            status=TaskStatus.PARTIAL,
            result=None,
        )


def test_failed_result_does_not_accept_business_payload() -> None:
    with pytest.raises(ValidationError):
        create_result(status=TaskStatus.FAILED)


def test_rejected_result_does_not_accept_business_payload() -> None:
    with pytest.raises(ValidationError):
        create_result(status=TaskStatus.REJECTED)


def test_failed_result_accepts_warnings_without_payload() -> None:
    result = create_result(
        status=TaskStatus.FAILED,
        result=None,
        warnings=(
            ContractWarning(
                code="SOURCE_UNAVAILABLE",
                message="Fonte indisponível.",
                severity=WarningSeverity.ERROR,
            ),
        ),
    )

    assert result.status == TaskStatus.FAILED
    assert result.result is None
    assert len(result.warnings) == 1


def test_result_normalizes_generated_timestamp() -> None:
    timestamp = datetime.fromisoformat(
        "2026-12-25T13:00:00+03:00"
    )

    result = create_result(generated_at=timestamp)

    assert result.generated_at == datetime(
        2026, 12, 25, 10, 0, tzinfo=UTC
    )


def test_result_rejects_duplicate_evidence_ids() -> None:
    evidence_id = uuid4()

    with pytest.raises(ValidationError):
        create_result(
            evidence_ids=(evidence_id, evidence_id)
        )


def test_result_rejects_duplicate_provenance_ids() -> None:
    provenance_id = uuid4()

    with pytest.raises(ValidationError):
        create_result(
            provenance_ids=(provenance_id, provenance_id)
        )


def test_result_is_immutable() -> None:
    result = create_result()

    with pytest.raises(ValidationError):
        result.agent_id = "macro.agent"  # type: ignore[misc]


def test_result_rejects_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        create_result(unexpected_field="value")


def test_result_payload_is_deeply_immutable() -> None:
    result = create_result(
        result={
            "instrument": {
                "symbol": "PETR4",
                "prices": [38.50, 38.75],
            }
        }
    )

    with pytest.raises(TypeError):
        result.result["instrument"]["symbol"] = "VALE3"

    with pytest.raises(TypeError):
        result.result["instrument"]["prices"][0] = 99.0


def test_contracts_preserve_json_serialization() -> None:
    request = create_request(
        parameters={"items": [1, 2, {"value": "test"}]}
    )
    result = create_result(
        result={"items": [1, 2, {"value": "test"}]}
    )
    warning = ContractWarning(
        code="TEST_WARNING",
        message="Teste de serialização.",
        details={"items": [1, 2, {"value": "test"}]},
    )

    request_json = request.model_dump(mode="json")
    result_json = result.model_dump(mode="json")
    warning_json = warning.model_dump(mode="json")

    assert request_json["parameters"]["items"] == [
        1, 2, {"value": "test"}
    ]
    assert result_json["result"]["items"] == [
        1, 2, {"value": "test"}
    ]
    assert warning_json["details"]["items"] == [
        1, 2, {"value": "test"}
    ]
