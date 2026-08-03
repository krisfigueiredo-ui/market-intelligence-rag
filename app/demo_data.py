from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta

DEMO_QUOTES = {
    "SPY": (648.92, 0.62, "S&P 500 ETF"),
    "QQQ": (587.14, 0.88, "Nasdaq 100 ETF"),
    "DIA": (459.40, 0.21, "Dow Jones ETF"),
    "IWM": (236.81, -0.34, "Russell 2000 ETF"),
    "AAPL": (231.16, 1.21, "Apple"),
    "MSFT": (526.48, 0.79, "Microsoft"),
    "NVDA": (182.37, 2.41, "NVIDIA"),
    "JPM": (291.75, -0.22, "JPMorgan Chase"),
    "XOM": (116.24, 0.45, "Exxon Mobil"),
    "LLY": (793.92, 1.14, "Eli Lilly"),
    "BTC-USD": (118_420.0, 1.82, "Bitcoin"),
    "ETH-USD": (4_180.0, 2.06, "Ethereum"),
    "SOL-USD": (196.70, -0.58, "Solana"),
}


DEMO_SECTOR_LEADERS = [
    ("Technology", "NVDA", "NVIDIA", 2.41, 8.73),
    ("Communication", "META", "Meta Platforms", 1.92, 6.81),
    ("Health Care", "LLY", "Eli Lilly", 1.14, 5.48),
    ("Industrials", "GE", "GE Aerospace", 0.98, 4.93),
    ("Financials", "GS", "Goldman Sachs", 0.83, 4.46),
    ("Consumer Discretionary", "AMZN", "Amazon", 0.77, 3.94),
    ("Energy", "XOM", "Exxon Mobil", 0.45, 3.31),
    ("Utilities", "VST", "Vistra", 0.42, 3.08),
    ("Materials", "FCX", "Freeport-McMoRan", 0.34, 2.72),
    ("Real Estate", "PLD", "Prologis", -0.13, 1.18),
    ("Consumer Staples", "COST", "Costco", -0.21, 0.84),
]


def demo_history(ticker: str, days: int = 260) -> list[dict[str, float | str]]:
    base = DEMO_QUOTES.get(ticker, (100.0, 0.0, ticker))[0]
    now = datetime.now(UTC)
    points: list[dict[str, float | str]] = []
    for offset in range(days, -1, -1):
        date = now - timedelta(days=offset)
        trend = (days - offset) / max(days, 1)
        seasonality = math.sin((days - offset) / 13) * 0.025
        price = base * (0.79 + 0.21 * trend + seasonality)
        points.append({"date": date.date().isoformat(), "close": round(price, 2)})
    return points


def demo_news() -> list[dict[str, object]]:
    now = datetime.now(UTC)
    return [
        {
            "id": "demo-market-breadth",
            "title": "Market breadth improves as cyclicals join the advance",
            "summary": "A broader group of sectors participated while megacap technology retained leadership.",
            "source": "Northstar demo feed",
            "url": "#",
            "published_at": (now - timedelta(minutes=18)).isoformat(),
            "tickers": ["SPY", "QQQ"],
            "sentiment": "positive",
        },
        {
            "id": "demo-ai-capex",
            "title": "AI infrastructure spending remains a major earnings driver",
            "summary": "Investors are focused on order visibility, margins, and the durability of data-center demand.",
            "source": "Northstar demo feed",
            "url": "#",
            "published_at": (now - timedelta(hours=1, minutes=12)).isoformat(),
            "tickers": ["NVDA", "MSFT"],
            "sentiment": "positive",
        },
        {
            "id": "demo-rates",
            "title": "Rates sensitivity returns to the center of the equity debate",
            "summary": "Long-duration equities and real estate remain responsive to changes in the expected policy path.",
            "source": "Northstar demo feed",
            "url": "#",
            "published_at": (now - timedelta(hours=2, minutes=6)).isoformat(),
            "tickers": ["SPY", "PLD"],
            "sentiment": "neutral",
        },
        {
            "id": "demo-crypto",
            "title": "Digital assets trade higher as institutional flows stabilize",
            "summary": "Bitcoin and Ethereum gained while traders monitored leverage and weekend liquidity.",
            "source": "Northstar demo feed",
            "url": "#",
            "published_at": (now - timedelta(hours=3, minutes=20)).isoformat(),
            "tickers": ["BTC-USD", "ETH-USD"],
            "sentiment": "positive",
        },
    ]
