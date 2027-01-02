import hashlib
from datetime import UTC, date, datetime
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest

from agente_financeiro.agents.b3.instruments.contracts import (
    B3InstrumentClass,
    B3InstrumentIdentity,
)
from agente_financeiro.agents.b3.market_summary.adapters.bdi_equities import (
    EXPECTED_COLUMNS,
    B3EquitiesDailySummaryAdapter,
    parse_trade_information_csv,
)

TRADING_DATE = date(2026, 12, 28)
HEADER = ";".join(EXPECTED_COLUMNS)
ROW = (
    "2026-12-28;PETR4;BRPETRACNPR6;CASH;35,10;36,20;35,70;"
    "36,00;1,20;0;0;35,50;12345;987654;35.432.100,50"
)
PAYLOAD = f"Status do Arquivo: Final\\n{HEADER}\\n{ROW}\\n".encode()


class FakeProvider:
    def __init__(self, payload: bytes = PAYLOAD):
        source_id = uuid4()
        evidence_id = uuid4()
        provenance_id = uuid4()
        payload_hash = hashlib.sha256(payload).hexdigest()
        self.metadata = SimpleNamespace(
            source=SimpleNamespace(
                source_id=source_id,
                namespace="b3",
                name="B3 Trade Information Consolidated File",
            )
        )
        self.response = SimpleNamespace(
            payload_bytes=payload,
            payload_sha256=payload_hash,
            received_at=datetime(2026, 12, 29, 1, tzinfo=UTC),
            evidence=SimpleNamespace(
                evidence_id=evidence_id,
                source_id=source_id,
            ),
            provenance=SimpleNamespace(
                provenance_id=provenance_id,
                source_id=source_id,
                evidence_ids=(evidence_id,),
                payload_sha256=payload_hash,
            ),
        )

    def get_result(self, trading_date):
        return self.response


@pytest.fixture
def instrument():
    return B3InstrumentIdentity(
        symbol="PETR4",
        instrument_class=B3InstrumentClass.EQUITY,
        isin="BRPETRACNPR6",
    )


def test_parser_accepts_final_file_and_exact_layout():
    assert len(parse_trade_information_csv(PAYLOAD)) == 1


@pytest.mark.parametrize(
    "status",
    ["Status do Arquivo: Em processamento", ""],
)
def test_parser_rejects_non_final_file(status):
    payload = f"{status}\\n{HEADER}\\n{ROW}".encode()
    with pytest.raises(ValueError):
        parse_trade_information_csv(payload)


def test_adapter_maps_only_supported_metrics(instrument):
    observations = B3EquitiesDailySummaryAdapter(FakeProvider()).get_observations(
        instrument,
        TRADING_DATE,
    )
    mapped = {item.metric_name.value: item.value for item in observations}
    assert mapped == {
        "low_price": Decimal("35.10"),
        "high_price": Decimal("36.20"),
        "closing_price": Decimal("36.00"),
        "trade_count": 12345,
        "traded_quantity": 987654,
        "financial_volume": Decimal("35432100.50"),
    }
    assert "opening_price" not in mapped
    assert "previous_close" not in mapped


def test_adapter_returns_empty_when_identity_does_not_match(instrument):
    other = B3InstrumentIdentity(
        symbol="VALE3",
        instrument_class=B3InstrumentClass.EQUITY,
        isin="BRVALEACNOR0",
    )
    assert B3EquitiesDailySummaryAdapter(FakeProvider()).get_observations(
        other,
        TRADING_DATE,
    ) == ()


def test_adapter_rejects_derivative(instrument):
    derivative = instrument.model_copy(
        update={"instrument_class": B3InstrumentClass.OPTION}
    )
    with pytest.raises(ValueError):
        B3EquitiesDailySummaryAdapter(FakeProvider()).get_observations(
            derivative,
            TRADING_DATE,
        )


def test_adapter_rejects_duplicate_identity(instrument):
    duplicate = PAYLOAD + ROW.encode() + b"\\n"
    with pytest.raises(ValueError, match="duplicados"):
        B3EquitiesDailySummaryAdapter(FakeProvider(duplicate)).get_observations(
            instrument,
            TRADING_DATE,
        )


def test_adapter_rejects_payload_hash_mismatch(instrument):
    provider = FakeProvider()
    provider.response.payload_sha256 = "0" * 64
    with pytest.raises(ValueError, match="Hash SHA-256"):
        B3EquitiesDailySummaryAdapter(provider).get_observations(
            instrument,
            TRADING_DATE,
        )


def test_adapter_rejects_missing_isin():
    item = B3InstrumentIdentity(
        symbol="PETR4",
        instrument_class=B3InstrumentClass.EQUITY,
    )
    with pytest.raises(ValueError, match="ISIN"):
        B3EquitiesDailySummaryAdapter(FakeProvider()).get_observations(
            item,
            TRADING_DATE,
        )
