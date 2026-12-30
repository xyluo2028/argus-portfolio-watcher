"""Research calculations for one company: quality scores (Piotroski F, Altman Z), an insider-trading
summary, valuation bands from ratio history, and a keyword-based tone for headlines.

Pure functions over plain data; argus.app gathers the inputs.
"""

from __future__ import annotations

import re
from datetime import date
from statistics import median

# -- statements helpers ------------------------------------------------------------------------

def _row(stmt: dict, *names: str, i: int = 0) -> float | None:
    """Value of the first row name present, for year index i (0 = latest)."""
    for n in names:
        vals = stmt.get(n)
        if vals and len(vals) > i and vals[i] is not None:
            return vals[i]
    return None


def _div(a, b):
    return a / b if a is not None and b not in (None, 0) else None


TOTAL_ASSETS = ("Total Assets",)
NET_INCOME = ("Net Income", "Net Income Common Stockholders")
CFO = ("Operating Cash Flow", "Cash Flow From Continuing Operating Activities")
LT_DEBT = ("Long Term Debt", "Long Term Debt And Capital Lease Obligation")
CUR_ASSETS = ("Current Assets",)
CUR_LIAB = ("Current Liabilities",)
SHARES = ("Ordinary Shares Number", "Share Issued")
REVENUE = ("Total Revenue", "Operating Revenue")
GROSS = ("Gross Profit",)


def piotroski(st: dict) -> dict:
    """Piotroski F-score (0-9) from the two latest fiscal years. Each test passes, fails, or is
    unknown when a line is missing; the score counts passes over the known tests."""
    bs, inc, cf = st.get("balance", {}), st.get("income", {}), st.get("cashflow", {})
    if len(st.get("years", [])) < 2:
        return {"available": False, "reason": "Needs two annual reports."}

    def roa(i):
        return _div(_row(inc, *NET_INCOME, i=i), _row(bs, *TOTAL_ASSETS, i=i))

    def lev(i):
        return _div(_row(bs, *LT_DEBT, i=i) or 0.0, _row(bs, *TOTAL_ASSETS, i=i))

    def cur(i):
        return _div(_row(bs, *CUR_ASSETS, i=i), _row(bs, *CUR_LIAB, i=i))

    def gm(i):
        return _div(_row(inc, *GROSS, i=i), _row(inc, *REVENUE, i=i))

    def turn(i):
        return _div(_row(inc, *REVENUE, i=i), _row(bs, *TOTAL_ASSETS, i=i))

    ni, cfo, assets = _row(inc, *NET_INCOME), _row(cf, *CFO), _row(bs, *TOTAL_ASSETS)
    sh0, sh1 = _row(bs, *SHARES, i=0), _row(bs, *SHARES, i=1)

    def test(name, group, a, b, op):
        ok = None if a is None or b is None else op(a, b)
        return {"test": name, "group": group, "pass": ok}

    tests = [
        test("Positive net income (ROA > 0)", "Profitability", roa(0), 0, lambda a, b: a > b),
        test("Positive operating cash flow", "Profitability", cfo, 0, lambda a, b: a > b),
        test("ROA improved", "Profitability", roa(0), roa(1), lambda a, b: a > b),
        test("Cash flow exceeds net income (quality of earnings)", "Profitability", _div(cfo, assets), roa(0), lambda a, b: a > b),
        test("Long-term debt / assets fell", "Leverage & liquidity", lev(0), lev(1), lambda a, b: a < b),
        test("Current ratio improved", "Leverage & liquidity", cur(0), cur(1), lambda a, b: a > b),
        test("No new shares issued", "Leverage & liquidity", sh0, sh1, lambda a, b: a <= b * 1.005),
        test("Gross margin improved", "Efficiency", gm(0), gm(1), lambda a, b: a > b),
        test("Asset turnover improved", "Efficiency", turn(0), turn(1), lambda a, b: a > b),
    ]
    known = [t for t in tests if t["pass"] is not None]
    score = sum(1 for t in known if t["pass"])
    label = "strong" if score >= 7 else "weak" if score <= 3 else "average"
    return {"available": bool(known), "score": score, "out_of": len(known), "label": label, "tests": tests,
            "fiscal_years": st["years"][:2]}


def altman_z(st: dict, market_cap: float | None, sector: str | None = None) -> dict:
    """Original Altman Z for public companies; zones: >2.99 safe, 1.81-2.99 grey, <1.81 distress.
    Not meaningful for banks and insurers (their balance sheets don't fit the model)."""
    bs, inc = st.get("balance", {}), st.get("income", {})
    ta = _row(bs, *TOTAL_ASSETS)
    wc = _row(bs, "Working Capital")
    if wc is None and _row(bs, *CUR_ASSETS) is not None and _row(bs, *CUR_LIAB) is not None:
        wc = _row(bs, *CUR_ASSETS) - _row(bs, *CUR_LIAB)
    re_ = _row(bs, "Retained Earnings")
    ebit = _row(inc, "EBIT", "Operating Income")
    tl = _row(bs, "Total Liabilities Net Minority Interest", "Total Liabilities")
    sales = _row(inc, *REVENUE)
    parts = {"wc_ta": _div(wc, ta), "re_ta": _div(re_, ta), "ebit_ta": _div(ebit, ta),
             "mve_tl": _div(market_cap, tl), "sales_ta": _div(sales, ta)}
    if any(v is None for v in parts.values()):
        return {"available": False, "reason": "Missing statement lines.", "parts": parts}
    z = 1.2 * parts["wc_ta"] + 1.4 * parts["re_ta"] + 3.3 * parts["ebit_ta"] + 0.6 * parts["mve_tl"] + 1.0 * parts["sales_ta"]
    zone = "safe" if z > 2.99 else "grey" if z >= 1.81 else "distress"
    return {"available": True, "z": z, "zone": zone, "parts": parts,
            "caveat": "Not designed for financial companies." if sector in ("Financial Services", "Financials") else None}


# -- analyst consensus -------------------------------------------------------------------------

RATING_SCORES = {"strongBuy": 1, "buy": 2, "hold": 3, "sell": 4, "strongSell": 5}


def rating_label(mean: float | None) -> str | None:
    """Label for a mean rating on the 1 (strong buy) to 5 (strong sell) scale, in Yahoo's buckets."""
    if mean is None:
        return None
    for cut, label in ((1.5, "strong_buy"), (2.5, "buy"), (3.5, "hold"), (4.5, "sell")):
        if mean <= cut:
            return label
    return "strong_sell"


def analyst_consensus(info: dict, trend: list[dict]) -> dict:
    """Consensus rating, mean and analyst count. Yahoo's headline (recommendationKey/Mean) and its
    count (numberOfAnalystOpinions, the price-target count) don't come from the monthly rating counts
    shown beside them, and disagree with them (KRYS "strong buy" with 1 strong buy of 12; INOD "none"
    with 4 buys). So when the current month has counts, all three are derived from them; Yahoo's
    headline is kept only as a fallback, labelled with its source."""
    now = next((m for m in trend if m.get("period") == "0m"), trend[0] if trend else None)
    votes = {k: int((now or {}).get(k) or 0) for k in RATING_SCORES}
    n = sum(votes.values())
    if n:
        mean = sum(RATING_SCORES[k] * v for k, v in votes.items()) / n
        return {"count": n, "rating": rating_label(mean), "rating_mean": round(mean, 2), "rating_source": "counts",
                "target_count": info.get("numberOfAnalystOpinions")}
    rating = info.get("recommendationKey")
    mean = info.get("recommendationMean")
    if rating in (None, "none", ""):
        rating = rating_label(mean)
    count = info.get("numberOfAnalystOpinions")
    return {"count": count, "rating": rating, "rating_mean": mean, "rating_source": "yahoo" if rating else None,
            "target_count": count}


def _revision_count(row: dict, direction: str, days: int):
    """Yahoo spells its keys inconsistently (`downLast7Days` beside `downLast30days`)."""
    want = f"{direction}last{days}days"
    return next((v for k, v in row.items() if k.lower() == want), None)


def check_revisions(revisions: dict | None) -> dict | None:
    """Mark each period's EPS revision counts consistent or not (B-112). The 7-day window lies inside
    the 30-day one, so more revisions in 7 days than in 30 is impossible: Yahoo's counts for that
    period contradict themselves and shouldn't be read as fact."""
    if not revisions:
        return revisions
    out = {}
    for period, row in revisions.items():
        if not isinstance(row, dict):
            out[period] = row
            continue
        bad = []
        for direction in ("up", "down"):
            d7, d30 = _revision_count(row, direction, 7), _revision_count(row, direction, 30)
            if d7 is not None and d30 is not None and d7 > d30:
                bad.append(f"{direction} {d7:g} in 7 days > {d30:g} in 30 days")
        out[period] = row | {"revisions_consistent": not bad,
                             "revisions_note": f"Yahoo's counts contradict themselves ({'; '.join(bad)})" if bad else None}
    return out


# -- insiders ----------------------------------------------------------------------------------

CODES = {"P": "Buy", "S": "Sale", "A": "Award", "M": "Option exercise", "F": "Tax withholding", "G": "Gift",
         "D": "Disposition to issuer", "C": "Conversion", "X": "Option exercise", "J": "Other"}


def _day_change_pct(rows: list[dict]) -> float | None:
    """How much one insider's account changed over a day, from that day's non-derivative rows (newest
    first, as Finnhub lists them): 7,222 shares down to 236 is -96.7%.

    Finnhub drops the form's direct/indirect flag and share class, so the rows must chain, each one
    starting where the one before it ended (within a share: fractions are rounded). Rows that don't
    chain mix accounts or repeat an amended filing: None rather than a wrong figure."""
    held = opening = None
    for r in reversed(rows):
        after, change = r.get("share"), r.get("change")
        if after is None or change is None or (held is not None and abs(after - change - held) > 1):
            return None
        if opening is None:
            opening = after - change
        held = after
    if opening is None or opening <= 1:  # nothing held before, or only a rounding remainder
        return None
    return (held / opening - 1) * 100


def insider_summary(rows: list[dict], months: int = 12, today: date | None = None) -> dict:
    """Open-market buys and sales (codes P and S) over the window; awards, exercises, tax withholding
    and gifts are listed but don't count as conviction.

    `held_after` is what the traded account held after each trade (for a derivative, the options or
    units left). On buys and sales `day_change_pct` is that account's change over the whole day, the
    same on each of the day's lots; other accounts of the same person aren't in Finnhub's rows."""
    from argus.services.dividends import add_months

    cutoff = add_months(today or date.today(), -months)
    recent = [r for r in rows if r.get("transactionDate") and date.fromisoformat(r["transactionDate"]) >= cutoff]
    def value(r):
        return abs(r.get("change") or 0) * (r.get("transactionPrice") or 0)
    buys = [r for r in recent if r.get("transactionCode") == "P"]
    sells = [r for r in recent if r.get("transactionCode") == "S"]
    days: dict[tuple, list[dict]] = {}
    for r in recent:
        if not r.get("isDerivative"):
            days.setdefault((r.get("name"), r["transactionDate"]), []).append(r)
    changes = {k: _day_change_pct(v) for k, v in days.items()}
    def day_change(r):
        traded = r.get("transactionCode") in ("P", "S") and not r.get("isDerivative")
        return changes[(r.get("name"), r["transactionDate"])] if traded else None
    latest = sorted(recent, key=lambda r: (r.get("transactionDate") or "", r.get("filingDate") or ""), reverse=True)[:15]
    return {
        "since": cutoff.isoformat(),
        "buy_count": len(buys), "buy_value": sum(map(value, buys)), "buyers": len({r.get("name") for r in buys}),
        "sell_count": len(sells), "sell_value": sum(map(value, sells)), "sellers": len({r.get("name") for r in sells}),
        "recent": [{"date": r.get("transactionDate"), "name": r.get("name"), "code": r.get("transactionCode"),
                    "kind": CODES.get(r.get("transactionCode") or "", r.get("transactionCode")),
                    "shares": r.get("change"), "price": r.get("transactionPrice"), "value": value(r) or None,
                    "held_after": r.get("share"), "day_change_pct": day_change(r),
                    "derivative": bool(r.get("isDerivative"))} for r in latest],
    }


# -- valuation bands ---------------------------------------------------------------------------

BAND_RATIOS = {"peTTM": "P/E", "psTTM": "P/S", "pb": "P/B", "evEbitdaTTM": "EV/EBITDA"}


def valuation_bands(series: dict[str, list[dict]], current: dict[str, float | None], years: int = 5,
                    today: date | None = None) -> list[dict]:
    """Quarter-end history of each ratio over `years`, with min / quartiles / max and where today's
    value sits. Negative values (losses) are left out of the bands."""
    today = today or date.today()
    start = date(today.year - years, today.month, 1)
    out = []
    for key, label in BAND_RATIOS.items():
        hist = sorted((date.fromisoformat(x["period"]), x["v"]) for x in series.get(key) or []
                      if x.get("v") is not None and date.fromisoformat(x["period"]) >= start)
        vals = sorted(v for _, v in hist if v > 0)
        if len(vals) < 4:
            continue
        q = lambda p: vals[min(len(vals) - 1, max(0, round(p * (len(vals) - 1))))]  # noqa: E731
        cur = current.get(key)
        out.append({"key": key, "label": label, "current": cur, "min": vals[0], "p25": q(0.25), "median": median(vals),
                    "p75": q(0.75), "max": vals[-1], "percentile": _percentile(vals, cur), "points": len(vals),
                    "history": [{"date": d.isoformat(), "v": v} for d, v in hist]})
    return out


def _percentile(vals: list[float], cur: float | None) -> float | None:
    return None if cur is None or cur <= 0 else sum(1 for v in vals if v <= cur) / len(vals) * 100


def with_current(band: dict, cur: float | None) -> dict:
    """A band re-rated at a newer current value (the P/E as the price moves), against the same history."""
    vals = [h["v"] for h in band["history"] if h["v"] > 0]
    return band | {"current": cur, "percentile": _percentile(vals, cur)}


# -- growth ------------------------------------------------------------------------------------

HORIZONS = {"0q": "This quarter", "+1q": "Next quarter", "0y": "This fiscal year", "+1y": "Next fiscal year", "LTG": "Long term (5y, per year)"}


def _yoy(rows: list[dict], key: str) -> list[float | None]:
    """Each quarter vs the one about a year before it (matched by date, not position: SEC data can skip
    a quarter, and Q4 is often derived)."""
    dates = [date.fromisoformat(r["period_end"]) for r in rows]
    out = []
    for i, r in enumerate(rows):
        prior = next((rows[j] for j in range(len(rows)) if 330 <= (dates[i] - dates[j]).days <= 400), None)
        now, then = r.get(key), (prior or {}).get(key)
        out.append((now / then - 1) * 100 if now is not None and then not in (None, 0) and then > 0 else None)
    return out


def cagr(values: list[tuple[date, float | None]], years: int) -> float | None:
    """Compound annual growth between the latest value and the one `years` earlier (positive values only)."""
    vals = sorted((d, v) for d, v in values if v is not None)
    if not vals:
        return None
    last_d, last = vals[-1]
    base = next((v for d, v in reversed(vals) if 365 * years - 45 <= (last_d - d).days <= 365 * years + 45), None)
    if base is None or base <= 0 or last <= 0:
        return None
    return ((last / base) ** (1 / years) - 1) * 100


def growth_profile(quarterly: list[dict], annual: list[dict], metrics: dict, analyst: dict) -> dict:
    """History (SEC quarterly and annual filings), the rates Finnhub reports, and analysts' forward
    estimates (Yahoo), for one company."""
    q = sorted(quarterly, key=lambda r: r["period_end"])
    # Net income, not EPS: SEC keeps each EPS as originally filed, so across a stock split the per-share
    # history jumps (NVDA's 2021 EPS is on a 40x larger share basis). EPS growth comes from Finnhub,
    # which is split-adjusted.
    rev_yoy, ni_yoy = _yoy(q, "revenue"), _yoy(q, "net_income")
    quarters = [{"period_end": r["period_end"], "revenue": r.get("revenue"), "revenue_yoy_pct": rv,
                 "net_income": r.get("net_income"), "net_income_yoy_pct": nv, "gross_margin_pct": r.get("gross_margin_pct"),
                 "operating_margin_pct": r.get("operating_margin_pct")}
                for r, rv, nv in zip(q, rev_yoy, ni_yoy)][::-1]
    a = [(date.fromisoformat(r["period_end"]), r) for r in annual]
    rev_a = [(d, r.get("revenue")) for d, r in a]
    ni_a = [(d, r.get("net_income")) for d, r in a]
    filed = {"revenue_3y": cagr(rev_a, 3), "revenue_5y": cagr(rev_a, 5),
             "net_income_3y": cagr(ni_a, 3), "net_income_5y": cagr(ni_a, 5)}
    reported = {"revenue_yoy": metrics.get("revenue_growth_yoy_pct"), "revenue_q_yoy": metrics.get("revenue_growth_q_yoy_pct"),
                "revenue_3y": metrics.get("revenue_growth_3y_pct"), "revenue_5y": metrics.get("revenue_growth_5y_pct"),
                "eps_yoy": metrics.get("eps_growth_yoy_pct"), "eps_q_yoy": metrics.get("eps_growth_q_yoy_pct"),
                "eps_3y": metrics.get("eps_growth_3y_pct"), "eps_5y": metrics.get("eps_growth_5y_pct")}
    rev_est, eps_est = analyst.get("revenue_estimate") or {}, analyst.get("earnings_estimate") or {}
    trend = analyst.get("growth_estimates") or {}
    pct = lambda v: v * 100 if isinstance(v, (int, float)) else None  # noqa: E731
    forward = []
    for h, label in HORIZONS.items():
        r, e, g = rev_est.get(h) or {}, eps_est.get(h) or {}, trend.get(h) or {}
        if not (r or e or g.get("stockTrend") is not None):
            continue
        forward.append({"horizon": h, "label": label,
                        "revenue": r.get("avg"), "revenue_low": r.get("low"), "revenue_high": r.get("high"),
                        "revenue_growth_pct": pct(r.get("growth")), "revenue_analysts": r.get("numberOfAnalysts"),
                        "eps": e.get("avg"), "eps_low": e.get("low"), "eps_high": e.get("high"), "year_ago_eps": e.get("yearAgoEps"),
                        "eps_growth_pct": pct(e.get("growth")) if e else pct(g.get("stockTrend")),
                        "eps_analysts": e.get("numberOfAnalysts"), "index_eps_growth_pct": pct(g.get("indexTrend"))})
    years = [{"period_end": d.isoformat(), "revenue": r.get("revenue"), "net_income": r.get("net_income")}
             for d, r in sorted(a, key=lambda x: x[0])][::-1]
    return {"quarters": quarters, "years": years, "filed_cagr": filed, "reported": reported, "forward": forward,
            "peg": metrics.get("peg"), "price_cagr_3y": metrics.get("cagr_3y_pct"), "price_cagr_5y": metrics.get("cagr_5y_pct")}


# -- headline tone -----------------------------------------------------------------------------

POSITIVE = set("""beat beats beating surge surges surged soar soars soared jump jumps jumped rally rallies rallied gain gains
gained upgrade upgrades upgraded raise raises raised record strong stronger growth outperform outperforms bullish
boost boosts boosted expand expands expansion win wins won approval approved partnership breakthrough exceeds
exceeded tops topped rebound rebounds rebounded profit profitable buyback dividend hike optimism optimistic
accelerate accelerates momentum upbeat overweight""".split())
NEGATIVE = set("""miss misses missed plunge plunges plunged drop drops dropped fall falls fell slump slumps slumped
downgrade downgrades downgraded cut cuts weak weaker loss losses lawsuit sue sued probe investigation recall
bearish selloff sell-off warning warns warned layoff layoffs decline declines declined delay delays delayed fraud
bankruptcy halt halted underperform slowdown slows slowing concern concerns risk risks tumble tumbles tumbled
crash crashes sink sinks sank short-seller subpoena fine fined antitrust underweight negative threat threats
lowers lowered slip slips slipped""".split())
POSITIVE_PHRASES = ("buy rating", "to buy")
NEGATIVE_PHRASES = ("sell rating", "to sell")
WORD = re.compile(r"[a-z][a-z\-]+")

# An analyst action decides a headline's tone by its direction, whatever else the headline says:
# "Wells Fargo Cuts T-Mobile to Underweight, Calling Starlink a 'Negative Catalyst'" is bad news.
_RATING = (r"(?:underweight|overweight|equal[- ]weight|market[- ]weight|sell|strong\s+sell|buy|strong\s+buy|hold|neutral|"
           r"underperform|outperform|market\s+perform|sector\s+perform|peer\s+perform|in[- ]line|reduce|accumulate|"
           r"positive|negative)\b")


def _verb(word: str) -> str:
    """An action's verb forms ("downgrades", "downgraded"); the bare word only as the headline's lead
    ("Downgrade: ...") or with the new rating ("downgrade to sell"). A noun looking back at an earlier
    action ("That T-Mobile Downgrade Looks Downright Prescient") isn't a new action (B-235)."""
    return rf"{word}[sd]\b|^{word}\b|{word}\s+to\s+" + _RATING


_ACTION_DOWN = re.compile(r"\b(?:" + _verb("downgrade") + r"|(?:cut|cuts|lowers?|lowered|slash(?:es|ed)?)\b[^.;]{0,60}?\b(?:to\s+"
                          + _RATING + r"|price\s+target))|^sell\b[^.;]*\bsays\b|\bsell\s+rating\b", re.I)
_ACTION_UP = re.compile(r"\b(?:" + _verb("upgrade") + r"|(?:raise[sd]?|lifts?|boost(?:s|ed)?)\b[^.;]{0,60}?\b(?:to\s+"
                        + _RATING + r"|price\s+target))|^buy\b[^.;]*\bsays\b|\bbuy\s+rating\b", re.I)


def analyst_action(headline: str | None) -> str | None:
    """"down" for a downgrade, a cut to a rating or a sell call; "up" for the reverse; None when the
    headline isn't an analyst action or names both (a roundup of upgrades and downgrades)."""
    h = (headline or "").strip()
    down, up = bool(_ACTION_DOWN.search(h)), bool(_ACTION_UP.search(h))
    return "down" if down and not up else "up" if up and not down else None


def tone(text: str, headline: str | None = None) -> dict:
    """Count of finance words that usually read positive or negative. Crude by design: a hint for
    scanning headlines, not a judgment. An analyst action in the headline (`headline`, else `text`)
    sets the label from its direction."""
    low = (text or "").lower()
    words = WORD.findall(low)
    pos = sum(1 for w in words if w in POSITIVE) + sum(low.count(p) for p in POSITIVE_PHRASES)
    neg = sum(1 for w in words if w in NEGATIVE) + sum(low.count(p) for p in NEGATIVE_PHRASES)
    score = 0.0 if pos + neg == 0 else (pos - neg) / (pos + neg)
    action = analyst_action(text if headline is None else headline)
    if action:
        score = 1.0 if action == "up" else -1.0
    label = "positive" if score > 0.2 else "negative" if score < -0.2 else "neutral"
    return {"score": score, "label": label, "positive": pos, "negative": neg} | ({"analyst_action": action} if action else {})


# -- is a headline about the company? ----------------------------------------------------------
# Finnhub's company news for a symbol is mostly market roundups and stories about other companies, and
# its `related` field just echoes the symbol asked for, so it can't tell them apart. An item counts as
# about the company when its headline or summary names it: the ticker, or the name without its legal
# suffix ("NVIDIA Corporation" -> "NVIDIA", "Meta Platforms, Inc." -> "Meta Platforms" and "Meta").

LEGAL_SUFFIX = re.compile(
    r"(?:,?\s+(?:inc|incorporated|corp|corporation|co|company|companies|holdings?|ltd|limited|plc|group|n\.?\s?v|"
    r"s\.?\s?a|se|ag|l\.?p|llc|trust|class\s+[a-c]|common\s+stock|ordinary\s+shares|ads|adr|new)\.?)+\s*$", re.I)
# First words too generic to stand for the company on their own ("Home" Depot, "Realty" Income).
GENERIC_FIRST = set("""american america united general first national international global new old north south east west
texas pacific atlantic royal home realty energy bank capital financial digital advanced applied data southern northern
eastern western central public service services consolidated universal standard great select science scientific
health healthcare medical life world air city summit park main super""".split())

# Trailing words a headline usually drops ("T-Mobile US" -> "T-Mobile").
TRAILING_WORD = re.compile(r"\s+(?:US|USA|(?i:group|holdings?|co))\.?$")


def short_names(name: str | None) -> list[str]:
    """The ways a headline names a company: the name without "Inc."/"Corp."/"Holdings"... and a
    leading "The", plus its first word when that word is distinctive ("Exxon", "Meta")."""
    core = re.sub(r"\s*\(the\)\s*$", "", (name or "").strip(), flags=re.I)
    core = re.sub(r"^the\s+", "", LEGAL_SUFFIX.sub("", core), flags=re.I).strip(" ,.&")
    if len(core) < 3:
        return []
    out = [core]
    # "T-Mobile US" -> also "T-Mobile": a trailing country or structure word, kept only when what is
    # left still stands for the company (3+ letters, not a generic word like "Bank" or "Energy").
    bare = TRAILING_WORD.sub("", core).strip(" ,.&")
    if bare != core and sum(c.isalpha() for c in bare) >= 3 and bare.lower() not in GENERIC_FIRST:
        out.append(bare)
    first = core.split()[0].strip(",.")
    if first not in out and len(first) >= 4 and first.isalpha() and first.lower() not in GENERIC_FIRST:
        out.append(first)
    return out


def about_matcher(symbol: str, names: list[str | None]):
    """A test of whether a text names the company: the ticker (as a capitalised word; one- or two-letter
    tickers only as "$O", "(O)" or "NYSE: O"), or any of the names' short forms, case-insensitively."""
    syms = {symbol, symbol.replace("-", "."), symbol.replace("-", "/")}
    tick = "|".join(re.escape(s) for s in sorted(syms, key=len, reverse=True))
    if len(symbol) <= 2:
        tick_re = re.compile(rf"(?:\$|\(|\b(?:NYSE|NASDAQ|Nasdaq|NYSEArca|NYSE Arca|AMEX)\s*:\s*)(?:{tick})(?![A-Za-z0-9])")
    else:
        tick_re = re.compile(rf"(?<![A-Za-z0-9])(?:{tick})(?![A-Za-z0-9])")
    aliases = sorted({a for n in names for a in short_names(n)}, key=len, reverse=True)
    name_re = re.compile(r"(?<![A-Za-z0-9])(?:" + "|".join(re.escape(a) for a in aliases) + r")(?![A-Za-z0-9])", re.I) \
        if aliases else None
    return lambda text: bool(text) and bool(tick_re.search(text) or (name_re and name_re.search(text)))
