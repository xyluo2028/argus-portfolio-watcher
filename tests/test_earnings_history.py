"""Earnings reports on the financials card: estimates vs actuals, beat/miss, price reaction."""

from datetime import UTC, date, datetime

import pytest

from argus.market_calendar import NY
from argus.providers.base import Quote
from argus.services.earnings import build, reaction, timing, verdict

# Mon-Fri, Jul 27-31 2026: (open, close)
BARS = {date(2026, 7, 27): (100, 100), date(2026, 7, 28): (101, 100), date(2026, 7, 29): (99, 98),
        date(2026, 7, 30): (90, 92), date(2026, 7, 31): (93, 94)}


def test_timing_from_hour_or_report_time():
    at = lambda h, m=0: datetime(2026, 7, 29, h, m, tzinfo=NY)  # noqa: E731
    assert [timing(at(16), None), timing(at(7), None), timing(at(12), None), timing(at(0), None)] == \
        ["amc", "bmo", "dmh", None]
    assert timing(at(16), "bmo") == "bmo"  # the calendar's hour wins


def test_verdict():
    assert [verdict(7.31, 6.92), verdict(6.18, 7.36), verdict(1.0, 1.003), verdict(None, 1)] == \
        ["beat", "miss", "in_line", None]


def test_reaction_depends_on_when_the_report_came():
    today = date(2026, 8, 3)
    amc = reaction(date(2026, 7, 29), "amc", BARS, today)  # next day vs that day's close
    assert (amc["base_date"], amc["date"]) == ("2026-07-29", "2026-07-30")
    assert amc["close_pct"] == pytest.approx(92 / 98 * 100 - 100) and amc["open_pct"] == pytest.approx(90 / 98 * 100 - 100)
    bmo = reaction(date(2026, 7, 29), "bmo", BARS, today)  # that day vs the prior close
    assert (bmo["base_date"], bmo["date"], bmo["close_pct"]) == ("2026-07-28", "2026-07-29", pytest.approx(-2.0))
    unknown = reaction(date(2026, 7, 29), None, BARS, today)  # prior close -> next session's close
    assert (unknown["base_date"], unknown["date"]) == ("2026-07-28", "2026-07-30")
    assert not amc["provisional"]


def test_reaction_is_provisional_until_the_session_closes():
    bars = {d: v for d, v in BARS.items() if d <= date(2026, 7, 31)}
    # Reported Friday after the close; Monday hasn't traded: the after-hours price stands in.
    q = Quote("X", 94, 93, None, None, None, datetime(2026, 7, 31, 20, tzinfo=UTC), "fake",
              ext_price=103.4, ext_session="post", ext_as_of=datetime(2026, 7, 31, 22, tzinfo=UTC))
    r = reaction(date(2026, 7, 31), "amc", bars, date(2026, 7, 31), q, "post")
    assert (r["provisional"], r["label"], r["date"]) == (True, "after hours", None)
    assert r["close_pct"] == pytest.approx(10.0)
    # A report before today's open, mid-session: today's bar is still moving.
    r = reaction(date(2026, 7, 31), "bmo", bars, date(2026, 7, 31), None, "regular")
    assert (r["provisional"], r["label"], r["date"]) == (True, "today", "2026-07-31")
    assert reaction(date(2026, 5, 1), "amc", {}, date(2026, 7, 31), q) is None  # old and no bars


def test_build_matches_reports_to_quarters_and_prefers_adjusted_eps():
    yahoo = [
        {"date": "2026-04-29", "hour": "amc", "eps_estimate": 6.66, "eps_actual": 10.44},   # GAAP, one-offs
        {"date": "2026-07-29", "hour": "amc", "eps_estimate": 7.22, "eps_actual": 6.18},
        {"date": "2026-10-28", "hour": "amc", "eps_estimate": 6.25, "eps_actual": None},    # upcoming
    ]
    # Finnhub has both quarters; Q2 also has calendar figures, which win.
    results = [{"period": "2026-06-30", "epsActual": 6.18, "epsEstimate": 7.36},
               {"period": "2026-03-31", "epsActual": 7.31, "epsEstimate": 6.92}]
    calendar = [{"date": "2026-07-30", "hour": "amc", "epsEstimate": 7.36, "epsActual": 6.18,
                 "revenueEstimate": 58.0e9, "revenueActual": 60.8e9},          # a day off Yahoo's date
                {"date": "2026-10-28", "hour": "amc", "epsEstimate": 6.61, "revenueEstimate": 64.5e9}]
    out = build(["2026-06-30", "2026-03-31", "2025-12-31"], yahoo, calendar, results, BARS, date(2026, 8, 3))
    q2, q1 = out["reports"]  # 2025-12-31 has no report on file: left out
    assert (q2["period_end"], q2["report_date"], q2["timing"]) == ("2026-06-30", "2026-07-29", "amc")
    assert (q2["eps_estimate"], q2["eps_actual"], q2["eps_basis"], q2["eps_result"]) == (7.36, 6.18, "adjusted", "miss")
    assert (q2["revenue_result"], q2["revenue_surprise_pct"]) == ("beat", pytest.approx(60.8 / 58 * 100 - 100))
    assert q2["reaction"]["close_pct"] == pytest.approx(92 / 98 * 100 - 100)
    assert (q1["eps_actual"], q1["eps_basis"], q1["eps_result"]) == (7.31, "adjusted", "beat")  # not Yahoo's 10.44
    assert q1["revenue_estimate"] is None
    assert out["next"] == {"date": "2026-10-28", "timing": "amc", "eps_estimate": 6.61, "revenue_estimate": 64.5e9}


def test_yahoo_alone_is_marked_reported():
    out = build(["2026-06-30"], [{"date": "2026-07-29", "hour": "amc", "eps_estimate": 7.22, "eps_actual": 6.18}],
                [], [], {}, date(2026, 8, 3))
    r = out["reports"][0]
    assert (r["eps_basis"], r["eps_result"], r["reaction"], out["next"]) == ("reported", "miss", None, None)


def test_coming_up_excludes_earnings_history_rows(make_argus):
    from argus.db import session_scope
    from argus.models import Event
    a = make_argus()
    today = datetime.now(NY).date()
    with session_scope(a.engine) as s:
        s.add(Event(symbol="AAA", kind="eps_report", d=today, hour="amc", data={}, source="yahoo"))
        s.add(Event(symbol="AAA", kind="earnings", d=today, hour="amc", data={}, source="finnhub"))
    ev = a.upcoming_events(symbols=["AAA"], refresh=False)
    assert [e["kind"] for e in ev["upcoming"] + ev["recent"]] == ["earnings"]


def test_finnhub_results_pair_with_the_nearest_report_even_when_mislabeled():
    # NVDA-style: quarters ended Apr 26 / Jul 26, reported May 20 / Aug 26, filed as Jun 30 / Sep 30.
    yahoo = [{"date": "2026-05-20", "hour": "amc", "eps_estimate": 1.77, "eps_actual": 1.87},
             {"date": "2026-08-26", "hour": "amc", "eps_estimate": 2.09, "eps_actual": 2.22}]
    results = [{"period": "2026-06-30", "epsActual": 1.87, "epsEstimate": 1.79},
               {"period": "2026-09-30", "epsActual": 2.22, "epsEstimate": 2.14}]
    out = build(["2026-07-26", "2026-04-26"], yahoo, [], results, {}, date(2026, 10, 1))
    assert [(r["period_end"], r["eps_estimate"], r["eps_basis"]) for r in out["reports"]] == \
        [("2026-07-26", 2.14, "adjusted"), ("2026-04-26", 1.79, "adjusted")]


def _eps_actuals(periods, reports, results, today, calendar=()):
    """{quarter end: (EPS actual, basis)} from (date, Yahoo EPS) reports and (period, quarter, year, EPS) results."""
    out = build(periods, [{"date": d, "hour": "amc", "eps_estimate": 1.0, "eps_actual": a} for d, a in reports],
                list(calendar), [{"period": p, "quarter": q, "year": y, "epsActual": a, "epsEstimate": 1.0}
                                 for p, q, y, a in results], {}, today)
    return {r["period_end"]: (r["eps_actual"], r["eps_basis"]) for r in out["reports"]}


def test_a_late_february_report_gets_its_own_quarters_result():
    # LNG: Q4 reported Feb 26, nearer to Q1's period end (Mar 31) than to its own or than Q1's report is (B-268).
    reports = [("2025-10-30", 2.65), ("2026-02-26", 2.59), ("2026-05-07", 9.17), ("2026-08-06", 3.02), ("2026-10-29", 3.62)]
    results = [("2025-12-31", 4, 2025, 10.68), ("2026-03-31", 1, 2026, -16.75), ("2026-06-30", 2, 2026, 14.65),
               ("2026-09-30", 3, 2026, 5.65)]
    periods = ["2026-09-30", "2026-06-30", "2026-03-31", "2025-12-31", "2025-09-30"]
    want = {"2026-09-30": (5.65, "adjusted"), "2026-06-30": (14.65, "adjusted"), "2026-03-31": (-16.75, "adjusted"),
            "2025-12-31": (10.68, "adjusted"), "2025-09-30": (2.65, "reported")}
    assert _eps_actuals(periods, reports, results, date(2026, 12, 23)) == want
    # The same while the newest 10-Qs aren't filed, or a filed quarter is missing.
    assert _eps_actuals(periods[2:], reports, results, date(2026, 12, 23)) == want
    assert _eps_actuals([p for p in periods if p != "2025-12-31"], reports, results, date(2026, 12, 23)) == want
    # Q1's result before Q1's report is known: not the February report's.
    assert _eps_actuals(periods[3:], reports[:2], results[1:2], date(2026, 5, 8))["2025-12-31"] == (2.59, "reported")


@pytest.mark.parametrize("periods, reports", [
    # NVDA, INTU: fiscal quarters end one month into the calendar quarter Finnhub files them under.
    (["2026-10-25", "2026-07-26", "2026-04-26", "2026-01-25"], ["2026-11-17", "2026-08-26", "2026-05-20", "2026-02-25"]),
    (["2026-10-31", "2026-07-31", "2026-04-30", "2026-01-31"], ["2026-11-19", "2026-08-25", "2026-05-20", "2026-02-26"]),
    # A 52/53-week year whose quarters end just past the calendar ones.
    (["2026-10-03", "2026-07-04", "2026-04-04", "2026-01-03"], ["2026-10-29", "2026-07-30", "2026-04-30", "2026-02-26"]),
])
def test_results_follow_the_fiscal_quarter_not_the_calendar_one(periods, reports):
    # Finnhub files Jan 25 and Jan 31 under Mar 31, but Jan 3 under Dec 31.
    ends = ["2026-12-31", "2026-09-30", "2026-06-30", "2026-03-31"] if periods[-1] > "2026-01-10" else \
        ["2026-09-30", "2026-06-30", "2026-03-31", "2025-12-31"]
    results = [(p, None, None, eps) for p, eps in zip(ends, (4.0, 3.0, 2.0, 1.0), strict=True)]
    want = dict(zip(periods, [(x, "adjusted") for x in (4.0, 3.0, 2.0, 1.0)], strict=True))
    for known in (periods, periods[2:]):  # all filed, or the last two not yet
        assert _eps_actuals(known, [(d, 9.0) for d in reports], results, date(2026, 12, 23)) == want


def test_a_result_goes_to_the_report_that_happened_not_a_passed_date():
    late = {"date": "2026-12-17", "epsEstimate": 1.2986, "quarter": 2, "year": 2027}
    results = [("2026-12-31", 2, 2027, 1.31)]
    assert _eps_actuals(["2026-11-30"], [("2026-12-22", 1.3)], results, date(2026, 12, 23), [late]) == \
        {"2026-11-30": (1.31, "adjusted")}


# -- B-269: Finnhub's actual is the GAAP figure beside an estimate on another basis -----------------
@pytest.mark.parametrize("finnhub, yahoo, gaap, reit, want", [
    # (estimate, actual) pairs; want: actual, estimate, basis, result.
    pytest.param((4.3058, 5.65), (4.73, 3.62), 5.65, False, (3.62, 4.73, "adjusted", "miss"), id="LNG Q3: GAAP gains"),
    pytest.param((4.231, -16.75), (4.69, 9.17), -16.65, False, (9.17, 4.69, "adjusted", "beat"), id="LNG Q1: GAAP loss"),
    pytest.param((0.6984, 0.72), (0.69, 0.83), 0.71, False, (0.83, 0.69, "adjusted", "beat"), id="HPQ: basic GAAP"),
    pytest.param((2.0263, 2.1), (1.98, 2.1), 2.1, False, (2.1, 2.0263, "adjusted", "beat"), id="AAPL: adjusted is GAAP"),
    pytest.param((2.8039, 3.04), (3.05, 2.96), 3.04, False, (3.04, 2.8039, "reported", "beat"), id="Yahoo differs slightly"),
    pytest.param((6.8723, 7.4), (5.42, 3.83), 3.83, False, (7.4, 6.8723, "adjusted", "beat"), id="META: Yahoo's is GAAP"),
    pytest.param((0.2242, 0.212), (0.24, 0.84), None, False, (0.212, 0.2242, "adjusted", "miss"), id="CVNA: no SEC figure"),
    pytest.param((4.3058, 5.65), None, 5.65, False, (5.65, 4.3058, "reported", "beat"), id="no Yahoo row"),
    pytest.param((4.3058, 5.65), (None, 3.62), 5.65, False, (5.65, 4.3058, "reported", "beat"), id="no Yahoo estimate"),
    pytest.param((1.7195, 1.54), (1.62, 1.94), 1.54, True, (1.54, 1.7195, "reported", "miss"), id="SPG: REIT"),
])
@pytest.mark.parametrize("source", ["calendar", "history"])
def test_eps_actual_is_on_the_estimates_basis(finnhub, yahoo, gaap, reit, want, source):
    eps = {"epsEstimate": finnhub[0], "epsActual": finnhub[1]}
    reports = [{"date": "2026-10-29", "hour": "bmo", "eps_estimate": yahoo[0], "eps_actual": yahoo[1]}] if yahoo else []
    calendar = [{"date": "2026-10-29", "confirmed": True} | (eps if source == "calendar" else {})]
    results = [{"period": "2026-09-30", **eps}] if source == "history" else []
    r = build(["2026-09-30"], reports, calendar, results, {}, date(2026, 12, 23),
              gaap={"2026-09-30": gaap} if gaap is not None else {}, gaap_estimates=reit)["reports"][0]
    assert (r["eps_actual"], r["eps_estimate"], r["eps_basis"], r["eps_result"]) == want
    assert r["eps_surprise_pct"] == pytest.approx((want[0] / want[1] - 1) * 100)
    assert r.get("eps_replaced") == (None if want[0] == finnhub[1] else
                                     {"source": "finnhub", "estimate": finnhub[0], "actual": finnhub[1]})


@pytest.mark.parametrize("unit, in_calendar, want", [
    ("USD/shares", False, (3.62, 4.73)), ("USD/shares", True, (3.62, 4.73)), ("TWD/shares", False, (5.65, 4.3058))])
def test_every_view_has_the_eps_on_the_estimates_basis(monkeypatch, make_argus, freeze_today, unit, in_calendar, want):
    freeze_today(date(2026, 10, 30))
    a = make_argus()
    # Finnhub's calendar reaches back a few weeks; an older report's EPS is only in its history.
    a.events.finnhub = _Calendar([{"date": "2026-10-29", "hour": "bmo", "epsEstimate": 4.3058, "epsActual": 5.65}] if in_calendar else [])
    a.events.finnhub.earnings_surprises = lambda sym: [
        {"period": "2026-09-30", "quarter": 3, "year": 2026, "actual": 5.65, "estimate": 4.3058, "surprisePercent": 31.2}]
    asked = []

    class Yahoo:
        def get_calendar(self, sym):
            return {}

        def get_earnings_dates(self, sym, limit=24):
            asked.append(sym)
            return [{"at": datetime(2026, 10, 29, 8, tzinfo=NY), "eps_estimate": 4.73, "eps_actual": 3.62, "surprise_pct": -23.4}]

    a.events.yahoo = Yahoo()
    monkeypatch.setattr(a.market, "get_financials", lambda *_a, **_k: {
        "units": {"eps_diluted": unit}, "periods": [{"period_end": "2026-09-30", "eps_diluted": 5.65}]})
    monkeypatch.setattr(a.market, "get_history", lambda *_a, **_k: [])
    monkeypatch.setattr(a.market, "get_quotes", lambda *_a, **_k: ({}, {}))
    a.watchlists.add(["LNG"], name="candidates")
    surprise = pytest.approx((want[0] / want[1] - 1) * 100, abs=0.05)  # Finnhub rounds its own
    # The lists before the stock page is opened, and after.
    for _ in range(2):
        rows = [a.watchlist_earnings("candidates")["rows"][0]["last"]]
        if in_calendar:
            rows += a.upcoming_events(symbols=["LNG"])["recent"]
            rows += a._brief_watchlists(set(), None)["watchlist_earnings"]["recent"]
            assert len(rows) == 3
        assert {(r["epsActual"], r["epsEstimate"]) for r in rows} == {want}
        assert all(r["epsSurprisePct"] == surprise for r in rows)
        r = a.earnings_history("LNG")["reports"][0]
        assert (r["eps_actual"], r["eps_estimate"]) == want and r["eps_surprise_pct"] == surprise
    assert asked == ["LNG"]  # Yahoo once a day


def test_a_failed_yahoo_fetch_leaves_the_lists_as_they_are_and_is_not_repeated_at_once(make_argus):
    from argus.providers.base import ProviderError
    asked = []

    class Down:
        def get_earnings_dates(self, sym, limit=24):
            asked.append(sym)
            raise ProviderError("down")
    a = make_argus()
    a.events.yahoo = Down()
    row = {"symbol": "LNG", "date": None, "period": "2026-09-30", "epsActual": 5.65, "epsEstimate": 4.3058, "source": "finnhub"}
    assert a._on_estimate_basis([dict(row)]) == a._on_estimate_basis([dict(row)]) == [row]
    assert asked == ["LNG"]
    assert a.events.report_history("LNG") == [] and asked == ["LNG", "LNG"]  # the stock page asks again


class _Calendar:
    """Finnhub's earnings calendar, answering whatever `rows` holds at the time."""

    def __init__(self, rows):
        self.rows = rows

    def earnings_calendar(self, symbol, start, end):
        return list(self.rows)


def _earnings_rows(ev, sym="AAA"):
    return [(r["date"], r.get("epsEstimate"), r.get("epsActual"))
            for r in ev.between([sym], date(2000, 1, 1), date(2027, 12, 31), ["earnings"])]


def test_events_refresh_keeps_past_reports_and_drops_moved_dates(make_argus):
    from argus.services.events import EventsService
    a = make_argus()
    today = date(2026, 11, 2)
    q2 = {"date": "2026-08-05", "hour": "amc", "epsEstimate": 0.0612, "epsActual": 0.11, "quarter": 2, "year": 2026}
    q3 = {"date": "2026-11-09", "hour": "", "epsEstimate": 0.09, "quarter": 3, "year": 2026}
    fh = _Calendar([q2, q3])
    ev = EventsService(a.engine, fh, None)
    ev.refresh(["AAA"], force=True, today=today)
    assert _earnings_rows(ev) == [("2026-08-05", 0.0612, 0.11), ("2026-11-09", 0.09, None)]

    # (a) the calendar's next answer leaves the past report out: it stays.
    fh.rows = [q3]
    ev.refresh(["AAA"], force=True, today=today)
    assert _earnings_rows(ev) == [("2026-08-05", 0.0612, 0.11), ("2026-11-09", 0.09, None)]

    # (b) a newer actual updates the stored report; an answer missing the estimate doesn't erase it.
    fh.rows = [q2 | {"epsActual": 0.12, "epsEstimate": None}, q3]
    ev.refresh(["AAA"], force=True, today=today)
    assert _earnings_rows(ev)[0] == ("2026-08-05", 0.0612, 0.12)

    # (c) the upcoming report moves: no stale duplicate is left behind.
    fh.rows = [q3 | {"date": "2026-11-12"}]
    ev.refresh(["AAA"], force=True, today=today)
    assert _earnings_rows(ev) == [("2026-08-05", 0.0612, 0.12), ("2026-11-12", 0.09, None)]
    assert ev.next_earnings(["AAA"], today) == {"AAA": date(2026, 11, 12)}

    # Yahoo's report dates and Finnhub's EPS history share the table; the calendar refresh leaves them be.
    from argus.db import session_scope
    from argus.models import Event
    with session_scope(a.engine) as s:
        s.add(Event(symbol="AAA", kind="eps_report", d=date(2026, 8, 5), hour="amc", source="yahoo",
                    data={"eps_estimate": 0.08, "eps_actual": 0.1}))
        s.add(Event(symbol="AAA", kind="eps_result", d=date(2026, 9, 30), source="finnhub",
                    data={"epsActual": 0.11, "epsEstimate": 0.0612}))
    fh.rows = [q3 | {"date": "2026-11-12"}]
    ev.refresh(["AAA"], force=True, today=today)
    assert [r["kind"] for r in ev.between(["AAA"], date(2026, 8, 1), date(2026, 10, 1))] == \
        ["earnings", "eps_report", "eps_result"]

    # A past date without an actual was only a placeholder; the same report re-dated replaces the old row.
    fh.rows = [q2 | {"date": "2026-08-04", "epsActual": 0.12}, q3 | {"date": "2026-11-12"}]
    ev.refresh(["AAA"], force=True, today=today)
    assert _earnings_rows(ev) == [("2026-08-04", 0.0612, 0.12), ("2026-11-12", 0.09, None)]


def test_yahoo_report_dates_keep_past_reports_it_leaves_out(make_argus):
    from argus.db import session_scope
    from argus.models import RefreshLog
    from argus.services.events import EventsService

    class Yahoo:
        def __init__(self):
            self.rows = [{"at": datetime(2026, 8, 5, 16, tzinfo=NY), "eps_estimate": 0.08, "eps_actual": 0.1},
                         {"at": datetime(2026, 3, 24, 16, tzinfo=NY), "eps_estimate": 0.03, "eps_actual": 0.02},
                         {"at": datetime(2027, 3, 1, 16, tzinfo=NY), "eps_estimate": 0.2, "eps_actual": None}]

        def get_earnings_dates(self, symbol, limit=24):
            return list(self.rows)

    a = make_argus()
    y = Yahoo()
    ev = EventsService(a.engine, None, y)
    assert [r["date"] for r in ev.report_history("AAA")] == ["2026-03-24", "2026-08-05", "2027-03-01"]
    y.rows = [y.rows[1], {"at": datetime(2027, 3, 3, 16, tzinfo=NY), "eps_estimate": 0.2, "eps_actual": None}]
    with session_scope(a.engine) as s:
        s.delete(s.get(RefreshLog, "epsdates:AAA"))
    assert [(r["date"], r["eps_actual"]) for r in ev.report_history("AAA")] == \
        [("2026-03-24", 0.02), ("2026-08-05", 0.1), ("2027-03-03", None)]


def test_a_report_out_before_its_10q_is_listed():
    # ABBV-style: Q3 reported Oct 30, SEC's newest quarter is still Jun 30. XOM-style holes in the
    # filed quarters are filled when a report covers them.
    calendar = [{"date": "2026-10-30", "hour": "bmo", "epsEstimate": 3.823, "epsActual": 3.82},
                {"date": "2027-02-02", "hour": "amc", "epsEstimate": 3.96}]
    yahoo = [{"date": "2026-01-30", "hour": "bmo", "eps_estimate": 1.69, "eps_actual": 1.71},
             {"date": "2026-05-01", "hour": "bmo", "eps_estimate": 1.01, "eps_actual": 2.09},
             {"date": "2026-07-31", "hour": "bmo", "eps_estimate": 3.61, "eps_actual": 3.65}]
    out = build(["2026-06-30", "2025-12-31"], yahoo, calendar, [], {}, date(2026, 11, 2))
    assert [(r["period_end"], r["report_date"], r["eps_actual"]) for r in out["reports"]] == [
        ("2026-09-30", "2026-10-30", 3.82), ("2026-06-30", "2026-07-31", 3.65),
        ("2026-03-31", "2026-05-01", 2.09), ("2025-12-31", "2026-01-30", 1.71)]
    assert out["next"]["date"] == "2027-02-02"
    # Before the report is out, no quarter is made up.
    out = build(["2026-06-30"], yahoo, calendar[1:], [], {}, date(2026, 11, 2))
    assert [r["period_end"] for r in out["reports"]] == ["2026-06-30"]


# -- B-254: a report date that passed with no result is not a report ------------------------------
def test_next_is_a_passed_date_without_a_result_flagged_awaiting():
    yahoo = [{"date": "2026-09-23", "hour": "bmo", "eps_estimate": 1.3, "eps_actual": 1.34}]
    late = {"date": "2026-12-17", "epsEstimate": 1.2992}
    # Passed without an actual: still `next`, flagged.
    out = build(["2026-08-31"], yahoo, [late], [], {}, date(2026, 12, 18))
    assert out["next"] == {"date": "2026-12-17", "timing": None, "eps_estimate": 1.2992, "revenue_estimate": None,
                           "status": "awaiting"}
    assert [r["report_date"] for r in out["reports"]] == ["2026-09-23"]
    # Its actual arrives: a normal report, and nothing is next.
    out = build(["2026-08-31"], yahoo, [late | {"epsActual": 1.31}], [], {}, date(2026, 12, 18))
    assert out["next"] is None
    assert [(r["report_date"], r["eps_actual"]) for r in out["reports"]] == [("2026-12-17", 1.31), ("2026-09-23", 1.34)]
    # A future date: plain `next`.
    out = build(["2026-08-31"], yahoo, [late | {"date": "2026-12-21"}], [], {}, date(2026, 12, 18))
    assert out["next"]["date"] == "2026-12-21" and "status" not in out["next"]
    # An old date before the last result is not next.
    out = build(["2026-08-31"], yahoo, [late | {"date": "2026-09-10"}], [], {}, date(2026, 12, 18))
    assert out["next"] is None


def test_events_keep_a_passed_report_without_a_result_upcoming(make_argus, freeze_today):
    from argus.db import session_scope
    from argus.models import Event, RefreshLog
    from argus.services.events import REFRESH_KEY
    freeze_today(date(2026, 12, 16))  # Wednesday noon; Monday's reports are past
    a = make_argus()
    mon, fri = date(2026, 12, 14), date(2026, 12, 18)
    with session_scope(a.engine) as s:
        s.add(Event(symbol="LATE", kind="earnings", d=mon, data={"epsEstimate": 1.3}, source="finnhub"))
        s.add(Event(symbol="DONE", kind="earnings", d=mon, data={"epsEstimate": 1.0, "epsActual": 1.1}, source="finnhub"))
        s.add(Event(symbol="YHOO", kind="earnings", d=mon, data={"epsEstimate": 2.0}, source="finnhub"))
        s.add(Event(symbol="YHOO", kind="eps_report", d=date(2026, 12, 15), hour="bmo", source="yahoo",
                    data={"eps_estimate": 1.9, "eps_actual": 2.1, "surprise_pct": 10.5}))
        s.add(Event(symbol="SOON", kind="earnings", d=fri, data={"epsEstimate": 0.5}, source="finnhub"))
        for sym in ("LATE", "DONE", "SOON"):  # fresh: earnings_for doesn't refetch (no providers here)
            s.add(RefreshLog(key=f"{REFRESH_KEY}:{sym}", at=datetime.now(UTC)))
    ev = a.upcoming_events(symbols=["LATE", "DONE", "YHOO", "SOON"], refresh=False)
    up = {e["symbol"]: e for e in ev["upcoming"]}
    assert set(up) == {"LATE", "SOON"}
    assert up["LATE"]["status"] == "awaiting" and up["LATE"]["note"]
    assert "status" not in up["SOON"]
    recent = {e["symbol"]: e for e in ev["recent"]}
    assert set(recent) == {"DONE", "YHOO"}
    assert (recent["YHOO"]["epsActual"], recent["YHOO"]["epsEstimate"]) == (2.1, 1.9)  # Yahoo's figures, one basis

    rows = {r["symbol"]: r for r in a.earnings_for(["LATE", "DONE", "SOON"])["rows"]}
    assert (rows["LATE"]["next"]["date"], rows["LATE"]["next"]["status"]) == ("2026-12-14", "awaiting")
    assert rows["DONE"]["last"]["epsActual"] == 1.1 and rows["DONE"]["next"] is None
    assert rows["SOON"]["next"]["date"] == "2026-12-18" and "status" not in rows["SOON"]["next"]

    # The actual arrives: a normal recent report.
    with session_scope(a.engine) as s:
        s.merge(Event(symbol="LATE", kind="earnings", d=mon, data={"epsEstimate": 1.3, "epsActual": 1.4}, source="finnhub"))
    ev = a.upcoming_events(symbols=["LATE"], refresh=False)
    assert ev["upcoming"] == [] and ev["recent"][0]["epsActual"] == 1.4 and "status" not in ev["recent"][0]


def test_a_symbol_awaiting_a_result_is_refreshed_sooner(make_argus):
    from datetime import timedelta
    from argus.db import session_scope
    from argus.models import Event, RefreshLog
    from argus.services.events import REFRESH_KEY, EventsService
    a = make_argus()
    today = datetime.now(UTC).date()
    three_hours_ago = datetime.now(UTC) - timedelta(hours=3)
    with session_scope(a.engine) as s:
        s.add(Event(symbol="LATE", kind="earnings", d=today - timedelta(days=1), data={"epsEstimate": 1.0}, source="finnhub"))
        s.add(Event(symbol="DONE", kind="earnings", d=today - timedelta(days=1), data={"epsActual": 1.0}, source="finnhub"))
        for sym in ("LATE", "DONE"):
            s.add(RefreshLog(key=f"{REFRESH_KEY}:{sym}", at=three_hours_ago))
    assert EventsService(a.engine)._stale(["LATE", "DONE"], False, today) == ["LATE"]


# -- B-259: a date alone is not a report; an 8-K with item 2.02 dates it ---------------------------
def _subs(*rows):
    cols = ("form", "filingDate", "acceptanceDateTime", "reportDate", "items")
    return {"filings": {"recent": {c: [r[i] for r in rows] for i, c in enumerate(cols)}}}


def test_results_filings_are_dated_when_the_results_came_out():
    from argus.providers.sec_edgar import results_from_submissions
    got = results_from_submissions(_subs(
        ("8-K", "2026-12-22", "2026-12-22T13:35:41.000Z", "2026-12-22", "2.02,9.01"),   # PAYX: before the open
        ("8-K", "2026-10-21", "2026-10-21T20:03:00.000Z", "2026-10-19", "2.02,9.01"),   # META: event date is no guide
        ("8-K", "2026-10-08", "2026-10-07T21:57:00.000Z", "2026-10-08", "2.02,9.01"),   # PEP: sent the evening before
        ("8-K", "2026-02-03", "2026-02-03T11:05:00.000Z", "2026-02-02", "2.02,9.01"),   # NXPI: filed the morning after
        ("8-K", "2025-05-03", "2025-05-02T22:32:00.000Z", "2025-05-02", "2.02"),        # sent that evening: time unknown
        ("8-K", "2025-04-01", "2025-04-01T17:00:00.000Z", "2025-04-01", "2.02"),        # during the session
        ("8-K/A", "2026-12-23", "2026-12-23T13:35:41.000Z", "2026-12-22", "2.02"),      # an amendment
        ("8-K", "2026-11-01", "2026-11-01T13:35:41.000Z", "2026-11-01", "5.02,9.01")))
    assert [(r["date"], r["hour"]) for r in got] == [
        ("2026-12-22", "bmo"), ("2026-10-21", "amc"), ("2026-10-08", "bmo"), ("2026-02-02", "amc"),
        ("2025-05-02", None), ("2025-04-01", "dmh")]


def test_confirm_dates_takes_the_nearest_release_in_the_window():
    from argus.services.earnings import confirm_dates
    today = date(2026, 12, 31)

    def moved(day, *filed, hour=None, today=today, **data):
        row = {"date": day, "hour": hour, **data}
        out = confirm_dates([row], [{"date": f, "hour": h, "source": "sec_8k"} for f, h in filed], today)
        return [(r["date"], r["hour"], bool(r.get("confirmed"))) for r in out]

    assert moved("2026-12-17", ("2026-12-22", "bmo")) == [("2026-12-22", "bmo", True)]
    assert moved("2026-12-17", ("2026-12-15", "amc")) == [("2026-12-15", "amc", True)]  # out before the date
    # Preliminary results two weeks ahead, or another filing long after, aren't the report.
    assert moved("2026-12-17", ("2026-12-11", "bmo")) == [("2026-12-17", None, False)]
    assert moved("2026-12-10", ("2026-12-25", "bmo")) == [("2026-12-10", None, False)]
    assert moved("2026-12-17", ("2026-12-14", "bmo"), ("2026-12-18", "bmo"), ("2026-12-29", "bmo")) == \
        [("2026-12-18", "bmo", True)]
    # An actual keeps its date, a future date waits, and today's only counts a filing of today.
    assert moved("2026-12-17", ("2026-12-22", "bmo"), epsActual=1.3) == [("2026-12-17", None, False)]
    assert moved("2026-12-24", ("2026-12-22", "bmo"), today=date(2026, 12, 23)) == [("2026-12-24", None, False)]
    assert moved("2026-12-23", ("2026-12-22", "bmo"), today=date(2026, 12, 23)) == [("2026-12-23", None, False)]
    assert moved("2026-12-23", ("2026-12-23", "bmo"), today=date(2026, 12, 23)) == [("2026-12-23", "bmo", True)]
    # Filed before the open settles the time; filed after the close, a before-open release stays one.
    assert moved("2026-12-17", ("2026-12-17", "bmo"), hour="amc") == [("2026-12-17", "bmo", True)]
    assert moved("2026-12-17", ("2026-12-17", "amc"), hour="bmo") == [("2026-12-17", "bmo", True)]
    # Two provider dates for one release leave one row.
    rows = [{"date": "2026-12-17", "hour": None}, {"date": "2026-12-21", "hour": None}]
    out = confirm_dates(rows, [{"date": "2026-12-22", "hour": "bmo", "source": "sec_8k"}], today)
    assert [r["date"] for r in out] == ["2026-12-22"]


PAYX_BARS = {date(2026, 12, 16): (107, 107.13), date(2026, 12, 17): (107, 108), date(2026, 12, 18): (108.5, 109.81),
             date(2026, 12, 21): (109, 107.46), date(2026, 12, 22): (108, 109.50)}


def test_a_passed_date_alone_gets_no_report_and_no_reaction():
    yahoo = [{"date": "2026-09-23", "hour": "bmo", "eps_estimate": 1.3, "eps_actual": 1.34}]
    late = {"date": "2026-12-17", "epsEstimate": 1.2986, "quarter": 2, "year": 2027}
    periods, today = ["2026-11-30", "2026-08-31"], date(2026, 12, 23)
    out = build(periods, yahoo, [late], [], PAYX_BARS, today)
    assert [r["report_date"] for r in out["reports"]] == ["2026-09-23"]
    assert (out["next"]["date"], out["next"]["status"]) == ("2026-12-17", "awaiting")
    # Finnhub's result for the quarter before isn't this one's.
    prior = {"period": "2026-09-30", "epsActual": 1.34, "epsEstimate": 1.3465, "quarter": 1, "year": 2027}
    assert build(periods, [], [late], [prior], PAYX_BARS, today)["reports"] == []
    # Yahoo's report with its EPS a few days after the calendar's date is the report.
    done = {"date": "2026-12-22", "hour": "bmo", "eps_estimate": 1.28, "eps_actual": 1.3}
    r = build(periods, yahoo + [done], [late], [], PAYX_BARS, today)["reports"][0]
    assert (r["report_date"], r["eps_actual"]) == ("2026-12-22", 1.3)
    # An 8-K dates it before any figure is in.
    filed = late | {"date": "2026-12-22", "hour": "bmo", "confirmed": True}
    r = build(periods, yahoo, [filed], [], PAYX_BARS, today)["reports"][0]
    assert (r["report_date"], r["timing"], r["eps_actual"]) == ("2026-12-22", "bmo", None)
    assert (r["reaction"]["base_date"], r["reaction"]["close_pct"]) == ("2026-12-21", pytest.approx(1.898, abs=0.01))


class _Filings:
    def __init__(self, *days, fail=False):
        self.rows = [{"date": d, "hour": h, "filed": d} for d, h in days]
        self.fail, self.asked = fail, []

    def results_filings(self, symbol, max_age_s=0):
        from argus.providers.base import ProviderError
        self.asked.append(symbol)
        if self.fail:
            raise ProviderError("sec down")
        return self.rows


def _payx_calendar(monkeypatch, make_argus, freeze_today, sec):
    freeze_today(date(2026, 12, 23))
    a = make_argus()
    a.events.sec = sec
    a.events.finnhub = _Calendar([{"date": "2026-12-17", "epsEstimate": 1.2986, "quarter": 2, "year": 2027},
                                  {"date": "2027-03-23", "epsEstimate": 1.9, "quarter": 3, "year": 2027}])
    a.events.finnhub.earnings_surprises = lambda sym: []
    monkeypatch.setattr(a.market, "get_financials", lambda *_a, **_k: {
        "periods": [{"period_end": "2026-11-30"}, {"period_end": "2026-08-31"}]})
    monkeypatch.setattr(a.market, "get_history", lambda *_a, **_k: [
        type("B", (), {"ts": datetime(d.year, d.month, d.day, 12, tzinfo=NY), "o": o, "c": c})
        for d, (o, c) in PAYX_BARS.items()])
    monkeypatch.setattr(a.market, "get_quotes", lambda *_a, **_k: ({}, {}))
    a.watchlists.add(["PAYX"], name="candidates")
    return a


def test_every_view_dates_the_report_by_its_8k(monkeypatch, make_argus, freeze_today):
    sec = _Filings(("2026-12-22", "bmo"), ("2026-09-23", "bmo"))
    a = _payx_calendar(monkeypatch, make_argus, freeze_today, sec)
    h = a.earnings_history("PAYX")
    assert [(r["period_end"], r["report_date"]) for r in h["reports"]] == [("2026-11-30", "2026-12-22")]
    assert h["reports"][0]["reaction"]["close_pct"] == pytest.approx(1.898, abs=0.01)
    row = a.watchlist_earnings("candidates")["rows"][0]
    assert (row["last"]["date"], row["last"]["hour"], row["last"]["provider_date"]) == ("2026-12-22", "bmo", "2026-12-17")
    assert row["next"]["date"] == h["next"]["date"] == "2027-03-23" and "status" not in row["next"]
    # Three days back from today misses the calendar's date but not the report's.
    ev = a.upcoming_events(symbols=["PAYX"], days_back=3)
    assert ev["upcoming"] == [] and [(e["date"], e["confirmed"]) for e in ev["recent"]] == [("2026-12-22", True)]
    assert [e["date"] for e in a._brief_watchlists(set(), None)["watchlist_earnings"]["recent"]] == ["2026-12-22"]
    assert sec.asked == ["PAYX"]  # once: reads use what's stored


@pytest.mark.parametrize("sec", [_Filings(("2026-09-23", "bmo")), _Filings(fail=True)], ids=["none", "sec down"])
def test_a_passed_date_without_an_8k_is_awaiting_in_every_view(monkeypatch, make_argus, freeze_today, sec):
    a = _payx_calendar(monkeypatch, make_argus, freeze_today, sec)
    h = a.earnings_history("PAYX")
    row = a.watchlist_earnings("candidates")["rows"][0]
    ev = a.upcoming_events(symbols=["PAYX"])
    assert h["reports"] == [] and ev["recent"] == []
    for nxt in (h["next"], row["next"], ev["upcoming"][0]):
        assert (nxt["date"], nxt["status"]) == ("2026-12-17", "awaiting")
    assert sec.asked == ["PAYX"]  # a failure isn't retried on every read either


def test_every_view_takes_next_from_the_calendar(monkeypatch, make_argus, freeze_today):
    from argus.db import session_scope
    from argus.models import Event
    a = _payx_calendar(monkeypatch, make_argus, freeze_today, None)
    a.events.finnhub.rows = [{"date": "2027-02-09", "hour": "amc", "epsEstimate": 2.79}]
    with session_scope(a.engine) as s:  # TMUS: Yahoo's date is 12 days earlier
        s.add(Event(symbol="PAYX", kind="eps_report", d=date(2027, 1, 28), hour="amc", data={}, source="yahoo"))
    assert a.earnings_history("PAYX")["next"]["date"] == "2027-02-09"
    assert a.watchlist_earnings("candidates")["rows"][0]["next"]["date"] == "2027-02-09"
