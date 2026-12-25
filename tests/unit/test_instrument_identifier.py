
"""Testes unitários dos modelos de identidade financeira."""

from datetime import date
from uuid import UUID, uuid4

import pytest
from pydantic import TypeAdapter, ValidationError

from agente_financeiro.core.enums import (
    AssetClass,
    Domain,
    ExternalIdentifierType,
    IdentifierEntityType,
    InstrumentType,
)
from agente_financeiro.core.identifiers import (
    ExternalIdentifier,
    InstrumentIdentity,
    ListingIdentity,
    MarketIdentity,
)


def create_instrument(**overrides: object) -> InstrumentIdentity:
    """Cria um instrumento válido para os testes."""

    data: dict[str, object] = {
        "domain": Domain.B3,
        "asset_class": AssetClass.EQUITY,
        "instrument_type": InstrumentType.STOCK,
        "canonical_name": "Petrobras PN",
        "issuer": "Petrobras",
    }

    data.update(overrides)

    return TypeAdapter(InstrumentIdentity).validate_python(data)


def create_market(**overrides: object) -> MarketIdentity:
    """Cria um mercado válido para os testes."""

    data: dict[str, object] = {
        "name": "B3",
        "mic": "XSAO",
        "country_code": "BR",
    }

    data.update(overrides)

    return TypeAdapter(MarketIdentity).validate_python(data)


def create_listing(**overrides: object) -> ListingIdentity:
    """Cria uma listagem válida para os testes."""

    instrument = create_instrument()

    data: dict[str, object] = {
        "instrument_id": instrument.instrument_id,
        "symbol": "PETR4",
        "exchange": "B3",
        "mic": "xsao",
        "quote_currency": "brl",
    }

    data.update(overrides)

    return TypeAdapter(ListingIdentity).validate_python(data)


def create_external_identifier(**overrides: object) -> ExternalIdentifier:
    """Cria um identificador externo válido para os testes."""

    instrument = create_instrument()

    data: dict[str, object] = {
        "entity_id": instrument.instrument_id,
        "entity_type": IdentifierEntityType.INSTRUMENT,
        "identifier_type": ExternalIdentifierType.ISIN,
        "value": "brPETRACNOR9",
        "namespace": "B3",
    }

    data.update(overrides)

    return TypeAdapter(ExternalIdentifier).validate_python(data)


# InstrumentIdentity


def test_instrument_generates_uuid() -> None:
    instrument = create_instrument()

    assert isinstance(instrument.instrument_id, UUID)


def test_instrument_generates_distinct_uuids() -> None:
    first = create_instrument()
    second = create_instrument()

    assert first.instrument_id != second.instrument_id


def test_instrument_normalizes_canonical_name_whitespace() -> None:
    instrument = create_instrument(canonical_name="  Petrobras PN  ")

    assert instrument.canonical_name == "Petrobras PN"


def test_instrument_rejects_empty_canonical_name() -> None:
    with pytest.raises(ValidationError):
        create_instrument(canonical_name="")


def test_instrument_rejects_undeclared_fields() -> None:
    with pytest.raises(ValidationError):
        create_instrument(unexpected_field="invalid")


# MarketIdentity


def test_market_generates_uuid() -> None:
    market = create_market()

    assert isinstance(market.market_id, UUID)


def test_market_generates_distinct_uuids() -> None:
    first = create_market()
    second = create_market()

    assert first.market_id != second.market_id


def test_market_normalizes_mic() -> None:
    market = create_market(mic="xsao")

    assert market.mic == "XSAO"


def test_market_normalizes_country_code() -> None:
    market = create_market(country_code="br")

    assert market.country_code == "BR"


def test_market_accepts_missing_optional_mic() -> None:
    market = create_market(mic=None)

    assert market.mic is None


def test_market_rejects_invalid_mic_characters() -> None:
    with pytest.raises(ValidationError):
        create_market(mic="XS@O")


def test_market_rejects_invalid_country_code_characters() -> None:
    with pytest.raises(ValidationError):
        create_market(country_code="B1")


def test_market_rejects_undeclared_fields() -> None:
    with pytest.raises(ValidationError):
        create_market(unexpected_field="invalid")


# ListingIdentity


def test_listing_generates_uuid() -> None:
    listing = create_listing()

    assert isinstance(listing.listing_id, UUID)


def test_listing_references_instrument() -> None:
    instrument = create_instrument()

    listing = create_listing(instrument_id=instrument.instrument_id)

    assert listing.instrument_id == instrument.instrument_id


def test_listing_accepts_market_id_as_market_context() -> None:
    market = create_market()

    listing = create_listing(
        market_id=market.market_id,
        exchange=None,
        mic=None,
    )

    assert listing.market_id == market.market_id


def test_listing_normalizes_mic() -> None:
    listing = create_listing(mic="xsao")

    assert listing.mic == "XSAO"


def test_listing_normalizes_quote_currency() -> None:
    listing = create_listing(quote_currency="brl")

    assert listing.quote_currency == "BRL"


def test_listing_preserves_symbol_case() -> None:
    listing = create_listing(symbol="btcUSDT")

    assert listing.symbol == "btcUSDT"


def test_listing_rejects_missing_market_context() -> None:
    with pytest.raises(ValidationError):
        create_listing(
            market_id=None,
            exchange=None,
            mic=None,
        )


def test_listing_rejects_invalid_mic_characters() -> None:
    with pytest.raises(ValidationError):
        create_listing(mic="XS@O")


# ExternalIdentifier — ISIN


def test_external_identifier_generates_uuid() -> None:
    identifier = create_external_identifier()

    assert isinstance(identifier.identifier_id, UUID)


def test_external_identifier_normalizes_isin() -> None:
    identifier = create_external_identifier(value="brPETRACNOR9")

    assert identifier.value == "BRPETRACNOR9"


def test_external_identifier_normalizes_namespace() -> None:
    identifier = create_external_identifier(namespace=" B3 ")

    assert identifier.namespace == "b3"


def test_external_identifier_rejects_invalid_isin_length() -> None:
    with pytest.raises(ValidationError):
        create_external_identifier(value="BRPETR")


def test_isin_must_identify_instrument() -> None:
    with pytest.raises(ValidationError):
        create_external_identifier(
            entity_type=IdentifierEntityType.LISTING,
        )


# ExternalIdentifier — TICKER


def test_ticker_must_identify_listing() -> None:
    with pytest.raises(ValidationError):
        create_external_identifier(
            identifier_type=ExternalIdentifierType.TICKER,
            entity_type=IdentifierEntityType.INSTRUMENT,
        )


def test_ticker_requires_market_scope() -> None:
    listing = create_listing()

    with pytest.raises(ValidationError):
        create_external_identifier(
            entity_id=listing.listing_id,
            entity_type=IdentifierEntityType.LISTING,
            identifier_type=ExternalIdentifierType.TICKER,
            value="PETR4",
            scope=None,
        )


def test_ticker_accepts_listing_and_scope() -> None:
    listing = create_listing()

    identifier = create_external_identifier(
        entity_id=listing.listing_id,
        entity_type=IdentifierEntityType.LISTING,
        identifier_type=ExternalIdentifierType.TICKER,
        value="PETR4",
        scope="B3:XSAO",
    )

    assert identifier.entity_type == IdentifierEntityType.LISTING
    assert identifier.scope == "B3:XSAO"


# ExternalIdentifier — SERIES_CODE


def test_series_code_requires_economic_series() -> None:
    with pytest.raises(ValidationError):
        create_external_identifier(
            identifier_type=ExternalIdentifierType.SERIES_CODE,
            entity_type=IdentifierEntityType.INSTRUMENT,
        )


# ExternalIdentifier — MIC


def test_mic_must_identify_market() -> None:
    with pytest.raises(ValidationError):
        create_external_identifier(
            identifier_type=ExternalIdentifierType.MIC,
            entity_type=IdentifierEntityType.INSTRUMENT,
            value="XSAO",
        )


def test_mic_accepts_market_and_normalizes_value() -> None:
    market = create_market()

    identifier = create_external_identifier(
        entity_id=market.market_id,
        entity_type=IdentifierEntityType.MARKET,
        identifier_type=ExternalIdentifierType.MIC,
        value="xsao",
    )

    assert identifier.entity_type == IdentifierEntityType.MARKET
    assert identifier.value == "XSAO"


def test_mic_rejects_invalid_length() -> None:
    market = create_market()

    with pytest.raises(ValidationError):
        create_external_identifier(
            entity_id=market.market_id,
            entity_type=IdentifierEntityType.MARKET,
            identifier_type=ExternalIdentifierType.MIC,
            value="XSA",
        )


# ExternalIdentifier — CRYPTO CONTRACT


def test_contract_identifier_requires_crypto_contract() -> None:
    with pytest.raises(ValidationError):
        create_external_identifier(
            identifier_type=ExternalIdentifierType.CONTRACT,
            entity_type=IdentifierEntityType.CRYPTO_ASSET,
            value="0x123456",
            scope="ethereum",
        )


def test_contract_identifier_requires_network_scope() -> None:
    with pytest.raises(ValidationError):
        create_external_identifier(
            entity_type=IdentifierEntityType.CRYPTO_CONTRACT,
            identifier_type=ExternalIdentifierType.CONTRACT,
            value="0x123456",
            scope=None,
        )


def test_contract_identifier_accepts_crypto_contract_and_network() -> None:
    identifier = create_external_identifier(
        entity_type=IdentifierEntityType.CRYPTO_CONTRACT,
        identifier_type=ExternalIdentifierType.CONTRACT,
        value="0x123456",
        scope="ethereum",
    )

    assert identifier.entity_type == IdentifierEntityType.CRYPTO_CONTRACT
    assert identifier.scope == "ethereum"


# ExternalIdentifier — BLOCKCHAIN_ADDRESS


def test_blockchain_address_rejects_crypto_asset() -> None:
    with pytest.raises(ValidationError):
        create_external_identifier(
            entity_type=IdentifierEntityType.CRYPTO_ASSET,
            identifier_type=ExternalIdentifierType.BLOCKCHAIN_ADDRESS,
            value="0x123456",
            scope="ethereum",
        )


def test_blockchain_address_rejects_instrument() -> None:
    with pytest.raises(ValidationError):
        create_external_identifier(
            entity_type=IdentifierEntityType.INSTRUMENT,
            identifier_type=ExternalIdentifierType.BLOCKCHAIN_ADDRESS,
            value="0x123456",
            scope="ethereum",
        )


def test_blockchain_address_requires_network_scope() -> None:
    with pytest.raises(ValidationError):
        create_external_identifier(
            entity_type=IdentifierEntityType.CRYPTO_CONTRACT,
            identifier_type=ExternalIdentifierType.BLOCKCHAIN_ADDRESS,
            value="0x123456",
            scope=None,
        )


def test_blockchain_address_accepts_crypto_contract_and_network() -> None:
    identifier = create_external_identifier(
        entity_type=IdentifierEntityType.CRYPTO_CONTRACT,
        identifier_type=ExternalIdentifierType.BLOCKCHAIN_ADDRESS,
        value="0x123456",
        scope="ethereum",
    )

    assert identifier.entity_type == IdentifierEntityType.CRYPTO_CONTRACT
    assert identifier.scope == "ethereum"


def test_blockchain_address_accepts_crypto_wallet_and_network() -> None:
    identifier = create_external_identifier(
        entity_id=uuid4(),
        entity_type=IdentifierEntityType.CRYPTO_WALLET,
        identifier_type=ExternalIdentifierType.BLOCKCHAIN_ADDRESS,
        value="0x123456",
        scope="ethereum",
    )

    assert identifier.entity_type == IdentifierEntityType.CRYPTO_WALLET
    assert identifier.scope == "ethereum"


# ExternalIdentifier — NETWORK_CODE


def test_network_code_requires_crypto_network() -> None:
    with pytest.raises(ValidationError):
        create_external_identifier(
            identifier_type=ExternalIdentifierType.NETWORK_CODE,
            entity_type=IdentifierEntityType.CRYPTO_ASSET,
            value="ethereum",
        )


def test_network_code_accepts_crypto_network() -> None:
    identifier = create_external_identifier(
        entity_id=uuid4(),
        entity_type=IdentifierEntityType.CRYPTO_NETWORK,
        identifier_type=ExternalIdentifierType.NETWORK_CODE,
        value="ethereum",
    )

    assert identifier.entity_type == IdentifierEntityType.CRYPTO_NETWORK
    assert identifier.value == "ETHEREUM"


# ExternalIdentifier — VALIDATION AND COMMON RULES


def test_external_identifier_rejects_empty_namespace() -> None:
    with pytest.raises(ValidationError):
        create_external_identifier(namespace=" ")


def test_external_identifier_rejects_empty_scope() -> None:
    with pytest.raises(ValidationError):
        create_external_identifier(scope=" ")


def test_external_identifier_rejects_invalid_validity_period() -> None:
    with pytest.raises(ValidationError):
        create_external_identifier(
            valid_from=date(2026, 12, 31),
            valid_until=date(2026, 1, 1),
        )


def test_external_identifier_accepts_validity_period() -> None:
    identifier = create_external_identifier(
        valid_from=date(2026, 1, 1),
        valid_until=date(2026, 12, 31),
    )

    assert identifier.valid_from == date(2026, 1, 1)
    assert identifier.valid_until == date(2026, 12, 31)


def test_external_identifier_rejects_undeclared_fields() -> None:
    with pytest.raises(ValidationError):
        create_external_identifier(unexpected_field="invalid")
