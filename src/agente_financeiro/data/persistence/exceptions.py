"""Exceções específicas da camada de persistência."""


class PersistenceError(RuntimeError):
    """Erro-base da camada de persistência."""


class PayloadIntegrityError(PersistenceError):
    """O conteúdo recebido não corresponde à integridade esperada."""


class PayloadNotFoundError(PersistenceError):
    """O payload solicitado não foi encontrado."""


class ImmutablePayloadConflictError(PersistenceError):
    """Tentativa de substituir conteúdo bruto existente."""


class DuplicateCollectionError(PersistenceError):
    """Tentativa de registrar novamente uma coleta já existente."""


class DuplicateObservationError(PersistenceError):
    """Duplicidade de observação dentro de uma coleta."""


class ReferentialIntegrityError(PersistenceError):
    """Referência para entidade inexistente."""


class PersistenceTransactionError(PersistenceError):
    """Falha durante uma operação transacional."""