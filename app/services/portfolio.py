from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.db import Database
from app.models import SettingsUpdate, TransactionCreate
from app.services.analytics import calculate_holdings, enrich_holdings, project_weekly_contributions

DEMO_TRANSACTIONS: list[dict[str, object]] = [
    {
        "ticker": "SPY",
        "asset_type": "etf",
        "side": "buy",
        "quantity": 0.45,
        "price": 610.20,
        "fees": 0,
        "transacted_at": "2026-05-08T14:30:00+00:00",
    },
    {
        "ticker": "NVDA",
        "asset_type": "stock",
        "side": "buy",
        "quantity": 0.85,
        "price": 159.10,
        "fees": 0,
        "transacted_at": "2026-06-12T14:30:00+00:00",
    },
    {
        "ticker": "MSFT",
        "asset_type": "stock",
        "side": "buy",
        "quantity": 0.30,
        "price": 492.40,
        "fees": 0,
        "transacted_at": "2026-06-26T14:30:00+00:00",
    },
    {
        "ticker": "BTC-USD",
        "asset_type": "crypto",
        "side": "buy",
        "quantity": 0.0018,
        "price": 109_500,
        "fees": 0,
        "transacted_at": "2026-07-10T14:30:00+00:00",
    },
]


class PortfolioService:
    def __init__(self, database: Database, default_weekly: float, default_alpha: float):
        self.database = database
        self.default_weekly = default_weekly
        self.default_alpha = default_alpha

    def list_transactions(self) -> list[dict[str, Any]]:
        rows = self.database.fetch_all(
            "SELECT * FROM transactions ORDER BY transacted_at DESC, id DESC"
        )
        return [dict(row) for row in rows]

    def create_transaction(self, transaction: TransactionCreate) -> dict[str, object]:
        transaction_id = self.database.execute(
            """
            INSERT INTO transactions
                (ticker, asset_type, side, quantity, price, fees, transacted_at, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                transaction.ticker,
                transaction.asset_type,
                transaction.side,
                transaction.quantity,
                transaction.price,
                transaction.fees,
                transaction.transacted_at.isoformat(),
                transaction.notes,
            ),
        )
        return {"id": transaction_id, **transaction.model_dump(mode="json")}

    def delete_transaction(self, transaction_id: int) -> bool:
        row = self.database.fetch_one("SELECT id FROM transactions WHERE id = ?", (transaction_id,))
        if row is None:
            return False
        self.database.execute("DELETE FROM transactions WHERE id = ?", (transaction_id,))
        return True

    def get_settings(self) -> dict[str, float | str]:
        rows = self.database.fetch_all("SELECT key, value FROM settings")
        stored = {str(row["key"]): str(row["value"]) for row in rows}
        return {
            "weekly_contribution": float(stored.get("weekly_contribution", self.default_weekly)),
            "target_alpha_pct": float(stored.get("target_alpha_pct", self.default_alpha)),
            "projection_return_pct": float(stored.get("projection_return_pct", 8.0)),
            "benchmark": stored.get("benchmark", "SPY"),
        }

    def update_settings(self, settings: SettingsUpdate) -> dict[str, float | str]:
        for key, value in settings.model_dump().items():
            self.database.execute(
                """
                INSERT INTO settings(key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (key, str(value), datetime.now(UTC).isoformat()),
            )
        return self.get_settings()

    def snapshot(
        self, quotes: dict[str, dict[str, object]], include_demo_when_empty: bool = True
    ) -> dict[str, object]:
        transactions = self.list_transactions()
        is_demo = not transactions and include_demo_when_empty
        source_transactions = DEMO_TRANSACTIONS if is_demo else transactions
        holdings = calculate_holdings(source_transactions)
        positions = enrich_holdings(holdings, quotes)
        portfolio_value = round(sum(float(row["market_value"]) for row in positions), 2)
        cost_basis = round(sum(float(row["cost_basis"]) for row in positions), 2)
        unrealized_pl = round(portfolio_value - cost_basis, 2)
        return_pct = round(unrealized_pl / cost_basis * 100, 2) if cost_basis else 0.0
        settings = self.get_settings()
        return {
            "positions": positions,
            "transactions": source_transactions,
            "portfolio_value": portfolio_value,
            "cost_basis": cost_basis,
            "unrealized_pl": unrealized_pl,
            "return_pct": return_pct,
            "is_demo": is_demo,
            "settings": settings,
            "projection": project_weekly_contributions(
                float(settings["weekly_contribution"]),
                float(settings["projection_return_pct"]),
                years=10,
                initial_value=portfolio_value,
            ),
        }
