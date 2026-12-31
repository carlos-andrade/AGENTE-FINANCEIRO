
"""Armazenamento local imutável de payloads endereçados por SHA-256."""

from __future__ import annotations

import hashlib
import os
import stat
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from agente_financeiro.core.evidence import validate_sha256
from agente_financeiro.data.persistence.exceptions import (
    ImmutablePayloadConflictError,
    PayloadIntegrityError,
    PayloadNotFoundError,
    PersistenceTransactionError,
)
from agente_financeiro.data.persistence.models import RawPayloadRecord


class _UnsafePayloadObjectError(OSError):
    """Objeto substituído, não regular ou modificado durante a leitura."""


class FileSystemRawPayloadStore:
    """Armazena payloads brutos em estrutura endereçada por conteúdo.

    O conteúdo é gravado em arquivo temporário e promovido por hard link.
    A promoção não substitui arquivos existentes.

    A raiz deve estar em um sistema de arquivos que suporte hard links.
    Não existe fallback para operações que permitam sobrescrita.
    """

    def __init__(self, root: str | Path) -> None:
        self._root = Path(root).expanduser().resolve()

    @property
    def root(self) -> Path:
        """Retorna o diretório-raiz configurado."""

        return self._root

    def store(
        self,
        *,
        payload: bytes,
        media_type: str,
    ) -> RawPayloadRecord:
        """Armazena os bytes originais sem permitir sobrescrita."""

        if not isinstance(payload, bytes):
            raise TypeError("payload deve ser uma instância de bytes.")

        normalized_media_type = media_type.strip()

        if not normalized_media_type or len(normalized_media_type) > 128:
            raise ValueError(
                "media_type deve possuir entre 1 e 128 caracteres."
            )

        payload_sha256 = hashlib.sha256(payload).hexdigest()
        destination = self._payload_path(payload_sha256)

        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise PersistenceTransactionError(
                "Não foi possível preparar o diretório do payload."
            ) from exc

        temporary_path: Path | None = None

        try:
            temporary_path = self._write_temporary_file(
                directory=destination.parent,
                payload=payload,
            )

            try:
                os.link(temporary_path, destination)

            except FileExistsError:
                return self._build_existing_record(
                    destination=destination,
                    payload_sha256=payload_sha256,
                    expected_payload=payload,
                    media_type=normalized_media_type,
                )

            except OSError as exc:
                raise PersistenceTransactionError(
                    "Não foi possível promover atomicamente "
                    "o payload para seu endereço definitivo."
                ) from exc

            return self._build_record(
                destination=destination,
                payload_sha256=payload_sha256,
                byte_size=len(payload),
                media_type=normalized_media_type,
                created_at=datetime.now(UTC),
            )

        finally:
            if temporary_path is not None:
                active_exception = sys.exception()

                try:
                    temporary_path.unlink(missing_ok=True)

                except OSError as cleanup_error:
                    if active_exception is not None:
                        active_exception.add_note(
                            "Falha adicional ao remover o arquivo "
                            f"temporário: {cleanup_error}"
                        )
                    else:
                        raise PersistenceTransactionError(
                            "Não foi possível remover o arquivo temporário."
                        ) from cleanup_error

    def read(self, payload_sha256: str) -> bytes:
        """Recupera o payload verificando sua identidade e SHA-256."""

        normalized_hash = self._normalize_hash(payload_sha256)
        destination = self._payload_path(normalized_hash)

        try:
            payload = self._read_regular_file_safely(destination)

        except FileNotFoundError as exc:
            raise PayloadNotFoundError(
                "O payload solicitado não foi encontrado."
            ) from exc

        except _UnsafePayloadObjectError as exc:
            raise PayloadIntegrityError(
                "O objeto armazenado não é seguro ou foi "
                "modificado durante a leitura."
            ) from exc

        except OSError as exc:
            raise PersistenceTransactionError(
                "Não foi possível ler o payload armazenado."
            ) from exc

        actual_hash = hashlib.sha256(payload).hexdigest()

        if actual_hash != normalized_hash:
            raise PayloadIntegrityError(
                "O conteúdo armazenado não corresponde ao SHA-256 informado."
            )

        return payload

    @staticmethod
    def _read_regular_file_safely(
        path: Path,
    ) -> bytes:
        """Lê um arquivo regular validando o descritor efetivamente aberto.

        O_NOFOLLOW é utilizado quando disponibilizado pelo sistema.
        A identidade do objeto é comparada entre lstat e fstat.

        A verificação reduz a janela TOCTOU, mas não representa uma
        garantia absoluta contra corridas de diretórios ancestrais.
        """

        try:
            metadata_before = path.lstat()

        except FileNotFoundError:
            raise

        except OSError:
            raise

        if not stat.S_ISREG(metadata_before.st_mode):
            raise _UnsafePayloadObjectError(
                "O objeto não é um arquivo regular."
            )

        flags = os.O_RDONLY
        flags |= getattr(os, "O_BINARY", 0)
        flags |= getattr(os, "O_NOFOLLOW", 0)

        descriptor: int | None = None

        try:
            descriptor = os.open(path, flags)

            opened_metadata = os.fstat(descriptor)

            if not stat.S_ISREG(opened_metadata.st_mode):
                raise _UnsafePayloadObjectError(
                    "O descritor aberto não corresponde "
                    "a um arquivo regular."
                )

            if (
                metadata_before.st_dev != opened_metadata.st_dev
                or metadata_before.st_ino != opened_metadata.st_ino
            ):
                raise _UnsafePayloadObjectError(
                    "O objeto foi substituído entre a inspeção "
                    "e a abertura."
                )

            with os.fdopen(descriptor, "rb") as file:
                descriptor = None

                payload = file.read()
                metadata_after = os.fstat(file.fileno())

            if not stat.S_ISREG(metadata_after.st_mode):
                raise _UnsafePayloadObjectError(
                    "O objeto deixou de ser um arquivo regular."
                )

            if (
                opened_metadata.st_dev != metadata_after.st_dev
                or opened_metadata.st_ino != metadata_after.st_ino
            ):
                raise _UnsafePayloadObjectError(
                    "A identidade do arquivo mudou durante a leitura."
                )

            if (
                opened_metadata.st_size != metadata_after.st_size
                or opened_metadata.st_mtime_ns
                != metadata_after.st_mtime_ns
                or opened_metadata.st_ctime_ns
                != metadata_after.st_ctime_ns
            ):
                raise _UnsafePayloadObjectError(
                    "O arquivo foi modificado durante a leitura."
                )

            if len(payload) != metadata_after.st_size:
                raise _UnsafePayloadObjectError(
                    "O tamanho lido diverge do tamanho informado "
                    "pelo descritor."
                )

            return payload

        finally:
            if descriptor is not None:
                os.close(descriptor)

    def _write_temporary_file(
        self,
        *,
        directory: Path,
        payload: bytes,
    ) -> Path:
        """Grava e sincroniza o conteúdo em arquivo temporário."""

        descriptor: int | None = None
        temporary_path: Path | None = None

        try:
            descriptor, temporary_name = tempfile.mkstemp(
                prefix=".payload-",
                suffix=".tmp",
                dir=directory,
            )

            temporary_path = Path(temporary_name)

            with os.fdopen(descriptor, "wb") as temporary_file:
                descriptor = None
                temporary_file.write(payload)
                temporary_file.flush()
                os.fsync(temporary_file.fileno())

            return temporary_path

        except OSError as exc:
            if descriptor is not None:
                try:
                    os.close(descriptor)
                except OSError:
                    pass

            if temporary_path is not None:
                try:
                    temporary_path.unlink(missing_ok=True)
                except OSError as cleanup_error:
                    exc.add_note(
                        "Falha adicional ao remover arquivo temporário: "
                        f"{cleanup_error}"
                    )

            raise PersistenceTransactionError(
                "Falha ao gravar ou sincronizar o payload temporário."
            ) from exc

    def _build_existing_record(
        self,
        *,
        destination: Path,
        payload_sha256: str,
        expected_payload: bytes,
        media_type: str,
    ) -> RawPayloadRecord:
        """Verifica objeto existente antes de aceitar deduplicação."""

        try:
            metadata = destination.lstat()

        except OSError as exc:
            raise PersistenceTransactionError(
                "Não foi possível verificar o objeto preexistente."
            ) from exc

        if not stat.S_ISREG(metadata.st_mode):
            raise ImmutablePayloadConflictError(
                "O endereço do payload já existe e não contém "
                "um arquivo regular."
            )

        try:
            existing_payload = self._read_regular_file_safely(
                destination
            )

        except FileNotFoundError as exc:
            raise PersistenceTransactionError(
                "O objeto preexistente desapareceu durante a verificação."
            ) from exc

        except _UnsafePayloadObjectError as exc:
            raise PayloadIntegrityError(
                "O objeto preexistente foi substituído ou modificado "
                "durante a verificação."
            ) from exc

        except OSError as exc:
            raise PersistenceTransactionError(
                "Não foi possível verificar o payload preexistente."
            ) from exc

        existing_hash = hashlib.sha256(existing_payload).hexdigest()

        if (
            existing_hash != payload_sha256
            or existing_payload != expected_payload
        ):
            raise PayloadIntegrityError(
                "O objeto preexistente não corresponde ao conteúdo solicitado."
            )

        return self._build_record(
            destination=destination,
            payload_sha256=payload_sha256,
            byte_size=len(existing_payload),
            media_type=media_type,
            created_at=datetime.fromtimestamp(
                metadata.st_mtime,
                tz=UTC,
            ),
        )

    def _build_record(
        self,
        *,
        destination: Path,
        payload_sha256: str,
        byte_size: int,
        media_type: str,
        created_at: datetime,
    ) -> RawPayloadRecord:
        """Constrói os metadados do objeto armazenado."""

        return RawPayloadRecord(
            payload_sha256=payload_sha256,
            storage_uri=destination.as_uri(),
            media_type=media_type,
            byte_size=byte_size,
            compression=None,
            created_at=created_at,
        )

    def _payload_path(self, payload_sha256: str) -> Path:
        """Resolve o endereço determinístico de um payload."""

        return (
            self._root
            / payload_sha256[:2]
            / payload_sha256[2:4]
            / f"{payload_sha256}.payload"
        )

    @staticmethod
    def _normalize_hash(payload_sha256: str) -> str:
        """Valida e normaliza um identificador SHA-256."""

        try:
            normalized = validate_sha256(payload_sha256)

        except (AttributeError, TypeError, ValueError) as exc:
            raise PayloadIntegrityError(
                "O identificador SHA-256 informado é inválido."
            ) from exc

        if normalized is None:
            raise PayloadIntegrityError(
                "O identificador SHA-256 é obrigatório."
            )

        return normalized
