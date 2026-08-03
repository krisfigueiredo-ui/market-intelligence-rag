from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.models import IndexRefreshRequest, SettingsUpdate, TransactionCreate


def test_ticker_is_normalized() -> None:
    transaction = TransactionCreate(
        ticker="btc-usd", asset_type="crypto", quantity=0.1, price=100_000
    )
    assert transaction.ticker == "BTC-USD"


def test_ticker_rejects_markup() -> None:
    with pytest.raises(ValidationError):
        TransactionCreate(ticker="<script>", quantity=1, price=1)


def test_settings_reject_invalid_benchmark() -> None:
    with pytest.raises(ValidationError):
        SettingsUpdate(weekly_contribution=100, target_alpha_pct=2, benchmark="SPY/../../")


def test_index_refresh_deduplicates_and_filters() -> None:
    request = IndexRefreshRequest(tickers=[" aapl ", "AAPL", "bad ticker", "BTC-USD"])
    assert request.tickers == ["AAPL", "BTC-USD"]
