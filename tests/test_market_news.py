"""B-245: market-wide news (Finnhub's general feed) on GET /api/market-news, Markets and the brief."""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from argus.api.server import create_app
from argus.providers.base import ProviderError
from argus.services import events as events_mod
from argus.services.portfolio import TxnInput
from tests.conftest import FakeQuotes

T = int(datetime(2026, 12, 14, 18, tzinfo=UTC).timestamp())


def _row(minutes, headline, source="CNBC", summary="", url=None):
    return {"datetime": T + minutes * 60, "headline": headline, "source": source, "summary": summary,
            "url": url or f"https://x/{minutes}", "category": "top news", "related": ""}


class _General:
    def __init__(self, rows=(), fail=None):
        self.rows, self.fail, self.calls = list(rows), fail, 0

    def general_news(self):
        self.calls += 1
        if self.fail:
            raise self.fail
        return self.rows

    def company_news(self, symbol, start, end):
        return []

    def earnings_calendar(self, symbol, start, end):
        return []


def test_items_are_newest_first_one_per_headline_and_cleaned():
    rows = [
        _row(0, "US Equity Indexes Drop as Hacking, Outages Hit Big Tech", "MT Newswires", "Stocks fell..."),
        _row(30, "Shutdown deadline looms - Reuters", "Reuters", "Shutdown deadline looms  Reuters"),
        _row(10, "US equity indexes drop as hacking, outages hit Big Tech", "Bloomberg"),  # same story, newer
        _row(20, "S&amp;P 500 slips", "CNBC", "Tech  led the   decline."),
        {"datetime": T, "headline": "", "source": "CNBC"},  # no headline: skipped
    ]
    got = events_mod.market_items(rows)
    assert [n["headline"] for n in got] == ["Shutdown deadline looms", "S&P 500 slips",
                                            "US equity indexes drop as hacking, outages hit Big Tech"]
    assert [n["source"] for n in got] == ["Reuters", "CNBC", "Bloomberg"]
    assert got[0]["summary"] is None  # the headline echoed back with the source isn't a summary
    assert got[1]["summary"] == "Tech led the decline."
    assert got[0]["ts"] == datetime.fromtimestamp(T + 1800, UTC).isoformat()
    assert set(got[0]) == {"ts", "headline", "source", "url", "summary"}


def test_market_news_is_cached_briefly_and_limited(make_argus, monkeypatch):
    a = make_argus()
    fh = _General([_row(i, f"Story {i}") for i in range(30)])
    a.events.finnhub = fh
    out = a.market_news(10)
    assert out["errors"] == {} and len(out["items"]) == 10 and out["items"][0]["headline"] == "Story 29"
    a.market_news(3)
    assert fh.calls == 1  # served from the cache
    later = datetime.now(UTC) + events_mod.MARKET_NEWS_TTL + timedelta(seconds=1)
    a.events._market_news = (a.events._market_news[0] - (later - datetime.now(UTC)), a.events._market_news[1])
    a.market_news()
    assert fh.calls == 2


def test_market_news_off_or_failing_is_an_error_entry_not_a_500(make_argus):
    a = make_argus()
    a.events.finnhub = None
    out = a.market_news()
    assert out["items"] == [] and "FINNHUB_API_KEY" in out["errors"]["finnhub"]

    a.events.finnhub = fh = _General(fail=ProviderError("finnhub /news: HTTP 502"))
    out = a.market_news()
    assert out["items"] == [] and "502" in out["errors"]["finnhub"]
    fh.fail = None
    fh.rows = [_row(0, "Back again")]
    assert [n["headline"] for n in a.market_news()["items"]] == ["Back again"]  # a failure isn't cached

    a.events.finnhub = None
    a.events._market_news = None
    with TestClient(create_app(a, start_hub=False), base_url="http://localhost") as c:
        r = c.get("/api/market-news")
    assert r.status_code == 200 and r.json()["items"] == [] and r.json()["errors"]["finnhub"]


def test_brief_carries_the_top_market_headlines(make_argus):
    from argus import app as app_mod
    a = make_argus([FakeQuotes("fake", {"AAA": (11, 10), "SPY": (500, 495)})])
    a.events.finnhub = _General([_row(i, f"Macro story {i}") for i in range(8)])
    a.portfolios.create_portfolio("p")
    a.portfolios.add_transactions("p", [TxnInput("BUY", "AAA", datetime.now(UTC) - timedelta(days=30), 10, 9)])
    got = a.daily_brief("p")["market_news"]
    assert [n["headline"] for n in got] == [f"Macro story {i}" for i in range(7, 7 - app_mod.BRIEF_MARKET_NEWS, -1)]
    assert "market_news" not in a.daily_brief("p", news=False)
