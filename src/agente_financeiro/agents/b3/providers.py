"""Providers e contratos de dados de mercado do domínio B3."""

import hashlib
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Protocol

from agente_financeiro.agents.b3.models import (
    B3OHLCVBar,
    B3ProviderMetadata,
)
from agente_financeiro.core.enums import SourceTier
from agente_financeiro.core.evidence import (
    EvidenceRecord,
    EvidenceType,
    ProvenanceRecord,
    SourceReference,
)


@dataclass(frozen=True, slots=True)
class B3OHLCVProviderResult:
    """Resultado imutável de uma coleta OHLCV com proveniência."""

    bars: tuple[B3OHLCVBar, ...]
    payload_bytes: bytes
    evidence: EvidenceRecord
    provenance: ProvenanceRecord
    received_at: datetime
    request_uri: str
    payload_sha256: str
    price_basis: str
    interval: str
    used_range: str | None

    def __post_init__(self) -> None:
        """Valida a consistência interna do envelope de coleta."""

        if not isinstance(self.bars, tuple):
            raise TypeError("bars deve ser uma tupla.")

        if any(not isinstance(bar, B3OHLCVBar) for bar in self.bars):
            raise TypeError("Todas as barras devem ser B3OHLCVBar.")

        if not isinstance(self.payload_bytes, bytes):
            raise TypeError("payload_bytes deve ser bytes.")

        if not self.payload_bytes:
            raise ValueError("payload_bytes não pode ser vazio.")

        actual_hash = hashlib.sha256(self.payload_bytes).hexdigest()

        if actual_hash != self.payload_sha256:
            raise ValueError(
                "O SHA-256 informado não corresponde aos bytes do payload."
            )

        if self.received_at.tzinfo is None or self.received_at.utcoffset() is None:
            raise ValueError("received_at deve possuir fuso horário.")

        normalized_received_at = self.received_at.astimezone(UTC)

        if self.provenance.received_at != normalized_received_at:
            raise ValueError(
                "O timestamp da proveniência diverge do recebimento."
            )

        if self.evidence.source_id != self.provenance.source_id:
            raise ValueError(
                "A evidência e a proveniência devem pertencer à mesma fonte."
            )

        if self.evidence.evidence_id not in self.provenance.evidence_ids:
            raise ValueError(
                "A proveniência deve referenciar a evidência da resposta."
            )

        if self.provenance.payload_sha256 != self.payload_sha256:
            raise ValueError(
                "O hash da proveniência diverge do payload recebido."
            )

        if self.evidence.content_sha256 != self.payload_sha256:
            raise ValueError(
                "O hash da evidência diverge do payload recebido."
            )

        if self.provenance.request_uri is None:
            raise ValueError(
                "A proveniência deve registrar a URI da requisição.")

        if str(self.provenance.request_uri) != self.request_uri:
            raise ValueError(
                "A URI da proveniência diverge da URI da resposta."
            )

        if len(self.payload_sha256) != 64 or any(
            character not in "0123456789abcdef"
            for character in self.payload_sha256
        ):
            raise ValueError("payload_sha256 deve ser SHA-256 hexadecimal.")

        if not self.request_uri.strip():
            raise ValueError("request_uri não pode ser vazio.")

        if not self.price_basis.strip():
            raise ValueError("price_basis não pode ser vazio.")

        if not self.interval.strip():
            raise ValueError("interval não pode ser vazio.")


class B3OHLCVProvider(Protocol):
    """Interface legada de leitura de dados OHLCV."""

    @property
    def metadata(self) -> B3ProviderMetadata:
        """Metadados de origem e evidência do provider."""
        ...

    def get_bars(
        self,
        symbol: str,
    ) -> tuple[B3OHLCVBar, ...]:
        """Retorna barras diárias do instrumento solicitado."""
        ...


class B3OHLCVResultProvider(B3OHLCVProvider, Protocol):
    """Interface de provider que preserva a proveniência da coleta."""

    def get_result(
        self,
        symbol: str,
    ) -> B3OHLCVProviderResult:
        """Retorna barras, payload, evidência e proveniência."""
        ...


class FixtureOHLCVProvider:
    """Provider determinístico com dados exclusivamente sintéticos.

    Estes registros existem para validar a execução do agente.
    Não representam cotações reais ou históricas da B3.
    """

    FIXTURE_SYMBOL = "TEST3"

    def __init__(self) -> None:
        source = SourceReference(
            namespace="agente-financeiro-test-fixture",
            name="Fixture interna sintética OHLCV",
            publisher="AGENTE FINANCEIRO",
            tier=SourceTier.INTERNAL,
            description=(
                "Fonte exclusivamente destinada a testes determinísticos "
                "do agente B3."
            ),
        )

        evidence = EvidenceRecord(
            source_id=source.source_id,
            evidence_type=EvidenceType.INTERNAL_RECORD,
            title="Fixture sintética OHLCV versão 1.0.0",
            description=(
                "Registros artificiais. Não representam observações reais "
                "de mercado."
            ),
        )

        self._metadata = B3ProviderMetadata(
            source=source,
            evidence=evidence,
        )

        self._bars = (
            B3OHLCVBar(
                symbol=self.FIXTURE_SYMBOL,
                trading_date=date(2026, 1, 5),
                open=Decimal("100.00"),
                high=Decimal("105.00"),
                low=Decimal("99.00"),
                close=Decimal("103.00"),
                volume=Decimal("150000"),
                trades=1200,
            ),
            B3OHLCVBar(
                symbol=self.FIXTURE_SYMBOL,
                trading_date=date(2026, 1, 6),
                open=Decimal("103.00"),
                high=Decimal("106.00"),
                low=Decimal("101.00"),
                close=Decimal("104.50"),
                volume=Decimal("175000"),
                trades=1450,
            ),
            B3OHLCVBar(
                symbol=self.FIXTURE_SYMBOL,
                trading_date=date(2026, 1, 7),
                open=Decimal("104.50"),
                high=Decimal("108.00"),
                low=Decimal("103.50"),
                close=Decimal("107.00"),
                volume=Decimal("190000"),
                trades=1600,
            ),
        )

    @property
    def metadata(self) -> B3ProviderMetadata:
        """Retorna os metadados imutáveis da fonte."""

        return self._metadata

    def get_bars(
        self,
        symbol: str,
    ) -> tuple[B3OHLCVBar, ...]:
        """Retorna os registros sintéticos do instrumento."""

        if symbol != self.FIXTURE_SYMBOL:
            return ()

        return self._bars
