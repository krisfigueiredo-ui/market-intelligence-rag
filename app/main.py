from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import get_settings
from app.db import Database
from app.models import AgentQuery, IndexRefreshRequest, SettingsUpdate, TransactionCreate
from app.services.analytics import (
    annualized_return,
    annualized_volatility,
    max_drawdown,
    safe_pct_change,
    weekly_return_statistics,
)
from app.services.charts import (
    allocation_chart,
    drawdown_chart,
    performance_chart,
    projection_chart,
    weekly_return_heatmap,
    yearly_scorecard_chart,
)
from app.services.market_data import MarketDataService
from app.services.news import NewsService
from app.services.portfolio import PortfolioService
from app.services.rag import RagService
from app.services.scorecard import ScorecardService

settings = get_settings()
database = Database(settings.database_absolute_path)
market = MarketDataService(settings.market_cache_ttl_seconds, settings.allow_demo_fallback)
portfolio_service = PortfolioService(
    database, settings.default_weekly_contribution, settings.default_target_alpha_pct
)
news_service = NewsService(settings.finnhub_api_key, settings.allow_demo_fallback)
rag_service = RagService(
    database, settings.openai_api_key, settings.openai_model, settings.openai_embedding_model
)
scorecard_service = ScorecardService(database)

APP_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=APP_DIR / "templates")


@asynccontextmanager
async def lifespan(_: FastAPI):
    database.initialize()
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Cited market research, performance tracking, and paper-allocation planning.",
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")


def _combined_portfolio_history(
    positions: list[dict[str, object]], max_points: int = 260
) -> list[dict[str, float | str]]:
    if not positions:
        return market.get_history("SPY")[-max_points:]
    histories: dict[str, dict[str, float]] = {}
    for position in positions:
        ticker = str(position["ticker"])
        histories[ticker] = {
            str(point["date"]): float(point["close"]) for point in market.get_history(ticker)
        }
    common_dates = (
        sorted(set.intersection(*(set(values) for values in histories.values())))
        if histories
        else []
    )
    points: list[dict[str, float | str]] = []
    for date_value in common_dates[-max_points:]:
        total = sum(
            histories[str(position["ticker"])][date_value] * float(position["quantity"])
            for position in positions
        )
        points.append({"date": date_value, "close": round(total, 4)})
    return points


def _dashboard_payload() -> dict[str, object]:
    base_tickers = ["SPY", "QQQ", "DIA", "IWM", "BTC-USD", "ETH-USD", "SOL-USD"]
    initial_quotes = market.get_quotes(base_tickers)
    empty_snapshot = portfolio_service.snapshot(initial_quotes)
    position_tickers = [str(position["ticker"]) for position in empty_snapshot["positions"]]
    quotes = market.get_quotes(base_tickers + position_tickers)
    portfolio = portfolio_service.snapshot(quotes)
    benchmark = str(portfolio["settings"]["benchmark"])
    benchmark_history = market.get_history(benchmark)
    portfolio_history = _combined_portfolio_history(portfolio["positions"])
    leaders = market.get_sector_leaders()
    is_demo_data = (
        bool(portfolio["is_demo"])
        or bool(leaders.get("is_demo"))
        or any(bool(quote.get("is_demo")) for quote in quotes.values())
    )
    news_tickers = list(
        dict.fromkeys(
            position_tickers + [str(row["ticker"]) for row in leaders["diversified_weekly"]]
        )
    )
    articles = news_service.get_news(news_tickers or ["SPY", "QQQ"])

    benchmark_return = 0.0
    if len(benchmark_history) >= 2:
        benchmark_return = safe_pct_change(
            float(benchmark_history[-1]["close"]), float(benchmark_history[0]["close"])
        )
    scorecard_rows = scorecard_service.yearly_rows(
        float(portfolio["return_pct"]), benchmark_return, bool(portfolio["is_demo"])
    )
    if not is_demo_data:
        scorecard_service.record_snapshot(
            float(portfolio["portfolio_value"]),
            float(portfolio["cost_basis"]),
            float(portfolio["return_pct"]),
            benchmark_return,
        )
    alpha_pct = float(portfolio["return_pct"]) - benchmark_return
    target_alpha = float(portfolio["settings"]["target_alpha_pct"])
    portfolio_values = [float(point["close"]) for point in portfolio_history]
    weekly_stats = weekly_return_statistics(portfolio_history)
    latest_market_date = str(benchmark_history[-1]["date"]) if benchmark_history else "Unavailable"
    if latest_market_date != "Unavailable":
        local_today = datetime.now(ZoneInfo("America/New_York")).date().isoformat()
        latest_market_date = min(latest_market_date, local_today)
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "market_status": "Data delayed; verify before acting",
        "latest_market_data_date": latest_market_date,
        "data_mode": "demo" if is_demo_data else "live",
        "ticker_tape": [quotes[ticker] for ticker in base_tickers if ticker in quotes],
        "crypto": [
            quotes[ticker] for ticker in ["BTC-USD", "ETH-USD", "SOL-USD"] if ticker in quotes
        ],
        "portfolio": portfolio,
        "leaders": leaders,
        "news": articles,
        "scorecard": {
            "rows": scorecard_rows,
            "benchmark_return_pct": round(benchmark_return, 2),
            "alpha_pct": round(alpha_pct, 2),
            "target_alpha_pct": target_alpha,
            "goal_progress_pct": round(
                min(max((alpha_pct / target_alpha * 100) if target_alpha else 0, -100), 200), 1
            ),
            "goal_status": "ahead" if alpha_pct >= target_alpha else "behind",
        },
        "performance_statistics": {
            "total_return_pct": round(safe_pct_change(portfolio_values[-1], portfolio_values[0]), 2)
            if len(portfolio_values) >= 2
            else 0.0,
            "annualized_return_pct": round(annualized_return(portfolio_values), 2),
            "annualized_volatility_pct": round(annualized_volatility(portfolio_values), 2),
            "max_drawdown_pct": round(max_drawdown(portfolio_values), 2),
            "best_week_pct": round(weekly_stats["best_week_pct"], 2),
            "worst_week_pct": round(weekly_stats["worst_week_pct"], 2),
            "positive_weeks_pct": round(weekly_stats["positive_weeks_pct"], 2),
            "alpha_pct": round(alpha_pct, 2),
        },
        "charts": {
            "performance": performance_chart(portfolio_history, benchmark_history),
            "weekly_returns": weekly_return_heatmap(portfolio_history),
            "drawdown": drawdown_chart(portfolio_history),
            "allocation": allocation_chart(portfolio["positions"]),
            "projection": projection_chart(portfolio["projection"]),
            "scorecard": yearly_scorecard_chart(scorecard_rows),
        },
        "sources": [
            {
                "id": "market",
                "label": "Market prices",
                "source": "Yahoo Finance via yfinance",
                "caveat": "Quotes may be delayed or adjusted.",
            },
            {
                "id": "news",
                "label": "Live headlines",
                "source": "Finnhub when configured; Yahoo Finance fallback",
                "caveat": "Headlines and summaries may be incomplete.",
            },
            {
                "id": "portfolio",
                "label": "Portfolio ledger",
                "source": "Local SQLite database",
                "caveat": "User-entered records; not a brokerage reconciliation.",
            },
        ],
    }


@app.get("/", response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"app_name": settings.app_name, "openai_enabled": bool(settings.openai_api_key)},
    )


@app.get("/api/health")
def health() -> dict[str, object]:
    return {
        "status": "ok",
        "time": datetime.now(UTC).isoformat(),
        "llm_enabled": bool(settings.openai_api_key),
        "database": str(settings.database_path),
    }


@app.get("/api/dashboard")
def dashboard() -> dict[str, object]:
    return _dashboard_payload()


@app.get("/api/market/quote/{ticker}")
def quote(ticker: str) -> dict[str, object]:
    result = market.get_quotes([ticker.upper()])
    if ticker.upper() not in result:
        raise HTTPException(status_code=404, detail="Ticker not found")
    return result[ticker.upper()]


@app.get("/api/market/history/{ticker}")
def history(ticker: str, period: str = "1y") -> dict[str, object]:
    allowed = {"1mo", "3mo", "6mo", "1y", "2y", "5y"}
    if period not in allowed:
        raise HTTPException(status_code=400, detail=f"Period must be one of {sorted(allowed)}")
    return {
        "ticker": ticker.upper(),
        "period": period,
        "points": market.get_history(ticker, period),
    }


@app.get("/api/leaders")
def leaders() -> dict[str, object]:
    return market.get_sector_leaders()


@app.get("/api/news")
def news(tickers: str = "SPY,QQQ", limit: int = 18) -> dict[str, object]:
    clean = [value.strip().upper() for value in tickers.split(",") if value.strip()]
    return {"articles": news_service.get_news(clean, limit=min(max(limit, 1), 50))}


@app.get("/api/portfolio/transactions")
def list_transactions() -> dict[str, object]:
    return {"transactions": portfolio_service.list_transactions()}


@app.post("/api/portfolio/transactions", status_code=201)
def create_transaction(transaction: TransactionCreate) -> dict[str, object]:
    return portfolio_service.create_transaction(transaction)


@app.delete("/api/portfolio/transactions/{transaction_id}")
def delete_transaction(transaction_id: int) -> dict[str, object]:
    if not portfolio_service.delete_transaction(transaction_id):
        raise HTTPException(status_code=404, detail="Transaction not found")
    return {"deleted": True, "id": transaction_id}


@app.put("/api/settings")
def update_settings(update: SettingsUpdate) -> dict[str, object]:
    return {"settings": portfolio_service.update_settings(update)}


@app.post("/api/agent/refresh-index")
def refresh_index(request: IndexRefreshRequest) -> dict[str, object]:
    tickers = request.tickers or ["SPY", "QQQ", "AAPL", "MSFT", "NVDA", "BTC-USD"]
    articles = news_service.get_news(tickers, limit=40)
    return {"indexed": rag_service.upsert_documents(articles), "tickers": tickers}


@app.post("/api/agent/ask")
def ask_agent(query: AgentQuery) -> dict[str, object]:
    payload = _dashboard_payload()
    if not rag_service.search(query.question, top_k=2):
        rag_service.upsert_documents(list(payload["news"]))
    return rag_service.answer(
        query.question,
        query.mode,
        {
            "portfolio": payload["portfolio"],
            "leaders": payload["leaders"]["diversified_weekly"],
        },
        top_k=query.top_k,
    )
