"""Testes dos modelos e contratos da camada de persistência."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from pydantic import ValidationError

from agente_financeiro.core.enums import DataQuality
from agente_financeiro.data.persistence.models import (
    CollectionRun,
    CollectionStatus,
    OHLCVObservation,
    PersistedQualityAssessment,
    PersistedQualityFinding,
    RawPayloadRecord,
)
from agente_financeiro.data.quality.models import (
    QualityFindingCode,
    QualityFindingSeverity,
)


# ---------------------------------------------------------------------------
# Dados auxiliares
# ---------------------------------------------------------------------------

VALID_SHA256 = "a" * 64
VALID_SYMBOL = "PETR4"

NOW = datetime(2026, 12, 29, 15, 0, tzinfo=UTC)


def make_raw_payload(**overrides: object) -> RawPayloadRecord:
    """Cria um registro de payload bruto válido."""

    data: dict[str, object] = {
        "payload_sha256": VALID_SHA256,
        "storage_uri": "file://raw/aa/bb/payload.json",
        "media_type": "application/json",
        "byte_size": 1024,
        "compression": None,
        "created_at": NOW,
    }
    data.update(overrides)

    return RawPayloadRecord.model_validate(data)


def make_collection(**overrides: object) -> CollectionRun:
    """Cria uma coleta recebida e normalizada em seus metadados."""

    data: dict[str, object] = {
        "source_id": uuid4(),
        "evidence_id": uuid4(),
        "provenance_id": uuid4(),
        "payload_sha256": VALID_SHA256,
        "request_uri": (
            "https://brapi.dev/api/v2/stocks/historical"
            "?symbols=PETR4&range=1d"
        ),
        "symbol": VALID_SYMBOL,
        "interval": "1d",
        "price_basis": "adjusted",
        "parser_version": "1.0.0",
        "requested_at": NOW,
        "received_at": NOW + timedelta(seconds=2),
        "status": CollectionStatus.RECEIVED,
    }
    data.update(overrides)

    return CollectionRun.model_validate(data)


def make_observation(**overrides: object) -> OHLCVObservation:
    """Cria uma observação OHLCV válida."""

    data: dict[str, object] = {
        "collection_id": uuid4(),
        "symbol": VALID_SYMBOL,
        "trading_date": date(2026, 12, 28),
        "open": Decimal("35.10"),
        "high": Decimal("36.20"),
        "low": Decimal("34.90"),
        "close": Decimal("35.80"),
        "adjusted_close": Decimal("35.75"),
        "volume": Decimal("1250000"),
        "trades": 15000,
        "price_basis": "adjusted",
        "ordinal": 0,
    }
    data.update(overrides)

    return OHLCVObservation.model_validate(data)


def make_quality_finding(**overrides: object) -> PersistedQualityFinding:
    """Cria um achado de qualidade válido."""

    data: dict[str, object] = {
        "code": next(iter(QualityFindingCode)),
        "severity": next(iter(QualityFindingSeverity)),
        "message": "Achado de teste.",
        "field": "close",
        "symbol": VALID_SYMBOL,
        "trading_date": "2026-12-28",
        "details": {
            "expected": 35.80,
            "observed": 35.75,
            "confirmed": False,
        },
    }
    data.update(overrides)

    return PersistedQualityFinding.model_validate(data)


def make_quality_assessment(
    **overrides: object,
) -> PersistedQualityAssessment:
    """Cria uma avaliação de qualidade válida."""

    data: dict[str, object] = {
        "collection_id": uuid4(),
        "engine_name": "OHLCVQualityEngine",
        "engine_version": "1.0.0",
        "assessed_at": NOW,
        "quality": DataQuality.UNVERIFIED,
        "observations_count": 1,
        "structural_validation_passed": True,
        "calendar_validation_performed": False,
        "findings": (),
    }
    data.update(overrides)

    return PersistedQualityAssessment.model_validate(data)


# ---------------------------------------------------------------------------
# RawPayloadRecord
# ---------------------------------------------------------------------------


def test_raw_payload_accepts_valid_sha256() -> None:
    payload = make_raw_payload()

    assert payload.payload_sha256 == VALID_SHA256
    assert payload.byte_size == 1024
    assert payload.media_type == "application/json"


def test_raw_payload_normalizes_sha256_to_lowercase() -> None:
    payload = make_raw_payload(payload_sha256="A" * 64)

    assert payload.payload_sha256 == VALID_SHA256


@pytest.mark.parametrize(
    "invalid_hash",
    [
        "",
        "abc",
        "g" * 64,
        "a" * 63,
        "a" * 65,
        " " * 64,
    ],
)
def test_raw_payload_rejects_invalid_sha256(
    invalid_hash: str,
) -> None:
    with pytest.raises(ValidationError):
        make_raw_payload(payload_sha256=invalid_hash)


def test_raw_payload_requires_storage_uri() -> None:
    with pytest.raises(ValidationError):
        make_raw_payload(storage_uri="")


def test_raw_payload_requires_media_type() -> None:
    with pytest.raises(ValidationError):
        make_raw_payload(media_type="")


def test_raw_payload_rejects_negative_byte_size() -> None:
    with pytest.raises(ValidationError):
        make_raw_payload(byte_size=-1)


def test_raw_payload_accepts_zero_byte_size_at_model_level() -> None:
    payload = make_raw_payload(byte_size=0)

    assert payload.byte_size == 0


def test_raw_payload_normalizes_timestamp_to_utc() -> None:
    timestamp = datetime(
        2026,
        12,
        29,
        12,
        0,
        tzinfo=UTC,
    )

    payload = make_raw_payload(created_at=timestamp)

    assert payload.created_at.tzinfo == UTC
    assert payload.created_at == timestamp


def test_raw_payload_rejects_naive_timestamp() -> None:
    naive_timestamp = datetime(2026, 12, 29, 12, 0)

    with pytest.raises(ValidationError):
        make_raw_payload(created_at=naive_timestamp)


def test_raw_payload_is_immutable() -> None:
    payload = make_raw_payload()

    with pytest.raises(ValidationError):
        payload.byte_size = 2048  # type: ignore[misc]


def test_raw_payload_rejects_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        make_raw_payload(unexpected_field="invalid")


# ---------------------------------------------------------------------------
# CollectionStatus
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("status", "expected_value"),
    [
        (CollectionStatus.RECEIVED, "received"),
        (CollectionStatus.NORMALIZED, "normalized"),
        (CollectionStatus.VALIDATED, "validated"),
        (CollectionStatus.PARTIAL, "partial"),
        (CollectionStatus.FAILED, "failed"),
    ],
)
def test_collection_status_values(
    status: CollectionStatus,
    expected_value: str,
) -> None:
    assert status.value == expected_value


# ---------------------------------------------------------------------------
# CollectionRun
# ---------------------------------------------------------------------------


def test_collection_accepts_valid_received_state() -> None:
    collection = make_collection()

    assert collection.status == CollectionStatus.RECEIVED
    assert collection.symbol == VALID_SYMBOL
    assert collection.payload_sha256 == VALID_SHA256
    assert collection.evidence_id is not None
    assert collection.provenance_id is not None
    assert collection.received_at is not None


def test_collection_generates_unique_identifier() -> None:
    first = make_collection()
    second = make_collection()

    assert first.collection_id != second.collection_id


def test_collection_normalizes_symbol_to_uppercase() -> None:
    collection = make_collection(symbol="petr4")

    assert collection.symbol == "PETR4"


@pytest.mark.parametrize(
    "invalid_symbol",
    [
        "",
        " ",
        "PETR 4",
        "PETR/4",
        "PETR$4",
    ],
)
def test_collection_rejects_invalid_symbol(
    invalid_symbol: str,
) -> None:
    with pytest.raises(ValidationError):
        make_collection(symbol=invalid_symbol)


def test_collection_rejects_naive_requested_at() -> None:
    with pytest.raises(ValidationError):
        make_collection(
            requested_at=datetime(2026, 12, 29, 15, 0)
        )


def test_collection_rejects_naive_received_at() -> None:
    with pytest.raises(ValidationError):
        make_collection(
            received_at=datetime(2026, 12, 29, 15, 0)
        )


def test_collection_normalizes_timestamps_to_utc() -> None:
    collection = make_collection()

    assert collection.requested_at.tzinfo == UTC
    assert collection.received_at is not None
    assert collection.received_at.tzinfo == UTC


def test_collection_rejects_received_before_requested() -> None:
    with pytest.raises(ValidationError):
        make_collection(
            received_at=NOW - timedelta(seconds=1)
        )


def test_collection_accepts_failed_before_response() -> None:
    collection = make_collection(
        evidence_id=None,
        provenance_id=None,
        payload_sha256=None,
        received_at=None,
        status=CollectionStatus.FAILED,
        error_code="CONNECTION_ERROR",
        error_message="Falha de conexão com a fonte.",
    )

    assert collection.status == CollectionStatus.FAILED
    assert collection.payload_sha256 is None
    assert collection.received_at is None
    assert collection.error_code == "CONNECTION_ERROR"


def test_collection_accepts_failed_after_response() -> None:
    collection = make_collection(
        status=CollectionStatus.FAILED,
        error_code="PARSER_ERROR",
        error_message="Falha durante a interpretação do payload.",
    )

    assert collection.status == CollectionStatus.FAILED
    assert collection.payload_sha256 == VALID_SHA256
    assert collection.received_at is not None


def test_collection_failed_requires_error_code() -> None:
    with pytest.raises(ValidationError):
        make_collection(
            status=CollectionStatus.FAILED,
            error_code=None,
            error_message="Falha sem código.",
        )


def test_collection_failed_requires_error_message() -> None:
    with pytest.raises(ValidationError):
        make_collection(
            status=CollectionStatus.FAILED,
            error_code="PARSER_ERROR",
            error_message=None,
        )


def test_collection_non_failed_rejects_error_fields() -> None:
    with pytest.raises(ValidationError):
        make_collection(
            status=CollectionStatus.RECEIVED,
            error_code="UNEXPECTED_ERROR",
            error_message="Erro incompatível com o estado.",
        )


def test_collection_non_failed_requires_payload() -> None:
    with pytest.raises(ValidationError):
        make_collection(
            payload_sha256=None,
            evidence_id=None,
            provenance_id=None,
            received_at=None,
            status=CollectionStatus.NORMALIZED,
        )


@pytest.mark.parametrize(
    "missing_field",
    [
        "payload_sha256",
        "evidence_id",
        "provenance_id",
        "received_at",
    ],
)
def test_collection_rejects_incomplete_received_metadata(
    missing_field: str,
) -> None:
    data: dict[str, object] = {
        "source_id": uuid4(),
        "evidence_id": uuid4(),
        "provenance_id": uuid4(),
        "payload_sha256": VALID_SHA256,
        "request_uri": "https://example.com/data",
        "symbol": VALID_SYMBOL,
        "interval": "1d",
        "price_basis": "adjusted",
        "parser_version": "1.0.0",
        "requested_at": NOW,
        "received_at": NOW + timedelta(seconds=1),
        "status": CollectionStatus.RECEIVED,
    }

    data[missing_field] = None

    with pytest.raises(ValidationError):
        CollectionRun.model_validate(data)


def test_collection_rejects_invalid_payload_hash() -> None:
    with pytest.raises(ValidationError):
        make_collection(payload_sha256="invalid")


def test_collection_is_immutable() -> None:
    collection = make_collection()

    with pytest.raises(ValidationError):
        collection.symbol = "VALE3"  # type: ignore[misc]


def test_collection_rejects_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        make_collection(unexpected_field="invalid")


# ---------------------------------------------------------------------------
# OHLCVObservation
# ---------------------------------------------------------------------------


def test_ohlcv_accepts_valid_observation() -> None:
    observation = make_observation()

    assert observation.symbol == VALID_SYMBOL
    assert observation.open == Decimal("35.10")
    assert observation.high == Decimal("36.20")
    assert observation.low == Decimal("34.90")
    assert observation.close == Decimal("35.80")
    assert observation.volume == Decimal("1250000")
    assert observation.trades == 15000


def test_ohlcv_generates_unique_identifier() -> None:
    first = make_observation()
    second = make_observation()

    assert first.observation_id != second.observation_id


def test_ohlcv_normalizes_symbol_to_uppercase() -> None:
    observation = make_observation(symbol="petr4")

    assert observation.symbol == "PETR4"


@pytest.mark.parametrize(
    "invalid_symbol",
    [
        "",
        " ",
        "PETR 4",
        "PETR/4",
    ],
)
def test_ohlcv_rejects_invalid_symbol(
    invalid_symbol: str,
) -> None:
    with pytest.raises(ValidationError):
        make_observation(symbol=invalid_symbol)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("open", Decimal("0")),
        ("high", Decimal("0")),
        ("low", Decimal("0")),
        ("close", Decimal("0")),
        ("adjusted_close", Decimal("0")),
    ],
)
def test_ohlcv_rejects_non_positive_prices(
    field: str,
    value: Decimal,
) -> None:
    with pytest.raises(ValidationError):
        make_observation(**{field: value})


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("open", Decimal("NaN")),
        ("high", Decimal("Infinity")),
        ("low", Decimal("-Infinity")),
        ("close", Decimal("NaN")),
        ("adjusted_close", Decimal("Infinity")),
        ("volume", Decimal("NaN")),
        ("volume", Decimal("Infinity")),
    ],
)
def test_ohlcv_rejects_non_finite_decimals(
    field: str,
    value: Decimal,
) -> None:
    with pytest.raises(ValidationError):
        make_observation(**{field: value})


def test_ohlcv_rejects_high_below_low() -> None:
    with pytest.raises(ValidationError):
        make_observation(
            high=Decimal("34.00"),
            low=Decimal("35.00"),
        )


def test_ohlcv_rejects_open_above_high() -> None:
    with pytest.raises(ValidationError):
        make_observation(
            open=Decimal("36.50"),
            high=Decimal("36.20"),
        )


def test_ohlcv_rejects_open_below_low() -> None:
    with pytest.raises(ValidationError):
        make_observation(
            open=Decimal("34.50"),
            low=Decimal("34.90"),
        )


def test_ohlcv_rejects_close_above_high() -> None:
    with pytest.raises(ValidationError):
        make_observation(
            close=Decimal("36.50"),
            high=Decimal("36.20"),
        )


def test_ohlcv_rejects_close_below_low() -> None:
    with pytest.raises(ValidationError):
        make_observation(
            close=Decimal("34.50"),
            low=Decimal("34.90"),
        )


def test_ohlcv_accepts_zero_volume() -> None:
    observation = make_observation(volume=Decimal("0"))

    assert observation.volume == Decimal("0")


def test_ohlcv_rejects_negative_volume() -> None:
    with pytest.raises(ValidationError):
        make_observation(volume=Decimal("-1"))


def test_ohlcv_accepts_zero_trades() -> None:
    observation = make_observation(trades=0)

    assert observation.trades == 0


def test_ohlcv_rejects_negative_trades() -> None:
    with pytest.raises(ValidationError):
        make_observation(trades=-1)


def test_ohlcv_rejects_non_integer_trades() -> None:
    with pytest.raises(ValidationError):
        make_observation(trades=1.5)


def test_ohlcv_rejects_negative_ordinal() -> None:
    with pytest.raises(ValidationError):
        make_observation(ordinal=-1)


def test_ohlcv_accepts_zero_ordinal() -> None:
    observation = make_observation(ordinal=0)

    assert observation.ordinal == 0


def test_ohlcv_adjusted_close_is_optional() -> None:
    observation = make_observation(adjusted_close=None)

    assert observation.adjusted_close is None


def test_ohlcv_is_immutable() -> None:
    observation = make_observation()

    with pytest.raises(ValidationError):
        observation.close = Decimal("36.00")  # type: ignore[misc]


def test_ohlcv_rejects_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        make_observation(unexpected_field="invalid")


# ---------------------------------------------------------------------------
# PersistedQualityFinding
# ---------------------------------------------------------------------------


def test_quality_finding_accepts_valid_data() -> None:
    finding = make_quality_finding()

    assert finding.message == "Achado de teste."
    assert finding.field == "close"
    assert finding.symbol == VALID_SYMBOL
    assert finding.details["expected"] == 35.80


def test_quality_finding_generates_unique_identifier() -> None:
    first = make_quality_finding()
    second = make_quality_finding()

    assert first.finding_id != second.finding_id


def test_quality_finding_requires_message() -> None:
    with pytest.raises(ValidationError):
        make_quality_finding(message="")


def test_quality_finding_rejects_invalid_code() -> None:
    with pytest.raises(ValidationError):
        make_quality_finding(code="INVALID_CODE")


def test_quality_finding_rejects_invalid_severity() -> None:
    with pytest.raises(ValidationError):
        make_quality_finding(severity="INVALID_SEVERITY")


def test_quality_finding_details_are_immutable() -> None:
    finding = make_quality_finding()

    with pytest.raises(TypeError):
        finding.details["new_key"] = "new_value"  # type: ignore[index]


def test_quality_finding_rejects_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        make_quality_finding(unexpected_field="invalid")


# ---------------------------------------------------------------------------
# PersistedQualityAssessment
# ---------------------------------------------------------------------------


def test_quality_assessment_accepts_valid_data() -> None:
    assessment = make_quality_assessment()

    assert assessment.quality == DataQuality.UNVERIFIED
    assert assessment.observations_count == 1
    assert assessment.structural_validation_passed is True
    assert assessment.calendar_validation_performed is False
    assert assessment.findings == ()


def test_quality_assessment_generates_unique_identifier() -> None:
    first = make_quality_assessment()
    second = make_quality_assessment()

    assert first.assessment_id != second.assessment_id


def test_quality_assessment_rejects_negative_observation_count() -> None:
    with pytest.raises(ValidationError):
        make_quality_assessment(observations_count=-1)


def test_quality_assessment_accepts_zero_observations() -> None:
    assessment = make_quality_assessment(observations_count=0)

    assert assessment.observations_count == 0


def test_quality_assessment_rejects_naive_timestamp() -> None:
    with pytest.raises(ValidationError):
        make_quality_assessment(
            assessed_at=datetime(2026, 12, 29, 15, 0)
        )


def test_quality_assessment_normalizes_timestamp_to_utc() -> None:
    assessment = make_quality_assessment()

    assert assessment.assessed_at.tzinfo == UTC


def test_quality_assessment_accepts_findings() -> None:
    finding = make_quality_finding()

    assessment = make_quality_assessment(
        findings=(finding,)
    )

    assert len(assessment.findings) == 1
    assert assessment.findings[0] == finding


def test_quality_assessment_rejects_invalid_quality() -> None:
    with pytest.raises(ValidationError):
        make_quality_assessment(quality="INVALID_QUALITY")


def test_quality_assessment_is_immutable() -> None:
    assessment = make_quality_assessment()

    with pytest.raises(ValidationError):
        assessment.observations_count = 10  # type: ignore[misc]


def test_quality_assessment_rejects_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        make_quality_assessment(unexpected_field="invalid")