from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Sequence
from datetime import date, datetime


def safe_pct_change(current: float, previous: float) -> float:
    if previous == 0:
        return 0.0
    return ((current / previous) - 1.0) * 100.0


def normalize_series(points: Sequence[dict[str, float | str]]) -> list[dict[str, float | str]]:
    if not points:
        return []
    first = float(points[0]["close"])
    if first == 0:
        return []
    return [
        {"date": point["date"], "value": round(float(point["close"]) / first * 100.0, 4)}
        for point in points
    ]


def annualized_volatility(values: Sequence[float], periods_per_year: int = 252) -> float:
    if len(values) < 3:
        return 0.0
    returns = [values[index] / values[index - 1] - 1 for index in range(1, len(values))]
    mean = sum(returns) / len(returns)
    variance = sum((item - mean) ** 2 for item in returns) / max(len(returns) - 1, 1)
    return math.sqrt(variance) * math.sqrt(periods_per_year) * 100


def annualized_return(values: Sequence[float], periods_per_year: int = 252) -> float:
    if len(values) < 2 or values[0] <= 0 or values[-1] <= 0:
        return 0.0
    periods = len(values) - 1
    return ((values[-1] / values[0]) ** (periods_per_year / periods) - 1) * 100


def weekly_return_statistics(
    points: Sequence[dict[str, float | str]],
) -> dict[str, float]:
    if len(points) < 2:
        return {"best_week_pct": 0.0, "worst_week_pct": 0.0, "positive_weeks_pct": 0.0}
    weekly_closes: dict[tuple[int, int], float] = {}
    for point in points:
        parsed = parse_iso_date(str(point["date"]))
        iso_year, iso_week, _ = parsed.isocalendar()
        weekly_closes[(iso_year, iso_week)] = float(point["close"])
    ordered = [weekly_closes[key] for key in sorted(weekly_closes)]
    returns = [
        safe_pct_change(ordered[index], ordered[index - 1]) for index in range(1, len(ordered))
    ]
    if not returns:
        return {"best_week_pct": 0.0, "worst_week_pct": 0.0, "positive_weeks_pct": 0.0}
    return {
        "best_week_pct": max(returns),
        "worst_week_pct": min(returns),
        "positive_weeks_pct": sum(value > 0 for value in returns) / len(returns) * 100,
    }


def max_drawdown(values: Sequence[float]) -> float:
    if not values:
        return 0.0
    peak = values[0]
    worst = 0.0
    for value in values:
        peak = max(peak, value)
        if peak > 0:
            worst = min(worst, value / peak - 1)
    return worst * 100


def project_weekly_contributions(
    weekly_contribution: float,
    annual_return_pct: float,
    years: int = 10,
    initial_value: float = 0.0,
) -> list[dict[str, float | int]]:
    """Return year-end values using end-of-week contributions.

    This is a planning illustration, not a forecast or promise of return.
    """
    weekly_rate = (1 + annual_return_pct / 100) ** (1 / 52) - 1
    value = float(initial_value)
    contributed = float(initial_value)
    result: list[dict[str, float | int]] = []
    for week in range(1, years * 52 + 1):
        value = value * (1 + weekly_rate) + weekly_contribution
        contributed += weekly_contribution
        if week % 52 == 0:
            result.append(
                {
                    "year": week // 52,
                    "projected_value": round(value, 2),
                    "contributions": round(contributed, 2),
                    "illustrative_growth": round(value - contributed, 2),
                }
            )
    return result


def calculate_holdings(transactions: Iterable[dict[str, object]]) -> list[dict[str, float | str]]:
    lots: dict[str, dict[str, float | str]] = defaultdict(
        lambda: {"quantity": 0.0, "cost_basis": 0.0, "asset_type": "stock"}
    )
    for transaction in sorted(transactions, key=lambda row: str(row["transacted_at"])):
        ticker = str(transaction["ticker"])
        side = str(transaction["side"])
        quantity = float(transaction["quantity"])
        price = float(transaction["price"])
        fees = float(transaction.get("fees", 0) or 0)
        lot = lots[ticker]
        lot["asset_type"] = str(transaction.get("asset_type", "stock"))
        current_quantity = float(lot["quantity"])
        current_cost = float(lot["cost_basis"])

        if side == "buy":
            lot["quantity"] = current_quantity + quantity
            lot["cost_basis"] = current_cost + quantity * price + fees
        elif side == "sell" and current_quantity > 0:
            sold = min(quantity, current_quantity)
            average_cost = current_cost / current_quantity
            lot["quantity"] = current_quantity - sold
            lot["cost_basis"] = max(0.0, current_cost - sold * average_cost)

    holdings: list[dict[str, float | str]] = []
    for ticker, lot in lots.items():
        quantity = float(lot["quantity"])
        if quantity <= 1e-10:
            continue
        cost_basis = float(lot["cost_basis"])
        holdings.append(
            {
                "ticker": ticker,
                "asset_type": str(lot["asset_type"]),
                "quantity": round(quantity, 8),
                "cost_basis": round(cost_basis, 2),
                "average_cost": round(cost_basis / quantity, 4),
            }
        )
    return sorted(holdings, key=lambda row: str(row["ticker"]))


def enrich_holdings(
    holdings: Sequence[dict[str, float | str]],
    quotes: dict[str, dict[str, object]],
) -> list[dict[str, float | str]]:
    enriched: list[dict[str, float | str]] = []
    total_value = 0.0
    for holding in holdings:
        ticker = str(holding["ticker"])
        quote = quotes.get(ticker, {})
        price = float(quote.get("price", holding["average_cost"]))
        market_value = float(holding["quantity"]) * price
        total_value += market_value
        cost_basis = float(holding["cost_basis"])
        enriched.append(
            {
                **holding,
                "price": round(price, 4),
                "market_value": round(market_value, 2),
                "unrealized_pl": round(market_value - cost_basis, 2),
                "return_pct": round(safe_pct_change(market_value, cost_basis), 2),
                "day_change_pct": round(float(quote.get("change_pct", 0)), 2),
                "domain": str(quote.get("domain", "")),
                "logo_url": str(quote.get("logo_url", "")),
            }
        )
    for row in enriched:
        row["weight_pct"] = (
            round(float(row["market_value"]) / total_value * 100, 2) if total_value else 0
        )
    return sorted(enriched, key=lambda row: float(row["market_value"]), reverse=True)


def diversified_leaders(
    leaders: Sequence[dict[str, object]],
    window_key: str,
    limit: int = 5,
) -> list[dict[str, object]]:
    """Select the strongest names without repeating a sector."""
    selected: list[dict[str, object]] = []
    used_sectors: set[str] = set()
    for row in sorted(leaders, key=lambda item: float(item.get(window_key, 0)), reverse=True):
        sector = str(row.get("sector", "Unknown"))
        if sector in used_sectors:
            continue
        selected.append(dict(row))
        used_sectors.add(sector)
        if len(selected) == limit:
            break
    return selected


def parse_iso_date(value: str | date | datetime) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
