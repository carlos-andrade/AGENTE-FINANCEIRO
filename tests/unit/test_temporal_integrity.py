
"""Testes de integridade da temporalidade bitemporal."""

from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

import pytest
from pydantic import ValidationError

from agente_financeiro.core.enums import (
    ExternalIdentifierType,
    IdentifierEntityType,
)
from agente_financeiro.core.identifiers import ExternalIdentifier

VALID_ISIN = "US0378331005"
UTC = UTC


def create_identifier(**overrides: object) -> ExternalIdentifier:
    """Cria um identificador ISIN com temporalidade configurável."""
    data: dict[str, object] = {
        "entity_id": uuid4(),
        "entity_type": IdentifierEntityType.INSTRUMENT,
        "identifier_type": ExternalIdentifierType.ISIN,
        "value": VALID_ISIN,
        "namespace": "test",
    }
    data.update(overrides)

    return ExternalIdentifier(**data)


def test_validity_dates_can_be_absent() -> None:
    identifier = create_identifier()

    assert identifier.valid_from is None
    assert identifier.valid_until is None


def test_validity_interval_accepts_consecutive_dates() -> None:
    identifier = create_identifier(
        valid_from=date(2026, 1, 1),
        valid_until=date(2026, 2, 1),
    )

    assert identifier.valid_from == date(2026, 1, 1)
    assert identifier.valid_until == date(2026, 2, 1)


def test_validity_interval_rejects_end_before_start() -> None:
    with pytest.raises(ValidationError):
        create_identifier(
            valid_from=date(2026, 2, 1),
            valid_until=date(2026, 1, 1),
        )


def test_recorded_at_is_generated_in_utc() -> None:
    identifier = create_identifier()

    assert isinstance(identifier.recorded_at, datetime)
    assert identifier.recorded_at.tzinfo is not None
    assert identifier.recorded_at.utcoffset() == timedelta(0)


def test_recorded_at_accepts_aware_datetime() -> None:
    timestamp = datetime(2026, 12, 25, 10, 30, tzinfo=UTC)

    identifier = create_identifier(recorded_at=timestamp)

    assert identifier.recorded_at == timestamp


def test_recorded_at_normalizes_non_utc_offset() -> None:
    original = datetime.fromisoformat("2026-12-25T13:30:00+03:00")

    identifier = create_identifier(recorded_at=original)

    assert identifier.recorded_at == datetime(
        2026, 12, 25, 10, 30, tzinfo=UTC
    )


def test_recorded_at_rejects_naive_datetime() -> None:
    with pytest.raises(ValidationError):
        create_identifier(
            recorded_at=datetime(2026, 12, 25, 10, 30)
        )


def test_superseded_at_can_be_absent() -> None:
    identifier = create_identifier()

    assert identifier.superseded_at is None


def test_superseded_at_accepts_later_timestamp() -> None:
    recorded = datetime(2026, 12, 25, 10, 0, tzinfo=UTC)
    superseded = datetime(2026, 12, 25, 11, 0, tzinfo=UTC)

    identifier = create_identifier(
        recorded_at=recorded,
        superseded_at=superseded,
    )

    assert identifier.superseded_at == superseded


def test_superseded_at_rejects_timestamp_before_recorded_at() -> None:
    recorded = datetime(2026, 12, 25, 10, 0, tzinfo=UTC)
    superseded = datetime(2026, 12, 25, 9, 0, tzinfo=UTC)

    with pytest.raises(ValidationError):
        create_identifier(
            recorded_at=recorded,
            superseded_at=superseded,
        )


def test_superseded_at_rejects_naive_datetime() -> None:
    with pytest.raises(ValidationError):
        create_identifier(
            superseded_at=datetime(2026, 12, 25, 11, 0)
        )
