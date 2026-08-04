from __future__ import annotations

import threading
import time
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any

import pandas as pd

from app.demo_data import DEMO_QUOTES, DEMO_SECTOR_LEADERS, demo_history
from app.services.analytics import diversified_leaders, safe_pct_change
from app.services.branding import company_brand

SECTOR_UNIVERSE: dict[str, list[tuple[str, str]]] = {
    "Technology": [
        ("AAPL", "Apple"),
        ("MSFT", "Microsoft"),
        ("NVDA", "NVIDIA"),
        ("AVGO", "Broadcom"),
        ("ORCL", "Oracle"),
    ],
    "Communication": [
        ("META", "Meta Platforms"),
        ("GOOGL", "Alphabet"),
        ("NFLX", "Netflix"),
        ("TMUS", "T-Mobile"),
        ("DIS", "Walt Disney"),
    ],
    "Consumer Discretionary": [
        ("AMZN", "Amazon"),
        ("TSLA", "Tesla"),
        ("HD", "Home Depot"),
        ("MCD", "McDonald's"),
        ("BKNG", "Booking Holdings"),
    ],
    "Consumer Staples": [
        ("WMT", "Walmart"),
        ("COST", "Costco"),
        ("PG", "Procter & Gamble"),
        ("KO", "Coca-Cola"),
        ("PM", "Philip Morris"),
    ],
    "Energy": [
        ("XOM", "Exxon Mobil"),
        ("CVX", "Chevron"),
        ("COP", "ConocoPhillips"),
        ("SLB", "SLB"),
        ("EOG", "EOG Resources"),
    ],
    "Financials": [
        ("JPM", "JPMorgan Chase"),
        ("BAC", "Bank of America"),
        ("GS", "Goldman Sachs"),
        ("MS", "Morgan Stanley"),
        ("V", "Visa"),
    ],
    "Health Care": [
        ("LLY", "Eli Lilly"),
        ("UNH", "UnitedHealth"),
        ("JNJ", "Johnson & Johnson"),
        ("ABBV", "AbbVie"),
        ("MRK", "Merck"),
    ],
    "Industrials": [
        ("GE", "GE Aerospace"),
        ("CAT", "Caterpillar"),
        ("RTX", "RTX"),
        ("HON", "Honeywell"),
        ("UPS", "UPS"),
    ],
    "Materials": [
        ("LIN", "Linde"),
        ("FCX", "Freeport-McMoRan"),
        ("NEM", "Newmont"),
        ("APD", "Air Products"),
        ("SHW", "Sherwin-Williams"),
    ],
    "Real Estate": [
        ("PLD", "Prologis"),
        ("AMT", "American Tower"),
        ("EQIX", "Equinix"),
        ("WELL", "Welltower"),
        ("SPG", "Simon Property"),
    ],
    "Utilities": [
        ("NEE", "NextEra Energy"),
        ("SO", "Southern Company"),
        ("DUK", "Duke Energy"),
        ("VST", "Vistra"),
        ("CEG", "Constellation Energy"),
    ],
}


@dataclass(slots=True)
class Quote:
    ticker: str
    name: str
    price: float
    change_pct: float
    previous_close: float
    as_of: str
    source: str
    domain: str = ""
    logo_url: str = ""
    is_demo: bool = False


class MarketDataService:
    def __init__(self, ttl_seconds: int = 300, allow_demo_fallback: bool = True):
        self.ttl_seconds = ttl_seconds
        self.allow_demo_fallback = allow_demo_fallback
        self._cache: dict[str, tuple[float, Any]] = {}
        self._lock = threading.Lock()

    def _get_cache(self, key: str) -> Any | None:
        with self._lock:
            cached = self._cache.get(key)
            if cached and time.time() - cached[0] < self.ttl_seconds:
                return cached[1]
        return None

    def _set_cache(self, key: str, value: Any) -> Any:
        with self._lock:
            self._cache[key] = (time.time(), value)
        return value

    @staticmethod
    def _yf() -> Any:
        import yfinance as yf

        return yf

    @staticmethod
    def _close_frame(frame: pd.DataFrame, tickers: list[str]) -> pd.DataFrame:
        if frame.empty:
            return pd.DataFrame()
        if isinstance(frame.columns, pd.MultiIndex):
            level_zero = frame.columns.get_level_values(0)
            if "Close" in level_zero:
                close = frame["Close"]
            elif "Adj Close" in level_zero:
                close = frame["Adj Close"]
            else:
                return pd.DataFrame()
        else:
            column = "Close" if "Close" in frame.columns else "Adj Close"
            close = frame[[column]].rename(columns={column: tickers[0]})
        if isinstance(close, pd.Series):
            close = close.to_frame(name=tickers[0])
        return close.dropna(how="all")

    def get_quotes(self, tickers: list[str]) -> dict[str, dict[str, object]]:
        clean = list(dict.fromkeys(ticker.strip().upper() for ticker in tickers if ticker.strip()))
        if not clean:
            return {}
        key = "quotes:" + ",".join(sorted(clean))
        cached = self._get_cache(key)
        if cached is not None:
            return cached
        try:
            frame = self._yf().download(
                clean,
                period="10d",
                interval="1d",
                auto_adjust=True,
                progress=False,
                threads=True,
                group_by="column",
            )
            closes = self._close_frame(frame, clean)
            result: dict[str, dict[str, object]] = {}
            for ticker in clean:
                if ticker not in closes.columns:
                    continue
                series = closes[ticker].dropna()
                if len(series) < 2:
                    continue
                quote = Quote(
                    ticker=ticker,
                    name=DEMO_QUOTES.get(ticker, (0, 0, ticker))[2],
                    price=round(float(series.iloc[-1]), 4),
                    change_pct=round(
                        safe_pct_change(float(series.iloc[-1]), float(series.iloc[-2])), 3
                    ),
                    previous_close=round(float(series.iloc[-2]), 4),
                    as_of=datetime.now(UTC).isoformat(),
                    source="Yahoo Finance via yfinance",
                    **company_brand(ticker),
                )
                result[ticker] = asdict(quote)
            if result:
                for ticker in clean:
                    if ticker not in result and self.allow_demo_fallback:
                        result[ticker] = self._demo_quote(ticker)
                return self._set_cache(key, result)
        except Exception:
            if not self.allow_demo_fallback:
                raise
        return self._set_cache(key, {ticker: self._demo_quote(ticker) for ticker in clean})

    def _demo_quote(self, ticker: str) -> dict[str, object]:
        price, change, name = DEMO_QUOTES.get(ticker, (100.0, 0.0, ticker))
        previous_close = price / (1 + change / 100) if change != -100 else price
        return asdict(
            Quote(
                ticker=ticker,
                name=name,
                price=float(price),
                change_pct=float(change),
                previous_close=round(previous_close, 4),
                as_of=datetime.now(UTC).isoformat(),
                source="Northstar demo fallback",
                **company_brand(ticker),
                is_demo=True,
            )
        )

    def get_history(self, ticker: str, period: str = "1y") -> list[dict[str, float | str]]:
        clean = ticker.strip().upper()
        key = f"history:{clean}:{period}"
        cached = self._get_cache(key)
        if cached is not None:
            return cached
        try:
            frame = self._yf().download(
                clean,
                period=period,
                interval="1d",
                auto_adjust=True,
                progress=False,
                threads=False,
            )
            closes = self._close_frame(frame, [clean])
            if clean in closes.columns and len(closes[clean].dropna()) >= 2:
                points = [
                    {"date": index.date().isoformat(), "close": round(float(value), 4)}
                    for index, value in closes[clean].dropna().items()
                ]
                return self._set_cache(key, points)
        except Exception:
            if not self.allow_demo_fallback:
                raise
        return self._set_cache(key, demo_history(clean))

    def get_sector_leaders(self) -> dict[str, object]:
        key = "sector-leaders"
        cached = self._get_cache(key)
        if cached is not None:
            return cached
        ticker_metadata = {
            ticker: {"sector": sector, "name": name}
            for sector, members in SECTOR_UNIVERSE.items()
            for ticker, name in members
        }
        tickers = list(ticker_metadata)
        try:
            frame = self._yf().download(
                tickers,
                period="1mo",
                interval="1d",
                auto_adjust=True,
                progress=False,
                threads=True,
            )
            closes = self._close_frame(frame, tickers)
            rows: list[dict[str, object]] = []
            for ticker, metadata in ticker_metadata.items():
                if ticker not in closes.columns:
                    continue
                series = closes[ticker].dropna()
                if len(series) < 2:
                    continue
                weekly_anchor = (
                    float(series.iloc[-6]) if len(series) >= 6 else float(series.iloc[0])
                )
                rows.append(
                    {
                        "sector": metadata["sector"],
                        "ticker": ticker,
                        "name": metadata["name"],
                        "price": round(float(series.iloc[-1]), 2),
                        "daily_return_pct": round(
                            safe_pct_change(float(series.iloc[-1]), float(series.iloc[-2])), 2
                        ),
                        "weekly_return_pct": round(
                            safe_pct_change(float(series.iloc[-1]), weekly_anchor), 2
                        ),
                        "source": "Yahoo Finance via yfinance",
                        "is_demo": False,
                        **company_brand(ticker),
                    }
                )
            if rows:
                by_sector = {
                    sector: sorted(
                        [row for row in rows if row["sector"] == sector],
                        key=lambda row: float(row["weekly_return_pct"]),
                        reverse=True,
                    )[:5]
                    for sector in SECTOR_UNIVERSE
                }
                payload = {
                    "diversified_daily": diversified_leaders(rows, "daily_return_pct"),
                    "diversified_weekly": diversified_leaders(rows, "weekly_return_pct"),
                    "by_sector": by_sector,
                    "universe_size": len(rows),
                    "source": "Yahoo Finance via yfinance",
                    "is_demo": False,
                }
                return self._set_cache(key, payload)
        except Exception:
            if not self.allow_demo_fallback:
                raise
        rows = [
            {
                "sector": sector,
                "ticker": ticker,
                "name": name,
                "price": float(DEMO_QUOTES.get(ticker, (100, 0, name))[0]),
                "daily_return_pct": daily,
                "weekly_return_pct": weekly,
                "source": "Northstar demo fallback",
                "is_demo": True,
                **company_brand(ticker),
            }
            for sector, ticker, name, daily, weekly in DEMO_SECTOR_LEADERS
        ]
        payload = {
            "diversified_daily": diversified_leaders(rows, "daily_return_pct"),
            "diversified_weekly": diversified_leaders(rows, "weekly_return_pct"),
            "by_sector": {row["sector"]: [row] for row in rows},
            "universe_size": len(rows),
            "source": "Northstar demo fallback",
            "is_demo": True,
        }
        return self._set_cache(key, payload)
