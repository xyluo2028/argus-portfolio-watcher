"""`argus` command line. Human tables by default; `--json` gives a stable envelope for agents:

    {"ok": true, "data": ...}   or   {"ok": false, "error": {"code", "message", "hint"}}
"""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Annotated, Callable

import typer
from rich import box
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from argus.errors import ArgusError
from argus.market_calendar import NY, parse_ny_datetime
from argus.symbols import normalize_symbol

app = typer.Typer(help="Argus: portfolio monitor for US stocks & ETFs.", no_args_is_help=True,
                  pretty_exceptions_enable=False)
portfolio_app = typer.Typer(help="Create, list and show portfolios.", no_args_is_help=True)
txn_app = typer.Typer(help="Record and inspect transactions.", no_args_is_help=True)
import_app = typer.Typer(help="Import holdings from other tools.", no_args_is_help=True)
alert_app = typer.Typer(help="Price, move, moving-average, valuation, cost and earnings alerts.", no_args_is_help=True)
note_app = typer.Typer(help="Thesis and notes per symbol, with review dates.", no_args_is_help=True)
snapshot_app = typer.Typer(help="Back up your records to a file, or restore them on another machine.",
                           no_args_is_help=True)
app.add_typer(portfolio_app, name="portfolio")
app.add_typer(txn_app, name="txn")
app.add_typer(import_app, name="import")
app.add_typer(alert_app, name="alert")
app.add_typer(note_app, name="note")
user_app = typer.Typer(help="Accounts that sign in to the web UI, API and MCP (a bot is an account too).",
                       no_args_is_help=True)
key_app = typer.Typer(help="API keys: how bots, scripts and MCP clients sign in.", no_args_is_help=True)
app.add_typer(snapshot_app, name="snapshot")
app.add_typer(user_app, name="user")
app.add_typer(key_app, name="key")

console = Console()
JsonOpt = Annotated[bool, typer.Option("--json", help="Machine-readable JSON output.")]
DryRunOpt = Annotated[bool, typer.Option("--dry-run", help="Validate and preview; write nothing.")]


_as_user: str | None = None  # --as


@app.callback()
def main(as_user: Annotated[str | None, typer.Option(
        "--as", help="Act as this account (default: the oldest one). Each account has its own portfolios, "
                     "watchlists, alerts and notes.")] = None):
    global _as_user
    _as_user = as_user


def _argus():
    from argus import access
    from argus.app import Argus  # deferred: keeps `--help` fast

    a = Argus()
    # The CLI reads the database file directly, so it can act as anyone; it acts as the oldest account
    # (the one ARGUS_TOKEN acts as) unless told otherwise.
    access.enter(a.accounts.get(_as_user)["id"] if _as_user else access.DEFAULT)
    return a


def _run(as_json: bool, fn: Callable[[], dict | list], render: Callable[[dict | list], None] | None = None):
    try:
        data = fn()
    except ArgusError as e:
        if as_json:
            print(json.dumps({"ok": False, "error": e.to_dict()}))
        else:
            console.print(f"[red]Error ({e.code}):[/red] {e.message}")
            if e.hint:
                console.print(f"[dim]Hint: {e.hint}[/dim]")
        raise typer.Exit(1)
    if as_json:
        print(json.dumps({"ok": True, "data": data}, default=str))
    elif render:
        render(data)
    else:
        console.print_json(json.dumps(data, default=str))


# -- formatting helpers --------------------------------------------------------
def _money(v, signed=False) -> str:
    if v is None:
        return "-"
    return f"{v:+,.2f}" if signed else f"{v:,.2f}"


def _pct(v) -> str:
    return "-" if v is None else f"{v:+.2f}%"


def _color(v) -> str:
    if v is None:
        return "white"
    return "green" if v > 0 else "red" if v < 0 else "white"


def _cell(v, text: str) -> str:
    return f"[{_color(v)}]{text}[/{_color(v)}]"


@app.command()
def serve(port: Annotated[int | None, typer.Option(help="Default: ARGUS_PORT or 8787")] = None,
          host: Annotated[str | None, typer.Option(help="Default: ARGUS_HOST or 127.0.0.1")] = None):
    """Run the web UI, JSON API and live price stream (http://localhost:8787)."""
    from argus.api.server import serve as run_server
    from argus.config import load_settings

    try:
        run_server(port or load_settings().port, host)
    except ArgusError as e:
        console.print(f"[red]Error ({e.code}):[/red] {e.message}")
        if e.hint:
            console.print(f"[dim]Hint: {e.hint}[/dim]")
        raise typer.Exit(1)


@app.command("mcp")
def mcp_cmd():
    """Run the MCP server over stdio (for Claude Desktop / Claude Code), as the oldest account or --as."""
    from argus import access
    from argus.mcp_server import run_stdio

    if _as_user is None:
        run_stdio(access.DEFAULT)
        return
    try:
        account = _argus().accounts.get(_as_user)["id"]
    except ArgusError as e:
        console.print(f"[red]Error ({e.code}):[/red] {e.message}")
        raise typer.Exit(1)
    run_stdio(account)


# -- market ---------------------------------------------------------------------
@app.command("market-status")
def market_status_cmd(as_json: JsonOpt = False):
    """Current NYSE session (pre / regular / post / closed) and next open/close."""
    def render(d):
        console.print(f"Session: [bold]{d['session']}[/bold]  (trading day: {d['is_trading_day']}, "
                      f"half day: {d['is_half_day']})")
        console.print(f"Last close: {_ny(d['last_close'])}   Next open: {_ny(d['next_open'])}")
    _run(as_json, lambda: _argus().market_status(), render)


def _ny(iso: str) -> str:
    return datetime.fromisoformat(iso).astimezone(NY).strftime("%a %b %d %H:%M ET")


@app.command()
def quotes(symbols: Annotated[list[str], typer.Argument(help="Tickers, e.g. NVDA MSFT")], as_json: JsonOpt = False):
    """Latest quotes (cached for 15s; settled closes are reused while the market is closed)."""
    def render(d):
        ext = any(q.get("ext_price") is not None for q in d["quotes"])
        t = Table("Symbol", "Price", "Chg", "Chg %", *(["Pre/After", "Ext %"] if ext else []), "As of (ET)", "Source")
        for q in d["quotes"]:
            extra = []
            if ext:
                tag = {"pre": "pre", "post": "after"}.get(q.get("ext_session") or "", "")
                extra = [f"{_money(q['ext_price'])} {tag}" if q.get("ext_price") is not None else "",
                         _cell(q.get("ext_change_pct"), _pct(q.get("ext_change_pct"))) if q.get("ext_price") is not None else ""]
            t.add_row(q["symbol"], _money(q["price"]), _cell(q["change"], _money(q["change"], True)),
                      _cell(q["change_pct"], _pct(q["change_pct"])), *extra, _ny(q["as_of"]), q["source"])
        console.print(t)
        for sym, err in d["errors"].items():
            console.print(f"[yellow]{sym}: {err}[/yellow]")
    _run(as_json, lambda: _argus().quotes(symbols), render)


@app.command()
def history(symbol: str, period: str = "1y", interval: str = "1d",
            indicators: Annotated[str | None, typer.Option(help="e.g. sma50,sma200,rsi14,macd,bb20")] = None,
            as_json: JsonOpt = False):
    """OHLCV bars (daily bars are cached locally)."""
    def render(d):
        bars = d["bars"]
        console.print(f"{d['symbol']} {d['period']} {d['interval']}: {len(bars)} bars")
        t = Table("Date", "Open", "High", "Low", "Close", "Volume")
        for b in bars[-10:]:
            # A provisional bar (from the quote while Yahoo's is late) has no volume.
            t.add_row(b["ts"][:10] + (" (provisional)" if b.get("provisional") else ""), _money(b["o"]),
                      _money(b["h"]), _money(b["l"]), _money(b["c"]), "" if b["v"] is None else f"{b['v']:,.0f}")
        console.print(t)
    specs = [x for x in indicators.split(",") if x.strip()] if indicators else None
    _run(as_json, lambda: _argus().history(symbol, period, interval, specs), render)


@app.command()
def fundamentals(symbol: str,
                 fields: Annotated[str | None, typer.Option(help="Comma-separated subset, e.g. pe_ttm,pb")] = None,
                 refresh: Annotated[bool, typer.Option(help="Ignore the 24h cache.")] = False,
                 as_json: JsonOpt = False):
    """Valuation and profitability metrics (Finnhub first, Yahoo fills gaps)."""
    def render(d):
        t = Table("Metric", "Value", "Source", title=f"{d['symbol']} (as of {d['as_of'][:16]})")
        for k, v in d["metrics"].items():
            t.add_row(k, "-" if v is None else f"{v:,.4g}" if abs(v) < 1e6 else f"{v:,.0f}", d["sources"].get(k, ""))
        console.print(t)
    field_list = [f.strip() for f in fields.split(",")] if fields else None
    # Through Argus.fundamentals, like the API and MCP: it fetches the quote P/E is worked out from.
    _run(as_json, lambda: _argus().fundamentals(symbol, field_list, refresh), render)


@app.command()
def financials(symbol: str, period: str = "quarterly", limit: int = 8, as_json: JsonOpt = False):
    """Reported financials from SEC EDGAR (revenue, margins, EPS, cash flow)."""
    def render(d):
        cols = ["revenue", "gross_margin_pct", "operating_margin_pct", "net_income", "eps_diluted", "free_cash_flow"]
        t = Table("Period end", *cols, title=f"{d.get('company')} ({d['period']}, {d['units'].get('revenue', '')})")
        for p in d["periods"]:
            t.add_row(p["period_end"], *[_fmt_big(p.get(c)) for c in cols])
        console.print(t)
    _run(as_json, lambda: _argus().market.get_financials(normalize_symbol(symbol), period, limit), render)


def _fmt_big(v) -> str:
    if v is None:
        return "-"
    if abs(v) >= 1e9:
        return f"{v / 1e9:,.2f}B"
    if abs(v) >= 1e6:
        return f"{v / 1e6:,.1f}M"
    return f"{v:,.2f}"


@app.command()
def search(query: str, limit: int = 10, as_json: JsonOpt = False):
    """Find US symbols by ticker or name."""
    def render(rows):
        t = Table("Symbol", "Name", "Type")
        for r in rows:
            t.add_row(r["symbol"], r["name"] or "", r["type"] or "")
        console.print(t)
    _run(as_json, lambda: _argus().search(query, limit), render)


# -- portfolios -------------------------------------------------------------------
@portfolio_app.command("list")
def portfolio_list(as_json: JsonOpt = False):
    def render(rows):
        t = Table("ID", "Name", "Benchmark", "Sharing")
        for r in rows:
            sharing = (f"shared by {r['owner']} (read-only)" if r.get("shared")
                       else ("with " + ", ".join(r["shared_with"]) if r.get("shared_with") else ""))
            t.add_row(str(r["id"]), r["name"], r["benchmark"], sharing, style="dim" if r.get("shared") else "")
        console.print(t)
    _run(as_json, lambda: _argus().portfolios.list_portfolios(), render)


@portfolio_app.command("share")
def portfolio_share(ref: Annotated[str, typer.Argument(help="Portfolio name or id")],
                    with_: Annotated[str, typer.Option("--with", help="Account to share it with")],
                    as_json: JsonOpt = False):
    """Let another account see a portfolio, read-only. (A bot's: argus --as <bot> portfolio share ...)"""
    _run(as_json, lambda: _argus().portfolios.share(ref, with_),
         lambda d: console.print(f"[bold]{d['portfolio']}[/bold] is shared with: {', '.join(d['shared_with'])}"))


@portfolio_app.command("unshare")
def portfolio_unshare(ref: Annotated[str, typer.Argument(help="Portfolio name or id")],
                      with_: Annotated[str, typer.Option("--with", help="Account to stop sharing it with")],
                      as_json: JsonOpt = False):
    _run(as_json, lambda: _argus().portfolios.unshare(ref, with_),
         lambda d: console.print(f"[bold]{d['portfolio']}[/bold] is shared with: "
                                 f"{', '.join(d['shared_with']) or 'nobody'}"))


@portfolio_app.command("create")
def portfolio_create(name: str, benchmark: str = "SPY", as_json: JsonOpt = False):
    _run(as_json, lambda: _argus().portfolios.create_portfolio(name, benchmark),
         lambda d: console.print(f"Created portfolio [bold]{d['name']}[/bold] (id {d['id']}, benchmark {d['benchmark']})"))


@portfolio_app.command("delete")
def portfolio_delete(ref: Annotated[str, typer.Argument(help="Portfolio name or id")],
                     yes: Annotated[bool, typer.Option("--yes", help="Skip the type-the-name prompt")] = False,
                     dry_run: DryRunOpt = False,
                     as_json: JsonOpt = False):
    """Permanently delete a portfolio with its transactions, targets and history (backed up first)."""
    def counts(d):
        c = d["counts"]
        return (f"{c['transactions']} transactions ({c['open_positions']} open positions), {c['targets']} targets, "
                f"{c['nav_days']} days of history")

    def go():
        a = _argus()
        name = a.portfolios.get_portfolio(ref).name
        if not dry_run and not yes:
            if as_json:
                raise ArgusError("INVALID_ARG", "Deleting needs --yes with --json.")
            console.print(f"[bold]{name}[/bold]: {counts(a.delete_portfolio(name))}")
            if typer.prompt(f"This permanently deletes it. Type {name} to confirm", default="") != name:
                raise ArgusError("INVALID_ARG", "Not deleted: the name didn't match.")
        return a.delete_portfolio(name, confirm=name, dry_run=dry_run, actor="cli")

    def render(d):
        if d["dry_run"]:
            console.print(f"Would delete [bold]{d['portfolio']['name']}[/bold]: {counts(d)}")
        else:
            console.print(f"[red]Deleted {d['portfolio']['name']}[/red]: {counts(d)}\nBackup: {d['backup']}")
    _run(as_json, go, render)


@portfolio_app.command("show")
def portfolio_show(ref: Annotated[str, typer.Argument(help="Portfolio name or id")],
                   no_quotes: Annotated[bool, typer.Option("--no-quotes", help="Skip market data.")] = False,
                   lots: Annotated[bool, typer.Option("--lots", help="Include open lots.")] = False,
                   as_json: JsonOpt = False):
    """Positions with live price, weight, day and unrealized P&L."""
    _run(as_json, lambda: _argus().portfolio(ref, with_quotes=not no_quotes, include_lots=lots), _render_portfolio)


def _short(v, signed=False) -> str:
    """Compact money: cents below 100, whole dollars above (fits 80 columns)."""
    if v is None:
        return "-"
    fmt = ("{:+,.2f}" if signed else "{:,.2f}") if abs(v) < 100 else ("{:+,.0f}" if signed else "{:,.0f}")
    return fmt.format(v)


def _short_pct(v) -> str:
    return "-" if v is None else f"{v:+.1f}%"


def _render_portfolio(d):
    tot, mkt = d["totals"], d["market"]
    t = Table(title=f"{d['portfolio']['name']}  ·  market {mkt['session']}", box=box.SIMPLE_HEAD,
              pad_edge=False, padding=(0, 1), collapse_padding=True)
    for name in ("Sym", "Qty", "Avg", "Price", "Day%", "Day$", "Value", "Wt", "P&L", "P&L%"):
        t.add_column(name, justify="left" if name == "Sym" else "right", no_wrap=True)
    for r in d["positions"]:
        t.add_row(r["symbol"], f"{r['qty']:g}", _short(r["avg_cost"]), _short(r.get("price")),
                  _cell(r.get("change_pct"), _short_pct(r.get("change_pct"))),
                  _cell(r.get("day_pnl"), _short(r.get("day_pnl"), True) + ("*" if r.get("traded_in_session") else "")),
                  _short(r.get("market_value")),
                  "-" if r.get("weight_pct") is None else f"{r['weight_pct']:.1f}%",
                  _cell(r.get("unrealized_pnl"), _short(r.get("unrealized_pnl"), True)),
                  _cell(r.get("unrealized_pct"), _short_pct(r.get("unrealized_pct"))))
    console.print(t)
    if any(r.get("traded_in_session") for r in d["positions"]):
        console.print("[dim]* traded this session: Day$ runs from the fill for shares bought and to the fill for "
                      "shares sold, so it isn't qty x Day% (Day% is the stock's own move)[/dim]")
    console.print(f"Value [bold]{_money(tot['market_value'])}[/bold]  Cost {_money(tot['cost_basis'])}")
    console.print(f"Unrealized {_cell(tot['unrealized_pnl'], _money(tot['unrealized_pnl'], True))} "
                  f"({_pct(tot['unrealized_pct'])})  Day {_cell(tot['day_pnl'], _money(tot['day_pnl'], True))} "
                  f"({_pct(tot['day_pnl_pct'])})  Realized {_money(tot['realized_pnl'], True)}")
    if d.get("quote_errors"):
        console.print(f"[yellow]No quote for: {', '.join(d['quote_errors'])}[/yellow]")
    for w in d.get("split_warnings") or []:
        console.print(f"[yellow]{escape(w['message'])}[/yellow] Record it: {escape(w['record'])}")


@portfolio_app.command("performance")
def portfolio_performance(ref: str, range_: Annotated[str, typer.Option("--range", help="1mo | 3mo | ytd | 1y | all")] = "all",
                          as_json: JsonOpt = False):
    """Time-weighted return vs the benchmark, drawdown and volatility."""
    def render(d):
        s = d["summary"]
        if not s:
            console.print("No transactions yet.")
            return
        console.print(f"[bold]{d['portfolio']}[/bold] {s['start']} → {s['end']} ({s['sessions']} sessions)")
        console.print(f"Return (TWR) {_cell(s['twr_pct'], _pct(s['twr_pct']))}   {d['benchmark']} "
                      f"{_cell(s['benchmark_pct'], _pct(s['benchmark_pct']))}   Excess "
                      f"{_cell(s['excess_pct'], _pct(s['excess_pct']))}")
        vol = "-" if s["volatility_pct"] is None else f"{s['volatility_pct']:.1f}%"
        sharpe = "-" if s["sharpe"] is None else f"{s['sharpe']:.2f}"
        window = f"({s['risk_note']})" if s.get("risk_note") else f"over {s['risk_sessions']} sessions"
        console.print(f"Max drawdown {_pct(s['max_drawdown_pct'])}   Volatility (ann.) {vol}   "
                      f"Sharpe (rf=0) {sharpe}  {window}")
    _run(as_json, lambda: _argus().performance(ref, range_), render)


@app.command()
def brief(portfolio: str, no_news: Annotated[bool, typer.Option("--no-news")] = False, as_json: JsonOpt = False):
    """Facts for a daily brief: movers, events, fired alerts, theses due (JSON is the useful form)."""
    def render(b):
        t = b["totals"]
        console.print(f"[bold]{b['portfolio']}[/bold] {_money(t['market_value'])}  day "
                      f"{_cell(t['day_pnl'], _money(t['day_pnl'], True))} ({_pct(t['day_pnl_pct'])})  "
                      f"{b['benchmark']['symbol']} {_pct(b['benchmark']['change_pct'])}")
        movers = ", ".join(f"{m['symbol']} {_pct(m['change_pct'])}" for m in b["top_gainers"][:3] + b["top_losers"][:3])
        console.print(f"Movers: {movers}")
        for line in b.get("macro", {}).get("lines", []):
            console.print(f"Macro: {line}")
        for e in b["earnings_upcoming"]:
            console.print(f"Earnings {e['date']} {e.get('hour') or ''} {e['symbol']}{_awaiting(e)}")
        for e in b["watchlist_earnings"]["upcoming"]:
            console.print(f"Watchlist earnings {e['date']} {e.get('hour') or ''} {e['symbol']} ({', '.join(e['lists'])}){_awaiting(e)}")
        for a in b["alerts_fired"]:
            where = "" if a.get("held", True) else (f" (not held; {', '.join(a['lists'])})" if a.get("lists")
                                                    else " (not held)")
            console.print(f"[yellow]Alert[/yellow] {a['message']}{where}")
        for n in b["theses_due"]:
            older = f" +{n['older']} older" if n["older"] else ""
            console.print(f"Review {n['symbol']}{'' if n['held'] else ' (sold)' if n.get('closed_position') else ' (not held)'} ({n['when'].replace('_', ' ')} "
                          f"{n['review_on']}{older}): {n['text'][:80]}")
    _run(as_json, lambda: _argus().daily_brief(portfolio, news=not no_news), render)


def _awaiting(e: dict) -> str:
    return " (date passed, result not in yet)" if e.get("status") == "awaiting" else ""


@app.command()
def events(days: int = 14, as_json: JsonOpt = False):
    """Upcoming earnings and dividend dates for holdings and watchlist."""
    def render(d):
        t = Table("Date", "Symbol", "Event", "When", "EPS est.", "Held")
        for e in d["upcoming"]:
            kind = e["kind"].replace("_", " ") + (" (est.)" if e.get("estimated") else "") + _awaiting(e)
            t.add_row(e["date"], e["symbol"], kind, e.get("hour") or "",
                      "-" if e.get("epsEstimate") is None else f"{e['epsEstimate']:.2f}", "yes" if e["held"] else "")
        console.print(t)
        for line in d.get("macro", {}).get("lines", []):
            console.print(f"Macro: {line}")
    _run(as_json, lambda: _argus().upcoming_events(days_ahead=days), render)


@alert_app.command("add")
def alert_add(symbol: str, kind: str, threshold: float, note: str | None = None, as_json: JsonOpt = False):
    """e.g. `argus alert add NVDA day_move_pct 5`, `argus alert add AMD below_cost_pct 15`, or
    `argus alert add XLV close_below_sma 50` (a close below its 50-day average; 20, 50, 100 or 200)."""
    _run(as_json, lambda: _argus().alerts.create(symbol, kind, threshold, note),
         lambda a: console.print(f"Alert {a['id']}: {a['symbol']} — {a['label']}"
                                 + (f"\n{a['now']['text']}" if a.get("now") else "")))


@alert_app.command("list")
def alert_list(all_: Annotated[bool, typer.Option("--all")] = False, as_json: JsonOpt = False):
    def render(rows):
        t = Table("ID", "Symbol", "Rule", "Now", "Last fired", "Note")
        for a in rows:
            n = a.get("now") or {}
            now = ("" if not n else n["reason"] if "reason" in n else
                   f"{n['close']:,.2f} · " + ("at the level" if n["side"] == "at" else f"{abs(n['distance_pct'] or 0):.1f}% {n['side']}"))
            if (a.get("split") or {}).get("status") == "adjusted":
                now = " · ".join(filter(None, (now, a["split"]["text"])))
            t.add_row(str(a["id"]), a["symbol"], a["label"] + ("" if a["active"] else " (off)"), now,
                      (a.get("last_fired") or {}).get("session_date", ""), a["note"] or "")
        console.print(t)
    _run(as_json, lambda: _argus().alerts.list(all_), render)


@alert_app.command("off")
def alert_off(alert_id: int, as_json: JsonOpt = False):
    _run(as_json, lambda: _argus().alerts.set_active(alert_id, False), lambda a: console.print(f"Alert {a['id']} off"))


def _day(value: str | None) -> date | None:
    """A YYYY-MM-DD option as a date, or a clean INVALID_ARG error instead of a traceback."""
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ArgusError("INVALID_ARG", f"'{value}' is not a date; use YYYY-MM-DD.") from None


def _note_line(n: dict) -> str:
    return (f"[bold]{n['symbol']}[/bold] #{n['id']} {n['kind']}"
            + (f" (review {n['review_on']})" if n["review_on"] else "")
            + (" [dim](archived)[/dim]" if n["archived"] else "") + f": {escape(n['text'])}")


@note_app.command("add")
def note_add(symbol: str, text: str, thesis: Annotated[bool, typer.Option("--thesis")] = False,
             review_on: Annotated[str | None, typer.Option(help="YYYY-MM-DD")] = None, as_json: JsonOpt = False):
    _run(as_json, lambda: _argus().notes.add(symbol, text, "thesis" if thesis else "note", _day(review_on)),
         lambda n: console.print(f"Saved {n['kind']} {n['id']} on {n['symbol']}"))


@note_app.command("list")
def note_list(symbol: str | None = None,
              all_: Annotated[bool, typer.Option("--all", help="Include archived notes.")] = False,
              as_json: JsonOpt = False):
    """Your notes (archived ones only with --all)."""
    def render(rows):
        for n in rows:
            console.print(_note_line(n))
    _run(as_json, lambda: _argus().notes.list(symbol, all_), render)


@note_app.command("update")
def note_update(note_id: int,
                text: Annotated[str | None, typer.Option("--text", "--body", help="Replace the note's text.")] = None,
                review_on: Annotated[str | None, typer.Option(help="Move the review date (YYYY-MM-DD).")] = None,
                clear_review: Annotated[bool, typer.Option("--clear-review", help="Remove the review date.")] = False,
                archived: Annotated[bool | None, typer.Option("--archive/--unarchive",
                                                              help="Archive the note, or bring it back.")] = None,
                as_json: JsonOpt = False):
    """Edit a note (id from `note list`): e.g. `argus note update 7 --review-on 2026-12-15`."""
    def update():
        if text is None and review_on is None and not clear_review and archived is None:
            raise ArgusError("INVALID_ARG", "Nothing to change.",
                             "Pass --text, --review-on, --clear-review, --archive or --unarchive.")
        if review_on and clear_review:
            raise ArgusError("INVALID_ARG", "Use either --review-on or --clear-review, not both.")
        return _argus().notes.update(note_id, text, _day(review_on), clear_review, archived)
    _run(as_json, update, lambda n: console.print(_note_line(n)))


@note_app.command("archive")
def note_archive(note_id: int, as_json: JsonOpt = False):
    """Archive a note: it leaves `note list` and the brief (`note list --all` still shows it)."""
    _run(as_json, lambda: _argus().notes.update(note_id, archived=True),
         lambda n: console.print(f"Archived {n['kind']} {n['id']} on {n['symbol']}"))


@portfolio_app.command("exposure")
def portfolio_exposure(ref: str, as_json: JsonOpt = False):
    """Sector weights (direct and ETF look-through), concentration, top stock exposure."""
    def render(e):
        c = e["concentration"]
        console.print(f"[bold]{e['portfolio']}[/bold]  top-1 {c['top1_pct']:.1f}%  top-5 {c['top5_pct']:.1f}%  "
                      f"effective positions {c['effective_positions']:.1f} of {c['positions']}")
        t = Table("Sector (look-through)", "Weight")
        for r in e["by_sector_lookthrough"]:
            t.add_row(r["key"], f"{r['weight_pct']:.1f}%")
        console.print(t)
    _run(as_json, lambda: _argus().exposure(ref), render)


@portfolio_app.command("drift")
def portfolio_drift(ref: str, level: str = "symbol", as_json: JsonOpt = False):
    """Current vs target weights; set targets with `argus portfolio targets`."""
    def render(d):
        t = Table("Key", "Weight", "Target", "Drift (pp)", "Trade to target")
        for r in d["rows"]:
            if r["target_pct"] is None:
                continue
            t.add_row(r["key"], f"{r['weight_pct']:.1f}%", f"{r['target_pct']:.1f}%",
                      _cell(r["drift_pp"], f"{r['drift_pp']:+.1f}"), _money(r["trade_to_target"], True))
        console.print(t)
        console.print(f"Untargeted: {d['untargeted_pct']:.1f}%  " + " ".join(d["warnings"]))
    _run(as_json, lambda: _argus().drift(ref, level), render)


@portfolio_app.command("targets")
def portfolio_targets(ref: str, level: str, weights: Annotated[list[str], typer.Argument(help="KEY=PCT, e.g. NVDA=15 VOO=30")],
                      dry_run: DryRunOpt = False, as_json: JsonOpt = False):
    """Replace target weights at a level (symbol | sector)."""
    def go():
        parsed = {}
        for w in weights:
            k, _, v = w.rpartition("=")
            if not k:
                raise ArgusError("INVALID_ARG", f"'{w}' should look like KEY=PCT.")
            parsed[k] = float(v)
        return _argus().set_targets(ref, level, parsed, dry_run)
    _run(as_json, go, lambda d: console.print(("Preview: " if d["dry_run"] else "Saved. ") +
                                              f"targets sum {d['targets_sum_pct']:.1f}% " + " ".join(d["warnings"])))


# -- transactions -----------------------------------------------------------------
@txn_app.command("add")
def txn_add(portfolio: str,
            type: Annotated[str, typer.Argument(help="BUY | SELL | OPENING | DIVIDEND | SPLIT | FEE")],
            symbol: str,
            qty: Annotated[float, typer.Option(help="Shares (SPLIT: new shares per old share)")] = 0.0,
            price: Annotated[float, typer.Option(help="Per-share price")] = 0.0,
            fee: float = 0.0,
            amount: Annotated[float, typer.Option(help="Cash amount for DIVIDEND / FEE")] = 0.0,
            when: Annotated[str | None, typer.Option("--date", help="YYYY-MM-DD[THH:MM] New York time; default now")] = None,
            note: str | None = None,
            idempotency_key: Annotated[str | None, typer.Option("--id", help="Idempotency key; retries are no-ops")] = None,
            dry_run: DryRunOpt = False,
            as_json: JsonOpt = False):
    """Record a transaction. Positions are re-derived and checked (e.g. you can't sell more than you hold)."""
    from argus.services.portfolio import TxnInput

    def go():
        item = TxnInput(type=type, symbol=symbol, ts=parse_ny_datetime(when), qty=qty, price=price, fee=fee,
                        amount=amount, note=note, external_id=idempotency_key)
        return _argus().add_transactions(portfolio, [item], source="cli", dry_run=dry_run)

    def render(d):
        for p in d["positions"]:
            b, a = p["before"], p["after"]
            console.print(f"{a['symbol']}: {b['qty']:g} → {a['qty']:g} sh, avg cost {_money(b['avg_cost'])} → "
                          f"{_money(a['avg_cost'])}, realized {_money(a['realized_pnl'], True)}")
        if d["skipped_existing"]:
            console.print("[yellow]Already recorded (same --id); nothing written.[/yellow]")
        elif d["dry_run"]:
            console.print("[cyan]Dry run: nothing written.[/cyan]")
        else:
            console.print(f"[green]Saved txn {', '.join(map(str, d['inserted_ids']))}[/green]")
        for c in d.get("closed_positions", []):
            if c["alerts_deactivated"]:
                verb = "Would switch off" if d["dry_run"] else "Switched off"
                console.print(f"{c['symbol']} position closed: {verb} alert(s) "
                              f"{', '.join(map(str, c['alerts_deactivated']))}")
    _run(as_json, go, render)


@txn_app.command("list")
def txn_list(portfolio: str, symbol: str | None = None,
             all_: Annotated[bool, typer.Option("--all", help="Include deleted")] = False, as_json: JsonOpt = False):
    def render(rows):
        t = Table("ID", "Date", "Type", "Symbol", "Qty", "Price", "Fee/Amt", "Source", "Note")
        for r in rows:
            style = "strike dim" if r["deleted"] else ""
            t.add_row(str(r["id"]), r["ts"][:10], r["type"], r["symbol"], f"{r['qty']:g}", _money(r["price"]),
                      _money(r["amount"] or r["fee"]), r["source"], r["note"] or "", style=style)
        console.print(t)
    _run(as_json, lambda: _argus().portfolios.list_transactions(portfolio, symbol, all_), render)


@txn_app.command("edit")
def txn_edit(txn_id: int,
             qty: Annotated[float | None, typer.Option(help="New share count")] = None,
             price: Annotated[float | None, typer.Option(help="New per-share price")] = None,
             fee: float | None = None,
             when: Annotated[str | None, typer.Option("--date", help="YYYY-MM-DD[THH:MM] New York time")] = None,
             note: str | None = None,
             dry_run: DryRunOpt = False,
             as_json: JsonOpt = False):
    """Correct a transaction (the old row is soft-deleted and a fixed copy saved)."""
    def go():
        return _argus().portfolios.edit_transaction(txn_id, qty, price, fee, parse_ny_datetime(when) if when else None,
                                                    note, source="cli", dry_run=dry_run)

    def render(d):
        b, a = d["position"]["before"], d["position"]["after"]
        console.print(f"{a['symbol']}: {b['qty']:g} → {a['qty']:g} sh, avg cost {_money(b['avg_cost'])} → "
                      f"{_money(a['avg_cost'])}")
        console.print("[cyan]Dry run: nothing written.[/cyan]" if d["dry_run"]
                      else f"[green]Replaced txn {txn_id} with {d['after']['id']}[/green]")
    _run(as_json, go, render)


@txn_app.command("delete")
def txn_delete(txn_id: int, dry_run: DryRunOpt = False, as_json: JsonOpt = False):
    """Soft-delete a transaction (kept in the audit log)."""
    _run(as_json, lambda: _argus().portfolios.delete_transaction(txn_id, dry_run=dry_run),
         lambda d: console.print(("Would delete" if d["dry_run"] else "Deleted") + f" txn {d['deleted']['id']}"))


# -- snapshot -----------------------------------------------------------------------
def _counts_line(counts: dict[str, int]) -> str:
    return ", ".join(f"{n} {t}" for t, n in counts.items() if n) or "no records"


@snapshot_app.command("dump")
def snapshot_dump(file: Annotated[Path | None, typer.Argument(
                      help="Default: data/snapshots/argus-snapshot-YYYYMMDD-HHMMSS.json")] = None,
                  as_json: JsonOpt = False):
    """Write every account's portfolios, transactions, watchlists, notes, alerts and targets (and the
    accounts) to one JSON file."""
    def go():
        a = _argus()
        path = file or a.settings.data_dir / "snapshots" / f"argus-snapshot-{datetime.now():%Y%m%d-%H%M%S}.json"
        return a.snapshots.dump(path)
    _run(as_json, go, lambda d: console.print(f"[green]Saved {d['file']}[/green]\n{_counts_line(d['counts'])}"))


@snapshot_app.command("load")
def snapshot_load(file: Path,
                  replace: Annotated[bool, typer.Option("--replace", help="Wipe existing records first")] = False,
                  dry_run: DryRunOpt = False,
                  as_json: JsonOpt = False):
    """Restore a snapshot into this instance (empty, or with --replace)."""
    def go():
        a = _argus()
        return a.snapshots.load(file, replace=replace, dry_run=dry_run, backup_dir=a.settings.data_dir / "snapshots")

    def render(d):
        console.print(f"{d['file']} (taken {d['created_at']}): {_counts_line(d['counts'])}")
        if d["will_remove"]:
            verb = "Replaces" if d["replace"] else "Blocked by existing records (use --replace):"
            console.print(f"[yellow]{verb} {_counts_line(d['will_remove'])}[/yellow]")
        if d.get("backup"):
            console.print(f"Previous records saved to {d['backup']}")
        console.print("[cyan]Dry run: nothing written.[/cyan]" if d["dry_run"] else "[green]Loaded.[/green]")
    _run(as_json, go, render)


@app.command("backup")
def backup_cmd(dest: Annotated[Path | None, typer.Option(help="Default: <data dir>/backups")] = None,
               keep: Annotated[int | None, typer.Option(help="Backup sets to keep; default ARGUS_BACKUP_KEEP or 14")] = None,
               as_json: JsonOpt = False):
    """Back up the database (consistent online copy) and a JSON snapshot; prune old sets."""
    from argus.services.backup import backup

    def go():
        a = _argus()
        return backup(a.settings.db_path, a.snapshots, dest or a.settings.data_dir / "backups",
                      a.settings.backup_keep if keep is None else keep)

    def render(d):
        console.print(f"[green]Backed up to {d['dir']}[/green] ({d['db_bytes'] / 1e6:.1f} MB database; "
                      f"{_counts_line(d['counts'])})")
        if d["removed"]:
            console.print(f"Removed {len(d['removed'])} old set(s); keeping {d['kept']}.")
    _run(as_json, go, render)


# -- import -------------------------------------------------------------------------
@import_app.command("investing")
def import_investing(file: Path,
                     portfolio: Annotated[str | None, typer.Option(help="Default: name from the file name")] = None,
                     opening_through: Annotated[str | None, typer.Option(
                         help="Lots dated on/before this YYYY-MM-DD are OPENING (owned before import)")] = None,
                     no_validate: Annotated[bool, typer.Option("--no-validate", help="Skip symbol checks (offline)")] = False,
                     dry_run: DryRunOpt = False,
                     as_json: JsonOpt = False):
    """Import an Investing.com Holdings CSV export (reads only lot fields)."""
    def go():
        cutoff = date.fromisoformat(opening_through) if opening_through else None
        return _argus().import_investing(file, portfolio, cutoff, dry_run=dry_run, validate_symbols=not no_validate)

    def render(d):
        console.print(f"[bold]{d['file']}[/bold] → portfolio [bold]{d['portfolio']}[/bold]"
                      + (" (new)" if d.get("creates_portfolio") else ""))
        console.print(f"{d['lots']} lots, {d['symbols']} symbols: {d['by_type']['OPENING']} OPENING, "
                      f"{d['by_type']['BUY']} BUY")
        for c in d["checks"]:
            mark = "[green]✓[/green]" if c["ok"] else "[red]✗[/red]"
            console.print(f"  {mark} {c['check']}: {c['detail']}")
        if d.get("warning"):
            console.print(f"[yellow]{d['warning']}[/yellow]")
        if d["status"] == "blocked":
            console.print("[red]Blocked: fix the failed checks first.[/red]")
        elif d["dry_run"]:
            console.print("[cyan]Dry run: nothing written. Re-run without --dry-run to import.[/cyan]")
        else:
            console.print(f"[green]Imported {d['inserted']} lots[/green]"
                          + (f", skipped {d['skipped_existing']} already imported" if d["skipped_existing"] else ""))
    _run(as_json, go, render)


# -- accounts -----------------------------------------------------------------------
PasswordOpt = Annotated[str | None, typer.Option(help="Default: asks (keeps it out of your shell history)")]


def _ask_password() -> str:
    return typer.prompt("Password", hide_input=True, confirmation_prompt=True)


@user_app.command("add")
def user_add(username: str,
             password: PasswordOpt = None,
             no_password: Annotated[bool, typer.Option("--no-password", help="API keys only; no web sign-in")] = False,
             as_json: JsonOpt = False):
    """Create an account. Once one exists, every request to `argus serve` must sign in."""
    if not no_password and password is None:
        password = _ask_password()

    def render(d):
        console.print(f"[green]Created account {d['username']}[/green] (id {d['id']})")
        if d["first"]:
            console.print("[yellow]This is the first account: from now on every request to `argus serve` must "
                          "sign in, and ARGUS_TOKEN (if set) acts as this account. Make it yours, not a bot's: "
                          "it takes over every portfolio, watchlist, alert and note recorded so far.[/yellow]")
        if not d["has_password"]:
            console.print(f"Make it a key: argus key create {d['username']} --name <what uses it>")
    _run(as_json, lambda: _argus().accounts.create(username, None if no_password else password), render)


@user_app.command("list")
def user_list(as_json: JsonOpt = False):
    def render(rows):
        t = Table("ID", "Username", "Web sign-in", "API keys", "Status", "Created")
        for r in rows:
            t.add_row(str(r["id"]), r["username"], "password" if r["has_password"] else "-", str(r["keys"]),
                      "[red]disabled[/red]" if r["disabled"] else "active", r["created_at"][:10])
        console.print(t)
    _run(as_json, lambda: _argus().accounts.list_accounts(), render)


@user_app.command("passwd")
def user_passwd(username: str, password: PasswordOpt = None, as_json: JsonOpt = False):
    """Set a new password; signs the account out of every browser."""
    password = password if password is not None else _ask_password()
    _run(as_json, lambda: _argus().accounts.set_password(username, password),
         lambda d: console.print(f"[green]Password set for {d['username']}[/green]; "
                                 f"ended {d['sessions_ended']} web session(s)."))


@user_app.command("disable")
def user_disable(username: str, as_json: JsonOpt = False):
    """Stop an account from signing in; its sessions and keys stop working until `enable`."""
    _run(as_json, lambda: _argus().accounts.set_disabled(username, True),
         lambda d: console.print(f"Disabled {d['username']}."))


@user_app.command("enable")
def user_enable(username: str, as_json: JsonOpt = False):
    _run(as_json, lambda: _argus().accounts.set_disabled(username, False),
         lambda d: console.print(f"Enabled {d['username']}."))


@key_app.command("create")
def key_create(username: str,
               name: Annotated[str, typer.Option(help="What will use it, e.g. 'sim-bot routine'")],
               expires_days: Annotated[int | None, typer.Option(help="Default: never expires")] = None,
               as_json: JsonOpt = False):
    """Make an API key for an account. It is shown once; Argus keeps only a hash."""
    def render(d):
        console.print(f"[green]API key {d['id']} for {d['username']}[/green] ({d['name']}"
                      + (f", expires {d['expires_at'][:10]}" if d["expires_at"] else "") + "):")
        console.print(d["key"], soft_wrap=True, highlight=False)
        console.print("[dim]Copy it now; it can't be shown again. Send it as 'Authorization: Bearer <key>'.[/dim]")
    _run(as_json, lambda: _argus().accounts.create_key(username, name, expires_days), render)


@key_app.command("list")
def key_list(username: Annotated[str | None, typer.Argument(help="Default: every account")] = None,
             all_: Annotated[bool, typer.Option("--all", help="Include revoked keys")] = False,
             as_json: JsonOpt = False):
    def render(rows):
        t = Table("ID", "Account", "Name", "Starts with", "Created", "Last used", "Expires", "Status")
        for r in rows:
            status = "revoked" if r["revoked_at"] else ("active" if r["active"] else "expired")
            t.add_row(str(r["id"]), r["username"], r["name"], r["prefix"] + "…", r["created_at"][:10],
                      (r["last_used_at"] or "-")[:16].replace("T", " "), (r["expires_at"] or "never")[:10],
                      status, style="dim" if status != "active" else "")
        console.print(t)
    _run(as_json, lambda: _argus().accounts.list_keys(username, include_revoked=all_), render)


@key_app.command("revoke")
def key_revoke(key_id: int, as_json: JsonOpt = False):
    """Revoke an API key for good (it stops working at once)."""
    _run(as_json, lambda: _argus().accounts.revoke_key(key_id),
         lambda d: console.print(f"Revoked key {d['id']} ({d['name']})."))
