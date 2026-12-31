"""Alert rules evaluated against live quotes, cached fundamentals, events, cost basis and daily closes.

Each alert fires at most once per trading session (unique alert_id + session_date), and
fired alerts show up in the UI, the MCP daily brief and `list_alerts`. There are no push
notifications by design. Each account has its own alerts; cost alerts compare with its own holdings.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, datetime
from typing import Callable

import pandas as pd
from sqlalchemy import Engine, func, select
from sqlalchemy.exc import IntegrityError

from argus import access
from argus.db import session_scope
from argus.errors import ArgusError
from argus.indicators import sma
from argus.market_calendar import NY, session_date, trade_session
from argus.models import Alert, AlertEvent, AuditLog
from argus.providers.base import Quote
from argus.services import splits as splits_mod
from argus.symbols import is_plausible_symbol, normalize_symbol


@dataclass(frozen=True)
class Kind:
    label: str  # template; {t} is the formatted threshold
    unit: str  # how `threshold` reads: "$", "%", "x", "days", "sma" (a moving average's period in sessions)
    needs: str  # quote | level (a price level: a quote) | fundamentals | events | cost | sma


KINDS: dict[str, Kind] = {
    "price_above": Kind("Price at or above {t}", "$", "level"),
    "price_below": Kind("Price at or below {t}", "$", "level"),
    "day_move_pct": Kind("Moves {t} or more in a day", "%", "quote"),
    "day_gain_pct": Kind("Up {t} or more in a day", "%", "quote"),
    "day_loss_pct": Kind("Down {t} or more in a day", "%", "quote"),
    "near_52w_high": Kind("Within {t} of the 52-week high", "%", "fundamentals"),
    "near_52w_low": Kind("Within {t} of the 52-week low", "%", "fundamentals"),
    "pe_above": Kind("P/E (TTM) at or above {t}", "x", "fundamentals"),
    "pe_below": Kind("P/E (TTM) at or below {t}", "x", "fundamentals"),
    "below_cost_pct": Kind("{t} or more below your average cost", "%", "cost"),
    "above_cost_pct": Kind("{t} or more above your average cost", "%", "cost"),
    "earnings_within_days": Kind("Earnings within {t}", "days", "events"),
    "close_below_sma": Kind("Closes below the {t} moving average", "sma", "sma"),
    "close_above_sma": Kind("Closes above the {t} moving average", "sma", "sma"),
}
SMA_PERIODS = (20, 50, 100, 200)


def kinds_info() -> dict[str, dict]:
    """The kinds as the API and MCP list them; a moving-average kind lists the periods it takes."""
    return {k: {"label": v.label, "unit": v.unit} | ({"choices": list(SMA_PERIODS)} if v.unit == "sma" else {})
            for k, v in KINDS.items()}

# Price levels (exits, stops, take-profits) and cost alerts are about a position you hold; selling it
# all switches them off. Moves, 52-week, P/E and earnings alerts also suit stocks you only watch.
CLOSES_WITH_POSITION = ("price_above", "price_below", "below_cost_pct", "above_cost_pct")


def sma_state(sessions: list[date], closes: list[float], period: int) -> dict:
    """Where the last session's close sits against that session's `period`-day simple moving average, and
    `since`: the session it crossed to that side (the first of the current run of closes strictly on it,
    after a close on the other side or at the average), None when no crossing is in the history."""
    if len(closes) < period:
        return {"period": period, "reason": f"only {len(closes)} daily closes; a {period}-day average needs {period}"}
    avg = [round(float(v), 4) for v in sma(pd.Series(closes, dtype=float), period)]

    def side(i: int) -> str:
        return "below" if closes[i] < avg[i] else "above" if closes[i] > avg[i] else "at"
    last = len(closes) - 1
    now, i = side(last), last
    while i > period - 1 and side(i - 1) == now:
        i -= 1
    since = sessions[i] if now != "at" and i > period - 1 else None
    return {"period": period, "session": sessions[last].isoformat(), "close": round(closes[last], 4), "sma": avg[last],
            "side": now, "since": since.isoformat() if since else None}


def sma_text(symbol: str, kind: str, m: dict) -> str:
    """One line on where a moving-average alert stands, for its reply on creation."""
    if not m or "reason" in m:
        return f"{symbol}: can't judge the {m.get('period', '')}-day average yet: {m.get('reason', 'no daily closes')}."
    want = "below" if kind == "close_below_sma" else "above"
    head = (f"{symbol} closed {m['close']:,.2f} on {m['session']}, {m['side']} its {m['period']}-day average "
            f"{m['sma']:,.2f}")
    if m["side"] == want:
        head += f" (since {m['since']})" if m["since"] else ""
        back = "above" if want == "below" else "below"
        return f"{head}. Already {want}: fires after a close back {back} it, then a new close {want}."
    return f"{head}. Fires on the first close {want} it."


def level_now(kind: str, threshold: float, closes: tuple[list[date], list[float]] | str) -> dict | None:
    """Where the last completed session's close stands against a price or moving-average alert's level:
    the close, the level, the signed distance of the close from it in % and the side (B-250). None for
    kinds without a level; {"reason": ...} when there are no closes to judge by."""
    needs = KINDS[kind].needs
    if needs not in ("level", "sma"):
        return None
    if isinstance(closes, str) or not closes[1]:
        return {"reason": closes if isinstance(closes, str) else "no daily closes"}
    days, cl = closes
    if needs == "sma":
        st = sma_state(days, cl, int(threshold))
        if "reason" in st:
            return {"reason": st["reason"]}
        level, extra = st["sma"], {"period": st["period"], "since": st["since"]}
    else:
        level, extra = threshold, {}
    close = round(cl[-1], 4)
    side = "below" if close < level else "above" if close > level else "at"
    return {"session": days[-1].isoformat(), "close": close, "level": level,
            "distance_pct": round((close / level - 1) * 100, 2) if level else None, "side": side} | extra


def split_basis(symbol: str, threshold: float, created: datetime, known: list[tuple[date, float]],
                possible: tuple[date, float] | None = None, quote_session: date | None = None) -> dict | None:
    """What splits since a price alert was set (a New York date after `created`'s) do to its level, None
    when there are none. The stored threshold never changes: the level is worked out from it each time.

    `status` "adjusted": judge the alert on `level`, the threshold on today's share basis. "held": don't
    judge it, because the split shows only in the quote (`possible`, MarketService.split_suspects), or the
    quote (of `quote_session`) predates a `known` one; `level` is then what it would be."""
    day = created.astimezone(NY).date()
    after = splits_mod.since(day, known)
    guess = None
    if possible and day < possible[0] and not any(
            abs((possible[0] - d).days) <= splits_mod.MATCH_DAYS for d, _ in known):
        guess = possible
    if not after and not guess:
        return None
    stale = quote_session is not None and bool(after) and quote_session < after[-1][0]
    factor = math.prod(r for _, r in [*after, *([guess] if guess else [])])
    level = round(threshold / factor, 4)
    names = " and ".join(f"the {splits_mod.ratio_label(r)} split on {d.isoformat()}" for d, r in after)
    if guess:
        label = splits_mod.ratio_label(guess[1])
        text = (f"Held: {symbol}'s quote looks like a {label} split on {guess[0].isoformat()} that Yahoo hasn't "
                f"reported yet. Set at ${threshold:,.2f}; the level would be ${level:,.2f}.")
    elif stale:
        text = (f"Held: {symbol}'s latest quote is from before {names}. Set at ${threshold:,.2f}; "
                f"the level is ${level:,.2f} from then on.")
    else:
        text = f"Set at ${threshold:,.2f} before {names}; adjusted to ${level:,.2f}."
    return {"status": "held" if guess or stale else "adjusted", "threshold": threshold, "level": level, "factor": factor,
            "splits": [{"date": d.isoformat(), "ratio": r, "label": splits_mod.ratio_label(r), "source": src}
                       for d, r, src in [*((d, r, "yahoo") for d, r in after), *([(*guess, "quote")] if guess else [])]],
            "text": text}


def check(kind: str, t: float, q: Quote | None, m: dict, cost: float | None,
          next_earnings: date | None, today: date) -> tuple[bool, float | None, str] | None:
    """Return (fired, observed value, message) or None if the data isn't available."""
    if kind not in KINDS:
        raise ArgusError("INVALID_ARG", f"Unknown alert kind '{kind}'.")
    if KINDS[kind].needs == "sma":  # m is sma_state() for the last completed session; no quote needed
        if not m or "reason" in m:
            return None
        want = "below" if kind == "close_below_sma" else "above"
        sign = {"below": "<", "above": ">", "at": "="}[m["side"]]
        return (m["side"] == want and m["since"] is not None, m["close"],
                f"closed {m['close']:,.2f} {sign} {m['period']}-day average {m['sma']:,.2f} on {m['session']}")
    needs_price = kind not in ("pe_above", "pe_below", "earnings_within_days")
    if needs_price and q is None:
        return None
    p = q.price if q else None
    chg = q.change_pct if q else None
    if kind == "price_above":
        return p >= t, p, f"price {p:,.2f} ≥ {t:,.2f}"
    if kind == "price_below":
        return p <= t, p, f"price {p:,.2f} ≤ {t:,.2f}"
    if kind in ("day_move_pct", "day_gain_pct", "day_loss_pct"):
        if chg is None:
            return None
        fired = abs(chg) >= t if kind == "day_move_pct" else chg >= t if kind == "day_gain_pct" else chg <= -t
        return fired, chg, f"{chg:+.2f}% on the day"
    if kind in ("near_52w_high", "near_52w_low"):
        ref = m.get("high_52w") if kind == "near_52w_high" else m.get("low_52w")
        if not ref:
            return None
        gap = (p / ref - 1) * 100
        fired = p >= ref * (1 - t / 100) if kind == "near_52w_high" else p <= ref * (1 + t / 100)
        which = "high" if kind == "near_52w_high" else "low"
        return fired, gap, f"{gap:+.1f}% from 52-week {which} {ref:,.2f}"
    if kind in ("pe_above", "pe_below"):
        pe = m.get("pe_ttm")
        if pe is None:
            return None
        return (pe >= t if kind == "pe_above" else pe <= t), pe, f"P/E {pe:.1f}"
    if kind in ("below_cost_pct", "above_cost_pct"):
        if not cost:
            return None
        diff = (p / cost - 1) * 100
        return (diff <= -t if kind == "below_cost_pct" else diff >= t), diff, f"{diff:+.1f}% vs your cost {cost:,.2f}"
    if kind == "earnings_within_days":
        if next_earnings is None:
            return None
        days = (next_earnings - today).days
        return 0 <= days <= t, float(days), f"earnings {next_earnings.isoformat()} (in {days} days)"
    raise AssertionError(kind)  # every KINDS entry is handled above


class AlertService:
    def __init__(self, engine: Engine, sma_state: Callable[[str, int], dict] | None = None,
                 closes: Callable[[list[str]], dict[str, tuple[list[date], list[float]]]] | None = None,
                 splits: Callable[..., tuple[dict, dict, dict]] | None = None,
                 confirm: Callable[[str, Quote, date], tuple[Quote, str | None]] | None = None):
        self.engine = engine
        # (symbol, period) -> sma_state() for the last completed session (Argus.close_vs_sma)
        self.sma_state = sma_state
        # symbols -> (sessions, closes) up to the last completed session (Argus.session_closes)
        self.closes = closes
        # (symbols, quotes or None) -> (reported splits, splits only quotes show, quotes) (Argus.alert_splits)
        self.splits = splits
        # Brings a symbol's split knowledge up to date before its price alert fires (Argus.confirm_splits)
        self.confirm = confirm

    def create(self, symbol: str, kind: str, threshold: float, note: str | None = None, actor: str = "cli") -> dict:
        if kind not in KINDS:
            raise ArgusError("INVALID_ARG", f"Unknown alert kind '{kind}'.", hint=f"Use one of: {', '.join(KINDS)}")
        sym = normalize_symbol(symbol)
        if not is_plausible_symbol(sym):
            raise ArgusError("INVALID_SYMBOL", f"'{sym}' doesn't look like a US ticker.")
        if threshold < 0:
            raise ArgusError("INVALID_ARG", "Threshold must be >= 0 (direction is part of the kind).")
        if KINDS[kind].unit == "sma" and threshold not in SMA_PERIODS:
            raise ArgusError("INVALID_ARG", f"A moving-average alert's threshold is its period: {threshold:g} isn't one.",
                             hint=f"Use one of: {', '.join(map(str, SMA_PERIODS))}")
        with session_scope(self.engine) as s:
            a = Alert(account_id=access.owner(s), symbol=sym, kind=kind, threshold=threshold, note=note, created_by=actor)
            s.add(a)
            s.flush()
            s.add(AuditLog(actor=actor, action="create", entity="alert", entity_id=str(a.id),
                           after={"symbol": sym, "kind": kind, "threshold": threshold}))
            row = self._row(a)
        if KINDS[kind].needs == "sma" and self.sma_state:
            # Where it stands now: it fires on the next close that crosses, not while it's already there.
            now = self._sma_for({}, sym, int(threshold))
            row["now"] = now | {"text": sma_text(sym, kind, now)}
        return row

    def set_active(self, alert_id: int, active: bool, actor: str = "cli") -> dict:
        with session_scope(self.engine) as s:
            a = s.get(Alert, alert_id)
            if a is None or not access.is_mine(s, a.account_id):
                raise ArgusError("NOT_FOUND", f"No alert {alert_id}.")
            a.active = active
            s.add(AuditLog(actor=actor, action="enable" if active else "disable", entity="alert", entity_id=str(a.id)))
        return self._row(a, self._split_for(a, self._known_splits([a])))

    def close_position(self, symbol: str, actor: str = "cli", dry_run: bool = False) -> list[int]:
        """Switch off your active alerts tied to holding `symbol` (CLOSES_WITH_POSITION) once you've sold
        it all; they stay listed as inactive. Returns their ids."""
        with session_scope(self.engine) as s:
            alerts = list(s.scalars(select(Alert).where(
                access.owned(s, Alert.account_id), Alert.active.is_(True), Alert.symbol == symbol,
                Alert.kind.in_(CLOSES_WITH_POSITION)).order_by(Alert.id)))
            if not dry_run:
                for a in alerts:
                    a.active = False
                    s.add(AuditLog(actor=actor, action="disable", entity="alert", entity_id=str(a.id),
                                   after={"reason": "position closed"}))
            return [a.id for a in alerts]

    def list(self, include_inactive: bool = False, now: bool = True) -> list[dict]:
        """Your alerts; with `now`, each active price or moving-average alert carries where the last
        completed session's close stands against its level (level_now), other kinds `now: null`. A price
        alert set before a split also has `split` (split_basis), and its label and `now` use the level on
        today's share basis; a held one's `now` gives the reason instead."""
        found = self._list(include_inactive)
        if not now:
            return [self._row(a) | fired for a, fired in found]
        alerts = [a for a, _ in found]
        closes = self._closes_for(sorted({a.symbol for a in alerts
                                          if a.active and KINDS[a.kind].needs in ("sma", "level")}))
        known = self._known_splits(alerts)  # after the closes: downloading those is how Argus learns of splits
        out = []
        for a, fired in found:
            split = self._split_for(a, known)
            at = None
            if split and split["status"] == "held":
                at = {"reason": split["text"]}
            elif a.active and a.symbol in closes:
                at = level_now(a.kind, split["level"] if split else a.threshold, closes[a.symbol])
            out.append(self._row(a, split) | fired | {"now": at})
        return out

    def _known_splits(self, alerts: list[Alert], quotes: dict[str, Quote] | None = None) -> tuple[dict, dict, dict]:
        """What self.splits says about the symbols of the price-level alerts among `alerts`. Without
        `quotes` it asks for those of the active ones; alerts that are off aren't judged, so need none."""
        level = [a for a in alerts if KINDS[a.kind].needs == "level"]
        if not level or not self.splits:
            return {}, {}, {}
        if quotes is None:
            active = sorted({a.symbol for a in level if a.active})
            quotes = self.splits(active)[2] if active else {}
        syms = sorted({a.symbol for a in level})
        return self.splits(syms, {s: quotes[s] for s in syms if s in quotes})

    @staticmethod
    def _split_for(a: Alert, known: tuple[dict, dict, dict]) -> dict | None:
        """split_basis for one alert; None for kinds that aren't a price level."""
        if KINDS[a.kind].needs != "level":
            return None
        reported, possible, quotes = known
        q = quotes.get(a.symbol) if a.active else None
        return split_basis(a.symbol, a.threshold, a.created_at, reported.get(a.symbol, []),
                           possible.get(a.symbol) if q else None, session_date(q.as_of) if q else None)

    def _closes_for(self, symbols: list[str]) -> dict[str, tuple[list[date], list[float]] | str]:
        """Closes per symbol in one batch (cached bars, one download per symbol at most); a symbol whose
        history can't be had maps to the reason."""
        if not symbols or not self.closes:
            return {s: "no daily closes" for s in symbols}
        try:
            got: dict = self.closes(symbols)
        except ArgusError:  # one symbol's download failed the batch: find which, one at a time
            got = {}
            for sym in symbols:
                try:
                    got |= self.closes([sym])
                except ArgusError as e:
                    got[sym] = e.message
        return {s: got.get(s) or "no daily closes" for s in symbols}

    def _list(self, include_inactive: bool) -> list[tuple[Alert, dict]]:
        """Your alerts, each with {"last_fired": ...} once it has fired."""
        with session_scope(self.engine) as s:
            q = select(Alert).where(access.owned(s, Alert.account_id)).order_by(Alert.symbol, Alert.id)
            if not include_inactive:
                q = q.where(Alert.active.is_(True))
            alerts = list(s.scalars(q))
            last = {}
            for ev in s.scalars(select(AlertEvent).where(AlertEvent.alert_id.in_([a.id for a in alerts]))
                                .order_by(AlertEvent.ts)):
                last[ev.alert_id] = ev
            return [(a, {"last_fired": {"session_date": last[a.id].session_date.isoformat(),
                                            "message": last[a.id].message}} if a.id in last else {})
                    for a in alerts]

    def fired(self, since: date) -> list[dict]:
        with session_scope(self.engine) as s:
            rows = s.execute(select(AlertEvent, Alert).join(Alert, Alert.id == AlertEvent.alert_id)
                             .where(AlertEvent.session_date >= since, access.owned(s, Alert.account_id))
                             .order_by(AlertEvent.ts.desc()))
            return [{"alert_id": a.id, "account_id": a.account_id, "symbol": a.symbol, "kind": a.kind, "threshold": a.threshold,
                     "session_date": ev.session_date.isoformat(), "ts": ev.ts.isoformat(), "value": ev.value,
                     "message": ev.message, "note": a.note} | ({"detail": ev.detail} if ev.detail else {})
                    for ev, a in rows]

    def evaluate(self, quotes: dict[str, Quote], metrics: Callable[[str], dict], costs: Callable[[int], dict[str, float]],
                 next_earnings: dict[str, date], session_date: date) -> list[dict]:
        """Check every active alert you can see (all, for SYSTEM); record and return the ones that newly
        fired this session. `costs(account_id)` is that account's average cost per symbol."""
        new = []
        with session_scope(self.engine) as s:
            alerts = list(s.scalars(select(Alert).where(Alert.active.is_(True), access.owned(s, Alert.account_id))))
            done = {ev.alert_id for ev in s.scalars(select(AlertEvent).where(AlertEvent.session_date == session_date))}
            last_fired = dict(s.execute(select(AlertEvent.alert_id, func.max(AlertEvent.session_date)).where(
                AlertEvent.alert_id.in_([a.id for a in alerts if KINDS[a.kind].needs == "sma"]))
                .group_by(AlertEvent.alert_id)).all())
        states: dict[tuple[str, int], dict] = {}
        known = self._known_splits(alerts, quotes)
        for a in alerts:
            if a.id in done:
                continue
            if KINDS[a.kind].needs == "sma":
                m = self._sma_for(states, a.symbol, int(a.threshold))
                res = check(a.kind, a.threshold, None, m, None, None, session_date)
                if not res or not res[0]:
                    continue
                since = date.fromisoformat(m["since"])
                # Once per crossing: the crossing session must close after the alert was made (not one it
                # was already past) and come after the last time this alert fired.
                if since < trade_session(a.created_at) or last_fired.get(a.id, date.min) >= since:
                    continue
                _, value, msg = res
                new += self._record(a, session_date, value, msg,
                                    {k: m[k] for k in ("period", "session", "close", "sma", "since")})
                continue
            if KINDS[a.kind].needs == "level":
                if a.symbol in quotes:
                    new += self._evaluate_level(a, quotes[a.symbol], known, session_date)
                continue
            m = metrics(a.symbol) if KINDS[a.kind].needs == "fundamentals" else {}
            cost = costs(a.account_id).get(a.symbol) if KINDS[a.kind].needs == "cost" else None
            res = check(a.kind, a.threshold, quotes.get(a.symbol), m, cost,
                        next_earnings.get(a.symbol), session_date)
            if not res or not res[0]:
                continue
            _, value, msg = res
            new += self._record(a, session_date, value, msg)
        return new

    def _evaluate_level(self, a: Alert, q: Quote, known: tuple[dict, dict, dict], session: date) -> list[dict]:
        """Judge a price-level alert on today's share basis (split_basis) and record it if it fires; a held
        one doesn't. Before it fires, or while it's held, its split knowledge is brought up to date."""
        def judge() -> tuple[dict | None, tuple | None]:
            split = self._split_for(a, known)
            if split and split["status"] == "held":
                return split, None
            return split, check(a.kind, split["level"] if split else a.threshold, q, {}, None, None, session)
        split, res = judge()
        if res and not res[0]:
            return []
        unchecked = None
        if self.confirm:
            q, unchecked = self.confirm(a.symbol, q, a.created_at.astimezone(NY).date())
            known = self._known_splits([a], {a.symbol: q})
            split, res = judge()
        if not res or not res[0]:
            return []
        _, value, msg = res
        if split:
            msg += f". {split['text']}"
        if unchecked:
            msg += f". Couldn't check for a split since it was set: {unchecked}"
        return self._record(a, session, value, msg, {"split": split} if split else None)

    def _sma_for(self, states: dict, symbol: str, period: int) -> dict:
        if (symbol, period) not in states:
            try:
                states[symbol, period] = self.sma_state(symbol, period) if self.sma_state else {}
            except ArgusError as e:
                states[symbol, period] = {"period": period, "reason": e.message}
        return states[symbol, period]

    def _record(self, a: Alert, session_date: date, value: float | None, msg: str, detail: dict | None = None) -> list[dict]:
        message = f"{a.symbol}: {msg}"
        try:
            with session_scope(self.engine) as s:
                s.add(AlertEvent(alert_id=a.id, session_date=session_date, value=value, message=message, detail=detail))
        except IntegrityError:
            return []  # another process recorded it first
        return [{"alert_id": a.id, "account_id": a.account_id, "symbol": a.symbol, "kind": a.kind, "message": message,
                 "note": a.note} | ({"detail": detail} if detail else {})]

    @staticmethod
    def _row(a: Alert, split: dict | None = None) -> dict:
        """`threshold` is as set; the label says the level in force, adjusted for a `split` unless held."""
        k = KINDS[a.kind]
        t = split["level"] if split and split["status"] == "adjusted" else a.threshold
        shown = {"$": f"${t:,.2f}", "%": f"{t:g}%", "x": f"{t:g}x", "days": f"{t:g} days", "sma": f"{t:g}-day"}[k.unit]
        return {"id": a.id, "symbol": a.symbol, "kind": a.kind, "threshold": a.threshold, "unit": k.unit,
                "label": k.label.format(t=shown), "note": a.note, "active": a.active,
                "created_by": a.created_by} | ({"split": split} if split else {})
