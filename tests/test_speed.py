"""Latency work: batch quotes, bulk history reads, parallel fundamentals, background refresh."""

import threading
import time
from datetime import UTC, datetime, timedelta

import pytest

from argus.providers.base import Bar, ProviderError
from argus.providers.yahoo import YahooProvider
from tests.conftest import FakeQuotes


# -- Yahoo batch quotes ---------------------------------------------------------------
def test_yahoo_quotes_come_from_one_batch_request(monkeypatch):
    seen = []

    def rows(symbols, fields):
        seen.append(list(symbols))
        return [{"symbol": "BRK-B", "regularMarketPrice": 480.25, "regularMarketPreviousClose": 478.0,
                 "regularMarketTime": 1791470845},
                {"symbol": "NOPE", "regularMarketPrice": None}]

    monkeypatch.setattr(YahooProvider, "_quote_rows", staticmethod(rows))
    q = YahooProvider().get_quotes(["BRK.B", "NOPE"])
    assert seen == [["BRK-B", "NOPE"]]                       # one call, Yahoo's own symbols
    assert list(q) == ["BRK.B"] and q["BRK.B"].prev_close == 478.0
    assert q["BRK.B"].as_of == datetime.fromtimestamp(1791470845, UTC)  # Yahoo's trade time, not fetch time


def test_yahoo_falls_back_to_per_symbol_when_the_batch_fails(monkeypatch):
    def broken(symbols, fields):
        raise ProviderError("crumb rejected")

    monkeypatch.setattr(YahooProvider, "_quote_rows", staticmethod(broken))
    monkeypatch.setattr(YahooProvider, "_quotes_one_by_one", lambda self, syms, native: {"X": "fallback"})
    assert YahooProvider().get_quotes(["X"]) == {"X": "fallback"}


def test_large_lookups_ask_the_batch_provider_first(make_argus):
    finnhub = FakeQuotes("finnhub", {s: (10, 9) for s in "ABCDEFG"})
    batch = FakeQuotes("yahoo", {s: (11, 9) for s in "ABCDEFG"})
    batch.batch_quotes = True
    a = make_argus([finnhub, batch])
    a.market.get_quotes(["A", "B"])
    assert (finnhub.calls, batch.calls) == ([["A", "B"]], [])        # small: Finnhub first
    # Uncached symbols only: while the market is closed a cached quote counts as the settled close.
    q, _ = a.market.get_quotes(list("CDEFG"))
    assert batch.calls == [["C", "D", "E", "F", "G"]] and len(finnhub.calls) == 1 and q["C"].source == "yahoo"


def test_yahoo_info_is_cached(monkeypatch):
    calls = []

    class T:
        def __init__(self, s):
            calls.append(s)
            self.info = {"quoteType": "EQUITY", "maxAge": 86400, "sector": "Technology"}

    monkeypatch.setattr("argus.providers.yahoo._yf", lambda: type("yf", (), {"Ticker": T}))
    y = YahooProvider()
    assert y.get_info("NVDA") == y.get_info("NVDA") and y.get_info("NVDA")["sector"] == "Technology" and calls == ["NVDA"]


# -- bulk history -----------------------------------------------------------------------
def _bars(start, days):
    return [Bar(start + timedelta(days=i), 1, 1, 1, 100 + i, 1) for i in range(days)]


class PerSymbolHistory:
    """Different history per symbol; counts downloads per symbol."""

    name = "fake"

    def __init__(self, bars_by_symbol):
        self.bars = bars_by_symbol
        self.calls: dict[str, int] = {}

    def get_history(self, symbol, start, end, interval):
        self.calls[symbol] = self.calls.get(symbol, 0) + 1
        return [b for b in self.bars.get(symbol, []) if b.ts >= start]


def test_daily_closes_many_downloads_once_then_reads_from_cache(make_argus):
    now = datetime.now(UTC).replace(hour=20, minute=0, second=0, microsecond=0)
    old, new = now - timedelta(days=60), now - timedelta(days=10)  # NEW listed 10 days ago
    hist = PerSymbolHistory({"OLD": _bars(old, 61), "NEW": _bars(new, 11)})
    a = make_argus(history=hist)
    start = (now - timedelta(days=40)).date()
    first = a.market.daily_closes_many(["OLD", "NEW"], start)
    assert min(first["OLD"]) >= start and len(first["NEW"]) == 11
    again = a.market.daily_closes_many(["OLD", "NEW"], start)
    assert again == first and hist.calls == {"OLD": 1, "NEW": 1}  # the recent listing isn't re-downloaded
    assert a.market.daily_closes("NEW", start) == first["NEW"] and hist.calls["NEW"] == 1


# -- fundamentals -------------------------------------------------------------------------
class SlowFund:
    def __init__(self, name, metrics, delay=0.2):
        self.name, self.metrics, self.delay = name, metrics, delay

    def get_metrics(self, symbol):
        time.sleep(self.delay)
        if self.metrics is None:
            raise ProviderError(f"{self.name} down")
        return self.metrics


def test_fundamentals_ask_providers_in_parallel_and_merge(make_argus):
    a = make_argus(fundamentals=[SlowFund("finnhub", {"pe_ttm": 20.0, "market_cap": 1.0}),
                                 SlowFund("yahoo", {"pe_ttm": 21.0, "market_cap": 2.0})])
    t0 = time.perf_counter()
    f = a.market.get_fundamentals("NVDA")
    assert time.perf_counter() - t0 < 0.35  # both 0.2 s calls overlapped
    assert f["metrics"]["pe_ttm"] == 20.0 and f["metrics"]["market_cap"] == 2.0  # price-currency: Yahoo first


def test_portfolio_fundamentals_serves_cache_and_refreshes_in_background(make_argus):
    from argus.services.portfolio import TxnInput

    a = make_argus(fundamentals=[SlowFund("finnhub", {"pe_ttm": 20.0}, delay=0.05)])
    a.portfolios.create_portfolio("growth")
    a.portfolios.add_transactions("growth", [TxnInput("BUY", s, datetime(2026, 9, 1, tzinfo=UTC), 1, 10) for s in ("A", "B")])
    r = a.portfolio_fundamentals("growth")
    assert r["pending"] == ["A", "B"] and r["metrics"] == {}
    for _ in range(100):
        if not a.job_running("fundamentals"):
            break
        time.sleep(0.02)
    r = a.portfolio_fundamentals("growth")
    assert r["pending"] == [] and r["metrics"]["A"]["pe_ttm"] == 20.0


def test_symbols_no_provider_knows_stop_being_pending(make_argus):
    from argus.services.portfolio import TxnInput

    a = make_argus(fundamentals=[SlowFund("finnhub", None, delay=0)])
    a.portfolios.create_portfolio("growth")
    a.portfolios.add_transactions("growth", [TxnInput("BUY", "ZZZ", datetime(2026, 9, 1, tzinfo=UTC), 1, 10)])
    assert a.portfolio_fundamentals("growth")["pending"] == ["ZZZ"]
    while a.job_running("fundamentals"):
        time.sleep(0.01)
    assert a.portfolio_fundamentals("growth")["pending"] == []  # tried and failed: no endless polling


def test_background_jobs_are_single_flight(make_argus):
    a = make_argus()
    gate = threading.Event()
    assert a.run_background("x", gate.wait) is True
    assert a.run_background("x", lambda: None) is False
    gate.set()
    while a.job_running("x"):
        time.sleep(0.01)
    assert a.run_background("x", lambda: None) is True


def test_warm_caches_runs_every_step_and_survives_failures(make_argus):
    from argus.services.portfolio import TxnInput

    a = make_argus(fundamentals=[SlowFund("finnhub", {"pe_ttm": 20.0}, delay=0)])
    a.portfolios.create_portfolio("growth")
    a.portfolios.add_transactions("growth", [TxnInput("BUY", "A", datetime(2026, 9, 1, tzinfo=UTC), 1, 10)])
    r = a.warm_caches()  # no history or Yahoo providers in this fixture: those steps fail, the rest run
    assert r["fundamentals"] == "ok" and set(r) >= {"dividends", "earnings", "fund_profiles", "history", "seconds"}
    assert a.market.cached_fundamentals(["A"])["A"]["fresh"]


def test_a_failing_provider_keeps_its_last_values(make_argus):
    finnhub = SlowFund("finnhub", {"pe_ttm": 20.0, "return_1y_pct": 27.0}, delay=0)
    a = make_argus(fundamentals=[finnhub, SlowFund("yahoo", {"pe_ttm": 21.0, "sma50": 200.0}, delay=0)])
    a.market.get_fundamentals("NVDA")
    finnhub.metrics = None  # rate limited this time
    m = a.market.get_fundamentals("NVDA", refresh=True)
    assert m["metrics"]["return_1y_pct"] == 27.0 and m["sources"]["return_1y_pct"] == "finnhub"  # kept
    assert m["metrics"]["pe_ttm"] == 21.0 and m["metrics"]["sma50"] == 200.0  # fresh from Yahoo


def test_return_bases(make_argus, monkeypatch):
    from datetime import date

    import argus.app as app_mod

    days = [date(2025, 12, 29) + timedelta(days=i) for i in range(120)]
    days = [d for d in days if d.weekday() < 5]
    bars = [Bar(datetime(d.year, d.month, d.day, 21, tzinfo=UTC), 1, 1, 1, 100 + i, 1) for i, d in enumerate(days)]
    a = make_argus(history=PerSymbolHistory({"X": bars}))
    monkeypatch.setattr(app_mod, "market_status", lambda: {"session": "closed", "last_session": "2026-04-17"})
    r = a.return_bases("x")
    closes = {d: 100 + i for i, d in enumerate(days)}
    b = r["bases"]
    assert r["anchor"] == "2026-04-17"
    assert b["1D"] == {"date": "2026-04-16", "close": closes[date(2026, 4, 16)]}       # session before the anchor
    assert b["5D"]["date"] == "2026-04-10"                                             # five sessions back
    assert b["YTD"] == {"date": "2025-12-31", "close": closes[date(2025, 12, 31)]}     # last year's final close
    assert b["1M"]["date"] == "2026-03-17" and b["3M"]["date"] == "2026-01-16"          # on or before the date
    assert b["1Y"] is None and b["5Y"] is None                                         # longer than the history
    assert b["Max"]["date"] == "2025-12-29"


def test_momentum_returns_match_the_chart_ranges(make_argus, monkeypatch):
    """B-083: the stock page's momentum figures come from Argus's own closes, measured from the same
    base closes as the chart's range returns, through the latest session (Finnhub's lagged a day)."""
    from datetime import date

    import argus.app as app_mod

    days = [date(2025, 3, 3) + timedelta(days=i) for i in range(420)]
    days = [d for d in days if d.weekday() < 5 and d not in (date(2025, 12, 31), date(2026, 4, 3))]
    days = [d for d in days if d <= date(2026, 4, 17)]
    closes = {d: 100 + i * 0.5 for i, d in enumerate(days)}
    closes[date(2026, 4, 17)] = 50.0  # a crash on the latest session must show up
    bars = [Bar(datetime(d.year, d.month, d.day, 21, tzinfo=UTC), 1, 1, 1, c, 1) for d, c in closes.items()]
    a = make_argus(history=PerSymbolHistory({"X": bars}),
                   fundamentals=[SlowFund("finnhub", {"return_1w_pct": 8.8, "return_ytd_price_pct": 17.6}, delay=0)])
    monkeypatch.setattr(app_mod, "market_status", lambda: {"session": "closed", "last_session": "2026-04-17"})

    b = a.return_bases("X")["bases"]
    assert b["5D"]["date"] == "2026-04-10"   # five sessions before the 04-17 close
    assert b["YTD"]["date"] == "2025-12-30"  # last year's final close (12-31 had no session here)
    assert b["1M"]["date"] == "2026-03-17"
    assert b["6M"]["date"] == "2025-10-17"
    assert b["1Y"]["date"] == "2025-04-17"
    assert b["3M"]["date"] == "2026-01-16"   # 01-17 is a Saturday: the close on or before

    f = a.fundamentals("X")
    m = f["metrics"]
    for key, label in app_mod.MOMENTUM_RANGES.items():
        assert m[key] == pytest.approx((50.0 / b[label]["close"] - 1) * 100), key
        assert f["sources"][key] == "argus"
    assert m["return_1w_pct"] < 0 and m["return_ytd_price_pct"] < 0  # not Finnhub's stale +8.8 / +17.6
    assert a.symbol_fundamentals(["X"])["metrics"]["X"]["return_6m_pct"] == pytest.approx(m["return_6m_pct"])

    # During the session "now" is today: the last close's day is a base, not the endpoint.
    monkeypatch.setattr(app_mod, "datetime", type("D", (datetime,), {"now": staticmethod(
        lambda tz=None: datetime(2026, 4, 20, 11, tzinfo=tz))}))
    monkeypatch.setattr(app_mod, "market_status", lambda: {"session": "regular", "last_session": "2026-04-17"})
    assert a.return_bases("X")["bases"]["1D"]["date"] == "2026-04-17"


def test_momentum_returns_null_beyond_the_history(make_argus, monkeypatch):
    from datetime import date

    import argus.app as app_mod

    days = [d for d in (date(2026, 1, 5) + timedelta(days=i) for i in range(60)) if d.weekday() < 5]
    bars = [Bar(datetime(d.year, d.month, d.day, 21, tzinfo=UTC), 1, 1, 1, 100 + i, 1) for i, d in enumerate(days)]
    a = make_argus(history=PerSymbolHistory({"X": bars}))
    monkeypatch.setattr(app_mod, "market_status", lambda: {"session": "closed", "last_session": days[-1].isoformat()})
    m = a.price_stats(["X"])["X"]
    assert m["return_ytd_price_pct"] is None  # listed this year: no prior year-end close
    assert m["return_6m_pct"] is None and m["return_1y_pct"] is None and m["cagr_3y_pct"] is None
    assert m["return_1w_pct"] == pytest.approx(((100 + len(days) - 1) / (100 + len(days) - 6) - 1) * 100)


def _late_bar_argus(make_argus, monkeypatch, stored, last, quote_price):
    from datetime import time

    import argus.app as app_mod
    from argus.market_calendar import NY
    from argus.providers.base import Quote

    at_close = datetime.combine(last, time(16, 5), NY)
    prev = stored[max(stored)]
    q = Quote("X", quote_price, prev, prev, quote_price, prev, at_close, "fake")

    class Provider:
        name = "fake"

        def get_quotes(self, symbols):
            return {"X": q} if "X" in symbols else {}

    a = make_argus([Provider()])
    monkeypatch.setattr(app_mod, "market_status", lambda *_: {"session": "closed", "last_session": last.isoformat()})
    monkeypatch.setattr(a.market, "daily_closes_many", lambda syms, start: {s: dict(stored) for s in syms if s == "X"})
    return a


def test_momentum_ends_at_the_quote_close_while_the_last_sessions_bar_is_late(make_argus, monkeypatch):
    """B-157: Yahoo's bars end a session before the last session. The bases count from the last
    session, so the end price must be that session's close (from the quote), not the prior bar's;
    otherwise 1W spans six sessions and disagrees with the stock page."""
    from datetime import date

    import argus.app as app_mod

    days = [d for d in (date(2025, 10, 1) + timedelta(days=i) for i in range(408)) if d.weekday() < 5]
    last = days[-1]
    full = {d: 100 + i * 0.1 for i, d in enumerate(days)}
    stored = {d: c for d, c in full.items() if d < last}
    a = _late_bar_argus(make_argus, monkeypatch, stored, last, 150.0)
    bases = app_mod.range_bases(sorted(full.items()), last, {**app_mod.RETURN_MONTHS, "3Y": 36})
    m = a.price_stats(["X"])["X"]
    for key, label in app_mod.MOMENTUM_RANGES.items():
        b = bases.get(label)
        want = (150.0 / b["close"] - 1) * 100 if b else None
        assert m[key] == (pytest.approx(want) if want is not None else None), key
    assert bases["5D"]["date"] == days[-6].isoformat()
    assert a.symbol_fundamentals(["X"])["metrics"]["X"]["return_1w_pct"] == pytest.approx(m["return_1w_pct"])
    assert last not in stored  # computed from, never stored


def test_momentum_uses_the_stored_bar_once_it_arrives(make_argus, monkeypatch):
    from datetime import date

    import argus.app as app_mod

    days = [d for d in (date(2025, 10, 1) + timedelta(days=i) for i in range(408)) if d.weekday() < 5]
    last = days[-1]
    full = {d: 100 + i * 0.1 for i, d in enumerate(days)}
    a = _late_bar_argus(make_argus, monkeypatch, full, last, 150.0)  # the quote disagrees: the bar wins
    bases = app_mod.range_bases(sorted(full.items()), last)
    m = a.price_stats(["X"])["X"]
    assert m["return_1w_pct"] == pytest.approx((full[last] / bases["5D"]["close"] - 1) * 100)
    assert m["return_1m_pct"] == pytest.approx((full[last] / bases["1M"]["close"] - 1) * 100)


@pytest.mark.parametrize("day", [None, "2026-11-09", "2026-11-27", "2026-11-28", "2027-01-01", "2027-01-03",
                                 "2027-06-30"])
def test_single_symbol_fundamentals_add_price_cagr_and_fcf_margin(make_argus, freeze_today, day):
    from datetime import date

    from argus.market_calendar import NY

    if day:
        freeze_today(date.fromisoformat(day))
    today = datetime.now(NY).date()
    days = [today - timedelta(days=i) for i in range(4 * 365, -1, -1)]
    bars = [Bar(datetime(d.year, d.month, d.day, 21, tzinfo=UTC), 1, 1, 1, 100 * 1.0002 ** i, 1) for i, d in enumerate(days)]
    a = make_argus(history=PerSymbolHistory({"X": bars}),
                   fundamentals=[SlowFund("finnhub", {"fcf_ttm": 20.0, "revenue_ttm": 80.0, "pe_ttm": 30.0}, delay=0)])
    m = a.fundamentals("x")["metrics"]
    assert m["fcf_margin_pct"] == pytest.approx(25) and m["pe_ttm"] == 30.0
    assert m["cagr_3y_pct"] == pytest.approx((1.0002 ** 365.25 - 1) * 100, rel=0.02)  # ~7.6% a year
    assert m["cagr_5y_pct"] is None  # only 4 years of history
    assert set(a.fundamentals("x", ["cagr_3y_pct"])["metrics"]) == {"cagr_3y_pct"}


# -- Yahoo quote batches that fail (B-309, B-298) ---------------------------------------
def _batches(monkeypatch, fails):
    """`_quote_rows` answers every symbol of a batch, unless fails(first symbol, nth call for it)."""
    calls = []

    def rows(symbols, fields):
        calls.append(symbols[0])
        if fails(symbols[0], calls.count(symbols[0])):
            raise ProviderError("yahoo quote batch: HTTP 401 from Yahoo")
        return [{"symbol": s, "regularMarketPrice": 10.0, "marketCap": 1e9} for s in symbols]

    monkeypatch.setattr(YahooProvider, "_quote_rows", staticmethod(rows))
    monkeypatch.setattr("argus.providers.yahoo.time.sleep", lambda s: None)
    return calls


SYMBOLS = [f"S{i:04}" for i in range(1000)]


def test_failed_quote_batches_are_retried_after_the_others(monkeypatch, caplog):
    first_four = {"S0000", "S0100", "S0200", "S0300"}
    calls = _batches(monkeypatch, lambda s, nth: s in first_four and nth == 1)
    quotes, failed = YahooProvider().market_caps(SYMBOLS)
    assert list(quotes) == SYMBOLS and failed == set()     # in the order asked, as with no failure
    assert calls[0] == "S0000" and calls[10:] == sorted(first_four)  # the first alone; the retries last
    assert [r.levelname for r in caplog.records if "HTTP 401" in r.message] == ["WARNING"]

    calls = _batches(monkeypatch, lambda s, nth: False)
    assert YahooProvider().market_caps(SYMBOLS) == (quotes, set()) and len(calls) == 10


def test_quote_batches_that_keep_failing_are_named(monkeypatch):
    _batches(monkeypatch, lambda s, nth: s in ("S0000", "S0500"))
    quotes, failed = YahooProvider().market_caps(SYMBOLS)
    assert failed == {*SYMBOLS[:100], *SYMBOLS[500:600]} and len(quotes) == 800

    calls = _batches(monkeypatch, lambda s, nth: True)  # Yahoo down: the retries stop early
    assert YahooProvider().market_caps(SYMBOLS) == ({}, set(SYMBOLS)) and len(calls) == 10 + 3 * 3


def test_an_http_error_from_yahoo_is_named(monkeypatch):
    class YfData:
        def get(self, url, params):
            return type("R", (), {"status_code": 401, "json": lambda self: {"finance": {"error": {}}}})()

    monkeypatch.setattr("argus.providers.yahoo._yf", lambda: type("yf", (), {"data": type("d", (), {"YfData": YfData})}))
    monkeypatch.setattr("argus.providers.yahoo.time.sleep", lambda s: None)
    with pytest.raises(ProviderError, match="yahoo quote batch: HTTP 401 from Yahoo"):
        YahooProvider._quote_rows(["AAPL"], "regularMarketPrice")


def test_macro_quote_rows_survive_a_failed_batch(monkeypatch):
    from argus.providers.macro import PARTIAL_TTL_S, MacroProvider

    down = {"S0100"}
    calls = _batches(monkeypatch, lambda s, nth: s in down)
    macro = MacroProvider(client=object())
    assert len(macro.quote_rows(SYMBOLS[:500], "f")) == 400
    assert [hit[2] for hit in macro._cache.values()] == [PARTIAL_TTL_S]  # asked again soon
    macro._cache.clear()
    down.clear()
    assert len(macro.quote_rows(SYMBOLS[:500], "f")) == 500
    n = len(calls)
    macro.quote_rows(SYMBOLS[:500], "f")
    assert len(calls) == n and [hit[2] for hit in macro._cache.values()] == [300]
    macro._cache.clear()
    _batches(monkeypatch, lambda s, nth: True)
    with pytest.raises(ProviderError, match="HTTP 401"):
        macro.quote_rows(SYMBOLS[:500], "f")
