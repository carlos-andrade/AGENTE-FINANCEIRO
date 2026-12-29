
"""Gerenciamento do ciclo de vida e das transações DuckDB."""

from __future__ import annotations

import threading
from collections.abc import Sequence
from pathlib import Path
from typing import Self

import duckdb

from agente_financeiro.data.persistence.duckdb.migrations.runner import (
    Migration,
    apply_migrations,
)
from agente_financeiro.data.persistence.exceptions import (
    PersistenceTransactionError,
)


class DuckDBConnectionManager:
    """Gerencia uma conexão DuckDB e serializa transações de escrita.

    Mantém uma única conexão por instância. O lock permanece adquirido
    durante toda a transação, serializando operações entre threads.

    A aplicação deve manter uma instância escritora por arquivo DuckDB.
    Este mecanismo não coordena processos distintos.
    """

    def __init__(
        self,
        database_path: str | Path,
        *,
        read_only: bool = False,
    ) -> None:
        self._database_path = str(database_path)
        self._read_only = read_only
        self._connection: duckdb.DuckDBPyConnection | None = None

        self._lock = threading.RLock()
        self._transaction_active = False
        self._transaction_owner: int | None = None

    @property
    def database_path(self) -> str:
        """Retorna o caminho configurado para o banco."""

        return self._database_path

    @property
    def read_only(self) -> bool:
        """Indica se o gerenciador opera em modo somente leitura."""

        return self._read_only

    @property
    def is_open(self) -> bool:
        """Indica se a conexão está aberta."""

        with self._lock:
            return self._connection is not None

    @property
    def transaction_active(self) -> bool:
        """Indica se existe uma transação ativa nesta instância."""

        with self._lock:
            return self._transaction_active

    def open(self) -> Self:
        """Abre a conexão se ainda não estiver aberta."""

        with self._lock:
            if self._connection is not None:
                return self

            if self._database_path != ":memory:" and not self._read_only:
                database_file = Path(self._database_path)
                database_file.parent.mkdir(
                    parents=True,
                    exist_ok=True,
                )

            try:
                self._connection = duckdb.connect(
                    database=self._database_path,
                    read_only=self._read_only,
                )
            except duckdb.Error as exc:
                raise PersistenceTransactionError(
                    "Não foi possível abrir a conexão DuckDB."
                ) from exc

            return self

    def initialize(
        self,
        migrations: Sequence[Migration] | None = None,
    ) -> tuple[int, ...]:
        """Abre o banco e aplica as migrations pendentes."""

        if self._read_only:
            raise PersistenceTransactionError(
                "Não é permitido inicializar migrations em modo somente leitura."
            )

        with self._lock:
            if self._transaction_active:
                raise PersistenceTransactionError(
                    "Não é possível inicializar migrations durante uma transação."
                )

            self.open()

            if self._connection is None:
                raise PersistenceTransactionError(
                    "A conexão DuckDB não foi inicializada."
                )

            try:
                return apply_migrations(
                    self._connection,
                    migrations,
                )
            except Exception as exc:
                raise PersistenceTransactionError(
                    "Falha durante a inicialização do banco DuckDB."
                ) from exc

    def begin_transaction(self) -> duckdb.DuckDBPyConnection:
        """Inicia uma transação e mantém o lock até sua finalização."""

        self._lock.acquire()

        try:
            if self._transaction_active:
                raise PersistenceTransactionError(
                    "Já existe uma transação ativa neste gerenciador."
                )

            if self._read_only:
                raise PersistenceTransactionError(
                    "Não é permitido iniciar transação de escrita "
                    "em modo somente leitura."
                )

            self.open()

            if self._connection is None:
                raise PersistenceTransactionError(
                    "A conexão DuckDB não está disponível."
                )

            self._connection.execute("BEGIN TRANSACTION")

            self._transaction_active = True
            self._transaction_owner = threading.get_ident()

            return self._connection

        except BaseException:
            self._lock.release()
            raise

    def finish_transaction(self, *, commit: bool) -> None:
        """Confirma ou reverte a transação e libera o lock."""

        if not self._transaction_active:
            raise PersistenceTransactionError(
                "Não existe transação ativa para finalizar."
            )

        if self._transaction_owner != threading.get_ident():
            raise PersistenceTransactionError(
                "A transação deve ser finalizada pela thread que a iniciou."
            )

        connection = self._connection
        operation_error: BaseException | None = None

        try:
            if connection is None:
                operation_error = PersistenceTransactionError(
                    "A conexão DuckDB foi perdida durante a transação."
                )
            else:
                try:
                    if commit:
                        connection.execute("COMMIT")
                    else:
                        connection.execute("ROLLBACK")

                except BaseException as exc:
                    operation_error = exc

                    try:
                        connection.execute("ROLLBACK")
                    except BaseException:
                        pass

        finally:
            self._transaction_active = False
            self._transaction_owner = None
            self._lock.release()

        if operation_error is not None:
            action = "confirmar" if commit else "reverter"

            raise PersistenceTransactionError(
                f"Falha ao {action} a transação DuckDB."
            ) from operation_error

    def close(self) -> None:
        """Fecha a conexão, desde que não exista transação ativa."""

        with self._lock:
            if self._transaction_active:
                raise PersistenceTransactionError(
                    "Não é permitido fechar o banco durante uma transação."
                )

            if self._connection is None:
                return

            try:
                self._connection.close()
            except duckdb.Error as exc:
                raise PersistenceTransactionError(
                    "Falha ao fechar a conexão DuckDB."
                ) from exc
            finally:
                self._connection = None

    def __enter__(self) -> Self:
        """Abre o gerenciador ao entrar em um contexto."""

        return self.open()

    def __exit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        traceback: object | None,
    ) -> None:
        """Fecha a conexão ao sair do contexto."""

        self.close()
