import time
from datetime import UTC, date, datetime, timedelta

import httpx
import pytest

from argus.providers.base import ProviderError, short_reason
from argus.providers.macro import MacroProvider
from argus.services import market_context as mc


def _series(start, n, step):
    return {start + timedelta(days=i): 100.0 + step * i for i in range(n)}


def test_period_returns():
    c = _series(date(2025, 10, 1), 400, 0.1)
    last_d = max(c)
    r = mc.period_returns(c)
    assert r["1D"] == pytest.approx((c[last_d] / c[last_d - timedelta(days=1)] - 1) * 100)
    assert r["YTD"] == pytest.approx((c[last_d] / c[date(2025, 12, 31)] - 1) * 100)
    assert mc.period_returns({date(2026, 1, 2): 1.0})["1M"] is None


def test_build_breadth_and_calendar_filter():
    up, down = _series(date(2025, 6, 1), 400, 0.1), _series(date(2025, 6, 1), 400, -0.1)
    closes = {s: (up if s in ("XLK", "SPY") else down) for s in mc.ALL_SYMBOLS}
    events = [
        {"date": "2026-10-15", "time_et": "08:30", "event": "CPI", "consensus": None, "previous": "0.4%", "actual": None},
        {"date": "2026-10-15", "time_et": "08:30", "event": "CPI", "consensus": None, "previous": "0.4%", "actual": None},  # dup
        {"date": "2026-10-15", "time_et": "08:30", "event": "CPI Index, s.a", "consensus": None, "previous": "334", "actual": None},
        {"date": "2026-10-14", "time_et": "06:00", "event": "NFIB Small Business Optimism", "consensus": None, "previous": None, "actual": None},
        {"date": "2026-10-14", "time_et": "13:00", "event": "FOMC Member Barkin Speaks", "consensus": None, "previous": None, "actual": None},
        {"date": "2026-10-20", "time_et": "10:00", "event": "Fed Chair Powell Speaks", "consensus": None, "previous": None, "actual": None},
    ]
    fomc = [{"date": "2026-09-16", "days": "15-16", "month": "September", "projections": True},
            {"date": "2026-10-28", "days": "27-28", "month": "October", "projections": False}]
    out = mc.build(closes, None, fomc, events, date(2026, 10, 9))
    b = out["breadth"]
    assert b["sectors_above_50d"] == 1 and b["sectors_above_200d"] == 1 and b["sectors"] == 11
    assert b["equal_vs_cap"]["1M"] < 0  # RSP fell while SPY rose
    assert [e["event"] for e in out["calendar"]["events"]] == ["CPI", "Fed Chair Powell Speaks"]
    assert [f["date"] for f in out["calendar"]["fomc"]] == ["2026-10-28"]


def test_calendar_keeps_fomc_minutes_under_either_name():
    def ev(name, day):
        return {"date": day, "time_et": "14:00", "event": name, "consensus": None, "previous": None, "actual": None}
    events = [ev("FOMC Meeting Minutes", "2026-11-18"), ev("FOMC Minutes", "2026-11-19"),
              ev("FOMC Member Williams Speaks", "2026-11-18")]
    cal = mc.build({}, None, None, events, date(2026, 11, 13))["calendar"]
    assert [e["event"] for e in cal["events"]] == ["FOMC Meeting Minutes", "FOMC Minutes"]


def test_calendar_keeps_pce_price_index_eci_and_labels_gdp_report_prices():
    def ev(name, prev, day="2026-10-29"):
        return {"date": day, "time_et": "08:30", "event": name, "consensus": None, "previous": prev, "actual": None}
    events = [ev("Core PCE Price Index", "0.3%"), ev("Core PCE Price Index", "3.0%"), ev("PCE price index", "0.3%"),
              ev("PCE Price index", "3.4%"), ev("GDP Price Index", "6.1%"), ev("Employment Cost Index", "0.9%", "2026-10-30"),
              ev("Core PCE Prices", "3.30%"), ev("PCE Prices", "5.0%"), ev("GDP", "2.2%"),
              ev("CPI Index, s.a", "336.30"), ev("CPI Index, n.s.a.", "336.94"), ev("CPI, n.s.a", "0.59%"),
              ev("Cleveland CPI", "0.2%"), ev("House Price Index", "433.1"), ev("NAHB Housing Market Index", "29")]
    cal = mc.build({}, None, None, events, date(2026, 10, 29))["calendar"]
    shown = [e["event"] for e in cal["all_events"]]
    assert shown == ["Core PCE Price Index", "Core PCE Price Index", "PCE price index", "PCE Price index",
                     "GDP Price Index (QoQ ann.)", "Employment Cost Index", "Core PCE Prices (QoQ ann.)",
                     "PCE Prices (QoQ ann.)", "GDP"]
    assert cal["all_count"] == len(events)
    curated = [e["event"] for e in cal["events"]]
    assert curated.count("Core PCE Price Index") == 2 and "Employment Cost Index" in curated
    assert "PCE price index" in curated and "Core PCE Prices (QoQ ann.)" in curated
    assert events[6]["event"] == "Core PCE Prices"  # input rows aren't mutated


FED_HTML = """
<h4>2026 FOMC Meetings</h4>
<div class="fomc-meeting__month"><strong>January</strong></div><div class="fomc-meeting__date">27-28</div>
<div class="fomc-meeting__month"><strong>March</strong></div><div class="fomc-meeting__date">17-18*</div>
<div class="fomc-meeting__month"><strong>Apr/May</strong></div><div class="fomc-meeting__date">30-1</div>
<div class="fomc-meeting__month"><strong>Dec/Jan</strong></div><div class="fomc-meeting__date">31-1</div>
<h4>2025 FOMC Meetings</h4>
<div class="fomc-meeting__month"><strong>June</strong></div><div class="fomc-meeting__date">17-18</div>
"""


def test_fomc_parsing(monkeypatch):
    class Resp:
        text = FED_HTML

    p = MacroProvider(client=type("C", (), {"get": lambda self, url, **kw: Resp()})())
    monkeypatch.setattr("argus.providers.macro.date", type("D", (date,), {"today": classmethod(lambda cls: date(2026, 1, 5))}))
    m = p.fomc_meetings()
    assert [(x["date"], x["projections"]) for x in m] == [("2026-01-28", False), ("2026-03-18", True), ("2026-05-01", False),
                                                          ("2027-01-01", False)]


# Treasury's yearly archive file as served in Dec 2026 (B-219): quoted headers, a "1.5 Month" column, blanks
# where a tenor wasn't quoted yet.
TREASURY_CSV_2026 = """Date,"1 Mo","1.5 Month","2 Mo","3 Mo","4 Mo","6 Mo","1 Yr","2 Yr","3 Yr","5 Yr","7 Yr","10 Yr","20 Yr","30 Yr"
12/01/2026,4.30,4.32,4.30,4.32,4.41,4.52,4.69,4.84,4.85,4.89,4.96,5.06,5.46,5.41
10/30/2026,4.28,,4.31,4.32,4.40,4.50,4.64,4.74,4.74,4.76,4.83,4.93,5.35,5.31
"""
TREASURY_CSV_2025 = """Date,"1 Mo","1.5 Month","2 Mo","3 Mo","4 Mo","6 Mo","1 Yr","2 Yr","3 Yr","5 Yr","7 Yr","10 Yr","20 Yr","30 Yr"
12/01/2025,4.20,,4.15,4.10,4.05,3.90,3.70,3.55,3.50,3.60,3.80,4.05,4.65,4.70
"""
TREASURY_MONTH = """Date,"1 Mo","1.5 Month","2 Mo","3 Mo","4 Mo","6 Mo","1 Yr","2 Yr","3 Yr","5 Yr","7 Yr","10 Yr","20 Yr","30 Yr"
12/02/2026,4.31,4.33,4.31,4.33,4.42,4.53,4.70,4.85,4.86,4.90,4.97,5.07,5.47,5.42
"""


def _treasury_client(files: dict[str, str], asked: list | None = None):
    """Answers each URL ending in a key of `files`; anything else is Treasury's 404 page."""
    def handler(request):
        if asked is not None:
            asked.append(str(request.url))
        for tail, body in files.items():
            if str(request.url).endswith(tail):
                return httpx.Response(200, text=body, headers={"content-type": "text/csv"})
        return httpx.Response(404, text="<!doctype html><title>404 Page not found</title>")
    return httpx.Client(transport=httpx.MockTransport(handler))


def _today(monkeypatch, d):
    monkeypatch.setattr("argus.providers.macro.date", type("D", (date,), {"today": classmethod(lambda cls: d)}))


def test_treasury_curve_reads_yearly_archives_and_current_month(monkeypatch):
    _today(monkeypatch, date(2026, 12, 2))
    asked = []
    p = MacroProvider(client=_treasury_client({"par-yield-curve-rates-2025.csv": TREASURY_CSV_2025,
                                               "par-yield-curve-rates-2026.csv": TREASURY_CSV_2026,
                                               "current-month.csv": TREASURY_MONTH}, asked))
    curve = p.treasury_curve()
    assert all(u.startswith("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/") for u in asked)
    assert sorted(curve) == [date(2025, 12, 1), date(2026, 10, 30), date(2026, 12, 1), date(2026, 12, 2)]
    assert curve[date(2026, 12, 1)]["10 Yr"] == 5.06 and curve[date(2026, 12, 1)]["2 Mo"] == 4.30
    assert "1.5 Month" not in curve[date(2026, 12, 1)]  # not one of the tenors the card plots
    assert curve[date(2026, 12, 2)]["30 Yr"] == 5.42  # the current-month file is newer than the yearly one


def test_treasury_curve_keeps_the_years_that_loaded(monkeypatch):
    """Last year's file 404s (or January's new year has none yet): this year's still makes today's curve (B-219)."""
    _today(monkeypatch, date(2026, 12, 2))
    p = MacroProvider(client=_treasury_client({"par-yield-curve-rates-2026.csv": TREASURY_CSV_2026}))
    curve = p.treasury_curve()
    assert max(curve) == date(2026, 12, 1)
    out = mc.build({}, curve, None, None, date(2026, 12, 2))
    assert out["yield_curve"]["as_of"] == "2026-12-01"
    assert [ln["label"] for ln in out["yield_curve"]["lines"]] == ["today", "1 month ago"]
    assert round(out["yield_curve"]["spread_10y_2y"], 2) == 0.22
    assert p._cache["treasury"][2] == 30 * 60  # partial: asked again sooner than the usual 6 h


def test_treasury_curve_error_names_each_file_when_none_answers(monkeypatch):
    _today(monkeypatch, date(2026, 12, 2))
    p = MacroProvider(client=_treasury_client({"current-month.csv": "<html>not csv</html>"}))
    with pytest.raises(ProviderError) as e:
        p.treasury_curve()
    msg = str(e.value)
    assert msg.startswith("treasury: yield curve files didn't answer")
    assert "2025: 404 Not Found" in msg and "2026: 404 Not Found" in msg and "current month: not a yield curve CSV" in msg
    assert "http" not in msg  # no raw URLs in what the Markets card shows


# Raw rows as Nasdaq served them in October (EDT): `?date=D` holds the day before D, clock at a fixed UTC-4
# for every row (November's an hour late), except when an answer flips to its own day and the next repeats it.
US = "United States"
NASDAQ_ROWS = {
    "2026-10-20": [{"gmt": "11:30", "country": US, "eventName": "3-Month Bill Auction"}],  # the day before yesterday: dropped
    "2026-10-21": [{"gmt": "08:30", "country": US, "eventName": "Housing Starts", "actual": "1.221M"},
                   {"gmt": "02:00", "country": "United Kingdom", "eventName": "Claimant Count Change"}],
    "2026-10-26": [{"gmt": "06:00", "country": US, "eventName": "OPEC Meeting"}],  # Monday's query: Sunday's lone row
    "2026-10-27": [{"gmt": "10:00", "country": US, "eventName": "CB Consumer Confidence"}],  # its own day...
    "2026-10-28": [{"gmt": "10:00", "country": US, "eventName": "CB Consumer Confidence", "actual": "95"}],  # ...repeated
    "2026-10-29": [{"gmt": "14:00", "country": US, "eventName": "Fed Interest Rate Decision", "actual": "&nbsp;"}],
    "2026-10-31": [{"gmt": "10:00", "country": US, "eventName": "Michigan Consumer Sentiment"},
                   {"gmt": "All Day", "country": US, "eventName": "Some Holiday"}],
    "2026-11-03": [{"gmt": "11:00", "country": US, "eventName": "ISM Manufacturing PMI"}],
    "2026-11-09": [{"gmt": "11:00", "country": US, "eventName": "Wholesale Inventories"}],  # Monday answering its own day
    "2026-11-10": [{"gmt": "11:00", "country": US, "eventName": "Wholesale Inventories"}],  # and the copy
    "2026-11-07": [{"gmt": "09:30", "country": US, "eventName": "Nonfarm Payrolls"},
                   {"gmt": "11:00", "country": US, "eventName": "Michigan Consumer Sentiment"}],
}


def test_economic_events_shift_nasdaq_dates_and_dst(monkeypatch):
    asked = []

    class Resp:
        def __init__(self, d):
            self.d = d

        def raise_for_status(self):
            pass

        def json(self):
            return {"data": {"rows": NASDAQ_ROWS.get(self.d, [])}}

    def get(self, url, params=None, **kw):
        asked.append(params["date"])
        return Resp(params["date"])

    p = MacroProvider(client=type("C", (), {"get": get})())
    # 22:15 ET on 10-20 is already 10-21 in UTC: the calendar still starts on New York's 10-20 (B-034)
    now = [datetime(2026, 10, 21, 2, 15, tzinfo=UTC)]
    monkeypatch.setattr("argus.providers.macro.datetime",
                        type("DT", (datetime,), {"now": classmethod(lambda cls, tz=None: now[0].astimezone(tz))}))
    ev = p.economic_events(20)
    assert min(asked) == "2026-10-20" and max(asked) == "2026-11-11"
    got = {(e["event"], e["date"]): e["time_et"] for e in ev}
    assert got == {
        ("3-Month Bill Auction", "2026-10-19"): "11:30",         # yesterday's releases stay on the calendar
        ("Housing Starts", "2026-10-20"): "08:30",               # before DST ends: same clock, day before
        ("OPEC Meeting", "2026-10-25"): "06:00",                 # a Sunday meeting stays on Sunday
        ("CB Consumer Confidence", "2026-10-27"): "10:00",       # once
        ("Fed Interest Rate Decision", "2026-10-28"): "14:00",   # the FOMC end date, not Thursday
        ("Michigan Consumer Sentiment", "2026-10-30"): "10:00",
        ("Some Holiday", "2026-10-30"): "All Day",
        ("ISM Manufacturing PMI", "2026-11-02"): "10:00",        # after DST ends: an hour earlier than listed
        ("Nonfarm Payrolls", "2026-11-06"): "08:30",
        ("Michigan Consumer Sentiment", "2026-11-06"): "10:00",
        ("Wholesale Inventories", "2026-11-09"): "10:00",         # once, on the Monday
    }
    assert all(date.fromisoformat(e["date"]).weekday() < 5 for e in ev if e["event"] != "OPEC Meeting")  # releases on weekdays
    assert next(e for e in ev if e["event"] == "Housing Starts")["actual"] == "1.221M"

    # cached for the New York day; at New York midnight the window moves on
    asked.clear()
    now[0] = datetime(2026, 10, 21, 3, 59, tzinfo=UTC)
    assert p.economic_events(20) == ev and not asked
    now[0] = datetime(2026, 10, 21, 4, 0, tzinfo=UTC)
    rolled = p.economic_events(20)
    assert min(asked) == "2026-10-21" and min(e["date"] for e in rolled) >= "2026-10-20"


def _nasdaq_client(answers, asked=None):
    """A fake Nasdaq: `answers` maps a queried date to its raw rows, and can be changed between fetches."""
    class Resp:
        def __init__(self, rows):
            self.rows = rows

        def raise_for_status(self):
            pass

        def json(self):
            return {"data": {"rows": self.rows}}

    def get(self, url, params=None, **kw):
        if asked is not None:
            asked.append(params["date"])
        return Resp(answers.get(params["date"], []))
    return type("C", (), {"get": get})()


def _at(monkeypatch, now):
    monkeypatch.setattr("argus.providers.macro.datetime",
                        type("DT", (datetime,), {"now": classmethod(lambda cls, tz=None: now[0].astimezone(tz))}))
    monkeypatch.setattr("argus.providers.macro.time.monotonic", lambda: now[0].timestamp())


def test_economic_events_keep_todays_releases_when_nasdaq_flips(monkeypatch, tmp_path):
    # 10-29, 22:15 ET. First fetch: `date=10-30` answers with 10-29's rows, actuals in, PCE still blank.
    pce = {"gmt": "08:30", "country": US, "eventName": "Core PCE Price Index MoM", "consensus": "0.2%"}
    pce_yoy = pce | {"actual": "3.1%", "consensus": "3.1%"}  # Nasdaq names MoM and YoY alike
    gdp = {"gmt": "08:30", "country": US, "eventName": "GDP Growth Rate QoQ", "actual": "3.4%", "consensus": "3.2%"}
    answers = {"2026-10-29": [{"gmt": "08:30", "country": US, "eventName": "Initial Jobless Claims", "actual": "229K"}],
               "2026-10-30": [pce, pce_yoy, gdp],
               "2026-10-31": [{"gmt": "10:00", "country": US, "eventName": "Michigan Consumer Sentiment"}]}
    now = [datetime(2026, 10, 30, 2, 15, tzinfo=UTC)]
    _at(monkeypatch, now)
    p = MacroProvider(client=_nasdaq_client(answers), cache_dir=tmp_path)
    first = {(e["date"], e["event"]): e["actual"] for e in p.economic_events(5)}
    assert first[("2026-10-29", "GDP Growth Rate QoQ")] == "3.4%"
    assert first[("2026-10-28", "Initial Jobless Claims")] == "229K"  # yesterday, from today's query

    # Minutes later the mapping flips: `date=10-30` and `10-31` both answer with 10-30's rows, so 10-29's
    # come from no query.
    answers.update({"2026-10-29": [], "2026-10-30": [{"gmt": "10:00", "country": US, "eventName": "Michigan Consumer Sentiment"}]})
    now[0] = datetime(2026, 10, 30, 2, 21, tzinfo=UTC)
    p._cache.clear()  # past the 6 h cache: the flipped fetch is the one under test
    ev = p.economic_events(5)
    today = {e["event"]: e for e in ev if e["date"] == "2026-10-29"}
    assert set(today) == {"Core PCE Price Index MoM", "GDP Growth Rate QoQ"}
    assert today["GDP Growth Rate QoQ"]["actual"] == "3.4%"
    assert any(e["date"] == "2026-10-28" and e["event"] == "Initial Jobless Claims" for e in ev)
    assert [e["date"] for e in ev] == sorted(e["date"] for e in ev)

    # That answer is retried soon; now only PCE comes back, with its actual and without a consensus.
    answers["2026-10-30"] = [pce | {"actual": "0.2%", "consensus": None}]
    now[0] += timedelta(minutes=11)
    rows = [e for e in p.economic_events(5) if e["date"] == "2026-10-29"]
    assert [e["consensus"] for e in rows if e["event"] == pce["eventName"]] == ["0.2%", "3.1%"]
    assert {e["event"] for e in rows} == {"Core PCE Price Index MoM", "GDP Growth Rate QoQ"}  # nothing deleted
    mom = rows[0]  # the first of the two PCE rows, as Nasdaq lists them
    assert mom["actual"] == "0.2%"  # a later actual fills the blank...
    assert mom["consensus"] == "0.2%"  # ...and a later blank erases nothing

    # Kept across a restart.
    answers.clear()
    fresh = MacroProvider(client=_nasdaq_client(answers), cache_dir=tmp_path)
    assert {e["event"] for e in fresh.economic_events(5) if e["date"] == "2026-10-29"} == set(today)


# Raw rows as Nasdaq served them after DST ended (fetched 11-02 02:25 UTC): still the day before D, the
# clock now at a fixed UTC-5 for every row, so November's rows read as New York time.
NASDAQ_ROWS_EST = {
    "2026-11-01": [{"gmt": "19:00", "country": US, "eventName": "Atlanta Fed GDPNow", "actual": "3.3%"}],
    "2026-11-02": [{"gmt": "05:00", "country": US, "eventName": "OPEC Meeting", "actual": "&nbsp;"}],  # Sunday's lone row
    "2026-11-03": [{"gmt": "10:00", "country": US, "eventName": "ISM Manufacturing PMI"},
                   {"gmt": "10:00", "country": US, "eventName": "Construction Spending"}],
    "2026-11-04": [{"gmt": "10:00", "country": US, "eventName": "JOLTS Job Openings"}],
    "2026-11-05": [{"gmt": "10:00", "country": US, "eventName": "ISM Non-Manufacturing PMI"}],
    "2026-11-06": [{"gmt": "08:30", "country": US, "eventName": "Initial Jobless Claims"},
                   {"gmt": "16:30", "country": US, "eventName": "Fed's Balance Sheet"}],
    "2026-11-07": [{"gmt": "08:30", "country": US, "eventName": "Nonfarm Payrolls"},
                   {"gmt": "10:00", "country": US, "eventName": "Michigan Consumer Sentiment"}],
    "2026-11-10": [{"gmt": "10:00", "country": US, "eventName": "Wholesale Inventories"}],
}


def test_economic_events_after_dst_ends(monkeypatch):
    now = [datetime(2026, 11, 2, 15, 0, tzinfo=UTC)]  # Monday 10:00 EST
    _at(monkeypatch, now)
    p = MacroProvider(client=_nasdaq_client(NASDAQ_ROWS_EST))
    got = {(e["event"], e["date"]): e["time_et"] for e in p.economic_events(10)}
    assert got == {
        ("Atlanta Fed GDPNow", "2026-10-31"): "20:00",        # the window starts on Friday's session (B-126)
        ("OPEC Meeting", "2026-11-01"): "05:00",              # yesterday, Sunday: doesn't push Monday's rows to Tuesday
        ("ISM Manufacturing PMI", "2026-11-02"): "10:00",
        ("Construction Spending", "2026-11-02"): "10:00",
        ("JOLTS Job Openings", "2026-11-03"): "10:00",
        ("ISM Non-Manufacturing PMI", "2026-11-04"): "10:00",
        ("Initial Jobless Claims", "2026-11-05"): "08:30",    # Thursday
        ("Fed's Balance Sheet", "2026-11-05"): "16:30",
        ("Nonfarm Payrolls", "2026-11-06"): "08:30",          # Friday, not Saturday
        ("Michigan Consumer Sentiment", "2026-11-06"): "10:00",
        ("Wholesale Inventories", "2026-11-09"): "10:00",
    }


def test_nasdaq_clock_offset_is_read_from_the_rows(monkeypatch):
    # The clock is one offset for every row, whatever the row's date: tonight's answer for `date=10-30`
    # lists Thursday's PCE at 07:30, which is 08:30 EDT.
    est, edt = timedelta(hours=-5), timedelta(hours=-4)
    assert MacroProvider.nasdaq_slot(date(2026, 10, 29), "07:30", est) == (date(2026, 10, 29), "08:30")
    assert MacroProvider.nasdaq_slot(date(2026, 11, 6), "08:30", est) == (date(2026, 11, 6), "08:30")
    assert MacroProvider.nasdaq_slot(date(2026, 11, 6), "09:30", edt) == (date(2026, 11, 6), "08:30")
    assert MacroProvider.nasdaq_slot(date(2026, 11, 6), "All Day", est) == (date(2026, 11, 6), "All Day")
    pce = [{"gmt": "07:30", "eventName": "Initial Jobless Claims"}, {"gmt": "07:30", "eventName": "Core PCE Price Index"}]
    nfp = [{"gmt": "08:30", "eventName": "Nonfarm Payrolls"}, {"gmt": "10:00", "eventName": "Michigan Consumer Sentiment"}]
    assert MacroProvider.nasdaq_offset([(date(2026, 10, 29), pce), (date(2026, 11, 6), nfp)]) == est

    # Whatever offset the feed uses, the anchor releases tell: an EDT clock fetched after DST ended...
    now = [datetime(2026, 11, 2, 15, 0, tzinfo=UTC)]
    _at(monkeypatch, now)
    shifted = {d: [x | {"gmt": f"{int(x['gmt'][:2]) + 1:02d}{x['gmt'][2:]}"} for x in rows]
               for d, rows in NASDAQ_ROWS_EST.items()}
    ev = MacroProvider(client=_nasdaq_client(shifted)).economic_events(10)
    assert {(e["event"], e["date"], e["time_et"]) for e in ev} >= {
        ("Nonfarm Payrolls", "2026-11-06", "08:30"), ("ISM Manufacturing PMI", "2026-11-02", "10:00")}
    # ...and without any anchor, New York's offset at the time of the fetch.
    assert MacroProvider.nasdaq_offset([(date(2026, 11, 2), [{"gmt": "05:00", "eventName": "OPEC Meeting"}])]) == est


def test_econ_store_from_the_old_dating_is_dropped(monkeypatch, tmp_path):
    # Rows kept before the fix were dated and timed the old way (ISM on Tuesday 09:00): they'd sit next to
    # the right ones as duplicates, so a store without the current version starts over.
    import json
    old = {"2026-11-03|09:00|ISM Manufacturing PMI|1": {"date": "2026-11-03", "time_et": "09:00",
                                                        "event": "ISM Manufacturing PMI", "actual": "49.1"}}
    (tmp_path / "econ_releases.json").write_text(json.dumps(old))
    now = [datetime(2026, 11, 3, 15, 0, tzinfo=UTC)]
    _at(monkeypatch, now)
    p = MacroProvider(client=_nasdaq_client(NASDAQ_ROWS_EST), cache_dir=tmp_path)
    ism = [(e["date"], e["time_et"]) for e in p.economic_events(5) if e["event"] == "ISM Manufacturing PMI"]
    assert ism == [("2026-11-02", "10:00")]
    saved = json.loads((tmp_path / "econ_releases.json").read_text())
    assert saved["version"] == 2 and all(e["date"] != "2026-11-03" or e["time_et"] != "09:00" for e in saved["rows"].values())
    fresh = MacroProvider(client=_nasdaq_client({}), cache_dir=tmp_path)  # the new store is read back
    assert [e["event"] for e in fresh.economic_events(5) if e["date"] == "2026-11-02"] == ["ISM Manufacturing PMI",
                                                                                         "Construction Spending"]


# Friday 10-30's releases as Nasdaq served them on Sunday evening (EST clock): in `date=10-31`'s answer.
NASDAQ_ROWS_WEEKEND = {
    "2026-10-30": [{"gmt": "07:30", "country": US, "eventName": "Initial Jobless Claims", "actual": "229K"}],  # Thursday
    "2026-10-31": [{"gmt": "07:30", "country": US, "eventName": "Employment Cost Index QoQ", "actual": "0.8%"},
                   {"gmt": "07:30", "country": US, "eventName": "Personal Income MoM", "actual": "0.4%"},
                   {"gmt": "08:45", "country": US, "eventName": "Chicago PMI", "actual": "55.3"},
                   {"gmt": "09:00", "country": US, "eventName": "Michigan Consumer Sentiment", "actual": "53.6"}],
    "2026-11-03": [{"gmt": "10:00", "country": US, "eventName": "ISM Manufacturing PMI"}],
}


def test_session_before_skips_weekends_and_holidays():
    from argus.market_calendar import session_before
    assert session_before(date(2026, 11, 3)) == date(2026, 11, 2)   # Tuesday: Monday
    for d in (date(2026, 10, 31), date(2026, 11, 1), date(2026, 11, 2)):
        assert session_before(d) == date(2026, 10, 30)               # Saturday, Sunday, Monday: Friday
    assert session_before(date(2026, 9, 8)) == date(2026, 9, 4)      # the Tuesday after Labor Day: Friday
    assert session_before(date(2099, 6, 1)) == date(2099, 5, 29)     # past the calendar: weekends only


def test_economic_events_on_a_weekend_and_monday_start_on_friday(monkeypatch, tmp_path):
    # Sunday 11-01, 20:30 EST: the calendar starts on Friday's session, with its actuals (B-126).
    asked = []
    answers = dict(NASDAQ_ROWS_WEEKEND)
    now = [datetime(2026, 11, 2, 1, 30, tzinfo=UTC)]
    _at(monkeypatch, now)
    p = MacroProvider(client=_nasdaq_client(answers, asked), cache_dir=tmp_path)
    ev = p.economic_events(5)
    assert min(asked) == "2026-10-31"  # the query holding Friday's rows
    friday = {e["event"]: (e["time_et"], e["actual"]) for e in ev if e["date"] == "2026-10-30"}
    assert friday == {"Employment Cost Index QoQ": ("08:30", "0.8%"), "Personal Income MoM": ("08:30", "0.4%"),
                      "Chicago PMI": ("09:45", "55.3"), "Michigan Consumer Sentiment": ("10:00", "53.6")}
    assert min(e["date"] for e in ev) == "2026-10-30"  # Thursday's claims are before the window

    # Monday 10:00 EST: still Friday's rows, and kept even when Nasdaq stops serving them.
    answers.pop("2026-10-31")
    now[0] = datetime(2026, 11, 2, 15, 0, tzinfo=UTC)
    ev = p.economic_events(5)
    assert {e["event"] for e in ev if e["date"] == "2026-10-30"} == set(friday)
    assert any(e["date"] == "2026-11-02" and e["event"] == "ISM Manufacturing PMI" for e in ev)

    # On Tuesday the window moves to Monday and Friday's rows leave it.
    now[0] = datetime(2026, 11, 3, 15, 0, tzinfo=UTC)
    assert min(e["date"] for e in p.economic_events(5)) >= "2026-11-02"


def test_economic_events_retry_soon_when_today_is_missing(monkeypatch):
    asked = []
    answers = {"2026-10-29": [{"gmt": "08:30", "country": US, "eventName": "Durable Goods Orders"}],
               "2026-10-31": [{"gmt": "10:00", "country": US, "eventName": "Michigan Consumer Sentiment"}]}
    now = [datetime(2026, 10, 29, 20, 0, tzinfo=UTC)]  # a Thursday; `date=10-30` came back empty
    _at(monkeypatch, now)
    p = MacroProvider(client=_nasdaq_client(answers, asked))
    assert not any(e["date"] == "2026-10-29" for e in p.economic_events(3))

    asked.clear()
    now[0] += timedelta(minutes=9)
    p.economic_events(3)
    assert not asked  # cached briefly...
    now[0] += timedelta(minutes=2)
    answers["2026-10-30"] = [{"gmt": "08:30", "country": US, "eventName": "GDP Growth Rate QoQ", "actual": "3.4%"}]
    assert any(e["date"] == "2026-10-29" for e in p.economic_events(3)) and asked  # ...not for 6 h

    asked.clear()
    now[0] += timedelta(hours=1)
    p.economic_events(3)
    assert not asked  # a full answer is held as before


def _failing_nasdaq(answers, fail, asked=None):
    """`_nasdaq_client`, with the queried dates in `fail` answering 403 (B-156)."""
    ok = _nasdaq_client(answers, asked)

    def get(self, url, params=None, **kw):
        if params["date"] in fail:
            req = httpx.Request("GET", url, params=params)
            return httpx.Response(403, request=req)
        return ok.get(url, params=params)
    return type("C", (), {"get": get})()


def test_economic_calendar_one_failed_day_costs_only_that_day(monkeypatch, tmp_path):
    # Wednesday 11-11, 21:30 EST; `date=11-11` (Tuesday's CPI) answered earlier, now it's 403.
    cpi = {"gmt": "08:30", "country": US, "eventName": "Core CPI", "actual": "0.3%"}
    ppi = {"gmt": "08:30", "country": US, "eventName": "PPI MoM"}
    answers = {"2026-11-11": [cpi], "2026-11-12": [{"gmt": "08:30", "country": US, "eventName": "Initial Jobless Claims"}],
               "2026-11-13": [{"gmt": "08:30", "country": US, "eventName": "Retail Sales"}], "2026-11-14": [ppi],
               "2026-11-17": [{"gmt": "11:30", "country": US, "eventName": "3-Month Bill Auction"}]}
    now = [datetime(2026, 11, 12, 2, 30, tzinfo=UTC)]
    _at(monkeypatch, now)
    fail: set[str] = set()
    p = MacroProvider(client=_failing_nasdaq(answers, fail), cache_dir=tmp_path)
    rows, note = p.economic_calendar(5)
    assert note is None and ("2026-11-10", "Core CPI") in {(e["date"], e["event"]) for e in rows}

    fail.add("2026-11-11")
    p._cache.clear()
    rows, note = p.economic_calendar(5)
    got = {(e["date"], e["event"]): e["actual"] for e in rows}
    assert got[("2026-11-10", "Core CPI")] == "0.3%"  # kept, and the last good answer stands in
    assert ("2026-11-13", "PPI MoM") in got and ("2026-11-11", "Initial Jobless Claims") in got  # the other days
    assert note == "Nasdaq calendar: 1 of 8 days unavailable (403)"

    # A fetch with a failed day is retried soon, not held for 6 h.
    fail.clear()
    now[0] += timedelta(minutes=11)
    assert p.economic_calendar(5)[1] is None

    # A fresh process has no earlier answer for the day, but its kept releases still show.
    fail.add("2026-11-11")
    fresh = MacroProvider(client=_failing_nasdaq(answers, fail), cache_dir=tmp_path)
    rows, note = fresh.economic_calendar(5)
    assert ("2026-11-10", "Core CPI") in {(e["date"], e["event"]) for e in rows}
    assert ("2026-11-13", "PPI MoM") in {(e["date"], e["event"]) for e in rows} and "1 of 8" in note


def test_economic_calendar_every_day_failing_serves_the_kept_releases(monkeypatch, tmp_path):
    cpi = {"gmt": "08:30", "country": US, "eventName": "Core CPI", "actual": "0.3%"}
    now = [datetime(2026, 11, 12, 2, 30, tzinfo=UTC)]
    _at(monkeypatch, now)
    MacroProvider(client=_nasdaq_client({"2026-11-11": [cpi]}), cache_dir=tmp_path).economic_calendar(5)

    every = {(date(2026, 11, 10) + timedelta(days=i)).isoformat() for i in range(1, 9)}
    p = MacroProvider(client=_failing_nasdaq({}, every), cache_dir=tmp_path)
    rows, note = p.economic_calendar(5)
    assert [(e["date"], e["event"], e["actual"]) for e in rows] == [("2026-11-10", "Core CPI", "0.3%")]
    assert note == "Nasdaq calendar: 8 of 8 days unavailable (403); showing saved releases"


def test_economic_calendar_keeps_upcoming_days_nasdaq_drops(monkeypatch, tmp_path):
    # Sunday 11-29, 20:30 EST (B-135): the week ahead as Nasdaq first served it, Wednesday's query empty.
    nfp = {"gmt": "08:30", "country": US, "eventName": "Nonfarm Payrolls", "consensus": "92K"}
    ism = {"gmt": "10:00", "country": US, "eventName": "ISM Manufacturing PMI", "consensus": "55.2"}
    answers = {"2026-11-28": [{"gmt": "08:30", "country": US, "eventName": "Goods Trade Balance", "actual": "-149.50B"}],
               "2026-12-01": [{"gmt": "09:45", "country": US, "eventName": "Chicago PMI"}],
               "2026-12-02": [ism],
               "2026-12-04": [{"gmt": "08:30", "country": US, "eventName": "Initial Jobless Claims"}],
               "2026-12-05": [nfp]}
    now = [datetime(2026, 11, 30, 1, 30, tzinfo=UTC)]
    _at(monkeypatch, now)
    rows, note = MacroProvider(client=_nasdaq_client(answers), cache_dir=tmp_path).economic_calendar(5)
    assert ("2026-12-04", "Nonfarm Payrolls") in {(e["date"], e["event"]) for e in rows}
    assert note == "Nasdaq calendar: no rows for Wed 12-02"  # never seen: named, not skipped

    # After a restart Nasdaq answers only Tuesday's query, with a new consensus, and Thursday's.
    for d in ("2026-11-28", "2026-12-01", "2026-12-05"):
        answers[d] = []
    answers["2026-12-02"] = [ism | {"consensus": "55.0"}]
    p = MacroProvider(client=_nasdaq_client(answers), cache_dir=tmp_path)
    rows, note = p.economic_calendar(5)
    got = [(e["date"], e["event"], e["consensus"]) for e in rows]
    assert got == [("2026-11-27", "Goods Trade Balance", None), ("2026-11-30", "Chicago PMI", None),
                   ("2026-12-01", "ISM Manufacturing PMI", "55.0"),  # the day's newer answer replaces it, once
                   ("2026-12-03", "Initial Jobless Claims", None), ("2026-12-04", "Nonfarm Payrolls", "92K")]  # kept
    assert note == ("Nasdaq calendar: no rows for Wed 12-02; Fri 11-27, Mon 11-30, Fri 12-04 missing from the "
                    "latest answer, showing rows saved earlier")

    # A day with a gap is fetched again within the hour, not after 6 h.
    asked = []
    p._client = _nasdaq_client(answers, asked)
    now[0] += timedelta(minutes=59)
    p.economic_calendar(5)
    assert not asked
    now[0] += timedelta(minutes=2)
    p.economic_calendar(5)
    assert asked


def test_market_context_reports_a_partial_calendar_plainly(make_argus, monkeypatch):
    a = make_argus()
    monkeypatch.setattr(a.screener, "largest", lambda n: [])
    for name in ("closes", "quote_rows", "treasury_curve", "fomc_meetings"):
        monkeypatch.setattr(a.macro, name, lambda *_a, **_k: None)
    row = {"date": "2026-11-10", "time_et": "08:30", "event": "Core CPI", "actual": "0.3%", "consensus": None, "previous": None}
    monkeypatch.setattr(a.macro, "economic_calendar", lambda *_a: ([row], "Nasdaq calendar: 1 of 24 days unavailable (403)"))
    out = a.market_context()
    assert out["errors"]["events"] == "Nasdaq calendar: 1 of 24 days unavailable (403)"
    assert out["calendar"]["all_count"] == 1  # the rows that did come back are shown
    assert out["calendar"]["warning"] == out["errors"]["events"]  # also on the Markets calendar card (B-135)


def _row(sym, price, prev, hi, lo, a50, a200, hi52, lo52):
    return {"symbol": sym, "regularMarketPrice": price, "regularMarketPreviousClose": prev, "regularMarketDayHigh": hi,
            "regularMarketDayLow": lo, "fiftyDayAverage": a50, "twoHundredDayAverage": a200,
            "fiftyTwoWeekHigh": hi52, "fiftyTwoWeekLow": lo52, "regularMarketTime": 1_792_440_000}


def test_stock_breadth_counts():
    rows = [
        _row("UP", 110, 100, 111, 101, 100, 90, 111, 60),    # up, above both, at its 52-week high
        _row("DN", 50, 55, 56, 49.99, 60, 70, 120, 50),       # down, below both, a hair from its 52-week low
        _row("FLAT", 20, 20, 21, 19, 19, None, 30, 10),       # unchanged, no 200-day average yet
        {"symbol": "BAD", "regularMarketPrice": None},          # no price: not counted
    ]
    s = mc.stock_breadth(rows)
    assert (s["count"], s["advancers"], s["decliners"], s["unchanged"]) == (3, 1, 1, 1)
    assert (s["above_50d"], s["below_50d"], s["above_200d"], s["below_200d"]) == (2, 1, 1, 1)
    assert s["pct_above_50d"] == pytest.approx(200 / 3) and s["pct_above_200d"] == 50
    assert (s["highs"], s["lows"], s["pct_new_highs"]) == (["UP"], ["DN"], pytest.approx(100 / 3))
    assert s["as_of"].startswith("2026-10")
    assert mc.stock_breadth([]) is None


def test_fear_greed_scores_and_labels():
    start = date(2024, 9, 1)
    days = [start + timedelta(days=i) for i in range(500)]
    rising = {d: 100 * 1.002 ** i for i, d in enumerate(days)}           # steady gains, then a jump
    rising[days[-1]] = rising[days[-2]] * 1.05
    calm = {d: 20.0 - (i == 499) * 6 for i, d in enumerate(days)}       # VIX drops on the last day
    flat = {d: 100.0 for d in days}
    closes = {"^GSPC": rising, "SPY": rising, "^VIX": calm, "^VIX3M": {d: 20.0 for d in days},
              "TLT": flat, "HYG": rising, "LQD": flat}
    stocks = {"count": 500, "new_highs": 30, "new_lows": 10, "pct_above_50d": 70.0}
    fg = mc.fear_greed(closes, stocks)
    by = {c["key"]: c for c in fg["components"]}
    assert set(by) == {"momentum", "strength", "breadth", "volatility", "term", "safe_haven", "junk"}
    assert by["momentum"]["score"] > 95 and by["volatility"]["score"] > 95 and by["term"]["score"] > 95
    assert by["strength"]["score"] == 70 and by["breadth"]["score"] == 70  # net +20 of 500 = +4%
    assert fg["score"] == pytest.approx(sum(c["score"] for c in fg["components"]) / 7, abs=0.1)
    assert fg["rating"] == "Extreme greed" and by["breadth"]["rating"] == "Greed"
    assert (fg["partial"], fg["components_used"], fg["components_total"], fg["missing"]) == (False, 7, 7, [])
    assert [mc.fg_label(v) for v in (0, 24.9, 25, 50, 60, 100)] == ["Extreme fear", "Extreme fear", "Fear", "Neutral", "Greed", "Extreme greed"]

    # Only history: the snapshot-based readings drop out, the rest still score, flagged partial with no rating.
    part = mc.fear_greed(closes, None)
    assert len(part["components"]) == 5
    assert (part["partial"], part["components_used"], part["components_total"]) == (True, 5, 7)
    assert part["missing"] == ["Price strength", "Price breadth"] and part["rating"] is None
    # One reading missing (no stocks counted) is partial too.
    one = mc.fear_greed(closes, stocks | {"count": 0})
    assert (one["partial"], one["components_used"], one["missing"]) == (True, 6, ["Price strength"])
    assert mc.fear_greed({}, None) is None


@pytest.mark.parametrize("highs, lows, lo_score, hi_score", [
    (12, 0, 55, 65),   # a few highs and no lows: mildly strong, not 100
    (1, 0, 49, 52),    # one high: near neutral
    (0, 0, 50, 50),    # nothing at an extreme: neutral
    (40, 40, 50, 50),  # balanced
    (0, 50, 0, 0),     # 10% of the universe at new lows: floor
    (80, 0, 100, 100), # clipped at 100
])
def test_price_strength_scales_with_net_highs_over_the_universe(highs, lows, lo_score, hi_score):
    fg = mc.fear_greed({}, {"count": 500, "new_highs": highs, "new_lows": lows, "pct_above_50d": None})
    score = next(c["score"] for c in fg["components"] if c["key"] == "strength")
    assert lo_score <= score <= hi_score


def test_market_context_counts_the_largest_stocks(make_argus, monkeypatch):
    a = make_argus()
    monkeypatch.setattr(a.screener, "largest", lambda n: ["AAA", "BBB"])
    seen = {}

    def quote_rows(symbols, fields, *_a):
        if fields == mc.QUOTE_FIELDS:  # the gauges' quotes
            return []
        seen["symbols"], seen["fields"] = symbols, fields
        return [_row("AAA", 10, 9, 10, 9, 8, 7, 10, 5), _row("BBB", 10, 11, 11, 10, 12, 13, 20, 10)]

    monkeypatch.setattr(a.macro, "quote_rows", quote_rows)
    for name in ("closes", "treasury_curve", "fomc_meetings", "economic_calendar"):
        monkeypatch.setattr(a.macro, name, lambda *_a, **_k: None)
    out = a.market_context()
    assert seen["symbols"] == ["AAA", "BBB"] and "fiftyDayAverage" in seen["fields"]
    s = out["breadth"]["stocks"]
    assert (s["advancers"], s["decliners"], s["new_highs"], s["new_lows"]) == (1, 1, 1, 1)
    assert [c["key"] for c in out["fear_greed"]["components"]] == ["strength", "breadth"]

    monkeypatch.setattr(a.screener, "largest", lambda n: [])  # universe not built yet
    out = a.market_context()
    assert out["breadth"]["stocks"] is None and "screener" in out["errors"]["breadth"]


def test_breadth_says_the_universe_is_building_rather_than_to_build_it(make_argus, monkeypatch):
    """B-212: while the startup build runs, breadth says so with its stage and age, not "build it"."""
    import threading
    import time

    a = make_argus()
    monkeypatch.setattr(a.macro, "quote_rows", lambda *_a, **_k: [])
    for name in ("closes", "treasury_curve", "fomc_meetings", "economic_calendar"):
        monkeypatch.setattr(a.macro, name, lambda *_a, **_k: None)

    idle = a.market_context()["errors"]["breadth"]  # nothing built, nothing running
    assert "open the Screener page to build it" in idle and a.screener_status()["waiting"] == idle

    gate, staged = threading.Event(), threading.Event()

    def build(progress=lambda _: None):
        progress("share bases")
        staged.set()
        gate.wait(5)
    monkeypatch.setattr(a.screener, "build", build)
    a.warm_screener()
    try:
        assert staged.wait(5)
        msg = a.market_context()["errors"]["breadth"]
        assert msg == "screener universe building (share bases), started under a minute ago"
        a.screener_started = time.time() - 6 * 60 - 5
        msg = a.market_context()["errors"]["breadth"]
        assert msg == "screener universe building (share bases), started 6 min ago" and "build it" not in msg
        st = a.screener_status()
        assert st["building"] and st["waiting"] == msg and st["started_at"]
    finally:
        gate.set()
    end = time.monotonic() + 5
    while a.job_running("screener"):
        assert time.monotonic() < end
        time.sleep(0.01)
    assert a.screener_status()["started_at"] is None


def test_breadth_universe_is_the_largest_listed_companies(tmp_path):
    from argus.services.screener import ScreenerService

    svc = ScreenerService(tmp_path, None, None)
    assert svc.largest(2) == []
    svc._mem = {"rows": [
        {"symbol": "SMALL", "market_cap": 1e9, "otc": False, "quote_type": "EQUITY"},
        {"symbol": "BIG", "market_cap": 9e11, "otc": False, "quote_type": "EQUITY"},
        {"symbol": "OTCX", "market_cap": 5e11, "otc": True, "quote_type": "EQUITY"},
        {"symbol": "FUND", "market_cap": 4e11, "otc": False, "quote_type": "ETF"},
        {"symbol": "MID", "market_cap": 2e10, "otc": False, "quote_type": "EQUITY"},
        {"symbol": "NOCAP", "market_cap": None, "otc": False, "quote_type": "EQUITY"},
    ]}
    assert svc.largest(2) == ["BIG", "MID"]


def _ts(iso: str) -> float:
    from datetime import datetime

    return datetime.fromisoformat(iso).timestamp()


def test_one_day_uses_the_previous_session_close_with_ragged_bars(monkeypatch):
    """Yahoo's bulk download (B-066): ^GSPC's 10-21 close comes back null, bitcoin has no 10-22 bar,
    and after 6 pm the oil and FX bars for "10-22" hold the overnight price, the settle gone."""
    import pandas as pd

    days = pd.to_datetime(["2026-10-19", "2026-10-20", "2026-10-21", "2026-10-22", "2026-10-23"])
    nan = float("nan")
    raw = {"^GSPC": [7690.73, 7712.57, nan, 7663.43, nan],
           "XLU": [41.36, 41.88, 42.0, 42.87, nan],
           "CL=F": [103.66, 101.79, 97.15, 100.5, nan],
           "JPY=X": [157.81, 158.52, 158.27, 158.13, 156.84],
           "BTC-USD": [81853.5, 82941.0, 84011.97, nan, 81358.8]}
    df = pd.concat({s: pd.DataFrame({"Close": v}, index=days) for s, v in raw.items()}, axis=1)
    monkeypatch.setattr("argus.providers.yahoo._yf", lambda: type("Y", (), {"download": staticmethod(lambda *a, **k: df)}))
    closes = MacroProvider(client=object()).closes(list(raw))
    assert date(2026, 10, 21) not in closes["^GSPC"] and date(2026, 10, 22) not in closes["BTC-USD"]

    at = _ts("2026-10-23T02:20:00+00:00")  # 10:20 pm New York on 10-22
    quotes = [
        {"symbol": "^GSPC", "quoteType": "INDEX", "regularMarketPrice": 7663.43, "regularMarketPreviousClose": 7757.17,
         "regularMarketTime": _ts("2026-10-22T20:31:48+00:00")},
        {"symbol": "XLU", "quoteType": "ETF", "regularMarketPrice": 42.87, "regularMarketPreviousClose": 42.0,
         "regularMarketTime": _ts("2026-10-22T20:00:00+00:00")},
        {"symbol": "CL=F", "quoteType": "FUTURE", "regularMarketPrice": 100.76, "regularMarketPreviousClose": 99.47,
         "regularMarketTime": at},
        {"symbol": "JPY=X", "quoteType": "CURRENCY", "regularMarketPrice": 156.90, "regularMarketPreviousClose": 156.80,
         "regularMarketTime": at},
        {"symbol": "BTC-USD", "quoteType": "CRYPTOCURRENCY", "regularMarketPrice": 81338.7,
         "regularMarketPreviousClose": 81316.2, "regularMarketTime": at},
    ]
    out = mc.build(closes, None, None, None, date(2026, 10, 22), quotes=quotes)
    g = {x["symbol"]: x for x in out["gauges"]}
    one_day = lambda last, prev: pytest.approx((last / prev - 1) * 100)
    assert g["^GSPC"]["returns"]["1D"] == one_day(7663.43, 7757.17)  # not 7712.57, two sessions back
    assert g["^GSPC"]["as_of"] == "2026-10-22" and g["^GSPC"]["change"] == pytest.approx(7663.43 - 7757.17)
    # B-016: after the settle, oil's 1D is the 10-22 session (settle to settle); the overnight price is apart
    assert g["CL=F"]["returns"]["1D"] == one_day(99.47, 97.15) and g["CL=F"]["last"] == 99.47
    assert g["CL=F"]["as_of"] == "2026-10-22" and g["CL=F"]["spark"][-3:] == [101.79, 97.15, 99.47]
    assert g["CL=F"]["extended"]["label"] == "overnight" and g["CL=F"]["extended"]["price"] == 100.76
    assert g["CL=F"]["extended"]["change_pct"] == one_day(100.76, 99.47)
    assert g["JPY=X"]["returns"]["1D"] == one_day(156.90, 156.80)
    assert g["BTC-USD"]["returns"]["1D"] == one_day(81338.7, 81316.2)
    assert g["BTC-USD"]["spark"][-3:] == [84011.97, 81316.2, 81338.7]  # 10-21, 10-22 (filled), 10-23
    assert {s["symbol"]: s["returns"]["1D"] for s in out["sectors"]}["XLU"] == one_day(42.87, 42.0)

    # Without quotes (the batch failed) the bars still give a figure.
    assert mc.build(closes, None, None, None, date(2026, 10, 22))["gauges"][0]["returns"]["1D"] is not None


def test_quote_sessions_over_a_weekend_and_a_holiday():
    row = lambda kind, iso: {"quoteType": kind, "regularMarketTime": _ts(iso)}
    # Sunday 7 pm New York: futures and FX are on Monday's session, which follows Friday's
    assert mc.quote_sessions(row("FUTURE", "2026-10-25T23:00:00+00:00")) == (date(2026, 10, 26), date(2026, 10, 23))
    assert mc.quote_sessions(row("CURRENCY", "2026-10-25T23:30:00+00:00")) == (date(2026, 10, 26), date(2026, 10, 23))
    # Saturday: stocks are still on Friday's close, measured from Thursday's
    assert mc.quote_sessions(row("ETF", "2026-10-24T15:00:00+00:00")) == (date(2026, 10, 23), date(2026, 10, 22))
    # The Friday after Thanksgiving follows Wednesday
    assert mc.quote_sessions(row("INDEX", "2026-11-27T18:00:00+00:00")) == (date(2026, 11, 27), date(2026, 11, 25))
    assert mc.quote_sessions(row("CRYPTOCURRENCY", "2026-10-25T01:00:00+00:00")) == (date(2026, 10, 25), date(2026, 10, 24))
    assert mc.quote_sessions({"quoteType": "INDEX"}) is None


def _vix_series(end: date, n: int = 300) -> dict[date, float]:
    from argus.market_calendar import sessions_between

    days = sessions_between(end - timedelta(days=n * 2), end)[-n:]
    return {d: 18.0 + (i % 17) * 0.5 for i, d in enumerate(days)}


def test_vix_bar_on_a_holiday_is_not_a_session():
    """B-204: Cboe's global trading hours give ^VIX a Thanksgiving bar (and a Thanksgiving quote);
    the gauge and fear & greed stay on Wednesday's close, measured from Tuesday's."""
    vix = _vix_series(date(2026, 11, 25)) | {date(2026, 11, 24): 26.86, date(2026, 11, 25): 28.29}
    vix3m = {d: v * 0.95 for d, v in vix.items()} | {date(2026, 11, 25): 26.29}
    holiday = {"^VIX": vix | {date(2026, 11, 26): 26.80}, "^VIX3M": vix3m}
    quotes = [{"symbol": "^VIX", "quoteType": "INDEX", "regularMarketPrice": 26.8, "regularMarketPreviousClose": 28.29,
               "regularMarketTime": _ts("2026-11-26T16:30:00+00:00")},
              {"symbol": "^VIX3M", "quoteType": "INDEX", "regularMarketPrice": 26.29, "regularMarketPreviousClose": 25.47,
               "regularMarketTime": _ts("2026-11-25T21:15:01+00:00")}]
    out = mc.build(holiday, None, None, None, date(2026, 11, 26), quotes=quotes)
    g = {x["symbol"]: x for x in out["gauges"]}["^VIX"]
    assert g["last"] == 28.29 and g["as_of"] == "2026-11-25"
    assert g["change"] == pytest.approx(28.29 - 26.86) and g["returns"]["1D"] == pytest.approx((28.29 / 26.86 - 1) * 100)
    parts = {p["key"]: p["detail"] for p in out["fear_greed"]["components"]}
    assert parts["volatility"].startswith("VIX 28.3,")
    assert parts["term"].startswith(f"VIX ÷ 3-month VIX {28.29 / 26.29:.2f}")

    # A normal series (no holiday bar, a session-day quote) comes out as before.
    normal = {"^VIX": vix, "^VIX3M": vix3m}
    quotes[0] |= {"regularMarketPrice": 28.29, "regularMarketPreviousClose": 26.86,
                  "regularMarketTime": _ts("2026-11-25T21:15:00+00:00")}
    same = mc.build(normal, None, None, None, date(2026, 11, 25), quotes=quotes)
    # ...except the as-of time: the Thanksgiving quote's isn't the figure's, the session-day quote's is
    assert g["as_of_time"] is None and same["gauges"][0]["as_of_time"] == "2026-11-25T16:15:00-05:00"
    untimed = lambda gs: [x | {"as_of_time": None} for x in gs]
    assert (untimed(same["gauges"]), same["fear_greed"]) == (untimed(out["gauges"]), out["fear_greed"])
    g = {x["symbol"]: x for x in mc.build(normal, None, None, None, date(2026, 11, 25))["gauges"]}["^VIX"]
    assert g["last"] == 28.29 and g["as_of"] == "2026-11-25" and len(g["spark"]) == 63


def test_off_calendar_symbols_keep_weekend_bars():
    btc = {date(2026, 10, 23): 81000.0, date(2026, 10, 24): 81500.0, date(2026, 10, 25): 82000.0}
    g = mc.build({"BTC-USD": btc}, None, None, None, date(2026, 10, 25))["gauges"][0]
    assert g["as_of"] == "2026-10-25" and g["last"] == 82000.0


def test_vix_change_after_a_holiday_bar_is_against_the_earlier_session():
    """B-210: on Black Friday ^VIX's quote gives Thanksgiving's off-session close (26.80) as its
    previous close; the 1D change, prior close and sparkline use Wednesday's session close (28.29)."""
    vix = _vix_series(date(2026, 11, 25)) | {date(2026, 11, 24): 26.36, date(2026, 11, 25): 28.29}
    bars = vix | {date(2026, 11, 26): 26.80, date(2026, 11, 27): 23.81}
    quotes = [{"symbol": "^VIX", "quoteType": "INDEX", "regularMarketPrice": 23.81, "regularMarketPreviousClose": 26.80,
               "regularMarketTime": _ts("2026-11-27T18:15:00+00:00")}]
    out = mc.build({"^VIX": bars, "^VIX3M": {d: v * 0.95 for d, v in bars.items()}}, None, None, None,
                   date(2026, 11, 27), quotes=quotes)
    g = {x["symbol"]: x for x in out["gauges"]}["^VIX"]
    assert g["last"] == 23.81 and g["as_of"] == "2026-11-27"
    assert g["change"] == pytest.approx(23.81 - 28.29) and g["returns"]["1D"] == pytest.approx((23.81 / 28.29 - 1) * 100)
    assert g["spark"][-3:] == [26.36, 28.29, 23.81] and 26.80 not in g["spark"]
    assert {p["key"]: p for p in out["fear_greed"]["components"]}["volatility"]["detail"].startswith("VIX 23.8,")

    # Without a holiday bar in between, the quote's previous close still replaces the bar's.
    quotes[0] |= {"regularMarketPrice": 28.29, "regularMarketPreviousClose": 26.40,
                  "regularMarketTime": _ts("2026-11-25T21:15:00+00:00")}
    g = {x["symbol"]: x for x in mc.build({"^VIX": vix}, None, None, None, date(2026, 11, 25), quotes=quotes)["gauges"]}["^VIX"]
    assert g["change"] == pytest.approx(28.29 - 26.40)


def test_one_day_ignores_a_quote_previous_close_two_sessions_back():
    """B-066 (r040): on 12-16 Yahoo's quote gave ^GSPC, ^RUT and ^VIX the 12-14 close as their previous
    close while the 12-15 bars were in; 1D and the sparkline use the 12-15 bar, nothing repeated or skipped.
    A quote whose previous close is right (^NDX) and futures keep the quote's anchoring."""
    from argus.market_calendar import sessions_between

    days = sessions_between(date(2026, 9, 1), date(2026, 12, 15))
    base = lambda v14, v15: {d: v14 - 50 + i * 0.1 for i, d in enumerate(days[:-2])} | {
        date(2026, 12, 14): v14, date(2026, 12, 15): v15}
    closes = {"^GSPC": base(6984.58, 6893.46), "^VIX": base(24.61, 25.40), "^NDX": base(25951.63, 25700.0),
              "CL=F": base(76.08, 78.0)}
    at = _ts("2026-12-16T21:10:00+00:00")
    quotes = [
        {"symbol": "^GSPC", "quoteType": "INDEX", "regularMarketPrice": 6974.08, "regularMarketPreviousClose": 6984.58,
         "regularMarketTime": at},
        {"symbol": "^VIX", "quoteType": "INDEX", "regularMarketPrice": 23.77, "regularMarketPreviousClose": 24.61,
         "regularMarketTime": at},
        {"symbol": "^NDX", "quoteType": "INDEX", "regularMarketPrice": 26252.68, "regularMarketPreviousClose": 25728.48,
         "regularMarketTime": at},
        {"symbol": "CL=F", "quoteType": "FUTURE", "regularMarketPrice": 79.2, "regularMarketPreviousClose": 76.08,
         "regularMarketTime": _ts("2026-12-16T18:00:00+00:00")},
    ]
    g = {x["symbol"]: x for x in mc.build(closes, None, None, None, date(2026, 12, 16), quotes=quotes)["gauges"]}
    one_day = lambda last, prev: pytest.approx((last / prev - 1) * 100)
    assert g["^GSPC"]["returns"]["1D"] == one_day(6974.08, 6893.46)  # +1.17%, not -0.15% from 12-14
    assert g["^GSPC"]["change"] == pytest.approx(6974.08 - 6893.46)
    assert g["^GSPC"]["spark"][-3:] == [6984.58, 6893.46, 6974.08] and g["^GSPC"]["as_of"] == "2026-12-16"
    assert g["^VIX"]["returns"]["1D"] == one_day(23.77, 25.40) and g["^VIX"]["spark"][-3:] == [24.61, 25.4, 23.77]
    assert g["^NDX"]["returns"]["1D"] == one_day(26252.68, 25728.48)  # a current previous close still wins
    assert g["CL=F"]["returns"]["1D"] == one_day(79.2, 76.08)  # futures keep the quote's anchoring


def _christmas_eve(prev: float, before: float, price: float = 14.82, now: str = "2026-12-27T21:00:00-05:00",
                   earlier: float = 17.35, sym: str = "^VIX") -> dict:
    """The gauge for a 12-24 (half day) quote with previous close `prev`; the bars hold `before` on 12-23."""
    bars = _vix_series(date(2026, 12, 24)) | {date(2026, 12, 22): earlier, date(2026, 12, 23): before,
                                               date(2026, 12, 24): price}
    quotes = [{"symbol": sym, "quoteType": "INDEX", "regularMarketPrice": price, "regularMarketPreviousClose": prev,
               "regularMarketTime": _ts("2026-12-24T18:15:00+00:00")}]
    at = datetime.fromisoformat(now)
    out = mc.build({sym: bars, "^VIX3M": {d: v * 1.2 for d, v in bars.items()}}, None, None, None, at.date(),
                   quotes=quotes, now=at)
    return out["gauges"][0] | {"fear_greed": out["fear_greed"]}


def test_one_day_ignores_a_quote_previous_close_that_is_its_own_sessions_close():
    """B-287: after the 12-24 close Yahoo's ^VIX quote gave 14.82 as both price and previous close, so a
    fall from 15.68 read 0.00% and the sparkline lost 12-23."""
    g = _christmas_eve(prev=14.82, before=15.68)
    assert g["last"] == 14.82 and g["as_of"] == "2026-12-24"
    assert g["change"] == pytest.approx(-0.86) and g["returns"]["1D"] == pytest.approx((14.82 / 15.68 - 1) * 100)
    assert g["spark"][-3:] == [17.35, 15.68, 14.82]
    right = _christmas_eve(prev=15.68, before=15.68)  # the quote as it should have been
    assert g["fear_greed"] == right["fear_greed"] and g["returns"] == right["returns"]


def test_one_day_keeps_a_right_previous_close_that_equals_the_price():
    # A truly unchanged day: the prior session's bar says so too (^TNX on 12-24, B-238).
    g = _christmas_eve(prev=5.028, before=5.0279998, price=5.028, earlier=5.011, sym="^TNX")
    assert g["change"] == 0 and g["spark"][-3:] == [5.011, 5.028, 5.028]
    # The prior bar repeats the one before it (carried forward, not settled): the quote stands.
    assert _christmas_eve(prev=14.82, before=17.35)["change"] == 0
    # During the session its own close doesn't exist yet: an unmoved price, and a provisional bar.
    assert _christmas_eve(prev=14.82, before=14.80, now="2026-12-24T12:00:00-05:00")["change"] == 0
    # A previous close that is neither the price nor the bar's still replaces the bar.
    assert _christmas_eve(prev=15.70, before=15.68)["change"] == pytest.approx(14.82 - 15.70)


def test_quotes_measure_an_index_from_the_prior_session_too(make_argus):
    """B-287 on the quote surfaces (CLI, stock page, watchlists), from stored bars; stocks are left alone."""
    from argus.providers.base import Bar, Quote

    at = datetime(2026, 12, 24, 18, 15, tzinfo=UTC)
    a = make_argus()
    quote = lambda sym, price, prev: Quote(sym, price, prev, None, None, None, at, "yahoo")
    quotes = {"^VIX": quote("^VIX", 14.82, 14.82), "^TNX": quote("^TNX", 5.028, 5.028), "ABC": quote("ABC", 50.0, 50.0)}
    bars = lambda *cs: [Bar(datetime(2026, 12, d, 6, tzinfo=UTC), c, c, c, c, 0) for d, c in zip((22, 23, 24), cs)]
    a.market._store_bars("^VIX", "1d", bars(17.35, 15.68))
    assert a.market.fix_index_prev_close(quotes) == quotes  # 12-23's bar may not have settled
    a.market._store_bars("^VIX", "1d", bars(17.35, 15.68, 14.82))
    a.market._store_bars("^TNX", "1d", bars(5.011, 5.028, 5.028))
    a.market._store_bars("ABC", "1d", bars(98.0, 100.0, 50.0))  # not yet re-based for a split
    a.market.store_quotes(quotes.values())
    got = a.market.cached_quotes(list(quotes), 60)
    assert got["^VIX"].prev_close == 15.68 and got["^VIX"].change_pct == pytest.approx((14.82 / 15.68 - 1) * 100)
    assert got["^TNX"].change == 0 and got["ABC"].change == 0
    # An off-session quote (Christmas Day on Cboe's global hours) is measured from the last close, 12-24's.
    holiday = {"^VIX": Quote("^VIX", 15.1, 14.82, None, None, None, datetime(2026, 12, 25, 16, 30, tzinfo=UTC), "yahoo")}
    assert a.market.fix_index_prev_close(holiday) == holiday


def _status_error(code: int, url: str) -> httpx.HTTPStatusError:
    req = httpx.Request("GET", url)
    resp = httpx.Response(code, request=req)
    try:
        resp.raise_for_status()
    except httpx.HTTPStatusError as e:
        return e
    raise AssertionError("no error raised")


def test_short_reason_turns_raw_errors_into_a_plain_line():
    """The Markets banner reads a source and a plain reason, not httpx's paragraph or a cache key (B-158)."""
    url = "https://www.nasdaq.com/api/calendar/economicevents?date=2026-11-11"
    raw = _status_error(403, url)
    assert "developer.mozilla.org" in str(raw)  # what r015's banner showed
    memo = ProviderError(f"econ:21:2026-11-11: {raw}")
    memo.__cause__ = raw
    assert short_reason(memo) == "HTTP 403 from www.nasdaq.com"
    # The same paragraph as text only, with no exception to read it from.
    assert short_reason(RuntimeError(str(raw))) == "HTTP 403 from www.nasdaq.com"
    # The Yahoo batch: the cache key goes, the words that say which call failed stay.
    inner = ProviderError("yahoo quote batch: 'quoteResponse'")
    inner.__cause__ = KeyError("quoteResponse")
    outer = ProviderError(f"quotes:27:-3983393205855739688:regularMarketPrice,regularMarketPreviousClose: {inner}")
    outer.__cause__ = inner
    assert short_reason(outer) == "yahoo quote batch: unexpected answer (no 'quoteResponse')"
    timeout = httpx.ReadTimeout("The read operation timed out", request=httpx.Request("GET", url))
    wrapped = ProviderError(f"fomc: {timeout}")
    wrapped.__cause__ = timeout
    assert short_reason(wrapped) == "timed out"
    assert short_reason(httpx.ConnectError("[Errno -2] Name or service not known", request=httpx.Request("GET", url))) \
        == "couldn't reach www.nasdaq.com"
    # Messages that are already plain pass through; a stray URL becomes its host; a long one is capped.
    assert short_reason(RuntimeError("Nasdaq calendar: no rows for Fri 12-11")) == "Nasdaq calendar: no rows for Fri 12-11"
    assert short_reason(RuntimeError("bad file at https://home.treasury.gov/a/b.csv?x=1")) == "bad file at home.treasury.gov"
    long = short_reason(RuntimeError("x" * 500))
    assert len(long) <= 200 and long.endswith("…")


def test_market_context_errors_are_short_with_the_raw_text_kept(make_argus, monkeypatch):
    a = make_argus()
    monkeypatch.setattr(a.screener, "largest", lambda n: [])
    monkeypatch.setattr(a.macro, "closes", lambda *_a, **_k: None)
    monkeypatch.setattr(a.macro, "fomc_meetings", lambda *_a, **_k: None)
    monkeypatch.setattr(a.macro, "economic_calendar", lambda *_a: ([], None))
    url = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/x.csv"
    p = MacroProvider(client=_treasury_client({}))

    def treasury():
        raw = _status_error(404, url)
        return p._memo("treasury", 60, lambda: (_ for _ in ()).throw(raw))
    monkeypatch.setattr(a.macro, "treasury_curve", treasury)

    def quotes(*_a, **_k):
        raise RuntimeError("yahoo quote batch: 'quoteResponse'")
    monkeypatch.setattr(a.macro, "quote_rows", quotes)
    out = a.market_context()
    assert out["errors"]["curve"] == "HTTP 404 from home.treasury.gov"
    assert "for url" in out["error_details"]["curve"]  # the full text, for a tooltip
    assert out["errors"]["quotes"] == "yahoo quote batch: 'quoteResponse'"
    assert "quotes" not in out["error_details"]  # nothing more to say than the short line
    assert all("http" not in v and "mozilla" not in v for v in out["errors"].values())


def _econ(d, t, event, actual=None, consensus=None, previous=None):
    return {"date": d, "time_et": t, "event": event, "actual": actual, "consensus": consensus, "previous": previous}


FOMC_WEEK = [
    _econ("2026-12-09", "14:00", "Fed Interest Rate Decision", "4.25%", "4.25%", "4.00%"),
    _econ("2026-12-09", "11:00", "Atlanta Fed GDPNow", "1.5%", "1.6%", "1.6%"),
    _econ("2026-12-10", "08:30", "CPI", None, "3.7%", "3.7%"),
    _econ("2026-12-10", "08:30", "CPI", None, "-0.1%", "0.4%"),
    _econ("2026-12-10", "08:30", "CPI Index, s.a", None, None, "337.48"),  # a raw level: left out
    _econ("2026-12-10", "08:30", "Initial Jobless Claims", None, "192K", "181K"),
    _econ("2026-12-11", "09:40", "Fed Goolsbee Speaks"),  # speakers other than the Chair: left out
    _econ("2026-12-11", "10:00", "Michigan Consumer Sentiment", None, "53.0", "51.0"),
    _econ("2026-12-14", "10:00", "Retail Sales", None, "0.3%", "0.2%"),  # Monday: past the two sessions
]


def test_macro_brief_names_a_recent_rate_decision_and_the_next_two_sessions():
    """B-038: the brief's macro section has the FOMC decision of the last week (actual vs previous)
    and the major releases on the next two trading days with ET time and consensus."""
    m = mc.macro_brief(FOMC_WEEK, datetime(2026, 12, 10, 7, tzinfo=mc.NY))  # before the open: today counts
    assert m["fed_decision"]["text"] == "Fed +25 bp to 4.25% (12-09)"
    assert (m["fed_decision"]["previous"], m["fed_decision"]["change_bp"]) == ("4.00%", 25)
    assert m["days"] == ["2026-12-10", "2026-12-11"]
    assert [(e["date"], e["time_et"], e["event"], e["consensus"]) for e in m["upcoming"]] == [
        ("2026-12-10", "08:30", "CPI", "3.7%"), ("2026-12-10", "08:30", "CPI", "-0.1%"),
        ("2026-12-10", "08:30", "Initial Jobless Claims", "192K"),
        ("2026-12-11", "10:00", "Michigan Consumer Sentiment", "53.0")]
    assert m["lines"] == ["Fed +25 bp to 4.25% (12-09)",
                          "Next: CPI Thu 12-10 08:30, consensus 3.7% · -0.1%; Initial Jobless Claims Thu 12-10 08:30, "
                          "consensus 192K; Michigan Consumer Sentiment Fri 12-11 10:00, consensus 53.0"]
    # Once released, a row leaves Next for the results line, actual against consensus (B-242).
    out = [dict(e, actual="192K" if e["event"] == "Initial Jobless Claims" else e["actual"]) for e in FOMC_WEEK]
    m9 = mc.macro_brief(out, datetime(2026, 12, 10, 9, tzinfo=mc.NY))
    assert m9["lines"][1] == "Initial Jobless Claims 12-10: 192K (cons 192K): in line"
    assert "Jobless" not in m9["lines"][2] and m9["lines"][2].startswith("Next: CPI Thu 12-10 08:30")
    assert [e["event"] for e in m9["released"]] == ["Initial Jobless Claims"] and m9["released"][0]["surprise"] == "in line"
    # FOMC night: the decision's line, then the next two sessions, without the meeting's own rows.
    night = mc.macro_brief(FOMC_WEEK + [_econ("2026-12-09", "14:00", "FOMC Statement")], datetime(2026, 12, 9, 21, tzinfo=mc.NY))
    assert night["fed_decision"]["text"] == "Fed +25 bp to 4.25% (12-09)" and night["days"] == ["2026-12-10", "2026-12-11"]
    assert night["upcoming"] == m["upcoming"]


def test_macro_brief_without_a_recent_decision_or_any_rows():
    # Eight days on, the decision is out of the window; a hold reads as such; days without rows are named (B-266).
    later = mc.macro_brief(FOMC_WEEK, datetime(2026, 12, 18, 12, tzinfo=mc.NY))
    assert later["fed_decision"] is None and later["upcoming"] == []
    assert later["lines"] == ["Calendar has no data for Fri 12-18, Mon 12-21"]
    hold = [_econ("2026-12-09", "14:00", "Fed Interest Rate Decision", "4.00%", "4.00%", "4.00%")]
    assert mc.macro_brief(hold, datetime(2026, 12, 12, 12, tzinfo=mc.NY))["lines"] == [
        "Fed holds at 4.00% (12-09)", "Calendar has no data for Mon 12-14, Tue 12-15"]
    # Before the 14:00 statement there's no actual yet: no decision, the meeting is listed as upcoming.
    pending = [_econ("2026-12-09", "14:00", "Fed Interest Rate Decision", None, "4.25%", "4.00%")]
    m = mc.macro_brief(pending, datetime(2026, 12, 9, 10, tzinfo=mc.NY))
    assert m["fed_decision"] is None and m["lines"] == [
        "Next: Fed Interest Rate Decision Wed 12-09 14:00, consensus 4.25%", "Calendar has no data for Thu 12-10"]
    assert mc.macro_brief(None, datetime(2026, 12, 10, 12, tzinfo=mc.NY)) == {
        "fed_decision": None, "released": [], "upcoming": [], "days": ["2026-12-10", "2026-12-11"],
        "lines": ["Calendar has no data for Thu 12-10, Fri 12-11"]}


CPI_DAY = [
    _econ("2026-12-09", "14:00", "Fed Interest Rate Decision", "4.25%", "4.25%", "4.00%"),
    _econ("2026-12-09", "10:00", "JOLTS Job Openings", "7.10M", "7.20M", "7.00M"),  # the session before: dropped
    _econ("2026-12-10", "08:30", "Core CPI", "0.2%", "0.2%", "0.3%"),
    _econ("2026-12-10", "08:30", "Core CPI", "2.9%", "2.9%", "2.6%"),
    _econ("2026-12-10", "08:30", "CPI", "-0.1%", "-0.1%", "0.4%"),
    _econ("2026-12-10", "08:30", "CPI", "3.7%", "3.7%", "3.7%"),
    _econ("2026-12-10", "08:30", "Initial Jobless Claims", "193K", "192K", "181K"),
    _econ("2026-12-11", "11:30", "4-Week Bill Auction"),  # nothing major, but the day has data
    _econ("2026-12-14", "11:30", "3-Month Bill Auction"),
    _econ("2026-12-15", "08:30", "PPI", None, None, "0.3%"),
]


def test_macro_brief_lists_the_sessions_prints_and_says_when_nothing_major_is_next():
    """B-242: on CPI evening the brief kept only the Fed line. The last session's major prints now get a
    line with actual against consensus and a word; with nothing major on the next two sessions it says so."""
    m = mc.macro_brief(CPI_DAY, datetime(2026, 12, 10, 21, tzinfo=mc.NY))
    assert m["lines"] == [
        "Fed +25 bp to 4.25% (12-09)",
        "Core CPI 12-10: 0.2% (cons 0.2%) · 2.9% (cons 2.9%): in line; CPI 12-10: -0.1% (cons -0.1%) · 3.7% (cons 3.7%): "
        "in line; Initial Jobless Claims 12-10: 193K (cons 192K): above",
        "No major releases through Mon 12-14"]
    assert [e["surprise"] for e in m["released"]] == ["in line"] * 4 + ["above"] and m["upcoming"] == []
    # The next morning the 12-10 prints are still the last completed session's.
    assert mc.macro_brief(CPI_DAY, datetime(2026, 12, 11, 8, tzinfo=mc.NY))["lines"][1] == m["lines"][1]
    # A session later they're gone; Tuesday's PPI, not yet out, is in Next.
    later = mc.macro_brief(CPI_DAY, datetime(2026, 12, 14, 9, tzinfo=mc.NY))
    assert later["released"] == [] and later["lines"][-1] == "Next: PPI Tue 12-15 08:30"
    # A calendar that ends before the window can't vouch for it: no "no major releases" line.
    assert mc.macro_brief(CPI_DAY[:-2], datetime(2026, 12, 10, 21, tzinfo=mc.NY))["lines"][-1] == "Calendar has no data for Mon 12-14"
    # Mixed and below, and figures that can't be compared.
    assert mc.surprise("0.3%", "0.2%") == "above" and mc.surprise("51.0", "53.0") == "below"
    assert mc.surprise("193K", "0.2%") is None and mc.surprise(None, "1%") is None
    assert mc._verdict(["above", "below"]) == "mixed" and mc._verdict(["in line", "below"]) == "below"


def test_brief_and_coming_up_carry_the_macro_section(make_argus, monkeypatch, freeze_today, tmp_path):
    """The brief and the Dashboard's events read the Markets calendar; a decision from earlier in the
    week comes from the kept releases, and a calendar that hangs doesn't hold the brief up (B-038)."""
    from tests.conftest import FakeQuotes
    freeze_today(date(2026, 12, 10))
    a = make_argus([FakeQuotes("fake", {"AAA": (110, 100), "SPY": (500, 495)})])
    a.portfolios.create_portfolio("growth")
    monkeypatch.setattr(a.macro, "economic_calendar", lambda *_a: ([e for e in FOMC_WEEK if e["date"] >= "2026-12-10"], None))
    monkeypatch.setattr(a.macro, "kept_releases", lambda since: [e for e in FOMC_WEEK if e["date"] >= since.isoformat()])
    b = a.daily_brief("growth", news=False)
    assert b["macro"]["fed_decision"]["text"] == "Fed +25 bp to 4.25% (12-09)"
    assert [e["event"] for e in b["macro"]["upcoming"]][:2] == ["CPI", "CPI"]
    assert a.upcoming_events(portfolio="growth")["macro"] == b["macro"]
    assert "macro" not in a.upcoming_events(symbols=["AAA"])

    # A hung fetch: the brief waits MACRO_WAIT_S, then uses what's kept.
    import threading
    import argus.app as app_mod
    release = threading.Event()
    monkeypatch.setattr(app_mod, "MACRO_WAIT_S", 0.2)
    monkeypatch.setattr(a, "_econ_rows", None)
    monkeypatch.setattr(a.macro, "economic_calendar", lambda *_a: release.wait(5) and ([], None))
    t0 = time.monotonic()
    m = a.daily_brief("growth", news=False)["macro"]
    assert time.monotonic() - t0 < 3 and m["fed_decision"]["change_bp"] == 25 and m["upcoming"]
    release.set()

    # Nothing anywhere: no releases and the days named as missing (B-266), not an error.
    monkeypatch.setattr(a, "_econ_rows", None)
    monkeypatch.setattr(a.macro, "economic_calendar", lambda *_a: ([], None))
    monkeypatch.setattr(a.macro, "kept_releases", lambda since: [])
    assert a.daily_brief("growth", news=False)["macro"]["lines"] == [
        "Calendar has no data for Thu 12-10, Fri 12-11"]


def test_macro_brief_names_days_the_calendar_has_no_data_for():
    """B-266: on the eve of core PCE and GDP Nasdaq had dropped 12-23 and 12-24, and rows after them made the
    brief say "No major releases through Thu 12-24"."""
    eve = datetime(2026, 12, 22, 21, 12, tzinfo=mc.NY)
    outside = [_econ("2026-12-21", "11:30", "3-Month Bill Auction"), _econ("2026-12-28", "11:30", "6-Month Bill Auction")]
    pce = _econ("2026-12-23", "08:30", "Core PCE Price Index", None, "0.2%")
    noise, redbook = _econ("2026-12-24", "11:00", "Cleveland CPI MoM"), _econ("2026-12-23", "08:55", "Redbook")

    def lines(rows, now=eve):
        return mc.macro_brief(rows, now)["lines"]
    assert lines(outside) == ["Calendar has no data for Wed 12-23, Thu 12-24"]
    assert lines([*outside, redbook]) == ["Calendar has no data for Thu 12-24"]
    # One day with a release, the other missing: both are said.
    assert lines([*outside, pce]) == ["Next: Core PCE Price Index Wed 12-23 08:30, consensus 0.2%", "Calendar has no data for Thu 12-24"]
    # A quiet window is covered by any row, one the curation drops included.
    assert mc._noise(noise["event"])
    assert lines([*outside, redbook, noise]) == ["No major releases through Thu 12-24"]
    # From the 12-24 half day the window skips Christmas and the weekend; on 12-25 neither counts as missing.
    monday = _econ("2026-12-28", "11:30", "3-Month Bill Auction")
    assert lines([noise, monday], datetime(2026, 12, 24, 14, tzinfo=mc.NY)) == ["No major releases through Mon 12-28"]
    tuesday = _econ("2026-12-29", "11:30", "2-Year Note Auction")
    assert lines([monday, tuesday], datetime(2026, 12, 25, 12, tzinfo=mc.NY)) == ["No major releases through Tue 12-29"]


def test_economic_calendar_retries_soon_when_the_next_sessions_are_missing(monkeypatch, tmp_path):
    # Tuesday 12-22, 21:12 EST (B-266): today is there, Wednesday isn't; a query answers with the day before it.
    row = lambda name: [{"gmt": "08:30", "country": US, "eventName": name}]  # noqa: E731
    full = {f"2026-12-{d}": row(n) for d, n in ((22, "Monday"), (23, "Tuesday"), (24, "Core PCE Price Index"), (25, "Thursday"),
                                                (29, "Next Monday"), (30, "Next Tuesday"))}
    now, asked = [datetime(2026, 12, 23, 2, 12, tzinfo=UTC)], []
    _at(monkeypatch, now)
    answers = full | {"2026-12-24": []}
    p = MacroProvider(client=_nasdaq_client(answers, asked), cache_dir=tmp_path)

    def fetched_after(minutes):
        asked.clear()
        now[0] += timedelta(minutes=minutes)
        return p.economic_calendar(7)[1], bool(asked)
    assert p.economic_calendar(7)[1] == "Nasdaq calendar: no rows for Wed 12-23"
    assert fetched_after(9)[1] is False
    answers["2026-12-24"] = full["2026-12-24"]
    assert fetched_after(2) == (None, True)
    # Complete, though the 12-25 holiday and the weekend have no rows: held as usual.
    assert fetched_after(60)[1] is False

    # A gap past the next two sessions, or one saved rows stand in for, keeps the hourly pace.
    answers["2026-12-24"] = answers["2026-12-30"] = []
    p._cache.clear()
    assert p.economic_calendar(7)[1] == "Nasdaq calendar: Wed 12-23, Tue 12-29 missing from the latest answer, showing rows saved earlier"
    assert fetched_after(59)[1] is False and fetched_after(2)[1] is True

    # On the holiday itself an answer without rows for today is whole: no ten-minute retries.
    answers.update(full)
    now[0] = datetime(2026, 12, 25, 15, 0, tzinfo=UTC)
    assert p.economic_calendar(4)[1] is None
    asked.clear()
    now[0] += timedelta(minutes=70)
    p.economic_calendar(4)
    assert not asked


def _half_hours(prices: dict[str, float]) -> list[tuple[datetime, float]]:
    """30-minute bars keyed by their New York start time ("2026-12-17 14:00")."""
    return [(datetime.fromisoformat(k).replace(tzinfo=mc.NY).astimezone(UTC), v) for k, v in prices.items()]


def _oil_bars(*days: str) -> dict[str, float]:
    """Around each day's 2:30 pm settle: the 14:00 bar holds the settle (`days` as "date=settle")."""
    out = {}
    for spec in days:
        d, settle = spec.split("=")
        out |= {f"{d} 12:00": float(settle) - 0.4, f"{d} 14:00": float(settle), f"{d} 16:30": float(settle) + 0.3,
                f"{d} 18:00": float(settle) + 0.5}
    return out


def test_settles_are_the_bar_ending_at_the_settle_time_once_it_has_passed():
    bars = _half_hours(_oil_bars("2026-12-16=78.34", "2026-12-17=80.91") | {"2026-12-18 13:30": 81.2})
    late = datetime(2026, 12, 18, 13, 50, tzinfo=mc.NY)
    assert mc.settles(bars, mc.SETTLES["CL=F"], late) == {date(2026, 12, 16): 78.34, date(2026, 12, 17): 80.91}
    # Gold settles at 1:30 pm: its bar is the 13:00 one (none here on 12-16/17 at 13:00, so the 12:00 one)
    gold = mc.settles(bars, mc.SETTLES["GC=F"], late)
    assert gold == {date(2026, 12, 16): pytest.approx(77.94), date(2026, 12, 17): pytest.approx(80.51)}


def _oil_closes(**bad: float) -> dict[date, float]:
    from argus.market_calendar import sessions_between

    days = sessions_between(date(2026, 9, 1), date(2026, 12, 15))
    return {d: 70 + i * 0.05 for i, d in enumerate(days)} | {date.fromisoformat(k.replace("_", "-")[1:]): v
                                                              for k, v in bad.items()}


def test_futures_one_day_on_a_weekday_evening_is_the_sessions_settle_to_settle_move():
    """B-016 (r041): on the evening of 12-17, a +3.3% settle-to-settle oil day (78.34 -> 80.91), the
    quote is the 12-18 overnight tick (80.76) and the daily bars hold overnight prices for 12-16/12-17.
    The gauge shows the session's move at its 2:30 pm settle, and the overnight price apart, labelled."""
    closes = {"CL=F": _oil_closes(d2026_12_16=78.80, d2026_12_17=80.76)}
    intraday = {"CL=F": _half_hours(_oil_bars("2026-12-15=76.08", "2026-12-16=78.34", "2026-12-17=80.91"))}
    at = datetime(2026, 12, 17, 21, 15, tzinfo=mc.NY)
    quotes = [{"symbol": "CL=F", "quoteType": "FUTURE", "regularMarketPrice": 80.76, "regularMarketPreviousClose": 80.91,
               "regularMarketTime": at.timestamp()}]
    out = mc.build(closes, None, None, None, at.date(), quotes=quotes, intraday=intraday, now=at)
    g = out["gauges"][0]
    assert g["last"] == 80.91 and g["as_of"] == "2026-12-17" and g["settle"] is True
    assert g["returns"]["1D"] == pytest.approx((80.91 / 78.34 - 1) * 100)  # +3.28%, not the overnight -0.19%
    assert g["change"] == pytest.approx(80.91 - 78.34) and g["spark"][-3:] == [76.08, 78.34, 80.91]
    assert g["as_of_time"] == "2026-12-17T14:30:00-05:00"
    assert g["extended"] == {"label": "overnight", "price": 80.76, "at": "2026-12-17T21:15:00-05:00",
                             "session": "2026-12-18", "change": pytest.approx(80.76 - 80.91),
                             "change_pct": pytest.approx((80.76 / 80.91 - 1) * 100)}
    assert out["fetched_at"] == "2026-12-17T21:15:00-05:00"

    # Between the settle and the 5 pm halt the price is an after-settle trade, not the session's close.
    late = datetime(2026, 12, 17, 16, 40, tzinfo=mc.NY)
    quotes[0] |= {"regularMarketPrice": 81.2, "regularMarketTime": late.timestamp(), "regularMarketPreviousClose": 78.34}
    g = mc.build(closes, None, None, None, late.date(), quotes=quotes, intraday=intraday, now=late)["gauges"][0]
    assert g["last"] == 80.91 and g["returns"]["1D"] == pytest.approx((80.91 / 78.34 - 1) * 100)
    assert g["extended"]["label"] == "after settle" and g["extended"]["price"] == 81.2

    # During US hours before the settle the quote is the session's live price: 1D runs from the last settle.
    live = datetime(2026, 12, 18, 11, 5, tzinfo=mc.NY)
    quotes[0] |= {"regularMarketPrice": 81.6, "regularMarketTime": live.timestamp(), "regularMarketPreviousClose": 80.91}
    g = mc.build(closes, None, None, None, live.date(), quotes=quotes, intraday=intraday, now=live)["gauges"][0]
    assert g["last"] == 81.6 and g["as_of"] == "2026-12-18" and g["settle"] is False and g["extended"] is None
    assert g["returns"]["1D"] == pytest.approx((81.6 / 80.91 - 1) * 100)
    assert g["as_of_time"] == "2026-12-18T11:05:00-05:00"


def test_futures_on_a_weekend_show_fridays_session_and_sundays_overnight_apart():
    """B-016 (r005/r010/r014): on Sunday night the futures have reopened for Monday; the gauges show
    Friday's settle-to-settle move under "as of Fri", and the Sunday-night prices as overnight."""
    closes = {"CL=F": _oil_closes(d2026_12_17=81.51, d2026_12_18=81.25, d2026_12_20=81.29),
              "GC=F": _oil_closes(d2026_12_17=3734.6, d2026_12_18=3677.9, d2026_12_20=3665.8)}
    gold = {f"{d} {t}": v for d, t, v in [("2026-12-17", "13:00", 3732.5), ("2026-12-18", "13:00", 3677.7)]}
    intraday = {"CL=F": _half_hours(_oil_bars("2026-12-17=80.90", "2026-12-18=80.66")), "GC=F": _half_hours(gold)}
    sunday = datetime(2026, 12, 20, 21, 51, tzinfo=mc.NY)
    quotes = [{"symbol": "CL=F", "quoteType": "FUTURE", "regularMarketPrice": 81.29, "regularMarketPreviousClose": 80.69,
               "regularMarketTime": sunday.timestamp()},
              {"symbol": "GC=F", "quoteType": "FUTURE", "regularMarketPrice": 3665.8, "regularMarketPreviousClose": 3677.9,
               "regularMarketTime": sunday.timestamp()}]
    g = {x["symbol"]: x for x in mc.build(closes, None, None, None, sunday.date(), quotes=quotes,
                                          intraday=intraday, now=sunday)["gauges"]}
    oil, au = g["CL=F"], g["GC=F"]
    # Friday's settle is the quote's previous close (Yahoo's official one), measured from Thursday's
    assert oil["last"] == 80.69 and oil["as_of"] == "2026-12-18" and oil["as_of_time"] == "2026-12-18T14:30:00-05:00"
    assert oil["returns"]["1D"] == pytest.approx((80.69 / 80.90 - 1) * 100)
    assert oil["extended"]["label"] == "overnight" and oil["extended"]["session"] == "2026-12-21"
    assert oil["extended"]["change_pct"] == pytest.approx((81.29 / 80.69 - 1) * 100)
    assert au["last"] == 3677.9 and au["as_of_time"] == "2026-12-18T13:30:00-05:00"
    assert au["returns"]["1D"] == pytest.approx((3677.9 / 3732.5 - 1) * 100)  # Friday -1.5%, not Sunday's -0.3%
    assert au["extended"]["price"] == 3665.8 and 3665.8 not in au["spark"] and 81.29 not in oil["spark"]

    # Saturday, before the reopen: the quote is Friday's last trade after the settle.
    saturday = datetime(2026, 12, 19, 12, tzinfo=mc.NY)
    quotes[0] |= {"regularMarketPrice": 80.69, "regularMarketPreviousClose": 80.91,
                  "regularMarketTime": datetime(2026, 12, 18, 16, 59, tzinfo=mc.NY).timestamp()}
    oil = mc.build(closes, None, None, None, saturday.date(), quotes=quotes[:1], intraday=intraday, now=saturday)["gauges"][0]
    assert oil["last"] == 80.66 and oil["as_of"] == "2026-12-18"
    assert oil["returns"]["1D"] == pytest.approx((80.66 / 80.91 - 1) * 100)  # Thursday's official settle
    assert oil["extended"]["label"] == "after settle"

    # Without the 30-minute bars the quote still anchors Friday and the overnight price stays apart.
    quotes[0] |= {"regularMarketPrice": 81.29, "regularMarketPreviousClose": 80.69, "regularMarketTime": sunday.timestamp()}
    oil = mc.build(closes, None, None, None, sunday.date(), quotes=quotes, now=sunday)["gauges"][0]
    assert oil["last"] == 80.69 and oil["as_of"] == "2026-12-18" and oil["extended"]["price"] == 81.29


def test_brief_and_market_context_carry_the_futures_settle_and_overnight(make_argus, monkeypatch):
    from tests.conftest import FakeQuotes

    a = make_argus([FakeQuotes("fake", {"AAA": (110, 100), "SPY": (500, 495)})])
    a.portfolios.create_portfolio("growth")
    closes = {"CL=F": _oil_closes(d2026_12_16=78.80, d2026_12_17=80.76)}
    at = datetime(2026, 12, 17, 21, 15, tzinfo=mc.NY)
    monkeypatch.setattr(a.macro, "closes", lambda *_a, **_k: closes)
    monkeypatch.setattr(a.macro, "intraday", lambda *_a, **_k: {
        "CL=F": _half_hours(_oil_bars("2026-12-16=78.34", "2026-12-17=80.91"))})
    monkeypatch.setattr(a.macro, "quote_rows", lambda *_a, **_k: [
        {"symbol": "CL=F", "quoteType": "FUTURE", "regularMarketPrice": 80.76, "regularMarketPreviousClose": 80.91,
         "regularMarketTime": at.timestamp()}])
    for name in ("treasury_curve", "fomc_meetings", "economic_calendar"):
        monkeypatch.setattr(a.macro, name, lambda *_a, **_k: None)
    m = a.daily_brief("growth", news=False)["markets"]
    oil = m["gauges"][0]
    assert oil["symbol"] == "CL=F" and oil["last"] == 80.91 and oil["settle"] is True
    assert oil["change_pct"] == pytest.approx((80.91 / 78.34 - 1) * 100) and oil["extended"]["price"] == 80.76
    assert m["errors"] == {} and m["fetched_at"]
    g = a.market_context()["gauges"][0]
    assert (g["returns"]["1D"], g["extended"]) == (oil["change_pct"], oil["extended"])


def test_breadth_is_never_the_500_largest_when_large_companies_have_no_price(make_argus, monkeypatch):
    """B-309: after a build that lost the first quote batches, breadth covered the next 500 companies."""
    import time

    a = make_argus()
    asked, no_answer = [], set()

    def quote_rows(symbols, fields, *_a):
        if fields == mc.QUOTE_FIELDS:
            return []
        asked.append(symbols)
        return [_row(s, 10, 9, 10, 9, 8, 7, 20, 5) for s in symbols if s not in no_answer]
    monkeypatch.setattr(a.macro, "quote_rows", quote_rows)
    for name in ("closes", "treasury_curve", "fomc_meetings", "economic_calendar"):
        monkeypatch.setattr(a.macro, name, lambda *_a, **_k: None)

    def universe(lost):
        rows = [{"symbol": f"S{i}", "market_cap": None if i in lost else 1e12 - i, "price": None if i in lost else 10.0,
                 "otc": False, "quote_type": "EQUITY"} for i in range(1000)]
        a.screener._mem = {"rows": rows, "prices_failed": [f"S{i}" for i in lost], "prices_ts": time.time(),
                           "fundamentals_ts": time.time(), "fundamentals_at": "x", "fiscal_year": 2025}

    universe(range(400))
    out = a.market_context()
    assert out["breadth"]["stocks"] is None and out["fear_greed"] is None and not asked
    assert "no price for about 400 of the 500 largest" in out["errors"]["breadth"]

    for lost in (range(1000), range(600, 700)):  # none at all; only companies beyond the 500 largest
        universe(lost)
        out = a.market_context()
        assert ("breadth" in out["errors"]) == (len(lost) == 1000)
    assert out["breadth"]["stocks"]["count"] == out["breadth"]["stocks"]["universe"] == 500
    assert out["fear_greed"]["components"][1]["detail"] == "100% of the 500 largest stocks above their 50-day average"

    no_answer.update(f"S{i}" for i in range(100))  # one batch of the breadth quotes themselves (B-298)
    out = a.market_context()
    s, parts = out["breadth"]["stocks"], out["fear_greed"]["components"]
    assert (s["count"], s["universe"], s["pct_above_50d"]) == (400, 500, 100)
    assert "no price for 100 of the 500 largest" in out["errors"]["breadth"]
    assert [("the 400 stocks with a price among the 500 largest" in p["detail"]) for p in parts] == [True, True]

    no_answer.update(f"S{i}" for i in range(300))
    out = a.market_context()
    assert out["breadth"]["stocks"] is None and "only 200 of the 500 largest" in out["errors"]["breadth"]
