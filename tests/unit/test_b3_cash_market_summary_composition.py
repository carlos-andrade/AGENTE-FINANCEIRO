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
)
from agente_financeiro.agents.b3.market_summary.composition import (
    build_b3_cash_market_summary_service,
)
from agente_financeiro.agents.b3.market_summary.service import B3DailySummaryStatus

TRADING_DATE = date(2026, 12, 28)
HEADER = ";".join(EXPECTED_COLUMNS)
ROW = (
    "2026-12-28;PETR4;BRPETRACNPR6;CASH;76,13;82,97;79,00;81,65;5,89;0;0;77,11;"
    "70448;4780000;378390000,00"
)
PAYLOAD = f"Status do Arquivo: Final\n{HEADER}\n{ROW}\n".encode()


class FakeB3FileProvider:
    def __init__(self, payload: bytes = PAYLOAD) -> None:
        source_id = uuid4()
        evidence_id = uuid4()
        provenance_id = uuid4()
        digest = hashlib.sha256(payload).hexdigest()
        self.metadata = SimpleNamespace(
            source=SimpleNamespace(
                source_id=source_id,
                namespace="b3",
                name="B3 Trade Information Consolidated File",
            )
        )
        self.result = SimpleNamespace(
            payload_bytes=payload,
            payload_sha256=digest,
            received_at=datetime(2026, 12, 29, 1, tzinfo=UTC),
            evidence=SimpleNamespace(evidence_id=evidence_id, source_id=source_id),
            provenance=SimpleNamespace(
                provenance_id=provenance_id,
                source_id=source_id,
                evidence_ids=(evidence_id,),
                payload_sha256=digest,
            ),
        )

    def get_result(self, trading_date: date) -> object:
        return self.result


class FakeBrapiProvider:
    def __init__(self, *, closing_price: Decimal = Decimal("81.65")) -> None:
        source_id = uuid4()
        evidence_id = uuid4()
        provenance_id = uuid4()
        self.metadata = SimpleNamespace(
            source=SimpleNamespace(
                source_id=source_id,
                namespace="brapi",
                name="BRAPI",
            ),
            is_synthetic=False,
        )
        self.result = SimpleNamespace(
            bars=(
                SimpleNamespace(
                    trading_date=TRADING_DATE,
                    open=Decimal("76.51"),
                    high=Decimal("82.97"),
                    low=Decimal("76.13"),
                    close=closing_price,
                    volume=Decimal("4780000"),
                ),
                SimpleNamespace(
                    trading_date=date(2026, 12, 27),
                    open=Decimal("77.00"),
                    high=Decimal("78.00"),
                    low=Decimal("76.00"),
                    close=Decimal("77.11"),
                    volume=Decimal("100"),
                ),
            ),
            received_at=datetime(2026, 12, 29, 1, tzinfo=UTC),
            evidence=SimpleNamespace(evidence_id=evidence_id),
            provenance=SimpleNamespace(provenance_id=provenance_id),
            payload_sha256="a" * 64,
        )
        self.calls: list[str] = []

    def get_result(self, symbol: str) -> object:
        self.calls.append(symbol)
        return self.result


def equity() -> B3InstrumentIdentity:
    return B3InstrumentIdentity(
        symbol="PETR4",
        instrument_class=B3InstrumentClass.EQUITY,
        isin="BRPETRACNPR6",
    )


def test_composition_builds_complete_equity_summary_when_sources_agree() -> None:
    brapi = FakeBrapiProvider()
    service = build_b3_cash_market_summary_service(
        instrument_class=B3InstrumentClass.EQUITY,
        b3_file_provider=FakeB3FileProvider(),
        brapi_provider=brapi,
    )

    result = service.build(instrument=equity(), trading_date=TRADING_DATE)

    assert result.status == B3DailySummaryStatus.COMPLETE
    assert result.summary is not None
    assert result.summary.opening_price == Decimal("76.51")
    assert result.summary.previous_close == Decimal("77.11")
    assert result.summary.financial_volume == Decimal("378390000.00")
    assert result.summary.trade_count == 70448
    assert result.summary.traded_quantity == Decimal("4780000")
    assert brapi.calls == ["PETR4"]


def test_composition_blocks_conflicting_brapi_and_b3_closing_prices() -> None:
    service = build_b3_cash_market_summary_service(
        instrument_class=B3InstrumentClass.EQUITY,
        b3_file_provider=FakeB3FileProvider(),
        brapi_provider=FakeBrapiProvider(closing_price=Decimal("81.70")),
    )

    result = service.build(instrument=equity(), trading_date=TRADING_DATE)

    assert result.status == B3DailySummaryStatus.CONFLICTED
    assert result.summary is None
    assert any(
        item.metric_name.value == "closing_price"
        for item in result.reconciliation.conflicts
    )


def test_non_equity_composition_does_not_include_brapi() -> None:
    brapi = FakeBrapiProvider()
    service = build_b3_cash_market_summary_service(
        instrument_class=B3InstrumentClass.ETF,
        b3_file_provider=FakeB3FileProvider(),
    )
    instrument = equity().model_copy(
        update={"instrument_class": B3InstrumentClass.ETF, "symbol": "BOVA11"}
    )

    result = service.build(instrument=instrument, trading_date=TRADING_DATE)

    assert result.status == B3DailySummaryStatus.UNAVAILABLE
    assert result.summary is None
    assert brapi.calls == []


def test_composition_rejects_derivative_class() -> None:
    with pytest.raises(ValueError, match="fora do escopo"):
        build_b3_cash_market_summary_service(
            instrument_class=B3InstrumentClass.OPTION,
            b3_file_provider=FakeB3FileProvider(),
        )


def test_composition_rejects_brapi_for_non_equity_class() -> None:
    with pytest.raises(ValueError, match="BRAPI"):
        build_b3_cash_market_summary_service(
            instrument_class=B3InstrumentClass.ETF,
            b3_file_provider=FakeB3FileProvider(),
            brapi_provider=FakeBrapiProvider(),
        )
