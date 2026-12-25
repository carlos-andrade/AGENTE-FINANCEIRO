
"""Testes de formato, checksum e revalidação de identificadores ISIN."""

from uuid import uuid4

import pytest
from pydantic import ValidationError

from agente_financeiro.core.enums import (
    ExternalIdentifierType,
    IdentifierEntityType,
)
from agente_financeiro.core.identifiers import ExternalIdentifier

VALID_ISIN = "US0378331005"
INVALID_CHECKSUM_ISIN = "US0378331006"


def create_isin(value: str = VALID_ISIN) -> ExternalIdentifier:
    """Cria um identificador ISIN associado a um instrumento."""
    return ExternalIdentifier(
        entity_id=uuid4(),
        entity_type=IdentifierEntityType.INSTRUMENT,
        identifier_type=ExternalIdentifierType.ISIN,
        value=value,
        namespace="test",
    )


def test_isin_accepts_valid_checksum() -> None:
    identifier = create_isin()

    assert identifier.value == VALID_ISIN


def test_isin_rejects_invalid_checksum() -> None:
    with pytest.raises(ValidationError):
        create_isin(INVALID_CHECKSUM_ISIN)


def test_isin_normalizes_lowercase_to_uppercase() -> None:
    identifier = create_isin("us0378331005")

    assert identifier.value == VALID_ISIN


def test_isin_rejects_non_alphabetic_country_code() -> None:
    with pytest.raises(ValidationError):
        create_isin("1S0378331005")


def test_isin_rejects_non_ascii_character() -> None:
    # O zero na posição indicada é um caractere Unicode de largura completa.
    with pytest.raises(ValidationError):
        create_isin("US03783310０5")


def test_isin_rejects_non_ascii_check_digit() -> None:
    # O último caractere é o algarismo cinco arábico, não ASCII.
    with pytest.raises(ValidationError):
        create_isin("US037833100٥")


def test_isin_assignment_rejects_invalid_checksum() -> None:
    identifier = create_isin()

    with pytest.raises(ValidationError):
        identifier.value = INVALID_CHECKSUM_ISIN

    # A atribuição inválida não deve corromper o estado anterior.
    assert identifier.value == VALID_ISIN
