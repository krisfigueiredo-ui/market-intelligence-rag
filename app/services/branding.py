from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from urllib.parse import urlencode, urlparse

TICKER_DOMAINS: dict[str, str] = {
    "SPY": "ssga.com",
    "QQQ": "invesco.com",
    "DIA": "ssga.com",
    "IWM": "ishares.com",
    "AAPL": "apple.com",
    "MSFT": "microsoft.com",
    "NVDA": "nvidia.com",
    "AVGO": "broadcom.com",
    "ORCL": "oracle.com",
    "META": "meta.com",
    "GOOGL": "abc.xyz",
    "GOOG": "abc.xyz",
    "NFLX": "netflix.com",
    "TMUS": "t-mobile.com",
    "DIS": "thewaltdisneycompany.com",
    "AMZN": "amazon.com",
    "TSLA": "tesla.com",
    "HD": "homedepot.com",
    "MCD": "mcdonalds.com",
    "BKNG": "bookingholdings.com",
    "WMT": "walmart.com",
    "COST": "costco.com",
    "PG": "pg.com",
    "KO": "coca-colacompany.com",
    "PM": "pmi.com",
    "XOM": "exxonmobil.com",
    "CVX": "chevron.com",
    "COP": "conocophillips.com",
    "SLB": "slb.com",
    "EOG": "eogresources.com",
    "JPM": "jpmorganchase.com",
    "BAC": "bankofamerica.com",
    "GS": "goldmansachs.com",
    "MS": "morganstanley.com",
    "V": "visa.com",
    "LLY": "lilly.com",
    "UNH": "unitedhealthgroup.com",
    "JNJ": "jnj.com",
    "ABBV": "abbvie.com",
    "MRK": "merck.com",
    "GE": "geaerospace.com",
    "CAT": "caterpillar.com",
    "RTX": "rtx.com",
    "HON": "honeywell.com",
    "UPS": "ups.com",
    "LIN": "linde.com",
    "FCX": "fcx.com",
    "NEM": "newmont.com",
    "APD": "airproducts.com",
    "SHW": "sherwin-williams.com",
    "PLD": "prologis.com",
    "AMT": "americantower.com",
    "EQIX": "equinix.com",
    "WELL": "welltower.com",
    "SPG": "simon.com",
    "NEE": "nexteraenergy.com",
    "SO": "southerncompany.com",
    "DUK": "duke-energy.com",
    "VST": "vistracorp.com",
    "CEG": "constellationenergy.com",
    "BTC-USD": "bitcoin.org",
    "ETH-USD": "ethereum.org",
    "SOL-USD": "solana.com",
}


PUBLISHER_DOMAINS: dict[str, str] = {
    "yahoo finance": "finance.yahoo.com",
    "reuters": "reuters.com",
    "bloomberg": "bloomberg.com",
    "cnbc": "cnbc.com",
    "marketwatch": "marketwatch.com",
    "the motley fool": "fool.com",
    "motley fool": "fool.com",
    "benzinga": "benzinga.com",
    "barron's": "barrons.com",
    "barrons.com": "barrons.com",
    "business insider": "businessinsider.com",
    "seeking alpha": "seekingalpha.com",
    "associated press": "apnews.com",
    "ap news": "apnews.com",
    "financial times": "ft.com",
    "the wall street journal": "wsj.com",
    "wall street journal": "wsj.com",
    "investopedia": "investopedia.com",
    "zacks": "zacks.com",
    "fortune": "fortune.com",
    "forbes": "forbes.com",
    "morningstar": "morningstar.com",
    "investor's business daily": "investors.com",
    "the street": "thestreet.com",
    "thestreet": "thestreet.com",
    "tipranks": "tipranks.com",
    "mt newswires": "mtnewswires.com",
    "pr newswire": "prnewswire.com",
    "globenewswire": "globenewswire.com",
    "simply wall st": "simplywall.st",
}


def favicon_url(domain: str, size: int = 128) -> str:
    """Return a stable, domain-derived favicon URL without exposing provider credentials."""
    clean = domain.strip().lower().rstrip(".")
    if not clean:
        return ""
    query = urlencode({"domain": clean, "sz": max(16, min(size, 256))})
    return f"https://www.google.com/s2/favicons?{query}"


def company_brand(ticker: str) -> dict[str, str]:
    clean = ticker.strip().upper()
    domain = TICKER_DOMAINS.get(clean, "")
    return {"domain": domain, "logo_url": favicon_url(domain)}


def publisher_domain(url: str, source: str) -> str:
    normalized_source = " ".join(source.casefold().split())
    for label, domain in PUBLISHER_DOMAINS.items():
        if normalized_source == label or normalized_source.startswith(f"{label} "):
            return domain

    raw_url = url.strip()
    if raw_url and raw_url != "#":
        initial = urlparse(raw_url)
        if raw_url.startswith("//"):
            candidate = f"https:{raw_url}"
        elif initial.scheme and initial.scheme not in {"http", "https"}:
            candidate = ""
        else:
            candidate = raw_url if initial.scheme else f"https://{raw_url}"
        if candidate:
            parsed = urlparse(candidate)
            hostname = (parsed.hostname or "").lower().rstrip(".")
            if hostname.startswith("www."):
                hostname = hostname[4:]
            if parsed.scheme in {"http", "https"} and hostname:
                return hostname

    return ""


def enrich_article_brand(article: Mapping[str, Any]) -> dict[str, Any]:
    enriched = dict(article)
    source = str(enriched.get("source") or "Unknown source")
    domain = publisher_domain(str(enriched.get("url") or ""), source)
    enriched["publisher_domain"] = domain
    enriched["publisher_logo_url"] = favicon_url(domain)

    company_brands: list[dict[str, str]] = []
    seen: set[str] = set()
    tickers = enriched.get("tickers") or []
    if isinstance(tickers, (list, tuple)):
        for raw_ticker in tickers:
            ticker = str(raw_ticker).strip().upper()
            if not ticker or ticker in seen:
                continue
            company_brands.append({"ticker": ticker, **company_brand(ticker)})
            seen.add(ticker)
    enriched["company_brands"] = company_brands
    return enriched
