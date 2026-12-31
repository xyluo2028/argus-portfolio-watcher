"""Market data: provider fallback chains plus SQLite caching.

Freshness rules:
- Quotes: served from cache if fetched within `quote_max_age_s`, or if the market
  is closed and the cached quote already reflects the last session's close.
- Daily bars: cached permanently; only bars after the last cached one are fetched. When Yahoo's
  fresh bars disagree with cached ones for the same session by a split-like factor (it re-based the
  history after a split), the symbol's cached bars are replaced with Yahoo's whole adjusted history.
- Fundamentals: cached for `fundamentals_max_age_s` (default 24h), or minutes when a source failed (_next_try).
"""

from __future__ import annotations

import logging
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import Engine, delete, func, select, update
from sqlalchemy.dialects.sqlite import insert

from argus.config import Settings
from argus.db import session_scope, upsert
from argus.errors import ArgusError
from argus.market_calendar import NY, market_status, session_before, session_date, session_on_or_after
from argus.models import (DividendHistory, Event, ExtQuote, Fundamental, Instrument, PriceBar, QuoteCache, RefreshLog,
                          StockSplit)
from argus.providers.base import Bar, ProviderError, Quote, short_reason
from argus.providers.sec_edgar import freshness, ttm_figures, ttm_free_cash_flow, with_filing_status
from argus.services.market_context import own_close, session_closes
from argus.services.splits import clean_ratio, rebased

METRIC_FIELDS = (
    "pe_ttm", "pe_forward", "peg", "peg_ttm", "pb", "ps_ttm", "ev_ebitda", "eps_ttm", "eps_forward", "market_cap",
    "revenue_ttm", "revenue_growth_yoy_pct", "gross_margin_pct", "operating_margin_pct", "net_margin_pct",
    "roe_pct", "fcf_ttm", "debt_to_equity", "dividend_yield_pct", "beta", "high_52w", "low_52w",
    "expense_ratio_pct", "net_assets", "ytd_return_pct", "return_3y_pct", "return_5y_pct",
    "revenue_growth_q_yoy_pct", "revenue_growth_3y_pct", "revenue_growth_5y_pct", "eps_growth_yoy_pct",
    "eps_growth_q_yoy_pct", "eps_growth_3y_pct", "eps_growth_5y_pct", "roa_pct", "roi_pct",
    "payout_ratio_pct", "dividend_growth_5y_pct", "return_1w_pct", "return_3m_pct", "return_6m_pct",
    "return_ytd_price_pct", "return_1y_pct", "rel_sp500_1y_pct", "sma50", "sma200", "roic_pct", "fcf_margin_pct",
    "ocf_margin_pct",
)

# Fields denominated in the share's price currency. Finnhub reports foreign issuers' home listing
# (VIST in MXN, CNQ in CAD) while Yahoo reports the US listing in USD, so these prefer Yahoo.
# Ratios (P/E, P/B, margins...) are unit-free and keep the provider order.
PRICE_CURRENCY_FIELDS = {"high_52w", "low_52w", "market_cap", "eps_ttm", "eps_forward", "revenue_ttm", "fcf_ttm",
                         "sma50", "sma200"}
# What each provider's beta measures, so it isn't mistaken for the Risk card's own (1y daily vs SPY).
# Yahoo labels its figure "Beta (5Y Monthly)" against the S&P 500; Finnhub doesn't say, but its numbers
# match a 5-year monthly regression on SPY (SCHD 0.68, GLD 0.20, Nov 2026) and not shorter or daily windows.
BETA_BASIS = {"finnhub": "Finnhub, 5y monthly vs S&P 500", "yahoo": "Yahoo, 5y monthly vs S&P 500"}
# Pre/post-market prices are re-fetched this often during those sessions, and while closed
# (overnight, weekends) only to catch the last after-hours prints.
EXT_MAX_AGE = {"pre": 60, "post": 60, "closed": 30 * 60}
BATCH_FIRST_MIN = 5  # quote lookups at least this big go to a batch provider first
# Trailing figures SEC's quarters supply when they're at least as recent as the providers', so the
# valuation card agrees with the quarterly statements (Yahoo's revenue and Finnhub's quarterly growth can
# lag a 10-Q by weeks; Finnhub's margins and EPS growth too). fcf_ttm and fcf_margin_pct come from SEC whenever
# it has them. An EPS growth SEC supplies as None is "not meaningful" (loss or near-zero base) and stays blank,
# and so does a net margin SEC can't put on EPS's footing (a profit against a loss per share, no share count),
# or an ROE over equity at or below zero. A provider's margin or return whose sign SEC's income contradicts
# (Finnhub's +125% operating margin for BYND's operating losses, B-211) is blanked too.
SEC_WINDOW_FIELDS = ("revenue_ttm", "eps_ttm", "revenue_growth_q_yoy_pct", "gross_margin_pct",
                     "operating_margin_pct", "net_margin_pct", "ocf_margin_pct", "eps_growth_yoy_pct",
                     "eps_growth_q_yoy_pct", "roe_pct", "roa_pct")
SEC_NOT_MEANINGFUL = ("eps_growth_yoy_pct", "eps_growth_q_yoy_pct", "net_margin_pct", "roe_pct", "roa_pct")
SEC_PERIOD_SLACK_DAYS = 7  # 52/53-week fiscal quarters end on slightly different dates
FUNDAMENTALS_VERSION = 22  # bump to invalidate cached rows when merge rules change

# A fund's P/B is the average of the stocks it holds, a request of its own to Yahoo under this source name.
# The `priceToBook` Yahoo gives a fund like a company's is wrong (SPY 1.72, B-288) and never used.
FUND_PB_SOURCE = "fund_holdings"

# A row some provider failed for (a passing 401, a rate limit) is asked for again after this long instead of a day,
# doubling with each failure in a row, so an outage isn't hammered (B-310).
FUNDAMENTALS_RETRY_S = 120
FUNDAMENTALS_RETRY_MAX_S = 3600
# Yahoo's own answers about the estimate, as opposed to requests that failed: asking again won't change them.
NO_ESTIMATE = "Yahoo returned no next-year EPS estimate"
FOREIGN_ESTIMATE = "next-year EPS estimate is in "
HELD_ESTIMATE_MAX_AGE_S = 6 * 3600  # as long as Yahoo's analyst answers are kept in memory

log = logging.getLogger("argus.market")

# A symbol whose bars stop short of the last session (Yahoo withheld the latest bar, e.g. a NaN
# close) is re-asked at most this often, not on every read.
BEHIND_RETRY_S = 15 * 60

PERIODS = {"1d": 1, "5d": 7, "1mo": 31, "3mo": 92, "6mo": 183, "1y": 366, "2y": 731, "5y": 1827, "10y": 3653}



def sec_coverage(meta: dict | None) -> dict | None:
    """The quarters SEC-based fundamentals cover: the latest SEC quarter with its age and `stale` flag
    (computed now, not when cached), the four quarter ends in the SEC FCF TTM (newest first), and those
    behind SEC's revenue, EPS, growth and margin figures (`ttm_quarters`; null when the providers' were newer)."""
    if not meta:
        return None
    quarters = meta.get("fcf_ttm_quarters")
    return freshness(meta.get("latest_period")) | {
        "fcf_ttm_quarters": quarters, "fcf_ttm_through": quarters[0] if quarters else None,
        "ttm_quarters": meta.get("ttm_quarters")}


def beta_basis(metrics: dict, sources: dict) -> str | None:
    """Source and window of the fundamentals beta (BETA_BASIS); None when there's no beta."""
    if metrics.get("beta") is None:
        return None
    src = sources.get("beta")
    return BETA_BASIS.get(src, src)


def with_fcf_margin(metrics: dict, sources: dict) -> tuple[dict, dict]:
    """FCF margin from a single source: SEC's own (FCF ÷ revenue over its quarters) when it has one,
    else the provider's FCF over that same provider's revenue. Never one source's FCF over another's
    revenue (Yahoo FCF ÷ SEC revenue when SEC lacks capex): that stays blank."""
    if sources.get("fcf_margin_pct") == "sec" and metrics.get("fcf_margin_pct") is not None:
        return metrics, sources
    metrics, sources = dict(metrics), dict(sources)
    metrics.pop("fcf_margin_pct", None)
    sources.pop("fcf_margin_pct", None)
    fcf, rev, src = metrics.get("fcf_ttm"), metrics.get("revenue_ttm"), sources.get("fcf_ttm")
    if fcf is not None and rev and src and src == sources.get("revenue_ttm"):
        metrics["fcf_margin_pct"], sources["fcf_margin_pct"] = fcf / rev * 100, src
    return metrics, sources


def with_pe(metrics: dict, sources: dict, price: float | None) -> tuple[dict, dict]:
    """P/E (TTM) as the latest price ÷ the EPS (TTM) shown beside it, carrying that EPS's source, so the
    two always agree (Finnhub's own P/E divides its own EPS by its own, older price: BLLN 142.7 beside
    SEC's $0.70 EPS at $114, which is 162.9). Blank when EPS ≤ 0 (no meaningful P/E) or there's no price.
    Without an EPS the provider's P/E stands. Worked out on read, as the price moves."""
    eps = metrics.get("eps_ttm")
    if eps is None:
        return metrics, sources
    metrics, sources = dict(metrics), dict(sources)
    metrics["pe_ttm"] = price / eps if price and eps > 0 else None
    if src := sources.get("eps_ttm"):
        sources["pe_ttm"] = src
    else:
        sources.pop("pe_ttm", None)
    return metrics, sources


def with_pe_forward(metrics: dict, sources: dict, price: float | None) -> tuple[dict, dict]:
    """Forward P/E as the latest price ÷ forward EPS where the provider gave none (the EPS may be the
    analysts' estimate, source "estimates", B-255/B-258), carrying the EPS's source. Null, not
    meaningful, when that EPS is ≤ 0. Worked out on read, as the price moves."""
    eps = metrics.get("eps_forward")
    if metrics.get("pe_forward") is not None or eps is None or not price:
        return metrics, sources
    metrics, sources = dict(metrics), dict(sources)
    metrics["pe_forward"] = price / eps if eps > 0 else None
    if src := sources.get("eps_forward"):
        sources["pe_forward"] = src
    return metrics, sources


def next_year_eps(trend: dict) -> tuple[float | None, str | None]:
    """(the analysts' consensus EPS for the next fiscal year, why there is none) from Yahoo's estimate trend."""
    year = trend.get("+1y") or {}
    eps = year.get("current")
    if not isinstance(eps, (int, float)):
        return None, NO_ESTIMATE
    if year.get("currency") not in (None, "USD"):
        return None, f"{FOREIGN_ESTIMATE}{year['currency']}, not USD"
    return eps, None


def failed_sources(errors: dict[str, str] | None) -> set[str]:
    """The sources whose request failed, so it's worth asking again and keeping their last values."""
    return {src for src, e in (errors or {}).items()
            if not (src == "estimates" and e.startswith((NO_ESTIMATE, FOREIGN_ESTIMATE)))}


def _next_try(previous: dict | None) -> dict:
    """When to ask again after a failure, kept with the row as `_retry`. `n` counts failures in a row; one that
    comes before the last wait is over (views fetching at once, a forced refresh) doesn't lengthen the wait."""
    now, last = datetime.now(UTC), ((previous or {}).get("sources") or {}).get("_retry")
    n = last["n"] + (datetime.fromisoformat(last["at"]) <= now) if last else 1
    wait = min(FUNDAMENTALS_RETRY_S * 2 ** (min(n, 10) - 1), FUNDAMENTALS_RETRY_MAX_S)
    return {"n": n, "at": (now + timedelta(seconds=wait)).isoformat(), "version": FUNDAMENTALS_VERSION}


def without_wrong_fund_pb(metrics: dict, sources: dict) -> tuple[dict, dict]:
    """A row stored before B-288 without the wrong P/B Yahoo gives a fund. Only funds have an expense ratio
    or net assets, so the row tells by itself, whether or not Yahoo answers now."""
    fund = metrics.get("net_assets") is not None or metrics.get("expense_ratio_pct") is not None
    if not fund or sources.get("pb") != "yahoo":
        return metrics, sources
    return ({k: v for k, v in metrics.items() if k != "pb"}, {k: v for k, v in sources.items() if k != "pb"})


def with_range(metrics: dict, sources: dict, rng: tuple[float, float]) -> tuple[dict, dict]:
    """The 52-week low/high replaced by the range of split-adjusted daily bars (post_split_ranges)."""
    return ({**metrics, "low_52w": rng[0], "high_52w": rng[1]},
            {**sources, "low_52w": "history", "high_52w": "history"})


def provider_ahead_of_sec(sec_latest: str | None, provider_periods: list[str]) -> bool:
    """Whether a provider's trailing figures run through a newer quarter than SEC's: an earnings release
    is out but its 10-Q isn't in SEC's XBRL yet. Without a provider period, SEC counts as behind only
    once it's stale (a newer report overdue)."""
    if sec_latest is None:
        return True
    if not provider_periods:
        return freshness(sec_latest)["stale"]
    slack = timedelta(days=SEC_PERIOD_SLACK_DAYS)
    return max(date.fromisoformat(p) for p in provider_periods) > date.fromisoformat(sec_latest) + slack


def _aware(dt: datetime) -> datetime:
    """Aggregates (min/max) bypass the UTC column type and come back naive."""
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)

def session_close_from_quote(last_bar: date | None, quote: Quote | None, session: date) -> float | None:
    """`session`'s close from a quote while the stored daily history still ends before it.

    Yahoo can withhold the last completed session's daily bar for hours (a NaN close, B-128) while
    quotes already carry that close as their regular price (`price`, never the extended one). Callers
    use it for computations only and never store it, so the real bar replaces it once it arrives and a
    later bar is never overwritten. None when there's a bar for `session` already, no history to extend,
    or the quote belongs to another session (e.g. today's, mid-session)."""
    if quote is None or not quote.price or last_bar is None or last_bar >= session:
        return None
    return quote.price if session_date(quote.as_of) == session else None


def provisional_session_bar(last_bar: date | None, quote: Quote | None, session: date) -> Bar | None:
    """`session`'s daily bar from a quote's regular-session open/high/low/close while Yahoo's is late
    (B-175), under the same rule as session_close_from_quote. For display only, never stored; the
    quote carries no volume, so `v` is None."""
    close = session_close_from_quote(last_bar, quote, session)
    if close is None:
        return None
    o = quote.open or close
    return Bar(ts=datetime.combine(session, datetime.min.time(), NY).astimezone(UTC), o=o,
               h=max(quote.high or close, o, close), l=min(quote.low or close, o, close), c=close,
               v=None)  # type: ignore[arg-type]


class MarketService:
    def __init__(self, engine: Engine, settings: Settings, quote_providers: list, history_provider,
                 fundamentals_providers: list, sec=None, directory=None, profile_provider=None, figi=None):
        self.engine = engine
        self.settings = settings
        self.quote_providers = quote_providers
        self.history_provider = history_provider
        self.fundamentals_providers = fundamentals_providers
        self.sec = sec
        self.directory = directory  # FinnhubProvider (symbol_directory) or None
        self.profile_provider = profile_provider  # YahooProvider (get_info) or None
        self.figi = figi  # OpenFigiProvider (ISIN/CUSIP -> ticker) or None
        # symbol -> (monotonic time, next-year EPS) of the last estimate trend Yahoo sent, for Research or here
        self._held_estimates: dict[str, tuple[float, float]] = {}
        self._behind: dict[str, float] = {}  # symbol -> monotonic time bars last came back short of the last session

    # -- quotes ---------------------------------------------------------------
    def get_quotes(self, symbols: list[str], max_age_s: int | None = None) -> tuple[dict[str, Quote], dict[str, str]]:
        """Return (quotes, errors). Errors map symbol -> reason for symbols no provider resolved."""
        symbols = list(dict.fromkeys(symbols))
        max_age = timedelta(seconds=self.settings.quote_max_age_s if max_age_s is None else max_age_s)
        now = datetime.now(UTC)
        status = market_status(now)
        last_close = datetime.fromisoformat(status["last_close"])

        quotes: dict[str, Quote] = {}
        with session_scope(self.engine) as s:
            for row in s.scalars(select(QuoteCache).where(QuoteCache.symbol.in_(symbols))):
                fresh = now - row.fetched_at <= max_age
                settled = status["session"] == "closed" and row.as_of >= last_close - timedelta(minutes=1)
                if fresh or settled:
                    quotes[row.symbol] = Quote(row.symbol, row.price, row.prev_close, row.open, row.high, row.low,
                                               row.as_of, row.source, row.delayed)

        missing = [s for s in symbols if s not in quotes]
        errors: dict[str, str] = {}
        providers = self.quote_providers
        if len(missing) >= BATCH_FIRST_MIN:
            # Many symbols: a batch provider answers in one request and spares Finnhub's 60 calls/minute
            # for streaming, metrics and events.
            providers = sorted(providers, key=lambda p: not getattr(p, "batch_quotes", False))
        for provider in providers:
            if not missing:
                break
            try:
                got = provider.get_quotes(missing)
            except ProviderError as e:
                for sym in missing:
                    errors[sym] = str(e)
                continue
            quotes.update(got)
            self.store_quotes(got.values())
            missing = [s for s in missing if s not in got]
        for sym in missing:
            errors.setdefault(sym, "unknown symbol or no provider returned a quote")
        for sym in quotes:
            errors.pop(sym, None)
        return self.attach_extended(self.mark_ex_dividends(self.fix_index_prev_close(quotes)), status), errors

    def fix_index_prev_close(self, quotes: dict[str, Quote]) -> dict[str, Quote]:
        """An index quote whose previous close is its own session's close (^VIX after the 12-24 close) is
        measured from the prior session's daily bar, as the Markets gauge is (own_close, B-287). Reads
        the cache only, and needs the quoted session's bar too: it shows the prior one had settled.
        Indices alone, since a stock's stored bar can be on another basis (a split, a dividend)."""
        days = {s: session_date(q.as_of) for s, q in quotes.items() if s.startswith("^") and q.prev_close}
        if not days:
            return quotes
        closes: dict[str, dict[date, float]] = {s: {} for s in days}
        lo = datetime.combine(min(days.values()) - timedelta(days=10), datetime.min.time(), UTC)
        with session_scope(self.engine) as s:
            for sym, ts, c in s.execute(select(PriceBar.symbol, PriceBar.ts, PriceBar.c).where(
                    PriceBar.symbol.in_(list(days)), PriceBar.interval == "1d", PriceBar.ts >= lo)):
                closes[sym][_aware(ts).astimezone(NY).date()] = c
        out = dict(quotes)
        for sym, d in days.items():
            q, before = quotes[sym], session_before(d)
            bars = session_closes(closes[sym])
            if d in bars and own_close(q.prev_close, q.price, bars, d, before):
                out[sym] = replace(q, prev_close=bars[before])
        return out

    def mark_ex_dividends(self, quotes: dict[str, Quote]) -> dict[str, Quote]:
        """On a symbol's ex-dividend session, measure the day from the unadjusted previous close and
        say what went ex (B-248). Yahoo's previous close is dividend-adjusted on an ex-date (close − cash),
        so its change is the total return, not the price move the daily bars show; the dividend is
        accrued as income on its own (dividends.accrue), so leaving it in the move would count it twice.
        Ex-dates come from the stored dividend history and declared calendar; the unadjusted close is
        the stored daily bar. Reads the cache only; quotes it can't place are left as they are."""
        days = {sym: session_date(q.as_of) for sym, q in quotes.items() if q.prev_close}
        if not days:
            return quotes
        lo, hi = min(days.values()), max(days.values())
        with session_scope(self.engine) as s:
            hist = {r.symbol: sorted((date.fromisoformat(d), a) for d, a in r.data or [])
                    for r in s.scalars(select(DividendHistory).where(DividendHistory.symbol.in_(list(days))))}
            declared = set(s.execute(select(Event.symbol, Event.d).where(
                Event.symbol.in_(list(days)), Event.kind == "ex_dividend", Event.d >= lo, Event.d <= hi)).all())
        # (amount, whether the history holds that ex-date's own row rather than the last one's amount)
        due: dict[str, tuple[float, bool]] = {}
        for sym, d in days.items():
            rows = hist.get(sym, [])
            if own := [a for x, a in rows if x == d and a > 0]:
                due[sym] = (own[-1], True)
            elif (sym, d) in declared and (before := [a for x, a in rows if x < d and a > 0]):
                due[sym] = (before[-1], False)
        if not due:
            return quotes
        closes = self._closes_on({sym: session_before(days[sym]) for sym in due})
        out = dict(quotes)
        for sym, (amount, exact) in due.items():
            q, c = quotes[sym], closes.get(sym)
            if not c:
                continue
            gap, tol = c - q.prev_close, 0.011 + 0.02 * amount
            if abs(gap) <= tol:  # the provider's previous close is already the unadjusted one
                out[sym] = replace(q, ex_dividend=amount)
            elif abs(gap - amount) <= tol or (not exact and 0.5 * amount <= gap <= 2 * amount):
                # Adjusted by the cash that went ex; a declared ex-date the history doesn't show yet
                # (an ETF's varying payout) takes the gap itself as its amount.
                out[sym] = replace(q, prev_close=c, ex_dividend=amount if abs(gap - amount) <= tol else round(gap, 4))
        return out

    def _closes_on(self, sessions: dict[str, date]) -> dict[str, float]:
        """Stored daily close per symbol on the given session, where there is one."""
        if not sessions:
            return {}
        lo = datetime.combine(min(sessions.values()) - timedelta(days=3), datetime.min.time(), UTC)
        out: dict[str, float] = {}
        with session_scope(self.engine) as s:
            for sym, ts, c in s.execute(select(PriceBar.symbol, PriceBar.ts, PriceBar.c).where(
                    PriceBar.symbol.in_(list(sessions)), PriceBar.interval == "1d", PriceBar.ts >= lo)):
                if _aware(ts).astimezone(NY).date() == sessions[sym]:
                    out[sym] = c
        return out

    def attach_extended(self, quotes: dict[str, Quote], status: dict | None = None) -> dict[str, Quote]:
        """Add pre-market / after-hours prices traded since the last regular close (none during the
        regular session). Cached; refreshed from Yahoo in one batch when stale. Best effort."""
        status = status or market_status()
        if status["session"] == "regular" or not quotes:
            return {s: q.without_ext() if q.ext_price is not None else q for s, q in quotes.items()}
        now = datetime.now(UTC)
        since = datetime.fromisoformat(status["last_close"])
        max_age = timedelta(seconds=EXT_MAX_AGE[status["session"]])
        with session_scope(self.engine) as s:
            rows = {r.symbol: (r.session, r.price, r.as_of, r.fetched_at)
                    for r in s.scalars(select(ExtQuote).where(ExtQuote.symbol.in_(list(quotes))))}
        stale = [sym for sym in quotes if sym not in rows or now - rows[sym][3] > max_age]
        fetch = getattr(self.profile_provider, "get_extended", None)
        if stale and fetch:
            try:
                got = fetch(stale)
            except ProviderError as e:  # keep serving what's cached
                log.warning("extended-hours quotes: %s", e)
            else:
                self.store_extended({sym: got.get(sym) for sym in stale}, now)
                for sym in stale:
                    if sym in got:
                        rows[sym] = (*got[sym], now)
        out = {}
        for sym, q in quotes.items():
            ext = rows.get(sym)
            if ext and ext[2] > since and (q.ext_as_of is None or ext[2] > q.ext_as_of):
                q = replace(q, ext_session=ext[0], ext_price=ext[1], ext_as_of=ext[2])
            elif q.ext_as_of is not None and q.ext_as_of <= since:
                q = q.without_ext()
            out[sym] = q
        return out

    def store_extended(self, ext: dict[str, tuple[str, float, datetime] | Quote | None], now: datetime | None = None) -> None:
        """Cache extended-hours prices; None records that a symbol had none (so it isn't re-asked)."""
        now = now or datetime.now(UTC)
        rows = []
        for sym, e in ext.items():
            if isinstance(e, Quote):
                e = (e.ext_session, e.ext_price, e.ext_as_of) if e.ext_price is not None else None
            # "none" rows keep the fetch time but an as_of that never counts as recent.
            rows.append(dict(symbol=sym, session=e[0] if e else "none", price=e[1] if e else 0.0,
                             as_of=e[2] if e else datetime(1970, 1, 1, tzinfo=UTC), fetched_at=now))
        if rows:
            with session_scope(self.engine) as s:
                stmt = insert(ExtQuote).values(rows)
                s.execute(stmt.on_conflict_do_update(index_elements=["symbol"], set_={
                    c: stmt.excluded[c] for c in rows[0] if c != "symbol"}))

    def cached_quotes(self, symbols: list[str], max_age_s: int) -> dict[str, Quote]:
        """Quotes already in the cache and younger than `max_age_s`; never calls a provider."""
        now = datetime.now(UTC)
        with session_scope(self.engine) as s:
            quotes = {r.symbol: Quote(r.symbol, r.price, r.prev_close, r.open, r.high, r.low, r.as_of, r.source, r.delayed)
                      for r in s.scalars(select(QuoteCache).where(QuoteCache.symbol.in_(symbols)))
                      if (now - r.fetched_at).total_seconds() <= max_age_s}
        return self.mark_ex_dividends(self.fix_index_prev_close(quotes))

    def store_quotes(self, quotes) -> None:
        rows = [dict(symbol=q.symbol, price=q.price, prev_close=q.prev_close, open=q.open, high=q.high, low=q.low,
                     as_of=q.as_of, source=q.source, delayed=q.delayed, fetched_at=datetime.now(UTC))
                for q in quotes]
        if not rows:
            return
        with session_scope(self.engine) as s:
            stmt = insert(QuoteCache).values(rows)
            s.execute(stmt.on_conflict_do_update(index_elements=["symbol"], set_={
                c: stmt.excluded[c] for c in rows[0] if c != "symbol"}))

    # -- history --------------------------------------------------------------
    def get_history(self, symbol: str, period: str = "1y", interval: str = "1d") -> list[Bar]:
        if period not in PERIODS and period not in ("max", "ytd"):
            raise ArgusError("INVALID_ARG", f"Unknown period '{period}'.", hint=f"Use one of {', '.join(PERIODS)}, ytd, max")
        now = datetime.now(UTC)
        if period == "max":
            start = datetime(1970, 1, 2, tzinfo=UTC)
        elif period == "ytd":
            start = datetime(now.astimezone(NY).year, 1, 1, tzinfo=NY).astimezone(UTC)
        else:
            start = now - timedelta(days=PERIODS[period])
        if interval != "1d":
            return self._fetch_history(symbol, start, None, interval)
        self._ensure_daily_bars([symbol], start)
        with session_scope(self.engine) as s:
            rows = s.execute(select(PriceBar.ts, PriceBar.o, PriceBar.h, PriceBar.l, PriceBar.c, PriceBar.v).where(
                PriceBar.symbol == symbol, PriceBar.interval == "1d", PriceBar.ts >= start).order_by(PriceBar.ts))
            return [Bar(*r) for r in rows]

    def daily_closes(self, symbol: str, start: date) -> dict[date, float]:
        """Close per New York trading date from `start` on (cached daily bars)."""
        return self.daily_closes_many([symbol], start).get(symbol, {})

    def recheck_daily(self, symbol: str) -> None:
        """Let the next history read ask Yahoo again now, not after BEHIND_RETRY_S."""
        self._behind.pop(symbol, None)

    def daily_closes_many(self, symbols: list[str], start: date) -> dict[str, dict[date, float]]:
        """Closes for many symbols at once: missing history downloads in parallel, then one query
        reads everything. (SQLite reads stay on this thread: Python's sqlite3 hands the GIL back and
        forth per row, so threaded reads of big results run many times slower than sequential ones.)"""
        start_dt = datetime.combine(start - timedelta(days=7), datetime.min.time(), UTC)
        self._ensure_daily_bars(symbols, start_dt)
        out: dict[str, dict[date, float]] = {s: {} for s in symbols}
        with session_scope(self.engine) as s:
            for sym, ts, c in s.execute(select(PriceBar.symbol, PriceBar.ts, PriceBar.c).where(
                    PriceBar.symbol.in_(symbols), PriceBar.interval == "1d", PriceBar.ts >= start_dt)
                    .order_by(PriceBar.symbol, PriceBar.ts)):
                d = ts.astimezone(NY).date()
                if d >= start:
                    out[sym][d] = c
        return out

    def session_range(self, symbol: str, d: date) -> tuple[float | None, float | None] | None:
        """(high, low) of `symbol`'s stored daily bar for New York date `d`, or None (no download)."""
        lo = datetime.combine(d - timedelta(days=1), datetime.min.time(), UTC)
        hi = datetime.combine(d + timedelta(days=2), datetime.min.time(), UTC)
        with session_scope(self.engine) as s:
            for ts, h, l in s.execute(select(PriceBar.ts, PriceBar.h, PriceBar.l).where(
                    PriceBar.symbol == symbol, PriceBar.interval == "1d", PriceBar.ts >= lo, PriceBar.ts < hi)):
                if ts.astimezone(NY).date() == d:
                    return h, l
        return None

    def _ensure_daily_bars(self, symbols: list[str], start: datetime) -> None:
        """Download whatever daily history the cache lacks from `start` to the last close."""
        now = datetime.now(UTC)
        last_session = datetime.fromisoformat(market_status(now)["last_close"]) - timedelta(hours=12)
        with session_scope(self.engine) as s:
            cov = {sym: (lo, hi) for sym, lo, hi in s.execute(
                select(PriceBar.symbol, func.min(PriceBar.ts), func.max(PriceBar.ts))
                .where(PriceBar.symbol.in_(symbols), PriceBar.interval == "1d").group_by(PriceBar.symbol))}
            # "Yahoo has nothing before X": recent listings would otherwise re-download on every call.
            listed = {r.key.split(":", 1)[1]: r.at for r in s.scalars(select(RefreshLog).where(
                RefreshLog.key.in_([f"bars-first:{x}" for x in symbols])))}
        todo: dict[str, datetime] = {}
        for sym in symbols:
            first, last = cov.get(sym, (None, None))
            first, last = (_aware(first), _aware(last)) if first else (None, None)
            earliest = _aware(listed[sym]) if sym in listed else None
            if first is None:
                todo[sym] = start
            elif first > start + timedelta(days=5) and not (earliest and first <= earliest + timedelta(days=1)):
                todo[sym] = start
            elif last < last_session and time.monotonic() - self._behind.get(sym, -BEHIND_RETRY_S) >= BEHIND_RETRY_S:
                todo[sym] = last - timedelta(days=3)  # re-fetch a few bars to pick up late corrections
        if not todo:
            return
        if len(todo) == 1:
            fetched = {sym: self._fetch_history(sym, frm, None, "1d") for sym, frm in todo.items()}
        else:
            with ThreadPoolExecutor(max_workers=8) as pool:  # network only; storing happens below
                fetched = dict(zip(todo, pool.map(lambda kv: self._fetch_history(kv[0], kv[1], None, "1d"),
                                                  todo.items())))
        for sym, bars in fetched.items():
            if sym in cov and self._rebased(sym, bars):
                # Yahoo re-based the history (a split): every cached bar is on the old basis, so the
                # symbol's whole range is downloaded again and replaces them.
                try:
                    bars = self._fetch_history(sym, min(_aware(cov[sym][0]), todo[sym]), None, "1d")
                except ArgusError as e:  # keep the old bars; retried after BEHIND_RETRY_S
                    log.warning("re-based history %s: %s", sym, e)
                    self._behind[sym] = time.monotonic()
                    continue
                log.info("%s: Yahoo re-based its history (split); replacing the cached daily bars", sym)
                self._store_bars(sym, "1d", bars, replace=True)
            else:
                self._store_bars(sym, "1d", bars)
            if not any(b.ts >= last_session and b.complete for b in bars):
                self._behind[sym] = time.monotonic()
            else:
                self._behind.pop(sym, None)
            if bars and todo[sym] == start and bars[0].ts > start + timedelta(days=5):
                with session_scope(self.engine) as s:
                    upsert(s, RefreshLog, key=f"bars-first:{sym}", at=bars[0].ts)

    def _fetch_history(self, symbol, start, end, interval) -> list[Bar]:
        if self.history_provider is None:
            raise ArgusError("NOT_CONFIGURED", "No price history provider.")
        try:
            return self.history_provider.get_history(symbol, start, end, interval)
        except ProviderError as e:
            raise ArgusError("PROVIDER_ERROR", str(e), hint="Yahoo may be rate limiting; retry shortly.") from e

    def _rebased(self, symbol: str, bars: list[Bar]) -> bool:
        """True when fetched daily bars disagree with the cached closes for the same sessions by a
        split-like factor: Yahoo has adjusted the history for a split the cache predates (B-140)."""
        fresh = {b.ts.astimezone(NY).date(): b.c for b in bars if b.complete}
        if not fresh:
            return False
        lo = min(b.ts for b in bars) - timedelta(days=1)
        with session_scope(self.engine) as s:
            for ts, c in s.execute(select(PriceBar.ts, PriceBar.c).where(
                    PriceBar.symbol == symbol, PriceBar.interval == "1d", PriceBar.ts >= lo)):
                d = _aware(ts).astimezone(NY).date()
                if d in fresh and rebased(c, fresh[d]):
                    return True
        return False

    def _store_bars(self, symbol: str, interval: str, bars: list[Bar], replace: bool = False) -> None:
        """Upsert bars and record the splits they carry. `replace` drops the symbol's cached bars
        first (a re-based history) and expires its cached dividend history, whose per-share amounts
        were on the old basis too."""
        # An incomplete bar is skipped, never stored over a good one; the rest of the batch still lands.
        rows = [dict(symbol=symbol, interval=interval, ts=b.ts, o=b.o, h=b.h, l=b.l, c=b.c, v=b.v)
                for b in bars if b.complete]
        if not rows:
            return
        splits = {b.ts.astimezone(NY).date(): b.split for b in bars if b.split and b.split > 0}
        with session_scope(self.engine) as s:
            if replace:
                s.execute(delete(PriceBar).where(PriceBar.symbol == symbol, PriceBar.interval == interval))
                expired = datetime(1970, 1, 1, tzinfo=UTC)
                s.execute(update(DividendHistory).where(DividendHistory.symbol == symbol).values(as_of=expired))
            for d, ratio in splits.items():
                upsert(s, StockSplit, symbol=symbol, d=d, ratio=ratio)
            for i in range(0, len(rows), 500):
                stmt = insert(PriceBar).values(rows[i:i + 500])
                s.execute(stmt.on_conflict_do_update(index_elements=["symbol", "interval", "ts"], set_={
                    c: stmt.excluded[c] for c in ("o", "h", "l", "c", "v")}))

    def splits(self, symbols: list[str]) -> dict[str, list[tuple[date, float]]]:
        """Splits Yahoo has reported for these symbols (as recorded from downloaded history), oldest first."""
        out: dict[str, list[tuple[date, float]]] = {}
        with session_scope(self.engine) as s:
            for sym, d, ratio in s.execute(select(StockSplit.symbol, StockSplit.d, StockSplit.ratio)
                                           .where(StockSplit.symbol.in_(symbols)).order_by(StockSplit.d)):
                out.setdefault(sym, []).append((d, ratio))
        return out

    def split_suspects(self, quotes: dict[str, Quote]) -> dict[str, tuple[date, float]]:
        """Symbols whose quote's previous close disagrees with the stored close of that same session by a
        split-like factor: a split Yahoo's history hasn't caught up with (its quotes adjust first).
        Maps symbol -> (the quote's session, likely ratio). When the quote's own session is stored on the
        old basis too, the split comes after it (a pre-market quote is still the last session's close,
        already adjusted), so the date is the next session. Reads the cache only."""
        prev = {sym: session_before(session_date(q.as_of)) for sym, q in quotes.items() if q.prev_close}
        closes = self._closes_on(prev)
        out = {}
        for sym, d in prev.items():
            c, pc = closes.get(sym), quotes[sym].prev_close
            if c and rebased(c, pc):
                out[sym] = (session_date(quotes[sym].as_of), clean_ratio(c / pc))
        own = self._closes_on({sym: d for sym, (d, _) in out.items()})
        for sym, c in own.items():
            if rebased(c, quotes[sym].price):
                out[sym] = (session_on_or_after(out[sym][0] + timedelta(days=1)), out[sym][1])
        return out

    # -- fundamentals ---------------------------------------------------------
    def get_fundamentals(self, symbol: str, fields: list[str] | None = None, refresh: bool = False,
                         price: float | None = None) -> dict:
        """One symbol's stored or fetched metrics. P/E is `price` (a quote the caller just fetched) ÷ EPS,
        else the latest price Argus holds (last_prices)."""
        unknown = [f for f in fields or [] if f not in METRIC_FIELDS]
        if unknown:
            raise ArgusError("INVALID_ARG", f"Unknown fields: {', '.join(unknown)}", hint=f"Valid: {', '.join(METRIC_FIELDS)}")
        cached = self._cached_rows([symbol]).get(symbol)
        if not cached or not cached["fresh"] or refresh:
            fetched, errors = self._fetch_fundamentals(symbol)
            # Read again: another view may have stored a better answer meanwhile.
            self._store_answer(symbol, fetched, errors, self._cached_rows([symbol]).get(symbol))
            cached = self._cached_rows([symbol]).get(symbol)  # a stale row beats nothing
            if not cached:
                raise ArgusError("PROVIDER_ERROR", f"No fundamentals for {symbol}.", hint="; ".join(errors.values()) or None)
        metrics, sources, as_of = cached["metrics"], cached["sources"], cached["as_of"]
        price = price or self.last_prices([symbol]).get(symbol)
        metrics, sources = with_pe_forward(*with_pe(metrics, sources, price), price)
        if rng := self.post_split_ranges([symbol]).get(symbol):
            metrics, sources = with_range(metrics, sources, rng)
        wanted = fields or list(METRIC_FIELDS)
        return {
            "symbol": symbol,
            "as_of": as_of.isoformat(),
            "metrics": {f: metrics.get(f) for f in wanted},
            "sources": {f: sources[f] for f in wanted if f in sources},
            "sec": sec_coverage(sources.get("_sec")),
            "errors": dict(sources.get("_errors") or {}),
            **({"beta_basis": beta_basis(metrics, sources)} if "beta" in wanted else {}),
        }

    def cached_fundamentals(self, symbols: list[str]) -> dict[str, dict]:
        """Whatever the cache holds for these symbols, in one query; `fresh` says if it's current. P/E is
        worked out from the latest price (with_pe)."""
        out = self._cached_rows(symbols)
        prices = self.last_prices(list(out))
        ranges = self.post_split_ranges(list(out))
        for sym, c in out.items():
            c["metrics"], c["sources"] = with_pe_forward(*with_pe(c["metrics"], c["sources"], prices.get(sym)),
                                                         prices.get(sym))
            if sym in ranges:
                c["metrics"], c["sources"] = with_range(c["metrics"], c["sources"], ranges[sym])
        return out

    def post_split_ranges(self, symbols: list[str]) -> dict[str, tuple[float, float]]:
        """52-week (low, high) from the cached daily bars for symbols that split within the last year:
        providers keep serving pre-split extremes for a while (Yahoo still gave QUAL 54.75-228.13 after
        its 4:1), while the cached bars are on the post-split basis once the history is re-based."""
        since = datetime.now(UTC) - timedelta(days=365)
        recent = [sym for sym, ev in self.splits(symbols).items() if any(d > since.date() for d, _ in ev)]
        if not recent:
            return {}
        with session_scope(self.engine) as s:
            rows = s.execute(select(PriceBar.symbol, func.min(PriceBar.ts), func.min(PriceBar.l), func.max(PriceBar.h))
                             .where(PriceBar.symbol.in_(recent), PriceBar.interval == "1d", PriceBar.ts >= since)
                             .group_by(PriceBar.symbol)).all()
        # Only a full year of bars gives the 52-week range.
        return {sym: (lo, hi) for sym, first, lo, hi in rows if _aware(first) <= since + timedelta(days=7)}

    def last_prices(self, symbols: list[str]) -> dict[str, float]:
        """The latest price Argus holds for each symbol, without calling a provider: the cached quote or
        the last daily close, whichever is newer."""
        latest: dict[str, tuple[datetime, float]] = {}
        with session_scope(self.engine) as s:
            for sym, as_of, price in s.execute(select(QuoteCache.symbol, QuoteCache.as_of, QuoteCache.price)
                                               .where(QuoteCache.symbol.in_(symbols))):
                if price:
                    latest[sym] = (_aware(as_of), price)
            last_bar = (select(PriceBar.symbol, func.max(PriceBar.ts).label("ts"))
                        .where(PriceBar.symbol.in_(symbols), PriceBar.interval == "1d").group_by(PriceBar.symbol)
                        .subquery())
            for sym, ts, close in s.execute(select(PriceBar.symbol, PriceBar.ts, PriceBar.c).join(
                    last_bar, (PriceBar.symbol == last_bar.c.symbol) & (PriceBar.ts == last_bar.c.ts))
                    .where(PriceBar.interval == "1d")):
                if close and (sym not in latest or _aware(ts) > latest[sym][0]):
                    latest[sym] = (_aware(ts), close)
        return {sym: price for sym, (_, price) in latest.items()}

    def _cached_rows(self, symbols: list[str]) -> dict[str, dict]:
        """The stored rows as merged (the provider's P/E, before with_pe). `fresh` lasts a day, or until the
        next try when a source failed (_next_try)."""
        now = datetime.now(UTC)
        out: dict[str, dict] = {}
        with session_scope(self.engine) as s:
            for row in s.scalars(select(Fundamental).where(Fundamental.symbol.in_(symbols))):
                metrics, sources = self._with_held_estimate(
                    row.symbol, *without_wrong_fund_pb(row.metrics, row.sources))
                retry = sources.get("_retry")
                if retry and retry["version"] == FUNDAMENTALS_VERSION:
                    fresh = now < datetime.fromisoformat(retry["at"])
                else:
                    fresh = (sources.get("_version") == FUNDAMENTALS_VERSION
                             and now - row.as_of < timedelta(seconds=self.settings.fundamentals_max_age_s))
                out[row.symbol] = {"metrics": metrics, "sources": sources, "as_of": row.as_of, "fresh": fresh}
        return out

    def refresh_fundamentals(self, symbols: list[str], workers: int = 6) -> dict[str, str]:
        """Fetch and store fundamentals for many symbols: network calls in parallel (Finnhub's own
        rate limiter paces them), writes on this thread. Returns {symbol: error} for failures."""
        if not symbols:
            return {}
        with ThreadPoolExecutor(max_workers=min(workers, len(symbols))) as pool:
            results = dict(zip(symbols, pool.map(self._fetch_fundamentals, symbols)))
        cached = self._cached_rows(symbols)
        failed = {}
        for sym, (fetched, errors) in results.items():
            self._store_answer(sym, fetched, errors, cached.get(sym))
            if not fetched:
                failed[sym] = "; ".join(errors.values()) or "no data"
        return failed

    def fetch_fundamentals(self, symbol: str) -> tuple[tuple[dict, dict] | None, dict[str, str]]:
        """The network half of a refresh, safe on a worker thread; hand the result to
        save_fundamentals on the calling thread."""
        return self._fetch_fundamentals(symbol)

    def save_fundamentals(self, symbol: str, result: tuple[tuple[dict, dict] | None, dict[str, str]]) -> dict | None:
        """Store what fetch_fundamentals got; returns the cached entry (stale if the fetch got nothing)."""
        self._store_answer(symbol, *result, self._cached_rows([symbol]).get(symbol))
        return self.cached_fundamentals([symbol]).get(symbol)

    def _sec_metrics(self, symbol: str) -> dict:
        """Figures Argus computes from SEC filings, which beat the providers' versions: Yahoo's
        freeCashflow is levered FCF (after interest), a fraction of MSFT's reported OCF - capex."""
        if self.sec is None or not self.settings.sec_user_agent:
            return {}
        try:
            fin = self.sec.get_financials(symbol, "quarterly", 8)  # 8 for TTM EPS growth
        except ProviderError as e:
            if "not found in EDGAR" in str(e) or "no XBRL" in str(e):
                return {}  # ETFs, funds and foreign filers: the providers' figures stand
            raise
        fcf = ttm_free_cash_flow(fin)
        ttm = ttm_figures(fin)
        # Which quarters the SEC figures cover, kept beside the sources (see sec_coverage).
        last4 = [p["period_end"] for p in fin["periods"][:4]]
        meta = {"latest_period": fin["periods"][0]["period_end"] if fin.get("periods") else None,
                "fcf_ttm_quarters": last4 if fcf else None,
                "ttm_quarters": last4 if any(f in ttm for f in SEC_WINDOW_FIELDS) else None}
        return {"_sec": meta} | ({"fcf_ttm": fcf[0]} if fcf else {}) | ttm

    def _fetch_fundamentals(self, symbol: str) -> tuple[tuple[dict, dict] | None, dict[str, str]]:
        """Ask every fundamentals provider and SEC at once (network only) and merge: SEC-derived
        figures first, then first non-null wins, except price-currency fields, where Yahoo goes
        first. None if nobody had anything."""
        def ask(source):
            name, get = source
            try:
                return name, get(symbol), None
            except ProviderError as e:
                return name, None, str(e)
        askers = [("sec", self._sec_metrics), *((p.name, p.get_metrics) for p in self.fundamentals_providers)]
        with ThreadPoolExecutor(max_workers=len(askers)) as pool:
            answers = list(pool.map(ask, askers))
        by_provider = {name: m for name, m, _ in answers if m is not None}
        errors = {name: e for name, _, e in answers if e}  # provider -> error
        sec = by_provider.get("sec")
        if sec and sec.get("_sec"):
            periods = [m["_period_end"] for n, m in by_provider.items() if n != "sec" and m.get("_period_end")]
            if provider_ahead_of_sec(sec["_sec"]["latest_period"], periods):
                # One window per figure family: the providers' newer quarter, not SEC's older one.
                by_provider["sec"] = {k: v for k, v in sec.items() if k not in (*SEC_WINDOW_FIELDS, "_signs")} | {
                    "_sec": sec["_sec"] | {"ttm_quarters": None}}
        names = [p.name for p in self.fundamentals_providers if p.name in by_provider]
        signs = by_provider.get("sec", {}).get("_signs", {})
        metrics, sources = {}, {}
        for field in METRIC_FIELDS:
            order = sorted(names, key=lambda n: n != "yahoo") if field in PRICE_CURRENCY_FIELDS else names
            order = ["sec", *order] if "sec" in by_provider else order
            for n in order:
                v = by_provider[n].get(field)
                if v is not None or (n == "sec" and field in SEC_NOT_MEANINGFUL and field in by_provider[n]):
                    if n != "sec" and field in signs and v * signs[field] < 0:
                        v, n = None, "sec"  # contradicted by SEC's income: blank, labelled as SEC's call
                    metrics[field], sources[field] = v, n
                    break
        if metrics and by_provider.get("sec", {}).get("_sec"):
            sources["_sec"] = by_provider["sec"]["_sec"]
        if metrics:
            self._forward_eps_from_estimates(symbol, metrics, sources, errors,
                                             fund=bool(by_provider.get("yahoo", {}).get("_fund")))
            if by_provider.get("yahoo", {}).get("_fund"):
                self._fund_pb(symbol, metrics, sources, errors)
        return ((metrics, sources) if metrics else None), errors

    def _forward_eps_from_estimates(self, symbol: str, metrics: dict, sources: dict, errors: dict[str, str],
                                    fund: bool) -> None:
        """Forward EPS as the analysts' next-fiscal-year consensus from the estimate trend, the figure
        Research → Estimates shows as +1y. It wins over the providers' forward EPS: Yahoo's `forwardEps`
        is on another horizon/basis (META 35.56 vs +1y 33.71, B-264), so which one showed used to depend
        on whether Yahoo's summary answered. The providers' figure stays only as the fallback, under its
        own source, when the trend has none; `errors["estimates"]` then says why: Yahoo has no estimate, or the
        request failed (get_analyst's `eps_trend` is None; a fund has none to ask for). Stored with the row,
        so every view (one symbol, portfolio, watchlist, Compare) shows the same figure (B-258); forward
        P/E follows on read (with_pe_forward). Network only: runs on the fetch's worker thread."""
        get = getattr(self.profile_provider, "get_analyst", None)
        if get is None:
            return
        try:
            trend = (get(symbol) or {}).get("eps_trend")
        except Exception as e:  # noqa: BLE001 - the rest of the fundamentals still stand
            errors["estimates"] = short_reason(e)
            return
        if trend is None and not fund:
            errors["estimates"] = "the request for Yahoo's EPS estimates failed"
            return
        self.hold_estimate(symbol, trend)
        eps, why = next_year_eps(trend or {})
        if why:
            errors["estimates"] = why
        else:
            metrics["eps_forward"], sources["eps_forward"] = eps, "estimates"

    def hold_estimate(self, symbol: str, trend: dict | None) -> None:
        """Remember the next-year EPS of an estimate trend Yahoo just sent, here or for Research, in case the
        next request for it fails (B-310). None, a failed request, leaves the last one."""
        if trend is None:
            return
        eps, _ = next_year_eps(trend)
        if eps is None:
            self._held_estimates.pop(symbol, None)
        else:
            self._held_estimates[symbol] = (time.monotonic(), eps)

    def _with_held_estimate(self, symbol: str, metrics: dict, sources: dict) -> tuple[dict, dict]:
        """A row whose estimate request failed, with the one Argus holds (Research shows the same figure), under
        the same source. The row is still due for another try."""
        errors, held = sources.get("_errors") or {}, self._held_estimates.get(symbol)
        if "estimates" not in failed_sources(errors) or not held or time.monotonic() - held[0] > HELD_ESTIMATE_MAX_AGE_S:
            return metrics, sources
        metrics = {k: v for k, v in metrics.items() if k != "pe_forward"} | {"eps_forward": held[1]}
        sources = {k: v for k, v in sources.items() if k != "pe_forward"} | {
            "eps_forward": "estimates", "_errors": {k: v for k, v in errors.items() if k != "estimates"}}
        return metrics, sources

    def _fund_pb(self, symbol: str, metrics: dict, sources: dict, errors: dict[str, str]) -> None:
        """A fund's P/B from what it holds (FUND_PB_SOURCE), blank when Yahoo has none. Network only."""
        metrics.pop("pb", None)
        sources.pop("pb", None)
        get = getattr(self.profile_provider, "get_fund_pb", None)
        if get is None:
            return
        try:
            pb = get(symbol)
        except ProviderError as e:
            errors[FUND_PB_SOURCE] = short_reason(e)
            return
        if pb is not None:
            metrics["pb"], sources["pb"] = pb, FUND_PB_SOURCE

    def _store_answer(self, symbol: str, fetched: tuple[dict, dict] | None, errors: dict[str, str],
                      previous: dict | None) -> None:
        """Store what a fetch got. With nothing at all the row stays as it was, but says so and waits for its
        next try like any other failure."""
        if fetched:
            self._store_fundamentals(symbol, *fetched, errors, previous)
        elif previous:
            sources = previous["sources"] | {"_retry": _next_try(previous),
                                             "_errors": (previous["sources"].get("_errors") or {}) | errors}
            with session_scope(self.engine) as s:
                upsert(s, Fundamental, symbol=symbol, as_of=previous["as_of"], metrics=previous["metrics"], sources=sources)

    def _store_fundamentals(self, symbol: str, metrics: dict, sources: dict, errors: dict[str, str] | None = None,
                            previous: dict | None = None) -> None:
        """Store a fresh merge. Fields from a provider that failed this time keep their last values
        (a Finnhub rate-limit hiccup shouldn't blank growth and momentum for a day). SEC's figures also
        beat the fallback a provider supplied this time. The failures are kept too (`_errors`), with when
        to ask again (`_retry`)."""
        broken = failed_sources(errors)
        if broken and previous:
            metrics, sources = dict(metrics), dict(sources)
            for field, src in previous["sources"].items():
                if field == "_sec":  # SEC's coverage goes with its kept figures
                    if "sec" in broken:
                        sources.setdefault(field, src)
                    continue
                if field.startswith("_"):
                    continue
                # The estimate that failed this time beats the providers' fallback forward EPS (B-264).
                wins = field not in metrics or src == "sec" or (src == "estimates" and sources.get(field) != src)
                # Without Yahoo's company data a fund isn't known as one, so its P/B wasn't asked for.
                failed = src in broken or (src == FUND_PB_SOURCE and "yahoo" in broken)
                if failed and wins and previous["metrics"].get(field) is not None:
                    metrics[field], sources[field] = previous["metrics"][field], src
        if sources.get("eps_forward") == "estimates" and sources.get("pe_forward") != "estimates":
            # A provider's forward P/E is on its own forward EPS: worked out from the estimate on read.
            metrics, sources = dict(metrics), dict(sources)
            metrics.pop("pe_forward", None)
            sources.pop("pe_forward", None)
        metrics, sources = with_fcf_margin(metrics, sources)
        # The sources that failed or answered with nothing, so a cached read still says why a field is empty.
        sources = sources | {"_version": FUNDAMENTALS_VERSION} | ({"_errors": dict(errors)} if errors else {}) \
            | ({"_retry": _next_try(previous)} if broken else {})
        with session_scope(self.engine) as s:
            upsert(s, Fundamental, symbol=symbol, as_of=datetime.now(UTC), metrics=metrics, sources=sources)

    def get_financials(self, symbol: str, period: str = "quarterly", limit: int = 8, filing_status: bool = True) -> dict:
        """SEC's statements; with `filing_status` (one more cached EDGAR request), when the next report
        is due and whether it's overdue, which also counts toward `stale`, and `recent_filings` from
        the same request."""
        if self.sec is None:
            raise ArgusError("NOT_CONFIGURED", "SEC EDGAR provider is not configured.")
        if not self.settings.sec_user_agent:
            raise ArgusError("NOT_CONFIGURED", "Reported financials need SEC_USER_AGENT in .env.",
                             hint='SEC asks for a contact, e.g. SEC_USER_AGENT="argus you@example.com"; then restart.')
        try:
            fin = self.sec.get_financials(symbol, period, limit)
        except ProviderError as e:
            raise ArgusError("PROVIDER_ERROR", str(e)) from e
        if not filing_status:
            return {"symbol": symbol, "source": "sec", **fin}
        try:
            filings = self.sec.filings(symbol)
        except ProviderError as e:  # the statements stand without it
            log.warning("sec filing status for %s: %s", symbol, e)
            filings = None
        return {"symbol": symbol, "source": "sec", **with_filing_status(fin, filings and filings["status"]),
                "recent_filings": filings and filings["recent"]}

    # -- symbols --------------------------------------------------------------
    def search(self, query: str, limit: int = 10, prefer: set[str] | frozenset[str] = frozenset()) -> list[dict]:
        """Rank: exact ticker, then `prefer` (e.g. held/watched), listed before OTC, ticker prefix before a
        company-name word (closest word length first), stocks before funds, preferred shares last."""
        if self.directory is None:
            raise ArgusError("NOT_CONFIGURED", "Symbol search needs FINNHUB_API_KEY.")
        q = query.strip().upper()
        if not q:
            return []
        try:
            entries = self.directory.symbol_directory().values()
        except ProviderError as e:
            raise ArgusError("PROVIDER_ERROR", f"Symbol directory unavailable: {e}") from e
        scored = []
        for e in entries:
            name = (e.name or "").upper()
            word_len = 0
            if e.symbol.startswith(q):
                tier = 0
            elif words := [w for w in name.split() if w.startswith(q)]:
                tier, word_len = 1, min(map(len, words))
            elif len(q) >= 4 and q in name:
                tier = 2
            else:
                continue
            stock_first = 0 if tier == 0 or e.type in ("Common Stock", "ADR") else 1 if e.type == "ETP" else 2
            scored.append(((e.symbol != q, e.symbol not in prefer, ".PR" in e.symbol, e.exchange == "OOTC",
                            tier, word_len, stock_first, len(e.symbol.split(".")[0]), e.symbol), e))
        scored.sort(key=lambda x: x[0])
        return [{"symbol": e.symbol, "name": e.name, "type": e.type} for _, e in scored[:limit]]

    def refresh_instruments(self, symbols: list[str]) -> None:
        """Fill instrument type and sector/industry from the symbol directory and Yahoo profile."""
        directory = {}
        if self.directory is not None:
            try:
                directory = self.directory.symbol_directory()
            except ProviderError:
                directory = {}
        with session_scope(self.engine) as s:
            known = {i.symbol: i for i in s.scalars(select(Instrument).where(Instrument.symbol.in_(symbols)))}
        def fetch_info(sym: str) -> dict:
            try:
                return self.profile_provider.get_info(sym)
            except ProviderError:
                return {}

        todo = [x for x in symbols if not (known.get(x) and known[x].sector)] if self.profile_provider else []
        with ThreadPoolExecutor(max_workers=8) as pool:
            infos = dict(zip(todo, pool.map(fetch_info, todo)))
        rows = []
        for sym in symbols:
            inst = known.get(sym) or Instrument(symbol=sym)
            row = dict(symbol=sym, type=inst.type, name=inst.name, sector=inst.sector, industry=inst.industry)
            if info := directory.get(sym):
                row["type"], row["name"] = inst.type or info.type, inst.name or info.name
            if sym in infos:
                prof = infos[sym]
                row["sector"] = prof.get("sector") or ("ETF" if prof.get("quoteType") == "ETF" else None)
                row["industry"] = prof.get("industry") or prof.get("category")
            rows.append(row)
        # Upserted in a fresh transaction (portfolio loads call this concurrently), after the fetches.
        with session_scope(self.engine) as s:
            for row in rows:
                upsert(s, Instrument, **row, updated_at=datetime.now(UTC))
