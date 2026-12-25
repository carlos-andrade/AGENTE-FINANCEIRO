
"""Classificações padronizadas do AGENTE FINANCEIRO.

Este módulo centraliza os valores utilizados pelos contratos
de dados, conectores, agentes e mecanismos de auditoria.
"""

from enum import StrEnum


class Domain(StrEnum):
    """Domínios de atuação do sistema."""

    B3 = "b3"
    INTERNATIONAL = "international"
    MACRO = "macro"
    CRYPTO = "crypto"


class AssetClass(StrEnum):
    """Classes gerais de ativos e instrumentos financeiros."""

    EQUITY = "equity"
    FIXED_INCOME = "fixed_income"
    DERIVATIVE = "derivative"
    FOREIGN_EXCHANGE = "foreign_exchange"
    COMMODITY = "commodity"
    CRYPTO_ASSET = "crypto_asset"
    MARKET_INDEX = "market_index"
    ECONOMIC_INDICATOR = "economic_indicator"


class InstrumentType(StrEnum):
    """Tipos específicos de instrumentos ou referências de mercado."""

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
    """Natureza da informação recebida ou produzida."""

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
    """Frequência ou granularidade temporal de uma observação."""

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
    """Classificação da qualidade dos dados."""

    VALID = "valid"
    INCOMPLETE = "incomplete"
    DELAYED = "delayed"
    SUSPECT = "suspect"
    INVALID = "invalid"
    UNVERIFIED = "unverified"


class ProcessingStatus(StrEnum):
    """Estados padronizados de processamento."""

    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"
    REJECTED = "rejected"


class SourceTier(StrEnum):
    """Hierarquia de confiabilidade e autoridade das fontes."""

    OFFICIAL = "official"
    LICENSED_PROVIDER = "licensed_provider"
    PUBLIC_SECONDARY = "public_secondary"
    INTERNAL = "internal"
