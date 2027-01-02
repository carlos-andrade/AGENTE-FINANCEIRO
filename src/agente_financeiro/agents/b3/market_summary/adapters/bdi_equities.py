"""Adapter B3 para o arquivo público consolidado de negócios de ações."""

from __future__ import annotations

import csv
import hashlib
import io
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Protocol

from agente_financeiro.agents.b3.instruments.contracts import (
    B3InstrumentClass,
    B3InstrumentIdentity,
)
from agente_financeiro.agents.b3.market_summary.models import B3MetricSource
from agente_financeiro.agents.b3.market_summary.providers import (
    B3DailyMetricName,
    B3MetricObservation,
)

EXPECTED_COLUMNS = (
    "RPT_DT", "TCKR_SYMB", "ISIN", "SGMT_NM", "MIN_PRIC",
    "MAX_PRIC", "TRAD_AVRG_PRIC", "LAST_PRIC", "OSCN_PCTG",
    "ADJSTD_QT", "ADJSTD_QT_TAX", "REF_PRIC", "TRAD_QTY",
    "FIN_INSTRM_QTY", "NTL_FIN_VOL",
)


class _B3FileProvider(Protocol):
    @property
    def metadata(self) -> object: ...

    def get_result(self, trading_date: date) -> object: ...


def _decimal_ptbr(raw: str, field: str) -> Decimal:
    value = raw.strip()
    if not value:
        raise ValueError(f"Campo obrigatório ausente: {field}.")
    try:
        result = Decimal(value.replace(".", "").replace(",", "."))
    except InvalidOperation as exc:
        raise ValueError(f"Valor decimal inválido em {field}.") from exc
    if not result.is_finite():
        raise ValueError(f"Valor não finito em {field}.")
    return result


def _integer(raw: str, field: str) -> int:
    value = raw.strip()
    if not value:
        raise ValueError(f"Campo obrigatório ausente: {field}.")
    try:
        parsed = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError(f"Quantidade inválida em {field}.") from exc
    if not parsed.is_finite() or parsed != parsed.to_integral_value() or parsed < 0:
        raise ValueError(f"Quantidade deve ser inteiro não negativo em {field}.")
    return int(parsed)


def parse_trade_information_csv(payload: bytes) -> tuple[dict[str, str], ...]:
    """Valida status, cabeçalho e estrutura do CSV B3."""
    if not isinstance(payload, bytes) or not payload:
        raise ValueError("Payload CSV B3 vazio ou inválido.")
    try:
        content = payload.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("Payload CSV B3 não está em UTF-8.") from exc

    lines = [line for line in content.splitlines() if line.strip()]
    if not lines or lines[0].strip().casefold() != "status do arquivo: final":
        raise ValueError("Arquivo B3 não está marcado como Final.")

    reader = csv.DictReader(io.StringIO("\n".join(lines[1:])), delimiter=";")
    actual_columns = tuple(
        (name or "").strip().upper()
        for name in (reader.fieldnames or ())
    )
    if actual_columns != EXPECTED_COLUMNS:
        raise ValueError(
            "Layout CSV B3 incompatível com TradeInformationConsolidatedFile."
        )

    rows = tuple(
        {
            str(key).strip().upper(): (value or "").strip()
            for key, value in row.items()
            if key is not None
        }
        for row in reader
    )
    if any(None in row for row in rows):
        raise ValueError("Linha CSV B3 contém colunas excedentes.")
    return rows


class B3EquitiesDailySummaryAdapter:
    """Normaliza métricas de ações à vista sem fabricar campos ausentes."""

    PRICE_UNIT = "BRL_per_share"
    QUANTITY_UNIT = "shares"
    FINANCIAL_VOLUME_UNIT = "BRL"
    TRADE_COUNT_UNIT = "trades"

    def __init__(self, provider: _B3FileProvider) -> None:
        if not callable(getattr(provider, "get_result", None)):
            raise TypeError("provider deve implementar get_result().")
        if not hasattr(provider, "metadata"):
            raise TypeError("provider deve expor metadata.")
        self._provider = provider

    @property
    def provider_name(self) -> str:
        return "b3-trade-information-equities"

    def get_observations(
        self,
        instrument: B3InstrumentIdentity,
        trading_date: date,
    ) -> tuple[B3MetricObservation, ...]:
        if not isinstance(instrument, B3InstrumentIdentity):
            raise TypeError("instrument deve ser B3InstrumentIdentity.")
        if not isinstance(trading_date, date):
            raise TypeError("trading_date deve ser date.")

        supported_classes = {
            B3InstrumentClass.EQUITY,
            B3InstrumentClass.ETF,
            B3InstrumentClass.REAL_ESTATE_FUND,
            B3InstrumentClass.BDR,
        }
        if instrument.instrument_class not in supported_classes:
            raise ValueError(
                "Adapter habilitado somente para instrumentos "
                "de renda variável à vista."
            )
        if not instrument.isin:
            raise ValueError("ISIN é obrigatório para validar o registro B3.")

        result = self._provider.get_result(trading_date)
        payload = getattr(result, "payload_bytes", None)
        received_at = getattr(result, "received_at", None)
        evidence = getattr(result, "evidence", None)
        provenance = getattr(result, "provenance", None)
        if (
            not isinstance(payload, bytes)
            or received_at is None
            or evidence is None
            or provenance is None
        ):
            raise ValueError(
                "Resultado do provider não contém payload "
                "e rastreabilidade completos."
            )

        digest = hashlib.sha256(payload).hexdigest()
        if getattr(result, "payload_sha256", digest) != digest:
            raise ValueError("Hash SHA-256 do payload B3 divergente.")
        evidence_id = getattr(evidence, "evidence_id", None)
        provenance_id = getattr(provenance, "provenance_id", None)
        if evidence_id is None or provenance_id is None:
            raise ValueError("Evidência ou proveniência sem identificador.")
        if str(getattr(provenance, "payload_sha256", "")).lower() != digest:
            raise ValueError("Hash da proveniência diverge do payload.")

        evidence_source_id = str(getattr(evidence, "source_id", ""))
        if str(getattr(provenance, "source_id", "")) != evidence_source_id:
            raise ValueError("Evidência e proveniência pertencem a fontes distintas.")
        evidence_ids = tuple(
            str(value) for value in getattr(provenance, "evidence_ids", ())
        )
        if str(evidence_id) not in evidence_ids:
            raise ValueError("Proveniência não referencia a evidência recebida.")

        source = getattr(self._provider.metadata, "source", None)
        if source is None or str(getattr(source, "source_id", "")) != evidence_source_id:
            raise ValueError("Metadados e evidência pertencem a fontes distintas.")

        rows = parse_trade_information_csv(payload)
        matching = tuple(
            row for row in rows
            if row["TCKR_SYMB"].upper() == instrument.symbol
            and row["ISIN"].upper() == instrument.isin
            and date.fromisoformat(row["RPT_DT"]) == trading_date
        )
        if len(matching) > 1:
            raise ValueError(
                "Arquivo B3 contém registros duplicados para ticker, ISIN e pregão."
            )
        if not matching:
            return ()

        row = matching[0]
        values = (
            (
                B3DailyMetricName.LOW_PRICE,
                _decimal_ptbr(row["MIN_PRIC"], "MIN_PRIC"),
                self.PRICE_UNIT,
            ),
            (
                B3DailyMetricName.HIGH_PRICE,
                _decimal_ptbr(row["MAX_PRIC"], "MAX_PRIC"),
                self.PRICE_UNIT,
            ),
            (
                B3DailyMetricName.CLOSING_PRICE,
                _decimal_ptbr(row["LAST_PRIC"], "LAST_PRIC"),
                self.PRICE_UNIT,
            ),
            (
                B3DailyMetricName.TRADE_COUNT,
                _integer(row["TRAD_QTY"], "TRAD_QTY"),
                self.TRADE_COUNT_UNIT,
            ),
            (
                B3DailyMetricName.TRADED_QUANTITY,
                _integer(row["FIN_INSTRM_QTY"], "FIN_INSTRM_QTY"),
                self.QUANTITY_UNIT,
            ),
            (
                B3DailyMetricName.FINANCIAL_VOLUME,
                _decimal_ptbr(row["NTL_FIN_VOL"], "NTL_FIN_VOL"),
                self.FINANCIAL_VOLUME_UNIT,
            ),
        )

        observations = []
        for metric, value, unit in values:
            metric_source = B3MetricSource(
                metric_name=metric.value,
                source_namespace=source.namespace,
                source_name=source.name,
                unit=unit,
                observed_at=received_at,
                evidence_id=str(evidence_id),
                provenance_id=str(provenance_id),
                payload_sha256=digest,
            )
            observations.append(
                B3MetricObservation(
                    instrument=instrument,
                    trading_date=trading_date,
                    metric_name=metric,
                    value=value,
                    unit=unit,
                    source=metric_source,
                    is_synthetic=False,
                )
            )
        return tuple(observations)
