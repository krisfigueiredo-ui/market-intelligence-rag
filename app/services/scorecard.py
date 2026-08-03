from __future__ import annotations

from datetime import UTC, datetime

from app.db import Database


class ScorecardService:
    def __init__(self, database: Database):
        self.database = database

    def record_snapshot(
        self,
        portfolio_value: float,
        net_contributions: float,
        portfolio_return_pct: float,
        benchmark_return_pct: float,
    ) -> None:
        today = datetime.now(UTC).date().isoformat()
        self.database.execute(
            """
            INSERT INTO scorecard_snapshots
                (snapshot_date, portfolio_value, net_contributions, portfolio_return_pct, benchmark_return_pct, alpha_pct)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(snapshot_date) DO UPDATE SET
                portfolio_value = excluded.portfolio_value,
                net_contributions = excluded.net_contributions,
                portfolio_return_pct = excluded.portfolio_return_pct,
                benchmark_return_pct = excluded.benchmark_return_pct,
                alpha_pct = excluded.alpha_pct
            """,
            (
                today,
                portfolio_value,
                net_contributions,
                portfolio_return_pct,
                benchmark_return_pct,
                portfolio_return_pct - benchmark_return_pct,
            ),
        )

    def yearly_rows(
        self, current_return_pct: float, benchmark_return_pct: float, is_demo: bool
    ) -> list[dict[str, object]]:
        rows = self.database.fetch_all(
            """
            SELECT
                substr(snapshot_date, 1, 4) AS year,
                MIN(portfolio_return_pct) AS first_portfolio_return,
                MAX(portfolio_return_pct) AS last_portfolio_return,
                MIN(benchmark_return_pct) AS first_benchmark_return,
                MAX(benchmark_return_pct) AS last_benchmark_return
            FROM scorecard_snapshots
            GROUP BY substr(snapshot_date, 1, 4)
            ORDER BY year
            """
        )
        output = (
            [
                {
                    "year": str(row["year"]),
                    "portfolio_return_pct": round(float(row["last_portfolio_return"]), 2),
                    "benchmark_return_pct": round(float(row["last_benchmark_return"]), 2),
                    "alpha_pct": round(
                        float(row["last_portfolio_return"]) - float(row["last_benchmark_return"]), 2
                    ),
                    "status": "beat"
                    if float(row["last_portfolio_return"]) > float(row["last_benchmark_return"])
                    else "lagged",
                    "is_demo": False,
                }
                for row in rows
            ]
            if not is_demo
            else []
        )
        current_year = str(datetime.now(UTC).year)
        if not output:
            if is_demo:
                output.extend(
                    [
                        {
                            "year": str(int(current_year) - 2),
                            "portfolio_return_pct": 18.4,
                            "benchmark_return_pct": 24.2,
                            "alpha_pct": -5.8,
                            "status": "lagged",
                            "is_demo": True,
                        },
                        {
                            "year": str(int(current_year) - 1),
                            "portfolio_return_pct": 27.7,
                            "benchmark_return_pct": 23.3,
                            "alpha_pct": 4.4,
                            "status": "beat",
                            "is_demo": True,
                        },
                    ]
                )
            output.append(
                {
                    "year": current_year,
                    "portfolio_return_pct": round(current_return_pct, 2),
                    "benchmark_return_pct": round(benchmark_return_pct, 2),
                    "alpha_pct": round(current_return_pct - benchmark_return_pct, 2),
                    "status": "beat" if current_return_pct > benchmark_return_pct else "lagged",
                    "is_demo": is_demo,
                }
            )
        return output
