"""MCP server: Argus as tools for Claude and other agents.

Two transports share this module:
- stdio (`argus mcp`): spawned by Claude Desktop/Code; opens the same SQLite DB and
  fetches quotes on demand (cached), so it works whether or not `argus serve` runs.
- streamable HTTP at http://localhost:8787/mcp/ when mounted in `argus serve`; then
  tools read the live quote hub.

Conventions every tool follows (so agents don't have to guess):
- Values carry freshness: quotes include as_of, session_date and source.
- Writes default to dry_run=True and return a before/after preview; call again with
  dry_run=False to commit. Pass idempotency_key so a retry can't double-book a trade.
- Errors are "CODE: message (hint: ...)" with stable codes, e.g. INSUFFICIENT_SHARES.

Every tool acts as one account (argus.access): over HTTP, whoever signed in that request (checked on
each call, not once per MCP session); over stdio, the oldest account, or `argus --as <user> mcp`.
"""

from __future__ import annotations

import functools
from datetime import date, timedelta
import inspect
import json
from typing import Any, Callable

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import CallToolResult, TextContent, ToolAnnotations

from argus import access
from argus.app import EVENTS_DAYS_AHEAD, Argus
from argus.errors import ArgusError
from argus.market_calendar import parse_ny_datetime
from argus.services.alerts import kinds_info
from argus.services.portfolio import TxnInput
from argus.symbols import normalize_symbol

INSTRUCTIONS = """Argus is the user's local portfolio monitor for US stocks and ETFs.
Start with list_portfolios, then get_portfolio for positions, weights, day and unrealized P&L.
Market data: get_quotes (batch), get_price_history (+ indicators), get_fundamentals, get_financials
(SEC filings), compare_symbols, get_performance (time-weighted return vs benchmark).
Routines: get_daily_brief_data (one call for a brief), get_events, list_alerts/set_alert, notes.
Analysis: get_exposure, get_drift/set_targets, simulate_trades (what-if, never saved).
Writes (add_transaction, delete_transaction, watchlist_add/remove, create_portfolio) change the
user's records: preview with dry_run=True (the default), show the user the preview, and only then
call again with dry_run=False. Never place real brokerage orders; Argus only records trades.
Times are New York (ET). Percent fields end in _pct and are already x100."""

READ = ToolAnnotations(read_only_hint=True, open_world_hint=True)
WRITE = ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
DELETE = ToolAnnotations(read_only_hint=False, destructive_hint=True, idempotent_hint=True, open_world_hint=False)


def _round(v: Any) -> Any:
    """Trim float noise so responses stay small and readable."""
    if isinstance(v, float):
        return round(v, 4)
    if isinstance(v, dict):
        return {k: _round(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_round(x) for x in v]
    return v


def _tool(fn: Callable) -> Callable:
    """Return compact JSON text (the SDK would pretty-print, costing tokens), round floats,
    and turn ArgusError into a tool error the model can read."""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs) -> str:
        try:
            return json.dumps(_round(fn(*args, **kwargs)), separators=(",", ":"), default=str)
        except ArgusError as e:
            raise ToolError(f"{e.code}: {e.message}" + (f" (hint: {e.hint})" if e.hint else "")) from e
    # Keep the parameter schema; the return is always JSON text.
    wrapper.__signature__ = inspect.signature(fn).replace(return_annotation=str)
    wrapper.__annotations__ = {**fn.__annotations__, "return": "str"}
    return wrapper


class _AccountMCP(MCPServer):
    """Runs each tool call and resource read as an account. Over HTTP that is the principal the auth
    middleware left on the request that carried the call; a call without one is refused. `default`
    (stdio only) is who calls without an HTTP request act as."""

    def __init__(self, *args, default: int | str | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self._default = default

    def _account(self, ctx) -> int | str | None:
        request = getattr(ctx, "request", None)
        if request is None:
            if self._default is None:
                raise ToolError("UNAUTHORIZED: no signed-in account for this call.")
            return self._default
        principal = request.scope.get("state", {}).get("principal")
        if principal is None:
            raise ToolError("UNAUTHORIZED: no signed-in account for this call.")
        return principal.account_id

    async def _handle_call_tool(self, ctx, params):
        try:
            who = self._account(ctx)
        except ToolError as e:
            return CallToolResult(content=[TextContent(type="text", text=str(e))], is_error=True)
        with access.acting_as(who):
            return await super()._handle_call_tool(ctx, params)

    async def _handle_read_resource(self, ctx, params):
        with access.acting_as(self._account(ctx)):
            return await super()._handle_read_resource(ctx, params)


def create_mcp(argus: Argus | None = None, live_quotes: Callable[[], dict] | None = None,
               default_account: int | str | None = None) -> MCPServer:
    """`default_account`: who stdio calls act as (access.DEFAULT, or an account id). Leave it None for
    HTTP, where every call must come with a signed-in request."""
    argus = argus or Argus()
    quotes_now = live_quotes or (lambda: None)
    mcp = _AccountMCP("argus", instructions=INSTRUCTIONS, version="0.1.0", log_level="WARNING",
                      default=default_account)

    # -- read -----------------------------------------------------------------
    @mcp.tool(annotations=READ)
    @_tool
    def market_status() -> dict:
        """NYSE session now (pre | regular | post | closed), whether today is a trading/half day,
        last close and next open/close times (ISO, UTC)."""
        return argus.market_status()

    @mcp.tool(annotations=READ)
    @_tool
    def list_portfolios() -> list[dict]:
        """Your portfolios with id, name, benchmark symbol and the accounts each is shared with, then the
        portfolios other accounts share with you (`shared`: true, `owner`), which are read-only."""
        return argus.portfolios.list_portfolios()

    @mcp.tool(annotations=READ)
    @_tool
    def get_portfolio(portfolio: str, include_lots: bool = False, top: int | None = None) -> dict:
        """Positions with qty, avg_cost, price, change_pct (the stock's own day move, as its quote),
        day_pnl, position_day_pct (day_pnl over its base: differs from change_pct when
        traded_in_session, as shares bought today count from the fill), market_value, weight_pct, unrealized P&L,
        plus totals and market session. `closed_today` lists positions fully closed in the last session
        (symbol, qty, exit price, prev_close, day_pnl): rows + closed_today add up to totals.day_pnl. `top` keeps only the N largest positions (totals still
        cover everything). include_lots adds each open FIFO lot (OPENING = owned before import).
        `split_warnings` lists held symbols whose split no SPLIT transaction records (date, ratio,
        the CLI command to record it); until recorded, that position and every weight are wrong."""
        out = argus.portfolio(portfolio, True, include_lots, quotes_now())
        if top:
            out["positions"] = out["positions"][:top]
        return out

    @mcp.tool(annotations=READ)
    @_tool
    def get_quotes(symbols: list[str]) -> dict:
        """Latest quotes for up to ~50 tickers in one call (price, prev_close, change_pct, as_of,
        session_date, source). On an ex-dividend session `ex_dividend` is the cash per share that went ex and
        the change is the price move from the unadjusted previous close. Unknown tickers are listed under `errors`."""
        live = quotes_now() or {}
        out = argus.quotes(symbols)
        for q in out["quotes"]:  # prefer streamed prices when the server is running
            if q["symbol"] in live:
                q.update(live[q["symbol"]].to_dict())
        return out

    @mcp.tool(annotations=READ)
    @_tool
    def get_price_history(symbol: str, period: str = "6mo", interval: str = "1d",
                          indicators: list[str] | None = None, last: int | None = 60) -> dict:
        """OHLCV bars. period: 1d 5d 1mo 3mo 6mo 1y 2y 5y 10y max; interval: 1d, or 5m/15m/1h for
        short periods. indicators e.g. ["sma50","sma200","rsi14","macd","bb20","atr14"] are
        computed with full warm-up. `last` returns only the most recent N bars (None = all). While
        Yahoo's daily bar for the last completed session is late, that bar comes from the quote's
        regular-session OHLC with `provisional: true` and `v: null`."""
        out = argus.history(symbol, period, interval, indicators)
        if last:
            out["bars"] = out["bars"][-last:]
            for k, v in (out.get("indicators") or {}).items():
                out["indicators"][k] = ({kk: vv[-last:] for kk, vv in v.items()} if isinstance(v, dict) else v[-last:])
        return out

    @mcp.tool(annotations=READ)
    @_tool
    def get_company_profile(symbol: str) -> dict:
        """What a company does and where: business summary, sector/industry, HQ (address, city,
        state, country), website, employees, top officers, IPO date; for ETFs the fund family and
        category. Plus `peers`: the user's peer list for it, or suggestions (`custom`=false): Finnhub's
        same-sub-industry companies, or for ETFs the largest funds in the same category, most
        top-holdings overlap first. Cached a week. Compare the peers with `compare`."""
        p = argus.company_profile(symbol)
        return p | {k: v for k, v in argus.peers(symbol, with_metrics=False).items() if k in ("peers", "custom")}

    @mcp.tool(annotations=READ)
    @_tool
    def get_fund_holdings(symbol: str, limit: int = 25) -> dict:
        """An ETF's holdings, largest first (weight %, value, country; the largest stocks with price and
        today's change %): every holding from its latest SEC N-PORT filing (2-5 months old, see
        `as_of`, `count`), else Yahoo's current top 10 (`source`). Plus sector, country, asset-mix
        and bond-rating weights in %. `limit` caps the holdings returned. `fund` is false for a stock."""
        return argus.fund_holdings(symbol, limit)

    @mcp.tool(annotations=READ)
    @_tool
    def get_fundamentals(symbol: str, fields: list[str] | None = None) -> dict:
        """Valuation & profitability: pe_ttm, pe_forward, peg, pb, ps_ttm, ev_ebitda, eps_ttm,
        market_cap, revenue_ttm, revenue_growth_yoy_pct, gross/operating/net_margin_pct, roe_pct,
        fcf_ttm, debt_to_equity, dividend_yield_pct, beta, high_52w, low_52w, expense_ratio_pct, roic_pct,
        revenue/EPS growth (yoy, quarterly yoy, 3y and 5y CAGR), price returns return_1w/1m/3m/6m/ytd_price/1y_pct
        (to the latest close, from the same base closes as the stock chart's 5D/1M/3M/6M/YTD/1Y ranges),
        cagr_3y_pct / cagr_5y_pct (price CAGR) and fcf_margin_pct. fcf_ttm is operating cash flow
        minus capex over the last four SEC quarters (source "sec"), else the provider's figure;
        fcf_margin_pct is FCF ÷ revenue from one source (SEC's same quarters, else one provider's FCF and
        revenue), blank rather than mixing sources. When SEC lacks capex, ocf_margin_pct (operating cash
        flow ÷ revenue, SEC) stands in: capex not reported. revenue_ttm, eps_ttm (diluted, summed),
        revenue_growth_q_yoy_pct and gross/operating/net_margin_pct also come from those SEC quarters when
        they're at least as recent as the providers' (so they match get_financials), else from the providers.
        So do eps_growth_yoy_pct (diluted EPS over those four quarters vs the four before) and
        eps_growth_q_yoy_pct (newest quarter vs a year earlier); with source "sec" a null one is not
        meaningful (from a loss or a near-zero base, beyond ±1000%), not missing. Net income is the parent's
        share (noncontrolling interests excluded); where its TTM is a profit but eps_ttm a loss, net_margin_pct
        is eps_ttm x mean diluted shares ÷ revenue (null without shares). roe_pct and roa_pct from SEC are
        that TTM net income ÷ the newest quarter's equity / total assets (roe_pct null at equity ≤ 0); a
        provider's operating margin, ROE or ROA whose sign SEC's operating or net income contradicts is
        null with source "sec". pe_ttm is the current price ÷ that eps_ttm, with its source (null when EPS ≤ 0); the provider's
        P/E only when there's no EPS. A fund's pb is the average of the stocks it holds (source "fund_holdings"),
        null when that isn't available. beta is the provider's (5 years of monthly returns vs the S&P 500;
        `beta_basis` names source and window), not get_risk's 1-year daily beta vs SPY. eps_forward is the analysts' next-fiscal-year
        consensus (source "estimates", get_research's +1y) and pe_forward the price ÷ it, else Yahoo's own figures.
        Cached 24h, but asked for again within minutes when a source failed (named in `errors`); `sources` says which provider supplied each value. `sec` gives SEC's coverage:
        `latest_period` (newest quarter in SEC's XBRL data), its age, `stale` (older than ~135 days:
        SEC's data lacks a newer 10-Q, so SEC figures lag the providers'), `fcf_ttm_quarters` and
        `ttm_quarters` (behind the SEC revenue/EPS/growth/margin figures)."""
        return argus.fundamentals(symbol, fields)

    @mcp.tool(annotations=READ)
    @_tool
    def get_financials(symbol: str, period: str = "quarterly", limit: int = 8) -> dict:
        """Reported financials from SEC EDGAR (revenue, gross/operating/net income and margins,
        diluted EPS, operating cash flow, capex, free cash flow; equity and total_assets at period end). period: quarterly | annual.
        Quarters not filed separately (usually Q4) are derived from annual minus 9-month totals;
        such a quarter's diluted EPS carries `eps_diluted_derived` (the method used). Diluted EPS is on
        the newest filing's share basis: after a split, older filings' EPS is restated by the split
        (`eps_split_adjusted`: [{filed, shares_ratio, eps_factor}]). Revenue, gross
        profit or operating income SEC's facts contradict (a year smaller than one of its quarters, a
        derived quarter below zero) is left out and named in the period's `withheld`.
        `latest_period` is the newest period end, `stale` true when it's over ~120 days old (a quarter)
        or the next report is overdue: SEC's XBRL data can lag a filing by months. ETFs have none.
        `filing_status` (from EDGAR's filing index): last 10-Q/10-K filed, `next_form`, `next_period_end`,
        `next_due` (SEC deadline by filer status, large accelerated if unknown), `nt_filed` (an NT
        10-Q/10-K's date) with `extended_due`, `overdue` and `overdue_since`; null for foreign filers.
        `recent_filings` (same index): `filings`, the newest ~20 8-K/10-Q/10-K/NT/20-F/6-K/S-1/S-3/
        13D/13G/DEF 14A/Form 3 filings, newest first, with `filed`, `report_date`, 8-K `items`
        ([{item, label}], e.g. 5.02 Officer/director change) and `url` (the filing index on sec.gov);
        Form 4s counted as `form4_count` over the last `form4_window_days`, plus `last_form4`.
        Quarterly results also carry `earnings`: per quarter the report date and timing (bmo/amc),
        EPS and revenue estimate vs actual with beat/miss (`eps_basis` "adjusted" from Finnhub or
        "reported", which may be GAAP; `eps_replaced`: Finnhub's pair where its actual was GAAP and Yahoo's
        pair is shown), and the price reaction (close-to-close across the
        report; `provisional` until that session closes); plus the next report."""
        out = argus.market.get_financials(normalize_symbol(symbol), period, limit)
        if period == "quarterly":
            out["earnings"] = argus.earnings_history(symbol, limit)
        return out

    @mcp.tool(annotations=READ)
    @_tool
    def compare_symbols(symbols: list[str], fields: list[str] | None = None) -> dict:
        """Side-by-side price, day change and valuation metrics for 1-10 symbols."""
        return argus.compare(symbols, fields)

    @mcp.tool(annotations=READ)
    @_tool
    def get_performance(portfolio: str, range: str = "all", include_series: bool = False) -> dict:  # noqa: A002
        """Time-weighted return vs the portfolio's benchmark over 1mo | 3mo | ytd | 1y | all, with
        dollar gain, max drawdown, volatility and Sharpe (rf=0). Volatility and Sharpe use this
        range's daily returns (`risk_sessions` of them) and are null with `risk_note` under 20;
        get_risk's 1-year holdings volatility is a different figure. Buys count as money in, so
        adding money isn't performance. include_series adds the daily points."""
        out = argus.performance(portfolio, range, quotes_now())
        if not include_series:
            out.pop("series", None)
        return out

    @mcp.tool(annotations=READ)
    @_tool
    def list_transactions(portfolio: str, symbol: str | None = None, include_deleted: bool = False) -> list[dict]:
        """The trade log (oldest first). `source` shows who recorded each entry: ui, cli, mcp or import."""
        return argus.portfolios.list_transactions(portfolio, symbol, include_deleted)

    @mcp.tool(annotations=READ)
    @_tool
    def get_watchlist(name: str = "Watchlist") -> dict:
        """Watchlist symbols with quote, note and key valuation metrics."""
        return argus.watchlist(name, quotes_now())

    @mcp.tool(annotations=READ)
    @_tool
    def search_symbol(query: str, limit: int = 10) -> list[dict]:
        """Find US tickers by symbol or company name."""
        return argus.search(query, limit)

    @mcp.tool(annotations=READ)
    @_tool
    def get_daily_brief_data(portfolio: str, include_news: bool = True) -> dict:
        """Everything for a pre-market or post-close brief in one call: totals and day P&L vs
        benchmark, top gainers/losers and largest $ moves, positions near 52-week highs/lows,
        earnings in the next 7 days (hour: bmo = before open, amc = after close) and results from the
        last 3 days (with EPS surprise), ex-dividend and payment dates in the next 14 days (the
        Dashboard's Coming up window), every alert of yours fired in the last session (each marked held true/false with its
        lists), notes due for review within 7 days or overdue (on held and watchlist symbols, each
        marked held true/false with its lists), movers >= 3% and earnings (next 7 days, last 3) across every watchlist, each row naming
        its lists, `macro` (the FOMC rate decision of the last 7 days with actual vs previous, `released`: the major US releases
        of the last completed session and today so far with actual vs consensus and `surprise` in line/above/below, `upcoming`:
        those not out yet on the next 2 trading days with ET time and consensus, and `lines` summing them up), and up to 2 headlines about each holding (up to 12, biggest movers first) since the close before
        the last completed session, plus `market_news`: the 5 most relevant market-wide headlines since the close before the last session, from the get_market_news list (first the last session's market wrap, published after its close, when there is one; then index moves, oil, Fed and rates, economic data and news of held companies and their sectors, then the newest; previews and intraday items of a session that has closed are left out; at most 2 per story), and `markets`: Markets' gauges (indices, VIX, 10-year, USD/JPY, oil, gold, bitcoin) with last, 1D `change_pct` and `as_of_time` (oil and gold: the last settle-to-settle move, `settle` true, and any overnight / after-settle price apart in `extended` with its time). Write the brief from these facts; say when a section is empty rather than inventing detail."""
        return argus.daily_brief(portfolio, quotes_now(), news=include_news)

    @mcp.tool(annotations=READ)
    @_tool
    def get_events(days_ahead: int = EVENTS_DAYS_AHEAD, days_back: int = 7, symbols: list[str] | None = None,
                   portfolio: str | None = None) -> dict:
        """Earnings (with hour, EPS/revenue estimates, and actuals once reported) and ex-dividend /
        payment dates (an earnings row `confirmed` true is dated by the release itself, an 8-K item 2.02 or
        Yahoo's report, where the calendar had `provider_date`) for `symbols`, else one `portfolio`'s holdings, else all held + watchlist
        symbols. `held` marks current holdings; dividend rows add `entitled` (shares were held going into
        the ex-date, so the cash is owed; `amount` counts those shares): a stock bought after its ex-date
        is `held` but not `entitled`, one sold after it is `entitled` but not `held`. Without `symbols`,
        `macro` has the week's FOMC decision, the last session's major US releases with actual vs
        consensus, and the next 2 trading days' releases."""
        return argus.upcoming_events(days_ahead, days_back, symbols=symbols, portfolio=portfolio)

    @mcp.tool(annotations=READ)
    @_tool
    def list_alerts(include_inactive: bool = False, fired_since: str | None = None) -> dict:
        """Alert rules (with the last time each fired) and alerts fired since fired_since
        (YYYY-MM-DD; default: the last trading session). Each active price or moving-average rule has
        `now`: the last completed session's close, its level (the price or the average), distance_pct
        (the close's signed distance from the level) and side; null for other kinds. A price rule set
        before a stock split has `split`: status "adjusted" (judged on split.level; `threshold` stays as
        set) or "held" (not judged until the split is confirmed), with the splits and a text."""
        since = date.fromisoformat(fired_since) if fired_since else date.fromisoformat(
            argus.market_status()["last_session"])
        argus.evaluate_alerts(quotes_now())
        return {"alerts": argus.alerts.list(include_inactive), "fired": argus.alerts.fired(since),
                "kinds": kinds_info()}

    @mcp.tool(annotations=READ)
    @_tool
    def list_notes(symbol: str | None = None, due_within_days: int | None = None, include_archived: bool = False) -> list[dict]:
        """Thesis and notes per symbol. due_within_days lists notes whose review date is within N days
        (overdue included)."""
        due = date.today() + timedelta(days=due_within_days) if due_within_days is not None else None
        return argus.notes.list(symbol, include_archived, due)

    @mcp.tool(annotations=READ)
    @_tool
    def get_risk(portfolio: str) -> dict:
        """Risk of the portfolio as it stands today ("all" = every portfolio), from a year of daily
        returns: beta and volatility vs the benchmark, 1-day historical VaR/CVaR (95/99%), max
        drawdown, each position's share of risk vs its weight, correlations among the largest
        positions, stress scenarios (2008, COVID 2020, 2022 rates, Q4 2018 replayed on actual prices,
        beta x SPY for holdings listed later; plus SPY -10%) and Fama-French 5 + momentum exposures.
        `last_day` is the latest session's P&L of the shares held through it (the dashboard's Day P&L,
        `basis` "session_holdings"; today's holdings over it, "current_holdings", only when not every
        quote is of that session), flagged when it exceeded the 99% VaR. Betas here are Argus's own,
        1 year of daily returns vs the benchmark (`beta_basis` on the report, each position and the SPY -10%
        scenario), not get_fundamentals' provider beta; the factor "Market" loading is the Fama-French
        market factor estimated jointly with the others (its `beta_basis`); until Yahoo publishes that session's bar its closes come from quotes (`closes_from_quotes`)."""
        return argus.risk(portfolio, quotes_now())

    @mcp.tool(annotations=READ)
    @_tool
    def get_research(symbol: str) -> dict:
        """Research on one company: analyst consensus (rating, mean and analyst count derived from the
        current month's rating counts), price targets and monthly rating counts; EPS estimate trend and revisions; insider trades (SEC Form 4, open-market buys/sales summarized;
        `held_after` is the shares left in the traded account, or the options left on a derivative row; on buys and sales `day_change_pct` is that account's
        change over the whole day, exercises, awards and withholding included, repeated on each lot; null when it held nothing before, or the day's rows mix accounts or don't add up;
        the insider may hold more in other accounts, such as trusts, which aren't shown);
        institutional and insider ownership, top 13F holders; short interest; 5-year valuation bands
        (P/E, P/S, P/B, EV/EBITDA with today's percentile); Piotroski F-score and Altman Z; growth (quarterly
        revenue and net income YoY from SEC filings, revenue/EPS/price CAGR 3Y and 5Y, analysts' forward
        revenue and EPS growth vs the S&P 500, PEG); last week's headlines with a keyword-based tone.
        Cached for an hour."""
        return argus.research(symbol, quotes_now())

    @mcp.tool(annotations=READ)
    @_tool
    def get_market_context() -> dict:
        """The market backdrop: S&P 500, Nasdaq 100, Russell 2000, VIX, 10-year yield, USD/JPY,
        oil, gold, bitcoin (levels and 1D/1W/1M/3M/YTD/1Y returns, `as_of_time` of the last figure; oil and gold
        are settles, so 1D is the last session's settle-to-settle move, and an overnight or after-settle price
        is in `extended` with its time and change from the settle); the 11 sector ETFs with returns and
        50/200-day trend; a fear & greed score (0-100) with its seven components
        (`partial` with `components_used`/`components_total` and no rating while any is missing); breadth over the 500
        largest US stocks (advancers/decliners, % above the 50- and 200-day averages, new 52-week highs
        and lows) plus proxies (RSP vs SPY, IWM vs SPY, sectors above their averages); the
        Treasury yield curve today, a month and a year ago with 10Y-2Y and 10Y-3M spreads; upcoming
        FOMC meetings and major US economic releases (times ET, consensus and previous)."""
        return argus.market_context()

    @mcp.tool(annotations=READ)
    @_tool
    def get_market_news(limit: int = 10) -> dict:
        """Market-wide headlines (Finnhub's general feed, Reuters, CNBC, Bloomberg, kept only when they bear on
        markets: index moves, Fed and rates, economic data, oil and commodities, earnings, fiscal; plus market
        wraps such as "Stock Market Today" found in holdings' news), newest first, one per headline, each with
        ts (UTC), source, url and summary. The story behind a broad move is here rather than in any one
        company's news. Cached a few minutes; `errors`
        says why `items` is empty when Finnhub is off or fails."""
        return argus.market_news(max(1, min(limit, 50)))

    @mcp.tool(annotations=READ)
    @_tool
    def screen_stocks(filters: dict[str, list[float | None]] | None = None, sort: str = "market_cap",
                      descending: bool = True, limit: int = 50, include_otc: bool = False, offset: int = 0,
                      symbols: list[str] | None = None) -> dict:
        """Screen US-listed companies on SEC fundamentals and live market caps. Most figures are the
        latest calendar-aligned fiscal year each company has reported (row fiscal_year, fiscal_year_end; prior
        year for growth), so early in a year companies on two different years are mixed;
        revenue_growth_q_yoy_pct is the latest SEC quarter (row latest_quarter) vs the same quarter a year
        earlier (revenue_q that quarter's revenue); pe_ttm, operating_margin_ttm_pct and roe_ttm_pct are trailing twelve months to that
        quarter (row ttm_through), null where a quarter is missing; pb, debt_to_equity and current_ratio
        use the latest balance sheet, which can be up to 15 months old where quarter_stale is true (its
        quarter is latest_quarter). filters: {field: [min, max]}, null for an open bound; money in USD
        (market_cap 1e9 = $1B), percents as numbers (net_margin_pct 15 = 15%). Fields: market_cap, price,
        revenue, revenue_growth_pct, revenue_growth_q_yoy_pct, revenue_q, net_income, earnings_growth_pct,
        gross_margin_pct, operating_margin_pct, operating_margin_ttm_pct, net_margin_pct, fcf_margin_pct,
        fcf_yield_pct, pe, pe_ttm, ps, pb, roe_pct, roe_ttm_pct, roa_pct, debt_to_equity, current_ratio.
        market_cap is Yahoo's, or the latest SEC share count x price where Yahoo has none (row market_cap_source).
        At most 500 rows per call: matches is the full count, and truncated=true means more lie beyond
        this page; pass offset (with the same filters and sort) for the next one. symbols: only these
        companies (share classes as BRK.B or BRK-B); symbols_not_matched lists the ones not returned
        (not in the universe, OTC without include_otc, or failing a filter).
        The first call may start building the universe (status.building); call again in a minute.
        status.prices_not_current counts the companies whose latest price fetch failed (retried within minutes): they
        show an earlier price (row price_at says from when), or none (status.prices_missing) and then fail
        every price, market cap and valuation filter."""
        return argus.screen_stocks(filters, sort, descending, limit, include_otc, offset, symbols)

    @mcp.tool(annotations=READ)
    @_tool
    def get_dividends(portfolio: str) -> dict:
        """Dividend income for a portfolio ("all" = every portfolio): per holding the frequency,
        forward annual rate per share (latest payment x payments/year), yield, yield on cost and
        expected annual income; and this calendar year's dividends by ex-date: estimated received so
        far (shares held at each ex-date) plus projected for the rest of the year, also by month.
        Before tax; payments usually follow the ex-date by 1-4 weeks."""
        return argus.dividends(portfolio, quotes_now())

    @mcp.tool(annotations=READ)
    @_tool
    def get_exposure(portfolio: str) -> dict:
        """Where the money is: stock vs ETF split, sector weights direct and looked through ETFs,
        concentration (top-1/5/10 weight, HHI, effective number of positions), and single-stock
        exposure including indirect holdings via ETFs: every holding with a ticker from the fund's latest
        SEC N-PORT filing, else its published top 10. `lookthrough` gives per fund the source, filing date
        and the weight of stock holdings with no matched ticker (not counted)."""
        return argus.exposure(portfolio, quotes_now())

    @mcp.tool(annotations=READ)
    @_tool
    def get_drift(portfolio: str, level: str = "symbol", tolerance_pp: float = 2.0) -> dict:
        """Current vs target weights (level: symbol | sector) with drift in percentage points,
        the $ trade that would close each gap (+ buy / - sell) and whether it's outside the band.
        Set targets first with set_targets."""
        return argus.drift(portfolio, level, tolerance_pp, quotes_now())

    @mcp.tool(annotations=READ)
    @_tool
    def simulate_trades(portfolio: str, trades: list[dict]) -> dict:
        """What-if, nothing is saved. trades: [{"symbol": "NVDA", "side": "SELL", "qty": 5},
        {"symbol": "VOO", "side": "BUY", "amount": 1000}] (price defaults to the current quote).
        side (or `type`, as transactions call it) is required on every trade: BUY or SELL.
        Returns net cash (+ freed / - needed), FIFO realized P&L, weights before/after for the traded
        symbols, concentration before/after and look-through sector weights after."""
        return argus.simulate_trades(portfolio, trades, quotes_now())

    # -- write ----------------------------------------------------------------
    @mcp.tool(annotations=WRITE)
    @_tool
    def add_transaction(portfolio: str, type: str, symbol: str, qty: float = 0.0, price: float = 0.0,  # noqa: A002
                        fee: float = 0.0, amount: float = 0.0, date: str | None = None, note: str | None = None,
                        idempotency_key: str | None = None, dry_run: bool = True) -> dict:
        """Record a trade the user made at their broker (this never places an order).
        type: BUY | SELL | DIVIDEND (amount) | SPLIT (qty = new shares per old) | FEE (amount).
        date: YYYY-MM-DD (= that day's close) or YYYY-MM-DDTHH:MM, New York time; default now.
        Returns the position before/after. dry_run defaults to True: show the user the preview,
        then repeat with dry_run=False and the same idempotency_key to save it. Selling more than
        held fails with INSUFFICIENT_SHARES. A sell that closes a position you hold in no other
        portfolio switches off your price and cost alerts on it (`closed_positions` lists them)."""
        item = TxnInput(type=type, symbol=symbol, ts=parse_ny_datetime(date), qty=qty, price=price, fee=fee,
                        amount=amount, note=note, external_id=idempotency_key)
        return argus.add_transactions(portfolio, [item], source="mcp", dry_run=dry_run)

    @mcp.tool(annotations=WRITE)
    @_tool
    def edit_transaction(txn_id: int, qty: float | None = None, price: float | None = None,
                         fee: float | None = None, date: str | None = None, note: str | None = None,
                         dry_run: bool = True) -> dict:
        """Correct a recorded transaction's shares, price, fee, date (YYYY-MM-DD[THH:MM] New York time)
        or note; omitted fields stay. The old row is soft-deleted and a fixed copy inserted, so the
        audit log keeps both. Refused if the change breaks later trades. dry_run defaults to True."""
        return argus.portfolios.edit_transaction(txn_id, qty, price, fee, parse_ny_datetime(date) if date else None,
                                                 note, source="mcp", dry_run=dry_run)

    @mcp.tool(annotations=DELETE)
    @_tool
    def delete_transaction(txn_id: int, dry_run: bool = True) -> dict:
        """Soft-delete a transaction (kept in the audit log; hidden from positions). Refused if later
        trades depend on it. dry_run defaults to True."""
        return argus.portfolios.delete_transaction(txn_id, source="mcp", dry_run=dry_run)

    @mcp.tool(annotations=WRITE)
    @_tool
    def watchlist_add(symbols: list[str], note: str | None = None, name: str = "Watchlist") -> dict:
        """Add tickers to a watchlist (created if missing). Re-adding is a no-op; a note updates it."""
        return argus.watchlists.add(symbols, note, name, actor="mcp")

    @mcp.tool(annotations=DELETE)
    @_tool
    def watchlist_remove(symbols: list[str], name: str = "Watchlist") -> dict:
        """Remove tickers from a watchlist."""
        return argus.watchlists.remove(symbols, name, actor="mcp")

    @mcp.tool(annotations=WRITE)
    @_tool
    def set_alert(symbol: str, kind: str, threshold: float, note: str | None = None) -> dict:
        """Create an alert. kind: price_above | price_below ($), day_move_pct | day_gain_pct |
        day_loss_pct (%), near_52w_high | near_52w_low (% from extreme), pe_above | pe_below (x),
        below_cost_pct | above_cost_pct (% vs the user's average cost), earnings_within_days (days),
        close_below_sma | close_above_sma (threshold = the moving average's period: 20, 50, 100 or 200;
        judged on the last completed session's close, fires once per crossing; the reply's `now` says
        where the close stands, or why it can't be judged yet).
        Fires at most once per trading session; shown in the UI and the daily brief (no push)."""
        return argus.alerts.create(symbol, kind, threshold, note, actor="mcp")

    @mcp.tool(annotations=WRITE)
    @_tool
    def disable_alert(alert_id: int, enable: bool = False) -> dict:
        """Turn an alert off (or back on with enable=True)."""
        return argus.alerts.set_active(alert_id, enable, actor="mcp")

    @mcp.tool(annotations=WRITE)
    @_tool
    def add_note(symbol: str, text: str, kind: str = "note", review_on: str | None = None) -> dict:
        """Save a note on a symbol. kind: thesis (why the user owns it / what would change their
        mind) or note. review_on: YYYY-MM-DD to surface it in the daily brief for re-checking."""
        return argus.notes.add(symbol, text, kind, date.fromisoformat(review_on) if review_on else None, actor="mcp")

    @mcp.tool(annotations=WRITE)
    @_tool
    def update_note(note_id: int, text: str | None = None, review_on: str | None = None,
                    clear_review: bool = False, archived: bool | None = None) -> dict:
        """Edit a note's text, move or clear its review date, or archive it."""
        return argus.notes.update(note_id, text, date.fromisoformat(review_on) if review_on else None,
                                  clear_review, archived, actor="mcp")

    @mcp.tool(annotations=WRITE)
    @_tool
    def set_targets(portfolio: str, level: str, weights: dict[str, float], dry_run: bool = True) -> dict:
        """Replace the portfolio's target weights at one level: symbol ({"NVDA": 15, "VOO": 30, ...})
        or sector ({"Technology": 40, "Healthcare": 10, ...}; use the sector names from get_exposure).
        Percents; should sum to 100. dry_run (default) returns the resulting drift without saving."""
        return argus.set_targets(portfolio, level, weights, dry_run, actor="mcp")

    @mcp.tool(annotations=WRITE)
    @_tool
    def create_portfolio(name: str, benchmark: str = "SPY") -> dict:
        """Create an empty portfolio with a benchmark for performance comparison."""
        return argus.portfolios.create_portfolio(name, benchmark, actor="mcp")

    @mcp.tool(annotations=WRITE)
    @_tool
    def share_portfolio(portfolio: str, username: str, unshare: bool = False) -> dict:
        """Let another Argus account see one of your portfolios, read-only (unshare=True stops it).
        They can view positions, performance and analysis, but not change anything."""
        if unshare:
            return argus.portfolios.unshare(portfolio, username, actor="mcp")
        return argus.portfolios.share(portfolio, username, actor="mcp")

    # -- resources & prompts ---------------------------------------------------
    @mcp.resource("portfolio://{name}/summary", mime_type="application/json")
    def portfolio_resource(name: str) -> dict:
        """Current positions and totals for a portfolio."""
        return _round(argus.portfolio(name, True, False, quotes_now()))

    @mcp.prompt()
    def daily_brief(portfolio: str) -> str:
        """Pre-market or post-close brief for a portfolio."""
        return (f"Write my daily brief for the '{portfolio}' portfolio using Argus. Call get_daily_brief_data "
                f"(portfolio='{portfolio}') once. Structure: 1) one-line headline (value, day P&L vs benchmark); "
                "2) what moved most and why, using only the returned headlines; 3) earnings and dividends coming "
                "up, with timing (before open / after close) and any recent beats or misses; 4) alerts that fired; "
                "5) theses due for review, quoting my thesis; 6) watchlist movers and earnings. Keep it under 250 "
                "words, use numbers from the data, and skip empty sections. No buy/sell recommendations.")

    @mcp.prompt()
    def position_review(portfolio: str, symbol: str) -> str:
        """Review one holding: position, valuation, trend and recent financials."""
        return (f"Review my {symbol} position in the '{portfolio}' portfolio using Argus. Call get_portfolio "
                f"(include_lots=true) for my shares and cost, get_price_history for {symbol} over 1y with "
                "sma50, sma200 and rsi14, get_fundamentals, and get_financials (quarterly). Summarize: my P&L "
                "and weight, trend vs moving averages, valuation vs its growth, and the last 4 quarters. "
                "Be factual; note where data is missing. Don't give buy/sell instructions.")

    return mcp


def run_stdio(account: int | str = access.DEFAULT) -> None:
    create_mcp(default_account=account).run("stdio")
