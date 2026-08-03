from __future__ import annotations

from datetime import UTC, datetime

from app.db import Database
from app.models import SettingsUpdate, TransactionCreate
from app.services.portfolio import PortfolioService


def make_service(tmp_path) -> PortfolioService:
    database = Database(tmp_path / "northstar-test.db")
    database.initialize()
    return PortfolioService(database, default_weekly=100, default_alpha=2)


def test_transaction_round_trip(tmp_path) -> None:
    service = make_service(tmp_path)
    created = service.create_transaction(
        TransactionCreate(
            ticker="aapl",
            quantity=1.5,
            price=200,
            fees=1,
            transacted_at=datetime(2026, 8, 1, tzinfo=UTC),
        )
    )
    assert created["id"] > 0
    rows = service.list_transactions()
    assert rows[0]["ticker"] == "AAPL"
    assert rows[0]["quantity"] == 1.5


def test_snapshot_uses_real_ledger_after_first_transaction(tmp_path) -> None:
    service = make_service(tmp_path)
    service.create_transaction(TransactionCreate(ticker="MSFT", quantity=2, price=100))
    snapshot = service.snapshot({"MSFT": {"price": 125, "change_pct": 1.0}})
    assert snapshot["is_demo"] is False
    assert snapshot["portfolio_value"] == 250
    assert snapshot["unrealized_pl"] == 50


def test_empty_snapshot_is_visibly_demo(tmp_path) -> None:
    service = make_service(tmp_path)
    quotes = {
        "SPY": {"price": 650, "change_pct": 0},
        "NVDA": {"price": 180, "change_pct": 0},
        "MSFT": {"price": 520, "change_pct": 0},
        "BTC-USD": {"price": 118_000, "change_pct": 0},
    }
    snapshot = service.snapshot(quotes)
    assert snapshot["is_demo"] is True
    assert snapshot["positions"]


def test_settings_are_persisted(tmp_path) -> None:
    service = make_service(tmp_path)
    result = service.update_settings(
        SettingsUpdate(
            weekly_contribution=175,
            target_alpha_pct=3.5,
            projection_return_pct=7.5,
            benchmark="QQQ",
        )
    )
    assert result == {
        "weekly_contribution": 175.0,
        "target_alpha_pct": 3.5,
        "projection_return_pct": 7.5,
        "benchmark": "QQQ",
    }
