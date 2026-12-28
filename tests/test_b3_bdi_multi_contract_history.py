"""Testes offline do executor histórico multi-contrato."""

from __future__ import annotations

import hashlib
import importlib.util
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from agente_financeiro.agents.b3.bdi import (
    B3BDIConsolidatedTradesProvider,
    B3BDIQuery,
)

SCRIPT_PATH = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "run_b3_bdi_multi_contract_history.py"
)
SPEC = importlib.util.spec_from_file_location(
    "b3_bdi_multi_contract_history",
    SCRIPT_PATH,
)
assert SPEC is not None
assert SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

CONTRACTS = MODULE.CONTRACTS
dates_between = MODULE.dates_between
make_evidence = MODULE.make_evidence
stable_source_id = MODULE.stable_source_id


def test_contract_universe_has_six_unique_ticker_isin_pairs() -> None:
    assert len(CONTRACTS) == 6
    assert len({item["ticker"] for item in CONTRACTS}) == 6
    assert len({item["isin"] for item in CONTRACTS}) == 6


def test_source_id_is_stable_between_calls() -> None:
    assert stable_source_id() == stable_source_id()


def test_evidence_binds_payload_hash_and_source() -> None:
    source_id = stable_source_id()
    digest = "a" * 64
    evidence = make_evidence(source_id, date(2026, 12, 23), digest)
    assert evidence.source_id == source_id
    assert evidence.content_sha256 == digest
    assert evidence.source_record_id == "2026-12-23"


def test_date_range_is_inclusive() -> None:
    assert list(dates_between(date(2026, 1, 1), date(2026, 1, 3))) == [
        date(2026, 1, 1),
        date(2026, 1, 2),
        date(2026, 1, 3),
    ]


def test_existing_bdi_parser_builds_exact_contract_record() -> None:
    csv_payload = (
        b"Ticker symbol;ISIN code;Segment;Opening price;Minimum price;Maximum price;"
        b"Trade average price;Last price;Oscillation;Adjusted quote;Adjusted quote tax;"
        b"Previous adjusted quote tax;Reference price;Variation;Settlement value per contract (R$);"
        b"Last buy order;Last sell order;Trade quantity;Financial instrument quantity;"
        b"National financial volume\n"
        b"WING26;BRBMEFWIN3K1;FINANCIAL;167000;165610;167910;166000;165720;"
        b"0;0;0;0;0;0;0;0;0;307950;658098;21931833796\n"
    )
    rows = B3BDIConsolidatedTradesProvider._decode_csv(csv_payload)
    query = B3BDIQuery(
        trading_date=date(2026, 12, 15),
        ticker="WING26",
        isin="BRBMEFWIN3K1",
    )
    trade = B3BDIConsolidatedTradesProvider._build_record(
        rows[0],
        query=query,
        payload_sha256=hashlib.sha256(csv_payload).hexdigest(),
    )
    assert trade.ticker == "WING26"
    assert trade.trade_quantity == 307950
    assert trade.national_financial_volume == Decimal("21931833796")


def test_duplicate_contract_identity_is_rejected_by_fixture() -> None:
    duplicate = CONTRACTS + ({"ticker": "WING26", "isin": "BRBMEFWIN3K1"},)
    with pytest.raises(AssertionError):
        assert len({item["ticker"] for item in duplicate}) == len(duplicate)
