
"""Contratos, modelos e armazenamento da camada de persistência."""

from agente_financeiro.data.persistence.exceptions import (
    DuplicateCollectionError,
    DuplicateObservationError,
    ImmutablePayloadConflictError,
    PayloadIntegrityError,
    PayloadNotFoundError,
    PersistenceError,
    PersistenceTransactionError,
    ReferentialIntegrityError,
)
from agente_financeiro.data.persistence.filesystem import (
    FileSystemRawPayloadStore,
)
from agente_financeiro.data.persistence.models import (
    CollectionRun,
    CollectionStatus,
    CollectionStatusEvent,
    OHLCVObservation,
    PersistedQualityAssessment,
    PersistedQualityFinding,
    RawPayloadRecord,
)

__all__ = [
    "CollectionRun",
    "CollectionStatus",
    "CollectionStatusEvent",
    "DuplicateCollectionError",
    "DuplicateObservationError",
    "FileSystemRawPayloadStore",
    "ImmutablePayloadConflictError",
    "OHLCVObservation",
    "PayloadIntegrityError",
    "PayloadNotFoundError",
    "PersistedQualityAssessment",
    "PersistedQualityFinding",
    "PersistenceError",
    "PersistenceTransactionError",
    "RawPayloadRecord",
    "ReferentialIntegrityError",
]
