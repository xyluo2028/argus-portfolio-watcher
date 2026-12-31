"""yfinance adapter: price history, fallback quotes, and metrics Finnhub's free tier lacks.

yfinance scrapes Yahoo's unofficial API; every call is wrapped so a breakage
surfaces as ProviderError and callers fall back or serve cache.
"""

from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

from argus.providers.base import Bar, ProviderError, Quote
from argus.symbols import to_yahoo

logging.getLogger("yfinance").setLevel(logging.CRITICAL)
log = logging.getLogger("argus.yahoo")


_IMPORT_LOCK = threading.Lock()


def _yf():
    """yfinance, imported lazily (slow, and not needed for most commands) and under a lock: two threads
    importing it at once can see it half-initialized ("cannot import name 'YfData'")."""
    with _IMPORT_LOCK:
        import yfinance
        import yfinance.data  # noqa: F401

    return yfinance


def _num(v) -> float | None:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f == f else None


def _px(v) -> float | None:
    """Yahoo prices arrive as float32 noise (225.07000732...); 4 decimals covers sub-dollar stocks."""
    f = _num(v)
    return None if f is None else round(f, 4)


def _pct(v) -> float | None:
    f = _num(v)
    return None if f is None else f * 100


# funds_data keys -> the sector names Yahoo uses for individual stocks.
YAHOO_FUND_SECTORS = {
    "realestate": "Real Estate", "consumer_cyclical": "Consumer Cyclical", "basic_materials": "Basic Materials",
    "consumer_defensive": "Consumer Defensive", "technology": "Technology",
    "communication_services": "Communication Services", "financial_services": "Financial Services",
    "healthcare": "Healthcare", "industrials": "Industrials", "energy": "Energy", "utilities": "Utilities",
}


QUOTE_URL = "https://query1.finance.yahoo.com/v7/finance/quote"
QUOTE_BATCH = 100  # symbols per request on Yahoo's quote endpoint
# Pauses before failed quote batches are asked for again: once where a page waits, longer in the screener's
# background build. When Yahoo rate-limits the auth crumb, every request gets a 401 for up to a minute (B-298).
PAGE_RETRY_PAUSES_S = (2.0,)
BUILD_RETRY_PAUSES_S = (2.0, 10.0, 30.0)
MAX_BATCH_RETRY_FAILURES = 3  # in a row, and Yahoo is down or refusing us: stop asking
INFO_TTL_S = 6 * 3600
FUND_TYPES = ("ETF", "MUTUALFUND")


def _answered(info: dict) -> bool:
    """Whether Yahoo's company data is in `info`. yfinance merges two requests into it and swallows an HTTP
    error of either (e.g. a 401 when first calls race for the auth crumb, B-296). With both failed it still
    returns `{"trailingPegRatio": None}`; with only the company summary failed, the quote's fields, so names
    and prices but no analysts, targets or holders. Every summary carries `maxAge`; quotes never do."""
    return bool(info.get("quoteType")) and "maxAge" in info


def analyst_gaps(analyst: dict, info: dict) -> list[str]:
    """What `get_analyst` lacks although Yahoo's `info` or the answer itself shows analysts cover the
    company: requests that failed, not missing coverage (B-276). Funds and uncovered companies have none.
    A single analyst's price target often comes without monthly ratings (OXLC), so those need two.
    With no `info` at all coverage is unknown, so failed estimates count as a gap (B-296)."""
    if info.get("quoteType") in FUND_TYPES:
        return []
    count, ratings = info.get("numberOfAnalystOpinions") or 0, analyst.get("recommendations")
    gaps = []
    if analyst.get("eps_trend") is None and (count or ratings or not info):
        gaps.append("EPS estimates")
    if not ratings and count >= 2:
        gaps.append("monthly ratings")
    return gaps


class YahooProvider:
    name = "yahoo"
    # MarketService puts this provider first for large lookups: one request covers 100 symbols.
    batch_quotes = True

    def __init__(self):
        # `info` feeds fundamentals, company profiles and sector lookups; one fetch serves all three.
        self._info: dict[str, tuple[float, dict]] = {}
        self._info_lock = threading.Lock()
        # Until one analyst fetch has come back with data, they run one at a time: parallel first calls
        # race for Yahoo's crumb and all get 401s (a fundamentals refresh of a watchlist, B-258).
        self._analyst_warm = threading.Event()
        self._analyst_first = threading.Lock()

    @staticmethod
    def _quote_rows(symbols: list[str], fields: str) -> list[dict]:
        """Yahoo's batch quote endpoint (the one its own site uses), 100 symbols per request."""
        YfData = _yf().data.YfData

        rows: list[dict] = []
        for i in range(0, len(symbols), QUOTE_BATCH):
            params = {"symbols": ",".join(symbols[i:i + QUOTE_BATCH]), "fields": fields}
            for attempt in (1, 2):  # once more: the first requests of a process can race for the auth crumb
                try:
                    r = YfData().get(QUOTE_URL, params=params)
                    if r.status_code >= 400:  # its JSON says no more than KeyError('quoteResponse') would
                        raise RuntimeError(f"HTTP {r.status_code} from Yahoo")
                    rows += r.json()["quoteResponse"]["result"]
                    break
                except Exception as e:  # noqa: BLE001 - network, auth crumb, or a changed payload
                    if attempt == 2:
                        raise ProviderError(f"yahoo quote batch: {e}") from e
                    time.sleep(0.5)
        return rows

    @classmethod
    def quote_batches(cls, symbols: list[str], fields: str, workers: int = 1,
                      pauses: tuple[float, ...] = PAGE_RETRY_PAUSES_S) -> tuple[list[dict], dict[str, ProviderError]]:
        """The quote rows of the batches that answered, and {symbol: error} for those that didn't (a symbol
        Yahoo doesn't know is in neither). The first batch goes alone: parallel first requests race for the
        auth crumb, and each 401 makes yfinance drop the crumb the others are using (B-309: the 400 largest
        companies lost). Failed batches are asked for again, one at a time, once the others are done, after each
        of `pauses`."""
        chunks = [symbols[i:i + QUOTE_BATCH] for i in range(0, len(symbols), QUOTE_BATCH)]
        got: dict[int, list[dict]] = {}
        errors: dict[int, ProviderError] = {}

        def one(i: int) -> bool:
            try:
                got[i] = cls._quote_rows(chunks[i], fields)
            except ProviderError as e:
                errors[i] = e
                return False
            errors.pop(i, None)
            return True

        if chunks:
            one(0)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(one, range(1, len(chunks))))
        for pause in pauses:
            if not errors:
                break
            log.warning("%s of %s quote batches failed, asking again: %s", len(errors), len(chunks), errors[min(errors)])
            time.sleep(pause)
            in_a_row = 0
            for i in sorted(errors):
                in_a_row = 0 if one(i) else in_a_row + 1
                if in_a_row == MAX_BATCH_RETRY_FAILURES:
                    break
        if errors:
            log.warning("%s of %s quote batches still failed: %s", len(errors), len(chunks), errors[min(errors)])
        return [r for i in sorted(got) for r in got[i]], {s: e for i, e in errors.items() for s in chunks[i]}

    def get_quotes(self, symbols: list[str], native: bool = False) -> dict[str, Quote]:
        """`native` takes Yahoo's own symbols as given (e.g. foreign listings like 2330.TW).
        One batch request per 100 symbols; falls back to per-symbol lookups if the batch fails."""
        names = {(s if native else to_yahoo(s)): s for s in symbols}
        try:
            rows = self._quote_rows(list(names), "regularMarketPrice,regularMarketPreviousClose,regularMarketOpen,"
                                                 "regularMarketDayHigh,regularMarketDayLow,regularMarketTime")
        except ProviderError as e:
            log.info("%s; falling back to per-symbol quotes", e)
            return self._quotes_one_by_one(symbols, native)
        out: dict[str, Quote] = {}
        now = datetime.now(UTC)
        for q in rows:
            sym, price = names.get(q.get("symbol")), _px(q.get("regularMarketPrice"))
            if not sym or not price:
                continue
            t = q.get("regularMarketTime")
            out[sym] = Quote(symbol=sym, price=price, prev_close=_px(q.get("regularMarketPreviousClose")),
                             open=_px(q.get("regularMarketOpen")), high=_px(q.get("regularMarketDayHigh")),
                             low=_px(q.get("regularMarketDayLow")),
                             as_of=datetime.fromtimestamp(t, UTC) if isinstance(t, (int, float)) else now,
                             source=self.name, delayed=False)
        return out

    def market_caps(self, symbols: list[str]) -> tuple[dict[str, dict], set[str]]:
        """Price, market cap, exchange and quote type for Yahoo symbols as given, 100 per request, 4 at a
        time; and the symbols whose batch failed (see quote_batches)."""
        fields = "regularMarketPrice,marketCap,exchange,fullExchangeName,quoteType,currency"
        rows, failed = self.quote_batches(symbols, fields, workers=4, pauses=BUILD_RETRY_PAUSES_S)
        return {r["symbol"]: {"price": _px(r.get("regularMarketPrice")), "market_cap": _num(r.get("marketCap")),
                              "exchange": r.get("fullExchangeName") or r.get("exchange"), "exchange_code": r.get("exchange"),
                              "quote_type": r.get("quoteType"), "currency": r.get("currency")}
                for r in rows if r.get("symbol")}, set(failed)

    def _quotes_one_by_one(self, symbols: list[str], native: bool) -> dict[str, Quote]:
        yf = _yf()
        out: dict[str, Quote] = {}
        now = datetime.now(UTC)
        for s in symbols:
            try:
                fi = yf.Ticker(s if native else to_yahoo(s)).fast_info
                price = _px(fi.get("lastPrice"))
                if not price:
                    continue
                out[s] = Quote(
                    symbol=s,
                    price=price,
                    # Not "previousClose": that one is derived from adjusted history and drifts
                    # after dividends (e.g. GOOGL 341.38 vs the real 342.36 close).
                    prev_close=_px(fi.get("regularMarketPreviousClose")),
                    open=_px(fi.get("open")),
                    high=_px(fi.get("dayHigh")),
                    low=_px(fi.get("dayLow")),
                    as_of=now,
                    source=self.name,
                    delayed=False,
                )
            except Exception:  # noqa: BLE001 - yfinance raises many types; one bad symbol must not stop the batch
                continue
        return out

    def get_extended(self, symbols: list[str]) -> dict[str, tuple[str, float, datetime]]:
        """Latest pre-market or after-hours trade per symbol: {symbol: (session, price, time)}.
        One batch request per 100 symbols (Yahoo's quote endpoint)."""
        out: dict[str, tuple[str, float, datetime]] = {}
        names = {to_yahoo(s): s for s in symbols}
        rows = self._quote_rows(list(names), "preMarketPrice,preMarketTime,postMarketPrice,postMarketTime")
        for q in rows:
            sym = names.get(q.get("symbol"))
            seen = [(t, session, _px(q.get(f"{session}MarketPrice")))
                    for session in ("pre", "post") if (t := q.get(f"{session}MarketTime"))]
            seen = [x for x in seen if x[2]]
            if sym and seen:
                t, session, price = max(seen)
                out[sym] = (session, price, datetime.fromtimestamp(t, UTC))
        return out

    def get_history(self, symbol: str, start: datetime, end: datetime | None, interval: str = "1d") -> list[Bar]:
        yf = _yf()
        try:
            # Split-adjusted, not dividend-adjusted: charts show prices as traded.
            df = yf.Ticker(to_yahoo(symbol)).history(start=start, end=end, interval=interval, auto_adjust=False)
        except Exception as e:  # noqa: BLE001
            raise ProviderError(f"yahoo history {symbol}: {e}") from e
        if df is None or df.empty:
            return []
        bars = []
        for ts, row in df.iterrows():
            # Yahoo sometimes returns a session with no close (NaN), e.g. AEHR for 2026-10-23 or the latest
            # session before its close is in: skip it (a later fetch picks it up, B-128) and fill a missing
            # open/high/low from the close.
            c = _num(row.get("Close"))
            if c is None:
                continue
            o, h, low = (_num(row.get(k)) for k in ("Open", "High", "Low"))
            bars.append(Bar(ts.to_pydatetime().astimezone(UTC), o if o is not None else c, h if h is not None else c,
                            low if low is not None else c, c, _num(row.get("Volume")) or 0.0,
                            _num(row.get("Stock Splits")) or 0.0))
        return bars

    def get_dividends(self, symbol: str, years: int = 3) -> list[tuple[str, float]]:
        """Cash dividends per share by ex-date (ISO date), oldest first, for the last `years`."""
        try:
            s = _yf().Ticker(to_yahoo(symbol)).dividends
        except Exception as e:  # noqa: BLE001
            raise ProviderError(f"yahoo dividends {symbol}: {e}") from e
        if s is None or s.empty:
            return []
        cutoff = datetime.now(UTC).date() - timedelta(days=366 * years)
        return [(ts.date().isoformat(), float(v)) for ts, v in s.items() if ts.date() >= cutoff and v > 0]

    def _memo(self, key: str, fn, ttl: float = INFO_TTL_S, keep=lambda value: True, refresh: bool = False):
        now = time.monotonic()
        with self._info_lock:
            hit = self._info.get(key)
        if hit and not refresh and now - hit[0] < ttl:
            return hit[1]
        value = fn()
        if not keep(value):  # an empty or partial answer may be a hiccup: ask again next time (B-244, B-276)
            return value
        with self._info_lock:
            self._info[key] = (now, value)
        return value

    def get_analyst(self, symbol: str, refresh: bool = False) -> dict:
        """Recommendation counts by month, EPS estimate trend and revisions, top institutions. Each part
        is None when Yahoo gave nothing for it; `eps_trend` is {} when Yahoo answered that there are no
        estimates (its periods, without figures). `refresh` asks Yahoo even if an answer is in memory."""
        def fetch():
            t = _yf().Ticker(to_yahoo(symbol))
            out: dict = {}
            for name, get in (("recommendations", lambda: t.recommendations), ("eps_trend", lambda: t.eps_trend),
                              ("eps_revisions", lambda: t.eps_revisions), ("institutions", lambda: t.institutional_holders),
                              ("revenue_estimate", lambda: t.revenue_estimate), ("earnings_estimate", lambda: t.earnings_estimate),
                              ("growth_estimates", lambda: t.growth_estimates)):
                try:
                    df = get()
                except Exception as e:  # noqa: BLE001 - each piece is optional
                    log.info("yahoo %s %s: %s", name, symbol, e)
                    df = None
                if df is None or getattr(df, "empty", True):
                    out[name] = {} if name == "eps_trend" and df is not None and len(df) else None
                elif name in ("recommendations", "institutions"):
                    out[name] = [{k: (v.isoformat()[:10] if hasattr(v, "isoformat") else _num(v) if not isinstance(v, str) else v)
                                  for k, v in row.items()} for row in df.head(10).to_dict("records")]
                else:  # rows = horizons (0q, +1q, 0y, +1y), columns = measures
                    out[name] = {str(h): {str(k): (_num(v) if not isinstance(v, str) else v) for k, v in vals.items()}
                                 for h, vals in df.to_dict("index").items()}
            return out
        def answered(out: dict) -> bool:
            return any(v is not None for v in out.values())

        def complete(out: dict) -> bool:
            """Worth keeping for hours: nothing is missing that Yahoo should have. One filled part proves
            little: growth_estimates carries the S&P 500's growth even when the company's requests failed."""
            if out["eps_trend"] and out["recommendations"]:
                return True
            try:
                info = self.get_info(symbol)  # usually in memory already
            except ProviderError:
                return False
            if info.get("quoteType") in FUND_TYPES:
                return True
            return bool(info.get("quoteType")) and out["eps_trend"] is not None and not analyst_gaps(out, info)

        def first_alone() -> dict:
            if self._analyst_warm.is_set():
                return fetch()
            with self._analyst_first:
                out = fetch()
                if answered(out):
                    self._analyst_warm.set()
                return out
        return self._memo(f"analyst2:{symbol}", first_alone, keep=complete, refresh=refresh)

    def get_statements(self, symbol: str) -> dict:
        """Annual statements, newest first: {"years": [...], "balance"|"income"|"cashflow": {row: [values]}}."""
        def fetch():
            t = _yf().Ticker(to_yahoo(symbol))
            out: dict = {"years": []}
            for name, get in (("balance", lambda: t.balance_sheet), ("income", lambda: t.income_stmt),
                              ("cashflow", lambda: t.cashflow)):
                try:
                    df = get()
                except Exception as e:  # noqa: BLE001
                    raise ProviderError(f"yahoo statements {symbol}: {e}") from e
                if df is None or df.empty:
                    out[name] = {}
                    continue
                cols = sorted(df.columns, reverse=True)
                out["years"] = out["years"] or [c.date().isoformat() for c in cols]
                out[name] = {str(row): [_num(df.at[row, c]) for c in cols] for row in df.index}
            return out
        return self._memo(f"statements:{symbol}", fetch, ttl=24 * 3600)

    def get_info(self, symbol: str, refresh: bool = False) -> dict:
        """Yahoo's `info` (~0.4 s per call), kept in memory for a few hours; `refresh` asks again.
        Empty when Yahoo's company data didn't come back: callers treat that as a failed request."""
        now = time.monotonic()
        with self._info_lock:
            hit = self._info.get(symbol)
        if hit and not refresh and now - hit[0] < INFO_TTL_S:
            return hit[1]
        try:
            info = _yf().Ticker(to_yahoo(symbol)).info or {}
        except Exception as e:  # noqa: BLE001
            raise ProviderError(f"yahoo info {symbol}: {e}") from e
        if not _answered(info):  # nothing, or what's left of a failed request: don't keep it (B-244, B-296)
            log.info("yahoo info %s: no company data (%d fields)", symbol, len(info))
            return {}
        with self._info_lock:
            self._info[symbol] = (now, info)
        return info

    def get_calendar(self, symbol: str) -> dict:
        """Upcoming dates: 'Earnings Date' (list), 'Ex-Dividend Date', 'Dividend Date'."""
        try:
            cal = _yf().Ticker(to_yahoo(symbol)).calendar
        except Exception as e:  # noqa: BLE001
            raise ProviderError(f"yahoo calendar {symbol}: {e}") from e
        return cal if isinstance(cal, dict) else {}

    def get_earnings_dates(self, symbol: str, limit: int = 16) -> list[dict]:
        """Past and next earnings reports, newest first: {"at" (report time, aware), "eps_estimate",
        "eps_actual", "surprise_pct"}. Yahoo's reported EPS is sometimes GAAP rather than the
        adjusted figure analysts estimate."""
        try:
            df = _yf().Ticker(to_yahoo(symbol)).get_earnings_dates(limit=limit)
        except Exception as e:  # noqa: BLE001
            raise ProviderError(f"yahoo earnings dates {symbol}: {e}") from e
        if df is None or df.empty:
            return []
        return [{"at": ts.to_pydatetime(), "eps_estimate": _num(row.get("EPS Estimate")),
                 "eps_actual": _num(row.get("Reported EPS")), "surprise_pct": _num(row.get("Surprise(%)"))}
                for ts, row in df.iterrows()]

    def get_fund_profile(self, symbol: str) -> dict:
        """ETF sector weights (Yahoo sector names, fractions summing to ~1), top holdings (Yahoo
        symbols), asset classes and bond ratings (fractions). Empty for anything that isn't a fund."""
        try:
            fd = _yf().Ticker(to_yahoo(symbol)).funds_data
            sectors = fd.sector_weightings or {}
            th = fd.top_holdings
        except Exception:  # noqa: BLE001 - yfinance raises for non-funds; treat as "no profile"
            return {}
        holdings = []
        if th is not None and not th.empty:
            for sym, row in th.iterrows():
                holdings.append({"symbol": str(sym), "name": row.get("Name"), "weight": float(row.get("Holding Percent") or 0)})
        out = {"sectors": {YAHOO_FUND_SECTORS.get(k, k): float(v) for k, v in sectors.items() if v},
               "top_holdings": holdings}
        for key in ("asset_classes", "bond_ratings"):
            try:
                out[key] = {k: float(v) for k, v in (getattr(fd, key) or {}).items() if _num(v)}
            except Exception:  # noqa: BLE001 - optional extras
                out[key] = {}
        return out

    def get_fund_pb(self, symbol: str) -> float | None:
        """A fund's P/B: the weighted average of the stocks it holds (B-288). None for a fund of bonds or gold.
        Yahoo sends these averages upside down (SPY's "Price/Book" 0.2045 is a P/B of 4.9, its
        "Price/Earnings" 0.045 a P/E of 22), so the P/E beside it, never below 1 as a real multiple, has to
        confirm that before the P/B is turned over; otherwise it's left blank."""
        try:
            table = _yf().Ticker(to_yahoo(symbol)).funds_data.equity_holdings
            averages = table.iloc[:, 0]  # the fund's own column; the second is its category's
            earnings, book = (_num(averages.get(k)) for k in ("Price/Earnings", "Price/Book"))
        except Exception as e:  # noqa: BLE001 - yfinance raises on failed requests and missing fund data alike
            raise ProviderError(f"yahoo fund holdings {symbol}: {e}") from e
        return 1 / book if book and book > 0 and earnings and 0 < earnings < 1 else None

    def similar_etfs(self, category: str, limit: int = 20) -> list[str]:
        """US-listed ETFs in a Morningstar category (e.g. "Large Growth"), largest first."""
        yf = _yf()
        q = yf.ETFQuery
        try:
            r = yf.screen(q("and", [q("eq", ["categoryname", category]), q("eq", ["region", "us"])]),
                          size=limit, sortField="fundnetassets", sortAsc=False)
        except Exception as e:  # noqa: BLE001
            raise ProviderError(f"yahoo screen {category}: {e}") from e
        return [x["symbol"] for x in (r or {}).get("quotes", []) if x.get("symbol")]

    def get_metrics(self, symbol: str) -> dict[str, float | None]:
        info = self.get_info(symbol)
        if not info:  # an empty answer (B-244) is a failure, so the fetch keeps and reports what it lacks
            raise ProviderError(f"yahoo: returned no data for {symbol}")
        return metrics_from_info(info)


def metrics_from_info(i: dict) -> dict[str, float | str | None]:
    """Map Yahoo `info` to normalized fields. Yahoo gives margins/growth as fractions."""
    d2e = _num(i.get("debtToEquity"))
    fund = i.get("quoteType") in FUND_TYPES
    return {
        "pe_ttm": _num(i.get("trailingPE")),
        "pe_forward": _num(i.get("forwardPE")),
        # Wrong for funds (SPY 1.72, really near 5, B-288): theirs comes from get_fund_pb.
        "pb": None if fund else _num(i.get("priceToBook")),
        "ps_ttm": _num(i.get("priceToSalesTrailing12Months")),
        "ev_ebitda": _num(i.get("enterpriseToEbitda")),
        # Despite the name, Yahoo's "PEG Ratio (5yr expected)": P/E ÷ analysts' expected EPS growth.
        "peg": _num(i.get("trailingPegRatio")),
        "eps_ttm": _num(i.get("trailingEps")),
        "eps_forward": _num(i.get("forwardEps")),
        "beta": _num(i.get("beta")),
        # Yahoo reports dividendYield already in percent (e.g. 0.44 means 0.44%).
        "dividend_yield_pct": _num(i.get("dividendYield")),
        "revenue_ttm": _num(i.get("totalRevenue")),
        "revenue_growth_yoy_pct": _pct(i.get("revenueGrowth")),
        "gross_margin_pct": _pct(i.get("grossMargins")),
        "operating_margin_pct": _pct(i.get("operatingMargins")),
        "net_margin_pct": _pct(i.get("profitMargins")),
        "roe_pct": _pct(i.get("returnOnEquity")),
        "fcf_ttm": _num(i.get("freeCashflow")),
        # Yahoo gives debt/equity x100.
        "debt_to_equity": d2e / 100 if d2e is not None else None,
        "market_cap": _num(i.get("marketCap")),
        "high_52w": _num(i.get("fiftyTwoWeekHigh")),
        "low_52w": _num(i.get("fiftyTwoWeekLow")),
        "sma50": _num(i.get("fiftyDayAverage")),
        "sma200": _num(i.get("twoHundredDayAverage")),
        "payout_ratio_pct": _pct(i.get("payoutRatio")),
        "expense_ratio_pct": _num(i.get("netExpenseRatio")),
        # Funds: assets under management; Yahoo gives ytdReturn in percent, multi-year averages as fractions.
        "net_assets": _num(i.get("totalAssets")),
        "ytd_return_pct": _num(i.get("ytdReturn")),
        "return_3y_pct": _pct(i.get("threeYearAverageReturn")),
        "return_5y_pct": _pct(i.get("fiveYearAverageReturn")),
        # The fiscal quarter Yahoo's trailing figures run through, to tell whether SEC's are as recent.
        "_period_end": _quarter_end(i.get("mostRecentQuarter")),
        "_fund": fund,
    }


def _quarter_end(epoch) -> str | None:
    try:
        return datetime.fromtimestamp(int(epoch), UTC).date().isoformat()
    except (TypeError, ValueError, OverflowError, OSError):
        return None
