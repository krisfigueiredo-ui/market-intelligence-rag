from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from app.demo_data import demo_news
from app.services.branding import enrich_article_brand


class NewsService:
    def __init__(self, finnhub_api_key: str | None = None, allow_demo_fallback: bool = True):
        self.finnhub_api_key = finnhub_api_key
        self.allow_demo_fallback = allow_demo_fallback

    @staticmethod
    def _id(url: str, title: str) -> str:
        return hashlib.sha256(f"{url}|{title}".encode()).hexdigest()[:20]

    def get_news(self, tickers: list[str], limit: int = 18) -> list[dict[str, object]]:
        clean = list(dict.fromkeys(ticker.strip().upper() for ticker in tickers if ticker.strip()))[
            :12
        ]
        articles: list[dict[str, object]] = []
        if self.finnhub_api_key:
            articles.extend(self._from_finnhub(clean))
        if not articles:
            articles.extend(self._from_yfinance(clean))
        if not articles and self.allow_demo_fallback:
            return [enrich_article_brand(article) for article in demo_news()[:limit]]
        deduped: dict[str, dict[str, object]] = {}
        for article in articles:
            url = str(article.get("url") or "").strip()
            key = url if url and url != "#" else str(article.get("id") or article.get("title"))
            raw_tickers = article.get("tickers") or []
            incoming_tickers = (
                [str(ticker).strip().upper() for ticker in raw_tickers if str(ticker).strip()]
                if isinstance(raw_tickers, (list, tuple))
                else []
            )
            if key not in deduped:
                deduped[key] = {**article, "tickers": list(dict.fromkeys(incoming_tickers))}
                continue
            existing = deduped[key]
            existing_tickers = existing.get("tickers") or []
            existing["tickers"] = list(
                dict.fromkeys([*(str(ticker) for ticker in existing_tickers), *incoming_tickers])
            )
        ranked = sorted(
            deduped.values(),
            key=lambda row: str(row.get("published_at", "")),
            reverse=True,
        )[:limit]
        return [enrich_article_brand(article) for article in ranked]

    def _from_finnhub(self, tickers: list[str]) -> list[dict[str, object]]:
        now = datetime.now(UTC)
        start = (now - timedelta(days=7)).date().isoformat()
        result: list[dict[str, object]] = []
        with httpx.Client(timeout=8) as client:
            for ticker in tickers[:8]:
                try:
                    response = client.get(
                        "https://finnhub.io/api/v1/company-news",
                        params={
                            "symbol": ticker,
                            "from": start,
                            "to": now.date().isoformat(),
                            "token": self.finnhub_api_key,
                        },
                    )
                    response.raise_for_status()
                    for item in response.json()[:6]:
                        published = datetime.fromtimestamp(int(item.get("datetime", 0)), tz=UTC)
                        title = str(item.get("headline", "Untitled"))
                        url = str(item.get("url", ""))
                        result.append(
                            {
                                "id": self._id(url, title),
                                "title": title,
                                "summary": str(item.get("summary", "")),
                                "source": str(item.get("source", "Finnhub")),
                                "url": url,
                                "published_at": published.isoformat(),
                                "tickers": [ticker],
                                "sentiment": "neutral",
                            }
                        )
                except Exception:
                    continue
        return result

    def _from_yfinance(self, tickers: list[str]) -> list[dict[str, object]]:
        import yfinance as yf

        result: list[dict[str, object]] = []
        for ticker in tickers[:8]:
            try:
                items: list[dict[str, Any]] = yf.Ticker(ticker).news or []
                for raw in items[:6]:
                    item = raw.get("content", raw)
                    provider = item.get("provider") or {}
                    click = item.get("clickThroughUrl") or item.get("canonicalUrl") or {}
                    title = str(item.get("title") or raw.get("title") or "Untitled")
                    url = str(click.get("url") or item.get("link") or raw.get("link") or "")
                    published = item.get("pubDate") or raw.get("providerPublishTime")
                    if isinstance(published, (int, float)):
                        published_at = datetime.fromtimestamp(published, tz=UTC).isoformat()
                    else:
                        published_at = str(published or datetime.now(UTC).isoformat())
                    summary = item.get("summary") or item.get("description") or ""
                    result.append(
                        {
                            "id": self._id(url, title),
                            "title": title,
                            "summary": str(summary),
                            "source": str(
                                provider.get("displayName")
                                or raw.get("publisher")
                                or "Yahoo Finance"
                            ),
                            "url": url,
                            "published_at": published_at,
                            "tickers": [ticker],
                            "sentiment": "neutral",
                        }
                    )
            except Exception:
                continue
        return result
