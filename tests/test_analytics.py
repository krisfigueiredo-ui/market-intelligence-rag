from __future__ import annotations

import pytest

from app.services.analytics import (
    annualized_return,
    annualized_volatility,
    calculate_holdings,
    diversified_leaders,
    enrich_holdings,
    max_drawdown,
    project_weekly_contributions,
    safe_pct_change,
    weekly_return_statistics,
)


def test_safe_pct_change() -> None:
    assert safe_pct_change(110, 100) == pytest.approx(10)
    assert safe_pct_change(90, 100) == pytest.approx(-10)
    assert safe_pct_change(10, 0) == 0


def test_project_weekly_contributions_without_growth() -> None:
    result = project_weekly_contributions(100, 0, years=2, initial_value=500)
    assert result[0] == {
        "year": 1,
        "projected_value": 5700.0,
        "contributions": 5700.0,
        "illustrative_growth": 0.0,
    }
    assert result[-1]["projected_value"] == pytest.approx(10_900)


def test_project_weekly_contributions_compounds() -> None:
    result = project_weekly_contributions(100, 8, years=10)
    assert result[-1]["projected_value"] > result[-1]["contributions"]
    assert result[-1]["contributions"] == pytest.approx(52_000)


def test_holdings_reconstruct_average_cost_after_sale() -> None:
    transactions = [
        {
            "ticker": "AAPL",
            "asset_type": "stock",
            "side": "buy",
            "quantity": 2,
            "price": 100,
            "fees": 1,
            "transacted_at": "2026-01-01",
        },
        {
            "ticker": "AAPL",
            "asset_type": "stock",
            "side": "buy",
            "quantity": 1,
            "price": 130,
            "fees": 0,
            "transacted_at": "2026-02-01",
        },
        {
            "ticker": "AAPL",
            "asset_type": "stock",
            "side": "sell",
            "quantity": 1,
            "price": 150,
            "fees": 0,
            "transacted_at": "2026-03-01",
        },
    ]
    holding = calculate_holdings(transactions)[0]
    assert holding["quantity"] == pytest.approx(2)
    assert holding["cost_basis"] == pytest.approx((201 + 130) * 2 / 3, abs=0.01)


def test_enrich_holdings_calculates_weights_and_pl() -> None:
    holdings = [
        {
            "ticker": "AAPL",
            "asset_type": "stock",
            "quantity": 1.0,
            "cost_basis": 100.0,
            "average_cost": 100.0,
        },
        {
            "ticker": "MSFT",
            "asset_type": "stock",
            "quantity": 2.0,
            "cost_basis": 200.0,
            "average_cost": 100.0,
        },
    ]
    quotes = {
        "AAPL": {"price": 120, "change_pct": 1.2},
        "MSFT": {"price": 90, "change_pct": -0.4},
    }
    result = enrich_holdings(holdings, quotes)
    assert result[0]["ticker"] == "MSFT"
    assert sum(float(row["weight_pct"]) for row in result) == pytest.approx(100, abs=0.02)
    assert next(row for row in result if row["ticker"] == "AAPL")["return_pct"] == 20


def test_diversified_leaders_uses_one_name_per_sector() -> None:
    rows = [
        {"ticker": "A", "sector": "Tech", "weekly": 8},
        {"ticker": "B", "sector": "Tech", "weekly": 7},
        {"ticker": "C", "sector": "Health", "weekly": 6},
        {"ticker": "D", "sector": "Energy", "weekly": 5},
    ]
    result = diversified_leaders(rows, "weekly", limit=3)
    assert [row["ticker"] for row in result] == ["A", "C", "D"]


def test_risk_statistics() -> None:
    values = [100, 110, 105, 90, 95]
    assert max_drawdown(values) == pytest.approx(-18.1818, rel=1e-3)
    assert annualized_volatility(values) > 0


def test_annualized_return() -> None:
    assert annualized_return([100, 110], periods_per_year=1) == pytest.approx(10)
    assert annualized_return([]) == 0
    assert annualized_return([0, 110]) == 0


def test_weekly_return_statistics() -> None:
    points = [
        {"date": "2026-01-02", "close": 100.0},
        {"date": "2026-01-09", "close": 110.0},
        {"date": "2026-01-16", "close": 99.0},
    ]
    result = weekly_return_statistics(points)
    assert result["best_week_pct"] == pytest.approx(10)
    assert result["worst_week_pct"] == pytest.approx(-10)
    assert result["positive_weeks_pct"] == pytest.approx(50)
