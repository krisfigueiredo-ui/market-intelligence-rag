from __future__ import annotations

from app.services.market_data import MarketDataService


class BrokenYFinance:
    @staticmethod
    def download(*args, **kwargs):
        raise RuntimeError("feed unavailable")


def test_quote_fallback_is_labeled(monkeypatch) -> None:
    service = MarketDataService(ttl_seconds=30, allow_demo_fallback=True)
    monkeypatch.setattr(service, "_yf", lambda: BrokenYFinance)
    quote = service.get_quotes(["SPY"])["SPY"]
    assert quote["is_demo"] is True
    assert "demo" in quote["source"].lower()


def test_history_fallback_has_enough_chart_points(monkeypatch) -> None:
    service = MarketDataService(ttl_seconds=30, allow_demo_fallback=True)
    monkeypatch.setattr(service, "_yf", lambda: BrokenYFinance)
    points = service.get_history("SPY")
    assert len(points) >= 250
    assert points[0]["date"] < points[-1]["date"]
