"""Earnings reports matched to reported quarters: estimate vs actual (EPS, revenue when known),
beat or miss, and the stock's price reaction across the report.

Sources, best first for each field:
- Finnhub earnings calendar (`earnings` events): EPS and revenue estimate/actual, adjusted basis.
  The free calendar only reaches back a few weeks, but stored rows accumulate from then on.
- Finnhub EPS history (`eps_result`, last 4 quarters): adjusted EPS actual vs estimate.
- SEC 8-Ks with item 2.02 (`results_8k`): the day and time the results came out, no figures. They
  date a report whose provider date passed without a result (see confirm_dates).
- Yahoo earnings dates (`eps_report`): report time and EPS for many years; its reported EPS is
  sometimes GAAP (e.g. a one-time tax charge), so it is flagged `eps_basis: "reported"`.
- SEC diluted EPS: tells when Finnhub's actual is the GAAP figure, not what analysts estimated (see _comparable).

Reaction: a report before the open (or during the day) moves that day's close vs the prior close;
one after the close moves the next session's close vs that day's. Until that session has
closed, the latest price (after-hours/pre-market included) gives a provisional figure.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from itertools import pairwise

from argus.market_calendar import NY
from argus.providers.base import Quote

MATCH_DAYS = 100  # a quarter's report comes within ~100 days of its period end
LATE_DAYS = 45  # a report date this recent that passed without a result is still `next`, flagged awaiting
# How far from a provider's unconfirmed date the company's results may have come out. Provider dates are off
# by days (PAYX: 12-17, reported 12-22). A quarter's other item 2.02 filings are mostly preliminary
# results 10-36 days ahead of the report, so the reach back is short.
CONFIRM_BEFORE_DAYS, CONFIRM_AFTER_DAYS = 5, 14
PERIOD_SLACK_DAYS = 10  # a 52/53-week quarter may end this long after the calendar quarter it stands for
IN_LINE = 0.005  # |actual - estimate| below this (per share) counts as in line
# Two sources' EPS for a quarter are the same figure within the first (rounding, basic vs diluted: HPQ's 0.72
# and 0.71), and different ones beyond the second: at least so much a share, or that part of it.
SAME_EPS, OTHER_EPS = (0.015, 0.01), (0.025, 0.05)


def timing(at: datetime | None, hour: str | None) -> str | None:
    """bmo (before the open), amc (after the close), dmh (during market hours) or None (unknown)."""
    if hour in ("bmo", "amc", "dmh"):
        return hour
    if at is None:
        return None
    t = at.astimezone(NY).time()
    if t == time(0, 0):
        return None
    return "bmo" if t < time(9, 30) else "amc" if t >= time(16, 0) else "dmh"


def verdict(actual: float | None, estimate: float | None, tolerance: float = IN_LINE) -> str | None:
    if actual is None or estimate is None:
        return None
    if abs(actual - estimate) < tolerance:
        return "in_line"
    return "beat" if actual > estimate else "miss"


def surprise_pct(actual: float | None, estimate: float | None) -> float | None:
    if actual is None or estimate is None or estimate == 0:
        return None
    return (actual - estimate) / abs(estimate) * 100


def reaction(report: date, when: str | None, bars: dict[date, tuple[float, float]], today: date,
             quote: Quote | None = None, session: str = "closed") -> dict | None:
    """Price move across a report. `bars` maps trading date -> (open, close).

    Unknown timing spans both possibilities: prior close -> next session's close."""
    sessions = sorted(bars)
    before = [d for d in sessions if d < report]
    if when == "amc":
        base_day = report if report in bars else (before[-1] if before else None)
        after = [d for d in sessions if d > report]
    elif when in ("bmo", "dmh"):
        base_day = before[-1] if before else None
        after = [d for d in sessions if d >= report]
    else:
        base_day = before[-1] if before else None
        after = [d for d in sessions if d > report]
    if base_day is None:
        return None
    base = bars[base_day][1]
    out = {"base_date": base_day.isoformat(), "base_close": base}
    if after:
        day = after[0]
        o, c = bars[day]
        # Today's bar is still moving until the regular session closes.
        provisional = day == today and session in ("pre", "regular")
        return out | {"date": day.isoformat(), "open_pct": (o / base - 1) * 100, "close_pct": (c / base - 1) * 100,
                      "provisional": provisional, "label": "today" if provisional else None}
    # The reacting session hasn't traded yet: use the latest price, after-hours/pre-market included.
    if quote is None or report < today - timedelta(days=4):
        return None
    live = quote.ext_price if quote.ext_price is not None else quote.price
    label = {"pre": "pre-market", "post": "after hours"}.get(quote.ext_session or "", "latest")
    return out | {"date": None, "open_pct": None, "close_pct": (live / base - 1) * 100, "provisional": True,
                  "label": label}


def confirm_dates(rows: list[dict], confirmed: list[dict], today: date) -> list[dict]:
    """One symbol's provider report dates, checked against `confirmed` ([{"date", "hour", "source"}]: when its
    results are known to have come out). A row whose date has come without a result (no actual) moves to
    the confirmed date nearest it, from CONFIRM_BEFORE_DAYS before to CONFIRM_AFTER_DAYS after (the later
    of two as near; Yahoo's report with its EPS ahead of a filing), and is marked `confirmed` with its `date_source`, and `provider_date` if that differs.
    While the date is today only a confirmation dated today counts. Without a match the row stays as it is:
    awaiting. A moved row that lands within 2 days of another report repeats it and is dropped."""
    out: list[dict] = []
    moved: list[dict] = []
    for r in rows:
        d = date.fromisoformat(r["date"])
        near = [] if d > today or has_result(r) else [
            (c["source"] != "yahoo", abs(off), -off, c) for c in confirmed if c["date"] <= today.isoformat()
            for off in [(date.fromisoformat(c["date"]) - d).days]
            if (off == 0 if d == today else -CONFIRM_BEFORE_DAYS <= off <= CONFIRM_AFTER_DAYS)]
        if not near:
            out.append(r)
            continue
        c = min(near, key=lambda x: x[:3])[3]
        # The provider's hour is a guess, but the acceptance time is only the latest the results came out:
        # a filing before the open settles it, one later in the day allows for a release before the open.
        hour = c["hour"] if c["hour"] == "bmo" or (c["hour"] == "dmh" and r.get("hour") != "bmo") \
            else r.get("hour") or c["hour"]
        moved.append(r | {"date": c["date"], "hour": hour, "confirmed": True, "date_source": c["source"]}
                     | ({"provider_date": r["date"]} if c["date"] != r["date"] else {}))
    for r in moved:
        d = date.fromisoformat(r["date"])
        if all(abs((date.fromisoformat(o["date"]) - d).days) > 2 for o in out):
            out.append(r)
    return sorted(out, key=lambda r: r["date"])


def has_result(row: dict) -> bool:
    """Whether a provider's report row (calendar or Yahoo field names) carries an actual figure."""
    return any(row.get(k) is not None for k in ("epsActual", "revenueActual", "eps_actual"))


def _apart(a: float, b: float, limit: tuple[float, float]) -> bool:
    return abs(a - b) > max(limit[0], limit[1] * max(abs(a), abs(b))) + 1e-9


def differs(a: float | None, b: float | None) -> bool:
    """Whether two sources' EPS for one quarter are materially different figures."""
    return a is not None and b is not None and _apart(a, b, OTHER_EPS)


def _comparable(estimate: float | None, actual: float, yahoo: dict, gaap: float | None,
                gaap_estimates: bool) -> tuple[float | None, float, str, bool]:
    """Finnhub's (estimate, actual) on one basis, as (estimate, actual, basis, whether they're Yahoo's instead).

    Finnhub's actual is at times the GAAP figure beside an estimate that leaves one-time items out (LNG:
    5.65 with derivative gains vs 4.31, B-269). It is when it equals SEC's `gaap` while Yahoo has a materially
    different actual, and then Yahoo's estimate and actual are the pair to compare. The other way round
    (META: Yahoo has the GAAP figure) Finnhub's stands, and so it does without SEC's to tell. With
    `gaap_estimates` (REITs, whose adjusted measure is FFO) the GAAP figure is the one to compare. A GAAP
    figure Yahoo doesn't back as the adjusted one too is labelled "reported"."""
    if gaap is None or _apart(actual, gaap, SAME_EPS):
        return estimate, actual, "adjusted", False
    ye, ya = yahoo.get("eps_estimate"), yahoo.get("eps_actual")
    if not gaap_estimates and ye is not None and differs(ya, actual):
        return ye, ya, "adjusted", True
    agreed = not gaap_estimates and ya is not None and not _apart(ya, actual, SAME_EPS)
    return estimate, actual, "adjusted" if agreed else "reported", False


def _pair_results(reports: dict[date, dict], results: dict[date, dict],
                  periods: set[date] | None = None) -> dict[date, dict]:
    """Finnhub EPS results by report date, each used once. A result's `period` is the end of the calendar
    quarter its fiscal quarter ends in, so distance alone can't place it: 03-31 is NVDA's quarter ended
    Jan 25, reported Feb 25, but not LNG's, whose Feb 26 report is for Dec 31 (B-268). With the fiscal quarter
    ends (`periods`) a result goes to the first report within MATCH_DAYS after its own, one known to have
    happened first. Without them the closest pairs go first, from 100 days before a report to 45 after it.
    Never to a calendar row Finnhub labels as another quarter: that report's result isn't in yet."""
    def other_quarter(r: date, p: date) -> bool:
        a, b = reports[r].get("calendar") or {}, results[p]
        return any(a.get(k) and b.get(k) and a[k] != b[k] for k in ("quarter", "year"))
    if periods:
        ends = {p: _fiscal_end(p, periods) for p in results}
        pairs = sorted((not _confirmed(reports[r]), (r - q).days, r, p) for r in reports for p, q in ends.items()
                       if q and q < r <= q + timedelta(days=MATCH_DAYS) and not other_quarter(r, p))
    else:
        pairs = sorted((False, abs((p - r).days), r, p) for r in reports for p in results
                       if -100 <= (p - r).days <= 45 and not other_quarter(r, p))
    out: dict[date, dict] = {}
    taken: set[date] = set()
    for *_, r, p in pairs:
        if r not in out and p not in taken:
            out[r] = results[p]
            taken.add(p)
    return out


def _fiscal_end(period: date, periods: set[date]) -> date | None:
    """The fiscal quarter end behind a Finnhub `period`: the last one up to it, or a few days past it for
    52/53-week years (Jan 3). Carried on from the last filed one before it when that quarter isn't filed
    yet; None when it is older than all of them."""
    limit = period + timedelta(days=PERIOD_SLACK_DAYS)
    q = max((p for p in periods if p <= limit), default=None)
    while q and (after := _next_quarter(q)) <= limit:
        q = after
    return q


def build(periods: list[str], yahoo: list[dict], calendar: list[dict], results: list[dict],
          bars: dict[date, tuple[float, float]], today: date, quote: Quote | None = None,
          session: str = "closed", estimated: bool = False, gaap: dict[str, float] | None = None,
          gaap_estimates: bool = False) -> dict:
    """Match reports to quarter ends (`periods`, ISO dates; `estimated` when guessed from the report
    dates, not filed) and describe each.

    yahoo: [{"date", "hour", "eps_estimate", "eps_actual"}]; calendar: earnings events (Finnhub field
    names); results: Finnhub EPS history ({"period", "epsActual", "epsEstimate"}); gaap: SEC diluted EPS by
    quarter end, in dollars, and whether analysts estimate that (`gaap_estimates`), see _comparable. Returns
    {"reports": [one per matched period, newest first], "next": the next scheduled report or None}."""
    reports: dict[date, dict] = {}
    for r in yahoo:
        d = date.fromisoformat(r["date"])
        reports[d] = {"date": d, "hour": r.get("hour"), "yahoo": r}
    for e in calendar:
        d = date.fromisoformat(e["date"])
        # The same report may sit a day apart in the two sources (time zones, late filings).
        same = next((k for k in reports if abs((k - d).days) <= 2), None)
        if same is None:
            reports[d] = {"date": d, "hour": e.get("hour"), "calendar": e}
        elif e.get("confirmed") and not _confirmed(reports[same]):  # Yahoo's date is the provider's guess
            rep = reports.pop(same)
            reports[d] = rep | {"date": d, "hour": e.get("hour") or rep["hour"], "calendar": e}
        else:
            reports[same]["calendar"] = e
            reports[same]["hour"] = e.get("hour") or reports[same]["hour"]
    by_period = {date.fromisoformat(r["period"]): r for r in results if r.get("period")}
    ends = {date.fromisoformat(x) for x in periods}
    paired = _pair_results({d: r for d, r in reports.items() if d <= today}, by_period, None if estimated else ends)

    out = []
    for p in sorted(_quarters(ends, reports, paired, today), reverse=True):
        due = sorted(d for d in reports if p < d <= p + timedelta(days=MATCH_DAYS) and d <= today)
        if not due:
            continue
        # A date alone isn't a report (B-259): without a result or a filing, it's the one confirmed soon after, if any.
        d = next((d for d in due if (_confirmed(reports[d]) or d in paired)
                  and (d - due[0]).days <= CONFIRM_AFTER_DAYS), None)
        if d is None:
            continue
        rep = reports[d]
        cal, yh = rep.get("calendar") or {}, rep.get("yahoo") or {}
        fin = paired.get(rep["date"], {})
        if cal.get("epsActual") is not None:
            eps_est, eps_act, basis = cal.get("epsEstimate"), cal["epsActual"], "adjusted"
        elif fin.get("epsActual") is not None:
            eps_est, eps_act, basis = fin.get("epsEstimate"), fin["epsActual"], "adjusted"
        else:
            eps_est, eps_act, basis = yh.get("eps_estimate"), yh.get("eps_actual"), "reported"
        replaced = None
        if eps_act is None:
            basis = None
        elif basis == "adjusted":
            finnhub = {"source": "finnhub", "estimate": eps_est, "actual": eps_act}
            eps_est, eps_act, basis, swapped = _comparable(eps_est, eps_act, yh, (gaap or {}).get(p.isoformat()), gaap_estimates)
            replaced = finnhub if swapped else None
        rev_est, rev_act = cal.get("revenueEstimate"), cal.get("revenueActual")
        when = timing(None, rep.get("hour"))
        out.append({
            "period_end": p.isoformat(), "report_date": rep["date"].isoformat(), "timing": when,
            "eps_estimate": eps_est, "eps_actual": eps_act, "eps_basis": basis,
            "eps_surprise_pct": surprise_pct(eps_act, eps_est), "eps_result": verdict(eps_act, eps_est),
            "revenue_estimate": rev_est, "revenue_actual": rev_act,
            "revenue_surprise_pct": surprise_pct(rev_act, rev_est),
            # Revenue is "in line" within 0.1% of the estimate.
            "revenue_result": verdict(rev_act, rev_est, abs(rev_est) * 0.001 if rev_est else IN_LINE),
            "reaction": reaction(rep["date"], when, bars, today, quote, session),
        } | ({"eps_replaced": replaced} if replaced else {}))

    # A report date that passed without a result (none in the calendar, Yahoo or Finnhub's history) after
    # the last one that has one is still the next report: late, or the date was wrong (B-254).
    done = [d for d in reports if d <= today and (_confirmed(reports[d]) or d in paired)]
    late = sorted(d for d in reports if today - timedelta(days=LATE_DAYS) < d < today and d not in done
                  and all(d > x for x in done))
    upcoming = late + sorted(d for d in reports if d >= today and not (d == today and _confirmed(reports[d])))
    nxt = None
    if upcoming:
        rep = reports[upcoming[0]]
        cal, yh = rep.get("calendar") or {}, rep.get("yahoo") or {}
        nxt = {"date": rep["date"].isoformat(), "timing": timing(None, rep.get("hour")),
               "eps_estimate": cal.get("epsEstimate") if cal.get("epsEstimate") is not None else yh.get("eps_estimate"),
               "revenue_estimate": cal.get("revenueEstimate")}
        if rep["date"] < today:
            nxt["status"] = "awaiting"
    return {"reports": out, "next": nxt}


def _next_quarter(p: date) -> date:
    """The quarter end after `p`: a month end three months on, or 13 weeks on for 52/53-week years."""
    if (p + timedelta(days=1)).day != 1:
        return p + timedelta(weeks=13)
    y, m = divmod(p.month + 3, 12)  # the 1st of the month after the target, minus a day
    return date(p.year + y, m + 1, 1) - timedelta(days=1)


def _quarters(periods: set[date], reports: dict[date, dict], paired: dict[date, dict], today: date) -> set[date]:
    """SEC quarter ends plus the ones the filings don't show yet. The 10-Q comes weeks after the
    earnings release (ABBV reported Q3 on Oct 30, filed later), and some filers' quarterly facts have
    holes; a quarter whose report is out is listed either way, so /api/earnings matches the calendar."""
    if not periods:
        return periods
    out = set(periods)
    known = sorted(periods)
    for a, b in pairwise(known):  # holes between filed quarters
        p = _next_quarter(a)
        while p < b - timedelta(days=45):
            out.add(p)
            p = _next_quarter(p)
    last = known[-1]
    taken = min((d for d in reports if last < d <= min(today, last + timedelta(days=MATCH_DAYS))), default=None)
    if taken is None:
        return out
    p = last
    for d in sorted(d for d in reports if taken < d <= today and (_confirmed(reports[d]) or d in paired)):
        nxt = _next_quarter(p)
        if d <= nxt:  # not a later quarter's report
            continue
        if d > nxt + timedelta(days=MATCH_DAYS):
            break
        p = nxt
        out.add(p)
    return out


def _confirmed(rep: dict) -> bool:
    """Whether a report is known to have happened: a source has its actual, or a filing dates it."""
    return any(has_result(r) or r.get("confirmed") for r in (rep.get("calendar") or {}, rep.get("yahoo") or {}))
