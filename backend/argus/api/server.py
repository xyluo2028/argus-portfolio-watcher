"""FastAPI app: JSON API, server-sent events for live updates, and the built web UI.

Errors are returned as {"error": {"code", "message", "hint"}} with a matching HTTP status.
"""

from __future__ import annotations

import asyncio
import os
import time
import json
from contextlib import asynccontextmanager
from datetime import date, datetime
from pathlib import Path, PureWindowsPath

from fastapi import Body, FastAPI, Query, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel

from argus.api.auth import (COOKIE_MAX_AGE, OPEN, SESSION_COOKIE, TOKEN_COOKIE, Authenticator, AuthMiddleware,
                            LoginThrottle, credentials, token_ok)
from argus.app import EVENTS_DAYS_AHEAD, Argus
from argus.config import REPO_ROOT
from argus.errors import ArgusError
from argus.live import LiveHub
from argus.mcp_server import create_mcp
from argus.services.accounts import Principal
from argus.market_calendar import parse_ny_datetime
from argus.services.alerts import kinds_info
from argus.services.portfolio import TxnInput
from argus.symbols import normalize_symbol

UI_DIST = REPO_ROOT / "frontend" / "dist"
STREAM_MIN_INTERVAL_S = 1.0
KEEPALIVE_S = 15.0
LOGIN_FAIL_DELAY_S = 1.0  # slows guessing; the throttle caps it
SIGNUP_LIMIT, SIGNUP_WINDOW_S = 10, 3600.0  # accounts the sign-in page may create per hour

_STATUS = {"UNAUTHORIZED": 401, "FORBIDDEN": 403, "WRONG_PASSWORD": 403, "READ_ONLY": 403, "NOT_FOUND": 404,
           "ALREADY_EXISTS": 409,
           "TOO_MANY_ATTEMPTS": 429, "PROVIDER_ERROR": 502, "NOT_CONFIGURED": 503}


class PeersBody(BaseModel):
    peers: list[str] | None  # None resets to the suggested peers


class ValuationBody(BaseModel):
    inputs: dict | None  # None forgets the saved model


class ScreenBody(BaseModel):
    filters: dict[str, list[float | None]] = {}
    sort: str = "market_cap"
    descending: bool = True
    limit: int = 100
    include_otc: bool = False
    offset: int = 0
    symbols: list[str] | None = None


class ImportBody(BaseModel):
    filename: str
    content: str
    portfolio: str | None = None
    opening_through: str | None = None  # YYYY-MM-DD
    dry_run: bool = True


class TxnEditBody(BaseModel):
    qty: float | None = None
    price: float | None = None
    fee: float | None = None
    date: str | None = None  # YYYY-MM-DD[THH:MM] New York time; default unchanged
    note: str | None = None
    dry_run: bool = False


class TxnBody(BaseModel):
    type: str
    symbol: str
    qty: float = 0.0
    price: float = 0.0
    fee: float = 0.0
    amount: float = 0.0
    date: str | None = None  # YYYY-MM-DD[THH:MM] New York time; default now
    note: str | None = None
    idempotency_key: str | None = None
    dry_run: bool = False


class WatchBody(BaseModel):
    symbols: list[str]
    note: str | None = None


class AlertBody(BaseModel):
    symbol: str
    kind: str
    threshold: float
    note: str | None = None


class NoteBody(BaseModel):
    symbol: str
    text: str
    kind: str = "note"
    review_on: str | None = None


class NotePatch(BaseModel):
    text: str | None = None
    review_on: str | None = None
    clear_review: bool = False
    archived: bool | None = None


class TargetsBody(BaseModel):
    level: str
    weights: dict[str, float]
    dry_run: bool = True


class SimBody(BaseModel):
    trades: list[dict]


class LoginBody(BaseModel):
    username: str | None = None  # with password; without, `token` is the server token
    password: str | None = None
    token: str | None = None


class PasswordBody(BaseModel):
    current_password: str
    new_password: str


class SetupBody(BaseModel):
    username: str
    password: str
    token: str | None = None  # required when ARGUS_TOKEN is set (or send it as the cookie / Bearer)


class SignupBody(BaseModel):
    username: str
    password: str


class KeyBody(BaseModel):
    name: str
    expires_days: int | None = None


class PortfolioBody(BaseModel):
    name: str
    benchmark: str = "SPY"


def create_app(argus: Argus | None = None, start_hub: bool = True) -> FastAPI:
    argus = argus or Argus()
    hub = LiveHub(argus)
    # MCP over streamable HTTP at /mcp/, reading the same live quotes as the UI.
    mcp = create_mcp(argus, live_quotes=lambda: dict(hub.quotes))
    mcp_app = mcp.streamable_http_app(streamable_http_path="/")

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        async with mcp.session_manager.run():
            if start_hub:
                await hub.start()
            yield
            if start_hub:
                await hub.stop()

    app = FastAPI(title="Argus", lifespan=lifespan)
    settings = argus.settings
    auth = Authenticator(settings.token, argus.accounts)
    throttle = LoginThrottle()
    app.add_middleware(AuthMiddleware, auth=auth)
    # Only answer requests addressed to this machine (or a configured tunnel name): blocks DNS-rebinding
    # pages in the browser from reaching the portfolio through a hostile name that resolves to 127.0.0.1.
    # Added last, so it runs first.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "[::1]", *settings.allowed_hosts])
    app.state.argus = argus
    app.state.hub = hub

    @app.exception_handler(ArgusError)
    async def _argus_error(_: Request, e: ArgusError):
        return JSONResponse({"error": e.to_dict()}, status_code=_STATUS.get(e.code, 400))

    async def run(fn, *args, **kwargs):
        # Service calls hit SQLite and providers synchronously; keep the event loop free.
        return await asyncio.to_thread(fn, *args, **kwargs)

    def own_account(request: Request, signed_in: bool = False) -> Principal:
        """The caller's account. `signed_in`: refuse API keys, so a leaked key can't mint more keys
        or take over the password."""
        p: Principal = getattr(request.state, "principal", OPEN)
        if p.account_id is None:
            raise ArgusError("NO_ACCOUNT", "Not signed in with an account.",
                             hint="Create one on the server (`argus user add <name>`) and sign in with it.")
        if signed_in and p.via == "key":
            raise ArgusError("FORBIDDEN", "API keys can't manage keys or passwords.",
                             hint="Sign in in the web UI, or use `argus key` / `argus user passwd` on the server.")
        return p

    def actor(request: Request) -> str:
        """Who a change is recorded as: "api" for a Bearer key or token (bots, scripts), "ui" for the
        web UI's sign-in cookie. MCP and the CLI record their own ("mcp", "cli")."""
        return "api" if credentials({k.lower(): v for k, v in request.headers.items()})[0] else "ui"

    # -- market ----------------------------------------------------------------
    @app.get("/api/market-status")
    async def market_status():
        return hub.status

    @app.get("/api/quotes")
    async def quotes(symbols: str = Query(..., description="Comma-separated")):
        return await run(argus.quotes, [s for s in symbols.split(",") if s.strip()])

    @app.get("/api/screener")
    async def screener_status():
        return await run(argus.screener_status)

    @app.post("/api/screener")
    async def screen(body: ScreenBody):
        return await run(argus.screen_stocks, body.filters, body.sort, body.descending, body.limit, body.include_otc,
                         body.offset, body.symbols)

    @app.post("/api/screener/rebuild")
    async def rebuild_screener():
        return await run(argus.rebuild_screener)

    @app.get("/api/market-context")
    async def market_context():
        return await run(argus.market_context)

    @app.get("/api/market-news")
    async def market_news(limit: int = Query(10, ge=1, le=50)):
        return await run(argus.market_news, limit)

    @app.get("/api/research/{symbol}")
    async def research(symbol: str, refresh: bool = False):
        return await run(argus.research, symbol, dict(hub.quotes), refresh)

    @app.get("/api/returns/{symbol}")
    async def return_bases(symbol: str):
        return await run(argus.return_bases, symbol)

    @app.get("/api/history/{symbol}")
    async def history(symbol: str, period: str = "1y", interval: str = "1d", indicators: str | None = None):
        specs = [x for x in indicators.split(",") if x.strip()] if indicators else None
        return await run(argus.history, symbol, period, interval, specs)

    @app.get("/api/fundamental-series/{symbol}")
    async def fundamental_series(symbol: str, period: str = "1y"):
        return await run(argus.fundamental_series, symbol, period)

    @app.get("/api/valuation")
    async def valuation_models():
        return await run(argus.valuation_models)

    @app.get("/api/valuation/{symbol}")
    async def valuation(symbol: str):
        return await run(argus.valuation, symbol, dict(hub.quotes))

    @app.put("/api/valuation/{symbol}")
    async def save_valuation(request: Request, symbol: str, body: ValuationBody):
        return {"saved": await run(argus.save_valuation, symbol, body.inputs, actor(request))}

    @app.get("/api/profile/{symbol}")
    async def company_profile(symbol: str, refresh: bool = False):
        return await run(argus.company_profile, symbol, refresh)

    @app.get("/api/holdings/{symbol}")
    async def fund_holdings(symbol: str):
        return await run(argus.fund_holdings, symbol)

    @app.get("/api/peers/{symbol}")
    async def peers(symbol: str, metrics: bool = True):
        return await run(argus.peers, symbol, metrics)

    @app.put("/api/peers/{symbol}")
    async def set_peers(request: Request, symbol: str, body: PeersBody):
        await run(argus.set_peers, symbol, body.peers, actor(request))
        return await run(argus.peers, symbol)

    @app.get("/api/fundamentals/{symbol}")
    async def fundamentals(symbol: str, fields: str | None = None, refresh: bool = False):
        f = [x.strip() for x in fields.split(",")] if fields else None
        return await run(argus.fundamentals, symbol, f, refresh)

    @app.get("/api/earnings/{symbol}")
    async def earnings_history(symbol: str, limit: int = 8):
        return await run(argus.earnings_history, symbol, limit)

    @app.get("/api/financials/{symbol}")
    async def financials(symbol: str, period: str = "quarterly", limit: int = 8):
        return await run(argus.market.get_financials, normalize_symbol(symbol), period, limit)

    @app.get("/api/search")
    async def search(q: str, limit: int = 10):
        return await run(argus.search, q, limit)

    # -- portfolios ------------------------------------------------------------
    @app.get("/api/portfolios")
    async def portfolios():
        return await run(argus.portfolios.list_portfolios)

    @app.delete("/api/portfolios/{ref}")
    async def delete_portfolio(request: Request, ref: str, dry_run: bool = True, confirm: str | None = None):
        return await run(argus.delete_portfolio, ref, confirm, dry_run, actor(request))

    @app.post("/api/portfolios", status_code=201)
    async def create_portfolio(request: Request, body: PortfolioBody):
        return await run(argus.portfolios.create_portfolio, body.name, body.benchmark, actor(request))

    @app.get("/api/portfolios/{ref}/shares")
    async def portfolio_shares(ref: str):
        return await run(argus.portfolios.shares, ref)

    @app.put("/api/portfolios/{ref}/shares/{username}")
    async def share_portfolio(request: Request, ref: str, username: str):
        return await run(argus.portfolios.share, ref, username, actor(request))

    @app.delete("/api/portfolios/{ref}/shares/{username}")
    async def unshare_portfolio(request: Request, ref: str, username: str):
        return await run(argus.portfolios.unshare, ref, username, actor(request))

    @app.get("/api/portfolios/{ref}")
    async def portfolio(ref: str, lots: bool = False):
        return await run(argus.portfolio, ref, True, lots, hub.quotes)

    @app.get("/api/portfolios/{ref}/performance")
    async def performance(ref: str, range: str = "all"):  # noqa: A002 - query param name
        return await run(argus.performance, ref, range, dict(hub.quotes))

    @app.get("/api/portfolios/{ref}/transactions")
    async def transactions(ref: str, symbol: str | None = None, include_deleted: bool = False):
        return await run(argus.portfolios.list_transactions, ref, symbol, include_deleted)

    @app.post("/api/portfolios/{ref}/transactions")
    async def add_transaction(request: Request, ref: str, body: TxnBody):
        item = TxnInput(type=body.type, symbol=body.symbol, ts=parse_ny_datetime(body.date), qty=body.qty,
                        price=body.price, fee=body.fee, amount=body.amount, note=body.note,
                        external_id=body.idempotency_key)
        return await run(argus.add_transactions, ref, [item], actor(request), body.dry_run)

    @app.patch("/api/transactions/{txn_id}")
    async def edit_transaction(request: Request, txn_id: int, body: TxnEditBody):
        return await run(argus.portfolios.edit_transaction, txn_id, body.qty, body.price, body.fee,
                         parse_ny_datetime(body.date) if body.date else None, body.note, actor(request), body.dry_run)

    @app.delete("/api/transactions/{txn_id}")
    async def delete_transaction(request: Request, txn_id: int, dry_run: bool = False):
        return await run(argus.portfolios.delete_transaction, txn_id, actor(request), dry_run)

    # -- watchlist & compare ------------------------------------------------------
    @app.get("/api/watchlists")
    async def watchlists():
        return await run(argus.watchlists.list_watchlists)

    @app.get("/api/watchlists/{name}")
    async def watchlist(name: str):
        return await run(argus.watchlist, name, dict(hub.quotes))

    @app.post("/api/watchlists/{name}")
    async def watchlist_add(request: Request, name: str, body: WatchBody):
        return await run(argus.watchlists.add, body.symbols, body.note, name, actor(request))

    @app.delete("/api/watchlists/{name}/{symbol}")
    async def watchlist_remove(request: Request, name: str, symbol: str):
        return await run(argus.watchlists.remove, [symbol], name, actor(request))

    @app.get("/api/compare")
    async def compare(symbols: str, fields: str | None = None, full: bool = False):
        f = [x.strip() for x in fields.split(",")] if fields else None
        return await run(argus.compare, symbols.split(","), f, full)

    @app.get("/api/compare/history")
    async def compare_history(symbols: str, period: str = "1y"):
        return await run(argus.compare_history, symbols.split(","), period)

    # -- routines: brief, events, alerts, notes ------------------------------------
    @app.get("/api/brief/{ref}")
    async def brief(ref: str, news: bool = True):
        return await run(argus.daily_brief, ref, dict(hub.quotes), news)

    @app.get("/api/events")
    async def events(days_ahead: int = EVENTS_DAYS_AHEAD, days_back: int = 7, portfolio: str | None = None, symbol: str | None = None):
        return await run(argus.upcoming_events, days_ahead, days_back, True, [symbol] if symbol else None, portfolio)

    @app.get("/api/alerts")
    async def alerts(include_inactive: bool = False):
        since = date.fromisoformat(hub.status["last_session"])
        return {"alerts": await run(argus.alerts.list, include_inactive),
                "fired": await run(argus.alerts.fired, since),
                "kinds": kinds_info()}

    @app.post("/api/alerts", status_code=201)
    async def create_alert(request: Request, body: AlertBody):
        return await run(argus.alerts.create, body.symbol, body.kind, body.threshold, body.note, actor(request))

    @app.patch("/api/alerts/{alert_id}")
    async def toggle_alert(request: Request, alert_id: int, active: bool):
        return await run(argus.alerts.set_active, alert_id, active, actor(request))

    @app.get("/api/notes")
    async def notes(symbol: str | None = None, include_archived: bool = False):
        return await run(argus.notes.list, symbol, include_archived)

    @app.post("/api/notes", status_code=201)
    async def add_note(request: Request, body: NoteBody):
        review = date.fromisoformat(body.review_on) if body.review_on else None
        return await run(argus.notes.add, body.symbol, body.text, body.kind, review, actor(request))

    @app.patch("/api/notes/{note_id}")
    async def update_note(request: Request, note_id: int, body: NotePatch):
        review = date.fromisoformat(body.review_on) if body.review_on else None
        return await run(argus.notes.update, note_id, body.text, review, body.clear_review, body.archived, actor(request))

    # -- analysis -------------------------------------------------------------------
    @app.get("/api/watchlists/{name}/fundamentals")
    async def get_watchlist_fundamentals(name: str):
        return await run(argus.watchlist_fundamentals, name)

    @app.get("/api/watchlists/{name}/dividends")
    async def get_watchlist_dividends(name: str):
        return await run(argus.watchlist_dividends, name, dict(hub.quotes))

    @app.get("/api/watchlists/{name}/earnings")
    async def get_watchlist_earnings(name: str):
        return await run(argus.watchlist_earnings, name)

    @app.get("/api/portfolios/{ref}/fundamentals")
    async def get_portfolio_fundamentals(ref: str):
        return await run(argus.portfolio_fundamentals, ref)

    @app.get("/api/portfolios/{ref}/earnings")
    async def get_earnings(ref: str):
        return await run(argus.earnings_overview, ref)

    @app.get("/api/portfolios/{ref}/dividends")
    async def get_dividends(ref: str):
        return await run(argus.dividends, ref, dict(hub.quotes))

    @app.get("/api/portfolios/{ref}/risk")
    async def get_risk(ref: str):
        return await run(argus.risk, ref, dict(hub.quotes))

    @app.get("/api/portfolios/{ref}/exposure")
    async def get_exposure(ref: str):
        return await run(argus.exposure, ref, dict(hub.quotes))

    @app.get("/api/portfolios/{ref}/notes-due")
    async def get_notes_due(ref: str):
        return await run(argus.notes_due, ref)

    @app.get("/api/portfolios/{ref}/drift")
    async def get_drift(ref: str, level: str = "symbol", tolerance_pp: float = 2.0):
        return await run(argus.drift, ref, level, tolerance_pp, dict(hub.quotes))

    @app.put("/api/portfolios/{ref}/targets")
    async def put_targets(request: Request, ref: str, body: TargetsBody):
        return await run(argus.set_targets, ref, body.level, body.weights, body.dry_run, actor(request))

    @app.post("/api/portfolios/{ref}/simulate")
    async def simulate(ref: str, body: SimBody):
        return await run(argus.simulate_trades, ref, body.trades, dict(hub.quotes))

    # -- live stream -------------------------------------------------------------
    # Every open tab/device of one account on the same portfolio gets the same summary per hub update:
    # compute it once. Keyed by account too, since a name means each account's own portfolio.
    summaries: dict[tuple[int | None, str], tuple[tuple[int, int], dict]] = {}
    # Which prices each account's stream carries: its holdings, watchlists and benchmarks.
    visible: dict[int | None, tuple[tuple[int, int], set[str]]] = {}

    async def visible_symbols(account_id: int | None) -> set[str]:
        key = (argus.portfolios.revision, argus.watchlists.revision)
        hit = visible.get(account_id)
        if hit and hit[0] == key:
            return hit[1]
        syms = set(await run(argus.tracked_symbols))
        syms |= {p["benchmark"] for p in await run(argus.portfolios.list_portfolios)}
        visible[account_id] = (key, syms)
        return syms

    async def summary_at(account_id: int | None, portfolio: str, version: int) -> dict:
        key = (version, argus.portfolios.revision)  # new prices or a new trade both invalidate
        hit = summaries.get((account_id, portfolio))
        if hit and hit[0] == key:
            return hit[1]
        summary = await run(argus.portfolios.summary, portfolio, dict(hub.quotes))
        summaries[(account_id, portfolio)] = (key, summary)
        return summary

    @app.get("/api/stream")
    async def stream(request: Request, portfolio: str | None = None):
        """SSE: an `update` event at most once per second while prices change."""
        account_id = getattr(request.state, "principal", OPEN).account_id

        async def events():
            seen = -1
            while not await request.is_disconnected():
                version = await hub.wait_for_change(seen, KEEPALIVE_S)
                if version == seen:
                    yield ": keepalive\n\n"
                    continue
                seen = version
                syms = await visible_symbols(account_id)
                summary = None
                if portfolio:
                    try:
                        summary = await summary_at(account_id, portfolio, version)
                    except ArgusError as e:
                        summary = e
                if isinstance(summary, dict):  # a portfolio shared with you: its holdings' prices too
                    syms = syms | {r["symbol"] for r in summary["positions"]} | {summary["portfolio"]["benchmark"]}
                payload = hub.snapshot(account_id, syms)
                if isinstance(summary, dict):
                    payload["portfolio"] = summary
                elif summary is not None:
                    payload["portfolio_error"] = summary.to_dict()
                yield f"event: update\ndata: {json.dumps(payload, default=str)}\n\n"
                await asyncio.sleep(STREAM_MIN_INTERVAL_S)

        return StreamingResponse(events(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    # -- import --------------------------------------------------------------------
    @app.post("/api/import/investing")
    async def import_investing(body: ImportBody):
        try:
            cutoff = date.fromisoformat(body.opening_through) if body.opening_through else None
        except ValueError as e:
            raise ArgusError("INVALID_ARG", "opening_through must be YYYY-MM-DD.") from e
        name = Path(PureWindowsPath(body.filename).name)  # drop any folders (/ or \\); the name may hold the portfolio
        return await run(argus.import_investing, name, body.portfolio or None, cutoff, body.dry_run, True, body.content)

    # -- snapshot: your own records only (the whole instance is `argus snapshot`, CLI only) --------
    @app.get("/api/snapshot")
    async def snapshot_download(request: Request):
        who = getattr(request.state, "principal", OPEN).username
        doc = await run(argus.account_snapshots.export, who)
        safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in who or "argus")
        name = f"argus-{safe}-{datetime.now():%Y%m%d-%H%M%S}.json"
        return JSONResponse(doc, headers={"Content-Disposition": f'attachment; filename="{name}"'})

    @app.post("/api/snapshot/restore")
    async def snapshot_restore(request: Request, doc: dict = Body(...), replace: bool = False, dry_run: bool = True):
        who = getattr(request.state, "principal", OPEN).username
        return await run(argus.account_snapshots.restore, doc, replace, dry_run,
                         argus.settings.data_dir / "snapshots", who)

    @app.get("/api/health")
    async def health():
        return {"ok": True, "stream": hub.ws_state, "session": hub.status["session"]}

    # -- auth (only matters once an account exists or ARGUS_TOKEN is set) ------------------
    @app.get("/api/auth/status")
    async def auth_status(request: Request):
        def status():
            p = auth.check(dict(request.headers))
            has_accounts = argus.accounts.exist()
            return {"required": has_accounts or bool(settings.token), "authenticated": p is not None,
                    "methods": [m for m, on in (("password", has_accounts), ("token", bool(settings.token))) if on],
                    "account": {"id": p.account_id, "username": p.username} if p and p.account_id else None,
                    # No account yet: the first one is made on the Account page, once signed in with the token.
                    "setup": not has_accounts,
                    # Whether the sign-in page offers "Create account" (ARGUS_SIGNUP; needs a first account).
                    "signup": has_accounts and settings.signup}
        return await run(status)

    def _cookie(resp: JSONResponse, request: Request, name: str, value: str) -> None:
        resp.set_cookie(name, value, max_age=COOKIE_MAX_AGE, httponly=True, samesite="strict",
                        secure=request.url.scheme == "https", path="/")

    async def _refuse(key: str, message: str):
        throttle.failed(key)
        await asyncio.sleep(LOGIN_FAIL_DELAY_S)
        raise ArgusError("UNAUTHORIZED", message)

    @app.post("/api/auth/login")
    async def login(body: LoginBody, request: Request):
        if not await run(auth.required):
            return {"ok": True, "required": False}
        key = "token" if body.username is None else "user:" + body.username.strip().lower()
        if throttle.blocked(key):
            raise ArgusError("TOO_MANY_ATTEMPTS", "Too many failed sign-ins.",
                             hint="Wait 15 minutes, or set a new password on the server: `argus user passwd <name>`.")
        if body.username is None:  # the server token
            if not token_ok(settings.token, (body.token or "").strip()):
                await _refuse(key, "Wrong token.")
            throttle.succeeded(key)
            resp = JSONResponse({"ok": True, "required": True})
            _cookie(resp, request, TOKEN_COOKIE, settings.token)
            return resp
        p = await run(argus.accounts.authenticate, body.username, body.password or "")
        if p is None:
            await _refuse(key, "Wrong username or password.")
        throttle.succeeded(key)
        resp = JSONResponse({"ok": True, "required": True, "account": {"id": p.account_id, "username": p.username}})
        _cookie(resp, request, SESSION_COOKIE, await run(argus.accounts.create_session, p.account_id))
        return resp

    @app.post("/api/auth/setup", status_code=201)
    async def setup(body: SetupBody, request: Request):
        """First run: make the first account and sign in with it. It takes over every record so far."""
        if await run(argus.accounts.exist):
            raise ArgusError("ALREADY_EXISTS", "Argus already has an account.",
                             hint="Sign in with it, or create your own on the sign-in page.")
        if settings.token:  # whoever reaches the server must prove they hold the server's secret
            bearer, _, cookie = credentials(dict(request.headers))
            if throttle.blocked("token"):
                raise ArgusError("TOO_MANY_ATTEMPTS", "Too many failed sign-ins.", hint="Wait 15 minutes.")
            if not any(token_ok(settings.token, (t or "").strip()) for t in (body.token, bearer, cookie)):
                await _refuse("token", "Wrong token.")
            throttle.succeeded("token")
        a = await run(argus.accounts.create, body.username, body.password, "ui", True)
        resp = JSONResponse({"ok": True, "account": {"id": a["id"], "username": a["username"]},
                             "claimed": a["claimed"]}, status_code=201)
        _cookie(resp, request, SESSION_COOKIE, await run(argus.accounts.create_session, a["id"]))
        return resp

    signups: list[float] = []  # times of recent sign-ups, to cap them

    @app.post("/api/auth/signup", status_code=201)
    async def signup(body: SignupBody, request: Request):
        """Anyone who reaches the server can make an account: all accounts are the same kind, and a new
        one starts empty. Not the first one, though: that takes over the existing records (`setup`)."""
        if not settings.signup:
            raise ArgusError("FORBIDDEN", "Creating accounts here is switched off (ARGUS_SIGNUP=off).",
                             hint="Ask whoever runs this server: `argus user add <name>`.")
        if not await run(argus.accounts.exist):
            raise ArgusError("FORBIDDEN", "The first account is made on the Account page.",
                             hint="Sign in with the server token first: it takes over the existing records.")
        cutoff = time.monotonic() - SIGNUP_WINDOW_S
        signups[:] = [t for t in signups if t > cutoff]
        if len(signups) >= SIGNUP_LIMIT:
            raise ArgusError("TOO_MANY_ATTEMPTS", "Too many accounts were created in the last hour.",
                             hint="Try later, or use `argus user add <name>` on the server.")
        a = await run(argus.accounts.create, body.username, body.password, "ui")
        signups.append(time.monotonic())
        resp = JSONResponse({"ok": True, "account": {"id": a["id"], "username": a["username"]}}, status_code=201)
        _cookie(resp, request, SESSION_COOKIE, await run(argus.accounts.create_session, a["id"]))
        return resp

    @app.post("/api/auth/logout")
    async def logout(request: Request):
        _, session, _ = credentials(dict(request.headers))
        if session:
            await run(argus.accounts.end_session, session)
        resp = JSONResponse({"ok": True})
        resp.delete_cookie(SESSION_COOKIE, path="/")
        resp.delete_cookie(TOKEN_COOKIE, path="/")
        return resp

    # -- your account -----------------------------------------------------------------
    @app.get("/api/account")
    async def account(request: Request):
        p = own_account(request)
        return await run(lambda: {"account": argus.accounts.get(p.account_id), "via": p.via,
                                  "keys": argus.accounts.list_keys(p.account_id)})

    @app.put("/api/account/password")
    async def change_password(body: PasswordBody, request: Request):
        p = own_account(request, signed_in=True)
        _, session, _ = credentials(dict(request.headers))
        return await run(argus.accounts.change_password, p.account_id, body.current_password, body.new_password,
                         session, "ui")

    @app.post("/api/account/keys", status_code=201)
    async def create_key(body: KeyBody, request: Request):
        p = own_account(request, signed_in=True)
        return await run(argus.accounts.create_key, p.account_id, body.name, body.expires_days, "ui")

    @app.delete("/api/account/keys/{key_id}")
    async def revoke_key(key_id: int, request: Request):
        p = own_account(request, signed_in=True)
        return await run(argus.accounts.revoke_key, key_id, p.account_id, "ui")

    app.mount("/mcp", mcp_app)

    # -- web UI ----------------------------------------------------------------------
    if UI_DIST.exists():
        app.mount("/assets", StaticFiles(directory=UI_DIST / "assets"), name="assets")

        root = UI_DIST.resolve()

        @app.get("/{path:path}", include_in_schema=False)
        async def spa(path: str):
            if path == "api" or path.startswith("api/"):
                raise ArgusError("NOT_FOUND", f"No API route /{path}.")
            f = (root / path).resolve()
            # Only files inside dist/ (an encoded "../" must not reach .env or data/).
            if path and f.is_relative_to(root) and f.is_file():
                return FileResponse(f)
            # index.html names the hashed bundles, so it must never be served stale after a rebuild.
            return FileResponse(UI_DIST / "index.html", headers={"Cache-Control": "no-cache"})
    else:
        @app.get("/", include_in_schema=False)
        async def no_ui():
            return JSONResponse({"message": "Argus API is running. The web UI isn't built yet: "
                                            "cd frontend && npm install && npm run build"})

    return app


LOOPBACK = {"127.0.0.1", "localhost", "::1"}


def _lock_data_dir(data_dir: Path):
    """One server per data directory: a second `argus serve` on the same data fails clearly.
    The returned file must stay open for the life of the process."""
    try:
        import fcntl
    except ImportError:  # Windows: no flock; skip the guard
        return None
    data_dir.mkdir(parents=True, exist_ok=True)
    f = open(data_dir / "argus.lock", "w")  # noqa: SIM115 - held until exit
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as e:
        f.close()
        raise ArgusError("ALREADY_RUNNING", f"Another argus server is using {data_dir}.",
                         hint="Stop it first (one server per data directory).") from e
    f.write(str(os.getpid()))
    f.flush()
    return f


def serve(port: int, host: str | None = None) -> None:
    import logging
    import socket

    import uvicorn

    from argus.config import load_settings

    settings = load_settings()
    host = host or settings.host
    lock = _lock_data_dir(settings.data_dir)
    try:
        argus = Argus(settings)
        secured = bool(settings.token) or argus.accounts.exist()
        if host not in LOOPBACK and not secured and not settings.insecure_bind:
            raise ArgusError("INSECURE", f"Refusing to listen on {host} with sign-in off.",
                             hint="Create an account (`argus user add <name>`) or set ARGUS_TOKEN "
                                  "(openssl rand -hex 32), or keep the default 127.0.0.1 and use a tunnel.")
        if settings.allowed_hosts and not secured:
            logging.getLogger("argus").warning(
                "ARGUS_ALLOWED_HOSTS is set but sign-in is off (no accounts, no ARGUS_TOKEN): "
                "anyone who can reach %s gets full access.", ", ".join(settings.allowed_hosts))
        with socket.socket(socket.AF_INET6 if ":" in host else socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex((host, port)) == 0:
                raise ArgusError("PORT_IN_USE", f"Port {port} is already in use.",
                                 hint="Pass --port, or set ARGUS_PORT in .env.")
        # One worker on purpose: the live hub lives in memory and SQLite has one writer.
        # Proxy headers (from a local tunnel) give the real scheme, so the auth cookie is Secure on https.
        uvicorn.run(create_app(argus), host=host, port=port, log_level="info", proxy_headers=True,
                    forwarded_allow_ips="127.0.0.1")
    finally:
        if lock:
            lock.close()
