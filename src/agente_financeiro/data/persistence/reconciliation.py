"""Auditoria somente leitura da integridade dos payloads persistidos."""

from __future__ import annotations

import hashlib
import re
import stat
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

import duckdb

from agente_financeiro.data.persistence.filesystem import (
    FileSystemRawPayloadStore,
)


_SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")


class ReconciliationStatus(StrEnum):
    """Classificação de cada divergência encontrada."""

    CONSISTENT = "CONSISTENT"
    ORPHAN_FILE = "ORPHAN_FILE"
    MISSING_FILE = "MISSING_FILE"
    HASH_MISMATCH = "HASH_MISMATCH"
    SIZE_MISMATCH = "SIZE_MISMATCH"
    INVALID_OBJECT = "INVALID_OBJECT"
    STORAGE_URI_MISMATCH = "STORAGE_URI_MISMATCH"


@dataclass(frozen=True, slots=True)
class PhysicalPayloadEntry:
    """Representa um objeto encontrado no armazenamento físico."""

    path: str
    declared_sha256: str | None
    actual_sha256: str | None
    byte_size: int | None
    is_regular_file: bool
    error: str | None = None


@dataclass(frozen=True, slots=True)
class ReconciliationFinding:
    """Resultado individual da comparação entre arquivo e metadados."""

    status: ReconciliationStatus
    payload_sha256: str | None
    storage_uri: str | None
    physical_path: str | None
    database_byte_size: int | None
    physical_byte_size: int | None
    message: str


@dataclass(frozen=True, slots=True)
class ReconciliationReport:
    """Relatório imutável da auditoria de payloads."""

    findings: tuple[ReconciliationFinding, ...]
    physical_files_scanned: int
    temporary_files_ignored: int
    scan_errors: tuple[str, ...]

    @property
    def is_consistent(self) -> bool:
        """Indica se todos os payloads foram considerados consistentes."""

        return (
            not self.scan_errors
            and all(
                finding.status == ReconciliationStatus.CONSISTENT
                for finding in self.findings
            )
        )

    def count(
        self,
        status: ReconciliationStatus,
    ) -> int:
        """Conta achados de uma classificação específica."""

        return sum(
            finding.status == status
            for finding in self.findings
        )


class RawPayloadReconciliationService:
    """Compara o armazenamento físico com os metadados DuckDB.

    A auditoria é estritamente somente leitura:

    - não cria tabelas;
    - não inicia migrations;
    - não altera registros;
    - não move, remove ou renomeia arquivos;
    - não tenta corrigir divergências.

    A conexão DuckDB é aberta em modo read_only.
    """

    def __init__(
        self,
        *,
        database_path: str | Path,
        payload_store: FileSystemRawPayloadStore,
    ) -> None:
        self._database_path = str(database_path)
        self._payload_store = payload_store

    def reconcile(self) -> ReconciliationReport:
        """Executa a auditoria e retorna um relatório imutável."""

        database_records = self._load_database_records()

        (
            physical_entries,
            temporary_files_ignored,
            scan_errors,
        ) = self._scan_filesystem()

        findings: list[ReconciliationFinding] = []
        database_hashes_seen: set[str] = set()

        for entry in physical_entries:
            finding = self._reconcile_physical_entry(
                entry=entry,
                database_records=database_records,
                database_hashes_seen=database_hashes_seen,
            )
            findings.append(finding)

        for payload_hash, record in database_records.items():
            if payload_hash in database_hashes_seen:
                continue

            findings.append(
                ReconciliationFinding(
                    status=ReconciliationStatus.MISSING_FILE,
                    payload_sha256=payload_hash,
                    storage_uri=record["storage_uri"],
                    physical_path=None,
                    database_byte_size=record["byte_size"],
                    physical_byte_size=None,
                    message=(
                        "O DuckDB possui metadados para este payload, "
                        "mas nenhum arquivo físico correspondente "
                        "foi encontrado."
                    ),
                )
            )

        findings.sort(
            key=lambda item: (
                item.payload_sha256 or "",
                item.status.value,
                item.physical_path or "",
            )
        )

        return ReconciliationReport(
            findings=tuple(findings),
            physical_files_scanned=len(physical_entries),
            temporary_files_ignored=temporary_files_ignored,
            scan_errors=tuple(scan_errors),
        )

    def _load_database_records(
        self,
    ) -> dict[str, dict[str, object]]:
        """Consulta os metadados sem permitir escrita no DuckDB."""

        try:
            connection = duckdb.connect(
                database=self._database_path,
                read_only=True,
            )
        except duckdb.Error as exc:
            raise RuntimeError(
                "Não foi possível abrir o DuckDB em modo somente leitura."
            ) from exc

        try:
            try:
                rows = connection.execute(
                    """
                    SELECT
                        payload_sha256,
                        storage_uri,
                        byte_size
                    FROM raw_payloads
                    ORDER BY payload_sha256
                    """
                ).fetchall()

            except duckdb.Error as exc:
                raise RuntimeError(
                    "Não foi possível consultar a tabela raw_payloads."
                ) from exc

            records: dict[str, dict[str, object]] = {}

            for row in rows:
                payload_hash = str(row[0])

                if not _SHA256_PATTERN.fullmatch(payload_hash):
                    raise RuntimeError(
                        "O DuckDB contém um SHA-256 inválido "
                        "na tabela raw_payloads."
                    )

                records[payload_hash] = {
                    "storage_uri": str(row[1]),
                    "byte_size": int(row[2]),
                }

            return records

        finally:
            connection.close()

    def _scan_filesystem(
        self,
    ) -> tuple[
        tuple[PhysicalPayloadEntry, ...],
        int,
        tuple[str, ...],
    ]:
        """Enumera arquivos definitivos sem seguir links simbólicos."""

        root = self._payload_store.root

        try:
            root_metadata = root.lstat()

        except FileNotFoundError:
            return (), 0, ()

        except OSError as exc:
            return (
                (),
                0,
                (
                    "Não foi possível consultar a raiz "
                    f"do armazenamento: {exc}",
                ),
            )

        if not stat.S_ISDIR(root_metadata.st_mode):
            return (
                (),
                0,
                (
                    "A raiz do armazenamento não é um diretório regular.",
                ),
            )

        entries: list[PhysicalPayloadEntry] = []
        scan_errors: list[str] = []
        temporary_files_ignored = 0

        try:
            paths = tuple(root.rglob("*"))

        except OSError as exc:
            return (
                (),
                0,
                (
                    f"Falha ao enumerar o armazenamento físico: {exc}",
                ),
            )

        for path in paths:
            try:
                relative_path = path.relative_to(root)

            except ValueError:
                scan_errors.append(
                    f"Objeto encontrado fora da raiz esperada: {path}"
                )
                continue

            if (
                path.name.startswith(".payload-")
                and path.name.endswith(".tmp")
            ):
                temporary_files_ignored += 1
                continue

            if path.suffix != ".payload":
                continue

            declared_hash = self._declared_hash_from_path(
                relative_path
            )

            try:
                metadata = path.lstat()

            except OSError as exc:
                entries.append(
                    PhysicalPayloadEntry(
                        path=str(path),
                        declared_sha256=declared_hash,
                        actual_sha256=None,
                        byte_size=None,
                        is_regular_file=False,
                        error=(
                            "Não foi possível consultar o objeto: "
                            f"{exc}"
                        ),
                    )
                )
                continue

            if not stat.S_ISREG(metadata.st_mode):
                entries.append(
                    PhysicalPayloadEntry(
                        path=str(path),
                        declared_sha256=declared_hash,
                        actual_sha256=None,
                        byte_size=None,
                        is_regular_file=False,
                        error="O objeto não é um arquivo regular.",
                    )
                )
                continue

            try:
                payload = path.read_bytes()

            except OSError as exc:
                entries.append(
                    PhysicalPayloadEntry(
                        path=str(path),
                        declared_sha256=declared_hash,
                        actual_sha256=None,
                        byte_size=None,
                        is_regular_file=True,
                        error=(
                            "Não foi possível ler o arquivo: "
                            f"{exc}"
                        ),
                    )
                )
                continue

            entries.append(
                PhysicalPayloadEntry(
                    path=str(path),
                    declared_sha256=declared_hash,
                    actual_sha256=hashlib.sha256(payload).hexdigest(),
                    byte_size=len(payload),
                    is_regular_file=True,
                )
            )

        return (
            tuple(entries),
            temporary_files_ignored,
            tuple(scan_errors),
        )

    @staticmethod
    def _declared_hash_from_path(
        relative_path: Path,
    ) -> str | None:
        """Valida o endereço content-addressed do arquivo."""

        parts = relative_path.parts

        if len(parts) != 3:
            return None

        first_directory, second_directory, filename = parts

        if not filename.endswith(".payload"):
            return None

        declared_hash = filename.removesuffix(".payload")

        if not _SHA256_PATTERN.fullmatch(declared_hash):
            return None

        if first_directory != declared_hash[:2]:
            return None

        if second_directory != declared_hash[2:4]:
            return None

        return declared_hash

    def _reconcile_physical_entry(
        self,
        *,
        entry: PhysicalPayloadEntry,
        database_records: dict[str, dict[str, object]],
        database_hashes_seen: set[str],
    ) -> ReconciliationFinding:
        """Compara um objeto físico com seu registro DuckDB."""

        payload_hash = entry.declared_sha256

        database_record = (
            database_records.get(payload_hash)
            if payload_hash is not None
            else None
        )

        if database_record is not None and payload_hash is not None:
            database_hashes_seen.add(payload_hash)

        if (
            not entry.is_regular_file
            or entry.error is not None
            or payload_hash is None
        ):
            return ReconciliationFinding(
                status=ReconciliationStatus.INVALID_OBJECT,
                payload_sha256=payload_hash,
                storage_uri=(
                    str(database_record["storage_uri"])
                    if database_record is not None
                    else None
                ),
                physical_path=entry.path,
                database_byte_size=(
                    int(database_record["byte_size"])
                    if database_record is not None
                    else None
                ),
                physical_byte_size=entry.byte_size,
                message=(
                    entry.error
                    or (
                        "O arquivo não respeita a estrutura "
                        "content-addressed esperada."
                    )
                ),
            )

        if database_record is None:
            return ReconciliationFinding(
                status=ReconciliationStatus.ORPHAN_FILE,
                payload_sha256=payload_hash,
                storage_uri=None,
                physical_path=entry.path,
                database_byte_size=None,
                physical_byte_size=entry.byte_size,
                message=(
                    "O arquivo físico não possui registro correspondente "
                    "na tabela raw_payloads."
                ),
            )

        database_size = int(database_record["byte_size"])
        database_uri = str(database_record["storage_uri"])

        if entry.actual_sha256 != payload_hash:
            return ReconciliationFinding(
                status=ReconciliationStatus.HASH_MISMATCH,
                payload_sha256=payload_hash,
                storage_uri=database_uri,
                physical_path=entry.path,
                database_byte_size=database_size,
                physical_byte_size=entry.byte_size,
                message=(
                    "O conteúdo físico não corresponde ao SHA-256 "
                    "declarado no endereço do payload."
                ),
            )

        if entry.byte_size != database_size:
            return ReconciliationFinding(
                status=ReconciliationStatus.SIZE_MISMATCH,
                payload_sha256=payload_hash,
                storage_uri=database_uri,
                physical_path=entry.path,
                database_byte_size=database_size,
                physical_byte_size=entry.byte_size,
                message=(
                    "O tamanho físico diverge do byte_size "
                    "registrado no DuckDB."
                ),
            )

        expected_uri = Path(entry.path).as_uri()

        if not self._uris_match(database_uri, expected_uri):
            return ReconciliationFinding(
                status=ReconciliationStatus.STORAGE_URI_MISMATCH,
                payload_sha256=payload_hash,
                storage_uri=database_uri,
                physical_path=entry.path,
                database_byte_size=database_size,
                physical_byte_size=entry.byte_size,
                message=(
                    "O storage_uri registrado no DuckDB não corresponde "
                    "ao endereço físico encontrado."
                ),
            )

        return ReconciliationFinding(
            status=ReconciliationStatus.CONSISTENT,
            payload_sha256=payload_hash,
            storage_uri=database_uri,
            physical_path=entry.path,
            database_byte_size=database_size,
            physical_byte_size=entry.byte_size,
            message=(
                "Arquivo físico e metadados DuckDB correspondem."
            ),
        )

    @staticmethod
    def _uris_match(
        database_uri: str,
        expected_uri: str,
    ) -> bool:
        """Compara as URIs produzidas pelo armazenamento físico."""

        return database_uri == expected_uri
