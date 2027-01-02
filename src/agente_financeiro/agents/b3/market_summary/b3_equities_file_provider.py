"""Provider HTTP somente leitura para arquivos consolidados de equities da B3."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, date, datetime

import httpx
from pydantic import BaseModel, ConfigDict, Field, model_validator

from agente_financeiro.core.enums import SourceTier
from agente_financeiro.core.evidence import (
    EvidenceRecord,
    EvidenceType,
    IngestionMethod,
    ProvenanceRecord,
    SourceReference,
)

B3_DOWNLOAD_BASE_URL = "https://arquivos.b3.com.br/api/download"
B3_REQUEST_NAME_URL = f"{B3_DOWNLOAD_BASE_URL}/requestname"
B3_DOWNLOAD_URL = f"{B3_DOWNLOAD_BASE_URL}/"
B3_FILE_NAME = "TradeInformationConsolidatedFile"
B3_SOURCE_NAMESPACE = "b3-trade-information-equities"


class B3EquitiesFileProviderMetadata(BaseModel):
    """Metadados estáveis da fonte e modelo-base de evidência."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source: SourceReference
    evidence: EvidenceRecord

    @model_validator(mode="after")
    def validate_source_evidence(self) -> B3EquitiesFileProviderMetadata:
        if self.source.source_id != self.evidence.source_id:
            raise ValueError("A evidência deve pertencer à fonte declarada.")
        return self


class B3EquitiesFileResult(BaseModel):
    """Payload original baixado e sua cadeia de proveniência."""

    model_config = ConfigDict(extra="forbid", frozen=True, arbitrary_types_allowed=True)

    trading_date: date
    payload_bytes: bytes = Field(repr=False)
    received_at: datetime
    request_uri: str
    download_uri: str
    payload_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    evidence: EvidenceRecord
    provenance: ProvenanceRecord

    @model_validator(mode="after")
    def validate_integrity(self) -> B3EquitiesFileResult:
        if self.received_at.tzinfo is None or self.received_at.utcoffset() is None:
            raise ValueError("received_at deve possuir fuso horário.")
        digest = hashlib.sha256(self.payload_bytes).hexdigest()
        if digest != self.payload_sha256:
            raise ValueError("Hash SHA-256 não corresponde aos bytes recebidos.")
        if self.evidence.content_sha256 != digest:
            raise ValueError("Hash da evidência diverge do payload.")
        if self.provenance.payload_sha256 != digest:
            raise ValueError("Hash da proveniência diverge do payload.")
        if self.provenance.received_at != self.received_at:
            raise ValueError("Timestamp da proveniência diverge do recebimento.")
        if self.provenance.source_id != self.evidence.source_id:
            raise ValueError("Evidência e proveniência pertencem a fontes distintas.")
        if self.evidence.evidence_id not in self.provenance.evidence_ids:
            raise ValueError("Proveniência não referencia a evidência recebida.")
        return self


class B3TradeInformationFileProvider:
    """Obtém o CSV diário B3 pelo fluxo tokenizado, sem scraping de páginas.

    O provider não resolve CAPTCHA, não tenta contornar controles de acesso e
    não persiste o token temporário. O cliente HTTP pode ser injetado para testes.
    """

    MAX_TOKEN_RESPONSE_BYTES = 64 * 1024
    MAX_FILE_RESPONSE_BYTES = 50 * 1024 * 1024
    USER_AGENT = "AGENTE-FINANCEIRO/1.0 (read-only data ingestion)"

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
            namespace=B3_SOURCE_NAMESPACE,
            name="B3 TradeInformationConsolidatedFile",
            publisher="B3 S.A. — Brasil, Bolsa, Balcão",
            tier=SourceTier.OFFICIAL,
            base_uri="https://arquivos.b3.com.br/",
            description=(
                "Arquivo público B3 de informações consolidadas de negócios "
                "por instrumento, para renda variável à vista."
            ),
        )
        evidence = EvidenceRecord(
            source_id=source.source_id,
            evidence_type=EvidenceType.DATASET,
            title="B3 TradeInformationConsolidatedFile",
            reference_uri="https://arquivos.b3.com.br/tabelas",
            description="Modelo de evidência; o hash é registrado por download.",
        )
        self._metadata = B3EquitiesFileProviderMetadata(source=source, evidence=evidence)

    @property
    def metadata(self) -> B3EquitiesFileProviderMetadata:
        return self._metadata

    def close(self) -> None:
        """Fecha somente o cliente criado/injetado pelo próprio provider."""
        if self._client is not None:
            self._client.close()
            self._client = None

    def get_result(self, trading_date: date) -> B3EquitiesFileResult:
        if not isinstance(trading_date, date):
            raise TypeError("trading_date deve ser date.")

        owns_client = self._client is None
        client = self._client or httpx.Client(timeout=self._timeout_seconds)
        headers = {"Accept": "application/json,text/plain,*/*", "User-Agent": self.USER_AGENT}
        try:
            token_body = self._request_bounded(
                client,
                B3_REQUEST_NAME_URL,
                params={
                    "fileName": B3_FILE_NAME,
                    "date": trading_date.isoformat(),
                    "recaptchaToken": "",
                },
                headers=headers,
                limit=self.MAX_TOKEN_RESPONSE_BYTES,
            )
            token = self._extract_token(token_body)

            payload = self._request_bounded(
                client,
                B3_DOWNLOAD_URL,
                params={"token": token},
                headers={
                    "Accept": "text/csv,application/octet-stream,*/*",
                    "User-Agent": self.USER_AGENT,
                },
                limit=self.MAX_FILE_RESPONSE_BYTES,
            )
        finally:
            if owns_client:
                client.close()

        self._validate_final_file(payload)
        received_at = datetime.now(UTC)
        digest = hashlib.sha256(payload).hexdigest()
        request_uri = B3_REQUEST_NAME_URL
        download_uri = B3_DOWNLOAD_URL
        evidence = EvidenceRecord(
            source_id=self._metadata.source.source_id,
            evidence_type=EvidenceType.API_RESPONSE,
            title=f"B3 TradeInformationConsolidatedFile — {trading_date.isoformat()}",
            reference_uri="https://arquivos.b3.com.br/tabelas",
            content_sha256=digest,
            description="Bytes originais recebidos no download do arquivo diário B3.",
        )
        provenance = ProvenanceRecord(
            source_id=self._metadata.source.source_id,
            evidence_ids=(evidence.evidence_id,),
            ingestion_method=IngestionMethod.API,
            received_at=received_at,
            request_uri=B3_REQUEST_NAME_URL,
            payload_sha256=digest,
        )
        return B3EquitiesFileResult(
            trading_date=trading_date,
            payload_bytes=payload,
            received_at=received_at,
            request_uri=request_uri,
            download_uri=download_uri,
            payload_sha256=digest,
            evidence=evidence,
            provenance=provenance,
        )

    def _request_bounded(
        self,
        client: httpx.Client,
        url: str,
        *,
        params: dict[str, str],
        headers: dict[str, str],
        limit: int,
    ) -> bytes:
        body = bytearray()
        with client.stream(
            "GET",
            url,
            params=params,
            headers=headers,
            timeout=self._timeout_seconds,
        ) as response:
            response.raise_for_status()
            content_length = response.headers.get("content-length")
            if content_length is not None:
                try:
                    declared = int(content_length)
                except ValueError as exc:
                    raise ValueError("Content-Length inválido na resposta B3.") from exc
                if declared < 0 or declared > limit:
                    raise ValueError(
                        "Resposta B3 excede o limite de tamanho configurado."
                    )
            for chunk in response.iter_bytes(chunk_size=64 * 1024):
                if not chunk:
                    continue
                if len(body) + len(chunk) > limit:
                    raise ValueError(
                        "Resposta B3 excede o limite de tamanho configurado."
                    )
                body.extend(chunk)
        return bytes(body)

    @staticmethod
    def _extract_token(body: bytes) -> str:
        if not body:
            raise ValueError("Resposta de solicitação do arquivo B3 vazia.")
        try:
            decoded = body.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("Resposta de token B3 não está em UTF-8.") from exc
        try:
            data = json.loads(decoded)
        except json.JSONDecodeError as exc:
            raise ValueError("Resposta de token B3 não contém JSON válido.") from exc
        token = data.get("token") if isinstance(data, dict) else None
        if not isinstance(token, str) or not token.strip():
            raise ValueError("Resposta B3 não contém token válido.")
        token = token.strip()
        if len(token) > 4096 or any(ord(char) < 32 for char in token):
            raise ValueError("Token B3 possui formato inválido.")
        return token

    @staticmethod
    def _validate_final_file(payload: bytes) -> None:
        if not payload:
            raise ValueError("Arquivo B3 baixado está vazio.")
        try:
            first_line = payload.decode("utf-8-sig").splitlines()[0].strip()
        except (UnicodeDecodeError, IndexError) as exc:
            raise ValueError("Arquivo B3 não contém cabeçalho textual UTF-8.") from exc
        if first_line.casefold() != "status do arquivo: final":
            raise ValueError("Arquivo B3 não está marcado como Final.")


__all__ = [
    "B3_DOWNLOAD_BASE_URL",
    "B3_DOWNLOAD_URL",
    "B3_FILE_NAME",
    "B3_REQUEST_NAME_URL",
    "B3EquitiesFileProviderMetadata",
    "B3EquitiesFileResult",
    "B3TradeInformationFileProvider",
]
