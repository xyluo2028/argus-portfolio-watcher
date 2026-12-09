"""Portfolios, the trade log, and derived positions/P&L."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime

from sqlalchemy import Engine, delete, func, or_, select

from argus import access
from argus.db import session_scope
from argus.errors import ArgusError
from argus.market_calendar import NY, market_status, session_date, trade_session
from argus.models import (Account, AuditLog, Instrument, NavDaily, Portfolio, PortfolioShare, Target, Transaction,
                          TxnType)
from argus.providers.base import Quote
from argus.services.lots import EPS, Lot, PositionState, build_positions
from argus.services.performance import benchmark_fill_ref, day_base as day_return_base, session_mid
from argus.symbols import is_plausible_symbol, normalize_symbol

# Read-only view that combines every portfolio you own (positions, summary, performance, exposure);
# portfolios shared with you stay out of it.
ALL = "all"

CASH_TYPES = {TxnType.DIVIDEND, TxnType.FEE}


@dataclass
class TxnInput:
    """A proposed transaction (the same shape the CLI, MCP and importer build)."""

    type: str
    symbol: str
    ts: datetime
    qty: float = 0.0
    price: float = 0.0
    fee: float = 0.0
    amount: float = 0.0
    note: str | None = None
    external_id: str | None = None
    id: int | None = None  # set once persisted; lets TxnInput satisfy lots.TxnLike


def txn_to_dict(t: Transaction) -> dict:
    return {
        "id": t.id, "type": t.type, "symbol": t.symbol, "qty": t.qty, "price": t.price, "fee": t.fee,
        "amount": t.amount, "ts": t.ts.isoformat(), "note": t.note, "source": t.source,
        "external_id": t.external_id, "deleted": t.deleted,
    }


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def position_to_dict(p: PositionState | None, symbol: str) -> dict:
    if p is None:
        return {"symbol": symbol, "qty": 0.0, "avg_cost": None, "cost_basis": 0.0, "realized_pnl": 0.0}
    return {"symbol": symbol, "qty": round(p.qty, 8), "avg_cost": p.avg_cost, "cost_basis": p.cost_basis,
            "realized_pnl": p.realized_pnl}


log = logging.getLogger("argus.portfolio")


def _ny_date(ts: datetime) -> date:
    return (ts if ts.tzinfo else ts.replace(tzinfo=UTC)).astimezone(NY).date()


def _sold_after(pos: PositionState, quote_day: date) -> list[Lot]:
    """Shares a SELL made after `quote_day`'s session (after its close, or later) took from lots held
    through it, as lots: a sale after the close is next-session money (B-046), like a buy."""
    out = []
    for r in pos.realized:
        if r.lot_opened is None or r.qty <= EPS or r.ts.astimezone(NY).date() < quote_day:
            continue
        if trade_session(r.ts) > quote_day and trade_session(r.lot_opened) <= quote_day:
            out.append(Lot(r.lot_txn_id, r.symbol, r.lot_opened, r.lot_kind or TxnType.BUY.value, r.qty, r.cost / r.qty))
    return out


def _sold_in(pos: PositionState, quote_day: date) -> list[tuple[Lot, float]]:
    """Shares a SELL counted in `quote_day`'s session (by its close, which a sell stamped exactly at
    16:00 is, or after the prior close) took from lots held into it, as (lot, fill net of fees): their
    session P&L runs to the fill, as the performance series counts the cash they became."""
    out = []
    for r in pos.realized:
        if r.lot_opened is None or r.qty <= EPS or trade_session(r.ts) != quote_day:
            continue
        if trade_session(r.lot_opened) <= quote_day:
            lot = Lot(r.lot_txn_id, r.symbol, r.lot_opened, r.lot_kind or TxnType.BUY.value, r.qty, r.cost / r.qty)
            out.append((lot, r.proceeds / r.qty))
    return out


class PortfolioService:
    def __init__(self, engine: Engine, on_new_symbols: Callable[[list[str]], None] | None = None):
        """`on_new_symbols` gets the symbols of each saved batch, to fill missing type/sector (best effort)."""
        self.engine = engine
        self.on_new_symbols = on_new_symbols
        self.revision = 0  # bumped on every transaction write; lets callers cache derived results

    def _describe(self, symbols: list[str]) -> None:
        if self.on_new_symbols and symbols:
            try:
                self.on_new_symbols(symbols)
            except Exception as e:  # metadata is cosmetic; never fail a saved trade over it
                log.warning("instrument metadata for %s: %s", ", ".join(symbols), e)

    # -- portfolios -----------------------------------------------------------
    def create_portfolio(self, name: str, benchmark: str = "SPY", actor: str = "cli") -> dict:
        name = name.strip()
        if not name:
            raise ArgusError("INVALID_ARG", "Portfolio name is empty.")
        if name.lower() == ALL:
            raise ArgusError("INVALID_ARG", f"'{ALL}' is reserved for the combined view.")
        with session_scope(self.engine) as s:
            if s.scalar(select(Portfolio).where(Portfolio.name == name, access.owned(s, Portfolio.account_id))):
                raise ArgusError("ALREADY_EXISTS", f"Portfolio '{name}' already exists.")
            p = Portfolio(account_id=access.owner(s), name=name, benchmark=normalize_symbol(benchmark))
            s.add(p)
            s.flush()
            s.add(AuditLog(actor=actor, action="create", entity="portfolio", entity_id=str(p.id),
                           after={"name": p.name, "benchmark": p.benchmark}))
            return {"id": p.id, "name": p.name, "benchmark": p.benchmark}

    def delete_portfolio(self, ref: str | int, actor: str = "cli", dry_run: bool = True) -> dict:
        """Permanently delete a portfolio with its transactions (soft-deleted ones too), targets and
        performance history, and stops sharing it. Watchlists, notes and alerts are per symbol and stay.
        A dry run only counts."""
        p = self.get_portfolio(ref, write=True)
        with session_scope(self.engine) as s:
            count = lambda model: s.scalar(select(func.count()).select_from(model).where(model.portfolio_id == p.id))  # noqa: E731
            counts = {"transactions": count(Transaction), "targets": count(Target), "nav_days": count(NavDaily)}
        counts["open_positions"] = sum(1 for pos in self.positions(p.id).values() if pos.is_open)
        out = {"portfolio": {"id": p.id, "name": p.name, "benchmark": p.benchmark}, "counts": counts, "dry_run": dry_run}
        if dry_run:
            return out
        with session_scope(self.engine) as s:
            for model in (Transaction, Target, NavDaily, PortfolioShare):
                s.execute(delete(model).where(model.portfolio_id == p.id))
            s.execute(delete(Portfolio).where(Portfolio.id == p.id))
            s.add(AuditLog(actor=actor, action="delete", entity="portfolio", entity_id=str(p.id),
                           before=out["portfolio"] | {"counts": counts}))
        self.revision += 1
        return out

    def _shared_ids(self, s):
        """Ids of the portfolios shared with this call's account (a subquery)."""
        return select(PortfolioShare.portfolio_id).where(PortfolioShare.account_id == access.account_id(s))

    def list_portfolios(self) -> list[dict]:
        """Your portfolios (with whom each is shared), then those shared with you (`shared`, read-only)."""
        with session_scope(self.engine) as s:
            names = dict(s.execute(select(Account.id, Account.username)).all())
            shares: dict[int, list[str]] = {}
            for pid, aid in s.execute(select(PortfolioShare.portfolio_id, PortfolioShare.account_id)
                                      .order_by(PortfolioShare.created_at)):
                shares.setdefault(pid, []).append(names.get(aid, str(aid)))
            own = list(s.scalars(select(Portfolio).where(access.owned(s, Portfolio.account_id)).order_by(Portfolio.id)))
            shared = [] if access.account_id(s) == access.SYSTEM else list(s.scalars(
                select(Portfolio).where(Portfolio.id.in_(self._shared_ids(s))).order_by(Portfolio.id)))
            return ([{"id": p.id, "name": p.name, "benchmark": p.benchmark, "shared_with": shares.get(p.id, [])}
                     for p in own]
                    + [{"id": p.id, "name": p.name, "benchmark": p.benchmark, "shared": True,
                        "owner": names.get(p.account_id)} for p in shared])

    def get_portfolio(self, ref: str | int, write: bool = False) -> Portfolio:
        """A portfolio you own, or (unless `write`) one shared with you, by id or name. A name finds your
        own first. Anyone else's is NOT_FOUND, so its existence doesn't leak."""
        with session_scope(self.engine) as s:
            mine = access.owned(s, Portfolio.account_id)
            visible = or_(mine, Portfolio.id.in_(self._shared_ids(s)))
            p = None
            if isinstance(ref, int) or str(ref).isdigit():
                p = s.scalar(select(Portfolio).where(Portfolio.id == int(ref), visible))
            if p is None:
                p = (s.scalar(select(Portfolio).where(Portfolio.name == str(ref), mine))
                     or s.scalar(select(Portfolio).where(Portfolio.name == str(ref), visible).order_by(Portfolio.id)))
            if p is None and str(ref).lower() == ALL:
                raise ArgusError("INVALID_ARG", f"'{ALL}' is a read-only combined view.",
                                 hint="Pick a single portfolio for transactions, targets and what-if trades.")
            if p is None:
                names = [x.name for x in s.scalars(select(Portfolio).where(visible))]
                raise ArgusError("NOT_FOUND", f"No portfolio '{ref}'.",
                                 hint=f"Existing: {', '.join(names)}" if names else "Create one with `argus portfolio create`.")
            if write and not access.is_mine(s, p.account_id):
                raise ArgusError("READ_ONLY", f"Portfolio '{p.name}' is shared with you read-only.",
                                 hint="Only its owner can change it.")
            return p

    def view(self, ref: str | int) -> Portfolio:
        """Like get_portfolio, but also accepts ALL (an unsaved Portfolio with id None)."""
        if str(ref).lower() == ALL:
            return Portfolio(id=None, name=ALL, benchmark="SPY")
        return self.get_portfolio(ref)

    def _own_ids(self, s):
        return select(Portfolio.id).where(access.owned(s, Portfolio.account_id))

    # -- sharing ----------------------------------------------------------------
    def share(self, ref: str | int, username: str, actor: str = "cli") -> dict:
        """Let another account see one of your portfolios, read-only."""
        p = self.get_portfolio(ref, write=True)
        with session_scope(self.engine) as s:
            a = s.scalar(select(Account).where(Account.username == (username or "").strip().lower()))
            if a is None:
                raise ArgusError("NOT_FOUND", f"No account '{username}'.", hint="See `argus user list`.")
            if a.id == p.account_id:
                raise ArgusError("INVALID_ARG", f"'{a.username}' already owns '{p.name}'.")
            if s.get(PortfolioShare, (p.id, a.id)) is None:
                s.add(PortfolioShare(portfolio_id=p.id, account_id=a.id))
                s.add(AuditLog(actor=actor, action="share", entity="portfolio", entity_id=str(p.id),
                               after={"with": a.username}))
        return self.shares(p.id)

    def unshare(self, ref: str | int, username: str, actor: str = "cli") -> dict:
        p = self.get_portfolio(ref, write=True)
        with session_scope(self.engine) as s:
            a = s.scalar(select(Account).where(Account.username == (username or "").strip().lower()))
            row = s.get(PortfolioShare, (p.id, a.id)) if a else None
            if row is None:
                raise ArgusError("NOT_FOUND", f"'{p.name}' isn't shared with '{username}'.")
            s.delete(row)
            s.add(AuditLog(actor=actor, action="unshare", entity="portfolio", entity_id=str(p.id),
                           before={"with": a.username}))
        return self.shares(p.id)

    def shares(self, ref: str | int) -> dict:
        p = self.get_portfolio(ref, write=True)
        with session_scope(self.engine) as s:
            names = list(s.scalars(select(Account.username).join(PortfolioShare, PortfolioShare.account_id == Account.id)
                                   .where(PortfolioShare.portfolio_id == p.id).order_by(PortfolioShare.created_at)))
        return {"portfolio": p.name, "shared_with": names}

    # -- transactions ---------------------------------------------------------
    def _active_txns(self, s, portfolio_id: int) -> list[Transaction]:
        return list(s.scalars(select(Transaction).where(Transaction.portfolio_id == portfolio_id,
                                                        Transaction.deleted.is_(False))))

    def add_transactions(self, portfolio: str | int, items: list[TxnInput], source: str = "cli",
                         dry_run: bool = False) -> dict:
        result = self._add_transactions(portfolio, items, source, dry_run)
        if result["inserted_ids"]:
            self._describe(result.pop("_new_symbols"))
        result.pop("_new_symbols", None)
        return result

    def _add_transactions(self, portfolio: str | int, items: list[TxnInput], source: str,
                          dry_run: bool) -> dict:
        """Validate a batch against the full history, then insert it atomically.

        Items whose external_id already exists are skipped (idempotent retries/re-imports).
        Returns positions before/after for the affected symbols.
        """
        p = self.get_portfolio(portfolio, write=True)
        for it in items:
            it.symbol = normalize_symbol(it.symbol)
            it.type = TxnType(it.type.upper()).value
            it.ts = _aware(it.ts).astimezone(UTC)
            if not is_plausible_symbol(it.symbol):
                raise ArgusError("INVALID_SYMBOL", f"'{it.symbol}' doesn't look like a US ticker.")
            if TxnType(it.type) in CASH_TYPES and it.amount <= 0:
                raise ArgusError("INVALID_TXN", f"{it.type} needs a positive amount.")

        with session_scope(self.engine) as s:
            existing = self._active_txns(s, p.id)
            known_ids = {t.external_id for t in s.scalars(select(Transaction).where(
                Transaction.portfolio_id == p.id, Transaction.external_id.is_not(None)))}
            new = [it for it in items if not (it.external_id and it.external_id in known_ids)]
            skipped = [it.external_id for it in items if it.external_id and it.external_id in known_ids]
            seen = set()
            for it in new:
                if it.external_id and it.external_id in seen:
                    raise ArgusError("DUPLICATE_ID", f"external_id '{it.external_id}' appears twice in the batch.")
                seen.add(it.external_id)

            symbols = sorted({it.symbol for it in new})
            before = build_positions(existing)
            after = build_positions([*existing, *new])  # raises on e.g. selling more than held

            result = {
                "portfolio": p.name,
                "dry_run": dry_run,
                "to_insert": len(new),
                "skipped_existing": skipped,
                "positions": [{"before": position_to_dict(before.get(sym), sym),
                               "after": position_to_dict(after.get(sym), sym)} for sym in symbols],
            }
            if dry_run or not new:
                result["inserted_ids"] = []
                return result

            rows, result["_new_symbols"] = [], symbols
            for it in new:
                t = Transaction(portfolio_id=p.id, type=it.type, symbol=it.symbol, qty=it.qty, price=it.price,
                                fee=it.fee, amount=it.amount, ts=it.ts, note=it.note, source=source,
                                external_id=it.external_id)
                s.add(t)
                rows.append(t)
                if s.get(Instrument, it.symbol) is None:
                    s.add(Instrument(symbol=it.symbol))
            s.flush()
            for t in rows:
                s.add(AuditLog(actor=source, action="create", entity="txn", entity_id=str(t.id), after=txn_to_dict(t)))
            result["inserted_ids"] = [t.id for t in rows]
            self.revision += 1
            return result

    def _own_txn(self, s, txn_id: int) -> Transaction:
        """An active transaction in a portfolio you own (in one shared with you: READ_ONLY)."""
        t = s.get(Transaction, txn_id)
        if t is None or t.deleted or not s.scalar(select(Portfolio.id).where(
                Portfolio.id == t.portfolio_id, or_(Portfolio.id.in_(self._own_ids(s)),
                                                     Portfolio.id.in_(self._shared_ids(s))))):
            raise ArgusError("NOT_FOUND", f"No active transaction {txn_id}.")
        if not s.scalar(select(Portfolio.id).where(Portfolio.id == t.portfolio_id, Portfolio.id.in_(self._own_ids(s)))):
            raise ArgusError("READ_ONLY", f"Transaction {txn_id} is in a portfolio shared with you read-only.",
                             hint="Only its owner can change it.")
        return t

    def delete_transaction(self, txn_id: int, source: str = "cli", dry_run: bool = False) -> dict:
        with session_scope(self.engine) as s:
            t = self._own_txn(s, txn_id)
            remaining = [x for x in self._active_txns(s, t.portfolio_id) if x.id != txn_id]
            build_positions(remaining)  # e.g. deleting a BUY that a later SELL depends on fails here
            out = {"deleted": txn_to_dict(t), "dry_run": dry_run}
            if not dry_run:
                t.deleted = True
                self.revision += 1
                s.add(AuditLog(actor=source, action="delete", entity="txn", entity_id=str(t.id),
                               before=txn_to_dict(t) | {"deleted": False}))
            return out

    def edit_transaction(self, txn_id: int, qty: float | None = None, price: float | None = None,
                         fee: float | None = None, ts: datetime | None = None, note: str | None = None,
                         source: str = "cli", dry_run: bool = False) -> dict:
        """Correct a transaction: soft-delete it and insert the fixed copy, after replaying the history.

        Only qty, price, fee, time and note change; the type, symbol and portfolio stay as they were.
        """
        with session_scope(self.engine) as s:
            t = self._own_txn(s, txn_id)
            fixed = TxnInput(type=t.type, symbol=t.symbol, ts=_aware(ts).astimezone(UTC) if ts else t.ts,
                             qty=t.qty if qty is None else qty, price=t.price if price is None else price,
                             fee=t.fee if fee is None else fee, amount=t.amount,
                             note=t.note if note is None else note)
            if TxnType(t.type) not in CASH_TYPES and (fixed.qty <= 0 or fixed.price < 0 or fixed.fee < 0):
                raise ArgusError("INVALID_TXN", "Shares must be positive; price and fee can't be negative.")
            others = [x for x in self._active_txns(s, t.portfolio_id) if x.id != txn_id]
            before = build_positions([*others, t]).get(t.symbol)
            after = build_positions([*others, fixed]).get(t.symbol)  # e.g. shrinking a BUY a later SELL needs
            out = {"before": txn_to_dict(t), "dry_run": dry_run,
                   "position": {"before": position_to_dict(before, t.symbol), "after": position_to_dict(after, t.symbol)}}
            if dry_run:
                return out
            t.deleted = True
            new = Transaction(portfolio_id=t.portfolio_id, type=fixed.type, symbol=fixed.symbol, qty=fixed.qty,
                              price=fixed.price, fee=fixed.fee, amount=fixed.amount, ts=fixed.ts, note=fixed.note,
                              source=source)
            s.add(new)
            s.flush()
            out["after"] = txn_to_dict(new)
            self.revision += 1
            s.add(AuditLog(actor=source, action="edit", entity="txn", entity_id=str(new.id),
                           before=out["before"], after=out["after"]))
            return out

    def list_transactions(self, portfolio: str | int, symbol: str | None = None,
                          include_deleted: bool = False) -> list[dict]:
        p = self.view(portfolio)
        with session_scope(self.engine) as s:
            names = {x.id: x.name for x in s.scalars(select(Portfolio))}
            q = select(Transaction).where(Transaction.portfolio_id == p.id if p.id is not None
                                          else Transaction.portfolio_id.in_(self._own_ids(s)))
            if symbol:
                q = q.where(Transaction.symbol == normalize_symbol(symbol))
            if not include_deleted:
                q = q.where(Transaction.deleted.is_(False))
            return [txn_to_dict(t) | {"portfolio": names.get(t.portfolio_id)}
                    for t in s.scalars(q.order_by(Transaction.ts, Transaction.id))]

    def last_sells(self, symbols: list[str]) -> dict[str, tuple[datetime, datetime]]:
        """(when it was recorded, when it traded) of the latest active SELL of each symbol, across the
        portfolios you own."""
        with session_scope(self.engine) as s:
            rows = s.execute(select(Transaction.symbol, func.max(Transaction.created_at), func.max(Transaction.ts))
                             .where(Transaction.portfolio_id.in_(self._own_ids(s)), Transaction.deleted.is_(False),
                                    Transaction.type == TxnType.SELL.value, Transaction.symbol.in_(symbols))
                             .group_by(Transaction.symbol))
            return {sym: (_aware(rec), _aware(ts)) for sym, rec, ts in rows}

    def active_transactions(self, portfolio: str | int) -> list[Transaction]:
        """Active transactions; ALL returns those of every portfolio you own (fine for value series, not FIFO)."""
        p = self.view(portfolio)
        with session_scope(self.engine) as s:
            if p.id is None:
                return list(s.scalars(select(Transaction).where(Transaction.deleted.is_(False),
                                                                Transaction.portfolio_id.in_(self._own_ids(s)))))
            return self._active_txns(s, p.id)

    # -- positions ------------------------------------------------------------
    def positions(self, portfolio: str | int) -> dict[str, PositionState]:
        p = self.view(portfolio)
        with session_scope(self.engine) as s:
            if p.id is not None:
                return build_positions(self._active_txns(s, p.id))
            # FIFO runs per portfolio; the combined view merges the resulting lots by symbol.
            merged: dict[str, PositionState] = {}
            for pid in s.scalars(self._own_ids(s)):
                for sym, pos in build_positions(self._active_txns(s, pid)).items():
                    m = merged.setdefault(sym, PositionState(sym))
                    m.lots += pos.lots
                    m.realized += pos.realized
                    m.dividends += pos.dividends
                    m.fees += pos.fees
            return merged

    @staticmethod
    def _session_day(pos: PositionState, q: Quote, quote_day: date) -> tuple[float, float, bool, list[Lot], float, bool, float]:
        """Day P&L of the quote's session for the shares held through it, its base, whether any were
        bought in it, the lots bought after it closed (next-session money, left out), the part of
        the base bought in it (at the fills), whether any were sold in it, and the part of those fills
        made before the session's NY date (after the prior close: invested from its start, B-174). Shares sold after the
        close (also next-session money, B-046) still count: they were held through it. Shares sold in
        it count up to their fill (B-117), so a sale never makes the session's loss or gain vanish."""
        day, day_base, bought_today, after, fill_base, pre_fill = 0.0, 0.0, False, [], 0.0, 0.0
        sold_in = _sold_in(pos, quote_day)
        for lot, held_now, last in [*((l, True, q.price) for l in pos.lots),
                                    *((l, False, q.price) for l in _sold_after(pos, quote_day)),
                                    *((l, False, fill) for l, fill in sold_in)]:
            lot_session = trade_session(lot.opened)
            if lot_session > quote_day:
                # Bought after the quote's session closed: not part of this session's Day P&L or its
                # base; its move from the fill shows as after-hours P&L (if it's still held).
                if held_now:
                    after.append(lot)
                continue
            # Shares bought in the quote's session gain from their cost, not from the prior close.
            # OPENING lots are transfers, so their (old) cost is never a day reference.
            bought_that_day = lot.kind == TxnType.BUY and lot_session == quote_day
            bought_today |= bought_that_day
            ref = lot.cost_per_share if bought_that_day else (q.prev_close or q.price)
            day += lot.qty * (last - ref)
            day_base += lot.qty * ref
            if bought_that_day:
                fill_base += lot.qty * ref
                if _ny_date(lot.opened) < quote_day:
                    pre_fill += lot.qty * ref
        return day, day_base, bought_today, after, fill_base, bool(sold_in), pre_fill

    @staticmethod
    def _benchmark_day_pct(benchmark: str, state: dict[str, PositionState], quotes: dict[str, Quote],
                           day_base: float, fill_base: float, pre_only: bool = False) -> float | None:
        """The benchmark's day change weighted like the portfolio's (B-053): the part of the day's base
        held through the prior close moves with the benchmark from its prior close; the part bought in
        the session moves with it from where the portfolio's fills would have bought it
        (performance.benchmark_fill_ref: its own fills if it was bought, else its session mid). With
        `pre_only` the session's own buys are end-of-session flows outside the base (B-174), so only
        fills made before its NY date count as bought: with none, this is the benchmark's close to close."""
        q = quotes.get(benchmark)
        if not q or not q.prev_close:
            return None
        if fill_base <= EPS or day_base <= EPS:
            return q.change_pct
        quote_day = session_date(q.as_of)
        pos = state.get(benchmark)
        lots = [*pos.lots, *_sold_after(pos, quote_day)] if pos else []
        fills = [(l.qty, l.cost_per_share) for l in lots if l.kind == TxnType.BUY and trade_session(l.opened) == quote_day
                 and (not pre_only or _ny_date(l.opened) < quote_day)]
        ref = benchmark_fill_ref(fills, session_mid(q.high, q.low)) or q.price
        held = day_base - fill_base
        return (held * (q.price / q.prev_close - 1) + fill_base * (q.price / ref - 1)) / day_base * 100

    def summary(self, portfolio: str | int, quotes: dict[str, Quote] | None = None,
                now: datetime | None = None, include_lots: bool = False) -> dict:
        """Positions with market value and P&L. Without quotes, only cost-side fields are filled."""
        p = self.view(portfolio)
        state = self.positions(p.id if p.id is not None else ALL)
        quotes = quotes or {}
        now = now or datetime.now(UTC)

        with session_scope(self.engine) as s:
            instruments = {i.symbol: i for i in s.scalars(select(Instrument).where(Instrument.symbol.in_(state)))}

        rows, closed = [], []
        tot = {"market_value": 0.0, "cost_basis": 0.0, "day_pnl": 0.0, "realized_pnl": 0.0, "dividends": 0.0}
        ext_pnl, ext_mv, ext_sessions, after_mv, sold_mv = 0.0, 0.0, set(), 0.0, 0.0
        day_base_all, fill_base_all, pre_fill_all = 0.0, 0.0, 0.0
        priced_all = True
        for sym, pos in sorted(state.items()):
            tot["realized_pnl"] += pos.realized_pnl
            tot["dividends"] += pos.dividends
            q = quotes.get(sym)
            if not pos.is_open:
                # Sold out after the close: those shares were still held through the quote's session.
                # No row (nothing is held), but the totals keep its session P&L.
                if q:
                    quote_day = session_date(q.as_of)
                    day, day_base, _, _, fill_base, _, pre_fill = self._session_day(pos, q, quote_day)
                    tot["day_pnl"] += day
                    day_base_all += day_base
                    fill_base_all += fill_base
                    pre_fill_all += pre_fill
                    exits = [(l.qty, q.price) for l in _sold_after(pos, quote_day)]
                    exits += [(l.qty, fill) for l, fill in _sold_in(pos, quote_day)]
                    sold_mv += sum(n * px for n, px in exits)
                    # Listed beside the held rows so they add up to the total's Day P&L (B-221): its
                    # exit price is the fills (net of fees), or the close for shares sold after it.
                    exits = [(n, px) for n, px in exits if n > EPS]
                    if exits:
                        n_out = sum(n for n, _ in exits)
                        closed.append({"symbol": sym, "qty": round(n_out, 8),
                                       "price": sum(n * px for n, px in exits) / n_out,
                                       "prev_close": q.prev_close, "day_pnl": day})
                continue
            inst = instruments.get(sym)
            row = {
                "symbol": sym,
                "name": inst.name if inst else None,
                "type": inst.type if inst else None,
                "sector": inst.sector if inst else None,
                "qty": round(pos.qty, 8),
                "avg_cost": pos.avg_cost,
                "cost_basis": pos.cost_basis,
                "realized_pnl": pos.realized_pnl,
                "first_opened": min(l.opened for l in pos.lots).date().isoformat(),
                "lot_count": len(pos.lots),
            }
            tot["cost_basis"] += pos.cost_basis
            if q:
                mv = pos.qty * q.price
                quote_day = session_date(q.as_of)
                day, day_base, bought_today, after, fill_base, sold_today, pre_fill = self._session_day(pos, q, quote_day)
                day_base_all += day_base
                fill_base_all += fill_base
                pre_fill_all += pre_fill
                sold_mv += sum(l.qty for l in _sold_after(pos, quote_day)) * q.price
                sold_mv += sum(l.qty * fill for l, fill in _sold_in(pos, quote_day))
                # Day % is always the stock's own move, as its quote shows it (B-162). The position's own
                # return on Day P&L's base (from the fills for shares bought in the session, to them for
                # shares sold in it) is a separate field, so a same-day trade never bends the stock's move.
                traded = bought_today or sold_today
                row |= {
                    "price": q.price, "prev_close": q.prev_close, "change_pct": q.change_pct,
                    "position_day_pct": ((day / day_base * 100 if day_base > EPS else None) if traded
                                         else q.change_pct),
                    "traded_in_session": traded,
                    "market_value": mv, "unrealized_pnl": mv - pos.cost_basis,
                    "unrealized_pct": (mv / pos.cost_basis - 1) * 100 if pos.cost_basis > EPS else None,
                    "day_pnl": day, "quote_as_of": q.as_of.isoformat(), "quote_source": q.source,
                }
                tot["market_value"] += mv
                tot["day_pnl"] += day
                after_mv += sum(l.qty for l in after) * q.price
                # After-hours P&L runs from the last close, or from the fill for shares bought since.
                last = q.ext_price if q.ext_price is not None else q.price
                lot_ext = sum(l.qty * (last - (l.cost_per_share if l.kind == TxnType.BUY else q.price)) for l in after)
                if q.ext_price is not None:
                    row |= {"ext_price": q.ext_price, "ext_change_pct": q.ext_change_pct, "ext_session": q.ext_session,
                            "ext_as_of": q.ext_as_of.isoformat(),
                            "ext_pnl": (pos.qty - sum(l.qty for l in after)) * q.ext_change + lot_ext}
                    ext_pnl += row["ext_pnl"]
                    ext_mv += mv
                    ext_sessions.add(q.ext_session)
                elif after:
                    # No after-hours trade yet: the fill-to-close difference is still after-hours money.
                    row["ext_pnl"] = lot_ext
                    ext_pnl += lot_ext
                    ext_sessions.add("post")
            else:
                priced_all = False
            if include_lots:
                row["lots"] = [{"txn_id": l.txn_id, "kind": l.kind, "opened": l.opened.astimezone(NY).date().isoformat(),
                                "qty": round(l.qty, 8), "cost_per_share": l.cost_per_share} for l in pos.lots]
            rows.append(row)

        mv = tot["market_value"]
        for r in rows:
            r["weight_pct"] = (r["market_value"] / mv * 100) if mv and "market_value" in r else None
        # The last session's starting value: leaving out shares bought after it closed, and counting
        # shares sold since (they were held through it) or in it (their fills, less their day).
        prev_mv = mv - after_mv + sold_mv - tot["day_pnl"]
        # Shares bought in the session are end-of-session money (B-174, as in /performance): their
        # fill-to-close move is in Day P&L, their cost isn't in the day's base, unless they outweigh it.
        in_fill = fill_base_all - pre_fill_all
        day_pct_base, end_flow = day_return_base(prev_mv - in_fill, in_fill)
        bench_args = ((day_base_all - in_fill, pre_fill_all, True) if end_flow and in_fill > EPS
                      else (day_base_all, fill_base_all, False))
        totals = tot | {
            "position_count": len(rows),
            "unrealized_pnl": mv - tot["cost_basis"] if priced_all else None,
            "unrealized_pct": (mv / tot["cost_basis"] - 1) * 100 if priced_all and tot["cost_basis"] else None,
            "day_pnl_pct": tot["day_pnl"] / day_pct_base * 100 if priced_all and day_pct_base else None,
            "fully_priced": priced_all,
            # The benchmark's day change over the same window as day_pnl_pct (B-053).
            "benchmark_day_pct": self._benchmark_day_pct(p.benchmark, state, quotes, *bench_args),
            "bought_in_session": fill_base_all > EPS,
            # Pre-market / after-hours move of the positions that traded then (vs the last close).
            "ext_pnl": ext_pnl if ext_sessions else None,
            "ext_pnl_pct": ext_pnl / mv * 100 if ext_sessions and mv else None,
            "ext_session": ("pre" if "pre" in ext_sessions else "post") if ext_sessions else None,
            "ext_coverage_pct": ext_mv / mv * 100 if ext_sessions and mv else None,
        }
        if not priced_all:
            totals["market_value"] = None
            totals["day_pnl"] = None
        return {
            "portfolio": {"id": p.id, "name": p.name, "benchmark": p.benchmark},
            "as_of": now.isoformat(),
            "market": market_status(now),
            "totals": totals,
            "positions": sorted(rows, key=lambda r: -(r.get("market_value") or r["cost_basis"])),
            # Positions fully closed whose last-session P&L is in totals.day_pnl but in no row above.
            "closed_today": sorted(closed, key=lambda r: -abs(r["day_pnl"])),
        }
