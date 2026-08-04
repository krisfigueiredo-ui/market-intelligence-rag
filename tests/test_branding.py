from __future__ import annotations

from app.services.branding import (
    TICKER_DOMAINS,
    company_brand,
    enrich_article_brand,
    favicon_url,
    publisher_domain,
)
from app.services.market_data import SECTOR_UNIVERSE


def test_company_brand_uses_curated_official_domain() -> None:
    brand = company_brand("aapl")

    assert brand["domain"] == "apple.com"
    assert "domain=apple.com" in brand["logo_url"]
    assert "sz=128" in brand["logo_url"]
    assert company_brand("GOOGL")["domain"] == "abc.xyz"


def test_unknown_company_brand_keeps_fallback_fields_empty() -> None:
    assert company_brand("UNKNOWN") == {"domain": "", "logo_url": ""}
    assert favicon_url("") == ""


def test_publisher_domain_uses_known_source_then_article_url() -> None:
    assert publisher_domain("https://www.reuters.com/markets/story", "Wire") == "reuters.com"
    assert publisher_domain("#", "Yahoo Finance") == "finance.yahoo.com"
    assert publisher_domain("https://finance.yahoo.com/news/story", "Reuters") == "reuters.com"
    assert publisher_domain("https://example.com/story", "Not Reuters") == "example.com"
    assert publisher_domain("javascript:alert(1)", "Unknown") == ""
    assert publisher_domain("ftp://example.com/story", "Unknown") == ""


def test_all_screened_securities_have_curated_brand_domains() -> None:
    screened = {
        ticker for members in SECTOR_UNIVERSE.values() for ticker, _name in members
    }
    required = screened | {"SPY", "QQQ", "DIA", "IWM", "BTC-USD", "ETH-USD", "SOL-USD"}

    assert required <= TICKER_DOMAINS.keys()


def test_article_branding_preserves_data_and_deduplicates_tickers() -> None:
    article = enrich_article_brand(
        {
            "title": "Chip demand remains in focus",
            "source": "Reuters",
            "url": "https://www.reuters.com/technology/example",
            "tickers": ["NVDA", "NVDA", "MSFT"],
        }
    )

    assert article["title"] == "Chip demand remains in focus"
    assert article["publisher_domain"] == "reuters.com"
    assert [brand["ticker"] for brand in article["company_brands"]] == ["NVDA", "MSFT"]
    assert all(brand["logo_url"] for brand in article["company_brands"])
