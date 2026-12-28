"""Provider somente leitura para a B3 BDI Table API."""

from __future__ import annotations

import csv
import hashlib
import io
import zipfile
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from typing import Protocol

import httpx
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from agente_financeiro.core.enums import SourceTier
from agente_financeiro.core.evidence import (
    EvidenceRecord,
    EvidenceType,
    IngestionMethod,
    ProvenanceRecord,
    SourceReference,
)

BDI_TABLE_API_URL = "https://arquivos.b3.com.br/bdi/table/export/csv?lang=en-us"
BDI_TRADES_TABLE = "ConsolidatedTradesDerivatives"


class B3BDIQuery(BaseModel):
    """Identifica uma consulta diária inequívoca na BDI."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        str_strip_whitespace=True,
    )

    trading_date: date
    ticker: str = Field(min_length=4, max_length=16, pattern=r"^[A-Z0-9]+$")
    isin: str = Field(
        min_length=12,
        max_length=12,
        pattern=r"^[A-Z]{2}[A-Z0-9]{10}$",
    )

    @field_validator("ticker", "isin")
    @classmethod
    def uppercase_identifier(cls, value: str) -> str:
        return value.upper()


class B3BDIConsolidatedTrade(BaseModel):
    """Registro consolidado EOD, sem reinterpretá-lo como OHLCV ou tape."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        str_strip_whitespace=True,
    )

    trading_date: date
    ticker: str
    isin: str
    segment: str | None = None

    opening_price_raw: str | None = None
    minimum_price_raw: str | None = None
    maximum_price_raw: str | None = None
    trade_average_price_raw: str | None = None
    last_price_raw: str | None = None
    adjusted_quote_raw: str | None = None
    adjusted_quote_tax_raw: str | None = None
    previous_adjusted_quote_tax_raw: str | None = None
    reference_price_raw: str | None = None
    variation_raw: str | None = None
    settlement_value_per_contract_raw: str | None = None
    last_buy_order_raw: str | None = None
    last_sell_order_raw: str | None = None
    trade_quantity_raw: str | None = None
    financial_instrument_quantity_raw: str | None = None
    national_financial_volume_raw: str | None = None

    opening_price: Decimal | None = None
    minimum_price: Decimal | None = None
    maximum_price: Decimal | None = None
    trade_average_price: Decimal | None = None
    last_price: Decimal | None = None
    adjusted_quote: Decimal | None = None
    adjusted_quote_tax: Decimal | None = None
    previous_adjusted_quote_tax: Decimal | None = None
    reference_price: Decimal | None = None
    variation: Decimal | None = None
    settlement_value_per_contract: Decimal | None = None
    last_buy_order: Decimal | None = None
    last_sell_order: Decimal | None = None
    trade_quantity: int | None = Field(default=None, ge=0)
    financial_instrument_quantity: int | None = Field(default=None, ge=0)
    national_financial_volume: Decimal | None = Field(default=None, ge=0)

    source_payload_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_endpoint: str = BDI_TABLE_API_URL
    table_name: str = BDI_TRADES_TABLE

    @field_validator(
        "opening_price",
        "minimum_price",
        "maximum_price",
        "trade_average_price",
        "last_price",
        "adjusted_quote",
        "adjusted_quote_tax",
        "previous_adjusted_quote_tax",
        "reference_price",
        "variation",
        "settlement_value_per_contract",
        "last_buy_order",
        "last_sell_order",
        "national_financial_volume",
    )
    @classmethod
    def finite_decimal(cls, value: Decimal | None) -> Decimal | None:
        if value is not None and not value.is_finite():
            raise ValueError("Valor decimal não finito.")
        return value

    @model_validator(mode="after")
    def validate_identity(self) -> B3BDIConsolidatedTrade:
        if not self.ticker or not self.isin:
            raise ValueError("Ticker e ISIN são obrigatórios.")
        return self


class B3BDIProviderMetadata(BaseModel):
    """Identidade da fonte e evidência associada ao provider BDI."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source: SourceReference
    evidence: EvidenceRecord

    @model_validator(mode="after")
    def validate_relation(self) -> B3BDIProviderMetadata:
        if self.source.source_id != self.evidence.source_id:
            raise ValueError("A evidência deve pertencer à fonte declarada.")
        return self


class B3BDIResponseStatus(StrEnum):
    """Estado semântico do conteúdo retornado pela BDI."""

    MATCH_FOUND = "MATCH_FOUND"
    NO_MATCH = "NO_MATCH"
    EMPTY_RESPONSE = "EMPTY_RESPONSE"


class B3BDIQueryResponse(BaseModel):
    """Resposta auditável; transporte e conteúdo possuem estados distintos."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    trade: B3BDIConsolidatedTrade | None
    status: B3BDIResponseStatus
    row_count: int = Field(ge=0)
    payload_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    received_at: datetime
    provenance: ProvenanceRecord

    @field_validator("received_at")
    @classmethod
    def require_aware_received_at(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("received_at deve possuir fuso horário.")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def validate_response_provenance(self) -> B3BDIQueryResponse:
        """Impede divergência entre payload, timestamp e proveniência."""

        if self.provenance.payload_sha256 != self.payload_sha256:
            raise ValueError(
                "O hash da proveniência deve corresponder ao payload da resposta."
            )

        if self.provenance.received_at != self.received_at:
            raise ValueError(
                "O timestamp da proveniência deve corresponder ao recebimento da resposta."
            )

        if (
            self.status == B3BDIResponseStatus.EMPTY_RESPONSE
            and self.row_count != 0
        ):
            raise ValueError("EMPTY_RESPONSE exige row_count igual a zero.")

        if self.status == B3BDIResponseStatus.MATCH_FOUND:
            if self.trade is None or self.row_count == 0:
                raise ValueError(
                    "MATCH_FOUND exige registro e conteúdo não vazio."
                )

        if self.status == B3BDIResponseStatus.NO_MATCH:
            if self.trade is not None or self.row_count == 0:
                raise ValueError(
                    "NO_MATCH exige conteúdo não vazio e sem registro."
                )

        if (
            self.trade is not None
            and self.trade.source_payload_sha256 != self.payload_sha256
        ):
            raise ValueError(
                "O hash do registro deve corresponder ao payload da resposta."
            )

        return self


class B3BDIProviderProtocol(Protocol):
    @property
    def metadata(self) -> B3BDIProviderMetadata: ...

    def get_query_response(
        self,
        query: B3BDIQuery,
    ) -> B3BDIQueryResponse: ...

    def get_consolidated_trade(
        self,
        query: B3BDIQuery,
    ) -> B3BDIConsolidatedTrade | None: ...

    def create_provenance(
        self,
        *,
        payload_sha256: str,
        request_uri: str = BDI_TABLE_API_URL,
        received_at: datetime | None = None,
    ) -> ProvenanceRecord: ...


def _clean(value: str | None) -> str | None:
    if value is None:
        return None

    normalized = value.strip()
    return (
        normalized
        if normalized and normalized not in {"-", "—", "N/A"}
        else None
    )


def _decimal(value: str | None) -> Decimal | None:
    cleaned = _clean(value)

    if cleaned is None:
        return None

    normalized = cleaned.replace(",", "")

    try:
        parsed = Decimal(normalized)
    except InvalidOperation as exc:
        raise ValueError(f"Campo numérico BDI inválido: {value!r}") from exc

    if not parsed.is_finite():
        raise ValueError("Campo numérico BDI não finito.")

    return parsed


def _integer(value: str | None) -> int | None:
    parsed = _decimal(value)

    if parsed is None:
        return None

    if parsed != parsed.to_integral_value():
        raise ValueError(f"Campo inteiro BDI contém fração: {value!r}")

    return int(parsed)


class B3BDIConsolidatedTradesProvider:
    """Consulta a BDI Table API sem persistir o payload multi-instrumento."""

    MAX_RESPONSE_BYTES = 25 * 1024 * 1024
    MAX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024

    def __init__(
        self,
        *,
        timeout_seconds: float = 30.0,
        client: httpx.Client | None = None,
    ) -> None:
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds deve ser positivo.")

        self._timeout_seconds = timeout_seconds
        self._client = client

        source = SourceReference(
            namespace="b3-bdi",
            name="B3 BDI Table API — ConsolidatedTradesDerivatives",
            publisher="B3 S.A. — Brasil, Bolsa, Balcão",
            tier=SourceTier.OFFICIAL,
            base_uri="https://arquivos.b3.com.br/",
            description="Tabela oficial BDI de negócios consolidados de derivativos.",
        )

        evidence = EvidenceRecord(
            source_id=source.source_id,
            evidence_type=EvidenceType.API_RESPONSE,
            title="Resposta B3 BDI Table API",
            reference_uri=BDI_TABLE_API_URL,
            description=(
                "Resposta consultada em tempo de execução; hash registrado por observação."
            ),
        )

        self._metadata = B3BDIProviderMetadata(
            source=source,
            evidence=evidence,
        )

    @property
    def metadata(self) -> B3BDIProviderMetadata:
        return self._metadata

    def close(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None

    def get_query_response(
        self,
        query: B3BDIQuery,
    ) -> B3BDIQueryResponse:
        """Consulta a BDI com leitura limitada e proveniência da resposta."""

        payload = {
            "Name": BDI_TRADES_TABLE,
            "Date": query.trading_date.isoformat(),
            "FinalDate": query.trading_date.isoformat(),
        }

        owns_client = self._client is None
        client = self._client or httpx.Client(timeout=self._timeout_seconds)
        body = bytearray()

        try:
            with client.stream(
                "POST",
                BDI_TABLE_API_URL,
                json=payload,
                headers={
                    "Accept": "text/csv,application/zip,application/octet-stream,*/*",
                    "User-Agent": "AGENTE-FINANCEIRO/1.0 (read-only research)",
                },
            ) as response:
                response.raise_for_status()

                content_length = response.headers.get("content-length")

                if content_length is not None:
                    try:
                        declared_length = int(content_length)
                    except ValueError as exc:
                        raise ValueError(
                            "Content-Length inválido na resposta BDI."
                        ) from exc

                    if (
                        declared_length < 0
                        or declared_length > self.MAX_RESPONSE_BYTES
                    ):
                        raise ValueError(
                            "Resposta BDI excede o limite de tamanho configurado."
                        )

                for chunk in response.iter_bytes(chunk_size=1024 * 1024):
                    if not chunk:
                        continue

                    if len(body) + len(chunk) > self.MAX_RESPONSE_BYTES:
                        raise ValueError(
                            "Resposta BDI excede o limite de tamanho configurado."
                        )

                    body.extend(chunk)

        finally:
            if owns_client:
                client.close()

        raw = bytes(body)
        received_at = datetime.now(UTC)
        rows = self._decode_csv(raw)
        payload_sha256 = hashlib.sha256(raw).hexdigest()

        matches = [
            row
            for row in rows
            if (
                self._header_value(
                    row,
                    "Ticker symbol",
                    "Ticker",
                    "Codigo",
                    "Código",
                )
                == query.ticker
                and self._header_value(row, "ISIN code", "ISIN") == query.isin
            )
        ]

        if len(matches) > 1:
            raise ValueError(
                "BDI retornou mais de uma linha para o mesmo ticker/ISIN/data."
            )

        trade = (
            self._build_record(
                matches[0],
                query=query,
                payload_sha256=payload_sha256,
            )
            if matches
            else None
        )

        if not rows:
            status = B3BDIResponseStatus.EMPTY_RESPONSE
        elif trade is not None:
            status = B3BDIResponseStatus.MATCH_FOUND
        else:
            status = B3BDIResponseStatus.NO_MATCH

        provenance = self.create_provenance(
            payload_sha256=payload_sha256,
            received_at=received_at,
        )

        return B3BDIQueryResponse(
            trade=trade,
            status=status,
            row_count=len(rows),
            payload_sha256=payload_sha256,
            received_at=received_at,
            provenance=provenance,
        )

    def get_consolidated_trade(
        self,
        query: B3BDIQuery,
    ) -> B3BDIConsolidatedTrade | None:
        """Mantém compatibilidade com consumidores da interface anterior."""

        return self.get_query_response(query).trade

    @staticmethod
    def _decode_csv(raw: bytes) -> list[dict[str, str]]:
        if not raw:
            raise ValueError("Resposta BDI vazia.")

        if raw.lstrip().startswith(b"<"):
            raise ValueError("Resposta BDI contém HTML, não CSV.")

        content = raw

        if zipfile.is_zipfile(io.BytesIO(raw)):
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                infos = archive.infolist()

                if len(infos) > 10:
                    raise ValueError("ZIP BDI contém membros em excesso.")

                members = [
                    info
                    for info in infos
                    if info.filename.lower().endswith(".csv")
                ]

                if len(members) != 1:
                    raise ValueError("ZIP BDI não contém exatamente um CSV.")

                info = members[0]

                if (
                    info.file_size
                    > B3BDIConsolidatedTradesProvider.MAX_UNCOMPRESSED_BYTES
                ):
                    raise ValueError(
                        "CSV descompactado excede o limite configurado."
                    )

                if info.compress_size == 0 and info.file_size > 0:
                    raise ValueError(
                        "ZIP BDI possui tamanho comprimido inválido."
                    )

                if (
                    info.compress_size
                    and info.file_size / info.compress_size > 200
                ):
                    raise ValueError(
                        "ZIP BDI excede a razão de expansão permitida."
                    )

                extracted = bytearray()

                with archive.open(info, "r") as member:
                    while True:
                        chunk = member.read(1024 * 1024)

                        if not chunk:
                            break

                        if (
                            len(extracted) + len(chunk)
                            > B3BDIConsolidatedTradesProvider.MAX_UNCOMPRESSED_BYTES
                        ):
                            raise ValueError(
                                "CSV descompactado excede o limite configurado."
                            )

                        extracted.extend(chunk)

                content = bytes(extracted)

        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = content.decode("iso-8859-1")

        lines = [
            line.strip()
            for line in text.splitlines()
            if line.strip()
        ]

        if not lines:
            raise ValueError("CSV BDI sem conteúdo.")

        header_index = None

        for index, line in enumerate(lines):
            normalized = line.casefold()

            if "ticker symbol" in normalized and "isin code" in normalized:
                header_index = index
                break

        if header_index is None:
            raise ValueError(
                "Schema CSV BDI incompatível: cabeçalho de ticker/ISIN ausente."
            )

        data_lines = lines[header_index:]

        if len(data_lines) == 1:
            return []

        if len(data_lines) == 2:
            result_message = data_lines[1].strip().casefold()

            if result_message in {
                "no results found",
                "nenhum resultado encontrado",
                "nenhum registro encontrado",
            }:
                return []

        reader = csv.DictReader(
            io.StringIO("\n".join(data_lines)),
            delimiter=";",
        )

        if not reader.fieldnames:
            raise ValueError("CSV BDI sem cabeçalho válido.")

        required_headers = {"ticker symbol", "isin code"}

        actual_headers = {
            header.strip().casefold()
            for header in reader.fieldnames
            if header
        }

        if not required_headers.issubset(actual_headers):
            raise ValueError(
                "Schema CSV BDI incompatível: colunas de ticker/ISIN ausentes."
            )

        rows = [dict(row) for row in reader]

        if not rows:
            return []

        if len(rows) == 1:
            values = [
                str(value or "").strip().casefold()
                for value in rows[0].values()
            ]

            if any(
                value
                in {
                    "no results found",
                    "nenhum resultado encontrado",
                    "nenhum registro encontrado",
                }
                for value in values
            ):
                return []

        return rows

    @staticmethod
    def _header_value(
        row: dict[str, str],
        *names: str,
    ) -> str | None:
        normalized = {
            str(key).strip().casefold(): (value or "").strip().upper()
            for key, value in row.items()
        }

        for name in names:
            value = normalized.get(name.casefold())

            if value:
                return value

        return None

    @classmethod
    def _build_record(
        cls,
        row: dict[str, str],
        *,
        query: B3BDIQuery,
        payload_sha256: str,
    ) -> B3BDIConsolidatedTrade:
        def raw(name: str) -> str | None:
            return _clean(row.get(name))

        numeric_fields = {
            "opening_price": "Opening price",
            "minimum_price": "Minimum price",
            "maximum_price": "Maximum price",
            "trade_average_price": "Trade average price",
            "last_price": "Last price",
            "adjusted_quote": "Adjusted quote",
            "adjusted_quote_tax": "Adjusted quote tax",
            "previous_adjusted_quote_tax": "Previous adjusted quote tax",
            "reference_price": "Reference price",
            "variation": "Variation",
            "settlement_value_per_contract": "Settlement value per contract (R$)",
            "last_buy_order": "Last buy order",
            "last_sell_order": "Last sell order",
        }

        values = {
            field: _decimal(row.get(column))
            for field, column in numeric_fields.items()
        }

        return B3BDIConsolidatedTrade(
            trading_date=query.trading_date,
            ticker=query.ticker,
            isin=query.isin,
            segment=_clean(row.get("Segment")),
            opening_price_raw=raw("Opening price"),
            minimum_price_raw=raw("Minimum price"),
            maximum_price_raw=raw("Maximum price"),
            trade_average_price_raw=raw("Trade average price"),
            last_price_raw=raw("Last price"),
            adjusted_quote_raw=raw("Adjusted quote"),
            adjusted_quote_tax_raw=raw("Adjusted quote tax"),
            previous_adjusted_quote_tax_raw=raw(
                "Previous adjusted quote tax"
            ),
            reference_price_raw=raw("Reference price"),
            variation_raw=raw("Variation"),
            settlement_value_per_contract_raw=raw(
                "Settlement value per contract (R$)"
            ),
            last_buy_order_raw=raw("Last buy order"),
            last_sell_order_raw=raw("Last sell order"),
            trade_quantity_raw=raw("Trade quantity"),
            financial_instrument_quantity_raw=raw(
                "Financial instrument quantity"
            ),
            national_financial_volume_raw=raw(
                "National financial volume"
            ),
            **values,
            trade_quantity=_integer(row.get("Trade quantity")),
            financial_instrument_quantity=_integer(
                row.get("Financial instrument quantity")
            ),
            national_financial_volume=_decimal(
                row.get("National financial volume")
            ),
            source_payload_sha256=payload_sha256,
        )

    def create_provenance(
        self,
        *,
        payload_sha256: str,
        request_uri: str = BDI_TABLE_API_URL,
        received_at: datetime | None = None,
    ) -> ProvenanceRecord:
        """Cria proveniência da consulta; não persiste o payload bruto."""

        timestamp = received_at or datetime.now(UTC)

        return ProvenanceRecord(
            source_id=self._metadata.source.source_id,
            evidence_ids=(self._metadata.evidence.evidence_id,),
            ingestion_method=IngestionMethod.API,
            received_at=timestamp,
            request_uri=request_uri,
            payload_sha256=payload_sha256,
            transformation_name="b3_bdi_consolidated_trades_normalization",
            transformation_version="1.0.0",
        )
