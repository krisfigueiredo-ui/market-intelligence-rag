from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

TICKER_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9.\-=^]{0,14}$")


class TransactionCreate(BaseModel):
    ticker: str
    asset_type: Literal["stock", "etf", "crypto", "cash"] = "stock"
    side: Literal["buy", "sell", "deposit", "withdrawal"] = "buy"
    quantity: float = Field(ge=0)
    price: float = Field(ge=0)
    fees: float = Field(default=0, ge=0)
    transacted_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    notes: str = Field(default="", max_length=500)

    @field_validator("ticker")
    @classmethod
    def validate_ticker(cls, value: str) -> str:
        ticker = value.strip().upper()
        if not TICKER_PATTERN.fullmatch(ticker):
            raise ValueError("Ticker contains unsupported characters")
        return ticker


class SettingsUpdate(BaseModel):
    weekly_contribution: float = Field(ge=0, le=1_000_000)
    target_alpha_pct: float = Field(ge=-100, le=100)
    projection_return_pct: float = Field(default=8.0, ge=-99, le=100)
    benchmark: str = "SPY"

    @field_validator("benchmark")
    @classmethod
    def validate_benchmark(cls, value: str) -> str:
        benchmark = value.strip().upper()
        if not TICKER_PATTERN.fullmatch(benchmark):
            raise ValueError("Benchmark ticker is invalid")
        return benchmark


class AgentQuery(BaseModel):
    question: str = Field(min_length=3, max_length=2_000)
    mode: Literal["market_brief", "portfolio_review", "weekly_allocation"] = "market_brief"
    top_k: int = Field(default=6, ge=2, le=12)


class IndexRefreshRequest(BaseModel):
    tickers: list[str] = Field(default_factory=list, max_length=25)

    @field_validator("tickers")
    @classmethod
    def normalize_tickers(cls, values: list[str]) -> list[str]:
        normalized: list[str] = []
        for value in values:
            ticker = value.strip().upper()
            if TICKER_PATTERN.fullmatch(ticker) and ticker not in normalized:
                normalized.append(ticker)
        return normalized
