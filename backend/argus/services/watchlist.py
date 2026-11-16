"""Watchlists: symbols you track without holding them. Each account has its own."""

from __future__ import annotations

from collections.abc import Callable

from sqlalchemy import Engine, select

from argus import access
from argus.db import session_scope
from argus.errors import ArgusError
from argus.models import AuditLog, Instrument, Watchlist, WatchlistItem
from argus.symbols import is_plausible_symbol, normalize_symbol

DEFAULT = "Watchlist"


class WatchlistService:
    def __init__(self, engine: Engine, resolve: Callable[[list[str]], dict[str, str]] | None = None):
        """`resolve` maps symbols to {symbol: reason} for those no provider knows; None skips the check."""
        self.engine = engine
        self.resolve = resolve
        self.revision = 0  # bumped on every change; lets callers cache what depends on watchlists

    @staticmethod
    def _find(s, name: str) -> Watchlist | None:
        return s.scalar(select(Watchlist).where(Watchlist.name == name, access.owned(s, Watchlist.account_id))
                        .order_by(Watchlist.id))

    def _get(self, s, name: str, create: bool) -> Watchlist:
        w = self._find(s, name)
        if w is None:
            if not create:
                names = [x.name for x in s.scalars(select(Watchlist).where(access.owned(s, Watchlist.account_id)))]
                raise ArgusError("NOT_FOUND", f"No watchlist '{name}'.",
                                 hint=f"Existing: {', '.join(names)}" if names else "Add a symbol to create it.")
            w = Watchlist(account_id=access.owner(s), name=name)
            s.add(w)
            s.flush()
        return w

    def list_watchlists(self, symbol: str | None = None) -> list[dict]:
        """Your lists with their sizes; with `symbol`, also whether each list holds it (`contains`)."""
        sym = normalize_symbol(symbol) if symbol else None
        with session_scope(self.engine) as s:
            out = []
            for w in s.scalars(select(Watchlist).where(access.owned(s, Watchlist.account_id)).order_by(Watchlist.id)):
                syms = list(s.scalars(select(WatchlistItem.symbol).where(WatchlistItem.watchlist_id == w.id)))
                row = {"name": w.name, "count": len(syms)}
                if sym:
                    row["contains"] = sym in syms
                out.append(row)
            return out

    def memberships(self) -> dict[str, list[str]]:
        """Every symbol on any of this account's watchlists, with the lists it's on (in list order)."""
        with session_scope(self.engine) as s:
            rows = s.execute(select(WatchlistItem.symbol, Watchlist.name)
                             .join(Watchlist, Watchlist.id == WatchlistItem.watchlist_id)
                             .where(access.owned(s, Watchlist.account_id))
                             .order_by(Watchlist.id, WatchlistItem.added_at))
            out: dict[str, list[str]] = {}
            for sym, name in rows:
                out.setdefault(sym, []).append(name)
            return out

    def items(self, name: str = DEFAULT) -> list[dict]:
        with session_scope(self.engine) as s:
            w = self._find(s, name)
            if w is None:
                if name == DEFAULT:
                    return []
                self._get(s, name, create=False)  # raises NOT_FOUND with hint
            rows = s.scalars(select(WatchlistItem).where(WatchlistItem.watchlist_id == w.id)
                             .order_by(WatchlistItem.added_at))
            return [{"symbol": r.symbol, "note": r.note, "added_at": r.added_at.isoformat()} for r in rows]

    def add(self, symbols: list[str], note: str | None = None, name: str = DEFAULT, actor: str = "cli") -> dict:
        syms = [normalize_symbol(x) for x in symbols if x.strip()]
        bad = [x for x in syms if not is_plausible_symbol(x)]
        if bad:
            raise ArgusError("INVALID_SYMBOL", f"Not a US ticker: {', '.join(bad)}")
        if self.resolve:
            with session_scope(self.engine) as s:
                w = self._find(s, name)
                new = [x for x in dict.fromkeys(syms) if w is None or s.get(WatchlistItem, (w.id, x)) is None]
            unknown = self.resolve(new) if new else {}
            if unknown:
                raise ArgusError("UNKNOWN_SYMBOL", f"No quote found for: {', '.join(sorted(unknown))}",
                                 hint="Check the ticker; only US-listed stocks and ETFs are supported.")
        added, existing = [], []
        with session_scope(self.engine) as s:
            w = self._get(s, name, create=True)
            for sym in dict.fromkeys(syms):
                item = s.get(WatchlistItem, (w.id, sym))
                if item:
                    existing.append(sym)
                    if note is not None:
                        item.note = note
                    continue
                s.add(WatchlistItem(watchlist_id=w.id, symbol=sym, note=note))
                if s.get(Instrument, sym) is None:
                    s.add(Instrument(symbol=sym))
                added.append(sym)
            if added:
                self.revision += 1
                s.add(AuditLog(actor=actor, action="watch", entity="watchlist", entity_id=name, after={"added": added}))
        return {"watchlist": name, "added": added, "already_present": existing}

    def remove(self, symbols: list[str], name: str = DEFAULT, actor: str = "cli") -> dict:
        syms = [normalize_symbol(x) for x in symbols]
        removed, missing = [], []
        with session_scope(self.engine) as s:
            w = self._get(s, name, create=False)
            for sym in syms:
                item = s.get(WatchlistItem, (w.id, sym))
                if item is None:
                    missing.append(sym)
                else:
                    s.delete(item)
                    removed.append(sym)
            if removed:
                self.revision += 1
                s.add(AuditLog(actor=actor, action="unwatch", entity="watchlist", entity_id=name,
                               before={"removed": removed}))
        return {"watchlist": name, "removed": removed, "not_found": missing}
