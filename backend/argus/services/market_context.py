"""Market context: the big gauges (indices, volatility, rates, USD/JPY, oil, gold, bitcoin), a fear &
greed meter, a sector heatmap, market breadth, the Treasury yield curve and the US economic calendar.

Breadth counts the 500 largest US-listed stocks (from the screener's universe, close to the S&P 500):
advancers vs decliners, above/below the 50- and 200-day averages, new 52-week highs and lows. Proxies
sit beside it: equal- vs cap-weighted S&P (RSP vs SPY), small vs large caps (IWM vs SPY), sectors
above their averages.

Fear & greed follows CNN's recipe with free data: seven readings, each scored 0 (fear) to 100 (greed),
averaged. Readings with a history are scored by where today falls in the last year (a percentile);
the two that come from today's breadth snapshot are shares (highs among highs + lows, stocks above
their 50-day average). CNN's put/call ratio is replaced by the VIX term structure (VIX ÷ VIX3M).
"""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from argus.market_calendar import market_status, session_before, session_date, sessions_between
from argus.services.dividends import add_months

NY, LONDON = ZoneInfo("America/New_York"), ZoneInfo("Europe/London")
GAUGES = [
    # Index levels, not the ETFs that track them (SPY, QQQ, IWM still feed the breadth gauges)
    ("^GSPC", "S&P 500", "level"), ("^NDX", "Nasdaq 100", "level"), ("^RUT", "Russell 2000", "level"),
    ("^VIX", "VIX (volatility)", "level"), ("^TNX", "10-year yield", "yield"), ("JPY=X", "USD/JPY", "level"),
    ("CL=F", "WTI crude oil", "$"), ("GC=F", "Gold", "$"), ("BTC-USD", "Bitcoin", "$"),
]
GAUGE_SYMBOLS = {s for s, *_ in GAUGES}
SECTORS = [("XLK", "Technology"), ("XLC", "Communication Services"), ("XLY", "Consumer Discretionary"),
           ("XLF", "Financials"), ("XLV", "Health Care"), ("XLI", "Industrials"), ("XLE", "Energy"),
           ("XLB", "Materials"), ("XLU", "Utilities"), ("XLP", "Consumer Staples"), ("XLRE", "Real Estate")]
BREADTH = ["RSP", "SPY", "IWM"]
FEAR_GREED = ["^VIX3M", "TLT", "HYG", "LQD"]  # with ^GSPC, ^VIX, SPY from the lists above
ALL_SYMBOLS = sorted({s for s, *_ in GAUGES} | {s for s, _ in SECTORS} | set(BREADTH) | set(FEAR_GREED))
HISTORY = "2y"  # a year of 125-day averages to rank today's reading against
BREADTH_UNIVERSE = 500
# Fields for the breadth snapshot (Yahoo's batch quote)
BREADTH_FIELDS = ("regularMarketPrice,regularMarketPreviousClose,regularMarketDayHigh,regularMarketDayLow,"
                  "fiftyDayAverage,twoHundredDayAverage,fiftyTwoWeekHigh,fiftyTwoWeekLow,regularMarketTime")
# The gauges' last price and previous close (Yahoo's batch quote). Daily bars alone go wrong for "1D":
# Yahoo sometimes returns a null close for a past session, and for futures, FX and crypto the bar for
# "today" holds the overnight price while the settle it moved from is gone.
QUOTE_FIELDS = "regularMarketPrice,regularMarketPreviousClose,regularMarketTime,quoteType"
# The futures gauges' settle times (New York): NYMEX crude at 2:30 pm, COMEX gold at 1:30 pm. Their daily
# bars don't hold the settle (the session's bar takes the overnight price, B-016), so each session's settle
# is read from 30-minute bars: the close of the bar ending at the settle time.
SETTLES = {"CL=F": time(14, 30), "GC=F": time(13, 30)}
SETTLE_BARS = ("10d", "30m")
SETTLE_BAR = timedelta(minutes=30)
LIVE_FROM = time(9, 30)  # from the US open to the settle a futures quote is the session's live price
# The seven fear & greed readings; while any is missing the score is flagged partial and gets no rating,
# since the missing ones (usually today's breadth, before the screener's universe is built) can move it a lot.
FG_COMPONENTS = {"momentum": "Market momentum", "strength": "Price strength", "breadth": "Price breadth",
                 "volatility": "Volatility", "term": "Volatility term structure",
                 "safe_haven": "Safe-haven demand", "junk": "Junk bond demand"}
# Breadth over the largest stocks says it's incomplete once more than this share of them has no price, and
# isn't given at all below MIN_BREADTH_SHARE (B-309).
MAX_BREADTH_GAP = 0.05
MIN_BREADTH_SHARE = 0.5
# Price strength reaches 0 or 100 when net new highs (highs minus lows) are this share of the universe.
STRENGTH_FULL = 0.10
FG_LABELS = [(25, "Extreme fear"), (45, "Fear"), (55, "Neutral"), (75, "Greed"), (101, "Extreme greed")]

PERIODS = ["1D", "1W", "1M", "3M", "YTD", "1Y"]
# Releases that move markets, matched as whole words. Fed speakers are left out except the Chair.
# Nasdaq calls the minutes "FOMC Meeting Minutes"; other feeds say "FOMC Minutes".
MAJOR = re.compile(r"\b(CPI|PPI|Nonfarm Payrolls|Unemployment Rate|GDP|PCE|Retail Sales|ISM|JOLTS|"
                   r"Michigan Consumer Sentiment|Initial Jobless Claims|Fed Chair|Powell|FOMC (Statement|(Meeting )?Minutes|"
                   r"Economic Projections)|Fed Interest Rate Decision|Durable Goods|Housing Starts|"
                   r"Consumer Confidence|Average Hourly Earnings|Industrial Production|Employment Cost Index)\b", re.I)
SPEAKER = re.compile(r"\bSpeaks\b", re.I)
NOISE = re.compile(r"n\.s\.a|Cleveland", re.I)  # unadjusted and alternative variants
LEVEL = re.compile(r"\bIndex\b", re.I)  # mostly raw index levels ("CPI Index, s.a" 336.30)...
# ...except these, which are reported as % changes: the Fed's PCE gauge (m/m, y/y), ECI and the GDP deflator.
KEEP = re.compile(r"\b(PCE Price Index|Employment Cost Index|GDP Price Index)\b", re.I)
# The GDP report's price figures are quarterly annualized, unlike the monthly PCE release's.
QOQ_ANN = re.compile(r"^((Core )?PCE Prices|GDP Price Index)$", re.I)
CURVE_TENORS = ["1 Mo", "3 Mo", "6 Mo", "1 Yr", "2 Yr", "3 Yr", "5 Yr", "7 Yr", "10 Yr", "20 Yr", "30 Yr"]


def _noise(name: str) -> bool:
    return bool(NOISE.search(name) or (LEVEL.search(name) and not KEEP.search(name)))


def _label(e: dict) -> dict:
    name = (e["event"] or "").strip()
    return {**e, "event": f"{name} (QoQ ann.)"} if QOQ_ANN.match(name) else e


def _weekday(d: date, step: int) -> date:
    while d.weekday() >= 5:
        d += timedelta(days=step)
    return d


def quote_sessions(row: dict) -> tuple[date, date] | None:
    """The session a quote's price belongs to and the one before it, whose close is the quote's
    previous close. Stocks, ETFs and indices follow the NYSE calendar; futures trade from 6 pm New
    York time for the next day's session; FX follows Yahoo's London day; crypto trades every day."""
    t = row.get("regularMarketTime")
    if not isinstance(t, (int, float)):
        return None
    ts = datetime.fromtimestamp(t, UTC)
    kind = row.get("quoteType")
    if kind == "CRYPTOCURRENCY":
        return ts.date(), ts.date() - timedelta(days=1)
    if kind in ("FUTURE", "CURRENCY"):
        if kind == "FUTURE":
            local = ts.astimezone(NY)
            d = local.date() + timedelta(days=local.hour >= 18)
        else:
            d = ts.astimezone(LONDON).date()
        d = _weekday(d, 1)
        return d, _weekday(d - timedelta(days=1), -1)
    d = session_date(ts)
    before = sessions_between(d - timedelta(days=10), d - timedelta(days=1))
    return (d, before[-1]) if before else None


OFF_CALENDAR = ("FUTURE", "CURRENCY", "CRYPTOCURRENCY")  # quote types that trade outside NYSE sessions


def nyse_calendar(symbol: str) -> bool:
    """Stocks, ETFs and indices follow the NYSE calendar; futures, FX and crypto don't."""
    return not symbol.endswith(("=F", "=X", "-USD"))


def session_closes(closes: dict[date, float]) -> dict[date, float]:
    """Only the bars dated on NYSE sessions. Cboe's global trading hours give ^VIX a bar on days the
    stock market is shut (Thanksgiving), which would pass for a session and its close (B-204)."""
    if not closes:
        return closes
    days = set(sessions_between(min(closes), max(closes)))
    return {d: v for d, v in closes.items() if d in days}


def with_quote(closes: dict[date, float], row: dict | None, raw: dict[date, float] | None = None,
               now: datetime | None = None) -> dict[date, float]:
    """Daily closes ending with the quote: its price on its session and its previous close on the
    session before, replacing whatever the bars hold there (or fill in when a bar is missing).
    `raw` is the bars before dropping non-session days (session_closes)."""
    price = _num((row or {}).get("regularMarketPrice"))
    t = (row or {}).get("regularMarketTime")
    day = datetime.fromtimestamp(t, UTC).astimezone(NY).date() if isinstance(t, (int, float)) else None
    if price and day and row.get("quoteType") not in OFF_CALENDAR and not sessions_between(day, day):
        # An index quote stamped on a weekend or NYSE holiday is off-session trading (^VIX on Cboe's
        # global hours), not that day's close nor the last session's: the bars stand (B-204).
        return closes
    sessions = quote_sessions(row) if price else None
    if not sessions or (closes and sessions[0] < max(closes) - timedelta(days=5)):  # a stale quote
        return closes
    d, before = sessions
    out = {k: v for k, v in closes.items() if k <= before}
    prev = _num(row.get("regularMarketPreviousClose"))
    if prev and any(before < k < d for k in raw or ()):
        # The quote's previous close is an off-session bar's (^VIX's Thanksgiving close on Black
        # Friday), not the last session's: that session's own bar stands (B-210).
        prev = None
    if prev and row.get("quoteType") not in OFF_CALENDAR and before in closes and _stale(prev, closes, before):
        # The quote's previous close is an older session's close (Yahoo left ^GSPC's at 12-14 on
        # 12-16) while the bars hold the session before: that session's own bar stands (B-066).
        prev = None
    if prev and row.get("quoteType") not in OFF_CALENDAR and own_close(prev, price, closes, d, before, now):
        prev = None  # the quote's previous close is its own session's: the prior session's bar stands (B-287)
    if prev:
        out[before] = prev
    out[d] = price
    return out


def settles(bars: list[tuple[datetime, float]], settle: time, now: datetime) -> dict[date, float]:
    """Each day's settle from 30-minute bars (start time, close): the close of the last bar ending by
    the settle time in the two hours before it, once that time has passed. A day without such a bar (a
    holiday) has no settle."""
    out: dict[date, float] = {}
    for ts, v in sorted(bars):
        local = ts.astimezone(NY)
        at = datetime.combine(local.date(), settle, NY)
        if at - timedelta(hours=2) <= local <= at - SETTLE_BAR and now >= at and _num(v):
            out[local.date()] = v
    return out


def futures_closes(closes: dict[date, float], settled: dict[date, float], row: dict | None,
                   settle: time) -> tuple[dict[date, float], dict]:
    """A futures gauge's daily settles, and the time of its last figure (`as_of_time`, `settle` when it is
    a settle) with the extended price (B-016).
    The series is the settles (`settles`) after the older daily bars, with the quote's previous close as
    the settle it names (Yahoo's official one). The quote joins the series only while it is the session's
    live price (US hours, before its settle); after the settle, overnight and on days off it is the
    extended price, kept apart and labelled, so 1D stays the last session's settle-to-settle move."""
    price = _num((row or {}).get("regularMarketPrice"))
    sessions = quote_sessions(row) if price else None
    c = {d: v for d, v in closes.items() if d < min(settled)} | settled if settled else dict(closes)
    if sessions and c and sessions[0] < max(c) - timedelta(days=5):  # a stale quote
        sessions = None
    if sessions:
        d, before = sessions
        if not settled:  # the bars after the quote's previous session hold overnight prices, not settles
            c = {k: v for k, v in c.items() if k <= before}
        prev = _num(row.get("regularMarketPreviousClose"))
        if prev and (before in c or before >= max(c, default=before)):
            c[before] = prev
    if not c:
        return c, {"as_of_time": None, "settle": False, "extended": None}
    last = max(c)
    meta = {"as_of_time": datetime.combine(last, settle, NY).isoformat(), "settle": True, "extended": None}
    if not sessions:
        return c, meta
    ts = datetime.fromtimestamp(row["regularMarketTime"], UTC).astimezone(NY)
    d = sessions[0]
    if ts <= datetime.combine(last, settle, NY) or d < last:
        return c, meta
    if d > last and ts.date() == d and LIVE_FROM <= ts.time() < settle:
        c[d] = price
        return c, meta | {"as_of_time": ts.isoformat(), "settle": False}
    after_settle = ts.date() == last and ts.time() < time(18)
    meta["extended"] = {"label": "after settle" if after_settle else "overnight", "price": price, "at": ts.isoformat(),
                        "session": d.isoformat(), "change": price - c[last], "change_pct": (price / c[last] - 1) * 100}
    return c, meta


def _quote_time(row: dict | None, last: date) -> str | None:
    """The quote's time when its price is the gauge's last figure (its session is the series' last day)."""
    sessions = quote_sessions(row) if row and _num(row.get("regularMarketPrice")) else None
    if not sessions or sessions[0] != last:
        return None
    ts = datetime.fromtimestamp(row["regularMarketTime"], UTC).astimezone(NY)
    if row.get("quoteType") not in OFF_CALENDAR and not sessions_between(ts.date(), ts.date()):
        return None  # off-session trading (^VIX on Thanksgiving): the figure is the bar's, not the quote's
    return ts.isoformat()


def _same(a: float, b: float, tol: float = 1e-4) -> bool:
    return abs(a / b - 1) <= tol


def own_close(prev: float, price: float, closes: dict[date, float], d: date, before: date,
              now: datetime | None = None) -> bool:
    """Whether a quote's previous close is the close of its own session `d` rather than of the session
    `before` (Yahoo moved ^VIX's on after the 12-24 close, so a 5.5% fall read 0.00%, B-287).
    Only once `d` has closed: until then an unmoved price is just that. A truly unchanged day has the same
    close in `before`'s bar, so nothing is wrong. A bar that repeats the one before it may be carried
    forward rather than settled, so it doesn't outweigh the quote. An off-session price (^VIX overnight or on
    a holiday) differs from its previous close, which is then rightly the last session's."""
    if not _same(prev, price) or before not in closes or _same(prev, closes[before]):
        return False
    earlier = [k for k in closes if k < before]
    if earlier and _same(closes[before], closes[max(earlier)]):
        return False
    return date.fromisoformat(market_status(now)["last_session"]) >= d


def _stale(prev: float, closes: dict[date, float], before: date) -> bool:
    """Whether a quote's previous close is an earlier session's close rather than `before`'s: it
    matches one of the last few bars before `before` and not `before`'s own bar."""
    earlier = sorted(d for d in closes if d < before)[-3:]
    return not _same(closes[before], prev) and any(_same(closes[d], prev) for d in earlier)


def _base(closes: dict[date, float], target: date) -> float | None:
    days = [d for d in closes if d <= target]
    return closes[max(days)] if days else None


def period_returns(closes: dict[date, float]) -> dict[str, float | None]:
    """Returns to the latest close for each period (price only)."""
    if len(closes) < 2:
        return {p: None for p in PERIODS}
    days = sorted(closes)
    last_d, last = days[-1], closes[days[-1]]
    bases = {
        "1D": closes[days[-2]],
        "1W": _base(closes, last_d - timedelta(days=7)),
        "1M": _base(closes, add_months(last_d, -1)),
        "3M": _base(closes, add_months(last_d, -3)),
        "YTD": _base(closes, date(last_d.year - 1, 12, 31)),
        "1Y": _base(closes, add_months(last_d, -12)),
    }
    return {p: ((last / b - 1) * 100 if b else None) for p, b in bases.items()}


def sma(closes: dict[date, float], n: int) -> float | None:
    vals = [closes[d] for d in sorted(closes)][-n:]
    return sum(vals) / n if len(vals) == n else None


def _num(v) -> float | None:
    return float(v) if isinstance(v, (int, float)) and v == v and v > 0 else None


def breadth_gap(missing: int, universe: int) -> bool:
    """Whether so many of the largest stocks have no price that breadth isn't theirs any more."""
    return missing > universe * MAX_BREADTH_GAP


def stock_breadth(rows: list[dict], universe: int | None = None) -> dict | None:
    """Counts over Yahoo quote rows (largest company first), of the `universe` stocks asked for. A new 52-week high is a session high at
    the 52-week high; the averages are Yahoo's 50- and 200-day averages of the close."""
    n = adv = dec = 0
    above = {50: 0, 200: 0}
    have = {50: 0, 200: 0}
    highs, lows, seen = [], [], 0
    last_t = None
    for r in rows:
        price, prev = _num(r.get("regularMarketPrice")), _num(r.get("regularMarketPreviousClose"))
        if not price:
            continue
        n += 1
        if prev:
            adv += price > prev
            dec += price < prev
        for days, key in ((50, "fiftyDayAverage"), (200, "twoHundredDayAverage")):
            avg = _num(r.get(key))
            if avg:
                have[days] += 1
                above[days] += price > avg
        hi52, lo52 = _num(r.get("fiftyTwoWeekHigh")), _num(r.get("fiftyTwoWeekLow"))
        day_hi, day_lo = _num(r.get("regularMarketDayHigh")) or price, _num(r.get("regularMarketDayLow")) or price
        if hi52 and lo52:
            seen += 1
            if day_hi >= hi52 * 0.9995:
                highs.append(r["symbol"])
            elif day_lo <= lo52 * 1.0005:
                lows.append(r["symbol"])
        t = r.get("regularMarketTime")
        if isinstance(t, (int, float)) and (last_t is None or t > last_t):
            last_t = t
    if not n:
        return None
    share = lambda k, of: k / of * 100 if of else None  # noqa: E731
    return {
        "count": n, "universe": universe or n,
        "as_of": datetime.fromtimestamp(last_t, UTC).isoformat() if last_t else None,
        "advancers": adv, "decliners": dec, "unchanged": n - adv - dec,
        "above_50d": above[50], "below_50d": have[50] - above[50], "pct_above_50d": share(above[50], have[50]),
        "above_200d": above[200], "below_200d": have[200] - above[200], "pct_above_200d": share(above[200], have[200]),
        "new_highs": len(highs), "new_lows": len(lows),
        "pct_new_highs": share(len(highs), seen), "pct_new_lows": share(len(lows), seen),
        "highs": highs[:12], "lows": lows[:12],
    }


def _series(c: dict[date, float]) -> tuple[list[date], list[float]]:
    days = sorted(c)
    return days, [c[d] for d in days]


def _rank(values: list[float], window: int = 252) -> float | None:
    """Where the last value falls among the last `window` (0-100, ties count half)."""
    hist = values[-window:]
    if len(hist) < 60:
        return None
    cur = hist[-1]
    return (sum(v < cur for v in hist) + 0.5 * sum(v == cur for v in hist)) / len(hist) * 100


def _ratio_series(a: dict[date, float], b: dict[date, float]) -> list[float]:
    return [a[d] / b[d] for d in sorted(a.keys() & b.keys()) if b[d]]


def _vs_average(values: list[float], n: int) -> list[float]:
    """Each close vs its own trailing n-day average (as a ratio minus one)."""
    out, run = [], sum(values[:n - 1]) if len(values) >= n else 0.0
    for i in range(n - 1, len(values)):
        run += values[i]
        out.append(values[i] / (run / n) - 1)
        run -= values[i - n + 1]
    return out


def _spread_20d(a: dict[date, float], b: dict[date, float]) -> list[float]:
    """20-day return of a minus 20-day return of b, in percentage points, over their shared days."""
    days = sorted(a.keys() & b.keys())
    return [((a[d] / a[p] - 1) - (b[d] / b[p] - 1)) * 100 for p, d in zip(days, days[20:]) if a[p] and b[p]]


def fg_label(score: float) -> str:
    return next(label for top, label in FG_LABELS if score < top)


def _largest(breadth: dict) -> str:
    """Which stocks the counts cover: the largest ones asked for, less those without a price."""
    n, of = breadth["count"], breadth.get("universe") or breadth["count"]
    return f"the {n} largest stocks" if n >= of else f"the {n} stocks with a price among the {of} largest"


def fear_greed(closes: dict[str, dict[date, float]], breadth: dict | None) -> dict | None:
    parts: list[dict] = []

    def add(key, score, detail):
        if score is not None:
            parts.append({"key": key, "label": FG_COMPONENTS[key], "score": round(score, 1), "detail": detail})

    spx = closes.get("^GSPC") or {}
    if spx:
        dev = _vs_average(_series(spx)[1], 125)
        if dev:
            add("momentum", _rank(dev),
                f"S&P 500 {abs(dev[-1]) * 100:.1f}% {'above' if dev[-1] >= 0 else 'below'} its 125-day average")
    if breadth and breadth.get("count"):
        # Net new highs as a share of the universe: 50 when they balance, 0 or 100 once the net reaches
        # STRENGTH_FULL of the stocks. A plain highs ÷ (highs + lows) hit 100 whenever there were no lows.
        h, lo, n = breadth["new_highs"], breadth["new_lows"], breadth["count"]
        net = (h - lo) / n
        add("strength", min(100.0, max(0.0, 50 + 50 * net / STRENGTH_FULL)),
            f"{h} new 52-week highs vs {lo} new lows (net {'+' if net >= 0 else '−'}{abs(net) * 100:.1f}% of "
            f"{n if n >= (breadth.get('universe') or n) else _largest(breadth)})")
    if breadth and breadth["pct_above_50d"] is not None:
        add("breadth", breadth["pct_above_50d"],
            f"{breadth['pct_above_50d']:.0f}% of {_largest(breadth)} above their 50-day average")
    vix = closes.get("^VIX") or {}
    if vix:
        dev = _vs_average(_series(vix)[1], 50)
        r = _rank(dev)
        if r is not None:
            add("volatility", 100 - r,
                f"VIX {_series(vix)[1][-1]:.1f}, {abs(dev[-1]) * 100:.0f}% {'above' if dev[-1] >= 0 else 'below'} its 50-day average")
    term = _ratio_series(vix, closes.get("^VIX3M") or {})
    r = _rank(term)
    if r is not None:
        add("term", 100 - r,
            f"VIX ÷ 3-month VIX {term[-1]:.2f}" + (" (inverted: near-term fear)" if term[-1] > 1 else ""))
    for key, a, b, what in (("safe_haven", "SPY", "TLT", "Stocks vs Treasuries"),
                            ("junk", "HYG", "LQD", "Junk vs investment-grade bonds")):
        sp = _spread_20d(closes.get(a) or {}, closes.get(b) or {})
        r = _rank(sp)
        if r is not None:
            add(key, r, f"{what} {'+' if sp[-1] >= 0 else '−'}{abs(sp[-1]):.1f} pp over 20 days")
    if not parts:
        return None
    score = sum(p["score"] for p in parts) / len(parts)
    for p in parts:
        p["rating"] = fg_label(p["score"])
    have = {p["key"] for p in parts}
    missing = [label for key, label in FG_COMPONENTS.items() if key not in have]
    return {"score": round(score, 1), "rating": None if missing else fg_label(score), "components": parts,
            "components_used": len(parts), "components_total": len(FG_COMPONENTS), "partial": bool(missing),
            "missing": missing}


def major_releases(events: list[dict]) -> list[dict]:
    """The releases that move markets (MAJOR; of the Fed's speakers only the Chair), once each.
    Expects rows already cleared of noise and labeled (`_noise`, `_label`)."""
    seen, out = set(), []
    for e in events:
        name = e["event"] or ""
        if not MAJOR.search(name) or (SPEAKER.search(name) and not re.search(r"Powell|Fed Chair", name)):
            continue
        key = (e["date"], e["time_et"], name, e["consensus"], e["previous"])
        if key not in seen:  # Nasdaq lists some releases twice
            seen.add(key)
            out.append(e)
    return out


RATE_DECISION = re.compile(r"^Fed Interest Rate Decision$", re.I)
MACRO_DECISION_DAYS = 7  # the brief names an FOMC decision this many days after it
MACRO_SESSIONS_AHEAD = 2  # and the major releases on the next two trading days (today's until its close)


def _rate(v: str | None) -> float | None:
    m = re.fullmatch(r"\s*(-?\d+(?:\.\d+)?)\s*%\s*", v or "")
    return float(m[1]) if m else None


def _figure(v: str | None) -> tuple[float, str] | None:
    """A calendar figure as (number, unit): "-0.1%" -> (-0.1, "%"), "193K" -> (193.0, "K"), "55.7" -> (55.7, "")."""
    m = re.fullmatch(r"\s*([-+\u2212]?\d+(?:\.\d+)?)\s*(%|[KMBT])?\s*", v or "")
    return (float(m[1].replace("\u2212", "-")), m[2] or "") if m else None


def surprise(actual: str | None, consensus: str | None) -> str | None:
    """"in line", "above" or "below": a print against its consensus; None when either is missing or
    they aren't comparable (different units)."""
    a, c = _figure(actual), _figure(consensus)
    if a is None or c is None or a[1] != c[1]:
        return None
    return "in line" if abs(a[0] - c[0]) < 1e-9 else "above" if a[0] > c[0] else "below"


def _verdict(words: list[str | None]) -> str | None:
    """One word for a release's figures (Nasdaq's m/m and y/y rows): their common word, else "mixed"."""
    known = {w for w in words if w}
    if not known:
        return None
    if len(known) == 1:
        return known.pop()
    return "mixed" if {"above", "below"} <= known else (known - {"in line"}).pop()


def _grouped(rows: list[dict]) -> dict[tuple, list[dict]]:
    # One entry per release and time; Nasdaq gives m/m and y/y rows the same name, so their figures are
    # listed side by side rather than guessed at.
    groups: dict[tuple, list[dict]] = {}
    for e in rows:
        groups.setdefault((e["date"], e["time_et"], e["event"]), []).append(e)
    return groups


def macro_brief(events: list[dict] | None, now: datetime) -> dict:
    """The brief's macro section (B-038), from the curated calendar's rows: the FOMC rate decision of
    the last MACRO_DECISION_DAYS days (actual vs previous); `released`, the major releases that printed
    in the last completed session or so far today (at most two sessions, the brief's lookback) with
    actual against consensus and an in line / above / below word (B-242); `upcoming`, those still
    without an actual on the next MACRO_SESSIONS_AHEAD trading days with their ET time and consensus
    (today counts until its 4 pm close, so the evening brief looks at tomorrow); and `lines`, what every
    surface shows. "No major releases through ..." needs rows, of any kind, on every one of those trading days:
    Nasdaq lists something on each, so a day without any is a gap in the feed, and `lines` names it (B-266)."""
    now = now.astimezone(NY)
    today = now.date()
    rows = [_label(e) for e in events or [] if not _noise(e.get("event") or "")]
    decision = None
    since = (today - timedelta(days=MACRO_DECISION_DAYS)).isoformat()
    for e in rows:
        if RATE_DECISION.match(e["event"] or "") and since <= e["date"] <= today.isoformat() and e.get("actual"):
            if decision is None or e["date"] >= decision["date"]:
                decision = e
    fed = None
    if decision:
        a, p = _rate(decision["actual"]), _rate(decision.get("previous"))
        bp = round((a - p) * 100) if a is not None and p is not None else None
        when = decision["date"][5:]
        text = (f"Fed: {decision['actual']} ({when})" if bp is None else f"Fed holds at {decision['actual']} ({when})"
                if bp == 0 else f"Fed {bp:+d} bp to {decision['actual']} ({when})")
        fed = {"date": decision["date"], "time_et": decision["time_et"], "actual": decision["actual"],
               "previous": decision.get("previous"), "consensus": decision.get("consensus"), "change_bp": bp, "text": text}

    keys = ("date", "time_et", "event", "consensus", "previous", "actual")
    after_close = now.hour >= 16
    # The last completed session (today once it has closed), and today's prints so far.
    last_done = today if after_close and sessions_between(today, today) else session_before(today)
    released = [{k: e.get(k) for k in keys} | {"surprise": surprise(e.get("actual"), e.get("consensus"))}
                for e in major_releases([e for e in rows if last_done.isoformat() <= e["date"] <= today.isoformat()
                                         and e.get("actual") and e is not decision])]

    first = today + timedelta(days=1) if after_close else today
    days = sessions_between(first, first + timedelta(days=10))[:MACRO_SESSIONS_AHEAD]
    wanted = {d.isoformat() for d in days}
    upcoming = [{k: e.get(k) for k in keys}
                for e in major_releases([e for e in rows if e["date"] in wanted and not e.get("actual") and e is not decision])]

    lines = [fed["text"]] if fed else []
    if released:
        parts = []
        for (d, _t, name), es in _grouped(released).items():
            figs = " · ".join(f"{e['actual']} (cons {e['consensus']})" if e["consensus"] else str(e["actual"]) for e in es)
            word = _verdict([e["surprise"] for e in es])
            parts.append(f"{name} {d[5:]}: {figs}" + (f": {word}" if word else ""))
        lines.append("; ".join(parts))
    if upcoming:
        parts = []
        for (d, t, name), es in _grouped(upcoming).items():
            day = date.fromisoformat(d).strftime("%a %m-%d")
            cons = " · ".join(e["consensus"] for e in es if e["consensus"])
            parts.append(f"{name} {day} {t or ''}".rstrip() + (f", consensus {cons}" if cons else ""))
        lines.append("Next: " + "; ".join(parts))
    # Before curation: a day with only rows it drops is a quiet day, not a missing one.
    covered = {e["date"] for e in events or []}
    missing = [d for d in days if d.isoformat() not in covered]
    if missing:
        lines.append("Calendar has no data for " + ", ".join(d.strftime("%a %m-%d") for d in missing))
    elif days and not upcoming:
        # Every day is there and has nothing major left: say so, not silence.
        lines.append(f"No major releases through {days[-1].strftime('%a %m-%d')}")
    return {"fed_decision": fed, "released": released, "upcoming": upcoming, "days": sorted(wanted), "lines": lines}


def build(closes: dict[str, dict[date, float]], curve: dict[date, dict[str, float]] | None,
          fomc: list[dict] | None, events: list[dict] | None, today: date, stocks: dict | None = None,
          quotes: list[dict] | None = None, intraday: dict[str, list[tuple[datetime, float]]] | None = None,
          now: datetime | None = None) -> dict:
    """`intraday` holds the futures' 30-minute bars (their settles, B-016); `now` is when it was fetched."""
    now = now or datetime.now(NY)
    rows = {r.get("symbol"): r for r in quotes or []}
    futures = {s: futures_closes(closes[s], settles((intraday or {}).get(s) or [], t, now), rows.get(s), t)
               for s, t in SETTLES.items() if closes.get(s)}
    closes = {s: futures[s][0] if s in futures else
              with_quote(session_closes(c), rows.get(s), c, now) if nyse_calendar(s) else with_quote(c, rows.get(s))
              for s, c in closes.items()}
    gauges = []
    for sym, label, kind in GAUGES:
        c = closes.get(sym) or {}
        if not c:
            continue
        days = sorted(c)
        r = period_returns(c)
        meta = futures[sym][1] if sym in futures else {
            "as_of_time": _quote_time(rows.get(sym), days[-1]), "settle": False, "extended": None}
        gauges.append({"symbol": sym, "label": label, "kind": kind, "last": c[days[-1]], "as_of": days[-1].isoformat(),
                       "change": c[days[-1]] - c[days[-2]] if len(days) > 1 else None, "returns": r, **meta,
                       "spark": [round(c[d], 4) for d in days[-63:]]})

    sectors = []
    for sym, name in SECTORS:
        c = closes.get(sym) or {}
        if not c:
            continue
        last = c[max(c)]
        s50, s200 = sma(c, 50), sma(c, 200)
        sectors.append({"symbol": sym, "name": name, "returns": period_returns(c),
                        "above_50d": s50 is not None and last > s50, "above_200d": s200 is not None and last > s200})

    def rel(a: str, b: str) -> dict[str, float | None]:
        ra, rb = period_returns(closes.get(a) or {}), period_returns(closes.get(b) or {})
        return {p: (ra[p] - rb[p] if ra[p] is not None and rb[p] is not None else None) for p in ("1M", "3M", "YTD", "1Y")}

    breadth = {
        "equal_vs_cap": rel("RSP", "SPY"),
        "small_vs_large": rel("IWM", "SPY"),
        "sectors_above_50d": sum(s["above_50d"] for s in sectors),
        "sectors_above_200d": sum(s["above_200d"] for s in sectors),
        "sectors": len(sectors),
        "stocks": stocks,
    }

    yc = None
    if curve:
        days = sorted(curve)
        latest = days[-1]
        def at(target):
            d = max((x for x in days if x <= target), default=None)
            return (d, curve[d]) if d else None
        rows = {"today": (latest, curve[latest]), "1 month ago": at(add_months(latest, -1)), "1 year ago": at(add_months(latest, -12))}
        lines = [{"label": k, "date": v[0].isoformat(), "points": [{"tenor": t, "yield": v[1].get(t)} for t in CURVE_TENORS]}
                 for k, v in rows.items() if v]
        cur = curve[latest]
        spread = lambda a, b: (cur[a] - cur[b]) if cur.get(a) is not None and cur.get(b) is not None else None  # noqa: E731
        yc = {"as_of": latest.isoformat(), "lines": lines,
              "spread_10y_2y": spread("10 Yr", "2 Yr"), "spread_10y_3m": spread("10 Yr", "3 Mo")}

    calendar = None
    if events is not None or fomc is not None:
        all_count = len(events or [])
        events = [_label(e) for e in events or [] if not _noise(e["event"] or "")] if events is not None else None
        upcoming = major_releases(events or [])
        calendar = {
            "fomc": [m for m in (fomc or []) if m["date"] >= today.isoformat()][:4],
            "events": upcoming,
            "all_events": events or [],
            "all_count": all_count,
        }

    return {"as_of": today.isoformat(), "fetched_at": now.isoformat(timespec="seconds"), "gauges": gauges, "sectors": sectors, "periods": PERIODS,
            "breadth": breadth, "fear_greed": fear_greed(closes, stocks), "yield_curve": yc, "calendar": calendar}
