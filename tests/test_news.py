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
