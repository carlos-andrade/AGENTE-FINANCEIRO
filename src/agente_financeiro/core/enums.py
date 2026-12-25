
"""Vocabulário central do sistema AGENTE FINANCEIRO.

Centraliza enums utilizados pelos domínios, dados, processamento
e identidade financeira.

Este módulo define classificações e estados, não regras de negócio.
"""

from enum import StrEnum


class Domain(StrEnum):
    """Domínios de inteligência financeira."""

    B3 = "b3"
    INTERNATIONAL = "international"
    MACRO = "macro"
    CRYPTO = "crypto"


class AssetClass(StrEnum):
    """Classes de ativos e objetos financeiros."""

    EQUITY = "equity"
    FIXED_INCOME = "fixed_income"
    DERIVATIVE = "derivative"
    FOREIGN_EXCHANGE = "foreign_exchange"
    COMMODITY = "commodity"
    CRYPTO_ASSET = "crypto_asset"
    MARKET_INDEX = "market_index"
    ECONOMIC_INDICATOR = "economic_indicator"


class InstrumentType(StrEnum):
    """Tipos de instrumentos financeiros."""

    STOCK = "stock"
    ETF = "etf"
    INDEX = "index"
    FUTURE = "future"
    OPTION = "option"
    FX_PAIR = "fx_pair"
    BOND = "bond"
    INTEREST_RATE = "interest_rate"
    COMMODITY_CONTRACT = "commodity_contract"
    CRYPTOCURRENCY = "cryptocurrency"
    ECONOMIC_SERIES = "economic_series"


class DataKind(StrEnum):
    """Tipos de dados recebidos ou produzidos pelo sistema."""

    QUOTE = "quote"
    TRADE = "trade"
    OHLCV = "ohlcv"
    ORDER_BOOK = "order_book"
    OPEN_INTEREST = "open_interest"
    FUNDING_RATE = "funding_rate"
    ECONOMIC_SERIES = "economic_series"
    CORPORATE_ACTION = "corporate_action"
    ON_CHAIN_METRIC = "on_chain_metric"
    NEWS = "news"
    CALENDAR_EVENT = "calendar_event"


class DataFrequency(StrEnum):
    """Frequências ou granularidades temporais dos dados."""

    TICK = "tick"
    SECOND = "second"
    MINUTE = "minute"
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    ANNUAL = "annual"
    EVENT = "event"


class DataQuality(StrEnum):
    """Classificação da qualidade de um dado."""

    VALID = "valid"
    INCOMPLETE = "incomplete"
    DELAYED = "delayed"
    SUSPECT = "suspect"
    INVALID = "invalid"
    UNVERIFIED = "unverified"


class ProcessingStatus(StrEnum):
    """Estados de execução de um processamento."""

    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"
    REJECTED = "rejected"


class SourceTier(StrEnum):
    """Hierarquia de confiança e natureza das fontes."""

    OFFICIAL = "official"
    LICENSED_PROVIDER = "licensed_provider"
    PUBLIC_SECONDARY = "public_secondary"
    INTERNAL = "internal"


class IdentifierEntityType(StrEnum):
    """Tipos de entidades que podem receber identificadores externos."""

    MARKET = "market"
    INSTRUMENT = "instrument"
    LISTING = "listing"
    ECONOMIC_SERIES = "economic_series"
    CRYPTO_ASSET = "crypto_asset"
    CRYPTO_CONTRACT = "crypto_contract"
    CRYPTO_NETWORK = "crypto_network"
    CRYPTO_WALLET = "crypto_wallet"


class ExternalIdentifierType(StrEnum):
    """Categorias de identificadores emitidos por fontes externas."""

    ISIN = "isin"
    MIC = "mic"
    OFFICIAL = "official"
    PROVIDER = "provider"
    TICKER = "ticker"
    SERIES_CODE = "series_code"
    CONTRACT = "contract"
    BLOCKCHAIN_ADDRESS = "blockchain_address"
    NETWORK_CODE = "network_code"


class ResolutionResult(StrEnum):
    """Resultado de uma tentativa de resolução de identidade."""

    UNIQUE = "unique"
    MATCH_CONFIRMED = "match_confirmed"
    MATCH_PENDING = "match_pending"
    CONFLICT = "conflict"


class AssociationStatus(StrEnum):
    """Estado de uma associação entre identificador e entidade."""

    UNRESOLVED = "unresolved"
    CANDIDATE = "candidate"
    CONFIRMED = "confirmed"
    CONFLICT = "conflict"


class IdentifierStatus(StrEnum):
    """Estado de validade operacional de um identificador."""

    ACTIVE = "active"
    INACTIVE = "inactive"
    DISPUTED = "disputed"
    SUPERSEDED = "superseded"
    RETIRED = "retired"


class EntityLifecycleStatus(StrEnum):
    """Estado do ciclo de vida de uma entidade."""

    ACTIVE = "active"
    RETIRED = "retired"
