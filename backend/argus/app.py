"""Service facade shared by the CLI and (from P1) the MCP server and web API.

Every public method returns plain JSON-serializable data or raises ArgusError.
"""

from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Callable

from sqlalchemy import Engine, select

from argus import access
from argus.config import Settings, load_settings
from argus.db import make_engine, session_scope, upsert
from argus.errors import ArgusError
from argus import indicators as indicators_mod
from argus.importers import investing
from argus.market_calendar import (NY, market_status, session_before, session_date, session_hours,
                                   sessions_between, trade_session)
from argus.models import (AuditLog, CompanyProfile, ValuationModel, DividendHistory, FundProfile, Instrument, PeerList, SecurityMap,
                          Target, TxnType)
from argus.providers.base import Bar, ProviderError, Quote, short_reason
from argus.providers.finnhub import FinnhubProvider
from argus.providers.openfigi import OpenFigiProvider, yahoo_symbol
from argus.providers.sec_edgar import SecEdgarProvider, match_issuer
from argus.providers.yahoo import FUND_TYPES, YahooProvider, analyst_gaps
from argus.services import analysis
from argus.services.accounts import AccountService
from argus.services import dividends as dividends_mod
from argus.services import earnings as earnings_mod
from argus.services import research as research_mod
from argus.services import screener as screener_mod
from argus.services import splits as splits_mod
from argus.services import risk as risk_mod
from argus.services import valuation as valuation_mod
from argus.providers.french import FrenchFactors
from argus.providers.macro import MacroProvider
from argus.services import market_context as context_mod
from argus.services.alerts import AlertService, sma_state
from argus.services import events as events_mod
from argus.services.events import EventsService
from argus.services.lots import build_positions
from argus.services import performance as performance_mod
from argus.services.market import (FUNDAMENTALS_RETRY_S, MarketService, beta_basis, provisional_session_bar,
                                   session_close_from_quote, with_pe)
from argus.services.notes import NoteService
from argus.services.portfolio import ALL, PortfolioService, TxnInput, position_to_dict
from argus.services.snapshot import AccountSnapshots, SnapshotService
from argus.services.watchlist import DEFAULT as DEFAULT_WATCHLIST, WatchlistService
from argus.symbols import is_plausible_symbol, normalize_symbol


log = logging.getLogger("argus.app")
FUND_RETRY_S = 15 * 60
SCREENER_RETRY_S = 5 * 60  # after a failed screener build, before a screen starts another
SCREEN_MAX_ROWS = 500  # rows per screener call; page through the rest with offset

RETURN_MONTHS = {"1M": 1, "3M": 3, "6M": 6, "1Y": 12, "5Y": 60}
# Momentum metric -> the chart range it is measured over, so the stock page's card and chart agree.
MOMENTUM_RANGES = {"return_1w_pct": "5D", "return_1m_pct": "1M", "return_3m_pct": "3M", "return_6m_pct": "6M",
                   "return_ytd_price_pct": "YTD", "return_1y_pct": "1Y"}


def _return_anchor(status: dict) -> date:
    """"Now" for a return: today during the regular session (the live price), else the last completed session."""
    return datetime.now(NY).date() if status["session"] == "regular" else date.fromisoformat(status["last_session"])


def range_bases(closes: list[tuple[date, float]], anchor: date, months: dict[str, int] = RETURN_MONTHS) -> dict:
    """Base close per range for returns ending at `anchor` (closes sorted by date): 1D the previous
    close, 5D five sessions back, month ranges the close on or before that calendar date, YTD last
    year's final close, Max the first close. A range reaching back before the history is None."""
    from argus.services.dividends import add_months

    before = [c for c in closes if c[0] < anchor]

    def on_or_before(d: date) -> dict | None:
        if not before or d < before[0][0]:
            return None
        day, close = next(c for c in reversed(before) if c[0] <= d)
        return {"date": day.isoformat(), "close": close}

    bases: dict[str, dict | None] = {
        "1D": {"date": before[-1][0].isoformat(), "close": before[-1][1]} if before else None,
        "5D": {"date": before[-5][0].isoformat(), "close": before[-5][1]} if len(before) >= 5 else None,
    }
    for label, n in months.items():
        bases[label] = on_or_before(add_months(anchor, -n))
    bases["YTD"] = on_or_before(date(anchor.year - 1, 12, 31))
    bases["Max"] = {"date": closes[0][0].isoformat(), "close": closes[0][1]} if closes else None
    return bases
# Errors a retry won't fix: a provider not set up, a company SEC has no XBRL for.
_LASTING_ERRORS = ("not configured", "SEC_USER_AGENT", "not found in EDGAR", "no XBRL")


def _utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def _transient(err: str | None) -> bool:
    return bool(err) and not any(t in err for t in _LASTING_ERRORS)


ANNOUNCED_REACH_DAYS = 183  # a declared ex-date this far past a window can still replace an estimate in it
EVENTS_DAYS_AHEAD = 14  # the Dashboard's Coming up window; the brief's upcoming dividends use the same
BRIEF_EARNINGS_DAYS_AHEAD = 7
BRIEF_HEADLINE_SYMBOLS = 12  # holdings the brief fetches headlines for, biggest absolute movers first
BRIEF_HEADLINES_EACH = 2
BRIEF_MARKET_NEWS = 5  # market-wide headlines in the brief
MARKET_NEWS_LIMIT = 50
NOTES_DUE_DAYS_AHEAD = 7  # the brief and the Dashboard list notes whose review falls within a week
MACRO_WAIT_S = 3.0  # how long the brief waits for the economic calendar before using the releases kept on disk


def _event_happened(e: dict, now: datetime, last_session: str | None = None) -> bool:
    """Whether a calendar event is behind us: a past date, a date on or before the last completed
    session (today's ex-date once the close is in), reported actuals, or today's before-open /
    after-close earnings once that time has passed (`now` in New York). Pass `last_session` (ISO,
    as market_status gives it) when checking many events at one `now`."""
    today = now.date().isoformat()
    if e["date"] != today:
        return e["date"] < today
    if e["date"] <= (last_session or market_status(now)["last_session"]):
        return True
    if e["kind"] != "earnings":
        return False
    if EventsService.happened(e):
        return True
    hm = (now.hour, now.minute)
    return (e.get("hour") == "bmo" and hm >= (9, 30)) or (e.get("hour") == "amc" and hm >= (16, 0))


def _split_events(rows: list[dict], now: datetime, last_session: str) -> tuple[list[dict], list[dict]]:
    """(upcoming, recent) calendar rows. An earnings report whose time has passed with no actual yet is
    not a report that happened: it stays upcoming with `status` "awaiting" (the result is late, or the
    provider's date was wrong) until an actual arrives (B-254) or an 8-K shows when it came out (B-259)."""
    upcoming, recent = [], []
    for r in rows:
        if not _event_happened(r, now, last_session):
            upcoming.append(r)
        elif r["kind"] == "earnings" and not EventsService.happened(r):
            upcoming.append(r | {"status": "awaiting", "note": events_mod.AWAITING_NOTE})
        else:
            recent.append(r)
    return upcoming, recent


def _trade_side(i: int, t: dict) -> str:
    """A what-if trade's BUY/SELL from `side`, or `type` as transactions name it. Never defaulted:
    a sell that silently became a buy reported new buying instead of the sale (B-147)."""
    label = f"Trade {i + 1}" + (f" ({t['symbol']})" if isinstance(t, dict) and t.get("symbol") else "")
    if not isinstance(t, dict) or not t.get("symbol"):
        raise ArgusError("INVALID_ARG", f"{label}: give a symbol.")
    given = {str(t[k]).strip().upper() for k in ("side", "type") if t.get(k) is not None}
    if not given:
        raise ArgusError("INVALID_ARG", f"{label}: give side (or type) BUY or SELL.")
    if len(given) > 1:
        raise ArgusError("INVALID_ARG", f"{label}: side and type disagree ({' vs '.join(sorted(given))}).")
    side = given.pop()
    if side not in ("BUY", "SELL"):
        raise ArgusError("INVALID_ARG", f"{label}: side must be BUY or SELL, not {side!r}.")
    return side


class Argus:
    def __init__(self, settings: Settings | None = None,
                 market_factory: Callable[[Engine, Settings], MarketService] | None = None):
        self.settings = settings or load_settings()
        self.engine = make_engine(self.settings.db_path)
        self.portfolios = PortfolioService(self.engine, on_new_symbols=self.describe_instruments)
        self.watchlists = WatchlistService(self.engine, resolve=lambda syms: self.market.get_quotes(syms)[1])
        self.market = (market_factory or self._default_market)(self.engine, self.settings)
        self.events = EventsService(self.engine, self.market.directory, self.market.profile_provider, self.market.sec)
        self.alerts = AlertService(self.engine, sma_state=self.close_vs_sma, closes=self.session_closes,
                                   splits=self.alert_splits, confirm=self.confirm_splits)
        self.notes = NoteService(self.engine)
        self.snapshots = SnapshotService(self.engine)
        self.account_snapshots = AccountSnapshots(self.engine, on_change=self._records_replaced)
        self.accounts = AccountService(self.engine)
        self.factors = FrenchFactors(self.settings.cache_dir)
        self.macro = MacroProvider(cache_dir=self.settings.cache_dir)
        self.screener = screener_mod.ScreenerService(self.settings.cache_dir, self.market.sec, self.market.profile_provider, self.market.directory)
        self.screener_progress: str | None = None
        self.screener_started: float | None = None  # time.time() the running screener job started
        # The last screener job's failure, until one succeeds (B-257): (time.time(), message)
        self.screener_failed: tuple[float, str] | None = None
        self._jobs: set[str] = set()  # background refreshes in flight (single-flight by name)
        self._jobs_lock = threading.Lock()
        self._econ_rows: tuple[date, list[dict]] | None = None  # (New York day, rows) of the last calendar fetch
        self._research: dict[str, tuple[float, dict]] = {}  # symbol -> (monotonic time, bundle)
        self._valuation: dict[str, tuple[float, dict, float]] = {}  # symbol -> (monotonic time, DCF inputs, seconds to keep)
        self._fund_attempted: dict[str, float] = {}  # symbol -> monotonic time of the last background try

    def _records_replaced(self) -> None:
        """An account's records were swapped wholesale: drop what is cached on their revisions."""
        self.portfolios.revision += 1
        self.watchlists.revision += 1

    def run_background(self, name: str, fn: Callable[[], object]) -> bool:
        """Run `fn` on a daemon thread unless a job with this name is already running."""
        with self._jobs_lock:
            if name in self._jobs:
                return False
            self._jobs.add(name)

        def go():
            try:
                fn()
            except Exception:  # noqa: BLE001 - background work: log and move on
                log.exception("background job %s failed", name)
            finally:
                with self._jobs_lock:
                    self._jobs.discard(name)
        threading.Thread(target=go, name=f"argus-{name}", daemon=True).start()
        return True

    def job_running(self, name: str) -> bool:
        with self._jobs_lock:
            return name in self._jobs

    @staticmethod
    def _default_market(engine: Engine, s: Settings) -> MarketService:
        yahoo = YahooProvider()
        finnhub = FinnhubProvider(s.finnhub_api_key, cache_dir=s.cache_dir) if s.finnhub_api_key else None
        return MarketService(
            engine, s,
            quote_providers=[p for p in (finnhub, yahoo) if p],
            history_provider=yahoo,
            fundamentals_providers=[p for p in (finnhub, yahoo) if p],
            sec=SecEdgarProvider(s.sec_user_agent, cache_dir=s.cache_dir),
            directory=finnhub,
            profile_provider=yahoo,
            figi=OpenFigiProvider(s.openfigi_api_key),
        )

    # -- read -----------------------------------------------------------------
    def market_status(self) -> dict:
        return market_status()

    def quotes(self, symbols: list[str]) -> dict:
        syms = [normalize_symbol(s) for s in symbols]
        quotes, errors = self.market.get_quotes(syms)
        return {"quotes": [quotes[s].to_dict() for s in syms if s in quotes], "errors": errors,
                "market": market_status()}

    def describe_instruments(self, symbols: list[str]) -> None:
        """Fill type/sector for symbols that lack a sector (e.g. first recorded from the UI), so funds
        aren't mistaken for stocks. Symbols that already have one cost nothing."""
        with session_scope(self.engine) as s:
            known = {i.symbol: i for i in s.scalars(select(Instrument).where(Instrument.symbol.in_(symbols)))}
            missing = [x for x in symbols if x not in known or not known[x].sector]
        if missing:
            self.market.refresh_instruments(missing)

    def portfolio(self, ref: str, with_quotes: bool = True, include_lots: bool = False,
                  live_quotes: dict[str, Quote] | None = None) -> dict:
        """Portfolio summary. `live_quotes` (from the web server's hub) are preferred over the cache."""
        state = self.portfolios.positions(ref)
        open_syms = [s for s, p in state.items() if p.is_open]
        try:
            self.describe_instruments(open_syms)
        except Exception as e:  # never block the summary on metadata
            log.warning("instrument metadata: %s", e)
        # A position sold out in or after the last session was still held into it (B-117): price it too.
        last = session_date(datetime.now(UTC))
        sold_out = [s for s, p in state.items() if not p.is_open and any(trade_session(r.ts) >= last for r in p.realized)]
        priced = open_syms + sold_out
        quotes = {s: live_quotes[s] for s in priced if live_quotes and s in live_quotes}
        missing = [s for s in priced if s not in quotes]
        errors: dict[str, str] = {}
        if with_quotes and missing:
            got, errors = self.market.get_quotes(missing)
            quotes |= got
        # The benchmark's quote too, for its day change over the portfolio's window (B-053).
        bench = self.portfolios.view(ref).benchmark
        bench_q = {}
        if with_quotes and bench not in quotes:
            if live_quotes and bench in live_quotes:
                bench_q = {bench: live_quotes[bench]}
            else:
                try:
                    bench_q = self.market.get_quotes([bench])[0]
                except Exception as e:  # noqa: BLE001 - never block the summary on the benchmark
                    log.warning("benchmark quote: %s", e)
        out = self.portfolios.summary(ref, quotes | bench_q if with_quotes else {}, include_lots=include_lots)
        out["quote_errors"] = errors
        try:
            out["split_warnings"] = self.split_warnings(ref, quotes)
        except Exception as e:  # never block the summary on the split check
            log.warning("split check: %s", e)
            out["split_warnings"] = []
        try:
            accrued = sum(x["amount"] for x in self.accrued_dividends(ref))
        except Exception as e:  # never block the summary on dividend history
            log.warning("accrued dividends: %s", e)
            accrued = 0.0
        # `dividends` is total dividend income: recorded DIVIDEND transactions plus the estimated
        # accruals for ex-dates held through that none records yet (`dividends_accrued`).
        out["totals"]["dividends_accrued"] = accrued
        out["totals"]["dividends"] += accrued
        return out

    def split_warnings(self, ref: str, quotes: dict[str, Quote] | None = None) -> list[dict]:
        """Held positions with a split no SPLIT transaction records (B-140): Yahoo reported it, or the
        quote's previous close says so before Yahoo does. Such a position is valued at post-split
        prices with the pre-split share count, so each warning says how to record it. Never writes."""
        p = self.portfolios.view(ref)
        txns = self.portfolios.active_transactions(p.id if p.id is not None else ALL)
        if not txns:
            return []
        known = self.market.splits(sorted({t.symbol for t in txns}))
        possible = self.market.split_suspects(quotes or {})
        names = {x["id"]: x["name"] for x in self.portfolios.list_portfolios()} if p.id is None else {p.id: p.name}
        by_pf: dict = {}
        for t in txns:
            by_pf.setdefault(t.portfolio_id, []).append(t)
        return [w for pid, group in sorted(by_pf.items())
                for w in splits_mod.unrecorded(group, known, names.get(pid, str(pid)), possible)]

    def accrued_dividends(self, ref: str, txns: list | None = None) -> list[dict]:
        """Estimated dividends from ex-dates held through, per portfolio, that no DIVIDEND transaction
        records (see dividends.accrue). Price-only closes drop by the dividend on its ex-date, so
        performance and totals count these as income to reconcile with Day P&L."""
        p = self.portfolios.view(ref)
        if txns is None:
            txns = self.portfolios.active_transactions(p.id if p.id is not None else ALL)
        by_pf: dict = {}
        for t in txns:
            by_pf.setdefault(getattr(t, "portfolio_id", None), []).append(t)
        syms = sorted({t.symbol for t in txns})
        histories = self.dividend_histories(syms)
        today = datetime.now(NY).date()
        # Declared ex-dates as last stored (no refresh here: the summary and performance call this).
        announced: dict[str, list[date]] = {}
        for e in self.events.between(syms, today - timedelta(days=dividends_mod.MATCH_DAYS), today, ["ex_dividend"]):
            announced.setdefault(e["symbol"], []).append(date.fromisoformat(e["date"]))
        out = [x for group in by_pf.values() for x in dividends_mod.accrue(group, histories, today, announced)]
        return sorted(out, key=lambda x: (x["ex_date"], x["symbol"]))

    def history(self, symbol: str, period: str = "1y", interval: str = "1d",
                indicators: list[str] | None = None) -> dict:
        """OHLCV bars, optionally with indicators computed over a warm-up window.

        Indicators need earlier bars (a 200-day SMA needs 200 days), so they are computed
        on the full cached daily history and then trimmed to the requested period.
        """
        sym = normalize_symbol(symbol)
        bars = self.market.get_history(sym, period, interval)
        extra = self._provisional_bar(sym, bars) if interval == "1d" else None
        rows = [{"ts": b.ts.isoformat(), "o": b.o, "h": b.h, "l": b.l, "c": b.c, "v": b.v} for b in bars]
        if extra is not None:
            bars = [*bars, extra]
            rows.append({"ts": extra.ts.isoformat(), "o": extra.o, "h": extra.h, "l": extra.l, "c": extra.c,
                         "v": None, "provisional": True})
        out = {"symbol": sym, "interval": interval, "period": period, "source": "yahoo", "bars": rows}
        if indicators:
            full = self.market.get_history(sym, "max" if interval == "1d" else period, interval) if bars else []
            if extra is not None:
                full = [*full, extra]
            offset = len(full) - len(bars)
            computed = indicators_mod.compute(full, indicators)
            out["indicators"] = {
                k: ({kk: vv[offset:] for kk, vv in v.items()} if isinstance(v, dict) else v[offset:])
                for k, v in computed.items()
            }
        return out

    def close_vs_sma(self, symbol: str, period: int) -> dict:
        """The last completed session's close against that session's `period`-day simple moving average,
        and the session it crossed to that side (alerts.sma_state), for close_below/above_sma alerts.
        Today's bar is left out until the session closes; a late Yahoo bar is taken from the quote, as
        the chart does (B-175)."""
        sym = normalize_symbol(symbol)
        return sma_state(*self.session_closes([sym])[sym], period)

    def session_closes(self, symbols: list[str], days: int = 731) -> dict[str, tuple[list[date], list[float]]]:
        """`days` (two years) of daily closes per symbol up to the last completed session, from cached bars
        (missing history downloads in one batch), with that session's close from the quote while
        Yahoo's bar is late (B-175; one batched quote call). For moving-average alerts and the alert
        list's `now` (B-250)."""
        session = date.fromisoformat(market_status()["last_session"])
        by_sym = self.market.daily_closes_many(symbols, session - timedelta(days=days))
        out = {s: ([d for d in sorted(c) if d <= session], []) for s, c in by_sym.items()}
        for s, (days, closes) in out.items():
            closes += [by_sym[s][d] for d in days]
        late = [s for s, (days, _) in out.items() if days and days[-1] < session]
        if late:
            try:
                quotes = self.market.get_quotes(late)[0]
            except Exception as e:  # noqa: BLE001 - without quotes the closes end where Yahoo's do
                log.warning("quotes for provisional closes: %s", e)
                quotes = {}
            for s in late:
                close = session_close_from_quote(out[s][0][-1], quotes.get(s), session)
                if close is not None:
                    out[s][0].append(session)
                    out[s][1].append(close)
        return out

    def _provisional_bar(self, sym: str, bars: list[Bar]) -> Bar | None:
        """The last completed session's bar from the quote while Yahoo's daily bar is late (B-175), as
        performance and risk fill that session's close (B-134/B-142). Never stored."""
        if not bars:
            return None
        session = date.fromisoformat(market_status()["last_session"])
        last = bars[-1].ts.astimezone(NY).date()
        if last >= session:
            return None
        try:
            quote = self.market.get_quotes([sym])[0].get(sym)
        except Exception as e:  # noqa: BLE001 - without a quote the bars end where Yahoo's do, as before
            log.warning("quote for %s's provisional bar: %s", sym, e)
            return None
        return provisional_session_bar(last, quote, session)

    # Chart panes from Finnhub's quarterly ratio history: field -> (Finnhub key, label)
    FUND_SERIES = {"pe_ttm": ("peTTM", "P/E"), "ps_ttm": ("psTTM", "P/S"), "pb": ("pb", "P/B"),
                   "ev_ebitda": ("evEbitdaTTM", "EV/EBITDA")}
    FUND_SERIES_STALE_DAYS = 200  # a quarter's figures stop carrying forward after this (missed filings)

    def fundamental_series(self, symbol: str, period: str = "1y") -> dict:
        """Daily valuation ratios and quarterly revenue for the price chart's panes.

        Finnhub reports each ratio once a quarter. Its denominator (TTM EPS, sales per share, book value
        per share, EBITDA) is recovered from the close on that quarter's end, then every daily close is
        divided by the latest one, so a ratio moves with the price day by day and equals Finnhub's at
        each quarter end. A quarter's figures apply from its end date (they're published a few weeks
        later). Ratios are null where they mean nothing (a P/E on losses). `medians`: 5-year median of
        the quarterly values. `revenue`: SEC quarterly revenue with its year-over-year change."""
        from bisect import bisect_right

        sym = normalize_symbol(symbol)
        if period in ("1d", "5d"):
            raise ArgusError("INVALID_ARG", "Fundamental series are daily; use a range of a month or more.")
        bars = self.market.get_history(sym, period, "1d")
        full = self.market.get_history(sym, "max", "1d") if bars else []
        days = [b.ts.astimezone(NY).date() for b in full]
        close_at = dict(zip(days, (b.c for b in full)))
        chart_days = [b.ts.astimezone(NY).date() for b in bars]
        out: dict = {"symbol": sym, "period": period, "ratios": {}, "medians": {}, "labels": {}, "revenue": [],
                     "errors": {}}

        def on_or_before(d: date) -> float | None:
            i = bisect_right(days, d)
            return close_at[days[i - 1]] if i else None

        series = {}
        if self.market.directory is not None and bars:
            try:
                series = self.market.directory.ratio_series(sym)
            except ProviderError as e:
                out["errors"]["ratios"] = str(e)
        five_years_ago = datetime.now(NY).date() - timedelta(days=5 * 365)
        for key, (fk, label) in self.FUND_SERIES.items():
            out["labels"][key] = label
            pts = sorted((date.fromisoformat(x["period"]), float(x["v"])) for x in series.get(fk) or []
                         if isinstance(x.get("v"), (int, float)) and x.get("period"))
            if not pts:
                continue
            ends = [d for d, _ in pts]
            denoms = []
            for d, ratio in pts:
                c = on_or_before(d)
                denoms.append(c / ratio if c and ratio > 0 else None)
            values = []
            for d, c in zip(chart_days, (b.c for b in bars)):
                i = bisect_right(ends, d) - 1
                ok = i >= 0 and denoms[i] and (d - ends[i]).days <= self.FUND_SERIES_STALE_DAYS
                values.append([d.isoformat(), round(c / denoms[i], 2) if ok else None])
            if any(v is not None for _, v in values):
                out["ratios"][key] = values
            recent = sorted(v for d, v in pts if d >= five_years_ago and v > 0)
            if recent:
                out["medians"][key] = round(recent[len(recent) // 2] if len(recent) % 2 else
                                            (recent[len(recent) // 2 - 1] + recent[len(recent) // 2]) / 2, 2)
        if bars:
            limit = 60 if period == "max" else 24 if period in ("2y", "5y") else 12
            try:
                quarters = sorted(self.market.get_financials(sym, "quarterly", limit, filing_status=False)["periods"],
                                  key=lambda p: p["period_end"])
                rev = {p["period_end"]: p.get("revenue") for p in quarters if p.get("revenue") is not None}
                ends = sorted(rev)
                for e in ends:
                    prior = date.fromisoformat(e) - timedelta(days=365)
                    year_ago = next((rev[x] for x in ends if abs((date.fromisoformat(x) - prior).days) <= 20), None)
                    out["revenue"].append({"period_end": e, "revenue": rev[e],
                                           "yoy_pct": (rev[e] / year_ago - 1) * 100 if year_ago and year_ago > 0 else None})
            except ArgusError as e:
                out["errors"]["revenue"] = e.message
        return out

    def return_bases(self, symbol: str) -> dict:
        """The price each chart range is measured from, so a client can show live returns:
        1D the previous close, 5D the close five sessions back, 1M-5Y the close on or before that
        calendar date, YTD last year's final close, Max the first close. Split-adjusted closes,
        dividends not included (price return). A range longer than the history is null."""
        sym = normalize_symbol(symbol)
        bars = self.market.get_history(sym, "max", "1d")
        status = market_status()
        anchor = _return_anchor(status)
        closes = [(b.ts.astimezone(NY).date(), b.c) for b in bars]
        last = closes[-1] if closes else None
        return {"symbol": sym, "anchor": anchor.isoformat(), "session": status["session"],
                "bases": range_bases(closes, anchor),
                "last_close": {"date": last[0].isoformat(), "close": last[1]} if last else None}

    COMPARE_FIELDS = ("pe_ttm", "pe_forward", "peg", "pb", "ps_ttm", "ev_ebitda", "market_cap",
                      "revenue_growth_yoy_pct", "gross_margin_pct", "net_margin_pct", "roe_pct", "dividend_yield_pct",
                      "beta")

    def watchlist(self, name: str = DEFAULT_WATCHLIST, live_quotes: dict[str, Quote] | None = None,
                  with_fundamentals: bool = True) -> dict:
        """Watchlist items with quotes and (cached daily) valuation metrics."""
        items = self.watchlists.items(name)
        syms = [i["symbol"] for i in items]
        quotes = {s: live_quotes[s] for s in syms if live_quotes and s in live_quotes}
        missing = [s for s in syms if s not in quotes]
        errors: dict[str, str] = {}
        if missing:
            got, errors = self.market.get_quotes(missing)
            quotes |= got
        for i in items:
            q = quotes.get(i["symbol"])
            i["quote"] = q.to_dict() if q else None
            if with_fundamentals:
                try:
                    i["metrics"] = self.market.get_fundamentals(i["symbol"], list(self.COMPARE_FIELDS))["metrics"]
                except ArgusError as e:
                    i["metrics"] = None
                    errors.setdefault(i["symbol"], e.message)
        return {"watchlist": name, "items": items, "errors": errors}

    COMPARE_MAX = 10
    COMPARE_PERIODS = {"1mo": "1M", "3mo": "3M", "6mo": "6M", "1y": "1Y", "3y": "3Y", "5y": "5Y", "ytd": "YTD"}  # -> range

    def _compare_symbols(self, symbols: list[str]) -> list[str]:
        syms = list(dict.fromkeys(normalize_symbol(s) for s in symbols if s.strip()))
        if not 1 <= len(syms) <= self.COMPARE_MAX:
            raise ArgusError("INVALID_ARG", f"Compare 1 to {self.COMPARE_MAX} symbols.")
        return syms

    def _names(self, syms: list[str]) -> dict[str, dict]:
        """Name and type per symbol: from instruments we know, else the Finnhub directory."""
        with session_scope(self.engine) as s:
            out = {i.symbol: {"name": i.name, "type": i.type} for i in
                   s.scalars(select(Instrument).where(Instrument.symbol.in_(syms))) if i.name}
        missing = [x for x in syms if x not in out]
        if missing and self.market.directory is not None:
            try:
                d = self.market.directory.symbol_directory()
                out |= {x: {"name": d[x].name, "type": d[x].type} for x in missing if x in d}
            except ProviderError:
                pass
        return out

    def _news_about(self, sym: str, names: list[str | None] = ()) -> Callable[[str | None], bool]:
        """Whether a headline or summary names the company (services/research.py about_matcher), from its
        ticker and every name we know for it."""
        known = (self._names([sym]).get(sym) or {}).get("name")
        return research_mod.about_matcher(sym, [*names, known])

    def compare(self, symbols: list[str], fields: list[str] | None = None, full: bool = False) -> dict:
        """Side-by-side quote + metrics for 1-10 symbols. `full` returns every indicator the dashboard
        shows (valuation, growth, profitability, momentum incl. 1M return and price CAGR, dividends,
        fund figures) plus names; missing fundamentals are fetched first."""
        syms = self._compare_symbols(symbols)
        if full:
            data = self.symbol_fundamentals(syms, wait=True)
            quotes, errors = self.market.get_quotes(syms)
            names = self._names(syms)
            rows = []
            for sym in syms:
                q = quotes.get(sym)
                row = {"symbol": sym, **names.get(sym, {"name": None, "type": None}),
                       "price": q.price if q else None, "change_pct": q.change_pct if q else None,
                       "ext_price": q.ext_price if q else None, "ext_change_pct": q.ext_change_pct if q else None,
                       "ext_session": q.ext_session if q else None}
                row |= data["metrics"].get(sym, {})
                if sym not in data["metrics"]:
                    errors.setdefault(sym, "no fundamentals")
                self._note_sources(errors, sym, data["errors"].get(sym))
                rows.append(row)
            fields_out = sorted({k for r in rows for k in r} - {"symbol", "name", "type", "price", "change_pct",
                                                                   "ext_price", "ext_change_pct", "ext_session"})
            return {"fields": fields_out, "rows": rows, "errors": errors, "pending": data["pending"]}
        wanted = fields or list(self.COMPARE_FIELDS)
        quotes, errors = self.market.get_quotes(syms)
        rows, filled = [], {}
        for sym in syms:
            row: dict = {"symbol": sym}
            q = quotes.get(sym)
            row |= {"price": q.price, "change_pct": q.change_pct} if q else {"price": None, "change_pct": None}
            try:
                got = self.market.get_fundamentals(sym, wanted, price=q.price if q else None)
                row |= got["metrics"]
                filled[sym] = (row, dict(got["sources"]), got["errors"])
            except ArgusError as e:
                errors.setdefault(sym, e.message)
            rows.append(row)
        # The moving averages from Argus's closes where the provider had none, as on the other views (B-258).
        hist_err = self._fill_moving_averages(filled)
        for sym, (row, _, sym_errors) in filled.items():
            if any(row.get(f) is None for f in wanted):  # only when something asked for is still empty
                self._note_sources(errors, sym, sym_errors | ({"price_history": hist_err} if hist_err else {}))
        return {"fields": wanted, "rows": rows, "errors": errors}

    @staticmethod
    def _note_sources(errors: dict, sym: str, failed: dict | None) -> None:
        """Compare's errors are one line per symbol: add the sources that came up short for it."""
        if failed:
            text = "; ".join(f"{k}: {v}" for k, v in failed.items())
            errors[sym] = f"{errors[sym]}; {text}" if errors.get(sym) else text

    def compare_history(self, symbols: list[str], period: str = "1y") -> dict:
        """Daily closes for 1-10 symbols over `period` (1mo 3mo 6mo ytd 1y 3y 5y), for a relative-performance
        chart: {"period", "start", "series": {symbol: [[date, close], ...]}}. Price only, split-adjusted.
        Each series runs from the period's base close to the latest one, so its end is the return the
        table shows (price_stats); a symbol listed after the base date starts at its first close.
        `start` is the earliest date in the series."""
        syms = self._compare_symbols(symbols)
        if period not in self.COMPARE_PERIODS:
            raise ArgusError("INVALID_ARG", f"Unknown period '{period}'.",
                             hint=f"Use one of {', '.join(self.COMPARE_PERIODS)}.")
        out: dict[str, list] = {}
        for sym, (closes, bases) in self._return_series(syms).items():
            base = bases[self.COMPARE_PERIODS[period]]
            out[sym] = [[d.isoformat(), round(c, 4)] for d, c in closes if not base or d.isoformat() >= base["date"]]
        return {"period": period, "start": min((pts[0][0] for pts in out.values() if pts), default=None), "series": out}

    # -- tracked symbols, events, alerts, brief ----------------------------------
    # -- company profile & peers ---------------------------------------------------
    PROFILE_MAX_AGE = timedelta(days=7)
    PROFILE_VERSION = 2  # bump to refetch cached profiles (2: fund peers from the same category)
    MAX_PEERS = 9  # plus the symbol itself = compare()'s limit of 10
    FUND_TYPES = ("ETF", "MUTUALFUND")
    FUND_COMPARE_FIELDS = ("net_assets", "expense_ratio_pct", "dividend_yield_pct", "ytd_return_pct", "return_3y_pct")

    def company_profile(self, symbol: str, refresh: bool = False) -> dict:
        """What the company does and where it is (Yahoo), IPO date and suggested peers (Finnhub).
        Cached a week; missing providers just leave fields empty. When Yahoo's company data fails, the
        last good profile stays, else one marked `incomplete` is kept only briefly (B-296)."""
        sym = normalize_symbol(symbol)
        now = datetime.now(UTC)
        last = None
        with session_scope(self.engine) as s:
            row = s.get(CompanyProfile, sym)
            if row and row.data.get("v") == self.PROFILE_VERSION:
                last = {"symbol": sym, "as_of": row.as_of.isoformat(), **{k: v for k, v in row.data.items() if k != "v"}}
                max_age = timedelta(seconds=self.RESEARCH_RETRY_S) if last.get("incomplete") else self.PROFILE_MAX_AGE
                if not refresh and now - row.as_of < max_age:
                    return last

        data: dict = {}
        if self.market.profile_provider is not None:
            try:
                info = self.market.profile_provider.get_info(sym)
            except ProviderError:
                info = {}
            if not info:
                if last and not last.get("incomplete"):
                    return last
                data["incomplete"] = True
            officers = [{"name": o.get("name"), "title": o.get("title")} for o in (info.get("companyOfficers") or [])[:3]]
            data |= {
                "name": info.get("longName") or info.get("shortName"),
                "summary": info.get("longBusinessSummary"),
                "quote_type": info.get("quoteType"),
                "sector": info.get("sector"), "industry": info.get("industry"),
                "country": info.get("country"), "city": info.get("city"), "state": info.get("state"),
                "address": info.get("address1"), "zip": info.get("zip"),
                "website": info.get("website"), "employees": info.get("fullTimeEmployees"),
                "officers": officers,
                "fund_family": info.get("fundFamily"), "category": info.get("category"),
            }
        fund = data.get("quote_type") in self.FUND_TYPES
        if self.market.directory is not None:
            try:
                fh = self.market.directory.get_profile(sym)
                data |= {"ipo": fh.get("ipo"), "logo": fh.get("logo") or None,
                         "website": data.get("website") or fh.get("weburl"), "name": data.get("name") or fh.get("name"),
                         "country": data.get("country") or fh.get("country")}
                if not fund:
                    data["suggested_peers"] = self._us_listed([p for p in self.market.directory.get_peers(sym) if p != sym])
            except ProviderError:
                pass
        if fund:  # Finnhub has no fund peers; use the same Morningstar category instead
            data["suggested_peers"] = self._similar_funds(sym, data.get("category"))
        data = {k: v for k, v in data.items() if v not in (None, "", [])} | {"suggested_peers": data.get("suggested_peers", [])}
        with session_scope(self.engine) as s:
            upsert(s, CompanyProfile, symbol=sym, as_of=now, data=data | {"v": self.PROFILE_VERSION})
        return {"symbol": sym, "as_of": now.isoformat(), **data}

    @staticmethod
    def holdings_overlap(a: dict, b: dict) -> float | None:
        """Percent of weight two funds share among their listed top holdings (sum of the smaller weight
        per common holding). None when either lists no holdings, e.g. bond funds."""
        wa = {normalize_symbol(h["symbol"]): h["weight"] for h in a.get("top_holdings", [])}
        wb = {normalize_symbol(h["symbol"]): h["weight"] for h in b.get("top_holdings", [])}
        if not wa or not wb:
            return None
        return round(sum(min(w, wb[k]) for k, w in wa.items() if k in wb) * 100, 1)

    def _similar_funds(self, sym: str, category: str | None) -> list[str]:
        """The biggest US ETFs in the same category, those sharing the most top holdings first."""
        yahoo = self.market.profile_provider
        if not category or yahoo is None:
            return []
        try:
            found = [normalize_symbol(x) for x in yahoo.similar_etfs(category, 2 * self.MAX_PEERS + 2)]
        except ProviderError as e:
            log.warning("similar funds for %s: %s", sym, e)
            return []
        candidates = self._us_listed([x for x in dict.fromkeys(found) if x != sym], limit=None)
        profiles = self.fund_profiles([sym, *candidates])
        own = profiles.get(sym, {})
        size_rank = {x: i for i, x in enumerate(candidates)}
        overlap = {x: self.holdings_overlap(own, profiles.get(x, {})) or 0.0 for x in candidates}
        return sorted(candidates, key=lambda x: (-overlap[x], size_rank[x]))[:self.MAX_PEERS]

    def _us_listed(self, symbols: list[str], limit: int | None = MAX_PEERS) -> list[str]:
        """Keep symbols listed on a US exchange (not OTC); Finnhub suggests home-market peers for
        foreign companies (e.g. IGM.TO for BN), which have no US quotes."""
        try:
            directory = self.market.directory.symbol_directory() if self.market.directory else {}
        except ProviderError:
            directory = {}
        if not directory:
            return [x for x in symbols if "." not in x][:limit]
        return [x for x in symbols if x in directory and directory[x].exchange != "OOTC"][:limit]

    def peers(self, symbol: str, with_metrics: bool = True) -> dict:
        """Your peer list for `symbol` (or the suggested one) with a side-by-side comparison."""
        sym = normalize_symbol(symbol)
        with session_scope(self.engine) as s:
            row = s.get(PeerList, (access.owner(s), sym))
            custom = list(row.peers) if row else None
        profile = self.company_profile(sym)
        fund = profile.get("quote_type") in self.FUND_TYPES
        peers = custom if custom is not None else profile.get("suggested_peers", [])
        out = {"symbol": sym, "peers": peers, "custom": custom is not None,
               "kind": "fund" if fund else "stock", "category": profile.get("category") if fund else None}
        if with_metrics:
            syms = [sym, *peers][:self.MAX_PEERS + 1]
            out |= self.compare(syms, list(self.FUND_COMPARE_FIELDS) if fund else None)
            if fund:
                profiles = self.fund_profiles(syms)
                own = profiles.get(sym, {})
                for row in out["rows"]:
                    row["overlap_pct"] = None if row["symbol"] == sym else \
                        self.holdings_overlap(own, profiles.get(row["symbol"], {}))
        return out

    HOLDINGS_NAMED = 100  # largest stock holdings OpenFIGI is asked about per load (its free limit; cached for good)
    HOLDINGS_QUOTED = 50  # of those, quoted for the heatmap
    SECURITY_MAP_RETRY = timedelta(days=30)  # retry ids OpenFIGI couldn't map

    def fund_holdings(self, symbol: str, limit: int | None = None) -> dict:
        """A fund's holdings, largest first: every one from its latest SEC N-PORT filing (months old;
        `as_of` says when), else Yahoo's current top 10. The largest stock holdings carry today's move.
        Plus sector weights, countries, asset mix and bond ratings (all percent). `fund` is false (and
        the rest empty) for anything that isn't a fund. `limit` caps the holdings returned."""
        sym = normalize_symbol(symbol)
        out: dict = {"symbol": sym, "fund": self.company_profile(sym).get("quote_type") in self.FUND_TYPES,
                     "source": None, "as_of": None, "filed": None, "count": 0, "holdings": [], "sectors": [],
                     "countries": [], "asset_classes": {}, "bond_ratings": {}, "notes": [], "errors": {}}
        if not out["fund"]:
            return out
        prof = self.fund_profiles([sym]).get(sym, {})
        nport = None
        if self.market.sec is not None:
            try:
                nport = self.market.sec.fund_holdings(sym)
            except ProviderError as e:
                log.warning("N-PORT %s: %s", sym, e)
                out["notes"].append("SEC_USER_AGENT" in str(e) and "Set SEC_USER_AGENT in .env to see every holding "
                                    "(from SEC filings); showing Yahoo's top 10." or f"SEC filing unavailable: {e}")
        if nport and nport["holdings"]:
            rows = self._nport_rows(nport, out["notes"])
            countries = list(nport["countries"].items())
            out |= {"source": "sec", "as_of": nport["as_of"], "filed": nport["filed"], "count": nport["count"],
                    "countries": [{"country": c, "weight_pct": round(w, 2)} for c, w in countries[:12]]
                    + ([{"country": "Other", "weight_pct": round(sum(w for _, w in countries[12:]), 2)}]
                       if len(countries) > 12 else [])}
        else:
            # US listings go through the normal symbol form; foreign ones (2330.TW) stay in Yahoo's.
            try:
                directory = self.market.directory.symbol_directory() if self.market.directory else {}
            except ProviderError:
                directory = {}
            rows = []
            for h in prof.get("top_holdings", []):
                n = normalize_symbol(h["symbol"])
                us = n in directory if directory else "." not in n
                rows.append({"symbol": n if us else h["symbol"], "us_listed": us, "name": h.get("name"),
                             "weight_pct": round(h["weight"] * 100, 3), "value_usd": None, "country": None,
                             "kind": "stock"})
            out |= {"source": "yahoo" if rows else None, "count": len(rows)}
        quoted = [r for r in rows if r["symbol"]][:self.HOLDINGS_QUOTED]
        quotes = self._holding_quotes([r["symbol"] for r in quoted if r["us_listed"]],
                                      [r["symbol"] for r in quoted if not r["us_listed"]])
        for r in rows:
            r.pop("_ids", None)
            q = quotes.get(r["symbol"]) if r["symbol"] else None
            r["price"], r["change_pct"] = (q.price, q.change_pct) if q else (None, None)
        out["errors"] = {r["symbol"]: "no quote" for r in quoted if r["symbol"] not in quotes}
        out["holdings"] = rows[:limit] if limit else rows
        out["sectors"] = [{"sector": k, "weight_pct": round(v * 100, 2)}
                          for k, v in sorted(prof.get("sectors", {}).items(), key=lambda kv: -kv[1])]
        for key in ("asset_classes", "bond_ratings"):
            out[key] = {k: round(v * 100, 2) for k, v in prof.get(key, {}).items()}
        return out

    def _nport_rows(self, nport: dict, notes: list[str]) -> list[dict]:
        """An N-PORT filing's holdings as rows, the stock lines named (see _name_holdings). `us_listed` is
        None for a line no lookup was tried on (bonds, cash), False when every lookup came back empty."""
        rows = [{"symbol": None, "us_listed": None, "name": h["name"] or h["title"],
                 "weight_pct": round(h["weight_pct"], 3), "value_usd": h["value_usd"], "country": h["country"],
                 "kind": "stock" if h["asset_cat"] in ("EC", "EP")
                 else "bond" if h["asset_cat"] in ("DBT", "ABS-MBS", "ABS-O", "ABS-CBDO", "ABS-APCP") else "other",
                 "maturity": h.get("maturity"), "coupon_pct": h.get("coupon_pct"),
                 "_ids": (h["isin"], h["cusip"], h["ticker"], h["currency"])} for h in nport["holdings"]]
        self._name_holdings(rows, notes)
        return self._merge_lines(rows)

    def _name_holdings(self, rows: list[dict], notes: list[str]) -> None:
        """Give every stock holding a quotable symbol: the filing's own ticker for US lines, else the
        listing OpenFIGI gave its CUSIP/ISIN in the currency the fund holds (cached per id, so each is asked
        once; only the largest HOLDINGS_NAMED are asked per load), else, for a USD line, the ticker SEC's
        company map gives its issuer name (B-241: SPY's lines past the 100th had no ticker)."""
        keyed: dict[str, tuple[list[dict], dict]] = {}  # id -> (rows holding it, OpenFIGI job)
        stocks = [r for r in rows if r["kind"] == "stock"]
        for r in stocks:
            isin, cusip, ticker, currency = r["_ids"]
            country = r["country"]
            if ticker and currency == "USD" and is_plausible_symbol(normalize_symbol(ticker)):
                r["symbol"], r["us_listed"] = normalize_symbol(ticker), True
                continue
            # A USD line with a CUSIP is a US listing (incl. ADRs); without one (e.g. a GDR) prefer home.
            us_line = currency == "USD" and bool(cusip)
            key = cusip if us_line else isin or cusip
            if key in keyed:  # e.g. local shares and a GDR of the same company: the first (largest) decides
                keyed[key][0].append(r)
            elif key:
                id_type = "ID_ISIN" if key == isin else "ID_CINS" if key[0].isalpha() else "ID_CUSIP"
                keyed[key] = ([r], {"id_type": id_type, "id": key, "isin": isin, "country": country,
                                    "currency": currency if us_line or currency != "USD" else None})
        known: dict[str, tuple[str | None, str | None]] = {}
        if keyed:
            now = datetime.now(UTC)
            with session_scope(self.engine) as s:
                known = {m.id: (m.symbol, m.exchange)
                         for m in s.scalars(select(SecurityMap).where(SecurityMap.id.in_(keyed)))
                         if m.symbol or now - m.as_of < self.SECURITY_MAP_RETRY}
            # Live lookups only for the largest lines: the free OpenFIGI tier answers 250 ids a minute.
            largest = {id(r) for r in stocks[:self.HOLDINGS_NAMED]}
            missing = [k for k, (rs, _) in keyed.items() if k not in known and any(id(r) in largest for r in rs)]
            figi = self.market.figi
            if missing and figi is not None:
                for i in range(0, len(missing), figi.batch):
                    chunk = missing[i:i + figi.batch]
                    try:
                        got = figi.map([keyed[k][1] for k in chunk])
                    except ProviderError as e:  # rate limited: the rest get names on a later load
                        log.warning("holdings tickers: %s", e)
                        notes.append("Some holdings are still being matched to tickers; reload in a minute.")
                        break
                    with session_scope(self.engine) as s:
                        for k in chunk:
                            listing = got.get(k)
                            ys = yahoo_symbol(*listing) if listing else None
                            if ys and listing[1] == "US":
                                ys = normalize_symbol(ys)
                            upsert(s, SecurityMap, id=k, ticker=listing[0] if listing else None,
                                   exchange=listing[1] if listing else None, symbol=ys, as_of=now)
                            known[k] = (ys, listing[1] if listing else None)
            for k, (rs, _) in keyed.items():
                if k not in known:
                    continue
                ys, exch = known[k]
                for r in rs:
                    r["symbol"], r["us_listed"] = (ys, exch == "US") if ys else (None, False)
        by_name = self._issuer_tickers() if any(r["symbol"] is None and r["_ids"][3] == "USD" for r in stocks) else {}
        for r in stocks:
            if r["symbol"] is None and r["_ids"][3] == "USD" and by_name:
                t = match_issuer(by_name, r["name"])
                r["symbol"], r["us_listed"] = (normalize_symbol(t), True) if t else (None, False)

    def _issuer_tickers(self) -> dict[str, str]:
        """SEC's company-name -> ticker index, or {} without SEC access."""
        sec = self.market.sec
        if sec is None or not hasattr(sec, "issuer_tickers"):
            return {}
        try:
            return sec.issuer_tickers()
        except ProviderError as e:
            log.warning("issuer tickers: %s", e)
            return {}

    @staticmethod
    def _merge_lines(rows: list[dict]) -> list[dict]:
        """One row per symbol: funds can hold a company twice (local shares and a GDR, e.g. Samsung)."""
        merged: dict[str, dict] = {}
        out = []
        for r in rows:
            if r["symbol"] and r["symbol"] in merged:
                m = merged[r["symbol"]]
                m["weight_pct"] = round(m["weight_pct"] + r["weight_pct"], 3)
                m["value_usd"] = (m["value_usd"] or 0) + (r["value_usd"] or 0) or None
                if not m["us_listed"] and r["country"] not in (None, "US"):  # a GDR may be filed as US
                    m["country"] = r["country"]
                continue
            if r["symbol"]:
                merged[r["symbol"]] = r
            out.append(r)
        return sorted(out, key=lambda r: -r["weight_pct"])

    def _holding_quotes(self, us: list[str], foreign: list[str]) -> dict[str, Quote]:
        """Quotes for fund holdings from the cache or Yahoo (in parallel), keeping Finnhub's per-minute
        budget for the portfolio. Foreign symbols are Yahoo's own (7203.T)."""
        quotes = self.market.cached_quotes(us + foreign, max_age_s=60)
        yahoo = self.market.profile_provider
        need = [(s, s in foreign) for s in us + foreign if s not in quotes]
        if yahoo is None or not need:
            return quotes
        chunks = [need[i::8] for i in range(8)]

        def fetch(chunk):
            got = {}
            for native in (False, True):
                syms = [s for s, n in chunk if n == native]
                if syms:
                    try:
                        got |= yahoo.get_quotes(syms, native=native)
                    except ProviderError:
                        pass
            return got

        with ThreadPoolExecutor(max_workers=8) as pool:
            for got in pool.map(fetch, [c for c in chunks if c]):
                quotes |= got
                self.market.store_quotes(got.values())
        return quotes
        prof = self.fund_profiles([sym]).get(sym, {})
        raw = prof.get("top_holdings", [])
        # US listings go through the normal quote path (cache, live providers); foreign ones (2330.TW,
        # ASML.AS) only Yahoo knows, under its own symbol.
        try:
            directory = self.market.directory.symbol_directory() if self.market.directory else {}
        except ProviderError:
            directory = {}
        us = {h["symbol"]: normalize_symbol(h["symbol"]) for h in raw
              if (normalize_symbol(h["symbol"]) in directory if directory else "." not in normalize_symbol(h["symbol"]))}
        quotes, errors = self.market.get_quotes(list(us.values())) if us else ({}, {})
        foreign = [h["symbol"] for h in raw if h["symbol"] not in us]
        native: dict[str, Quote] = {}
        if foreign and self.market.profile_provider is not None:
            try:
                native = self.market.profile_provider.get_quotes(foreign, native=True)
            except ProviderError:
                pass
        for h in raw:
            q = quotes.get(us[h["symbol"]]) if h["symbol"] in us else native.get(h["symbol"])
            out["holdings"].append({"symbol": us.get(h["symbol"], h["symbol"]), "name": h.get("name"),
                                    "weight_pct": round(h["weight"] * 100, 2), "us_listed": h["symbol"] in us,
                                    "price": q.price if q else None, "change_pct": q.change_pct if q else None})
            if not q:
                out["errors"][h["symbol"]] = errors.get(us.get(h["symbol"], ""), "no quote")
        out["sectors"] = [{"sector": k, "weight_pct": round(v * 100, 2)}
                          for k, v in sorted(prof.get("sectors", {}).items(), key=lambda kv: -kv[1])]
        for key in ("asset_classes", "bond_ratings"):
            out[key] = {k: round(v * 100, 2) for k, v in prof.get(key, {}).items()}
        return out

    def set_peers(self, symbol: str, peers: list[str] | None, actor: str = "cli") -> dict:
        """Save your peer list (unknown tickers are refused); None goes back to the suggestions."""
        sym = normalize_symbol(symbol)
        with session_scope(self.engine) as s:
            me = access.owner(s)
            before = s.get(PeerList, (me, sym))
            before_peers = list(before.peers) if before else None
        if peers is None:
            with session_scope(self.engine) as s:
                if (row := s.get(PeerList, (me, sym))) is not None:
                    s.delete(row)
                    s.add(AuditLog(actor=actor, action="reset_peers", entity="peers", entity_id=sym,
                                   before={"peers": before_peers}))
            return self.peers(sym, with_metrics=False)
        clean = [p for p in dict.fromkeys(normalize_symbol(x) for x in peers if x.strip()) if p != sym]
        if len(clean) > self.MAX_PEERS:
            raise ArgusError("INVALID_ARG", f"At most {self.MAX_PEERS} peers.")
        new = [p for p in clean if p not in (before_peers or []) and is_plausible_symbol(p)]
        bad = [p for p in clean if not is_plausible_symbol(p)]
        unknown = self.market.get_quotes(new)[1] if new else {}
        if bad or unknown:
            raise ArgusError("UNKNOWN_SYMBOL", f"No quote found for: {', '.join(sorted({*bad, *unknown}))}",
                             hint="Check the ticker; only US-listed stocks and ETFs are supported.")
        with session_scope(self.engine) as s:
            s.merge(PeerList(account_id=me, symbol=sym, peers=clean))
            s.add(AuditLog(actor=actor, action="set_peers", entity="peers", entity_id=sym,
                           before={"peers": before_peers}, after={"peers": clean}))
        return self.peers(sym, with_metrics=False)

    def warm_caches(self) -> dict:
        """Fill the caches the first views of the day need (fundamentals, dividends, earnings, ETF
        profiles, price history for the performance charts), so they open instantly. Each step is
        best-effort; the live hub runs this at startup and after each close."""
        t0 = time.monotonic()
        held = sorted(self.held_positions())
        report: dict[str, object] = {"symbols": len(held)}
        steps = {
            "screener": self.warm_screener,  # first: it only starts the background job
            "fundamentals": lambda: self.portfolio_fundamentals(ALL, wait=True),
            "dividends": lambda: self.dividend_histories(held),
            "earnings": lambda: self.earnings_overview(ALL),
            "fund_profiles": lambda: self.fund_profiles(held),
            "history": self._warm_history,
            "alerts": self.alerts.list,  # every alert's symbol, held or not: that history says if it split (B-311)
            "risk": lambda: self.risk(ALL),  # long history for stress windows, and the factor data
            "market_context": self.market_context,
        }
        for name, step in steps.items():
            try:
                step()
                report[name] = "ok"
            except Exception as e:  # noqa: BLE001 - keep warming the rest
                log.warning("warm %s: %s", name, e)
                report[name] = f"failed: {e}"
        report["seconds"] = round(time.monotonic() - t0, 1)
        log.info("caches warmed: %s", report)
        return report

    def warm_screener(self) -> None:
        """Load the cached universe, or (re)build it in the same single-flight background job a screen
        run uses: `building` and `progress` show while it runs and a screen meanwhile doesn't start a
        second build (B-027). Building inline at the end of the warm-up left breadth and the screener
        empty, and the status blank, for the whole warm-up."""
        st = self.screener.status()
        if not st["built"] or st["stale"]:
            self._screener_job()
        elif self.screener.prices_due():
            self._screener_job(prices_only=True)

    def retry_screener_prices(self) -> None:
        """Fetch the screener's prices again a few minutes after a refresh that lost some (B-309)."""
        if self.screener.status().get("prices_not_current") and self.screener.prices_due():
            self._screener_job(prices_only=True)

    def _warm_history(self) -> None:
        txns = self.portfolios.active_transactions(ALL)
        if txns:
            start = min(t.ts for t in txns).astimezone(NY).date()
            benchmarks = {p["benchmark"] for p in self.portfolios.list_portfolios()}
            self.market.daily_closes_many(sorted({t.symbol for t in txns} | benchmarks), start)

    def add_transactions(self, portfolio: str, items: list[TxnInput], source: str = "cli",
                         dry_run: bool = False) -> dict:
        """Record trades (see PortfolioService.add_transactions). A sell that closes a position you hold
        nowhere else also switches off your alerts tied to holding it (alerts.CLOSES_WITH_POSITION);
        `closed_positions` says which (would be, on a dry run). Its notes leave the due list (notes_due)."""
        out = self.portfolios.add_transactions(portfolio, items, source, dry_run)
        closed = [p["after"]["symbol"] for p in out["positions"] if p["before"]["qty"] > 0 and p["after"]["qty"] <= 0]
        if not closed or (not dry_run and not out["inserted_ids"]):
            out["closed_positions"] = []
            return out
        held = self.held_positions()
        if dry_run:  # the sell isn't saved yet: this portfolio's shares still count in `held`
            mine = self.portfolios.positions(self.portfolios.get_portfolio(portfolio).id)
            held = {s: h for s, h in held.items() if h[0] - (mine[s].qty if s in mine else 0) > 0}
        out["closed_positions"] = [
            {"symbol": sym, "still_held_elsewhere": sym in held,
             "alerts_deactivated": [] if sym in held else self.alerts.close_position(sym, source, dry_run)}
            for sym in closed]
        return out

    def open_symbols(self, ref: str) -> list[str]:
        p = self.portfolios.view(ref)
        return sorted(s for s, pos in self.portfolios.positions(p.id if p.id is not None else ALL).items() if pos.is_open)

    def portfolio_fundamentals(self, ref: str, wait: bool = False) -> dict:
        """Cached fundamentals for every open position in one call (see symbol_fundamentals)."""
        return {"portfolio": self.portfolios.view(ref).name, **self.symbol_fundamentals(self.open_symbols(ref), wait)}

    def watchlist_fundamentals(self, name: str = DEFAULT_WATCHLIST) -> dict:
        return {"watchlist": name, **self.symbol_fundamentals([i["symbol"] for i in self.watchlists.items(name)])}

    def _return_series(self, symbols: list[str]) -> dict[str, tuple[list[tuple[date, float]], dict]]:
        """{symbol: (daily closes to the latest one, range_bases)}: the closes and base dates that both the
        momentum figures and Compare's chart measure from, so the two can't disagree (B-286)."""
        closes = self.market.daily_closes_many(symbols, datetime.now(NY).date() - timedelta(days=5 * 366 + 10))
        status = market_status()
        anchor = _return_anchor(status)
        # While Yahoo's bar for the last session is late, end at the quote's close for it, as the stock
        # page and risk/performance do (B-142): the bases already count from that session (B-157).
        self._fill_last_session(closes, date.fromisoformat(status["last_session"]))
        out = {}
        for sym, by_day in closes.items():
            series = sorted(by_day.items())
            out[sym] = series, range_bases(series, anchor, {**RETURN_MONTHS, "3Y": 36})
        return out

    def price_stats(self, symbols: list[str]) -> dict[str, dict[str, float | None]]:
        """From cached daily closes, to the latest close: the momentum returns (1W, 1M, 3M, 6M, YTD,
        1Y) measured from the same bases as the stock chart's ranges (return_bases), and the 3- and
        5-year compound annual growth rate of the price (price only; null when the history is shorter).
        Computed here rather than taken from Finnhub, whose figures lag a session and use other bases."""
        out: dict[str, dict[str, float | None]] = {}
        for sym, (series, bases) in self._return_series(symbols).items():
            last = series[-1][1] if series else None

            def ret(label: str) -> float | None:
                b = bases.get(label)
                return (last / b["close"] - 1) * 100 if last is not None and b and b["close"] else None

            stats: dict[str, float | None] = {key: ret(label) for key, label in MOMENTUM_RANGES.items()}
            for years in (3, 5):
                r = ret(f"{years}Y")
                stats[f"cagr_{years}y_pct"] = ((1 + r / 100) ** (1 / years) - 1) * 100 if r is not None else None
            out[sym] = stats
        return out

    @staticmethod
    def _history_part(what: str, fn, default):
        """Run a call that only feeds figures derived from price history (returns, CAGR, earnings
        reactions). If the history download or write fails (a provider outage, a bad bar), return
        `default` and a short reason, so the rest of the response still stands."""
        try:
            return fn(), None
        except Exception as e:  # noqa: BLE001 - only history-derived calls come through here
            if isinstance(e, ArgusError):
                msg = "not configured" if e.code == "NOT_CONFIGURED" else e.message
            else:
                msg = f"{type(e).__name__}: {str(e).splitlines()[0] if str(e) else ''}"
            log.warning("%s: %s", what, msg)
            return default, f"Price history unavailable ({msg[:200]}); returns and other history figures are left empty."

    PRICE_STATS = (*MOMENTUM_RANGES, "cagr_3y_pct", "cagr_5y_pct")

    @staticmethod
    def _derived(m: dict) -> dict:
        """Figures computed from other metrics, so every page shows the same value. FCF margin is
        stored with its source (market.with_fcf_margin: never one source's FCF over another's revenue)."""
        return {"fcf_margin_pct": m.get("fcf_margin_pct")}

    def fundamentals(self, symbol: str, fields: list[str] | None = None, refresh: bool = False) -> dict:
        """One symbol's fundamentals with the same computed figures the portfolio views add (momentum
        returns, 3Y/5Y price CAGR, FCF margin, P/E from the current price)."""
        sym = normalize_symbol(symbol)
        computed = set(self.PRICE_STATS)
        stored = [f for f in fields if f not in computed] if fields else None
        price = None  # P/E is the current price ÷ EPS (market.with_pe): this quote, not whatever is cached
        try:
            q = self.market.get_quotes([sym])[0].get(sym)
            price = q.price if q else None
        except ArgusError as e:
            log.warning("quote %s: %s", sym, e.message)
        # Price stats first: they bring the daily closes in, the price P/E falls back to without a quote.
        stats, err = self._history_part(f"price stats {sym}", lambda: self.price_stats([sym]).get(sym, {}),
                                        dict.fromkeys(self.PRICE_STATS))
        out = self.market.get_fundamentals(sym, stored or (None if not fields else ["market_cap"]), refresh,
                                           price=price)
        if fields and not stored:
            out["metrics"] = {}
        full = self.market.cached_fundamentals([sym]).get(sym, {}).get("metrics", {}) or out["metrics"]
        extra = stats | self._derived(full)
        if fields:
            extra = {k: v for k, v in extra.items() if k in fields}
        sources = out.get("sources", {}) | {k: "argus" for k in extra if k in MOMENTUM_RANGES}
        metrics = out["metrics"] | extra
        errors = dict(out.get("errors") or {}) | ({"price_history": err} if err else {})
        if hist_err := self._fill_moving_averages({sym: (metrics, sources, errors)}):
            errors.setdefault("price_history", hist_err)
        return out | {"metrics": metrics, "sources": sources, "errors": errors}

    SMA_DAYS = {"sma50": 50, "sma200": 200}

    def _fill_moving_averages(self, rows: dict[str, tuple[dict, dict, dict]]) -> str | None:
        """50- and 200-day averages of Argus's own daily closes through the last completed session,
        the same closes and session close-vs-SMA alerts use (session_closes, B-263): Yahoo's
        fiftyDayAverage/twoHundredDayAverage lag a session, and its summary sometimes comes back blank
        (B-255). For {symbol: (metrics, sources, errors)} in place, one read of the cached closes for
        them all, shared by the one-symbol and the batch views (B-258). Source "history through
        <session>"; the provider's figure stays only when the history is too short (or unavailable),
        and a field still empty says why in `errors["history"]`. Fields absent from `metrics` (not
        asked for) are left alone. Returns the history's failure, if any."""
        want = {s: [k for k in self.SMA_DAYS if k in m] for s, (m, _, _) in rows.items()}
        want = {s: ks for s, ks in want.items() if ks}
        if not want:
            return None
        closes, err = self._history_part("moving averages",
                                         lambda: self.session_closes(list(want), days=320), {})  # ~215 sessions
        if err:
            return err
        for sym, keys in want.items():
            metrics, sources, errors = rows[sym]
            days, series = closes.get(sym, ([], []))
            for k in keys:
                n = self.SMA_DAYS[k]
                if len(series) >= n:
                    metrics[k], sources[k] = sum(series[-n:]) / n, f"history through {days[-1].isoformat()}"
                elif metrics[k] is None:
                    errors.setdefault("history", f"{len(series)} daily closes, too few for the {n}-day average")
        return None

    def symbol_fundamentals(self, syms: list[str], wait: bool = False) -> dict:
        """Cached fundamentals for many symbols in one call, plus price stats and derived figures. Missing or stale
        symbols are refreshed in the background (or now, with `wait`); `pending` lists them so a
        client can poll."""
        cached = self.market.cached_fundamentals(syms)
        stale = [s for s in syms if s not in cached or not cached[s]["fresh"]]
        if stale and wait:
            self.market.refresh_fundamentals(stale)
            cached, todo = self.market.cached_fundamentals(syms), []
        elif self.job_running("fundamentals"):
            todo = stale  # still being fetched
        else:
            # Symbols without a row 15 minutes after a try have failed (no provider has them): don't retry or
            # wait on them. A row keeps its own time for the next try (market._next_try).
            now = time.monotonic()
            todo = [s for s in stale if now - self._fund_attempted.get(s, -1e9)
                    > (FUNDAMENTALS_RETRY_S if s in cached else FUND_RETRY_S)]
            if todo:
                self._fund_attempted |= {s: now for s in todo}
                self.run_background("fundamentals", lambda: self.market.refresh_fundamentals(todo))
        stats, err = self._history_part("price stats", lambda: self.price_stats(syms), {})  # absent = null
        metrics = {s: dict.fromkeys(self.SMA_DAYS) | c["metrics"] | self._derived(c["metrics"]) for s, c in cached.items()}
        for s, v in stats.items():
            metrics.setdefault(s, {}).update(v)
        # The same fallbacks and reasons as the one-symbol view (B-258): forward EPS/P/E come with the
        # cached rows (market.with_pe_forward); the moving averages from the closes here.
        sources = {s: {k: v for k, v in c["sources"].items() if not k.startswith("_")} for s, c in cached.items()}
        sym_errors = {s: dict(c["sources"].get("_errors") or {}) for s, c in cached.items()}
        hist_err = self._fill_moving_averages({s: (metrics[s], sources[s], sym_errors[s]) for s in cached}) \
            if not err else None
        errors: dict = {s: e for s, e in sym_errors.items() if e}
        if err or hist_err:
            errors["price_history"] = err or hist_err
        return {"symbols": syms, "pending": todo, "metrics": metrics, "sources": sources,
                "as_of": {s: c["as_of"].isoformat() for s, c in cached.items()},
                "beta_basis": {s: beta_basis(c["metrics"], c["sources"]) for s, c in cached.items()},
                "errors": errors}

    def held_positions(self) -> dict[str, tuple[float, float]]:
        """symbol -> (total shares, weighted average cost) across your portfolios (every account's, for SYSTEM)."""
        agg: dict[str, list[float]] = {}
        for p in self.portfolios.list_portfolios():
            if p.get("shared"):
                continue
            for sym, pos in self.portfolios.positions(p["id"]).items():
                if pos.is_open:
                    a = agg.setdefault(sym, [0.0, 0.0])
                    a[0] += pos.qty
                    a[1] += pos.cost_basis
        return {s: (q, c / q) for s, (q, c) in agg.items() if q}

    def search(self, query: str, limit: int = 10) -> list[dict]:
        """Symbol search that ranks your holdings and watchlist first."""
        return self.market.search(query, limit, prefer=set(self.tracked_symbols()))

    def tracked_symbols(self) -> list[str]:
        watched = [i["symbol"] for w in self.watchlists.list_watchlists() for i in self.watchlists.items(w["name"])]
        return sorted(set(self.held_positions()) | set(watched))

    def upcoming_events(self, days_ahead: int = EVENTS_DAYS_AHEAD, days_back: int = 7, refresh: bool = True,
                        symbols: list[str] | None = None, portfolio: str | None = None) -> dict:
        """Events for `symbols`, else one portfolio's holdings, else (or for ALL) holdings + watchlist.
        Without `symbols`, `macro` adds the week's FOMC decision, the last session's major prints and the next
        two days' major releases."""
        scoped = not symbols and portfolio and str(portfolio).lower() != ALL
        now = datetime.now(NY)
        today = now.date()
        start, end = today - timedelta(days=days_back), today + timedelta(days=days_ahead)
        by_pf: dict = {}
        for t in self.portfolios.active_transactions(portfolio if scoped else ALL):
            by_pf.setdefault(t.portfolio_id, []).append(t)
        if symbols:
            syms = [normalize_symbol(x) for x in symbols]
        elif scoped:
            syms = sorted(s for s, p in self.portfolios.positions(portfolio).items() if p.is_open)
            # Positions closed recently may still be owed a payment in the window (shares held into its ex-date).
            reach = datetime.combine(start - timedelta(days=dividends_mod.MATCH_DAYS), datetime.min.time(), NY)
            syms += sorted({t.symbol for txns in by_pf.values() for t in txns if t.ts >= reach} - set(syms))
        else:
            syms = self.tracked_symbols()
        refreshed = self.events.refresh(syms) if refresh else {"refreshed": [], "failed": {}}
        held = ({s for s, p in self.portfolios.positions(portfolio).items() if p.is_open} if scoped
                else set(self.held_positions()))  # `held` means held in that portfolio
        rows = self.events.between(syms, start, end, ["earnings", "ex_dividend", "dividend_pay"])
        announced_ex = self.events.between(syms, start - timedelta(days=dividends_mod.MATCH_DAYS),
                                           end + timedelta(days=ANNOUNCED_REACH_DAYS), ["ex_dividend"])
        histories = self.dividend_histories(syms)

        def shares_at(sym: str, d: date) -> float:
            """Shares held going into day `d` (in this portfolio, else across all), as Dividends counts them."""
            cutoff = datetime.combine(d, datetime.min.time(), NY)
            return sum(pos.qty for txns in by_pf.values()
                       if (pos := build_positions([t for t in txns if t.symbol == sym and t.ts < cutoff]).get(sym)))

        announced = {s: set() for s in syms}
        for e in announced_ex:
            announced[e["symbol"]].add(date.fromisoformat(e["date"]))
        paid = {s: {date.fromisoformat(d): a for d, a in histories.get(s, [])} for s in syms}
        ex_dates = {s: set(paid[s]) | announced[s] for s in syms}
        # The Dividends projection, with declared ex-dates in place of its estimates, through the window.
        proj = {s: dividends_mod.analyze_holding(histories.get(s, []), shares_at(s, today + timedelta(days=1)),
                                                 lambda d, s=s: shares_at(s, d), today, announced[s], end)
                for s in syms}

        def expected(r: dict, sym: str, ex: date) -> None:
            """Cash per share (paid, else projected) and the amount for shares held into ex-date `ex`."""
            per_share = paid[sym].get(ex, proj[sym].get("per_payment"))
            if per_share is not None:
                r["per_share"], r["amount"] = per_share, per_share * shares_at(sym, ex)

        for r in rows:
            # `held`: a current position. Dividends also carry `entitled`: shares were held going into
            # the ex-date (for a payment, the latest ex-date before it), which is who gets the cash -
            # not shares bought since, and still shares sold since (B-181).
            r["held"] = r["symbol"] in held
            if r["kind"] == "earnings":
                continue
            ex = date.fromisoformat(r["date"])
            if r["kind"] == "dividend_pay":
                prior = [d for d in ex_dates[r["symbol"]] if ex - timedelta(days=dividends_mod.MATCH_DAYS) <= d <= ex]
                if not prior:  # ex-date unknown: whether it's owed can't be told
                    r["entitled"] = None
                    continue
                ex = max(prior)
                r["ex_date"] = ex.isoformat()
            r["entitled"] = shares_at(r["symbol"], ex) > 0
            expected(r, r["symbol"], ex)
        if scoped:
            # A portfolio's calendar keeps a closed position's dividends only where it's owed them, and a
            # payment it isn't owed only beside the ex-date row that explains it (B-247).
            shown_ex = {(r["symbol"], r["date"]) for r in rows if r["kind"] == "ex_dividend"}
            rows = [r for r in rows if r.get("entitled") if r["symbol"] not in held] + [
                r for r in rows if r["symbol"] in held and (r["kind"] != "dividend_pay" or r["entitled"] is not False
                                                            or (r["symbol"], r.get("ex_date")) in shown_ex)]
        # Ex-dates the Dividends page estimates in the window (declared ones are already rows).
        for sym in syms:
            for x in proj[sym]["projected"]:
                if x["estimated_date"] and x["ex_date"] <= end.isoformat() and (sym in held or x["shares"] > 0):
                    rows.append({"symbol": sym, "kind": "ex_dividend", "date": x["ex_date"], "hour": None,
                                 "estimated": True, "per_share": x["per_share"], "amount": x["amount"],
                                 "source": "estimate", "held": sym in held, "entitled": x["shares"] > 0})
        rows.sort(key=lambda r: (r["date"], r["symbol"]))
        rows = self._on_estimate_basis(self.events.with_results(rows), refresh)
        upcoming, recent = _split_events(rows, now, market_status(now)["last_session"])
        return {
            "as_of": today.isoformat(),
            "upcoming": upcoming,
            "recent": recent,
            "refresh_failed": refreshed["failed"],
        } | ({} if symbols else {"macro": self.macro_brief()})  # the Dashboard's Coming up shows it (B-038)

    def alert_splits(self, symbols: list[str], quotes: dict[str, Quote] | None = None) -> tuple[dict, dict, dict]:
        """What price alerts need to know about splits (alerts.split_basis): the ones Yahoo reported, the
        ones only the quotes suggest, and the quotes used (`quotes`, or the latest). Never downloads history."""
        if quotes is None:
            try:
                quotes = self.market.get_quotes(symbols)[0]
            except Exception as e:  # noqa: BLE001 - Yahoo's reported splits still count
                log.warning("quotes for the split check: %s", e)
                quotes = {}
        return self.market.splits(symbols), self.market.split_suspects(quotes), quotes

    def confirm_splits(self, symbol: str, quote: Quote, since: date) -> tuple[Quote, str | None]:
        """Before a price alert set on `since` fires: bring the daily history from then on up to date, which
        is where splits are learned (a restored instance has none). Returns the quote and why the history
        couldn't be had, if so. After a split-like move the history is asked for at once and the previous
        close taken from a provider: the stream carries over yesterday's last price, on the old basis."""
        if quote.prev_close is None or splits_mod.rebased(quote.price, quote.prev_close):
            self.market.recheck_daily(symbol)
            fresh = self.market.get_quotes([symbol], max_age_s=0)[0].get(symbol)
            if fresh and fresh.prev_close and session_date(fresh.as_of) == session_date(quote.as_of):
                quote = replace(quote, prev_close=fresh.prev_close)
        try:
            self.market.daily_closes_many([symbol], since)
        except ArgusError as e:
            return quote, e.message
        return quote, None

    def evaluate_alerts(self, live_quotes: dict[str, Quote] | None = None) -> list[dict]:
        """Check active alerts now; returns the ones that newly fired this session."""
        active = self.alerts.list(now=False)
        if not active:
            return []
        syms = sorted({a["symbol"] for a in active})
        quotes = {s: live_quotes[s] for s in syms if live_quotes and s in live_quotes}
        missing = [s for s in syms if s not in quotes]
        if missing:
            quotes |= self.market.get_quotes(missing)[0]
        cost_by_account: dict[int, dict[str, float]] = {}

        def costs(account_id: int) -> dict[str, float]:
            """An alert's own account's average costs (background checks see every account's alerts)."""
            if account_id not in cost_by_account:
                with access.acting_as(account_id):
                    cost_by_account[account_id] = {s: c for s, (_, c) in self.held_positions().items()}
            return cost_by_account[account_id]
        today = datetime.now(NY).date()

        def metrics(sym: str) -> dict:
            try:
                return self.market.get_fundamentals(sym)["metrics"]
            except ArgusError:
                return {}

        return self.alerts.evaluate(quotes, metrics, costs, self.events.next_earnings(syms, today),
                                    session_date(datetime.now(UTC)))

    def daily_brief(self, ref: str, live_quotes: dict[str, Quote] | None = None, news: bool = True) -> dict:
        """Structured facts for a pre-market / post-close brief. The agent writes the prose."""
        status = market_status()
        summ = self.portfolio(ref, True, False, live_quotes)
        positions = summ["positions"]
        bench_sym = summ["portfolio"]["benchmark"]
        bench = (live_quotes or {}).get(bench_sym) or self.market.get_quotes([bench_sym])[0].get(bench_sym)
        priced = [p for p in positions if p.get("change_pct") is not None]
        by_pct = sorted(priced, key=lambda p: p["change_pct"])
        by_dollar = sorted(priced, key=lambda p: -abs(p.get("day_pnl") or 0))

        def pick(p: dict) -> dict:
            return {k: p.get(k) for k in ("symbol", "change_pct", "day_pnl", "price", "weight_pct", "unrealized_pct")}

        near = []
        for p in positions:
            try:
                m = self.market.get_fundamentals(p["symbol"], ["high_52w", "low_52w"])["metrics"]
            except ArgusError:
                continue
            price, hi, lo = p.get("price"), m.get("high_52w"), m.get("low_52w")
            if not (price and hi and lo) or not lo * 0.9 <= price <= hi * 1.1:
                continue  # missing or inconsistent range (e.g. a different listing's currency)
            if price >= hi * 0.97:
                near.append({"symbol": p["symbol"], "near": "52w_high", "gap_pct": (price / hi - 1) * 100})
            elif price <= lo * 1.03:
                near.append({"symbol": p["symbol"], "near": "52w_low", "gap_pct": (price / lo - 1) * 100})

        events = self.upcoming_events(days_ahead=EVENTS_DAYS_AHEAD, days_back=3, portfolio=ref)
        mine = None if str(ref).lower() == ALL else set(self.open_symbols(ref))
        self.evaluate_alerts(live_quotes)
        last_session = date.fromisoformat(status["last_session"])
        today = datetime.now(NY).date()
        earnings_end = (today + timedelta(days=BRIEF_EARNINGS_DAYS_AHEAD)).isoformat()
        out = {
            "portfolio": summ["portfolio"]["name"],
            "market": {k: status[k] for k in ("session", "is_trading_day", "last_session", "next_open")},
            "totals": {k: summ["totals"].get(k) for k in ("market_value", "day_pnl", "day_pnl_pct", "unrealized_pnl",
                                                         "unrealized_pct", "position_count")},
            "benchmark": {"symbol": bench_sym, "change_pct": bench.change_pct if bench else None},
            "top_gainers": [pick(p) for p in reversed(by_pct) if p["change_pct"] > 0][:5],
            "top_losers": [pick(p) for p in by_pct if p["change_pct"] < 0][:5],
            "largest_dollar_moves": [pick(p) for p in by_dollar[:5]],
            # Positions closed in the last session: their Day P&L is in totals.day_pnl but in no row (B-221).
            "closed_today": summ.get("closed_today", []),
            "near_52w_extremes": near,
            "split_warnings": summ.get("split_warnings", []),
            "earnings_upcoming": [e for e in events["upcoming"] if e["kind"] == "earnings" and e["date"] <= earnings_end],
            "earnings_recent": [e for e in events["recent"] if e["kind"] == "earnings"],
            "earnings_days_ahead": BRIEF_EARNINGS_DAYS_AHEAD,
            "dividends_upcoming": [e for e in events["upcoming"] if e["kind"] != "earnings"],
            "dividends_days_ahead": EVENTS_DAYS_AHEAD,
            "alerts_fired": self._brief_alerts(min(last_session, today), mine),
            "theses_due": self.notes_due(ref, mine),
            **self._brief_watchlists(mine, live_quotes),
            "macro": events["macro"],
            "markets": self.market_gauges(),
        }
        if news:
            out["headlines"] = self._brief_headlines(positions, last_session)
            # The day's political / macro story is in no holding's news (B-245).
            out["market_news"] = self._brief_market_news(positions, last_session)
        return out

    def _brief_market_news(self, positions: list[dict], last_session: date) -> list[dict]:
        """The BRIEF_MARKET_NEWS most relevant market headlines (events.pick_market_news): the last session's
        wrap, then index moves, oil / the Fed / rates / data, and the held companies and their sectors before
        the newest (B-249), at most two per story. From all of /api/market-news, not just the 10 Markets
        shows: over a weekend the wrap is further down."""
        syms = list(dict.fromkeys(p["symbol"] for p in positions))
        with session_scope(self.engine) as s:
            sectors = list(s.scalars(select(Instrument.sector).where(Instrument.symbol.in_(syms))))
        opened, closed, reopens = session_hours(last_session)
        return events_mod.pick_market_news(
            self.market_news(MARKET_NEWS_LIMIT)["items"], BRIEF_MARKET_NEWS,
            since=session_hours(session_before(last_session))[1], opened=opened, closed=closed, reopens=reopens,
            about=[self._news_about(x) for x in syms], sectors=sectors)

    def macro_brief(self) -> dict:
        """The FOMC decision of the last week, the major US releases of the last session and the next two
        trading days (`market_context.macro_brief`), from the Markets calendar. The fetch runs in the background and
        is waited on for MACRO_WAIT_S at most: a slow Nasdaq leaves the brief with the day's last answer
        or the releases kept on disk, never hanging (B-038)."""
        today = datetime.now(NY).date()

        def fetch():
            rows = self.macro.economic_calendar(21)[0]  # the Markets page's window, so the cache is shared
            self._econ_rows = (datetime.now(NY).date(), rows)
        self.run_background("econ-calendar", fetch)
        deadline = time.monotonic() + MACRO_WAIT_S
        while self.job_running("econ-calendar") and time.monotonic() < deadline:
            time.sleep(0.02)
        day, rows = self._econ_rows or (None, [])
        rows = rows if day == today else []
        # The calendar starts at the last session; a decision earlier in the week is in the kept store.
        first = min((e["date"] for e in rows), default=None)
        try:
            kept = self.macro.kept_releases(today - timedelta(days=context_mod.MACRO_DECISION_DAYS))
        except Exception as e:  # noqa: BLE001 - an unreadable store leaves the section to the fetch
            log.warning("kept releases unavailable: %s", e)
            kept = []
        return context_mod.macro_brief([e for e in kept if first is None or e["date"] < first] + rows, datetime.now(NY))

    def _brief_alerts(self, since: date, held: set[str] | None) -> list[dict]:
        """Every alert of yours that fired since `since` (the Dashboard's "Alerts this session"), not only
        those on the portfolio's holdings: a watchlist alert, or one on a position sold in the session
        (often the alert that caused the sale), stays listed (B-227). Each is marked `held` (in this
        portfolio; in any of yours for "all") with the watchlists naming it; held ones first, newest first."""
        held = held if held is not None else set(self.held_positions())
        watched = self.watchlists.memberships()
        rows = [a | {"held": a["symbol"] in held, "lists": watched.get(a["symbol"], [])}
                for a in self.alerts.fired(since=since)]
        return sorted(rows, key=lambda a: not a["held"])

    def _brief_headlines(self, positions: list[dict], last_session: date) -> dict[str, list[dict]]:
        """Up to BRIEF_HEADLINES_EACH headlines about each holding (the biggest absolute movers first, up to
        BRIEF_HEADLINE_SYMBOLS), from the close before the last completed session until now: on a weekend
        or holiday that still holds the last session's news and what came after its close, which a window
        counted back from now loses. Research's fetch (same window and session) shares the cache."""
        ranked = sorted(positions, key=lambda p: (p.get("change_pct") is None, -abs(p.get("change_pct") or 0)))
        syms = list(dict.fromkeys(p["symbol"] for p in ranked))[:BRIEF_HEADLINE_SYMBOLS]
        prev = session_before(last_session)
        since = datetime(prev.year, prev.month, prev.day, 16, tzinfo=NY)
        with ThreadPoolExecutor(max_workers=4) as pool:  # network calls only; the token bucket paces them
            fetched = dict(zip(syms, pool.map(lambda s: self.events.news(s, days=7, limit=250, session=last_session),
                                              syms)))
        out = {}
        for sym in syms:
            # Only items naming the company; those naming it in the headline first (a summary-only mention
            # is often a market roundup listing it among others).
            about = self._news_about(sym)
            recent = [n for n in fetched[sym] if datetime.fromisoformat(n["ts"]) >= since]
            if items := ([n for n in recent if about(n["headline"])]
                         + [n for n in recent if not about(n["headline"]) and about(n.get("summary"))]
                         )[:BRIEF_HEADLINES_EACH]:
                out[sym] = items
        return out

    def notes_due(self, ref: str, held: set[str] | None = None) -> list[dict]:
        """The newest unarchived note with a review date on each symbol the portfolio holds or any of
        the account's watchlists names, when that review is within the next week or overdue. A newer
        review supersedes older ones, which aren't listed on their own: `older` counts the symbol's
        other open notes written before it (B-229). Each row carries `when` (overdue / today /
        this_week, overdue first), `held` (in this portfolio; any of yours for "all") and the
        watchlists it's on. On a symbol you sold all of (held in none of your portfolios; the row says
        `closed_position: true`), notes written before the closing sell's session whose review falls
        on or before that session are about the closed position and left out; nothing is archived.
        A note written on the sell's session date or later (the trader writes the sell note and
        re-entry plan the evening of the session, sometimes seconds before recording the sale), or
        reviewing after that session, still shows (B-234)."""
        held_anywhere = set(self.held_positions())
        if held is None:
            held = held_anywhere if str(ref).lower() == ALL else set(self.open_symbols(ref))
        watched = self.watchlists.memberships()
        today = datetime.now(NY).date()
        due_by = today + timedelta(days=NOTES_DUE_DAYS_AHEAD)
        notes = [n for n in self.notes.list() if n["symbol"] in held or n["symbol"] in watched]
        sold = self.portfolios.last_sells(sorted({n["symbol"] for n in notes} - held_anywhere))

        def closed(n: dict) -> bool:
            if (last := sold.get(n["symbol"])) is None:
                return False
            recorded, traded = last
            session = _utc(traded).astimezone(NY).date()
            created = _utc(datetime.fromisoformat(n["created_at"]))
            return (created <= recorded and created.astimezone(NY).date() < session
                    and (not n["review_on"] or date.fromisoformat(n["review_on"]) <= session))

        by_symbol: dict[str, list[dict]] = {}
        for n in notes:
            if not closed(n):
                by_symbol.setdefault(n["symbol"], []).append(n)
        out = []
        for sym, rows in by_symbol.items():
            rows.sort(key=lambda n: (n["created_at"], n["id"]), reverse=True)
            newest = next((n for n in rows if n["review_on"]), None)
            if newest is None or (review := date.fromisoformat(newest["review_on"])) > due_by:
                continue
            when = "overdue" if review < today else "today" if review == today else "this_week"
            older = sum((n["created_at"], n["id"]) < (newest["created_at"], newest["id"]) for n in rows)
            out.append(newest | {"when": when, "older": older, "held": sym in held, "lists": watched.get(sym, []),
                                 "closed_position": sym in sold})
        return sorted(out, key=lambda n: (n["review_on"], n["symbol"]))

    def _brief_watchlists(self, held: set[str] | None, live_quotes: dict[str, Quote] | None) -> dict:
        """Movers >= 3% and earnings (next 7 days, last 3) across every one of the account's watchlists,
        one row per symbol naming its lists; `held` marks symbols held in the brief's portfolio."""
        watched = self.watchlists.memberships()
        syms = list(watched)
        quotes = {s: live_quotes[s] for s in syms if live_quotes and s in live_quotes}
        if missing := [s for s in syms if s not in quotes]:
            quotes |= self.market.get_quotes(missing)[0]
        held = held if held is not None else set(self.held_positions())
        is_held = held.__contains__
        movers = [{"symbol": s, "change_pct": q.change_pct, "price": q.price, "lists": watched[s], "held": is_held(s)}
                  for s in syms if (q := quotes.get(s)) and q.change_pct is not None and abs(q.change_pct) >= 3]
        self.events.refresh(syms)
        now = datetime.now(NY)
        rows = self.events.between(syms, now.date() - timedelta(days=3), now.date() + timedelta(days=7), ["earnings"])
        rows = [r | {"lists": watched[r["symbol"]], "held": is_held(r["symbol"])}
                for r in self._on_estimate_basis(self.events.with_results(rows))]
        upcoming, recent = _split_events(rows, now, market_status(now)["last_session"])
        return {"watchlist_movers": movers, "watchlist_earnings": {"upcoming": upcoming, "recent": recent}}

    # -- analysis: exposure, targets, drift, what-if -------------------------------
    FUND_PROFILE_MAX_AGE = timedelta(days=7)
    FUND_PROFILE_EMPTY_RETRY = timedelta(hours=1)

    def fund_profiles(self, symbols: list[str]) -> dict[str, dict]:
        """ETF look-through data, cached a week; non-funds are cached as empty profiles. A fund whose
        profile came back empty (Yahoo fails now and then) is asked again after an hour, not a week."""
        now = datetime.now(UTC)
        out: dict[str, dict] = {}
        with session_scope(self.engine) as s:
            cached = list(s.scalars(select(FundProfile).where(FundProfile.symbol.in_(symbols))))
            empty = [fp.symbol for fp in cached if not fp.data]
            funds = {cp.symbol for cp in s.scalars(select(CompanyProfile).where(CompanyProfile.symbol.in_(empty)))
                     if cp.data.get("quote_type") in self.FUND_TYPES} if empty else set()
            for fp in cached:
                max_age = self.FUND_PROFILE_EMPTY_RETRY if not fp.data and fp.symbol in funds else self.FUND_PROFILE_MAX_AGE
                # Fund rows cached before asset classes were collected are refetched.
                if now - fp.as_of < max_age and (not fp.data or "asset_classes" in fp.data):
                    out[fp.symbol] = fp.data
        yahoo = self.market.profile_provider
        todo = [x for x in symbols if x not in out]
        if yahoo is not None and todo:
            with ThreadPoolExecutor(max_workers=8) as pool:
                fetched = dict(zip(todo, pool.map(yahoo.get_fund_profile, todo)))
            with session_scope(self.engine) as s:
                for sym, data in fetched.items():
                    upsert(s, FundProfile, symbol=sym, as_of=now, data=data)
            out |= fetched
        missing = [x for x in symbols if not out.get(x)]
        if missing and self.market.sec is not None:
            with session_scope(self.engine) as s:
                funds = [cp.symbol for cp in s.scalars(select(CompanyProfile).where(CompanyProfile.symbol.in_(missing)))
                         if cp.data.get("quote_type") in self.FUND_TYPES]
            for sym in funds:  # not stored: Yahoo is asked again within the hour
                out[sym] = self._nport_profile(sym)
        return {k: v for k, v in out.items() if v}

    NPORT_LOOKTHROUGH = 50  # largest stock holdings a fund's N-PORT look-through classifies

    def _nport_profile(self, sym: str) -> dict:
        """Look-through for a fund Yahoo has no profile for, from its latest SEC N-PORT: its largest US-listed
        stock holdings as top holdings, and sector weights from those holdings' own sectors. The rest of
        the fund stays unclassified."""
        try:
            nport = self.market.sec.fund_holdings(sym)
        except ProviderError as e:
            log.warning("N-PORT look-through %s: %s", sym, e)
            return {}
        if not nport:
            return {}
        # Named as on the holdings page: the filing's ticker, else OpenFIGI (cached per security).
        named = [r for r in self._nport_rows(nport, []) if r["kind"] == "stock" and r["symbol"] and r["us_listed"]]
        top = {r["symbol"]: {"symbol": r["symbol"], "name": r["name"], "weight": r["weight_pct"] / 100}
               for r in named[:self.NPORT_LOOKTHROUGH]}
        if not top:
            return {}
        self.market.refresh_instruments(list(top))
        with session_scope(self.engine) as s:
            sector_of = {i.symbol: i.sector for i in s.scalars(select(Instrument).where(Instrument.symbol.in_(top)))}
        sectors: dict[str, float] = {}
        for t, e in top.items():
            if sector := sector_of.get(t):
                sectors[sector] = sectors.get(sector, 0.0) + e["weight"]
        return {"sectors": sectors, "top_holdings": list(top.values()), "asset_classes": {}, "bond_ratings": {},
                "source": "sec", "as_of": nport["as_of"]}

    DIVIDEND_MAX_AGE = timedelta(hours=24)

    def dividend_histories(self, symbols: list[str]) -> dict[str, list[tuple[str, float]]]:
        """Ex-date dividend history per symbol (Yahoo), cached a day; a failed fetch keeps the old copy
        and a refresh is merged into it (see dividends.merge_history)."""
        now = datetime.now(UTC)
        fresh: dict[str, list] = {}
        stale: dict[str, list] = {}
        with session_scope(self.engine) as s:
            for row in s.scalars(select(DividendHistory).where(DividendHistory.symbol.in_(symbols))):
                (fresh if now - row.as_of < self.DIVIDEND_MAX_AGE else stale)[row.symbol] = [tuple(x) for x in row.data]
        yahoo = self.market.profile_provider
        todo = [x for x in symbols if x not in fresh]
        if yahoo is not None and todo:
            def fetch(sym):
                try:
                    return yahoo.get_dividends(sym)
                except ProviderError:
                    return None
            with ThreadPoolExecutor(max_workers=8) as pool:
                fetched = dict(zip(todo, pool.map(fetch, todo)))
            with session_scope(self.engine) as s:
                for sym, rows in fetched.items():
                    if rows is not None:
                        rows = dividends_mod.merge_history(stale.get(sym, []), rows, now.astimezone(NY).date())
                        upsert(s, DividendHistory, symbol=sym, as_of=now, data=[list(x) for x in rows])
                        fresh[sym] = rows
        return {sym: fresh.get(sym) or stale.get(sym, []) for sym in symbols}

    def dividends(self, ref: str, live_quotes: dict[str, Quote] | None = None) -> dict:
        """Forward dividend income and yield per holding, plus this year's dividends: estimated
        received so far (shares held at each ex-date) and projected for the rest of the year."""
        summ = self.portfolio(ref, True, False, live_quotes)
        rows = summ["positions"]
        p = self.portfolios.view(ref)
        by_sym: dict[str, list] = {}
        for t in self.portfolios.active_transactions(p.id if p.id is not None else ALL):
            by_sym.setdefault(t.symbol, []).append(t)

        def qty_at(sym: str, d: date) -> float:
            cutoff = datetime.combine(d, datetime.min.time(), NY)
            pos = build_positions([t for t in by_sym.get(sym, []) if t.ts < cutoff]).get(sym)
            return pos.qty if pos else 0.0

        # Positions sold since still earned the ex-dates they were held through this year.
        held = {r["symbol"] for r in rows}
        rows = rows + [{"symbol": s, "name": None, "qty": 0.0, "avg_cost": None, "cost_basis": 0.0,
                        "price": None, "market_value": 0.0, "closed": True}
                       for s in sorted(by_sym) if s not in held
                       and any(TxnType(t.type) in (TxnType.BUY, TxnType.OPENING) for t in by_sym[s])]
        syms = [r["symbol"] for r in rows]
        histories = self.dividend_histories(syms)
        today = datetime.now(NY).date()
        return {"portfolio": summ["portfolio"]["name"],
                **dividends_mod.analyze(rows, histories, qty_at, today, self.announced_ex_dates(syms, today))}

    def announced_ex_dates(self, symbols: list[str], today: date) -> dict[str, list[date]]:
        """Declared ex-dates per symbol from the events calendar (refreshed daily), recent and upcoming."""
        self.events.refresh(symbols)
        out: dict[str, list[date]] = {}
        for e in self.events.between(symbols, today - timedelta(days=dividends_mod.MATCH_DAYS),
                                     today + timedelta(days=366), ["ex_dividend"]):
            out.setdefault(e["symbol"], []).append(date.fromisoformat(e["date"]))
        return out

    def watchlist_dividends(self, name: str = DEFAULT_WATCHLIST, live_quotes: dict[str, Quote] | None = None) -> dict:
        """Yield, rate, frequency and next ex-date for watched symbols (no shares, so no income)."""
        syms = [i["symbol"] for i in self.watchlists.items(name)]
        quotes = {s: live_quotes[s] for s in syms if live_quotes and s in live_quotes}
        if missing := [s for s in syms if s not in quotes]:
            quotes |= self.market.get_quotes(missing)[0]
        rows = [{"symbol": s, "name": None, "qty": 0.0, "avg_cost": None, "cost_basis": 0.0,
                 "price": quotes[s].price if s in quotes else None, "market_value": 0.0} for s in syms]
        histories = self.dividend_histories(syms)
        today = datetime.now(NY).date()
        return {"watchlist": name, **dividends_mod.analyze(rows, histories, lambda s, d: 0.0, today,
                                                           self.announced_ex_dates(syms, today))}

    def watchlist_earnings(self, name: str = DEFAULT_WATCHLIST) -> dict:
        return {"watchlist": name, **self.earnings_for([i["symbol"] for i in self.watchlists.items(name)])}

    def delete_portfolio(self, ref: str, confirm: str | None = None, dry_run: bool = True, actor: str = "cli") -> dict:
        """Delete a portfolio and everything recorded in it. `confirm` must repeat its exact name; all
        records are saved to a snapshot in data/snapshots/ first, so it can be restored."""
        p = self.portfolios.get_portfolio(ref, write=True)
        if not dry_run:
            if confirm != p.name:
                raise ArgusError("INVALID_ARG", f"Confirm by giving the portfolio's exact name, '{p.name}'.")
            safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in p.name)
            backup = self.snapshots.dump(self.settings.data_dir / "snapshots" /
                                         f"argus-before-delete-{safe}-{datetime.now():%Y%m%d-%H%M%S}.json")["file"]
        out = self.portfolios.delete_portfolio(p.id, actor, dry_run)
        return out | ({} if dry_run else {"backup": backup})

    def _earnings_sources(self, sym: str, limit: int, today: date) -> tuple[list[str], tuple, dict]:
        """What earnings.build matches for a symbol: quarter ends, (Yahoo's reports, Finnhub's calendar, its EPS
        history), and what SEC tells about them (`estimated`, `gaap`, `gaap_estimates`)."""
        try:
            fin = self.market.get_financials(sym, "quarterly", limit, filing_status=False)
        except ArgusError:
            fin = {"periods": []}
        periods = [p["period_end"] for p in fin["periods"]]
        # In another currency (or per ADR) SEC's EPS says nothing about the providers' figures.
        gaap = {p["period_end"]: p["eps_diluted"] for p in fin["periods"] if p.get("eps_diluted") is not None} \
            if fin.get("units", {}).get("eps_diluted") == "USD/shares" else {}
        reit = False
        if gaap and self.market.sec is not None:
            try:
                reit = self.market.sec.is_reit(sym)
            except ProviderError as e:
                log.warning("sec industry of %s: %s", sym, e)
        yahoo = self.events.report_history(sym)
        estimated = not periods
        if estimated:  # no SEC data (foreign filer, not configured): use Yahoo's report dates
            past = [date.fromisoformat(r["date"]) for r in yahoo if r["date"] <= today.isoformat()][-limit:]
            periods = [(d - timedelta(days=30)).isoformat() for d in past]
        self.events.refresh([sym])
        calendar = self.events.between([sym], date(2000, 1, 1), today + timedelta(days=120), ["earnings"])
        return periods, (yahoo, calendar, self.events.results_history(sym)), {
            "estimated": estimated, "gaap": gaap, "gaap_estimates": reit}

    def _on_estimate_basis(self, rows: list[dict], refresh: bool = True) -> list[dict]:
        """Report rows for the lists (brief, calendar, watchlists, holdings), with the EPS estimate and actual
        the stock page shows where it doesn't take Finnhub's (earnings._comparable), so verdicts agree."""
        today = datetime.now(NY).date()
        for sym in self.events.eps_disputed(rows, refresh):
            periods, sources, facts = self._earnings_sources(sym, 8, today)
            built = earnings_mod.build(periods, *sources, {}, today, **facts)
            swapped = {(x["actual"], x["estimate"]): r for r in built["reports"] if (x := r.get("eps_replaced"))}
            for r in rows:
                if r["symbol"] == sym and (hit := swapped.get((r.get("epsActual"), r.get("epsEstimate")))):
                    r.update({"epsActual": hit["eps_actual"], "epsEstimate": hit["eps_estimate"],
                              "epsSurprisePct": hit["eps_surprise_pct"], "eps_source": "yahoo"})
        return rows

    def earnings_history(self, symbol: str, limit: int = 8) -> dict:
        """Each reported quarter (SEC quarter ends) with its report date and timing, EPS and revenue
        estimate vs actual, beat/miss, and the price reaction; plus the next scheduled report.
        Estimates come from Finnhub (adjusted EPS, revenue) or Yahoo (EPS, `eps_basis` "reported"). Where
        Finnhub's actual is the GAAP figure and Yahoo's isn't, EPS is Yahoo's pair and `eps_replaced` Finnhub's."""
        sym = normalize_symbol(symbol)
        today = datetime.now(NY).date()
        periods, sources, facts = self._earnings_sources(sym, limit, today)
        calendar = sources[1]
        start = (date.fromisoformat(min(periods)) if periods else today) - timedelta(days=10)
        history, err = self._history_part(f"earnings reactions {sym}", lambda: self.market.get_history(sym, "5y"), [])
        bars = {b.ts.astimezone(NY).date(): (b.o, b.c) for b in history if b.ts.astimezone(NY).date() >= start}
        quotes, _ = self.market.get_quotes([sym])
        status = market_status()
        # An after-close report's base is that session's close: from the quote until its bar arrives (B-134).
        last_session, q = date.fromisoformat(status["last_session"]), quotes.get(sym)
        close = session_close_from_quote(max(bars, default=None), q, last_session)
        if close is not None:
            bars[last_session] = (q.open or close, close)
        built = earnings_mod.build(periods, *sources, bars, today, quotes.get(sym), status["session"], **facts)
        # The next report is the one every list shows, from the calendar; Yahoo's only when that has none.
        nx = built["next"]
        if cal := self._last_and_next(self.events.with_results([dict(r) for r in calendar])).get(sym, {}).get("next"):
            d = date.fromisoformat(cal["date"])
            near = nx if nx and abs((date.fromisoformat(nx["date"]) - d).days) <= 2 else {}
            eps_est = cal.get("epsEstimate")
            built["next"] = {"date": cal["date"], "timing": earnings_mod.timing(None, cal.get("hour")) or near.get("timing"),
                             "eps_estimate": eps_est if eps_est is not None else near.get("eps_estimate"),
                             "revenue_estimate": cal.get("revenueEstimate")} | {
                                 k: cal[k] for k in ("status", "note") if k in cal}
        elif nx and (nx.get("status") == "awaiting" or _event_happened(
                {"kind": "earnings", "date": nx["date"], "hour": nx["timing"]}, datetime.now(NY), status["last_session"])):
            nx |= {"status": "awaiting", "note": events_mod.AWAITING_NOTE}  # its time passed, no result yet (B-254)
        return {"symbol": sym, "as_of": today.isoformat(), **built, "reports": built["reports"][:limit],
                "errors": {"price_history": err} if err else {}}

    def earnings_overview(self, ref: str) -> dict:
        """Per holding: the last reported quarter (EPS/revenue vs estimate) and the next report date."""
        p = self.portfolios.view(ref)
        return {"portfolio": p.name, **self.earnings_for(self.open_symbols(ref))}

    @staticmethod
    def _last_and_next(rows: list[dict]) -> dict[str, dict]:
        """Per symbol, its last report that's out and the next one, from calendar rows ordered by date. A
        date since the last report that passed without a result is still `next`, flagged awaiting (B-254)."""
        now = datetime.now(NY)
        today = now.date()
        out: dict[str, dict] = {}
        late: dict[str, dict] = {}
        late_from = (today - timedelta(days=earnings_mod.LATE_DAYS)).isoformat()
        for e in rows:
            o = out.setdefault(e["symbol"], {"last": None, "next": None})
            if e["date"] <= today.isoformat() and EventsService.happened(e):
                o["last"] = e
                late.pop(e["symbol"], None)
            elif late_from < e["date"] < today.isoformat():
                late.setdefault(e["symbol"], e)
            elif e["date"] >= today.isoformat() and o["next"] is None:
                o["next"] = e
        for sym, o in out.items():
            if (e := late.get(sym) or o["next"]) and not EventsService.happened(e) and _event_happened(e, now):
                o["next"] = e | {"status": "awaiting", "note": events_mod.AWAITING_NOTE}
        return out

    def earnings_for(self, syms: list[str]) -> dict:
        failed = self.events.refresh(syms)["failed"]
        today = datetime.now(NY).date()
        rows = self.events.between(syms, today - timedelta(days=120), today + timedelta(days=120), ["earnings"])
        found = self._last_and_next(self.events.with_results(rows))
        out: dict[str, dict] = {s: {"symbol": s, **found.get(s, {"last": None, "next": None})} for s in syms}
        # The free calendar only reaches a few weeks back; fill older last reports from EPS history.
        with session_scope(self.engine) as s:
            funds = {i.symbol for i in s.scalars(select(Instrument).where(Instrument.symbol.in_(syms)))
                     if i.type == "ETP" or i.sector == "ETF"}
        missing = [x for x in syms if out[x]["last"] is None and x not in funds]
        for sym, r in self.events.latest_results(missing).items():
            out[sym]["last"] = {"symbol": sym, "kind": "earnings", "date": None, **r, "source": "finnhub"}
        self._on_estimate_basis([o["last"] for o in out.values() if o["last"]])
        return {"as_of": today.isoformat(), "rows": list(out.values()), "refresh_failed": failed}

    def _screener_job(self, prices_only: bool = False) -> bool:
        def go():
            try:
                self.screener_started = time.time()
                set_progress = lambda msg: setattr(self, "screener_progress", msg)  # noqa: E731
                (self.screener.refresh_prices if prices_only else self.screener.build)(set_progress)
                self.screener_failed = None
            except Exception as e:
                self.screener_failed = (time.time(), str(e) or type(e).__name__)
                raise  # run_background logs it
            finally:
                self.screener_progress = self.screener_started = None
        return self.run_background("screener", go)

    def screener_waiting_note(self) -> str:
        """Why a figure that needs the universe (breadth, the screener) has none: a build is running,
        with its stage and how long it has run (a first build takes 10-15 minutes), the last build
        failed and why (B-257), or nothing has built it yet. One wording for the API, the Markets banner
        and the Screener page (B-212)."""
        def ago(t: float | None) -> str:
            mins = int((time.time() - t) // 60) if t else 0
            return f"{mins} min ago" if mins else "under a minute ago"
        if self.job_running("screener"):
            return f"screener universe building ({self.screener_progress or 'starting'}), started {ago(self.screener_started)}"
        if self.screener_failed:  # B-257: say why there's none rather than that nothing tried
            at, err = self.screener_failed
            return f"screener universe build failed {ago(at)}: {err} (retried after {SCREENER_RETRY_S // 60} minutes)"
        return "needs the screener's universe, not built yet (open the Screener page to build it)"

    def screener_status(self) -> dict:
        st = self.screener.status()
        return st | {"building": self.job_running("screener"), "progress": self.screener_progress,
                     "started_at": datetime.fromtimestamp(self.screener_started, UTC).isoformat() if self.screener_started else None,
                     "waiting": None if st["built"] else self.screener_waiting_note(),
                     "last_error": self.screener_failed[1] if self.screener_failed else None,
                     "last_error_at": datetime.fromtimestamp(self.screener_failed[0], UTC).isoformat() if self.screener_failed else None,
                     "fields": {k: {"label": l, "unit": u, "period": screener_mod.PERIODS.get(k)}
                                for k, (l, u) in screener_mod.FIELDS.items()}}

    def screen_stocks(self, filters: dict[str, list] | None = None, sort: str = "market_cap", descending: bool = True,
                      limit: int = 100, include_otc: bool = False, offset: int = 0,
                      symbols: list[str] | None = None) -> dict:
        """Screen US companies on SEC fundamentals (latest calendar year, latest quarter, TTM) and live market caps.
        `filters`: {field: [min, max]} with null for an open bound; see screener_status()["fields"].
        At most SCREEN_MAX_ROWS rows per call: `truncated`, `offset` and `limit` say which page came back.
        The first call starts building the universe in the background (`building`)."""
        status = self.screener.status()
        # After a failed build, screens (the page polls every few seconds) wait a while before trying again
        # rather than hitting SEC with a build each time (B-257); a rebuild still starts one at once.
        retry = not self.screener_failed or time.time() - self.screener_failed[0] > SCREENER_RETRY_S
        if not status["built"]:
            if retry:
                self._screener_job()
            return {"status": self.screener_status(), "matches": 0, "offset": offset, "limit": min(limit, SCREEN_MAX_ROWS),
                    "truncated": False,
                    "rows": []}
        if status["stale"] and retry:
            self._screener_job()
        elif self.screener.prices_due() and retry:
            self._screener_job(prices_only=True)
        try:
            result = screener_mod.screen(self.screener.load()["rows"], filters or {}, sort, descending,
                                         min(limit, SCREEN_MAX_ROWS), include_otc, offset=offset, symbols=symbols)
        except ValueError as e:
            raise ArgusError("INVALID_ARG", str(e), hint=f"Fields: {', '.join(screener_mod.FIELDS)}") from e
        return {"status": self.screener_status(), **result}

    def rebuild_screener(self) -> dict:
        self._screener_job()
        return self.screener_status()

    def market_context(self) -> dict:
        """Indices, VIX, rates, USD/JPY, oil, gold, bitcoin; fear & greed; a sector heatmap; breadth
        over the 500 largest US stocks plus proxies; the Treasury yield curve; FOMC meetings and major
        US economic releases. Sources fetch in parallel and fail independently (`errors`)."""
        def stocks():
            n = context_mod.BREADTH_UNIVERSE
            if context_mod.breadth_gap(unpriced := self.screener.largest_unpriced(n), n):
                raise RuntimeError(f"the screener has no price for about {unpriced} of the {n} largest companies "
                                   "(Yahoo's quotes failed), asked for again every few minutes")
            universe = self.screener.largest(n)
            if not universe:
                raise RuntimeError(self.screener_waiting_note())
            got = context_mod.stock_breadth(self.macro.quote_rows(universe, context_mod.BREADTH_FIELDS), len(universe))
            if got and got["count"] < len(universe) * context_mod.MIN_BREADTH_SHARE:
                raise RuntimeError(f"Yahoo gave prices for only {got['count']} of the {len(universe)} largest stocks")
            return got
        got = self._market_fetch({"curve": self.macro.treasury_curve, "fomc": self.macro.fomc_meetings,
                                  "events": lambda: self.macro.economic_calendar(21), "breadth": stocks})
        # The calendar comes back with a note when some of its days failed: shown, but not as a total loss (B-156).
        events, events_note = got["events"][0] or (None, None)
        now = datetime.now(NY)
        out = context_mod.build(got["closes"][0] or {}, got["curve"][0], got["fomc"][0], events,
                                now.date(), got["breadth"][0], got["quotes"][0], got["settles"][0], now)
        # The banner reads the short reason; the raw text stays in `error_details` for whoever digs (B-158).
        errors = {k: short_reason(e) for k, (_, e) in got.items() if e}
        details = {k: str(e) for k, (_, e) in got.items() if e and str(e) != errors[k]}
        if events_note and "events" not in errors:
            errors["events"] = events_note
        counts = got["breadth"][0]
        if counts and context_mod.breadth_gap(gap := counts["universe"] - counts["count"], counts["universe"]):
            errors["breadth"] = (f"Yahoo gave no price for {gap} of the {counts['universe']} largest stocks, so the counts "
                                 f"and the fear & greed parts that use them cover the other {counts['count']}")
        if out.get("calendar") is not None:  # shown on the calendar card itself, by the days it's about (B-135)
            out["calendar"]["warning"] = events_note
        return out | {"errors": errors, "error_details": details}

    def _market_fetch(self, more: dict) -> dict[str, tuple]:
        """The gauges' daily closes, quotes and futures settle bars, plus `more`, fetched in parallel, each
        failing on its own: {name: (value, error)}."""
        jobs = {"closes": lambda: self.macro.closes(context_mod.ALL_SYMBOLS, context_mod.HISTORY),
                "quotes": lambda: self.macro.quote_rows(context_mod.ALL_SYMBOLS, context_mod.QUOTE_FIELDS, 60),
                "settles": lambda: self.macro.intraday(list(context_mod.SETTLES), *context_mod.SETTLE_BARS), **more}
        def run(item):
            name, fn = item
            try:
                return name, fn(), None
            except Exception as e:  # noqa: BLE001
                return name, None, e
        with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
            return {n: (v, e) for n, v, e in pool.map(run, jobs.items())}

    def market_gauges(self) -> dict:
        """Markets' gauges alone (indices, VIX, the 10-year, USD/JPY, oil, gold, bitcoin) for the brief: the
        same figures as market_context's, from the same cached fetches. Futures show their last settle-to-
        settle move, with an overnight price apart (B-016)."""
        got = self._market_fetch({})
        now = datetime.now(NY)
        closes = got["closes"][0] or {}
        out = context_mod.build({s: c for s, c in closes.items() if s in context_mod.GAUGE_SYMBOLS}, None, None, None,
                                now.date(), None, got["quotes"][0], got["settles"][0], now)
        keep = ("symbol", "label", "last", "as_of", "as_of_time", "settle", "change", "extended")
        return {"fetched_at": out["fetched_at"],
                "gauges": [{k: g[k] for k in keep} | {"change_pct": g["returns"]["1D"]} for g in out["gauges"]],
                "errors": {k: short_reason(e) for k, (_, e) in got.items() if e}}

    def market_news(self, limit: int = 10) -> dict:
        """Market-wide headlines (politics, macro, index moves) newest first, one per headline, cached a few
        minutes (B-245): Finnhub's general feed filtered to what bears on markets, plus market wraps ("Stock
        Market Today") from company news already fetched (B-249). Finnhub off or failing leaves the general
        part empty with the reason in `errors`."""
        try:
            items, errors = self.events.market_news(), {}
        except Exception as e:  # noqa: BLE001 - a side feed: its failure never fails the page or the brief
            log.warning("market news: %s", e)
            items, errors = [], {"finnhub": short_reason(e)}
        items = self.events.with_market_wraps(items)
        return {"items": items[:max(0, min(limit, MARKET_NEWS_LIMIT))], "errors": errors}

    RESEARCH_TTL_S = 3600
    RESEARCH_RETRY_S = 120  # a bundle missing fundamentals, ratio history or statements is rebuilt soon after

    def research(self, symbol: str, live_quotes: dict[str, Quote] | None = None, refresh: bool = False) -> dict:
        """Analyst consensus and targets, estimate trend and revisions, insider trades, ownership,
        short interest, 5-year valuation bands, quality scores and recent headlines with tone.
        Each source is optional: a missing one leaves its section empty. Cached for an hour;
        `refresh` rebuilds it and asks Yahoo again for the analyst and company data."""
        sym = normalize_symbol(symbol)
        hit = self._research.get(sym)
        if hit and not refresh and time.monotonic() - hit[0] < (self.RESEARCH_RETRY_S if hit[1].get("partial") else self.RESEARCH_TTL_S):
            bundle = hit[1]
        else:
            bundle = self._build_research(sym, refresh)
            self._research[sym] = (time.monotonic(), bundle)
        q = (live_quotes or {}).get(sym) or self.market.get_quotes([sym])[0].get(sym)
        price = q.price if q else None
        a = bundle.get("analysts")
        if a and price and a.get("target_mean"):
            a = a | {"upside_pct": (a["target_mean"] / price - 1) * 100}
        valuation = bundle.get("valuation")
        if valuation and price:  # the band's current P/E is the stock page's: this price ÷ the EPS shown
            cached = self.market.cached_fundamentals([sym]).get(sym)
            if cached:
                pe = with_pe(cached["metrics"], cached["sources"], price)[0].get("pe_ttm")
                valuation = [research_mod.with_current(b, pe) if b["key"] == "peTTM" else b for b in valuation]
        return bundle | {"price": price, "analysts": a, "valuation": valuation}

    def _build_research(self, sym: str, refresh: bool = False) -> dict:
        yahoo, fh = self.market.profile_provider, self.market.directory
        today = datetime.now(NY).date()
        last_session = date.fromisoformat(market_status()["last_session"])
        # The bands' current values and the reported growth rates come from fundamentals: on a first
        # open they may not be cached yet, so fetch them here rather than read an empty cache. The same
        # Finnhub call carries the ratio history, so the series waits for it instead of asking again.
        cached = self.market.cached_fundamentals([sym]).get(sym)  # SQLite read on this thread
        cold = not cached or not cached["fresh"]

        def series():
            fetched = self.market.fetch_fundamentals(sym) if cold else None
            try:
                return fetched, (fh.ratio_series(sym) if fh else None), None
            except Exception as e:  # noqa: BLE001 - the fundamentals still count
                return fetched, None, str(e)
        jobs = {
            "info": (lambda: yahoo.get_info(sym, refresh=refresh)) if yahoo else None,
            "analyst": (lambda: yahoo.get_analyst(sym, refresh=refresh)) if yahoo else None,
            "statements": (lambda: yahoo.get_statements(sym)) if yahoo else None,
            "insiders": (lambda: fh.insider_transactions(sym, today - timedelta(days=400))) if fh else None,
            "series": series,
            # The last completed session's headlines stay in even when a weekend's crowd them out.
            "news": lambda: self.events.news(sym, days=7, limit=25, session=last_session),
            "quarterly": lambda: self.market.get_financials(sym, "quarterly", 12, filing_status=False)["periods"],
            "annual": lambda: self.market.get_financials(sym, "annual", 6, filing_status=False)["periods"],
        }
        def run(item):
            name, fn = item
            if fn is None:
                return name, None, "not configured"
            try:
                return name, fn(), None
            except Exception as e:  # noqa: BLE001 - every section is optional
                return name, None, str(e)
        with ThreadPoolExecutor(max_workers=len(jobs)) as pool:  # network only
            got = {name: (val, err) for name, val, err in pool.map(run, jobs.items())}
        fetched, ratio_series, series_err = got["series"][0] or (None, None, None)
        got["series"] = (ratio_series, got["series"][1] or series_err or (None if fh else "not configured"))
        # The fundamentals ask for the same estimates at the same time, and theirs may be the request that failed.
        self.market.hold_estimate(sym, (got["analyst"][0] or {}).get("eps_trend"))
        if fetched is not None:
            cached = self.market.save_fundamentals(sym, fetched)  # SQLite write on this thread
            # A provider failed: what it supplies may be missing. (No analysts' estimate behind the
            # forward EPS is the analyst section's business, not a fundamentals failure.)
            failed = {k: v for k, v in fetched[1].items() if k != "estimates"}
            if failed or not fetched[0]:
                got["fundamentals"] = (None, "; ".join(f"{k}: {v}" for k, v in failed.items()) or "no data")
        errors = {k: e for k, (_, e) in got.items() if e}
        stats, err = self._history_part(f"price stats {sym}", lambda: self.price_stats([sym]).get(sym, {}), {})
        if err:
            errors["price_history"] = err
        info = got["info"][0] or {}
        fund = info.get("quoteType") in FUND_TYPES
        # Yahoo can answer with nothing at all (B-244): that's a failure, not a stock without coverage.
        # An empty `info` is flagged for any symbol; empty or partly empty analyst data (B-276) only when the
        # stock has coverage (or `info` is missing too), since funds and uncovered small caps have none.
        if yahoo and not got["info"][1] and not info:
            errors["info"] = "Yahoo returned no company data"
        if yahoo and not got["analyst"][1]:
            answer = got["analyst"][0] or {}
            gaps = analyst_gaps(answer, info)
            if not any(v is not None for v in answer.values()) and (gaps or not info):
                errors["analyst"] = "Yahoo returned no analyst data"
            elif gaps:
                errors["analyst"] = f"Yahoo returned no {' or '.join(gaps)}"
        m = cached["metrics"] if cached else {}
        have_fundamentals = bool(m)
        m = m | stats

        analyst = got["analyst"][0] or {}
        trend = analyst.get("recommendations") or []
        analysts = None if fund else research_mod.analyst_consensus(info, trend) | {
            "target_mean": info.get("targetMeanPrice"), "target_median": info.get("targetMedianPrice"),
            "target_high": info.get("targetHighPrice"), "target_low": info.get("targetLowPrice"), "trend": trend,
        }
        estimates = None if fund else {"trend": analyst.get("eps_trend") or None, "revisions": research_mod.check_revisions(analyst.get("eps_revisions"))}
        short_date = info.get("dateShortInterest")
        short = {
            "shares_short": info.get("sharesShort"), "prior_month": info.get("sharesShortPriorMonth"),
            "pct_float": (info["shortPercentOfFloat"] * 100) if info.get("shortPercentOfFloat") is not None else None,
            "days_to_cover": info.get("shortRatio"),
            "as_of": datetime.fromtimestamp(short_date, UTC).date().isoformat() if isinstance(short_date, (int, float)) else None,
        }
        if short["shares_short"] and short["prior_month"]:
            short["change_pct"] = (short["shares_short"] / short["prior_month"] - 1) * 100
        ownership = {
            "institutions_pct": info["heldPercentInstitutions"] * 100 if info.get("heldPercentInstitutions") is not None else None,
            "insiders_pct": info["heldPercentInsiders"] * 100 if info.get("heldPercentInsiders") is not None else None,
            "top": analyst.get("institutions") or [],
        }
        statements = got["statements"][0] or {}
        quality = None if fund or not statements.get("years") else {
            "piotroski": research_mod.piotroski(statements),
            "altman": research_mod.altman_z(statements, m.get("market_cap") or info.get("marketCap"), info.get("sector")),
        }
        current = {"peTTM": m.get("pe_ttm"), "psTTM": m.get("ps_ttm"), "pb": m.get("pb"), "evEbitdaTTM": m.get("ev_ebitda")}
        valuation = None if fund else research_mod.valuation_bands(got["series"][0] or {}, current, today=today)
        about = self._news_about(sym, [info.get("longName"), info.get("shortName")]) if got["news"][0] else None
        news = [n | {"tone": research_mod.tone(f"{n.get('headline') or ''}. {n.get('summary') or ''}",
                                                 headline=n.get("headline") or ""),
                     "about": about(n.get("headline")) or about(n.get("summary"))}
                for n in (got["news"][0] or [])]
        # Only items naming the company count toward its tone; the rest stay listed, marked as not about it.
        relevant = [n for n in news if n["about"]]
        counts = {k: sum(1 for n in relevant if n["tone"]["label"] == k) for k in ("positive", "neutral", "negative")}
        counts |= {"considered": len(relevant), "total": len(news)}
        return {
            "symbol": sym, "as_of": datetime.now(UTC).isoformat(), "fund": fund,
            "analysts": analysts, "estimates": estimates,
            "insiders": None if fund else research_mod.insider_summary(got["insiders"][0] or [], today=today),
            "ownership": ownership, "short_interest": short, "valuation": valuation, "quality": quality,
            "news": [{k: v for k, v in n.items() if k != "summary"} for n in news], "news_tone": counts,
            "growth": None if fund else research_mod.growth_profile(got["quarterly"][0] or [], got["annual"][0] or [], m, analyst),
            "errors": errors,
            # Inputs missing for a reason that may pass (a rate limit, a provider hiccup): cached only briefly.
            "partial": _transient(errors.get("price_history")) or _transient(errors.get("info")) or not fund and (
                not have_fundamentals
                or any(_transient(errors.get(k)) for k in ("fundamentals", "series", "quarterly", "analyst"))),
        }

    # -- DCF calculator ----------------------------------------------------------
    def valuation(self, symbol: str, live_quotes: dict[str, Quote] | None = None) -> dict:
        """What the DCF calculator fills its inputs from (services/valuation.py), today's price, and the
        model you saved for the symbol, if any. The company data is cached for an hour."""
        sym = normalize_symbol(symbol)
        q = (live_quotes or {}).get(sym) or self.market.get_quotes([sym])[0].get(sym)
        price = q.price if q else None
        hit = self._valuation.get(sym)
        if hit and time.monotonic() - hit[0] < hit[2]:
            data = hit[1]
        else:
            data, ttl = self._build_valuation(sym)
            self._valuation[sym] = (time.monotonic(), data, ttl)
        with session_scope(self.engine) as s:
            row = s.get(ValuationModel, (access.owner(s), sym))
            saved = {"inputs": row.inputs, "updated_at": row.updated_at.isoformat()} if row else None
        if price and data["market_cap"] and data["price"]:  # the cap moves with the live price
            data = data | {"market_cap": data["market_cap"] * price / data["price"]}
        return data | {"price": price or data["price"], "saved": saved}

    def _build_valuation(self, sym: str) -> tuple[dict, float]:
        """The calculator's data and how long to keep it: briefly when Yahoo's company data failed."""
        yahoo, fh = self.market.profile_provider, self.market.directory
        metrics = self.symbol_fundamentals([sym], wait=True)["metrics"].get(sym, {})
        q = self.market.get_quotes([sym])[0].get(sym)
        jobs = {
            "quarterly": lambda: self.market.get_financials(sym, "quarterly", 48, filing_status=False),
            "annual": lambda: self.market.get_financials(sym, "annual", 11, filing_status=False),
            "series": (lambda: fh.ratio_series(sym)) if fh else None,
            "analyst": (lambda: yahoo.get_analyst(sym)) if yahoo else None,
            "statements": (lambda: yahoo.get_statements(sym)) if yahoo else None,
            "info": (lambda: yahoo.get_info(sym)) if yahoo else None,
        }
        def run(item):
            name, fn = item
            try:
                return name, fn() if fn else None, None
            except Exception as e:  # noqa: BLE001 - only the filings are required
                return name, None, e
        with ThreadPoolExecutor(max_workers=len(jobs)) as pool:  # network only
            got = {name: (val, err) for name, val, err in pool.map(run, jobs.items())}
        if got["annual"][0] is None and got["quarterly"][0] is None:
            err = got["annual"][1] or got["quarterly"][1]
            if isinstance(err, ArgusError) and err.code == "NOT_CONFIGURED":
                raise err
            raise ArgusError("NOT_FOUND", f"No reported financials for {sym}, so there is nothing to project.",
                             hint="The DCF calculator needs SEC filings; ETFs and funds have none.")
        data = valuation_mod.build(sym, q.price if q else None, metrics, got["quarterly"][0] or {}, got["annual"][0] or {},
                                   got["series"][0] or {}, got["analyst"][0] or {}, got["statements"][0] or {},
                                   got["info"][0] or {}, datetime.now(NY).date())
        return data, self.RESEARCH_RETRY_S if yahoo and not got["info"][0] else self.RESEARCH_TTL_S

    def save_valuation(self, symbol: str, inputs: dict | None, actor: str = "cli") -> dict | None:
        """Save your DCF inputs for a symbol, or forget them (None)."""
        sym = normalize_symbol(symbol)
        clean = valuation_mod.clean_inputs(inputs) if inputs is not None else None
        with session_scope(self.engine) as s:
            me = access.owner(s)
            before = s.get(ValuationModel, (me, sym))
            before_inputs = dict(before.inputs) if before else None
            if clean is None:
                if before is not None:
                    s.delete(before)
            else:
                s.merge(ValuationModel(account_id=me, symbol=sym, inputs=clean, updated_at=datetime.now(UTC)))
            s.add(AuditLog(actor=actor, action="save_valuation" if clean else "delete_valuation", entity="valuation",
                           entity_id=sym, before=before_inputs, after=clean))
        if clean is None:
            return None
        with session_scope(self.engine) as s:
            row = s.get(ValuationModel, (me, sym))
            return {"inputs": row.inputs, "updated_at": row.updated_at.isoformat()}

    def valuation_models(self) -> list[dict]:
        """Your saved DCF models, most recently saved first."""
        with session_scope(self.engine) as s:
            rows = s.scalars(select(ValuationModel).where(access.owned(s, ValuationModel.account_id))
                             .order_by(ValuationModel.updated_at.desc())).all()
            return [{"symbol": r.symbol, "metric": r.inputs.get("metric"), "updated_at": r.updated_at.isoformat()} for r in rows]

    RISK_HISTORY_START = date(2007, 9, 1)  # covers the 2008 stress window

    def risk(self, ref: str, live_quotes: dict[str, Quote] | None = None) -> dict:
        """Beta, volatility, VaR/CVaR, drawdown, risk share per position, correlations, stress
        scenarios and factor exposures for the portfolio as it stands today (see services/risk.py)."""
        summ = self.portfolio(ref, True, False, live_quotes)
        values = {r["symbol"]: r.get("market_value") or 0.0 for r in summ["positions"]}
        bench = summ["portfolio"]["benchmark"] or "SPY"
        closes = self.market.daily_closes_many(sorted(set(values) | {bench}), self.RISK_HISTORY_START)
        # The same quote-filled last session as performance while Yahoo's bar is late (B-142).
        end = date.fromisoformat(market_status()["last_session"])
        from_quotes = self._fill_last_session(closes, end, live_quotes)
        try:
            factors = self.factors.daily()
        except ProviderError as e:
            log.warning("factor data: %s", e)
            factors = None
        # Risk's last session is the dashboard's Day P&L when every quote is of that session (B-152).
        tot = summ["totals"]
        book_day = None
        if tot["day_pnl"] is not None and all(session_date(datetime.fromisoformat(r["quote_as_of"])) == end
                                              for r in summ["positions"] if r.get("quote_as_of")):
            book_day = (end, tot["day_pnl"], tot["day_pnl_pct"])
        return {"portfolio": summ["portfolio"]["name"], "fully_priced": tot["fully_priced"],
                "closes_from_quotes": {"date": end.isoformat(), "symbols": from_quotes} if from_quotes else None,
                **risk_mod.analyze(values, closes, bench, factors, book_day)}

    def exposure(self, ref: str, live_quotes: dict[str, Quote] | None = None) -> dict:
        summ = self.portfolio(ref, True, False, live_quotes)
        rows = summ["positions"]
        profiles = self.fund_profiles([r["symbol"] for r in rows])
        # Single-stock look-through counts every holding of a fund's latest N-PORT that has a ticker, not
        # just the top 10 Yahoo publishes (B-241); `lookthrough` says what each fund's amounts rest on.
        lookthrough = []
        for r in rows:
            sym = r["symbol"]
            if not analysis.is_fund(r, profiles):
                continue
            prof = profiles.get(sym, {})
            full = self._nport_lookthrough(sym)
            if full:
                profiles[sym] = {**prof, "top_holdings": full.pop("top_holdings")}
                lookthrough.append({"symbol": sym, "source": "sec", **full})
            else:
                lookthrough.append({"symbol": sym, "source": "top_holdings" if prof.get("top_holdings") else None,
                                    "as_of": None, "holdings": len(prof.get("top_holdings", [])), "unmatched_pct": None})
        return {"portfolio": summ["portfolio"]["name"], **analysis.exposure(rows, profiles), "lookthrough": lookthrough}

    def _nport_lookthrough(self, sym: str) -> dict | None:
        """Every stock holding with a ticker from a fund's latest N-PORT as look-through top holdings, with
        the filing date and the weight (percent) of stock holdings no ticker was found for; None without one."""
        if self.market.sec is None:
            return None
        try:
            nport = self.market.sec.fund_holdings(sym)
        except ProviderError as e:
            log.warning("N-PORT look-through %s: %s", sym, e)
            return None
        if not nport or not nport["holdings"]:
            return None
        stocks = [r for r in self._nport_rows(nport, []) if r["kind"] == "stock"]
        named = [r for r in stocks if r["symbol"]]
        if not named:
            return None
        return {"top_holdings": [{"symbol": r["symbol"], "name": r["name"], "weight": r["weight_pct"] / 100} for r in named],
                "as_of": nport["as_of"], "holdings": len(named),
                "unmatched_pct": round(sum(r["weight_pct"] for r in stocks if not r["symbol"]) + 0.0, 2)}

    def targets(self, ref: str, level: str) -> dict[str, float]:
        p = self.portfolios.get_portfolio(ref)
        with session_scope(self.engine) as s:
            return {t.key: t.weight_pct for t in s.scalars(select(Target).where(Target.portfolio_id == p.id,
                                                                                 Target.level == level))}

    def set_targets(self, ref: str, level: str, weights: dict[str, float], dry_run: bool = True,
                    actor: str = "cli") -> dict:
        """Replace all targets at `level` (symbol | sector). Weights are percents."""
        if level not in ("symbol", "sector"):
            raise ArgusError("INVALID_ARG", "level must be 'symbol' or 'sector'.")
        if any(w < 0 or w > 100 for w in weights.values()):
            raise ArgusError("INVALID_ARG", "Each target must be between 0 and 100 (percent).")
        clean = {(normalize_symbol(k) if level == "symbol" else k.strip()): float(w) for k, w in weights.items()}
        p = self.portfolios.get_portfolio(ref, write=True)
        preview = self.drift(ref, level, targets=clean)
        preview["dry_run"] = dry_run
        if not dry_run:
            with session_scope(self.engine) as s:
                for t in s.scalars(select(Target).where(Target.portfolio_id == p.id, Target.level == level)):
                    s.delete(t)
                for k, w in clean.items():
                    s.add(Target(portfolio_id=p.id, level=level, key=k, weight_pct=w))
                s.add(AuditLog(actor=actor, action="set_targets", entity="portfolio", entity_id=str(p.id),
                               after={"level": level, "weights": clean}))
        return preview

    def drift(self, ref: str, level: str = "symbol", tolerance_pp: float = 2.0,
              live_quotes: dict[str, Quote] | None = None, targets: dict[str, float] | None = None) -> dict:
        summ = self.portfolio(ref, True, False, live_quotes)
        tg = targets if targets is not None else self.targets(ref, level)
        out = {"portfolio": summ["portfolio"]["name"], **analysis.drift(summ["positions"], tg, level, tolerance_pp)}
        # An unrecorded split misstates that position's value and so every weight (B-140).
        out["warnings"] = [*out.get("warnings", []), *(w["message"] for w in summ.get("split_warnings", []))]
        return out

    def simulate_trades(self, ref: str, trades: list[dict], live_quotes: dict[str, Quote] | None = None) -> dict:
        """What-if: apply hypothetical BUY/SELL trades (`side`, or `type`; qty, or dollar `amount`) at
        `price` or the current quote; nothing is saved. Returns before/after weights, exposure and realized P&L."""
        p = self.portfolios.get_portfolio(ref)
        sides = [_trade_side(i, t) for i, t in enumerate(trades)]
        before = self.portfolio(ref, True, False, live_quotes)
        now = datetime.now(UTC)
        syms = sorted({normalize_symbol(t["symbol"]) for t in trades})
        quotes = dict(live_quotes or {})
        missing = [s for s in syms if s not in quotes]
        if missing:
            quotes |= self.market.get_quotes(missing)[0]
        items: list[TxnInput] = []
        cash = 0.0
        for i, t in enumerate(trades):
            sym = normalize_symbol(t["symbol"])
            side = sides[i]
            price = t.get("price") or (quotes[sym].price if sym in quotes else None)
            if not price:
                raise ArgusError("NO_PRICE", f"No price for {sym}; pass price explicitly.")
            qty = t.get("qty") or (t["amount"] / price if t.get("amount") else None)
            if not qty or qty <= 0:
                raise ArgusError("INVALID_ARG", f"Trade {i + 1}: give qty or amount > 0.")
            items.append(TxnInput(side, sym, now, qty, price, float(t.get("fee") or 0.0), id=10**9 + i))
            cash += (-1 if side == "BUY" else 1) * qty * price
        state = build_positions([*self.portfolios.active_transactions(p.id), *items])  # validates oversells
        sim_quotes = dict(quotes)
        for s in syms:
            if s not in sim_quotes:
                last = next(x for x in reversed(items) if x.symbol == s)
                sim_quotes[s] = Quote(s, last.price, None, None, None, None, now, "simulated")
        after_rows = []
        by_symbol = {r["symbol"]: r for r in before["positions"]}
        for sym, pos in state.items():
            if not pos.is_open:
                continue
            base = dict(by_symbol.get(sym, {"symbol": sym, "sector": None, "type": None, "name": None}))
            q = sim_quotes.get(sym)
            px = q.price if q else base.get("price") or pos.avg_cost
            base |= {"qty": pos.qty, "avg_cost": pos.avg_cost, "cost_basis": pos.cost_basis, "price": px,
                     "market_value": pos.qty * px}
            after_rows.append(base)
        total_after = sum(r["market_value"] for r in after_rows)
        for r in after_rows:
            r["weight_pct"] = r["market_value"] / total_after * 100 if total_after else None
        realized_after = sum(ps.realized_pnl for ps in state.values())
        changed = {normalize_symbol(t["symbol"]) for t in trades}
        profiles = self.fund_profiles([r["symbol"] for r in after_rows])
        return {
            "portfolio": p.name,
            "trades": [{"symbol": x.symbol, "side": x.type, "qty": x.qty, "price": x.price} for x in items],
            "net_cash": cash,  # + frees cash (sells), - needs cash (buys)
            "realized_pnl_from_trades": realized_after - before["totals"]["realized_pnl"],
            "value_before": before["totals"]["market_value"],
            "value_after": total_after,
            "positions_changed": [
                {"symbol": s, "weight_before": (by_symbol.get(s) or {}).get("weight_pct"),
                 "weight_after": next((r["weight_pct"] for r in after_rows if r["symbol"] == s), 0.0),
                 "qty_after": next((r["qty"] for r in after_rows if r["symbol"] == s), 0.0)} for s in sorted(changed)],
            "concentration_before": analysis.concentration([analysis.value(r) for r in before["positions"]]),
            "concentration_after": analysis.concentration([r["market_value"] for r in after_rows]),
            "sector_lookthrough_after": analysis.exposure(after_rows, profiles).get("by_sector_lookthrough", []),
            "saved": False,
        }

    def _fill_last_session(self, closes: dict[str, dict[date, float]], session: date,
                           live_quotes: dict[str, Quote] | None = None) -> list[str]:
        """Add `session`'s close from a quote to every symbol whose stored closes end before it
        (market.session_close_from_quote), in memory only. Prefers live quotes, as the portfolio
        summary does. Returns the symbols filled."""
        behind = [sym for sym, c in closes.items() if c and max(c) < session]
        if not behind:
            return []
        quotes = {sym: live_quotes[sym] for sym in behind if live_quotes and sym in live_quotes}
        missing = [sym for sym in behind if sym not in quotes]
        if missing:
            try:
                quotes |= self.market.get_quotes(missing)[0]
            except Exception as e:  # noqa: BLE001 - without quotes the prior close carries forward, as before
                log.warning("quotes for %s's closes: %s", session, e)
        filled = []
        for sym in behind:
            close = session_close_from_quote(max(closes[sym]), quotes.get(sym), session)
            if close is not None:
                closes[sym][session] = close
                filled.append(sym)
        return sorted(filled)

    PERF_RANGES = ("1mo", "3mo", "ytd", "1y", "all")

    def _bench_first_mid(self, benchmark: str, txns: list, sessions: list[date],
                         live_quotes: dict[str, Quote] | None) -> float | None:
        """The benchmark's mid on the portfolio's first session (B-053): from its stored daily bar, or
        from the quote while that session's bar isn't published yet."""
        opening = [t.ts for t in txns if t.type in ("BUY", "OPENING")]
        first = performance_mod.txn_session(min(opening), sessions) if opening else None
        if first is None:
            return None
        rng = self.market.session_range(benchmark, first)
        if rng is None:
            q = (live_quotes or {}).get(benchmark) or self.market.cached_quotes([benchmark], 86400).get(benchmark)
            rng = (q.high, q.low) if q and session_date(q.as_of) == first else None
        return performance_mod.session_mid(*rng) if rng else None


    def performance(self, ref: str, range_: str = "all", live_quotes: dict[str, Quote] | None = None) -> dict:
        """Daily value and TWR vs the portfolio's benchmark; `range_` slices and rebases the series."""
        if range_ not in self.PERF_RANGES:
            raise ArgusError("INVALID_ARG", f"Unknown range '{range_}'.", hint=f"Use one of {', '.join(self.PERF_RANGES)}.")
        p = self.portfolios.view(ref)
        txns = self.portfolios.active_transactions(p.id if p.id is not None else ALL)
        if not txns:
            return {"portfolio": p.name, "range": range_, "benchmark": p.benchmark, "summary": {}, "dividends_accrued": [], "series": []}
        start = min(t.ts for t in txns).astimezone(NY).date()
        status = market_status()
        end = date.fromisoformat(status["last_session"])
        sessions = sessions_between(start, end)
        symbols = sorted({t.symbol for t in txns} | {p.benchmark})
        closes = self.market.daily_closes_many(symbols, start)  # one query; downloads only what's missing
        # Until Yahoo publishes the last session's bar, value that session at the quotes' close (as Day
        # P&L does), benchmark included: carrying the prior close forward would show a flat day.
        from_quotes = self._fill_last_session(closes, end, live_quotes)

        # While a session is open, add today as a provisional point priced from live quotes.
        today = datetime.now(NY).date()
        if status["session"] != "closed" and status["is_trading_day"] and live_quotes and today not in sessions:
            sessions.append(today)
            for sym, q in live_quotes.items():
                if sym in closes:
                    closes[sym][today] = q.price

        bench = closes.pop(p.benchmark, {}) if p.benchmark not in {t.symbol for t in txns} else closes.get(p.benchmark, {})
        try:
            accrued = self.accrued_dividends(ref, txns)
        except Exception as e:
            log.warning("accrued dividends: %s", e)
            accrued = []
        # Accrued dividends are income on their ex-date (the day the price-only close drops by them).
        income = [TxnInput("DIVIDEND", x["symbol"], datetime.combine(date.fromisoformat(x["ex_date"]),
                                                                    datetime.min.time(), NY), amount=x["amount"])
                  for x in accrued]
        bench_mid = self._bench_first_mid(p.benchmark, txns, sessions, live_quotes)
        points = performance_mod.compute_series([*txns, *income], sessions, closes, bench, p.benchmark, bench_mid)
        cutoff = {"1mo": today - timedelta(days=31), "3mo": today - timedelta(days=92),
                  "ytd": date(today.year, 1, 1) - timedelta(days=1), "1y": today - timedelta(days=366)}.get(range_)
        base = 0
        if cutoff:
            # Base the slice on the last close at or before the cutoff.
            base = max((i for i, pt in enumerate(points) if pt.d <= cutoff), default=0)
            points = points[base:]
        # A slice from the first flow starts before that day's buys (value 0, index 1.0).
        inception = base == 0
        base_idx = 1.0 if inception else points[0].index if points else 1.0
        # From inception the benchmark, like the portfolio, starts before the first day (at the fills).
        base_bench = 1.0 if inception else points[0].bench_index if points else None
        # Accruals inside the slice (a rebased slice counts flows after its first close).
        first = points[0].d if points else None
        last = points[-1].d.isoformat() if points else ""
        in_slice = [x for x in accrued if first and x["ex_date"] <= last and (
            x["ex_date"] >= first.isoformat() if inception else x["ex_date"] > first.isoformat())]
        summary = performance_mod.summarize(points, inception=inception)
        if summary:
            summary["dividends_accrued"] = sum(x["amount"] for x in in_slice)
        return {
            "portfolio": p.name,
            "range": range_,
            "benchmark": p.benchmark,
            "provisional_today": bool(points) and points[-1].d == today and status["session"] != "closed",
            # The last session's closes taken from quotes, not daily bars (B-134).
            "closes_from_quotes": {"date": end.isoformat(), "symbols": from_quotes} if from_quotes else None,
            "summary": summary,
            "dividends_accrued": in_slice,
            "series": [{
                "d": pt.d.isoformat(), "value": pt.value, "flow_in": pt.flow_in, "flow_out": pt.flow_out,
                "twr_pct": (pt.index / base_idx - 1) * 100,
                "bench_pct": (pt.bench_index / base_bench - 1) * 100 if pt.bench_index and base_bench else None,
            } for pt in points],
        }

    # -- import ---------------------------------------------------------------
    def import_investing(self, path: Path, portfolio: str | None = None, opening_through: date | None = None,
                         dry_run: bool = True, validate_symbols: bool = True, text: str | None = None) -> dict:
        """Import an Investing.com export from `path`, or from `text` (an upload; `path` then only names it)."""
        parsed = investing.parse_investing_text(text, path.name) if text is not None else investing.parse_investing_csv(path)
        name = portfolio or parsed.portfolio_name
        if not name:
            raise ArgusError("INVALID_ARG", "Can't infer the portfolio name from the file name.",
                             hint="Pass --portfolio NAME.")
        checks = investing.reconcile(parsed)
        planned = investing.plan_transactions(parsed, opening_through)

        invalid: dict[str, str] = {}
        if validate_symbols:
            _, invalid = self.market.get_quotes(sorted({t.symbol for t in planned}))
            checks.append({"check": "symbols_resolve", "ok": not invalid,
                           "detail": "all symbols have live quotes" if not invalid
                           else f"unresolved: {', '.join(sorted(invalid))}"})

        kinds = {"OPENING": 0, "BUY": 0}
        for t in planned:
            kinds[t.type] += 1
        report = {
            "file": str(path),
            "portfolio": name,
            "dry_run": dry_run,
            "lots": len(planned),
            "symbols": len({t.symbol for t in planned}),
            "by_type": kinds,
            "opening_through": opening_through.isoformat() if opening_through else None,
            "checks": checks,
            "lot_preview": [{"symbol": t.symbol, "type": t.type, "date": t.ts.date().isoformat(), "qty": t.qty,
                             "price": t.price} for t in planned],
        }
        if opening_through is None:
            report["warning"] = ("No --opening-through date: every lot is imported as a BUY on its date. "
                                 "Holdings you already owned should be OPENING lots.")
        if not all(c["ok"] for c in checks):
            report["status"] = "blocked"
            if not dry_run:
                raise ArgusError("CHECKS_FAILED", "Import blocked by failed checks.",
                                 hint="; ".join(c["detail"] for c in checks if not c["ok"]))
            return report

        existing = {p["name"] for p in self.portfolios.list_portfolios() if not p.get("shared")}
        if name not in existing:
            report["creates_portfolio"] = True
            if dry_run:
                after = build_positions(planned)
                report["positions_after"] = [position_to_dict(p, s) for s, p in sorted(after.items())]
                report["status"] = "ok"
                return report
            self.portfolios.create_portfolio(name, actor="import")

        result = self.portfolios.add_transactions(name, planned, source="import", dry_run=dry_run)
        report["inserted"] = len(result["inserted_ids"])
        report["skipped_existing"] = len(result["skipped_existing"])
        report["positions_after"] = [x["after"] for x in result["positions"]]
        report["status"] = "ok"
        if not dry_run:
            self._upsert_instrument_names(parsed)
            self.market.refresh_instruments(sorted({t.symbol for t in planned}))
        return report

    def _upsert_instrument_names(self, parsed: investing.ParsedExport) -> None:
        with session_scope(self.engine) as s:
            for lot in parsed.lots:
                inst = s.get(Instrument, lot.symbol) or Instrument(symbol=lot.symbol)
                inst.name = inst.name or lot.name
                inst.exchange = inst.exchange or lot.exchange
                s.merge(inst)
