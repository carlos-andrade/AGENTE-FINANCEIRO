"""Provider de histórico OHLCV da API brapi."""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from brapi import Brapi

from agente_financeiro.agents.b3.models import (
    B3MarketQuery,
    B3OHLCVBar,
    B3ProviderMetadata,
)
from agente_financeiro.core.enums import SourceTier
from agente_financeiro.core.evidence import (
    EvidenceRecord,
    EvidenceType,
    IngestionMethod,
    ProvenanceRecord,
    SourceReference,
)

BRAPI_BASE_URL = "https://brapi.dev"
BRAPI_DOCUMENTATION_URL = "https://brapi.dev/docs/acoes/historico"

BRAPI_INTERVALS = {"1d"}

BRAPI_RANGES = {
    "1d",
    "2d",
    "5d",
    "7d",
    "1mo",
    "3mo",
    "6mo",
    "1y",
    "2y",
    "5y",
    "10y",
    "ytd",
    "max",
}

SAO_PAULO = ZoneInfo("America/Sao_Paulo")


class BrapiOHLCVProviderError(RuntimeError):
    """Erro controlado durante a consulta ao provider brapi."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass(frozen=True, slots=True)
class B3OHLCVProviderResult:
    """Resultado imutável de uma consulta OHLCV externa."""

    bars: tuple[B3OHLCVBar, ...]
    evidence: EvidenceRecord
    provenance: ProvenanceRecord
    received_at: datetime
    request_uri: str
    payload_sha256: str
    price_basis: str
    interval: str
    used_range: str | None


class BrapiOHLCVProvider:
    """Consulta histórico diário de ações pela API brapi.

    A brapi é classificada como fonte pública secundária.
    Este provider não representa uma conexão oficial da B3.

    A chave é obtida de BRAPI_API_TOKEN quando um cliente
    previamente configurado não é injetado.

    O cliente HTTP utilizado é fechado por close().
    """

    def __init__(
        self,
        *,
        api_key: str | None = None,
        client: Brapi | None = None,
        base_url: str = BRAPI_BASE_URL,
        timeout: float = 20.0,
        max_retries: int = 0,
        interval: str = "1d",
        range: str = "1y",
        start_date: date | None = None,
        end_date: date | None = None,
        include_raw: bool = False,
    ) -> None:
        if interval not in BRAPI_INTERVALS:
            raise ValueError(
                f"Intervalo histórico não suportado: {interval}."
            )

        if range not in BRAPI_RANGES:
            raise ValueError(
                f"Janela histórica não suportada: {range}."
            )

        if (
            start_date is not None
            and end_date is not None
            and start_date > end_date
        ):
            raise ValueError(
                "start_date não pode ser posterior a end_date."
            )

        if timeout <= 0:
            raise ValueError("timeout deve ser maior que zero.")

        if max_retries < 0:
            raise ValueError("max_retries não pode ser negativo.")

        if client is None:
            token = api_key or os.getenv("BRAPI_API_TOKEN")

            if not token or not token.strip():
                raise BrapiOHLCVProviderError(
                    "A variável BRAPI_API_TOKEN não foi configurada."
                )

            self._client = Brapi(
                api_key=token.strip(),
                base_url=base_url,
                timeout=timeout,
                max_retries=max_retries,
            )
        else:
            self._client = client

        self._interval = interval
        self._range = range
        self._start_date = start_date
        self._end_date = end_date
        self._include_raw = include_raw
        self._closed = False

        source = SourceReference(
            namespace="brapi",
            name="brapi - API de dados financeiros",
            publisher="brapi.dev",
            tier=SourceTier.PUBLIC_SECONDARY,
            base_uri=base_url,
            description=(
                "Provedor público secundário de dados financeiros. "
                "Não é uma fonte oficial da B3."
            ),
        )

        documentation_evidence = EvidenceRecord(
            source_id=source.source_id,
            evidence_type=EvidenceType.PUBLICATION,
            title="Documentação oficial da API brapi - histórico de ações",
            reference_uri=BRAPI_DOCUMENTATION_URL,
            description=(
                "Documentação utilizada para implementar a consulta "
                "histórica de preços e os parâmetros da API."
            ),
        )

        self._metadata = B3ProviderMetadata(
            source=source,
            evidence=documentation_evidence,
            is_synthetic=False,
            unit="BRL_per_share; volume_in_shares",
        )

    @property
    def metadata(self) -> B3ProviderMetadata:
        """Retorna os metadados imutáveis da fonte."""

        return self._metadata

    def get_bars(
        self,
        symbol: str,
    ) -> tuple[B3OHLCVBar, ...]:
        """Retorna somente as barras da consulta."""

        return self.get_result(symbol).bars

    def get_result(
        self,
        symbol: str,
    ) -> B3OHLCVProviderResult:
        """Consulta o histórico e preserva evidência e proveniência."""

        if self._closed:
            raise BrapiOHLCVProviderError(
                "O provider brapi já foi encerrado."
            )

        try:
            query = B3MarketQuery(symbol=symbol)
        except Exception as exc:
            raise ValueError(
                "O símbolo informado não atende ao contrato B3."
            ) from exc

        parameters: dict[str, str] = {
            "symbols": query.symbol,
            "interval": self._interval,
            "sort_order": "asc",
        }

        if self._start_date is not None:
            parameters["start_date"] = self._start_date.isoformat()

        if self._end_date is not None:
            parameters["end_date"] = self._end_date.isoformat()

        if self._start_date is None and self._end_date is None:
            parameters["range"] = self._range

        if self._include_raw:
            parameters["include_raw"] = "true"

        raw_response = None

        try:
            raw_response = (
                self._client.v2.stocks.with_raw_response.historical(
                    **parameters
                )
            )

            http_response = raw_response.http_response
            status_code = http_response.status_code

            if status_code < 200 or status_code >= 300:
                raise BrapiOHLCVProviderError(
                    "A API brapi retornou um status HTTP de erro.",
                    status_code=status_code,
                )

            payload_bytes = raw_response.read()

            if not payload_bytes:
                raise BrapiOHLCVProviderError(
                    "A API brapi retornou uma resposta vazia.",
                    status_code=status_code,
                )

            try:
                payload = json.loads(
                    payload_bytes,
                    parse_float=Decimal,
                )
            except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                raise BrapiOHLCVProviderError(
                    "A API brapi retornou JSON inválido.",
                    status_code=status_code,
                ) from exc

            if not isinstance(payload, dict):
                raise BrapiOHLCVProviderError(
                    "A estrutura principal da resposta brapi é inválida."
                )

            request_uri = str(http_response.url)
            received_at = datetime.now(UTC)

            payload_sha256 = hashlib.sha256(
                payload_bytes
            ).hexdigest()

            bars, used_interval, used_range = self._normalize_response(
                payload,
                requested_symbol=query.symbol,
            )

            evidence = EvidenceRecord(
                source_id=self._metadata.source.source_id,
                evidence_type=EvidenceType.API_RESPONSE,
                title=(
                    f"Resposta histórica brapi - {query.symbol} - "
                    f"{received_at.isoformat()}"
                ),
                reference_uri=request_uri,
                source_record_id=query.symbol,
                content_sha256=payload_sha256,
                description=(
                    "Resposta HTTP recebida da API brapi. "
                    "O hash representa o corpo bruto recebido."
                ),
            )

            provenance = ProvenanceRecord(
                source_id=self._metadata.source.source_id,
                evidence_ids=(evidence.evidence_id,),
                ingestion_method=IngestionMethod.API,
                received_at=received_at,
                request_uri=request_uri,
                payload_sha256=payload_sha256,
                transformation_name="brapi_historical_ohlcv_normalization",
                transformation_version="1.0.0",
            )

            price_basis = (
                "raw_ohlc_with_adjusted_close_reference"
                if self._include_raw
                else "provider_reported_ohlc_adjustment_may_apply"
            )

            return B3OHLCVProviderResult(
                bars=bars,
                evidence=evidence,
                provenance=provenance,
                received_at=received_at,
                request_uri=request_uri,
                payload_sha256=payload_sha256,
                price_basis=price_basis,
                interval=used_interval,
                used_range=used_range,
            )

        except BrapiOHLCVProviderError:
            raise

        except Exception as exc:
            status_code = self._extract_status_code(exc)

            raise BrapiOHLCVProviderError(
                "Falha na comunicação ou na interpretação da resposta brapi.",
                status_code=status_code,
            ) from exc

        finally:
            if raw_response is not None:
                raw_response.close()

    def close(self) -> None:
        """Fecha o cliente HTTP utilizado pelo provider."""

        if self._closed:
            return

        self._client.close()
        self._closed = True

    def _normalize_response(
        self,
        payload: dict[str, object],
        *,
        requested_symbol: str,
    ) -> tuple[tuple[B3OHLCVBar, ...], str, str | None]:
        """Valida e converte a resposta brapi para modelos B3."""

        results = payload.get("results")

        if not isinstance(results, list) or len(results) != 1:
            raise BrapiOHLCVProviderError(
                "A resposta brapi não contém exatamente um resultado."
            )

        result = results[0]

        if not isinstance(result, dict):
            raise BrapiOHLCVProviderError(
                "O registro do instrumento retornado é inválido."
            )

        returned_symbol = result.get("symbol")

        if returned_symbol != requested_symbol:
            raise BrapiOHLCVProviderError(
                "A API brapi retornou símbolo diferente do solicitado."
            )

        data = result.get("data")

        if not isinstance(data, dict):
            raise BrapiOHLCVProviderError(
                "O bloco de dados históricos está ausente ou inválido."
            )

        historical_prices = data.get("historicalDataPrice")

        if not isinstance(historical_prices, list):
            raise BrapiOHLCVProviderError(
                "A lista de preços históricos está ausente ou inválida."
            )

        used_interval = data.get("usedInterval")

        if not isinstance(used_interval, str) or not used_interval:
            raise BrapiOHLCVProviderError(
                "A resposta não informou o intervalo utilizado."
            )

        if used_interval != self._interval:
            raise BrapiOHLCVProviderError(
                "A API retornou intervalo diferente do solicitado."
            )

        used_range_value = data.get("usedRange")
        used_range = (
            used_range_value
            if isinstance(used_range_value, str)
            else None
        )

        bars: list[B3OHLCVBar] = []
        seen_dates: set[date] = set()

        for item in historical_prices:
            if not isinstance(item, dict):
                raise BrapiOHLCVProviderError(
                    "A resposta contém uma barra histórica inválida."
                )

            timestamp = item.get("date")

            if isinstance(timestamp, bool) or not isinstance(timestamp, int):
                raise BrapiOHLCVProviderError(
                    "A barra histórica contém timestamp inválido."
                )

            try:
                trading_date = datetime.fromtimestamp(
                    timestamp,
                    tz=SAO_PAULO,
                ).date()
            except (OverflowError, OSError, ValueError) as exc:
                raise BrapiOHLCVProviderError(
                    "A barra histórica contém timestamp fora do intervalo."
                ) from exc

            if trading_date in seen_dates:
                raise BrapiOHLCVProviderError(
                    "A resposta contém datas históricas duplicadas."
                )

            seen_dates.add(trading_date)

            if (
                self._start_date is not None
                and trading_date < self._start_date
            ):
                continue

            if (
                self._end_date is not None
                and trading_date > self._end_date
            ):
                continue

            if self._include_raw:
                open_value = item.get("rawOpen")
                high_value = item.get("rawHigh")
                low_value = item.get("rawLow")
                close_value = item.get("rawClose")

                if any(
                    value is None
                    for value in (
                        open_value,
                        high_value,
                        low_value,
                        close_value,
                    )
                ):
                    raise BrapiOHLCVProviderError(
                        "A API não forneceu todos os campos raw OHLC solicitados."
                    )
            else:
                open_value = item.get("open")
                high_value = item.get("high")
                low_value = item.get("low")
                close_value = item.get("close")

            volume_value = item.get("volume")

            if volume_value is None:
                raise BrapiOHLCVProviderError(
                    "A barra histórica não possui volume informado."
                )

            try:
                bar = B3OHLCVBar(
                    symbol=requested_symbol,
                    trading_date=trading_date,
                    open=self._to_decimal(open_value, "open"),
                    high=self._to_decimal(high_value, "high"),
                    low=self._to_decimal(low_value, "low"),
                    close=self._to_decimal(close_value, "close"),
                    adjusted_close=self._to_optional_decimal(
                        item.get("adjustedClose"),
                        "adjustedClose",
                    ),
                    volume=self._to_decimal(volume_value, "volume"),
                    trades=None,
                )
            except Exception as exc:
                raise BrapiOHLCVProviderError(
                    "A barra histórica não atende ao modelo OHLCV do projeto."
                ) from exc

            bars.append(bar)

        return (
            tuple(bars),
            used_interval,
            used_range,
        )

    @staticmethod
    def _to_decimal(
        value: object,
        field_name: str,
    ) -> Decimal:
        """Converte valores numéricos para Decimal sem float intermediário."""

        if value is None or isinstance(value, bool):
            raise BrapiOHLCVProviderError(
                f"O campo {field_name} não contém valor numérico."
            )

        try:
            converted = Decimal(str(value))
        except (InvalidOperation, ValueError, TypeError) as exc:
            raise BrapiOHLCVProviderError(
                f"O campo {field_name} contém valor decimal inválido."
            ) from exc

        if not converted.is_finite():
            raise BrapiOHLCVProviderError(
                f"O campo {field_name} contém valor não finito."
            )

        return converted

    @classmethod
    def _to_optional_decimal(
        cls,
        value: object,
        field_name: str,
    ) -> Decimal | None:
        """Converte um campo decimal opcional."""

        if value is None:
            return None

        return cls._to_decimal(value, field_name)

    @staticmethod
    def _extract_status_code(
        exception: Exception,
    ) -> int | None:
        """Extrai status HTTP sem expor conteúdo sensível da exceção."""

        status_code = getattr(exception, "status_code", None)

        if isinstance(status_code, int):
            return status_code

        response = getattr(exception, "response", None)
        response_status = getattr(response, "status_code", None)

        if isinstance(response_status, int):
            return response_status

        return None

    def __enter__(self) -> BrapiOHLCVProvider:
        return self

    def __exit__(
        self,
        exc_type: object,
        exc_value: object,
        traceback: object,
    ) -> None:
        self.close()
