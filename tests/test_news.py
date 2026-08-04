from __future__ import annotations

from app.services.news import NewsService


def test_demo_news_keeps_all_articles_and_adds_brand_context(monkeypatch) -> None:
    service = NewsService(allow_demo_fallback=True)
    monkeypatch.setattr(service, "_from_yfinance", lambda _tickers: [])

    articles = service.get_news(["SPY", "NVDA"])

    assert len(articles) == 4
    assert all("publisher_logo_url" in article for article in articles)
    assert all(article["company_brands"] for article in articles)


def test_placeholder_urls_dedupe_by_article_identity(monkeypatch) -> None:
    service = NewsService(allow_demo_fallback=False)
    monkeypatch.setattr(
        service,
        "_from_yfinance",
        lambda _tickers: [
            {
                "id": "one",
                "title": "First",
                "source": "Reuters",
                "url": "#",
                "published_at": "2026-08-03T12:00:00+00:00",
                "tickers": ["AAPL"],
            },
            {
                "id": "two",
                "title": "Second",
                "source": "Reuters",
                "url": "#",
                "published_at": "2026-08-03T11:00:00+00:00",
                "tickers": ["MSFT"],
            },
        ],
    )

    articles = service.get_news(["AAPL", "MSFT"])

    assert [article["id"] for article in articles] == ["one", "two"]


def test_duplicate_story_merges_all_covered_tickers(monkeypatch) -> None:
    service = NewsService(allow_demo_fallback=False)
    shared = {
        "title": "Shared story",
        "source": "Reuters",
        "url": "https://www.reuters.com/markets/shared-story",
        "published_at": "2026-08-03T12:00:00+00:00",
    }
    monkeypatch.setattr(
        service,
        "_from_yfinance",
        lambda _tickers: [
            {**shared, "id": "apple-copy", "tickers": ["AAPL"]},
            {**shared, "id": "microsoft-copy", "tickers": ["MSFT"]},
        ],
    )

    articles = service.get_news(["AAPL", "MSFT"])

    assert len(articles) == 1
    assert articles[0]["tickers"] == ["AAPL", "MSFT"]
    assert [brand["ticker"] for brand in articles[0]["company_brands"]] == ["AAPL", "MSFT"]
