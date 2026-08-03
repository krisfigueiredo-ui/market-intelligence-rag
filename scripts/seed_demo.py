from __future__ import annotations

from app.config import get_settings
from app.db import Database
from app.models import TransactionCreate
from app.services.portfolio import DEMO_TRANSACTIONS, PortfolioService


def main() -> None:
    settings = get_settings()
    database = Database(settings.database_absolute_path)
    database.initialize()
    service = PortfolioService(
        database, settings.default_weekly_contribution, settings.default_target_alpha_pct
    )
    if service.list_transactions():
        raise SystemExit("Ledger already contains transactions; no demo rows were added.")
    for row in DEMO_TRANSACTIONS:
        service.create_transaction(TransactionCreate(**row))
    print(f"Seeded {len(DEMO_TRANSACTIONS)} demo transactions into {database.path}")


if __name__ == "__main__":
    main()
