"""Contratos comuns para identificação e classificação de instrumentos B3."""

from datetime import date
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class B3InstrumentClass(StrEnum):
    EQUITY = "equity"
    ETF = "etf"
    REAL_ESTATE_FUND = "real_estate_fund"
    BDR = "bdr"
    OPTION = "option"
    FUTURE = "future"
    COMMODITY = "commodity"
    FIXED_INCOME = "fixed_income"
    OTHER = "other"


class B3OptionType(StrEnum):
    CALL = "call"
    PUT = "put"


class B3InstrumentIdentity(BaseModel):
    """Identidade normalizada; classificação não deve ser inferida apenas pelo ticker."""

    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)

    symbol: str = Field(min_length=1, max_length=32, pattern=r"^[A-Z0-9._-]+$")
    instrument_class: B3InstrumentClass
    description: str | None = Field(default=None, max_length=160)
    isin: str | None = Field(default=None, min_length=12, max_length=12)
    currency: str = Field(default="BRL", min_length=3, max_length=3)
    expiration_date: date | None = None

    @field_validator("symbol", mode="before")
    @classmethod
    def normalize_symbol(cls, value: object) -> object:
        return value.upper() if isinstance(value, str) else value

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency(cls, value: object) -> object:
        return value.upper() if isinstance(value, str) else value


class B3InstrumentTerms(BaseModel):
    """Características específicas opcionais de derivativos e instrumentos."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    option_type: B3OptionType | None = None
    strike_price: Decimal | None = Field(default=None, gt=0)
    expiration_date: date | None = None
    settlement_price: Decimal | None = Field(default=None, gt=0)
    adjustment_price: Decimal | None = Field(default=None, gt=0)
    contract_multiplier: Decimal | None = Field(default=None, gt=0)
    reference_rate: Decimal | None = None

    @model_validator(mode="after")
    def validate_option_terms(self) -> "B3InstrumentTerms":
        if self.option_type is not None and self.strike_price is None:
            raise ValueError("Opções exigem strike_price.")
        return self
