import pytest

from argus.errors import ArgusError
from tests.conftest import FakeQuotes


class FakeFund:
    name = "fake"

    def get_metrics(self, symbol):
        return {"pe_ttm": 20.0, "pb": 3.0}


def test_watchlist_add_is_idempotent_and_remove_reports_missing(make_argus):
    a = make_argus([FakeQuotes("fake", {"TSLA": (250, 245), "BRK.B": (480, 478)})], fundamentals=[FakeFund()])
    assert a.watchlists.add(["tsla", "TSLA", "brk-b"])["added"] == ["TSLA", "BRK.B"]
    assert a.watchlists.add(["TSLA"], note="EV")["already_present"] == ["TSLA"]
    w = a.watchlist()
    tsla = next(i for i in w["items"] if i["symbol"] == "TSLA")
    assert tsla["note"] == "EV" and tsla["quote"]["price"] == 250 and tsla["metrics"]["pe_ttm"] == 20.0
    assert a.watchlists.remove(["TSLA", "NOPE"]) == {"watchlist": "Watchlist", "removed": ["TSLA"], "not_found": ["NOPE"]}


def test_watchlist_add_rejects_unknown_tickers(make_argus):
    a = make_argus([FakeQuotes("fake", {"ISRG": (409, 415)})])
    with pytest.raises(ArgusError) as e:
        a.watchlists.add(["ISRG", "ISGR"])
    assert e.value.code == "UNKNOWN_SYMBOL" and "ISGR" in e.value.message
    assert a.watchlists.items() == []  # nothing written when any ticker is unknown
    a.watchlists.add(["ISRG"])
    assert a.watchlists.add(["ISRG"], note="robotics")["already_present"] == ["ISRG"]


def test_default_watchlist_empty_before_first_add_and_named_missing_errors(make_argus):
    a = make_argus()
    assert a.watchlists.items() == []
    with pytest.raises(ArgusError):
        a.watchlists.items("Nope")


def test_compare_combines_quotes_and_metrics(make_argus):
    a = make_argus([FakeQuotes("fake", {"AAA": (10, 9)})], fundamentals=[FakeFund()])
    out = a.compare(["AAA", "BBB"], ["pe_ttm", "pb"])
    assert out["rows"][0] == {"symbol": "AAA", "price": 10, "change_pct": pytest.approx(11.111, abs=1e-3), "pe_ttm": 20.0, "pb": 3.0}
    assert out["rows"][1]["price"] is None and "BBB" in out["errors"]


def test_watchlist_views_share_the_portfolio_machinery(make_argus, monkeypatch):
    from datetime import UTC, date, datetime, timedelta

    import argus.app as app_mod

    from argus.providers.base import Bar
    from tests.test_speed import PerSymbolHistory

    today = date.today()
    monkeypatch.setattr(app_mod, "market_status", lambda: {"session": "closed", "last_session": today.isoformat()})
    days = [today - timedelta(days=60 - i) for i in range(61)]
    bars = [Bar(datetime(d.year, d.month, d.day, 21, tzinfo=UTC), 1, 1, 1, 100 + i, 1) for i, d in enumerate(days)]
    a = make_argus([FakeQuotes("fake", {"TSLA": (250, 245)})], history=PerSymbolHistory({"TSLA": bars}),
                   fundamentals=[FakeFund()])
    a.watchlists.add(["TSLA"])
    f = a.watchlist_fundamentals()
    m = f["metrics"]["TSLA"]
    from argus.services.dividends import add_months

    target = add_months(days[-1], -1)
    base_i = max(i for i, d in enumerate(days) if d <= target)
    assert f["symbols"] == ["TSLA"] and m["return_1m_pct"] == pytest.approx(((160) / (100 + base_i) - 1) * 100)
    d = a.watchlist_dividends()
    assert d["watchlist"] == "Watchlist" and d["holdings"][0]["symbol"] == "TSLA" and d["totals"]["annual_income"] == 0
    assert a.watchlist_earnings()["rows"] == [{"symbol": "TSLA", "last": None, "next": None}]


def _daily(start, closes):
    from datetime import UTC, datetime, timedelta

    from argus.providers.base import Bar

    out, d = [], start
    for c in closes:
        while d.weekday() >= 5:
            d += timedelta(days=1)
        out.append(Bar(datetime(d.year, d.month, d.day, 21, tzinfo=UTC), c, c, c, c, 1))
        d += timedelta(days=1)
    return out


def test_full_compare_has_every_indicator_names_and_computed_returns(make_argus):
    from datetime import date, timedelta

    from tests.test_speed import PerSymbolHistory

    start = date.today() - timedelta(days=70)
    hist = PerSymbolHistory({"AAA": _daily(start, [100 + i for i in range(50)]), "BBB": _daily(start, [50] * 50)})
    a = make_argus([FakeQuotes("fake", {"AAA": (150, 148), "BBB": (50, 50)})], history=hist, fundamentals=[FakeFund()])
    out = a.compare(["aaa", "BBB"], full=True)
    assert [r["symbol"] for r in out["rows"]] == ["AAA", "BBB"] and out["pending"] == []
    aaa = out["rows"][0]
    assert (aaa["pe_ttm"], aaa["price"]) == (20.0, 150) and aaa["return_1m_pct"] > 0  # computed from closes
    assert {"pe_ttm", "pb", "return_1m_pct"} <= set(out["fields"]) and "symbol" not in out["fields"]
    with pytest.raises(ArgusError):
        a.compare([f"S{i}" for i in range(11)], full=True)


CHART_METRICS = {"1mo": "return_1m_pct", "3mo": "return_3m_pct", "6mo": "return_6m_pct", "ytd": "return_ytd_price_pct",
                 "1y": "return_1y_pct", "3y": "cagr_3y_pct", "5y": "cagr_5y_pct"}


@pytest.mark.parametrize("today, last, bases", [
    # Sunday after Christmas: months count back from Thursday 12-24, not from today
    ("2026-12-27", "2026-12-24", {"1mo": "2026-11-24", "3mo": "2026-09-24", "1y": "2025-12-24", "ytd": "2025-12-31"}),
    # New Year's Day: year to date is still the year of the last session
    ("2027-01-01", "2026-12-31", {"1mo": "2026-11-30", "3mo": "2026-09-30", "1y": "2025-12-31", "ytd": "2025-12-31"}),
    # a normal Wednesday during the session: months count back from today
    ("2026-10-21", "2026-10-20", {"1mo": "2026-09-21", "3mo": "2026-07-21", "1y": "2025-10-21", "ytd": "2025-12-31"}),
])
def test_compare_chart_ends_at_the_tables_return(make_argus, freeze_today, today, last, bases):
    """B-286: the chart counted days back from today and the table calendar months back from the last
    session, so the same period could even differ in direction."""
    from datetime import UTC, date, datetime, timedelta

    from argus.market_calendar import sessions_between
    from argus.providers.base import Bar
    from tests.test_speed import PerSymbolHistory

    now = freeze_today(date.fromisoformat(today))
    days = sessions_between(now - timedelta(days=6 * 366), date.fromisoformat(last))
    bars = [Bar(datetime(d.year, d.month, d.day, 21, tzinfo=UTC), c, c, c, c, 1)
            for i, d in enumerate(days) for c in [100 + i * 37 % 41]]  # every day's close moves a lot
    a = make_argus(history=PerSymbolHistory({"OLD": bars, "NEW": bars[-30:]}))  # NEW: listed 30 sessions ago
    table = a.price_stats(["OLD", "NEW"])
    for period, metric in CHART_METRICS.items():
        h = a.compare_history(["OLD", "NEW"], period)
        pts = h["series"]["OLD"]
        ratio = pts[-1][1] / pts[0][1]
        years = {"3y": 3, "5y": 5}.get(period, 1)  # the table shows these two per year
        assert (ratio ** (1 / years) - 1) * 100 == pytest.approx(table["OLD"][metric]), period
        assert pts[-1][0] == last and h["start"] == pts[0][0] == bases.get(period, pts[0][0]), period
        if period != "1mo":  # listed after the base date: drawn from its first close, no figure in the table
            assert len(h["series"]["NEW"]) == 30 and table["NEW"][metric] is None


def test_compare_history_without_closes_or_with_an_unknown_period(make_argus):
    from tests.test_speed import PerSymbolHistory

    a = make_argus(history=PerSymbolHistory({}))
    assert a.compare_history(["AAA"], "1mo") == {"period": "1mo", "start": None, "series": {"AAA": []}}
    with pytest.raises(ArgusError):
        a.compare_history(["AAA"], "2w")
