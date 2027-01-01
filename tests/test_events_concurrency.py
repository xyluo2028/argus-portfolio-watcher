"""Requests that find the same events due at the same time (B-317)."""

import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from datetime import UTC, datetime, time, timedelta

from sqlalchemy import select

from argus.db import session_scope
from argus.market_calendar import NY
from argus.models import Event
from argus.services.events import EventsService

TODAY = datetime.now(NY).date()
SYMS = ["AAA", "BBB", "CCC"]


class Providers:
    """Finnhub, Yahoo and SEC in one. The first call for an answer waits a moment for a second one, so
    without a lock both callers fetch it, and then store it, together."""

    def __init__(self, wait: float = 0.3):
        self.wait = wait
        self.calls: Counter = Counter()
        self.second: dict[tuple, threading.Event] = {}
        self.guard = threading.Lock()

    def _call(self, *key):
        with self.guard:
            self.calls[key] += 1
            second = self.second.setdefault(key, threading.Event())
            if self.calls[key] > 1:
                second.set()
        second.wait(self.wait)

    def earnings_calendar(self, symbol, start, end):
        self._call("calendar", symbol)
        # One date passed without a result (so its 8-Ks are asked for), one is ahead.
        return [{"date": (TODAY + timedelta(days=n)).isoformat(), "hour": "amc", "epsEstimate": 1.0} for n in (-9, 50)]

    def earnings_surprises(self, symbol):
        self._call("results", symbol)
        return [{"period": (TODAY - timedelta(days=n)).isoformat(), "actual": 1.1, "estimate": 1.0} for n in (30, 120)]

    def get_calendar(self, symbol):
        return {"Ex-Dividend Date": TODAY + timedelta(days=5), "Dividend Date": TODAY + timedelta(days=20)}

    def get_earnings_dates(self, symbol, limit=24):
        self._call("reports", symbol)
        return [{"at": datetime.combine(TODAY - timedelta(days=n), time(16), NY), "eps_estimate": 1.0, "eps_actual": 1.2}
                for n in (40, 130)]

    def results_filings(self, symbol, max_age_s):
        self._call("filings", symbol)
        return [{"date": (TODAY - timedelta(days=n)).isoformat(), "hour": "amc", "filed": "x"} for n in (40, 130)]


def _together(*jobs):
    start = threading.Barrier(len(jobs), timeout=5)

    def run(job):
        start.wait()
        return job()
    with ThreadPoolExecutor(len(jobs)) as pool:
        return [f.result(timeout=30) for f in [pool.submit(copy_context().run, run, j) for j in jobs]]


def _kinds(engine):
    with session_scope(engine) as s:
        return Counter((e.symbol, e.kind) for e in s.scalars(select(Event)))


EVERY_KIND = {(sym, kind): n for sym in SYMS for kind, n in
              (("earnings", 2), ("ex_dividend", 1), ("dividend_pay", 1), ("eps_result", 2), ("eps_report", 2),
               ("results_8k", 2))}


def test_concurrent_first_requests_fetch_each_symbol_once(make_argus):
    a = make_argus()
    a.watchlists.resolve = None
    a.watchlists.add(SYMS)
    p = Providers()
    a.events = EventsService(a.engine, p, p, p)
    earnings, events, dividends, brief, _ = _together(
        lambda: a.earnings_for(SYMS), lambda: a.upcoming_events(symbols=SYMS),
        lambda: a.announced_ex_dates(SYMS, TODAY), lambda: a._brief_watchlists(None, None),
        lambda: a.earnings_for(SYMS[::-1]))
    assert events["upcoming"] and brief["watchlist_earnings"]
    assert dividends == {sym: [TODAY + timedelta(days=5)] for sym in SYMS}
    _together(*[lambda s=s: [a.events.report_history(x) for x in s] for s in (SYMS, SYMS[::-1])],
              *[lambda s=s: a.events._refresh_reports(s) for s in (SYMS, SYMS[::-1])],
              *[lambda: a.events.latest_results(SYMS)] * 2)
    assert _kinds(a.engine) == EVERY_KIND
    assert p.calls == {(what, sym): 1 for what in ("calendar", "results", "reports", "filings") for sym in SYMS}


def test_two_processes_storing_the_same_events_both_succeed(make_argus):
    """The CLI and the server each have their own service, so no lock between them."""
    a = make_argus()
    p = Providers(wait=5)
    _together(*[lambda ev=ev: (ev.refresh(SYMS), ev.latest_results(SYMS), ev._refresh_reports(SYMS))
                for ev in (EventsService(a.engine, p, p, p), EventsService(a.engine, p, p, p))])
    assert _kinds(a.engine) == EVERY_KIND


def test_fresh_events_are_read_while_another_symbol_is_fetched(make_argus):
    a = make_argus()
    fetching, done = threading.Event(), threading.Event()

    class Slow(Providers):
        def earnings_calendar(self, symbol, start, end):
            if symbol == "SLOW":
                fetching.set()
                assert done.wait(10)
            return super().earnings_calendar(symbol, start, end)
    ev = EventsService(a.engine, Slow(wait=0), None)
    ev.refresh(["AAA"])
    with ThreadPoolExecutor(2) as pool:
        slow = pool.submit(ev.refresh, ["SLOW"])
        try:
            assert fetching.wait(5)
            assert pool.submit(ev.refresh, ["AAA"]).result(timeout=5) == {"refreshed": [], "failed": {}}
        finally:
            done.set()
        assert slow.result(timeout=5)["refreshed"] == ["SLOW"]


def test_a_failed_refresh_lets_the_next_request_try(make_argus):
    from argus.providers.base import ProviderError
    a = make_argus()

    class Flaky(Providers):
        def earnings_calendar(self, symbol, start, end):
            if not self.calls["failed"]:
                self.calls["failed"] += 1
                raise ProviderError("down")
            return super().earnings_calendar(symbol, start, end)
    ev = EventsService(a.engine, Flaky(wait=0), None)
    got = _together(lambda: ev.refresh(["AAA"]), lambda: ev.refresh(["AAA"]))
    assert sorted(len(r["failed"]) for r in got) == [0, 1]
    assert sorted(len(r["refreshed"]) for r in got) == [0, 1]
