"""Portfolio performance: daily value, time-weighted return (TWR), benchmark comparison.

Portfolios hold positions only (no cash), so each day's return treats money moving in
and out of positions as external flows:

    r_d = (V_d + Out_d - In_d) / (V_{d-1} + Pre_d) - 1

    In_d  = buy cost (incl. fees) + OPENING lots at that day's close, made in session d
    Pre_d = the same for money that came in before d's NY date (after the prior close,
            weekends): it was invested from the session's start (B-046)
    Out_d = sell proceeds (net of fees) + dividends - standalone fees
    V_d   = sum(qty held at the close of d * close_d)

Money moved in the session is an end-of-session flow (B-174), sells and buys alike: a buy
adds its fill-to-close move to the day's gain but not its cost to the base, so the day's
return is over what was invested when the session began, and a buy that rose from fill to
close never lowers it. (The sim fills at 16:00 ET, the close itself, where this is exact.)
When the session's buys outweigh that starting value (a first day, an all-but-empty
portfolio), the fills join the base instead, (V_d + Out_d) / (V_{d-1} + Pre_d + In_d) - 1,
so a small start can't turn a big buy's move into a runaway return; see `day_base`.

OPENING lots enter at market value, not their (old) cost, so importing a holding
bought years ago doesn't show up as a one-day gain. Chaining (1 + r_d) gives the
TWR index; deposits never count as performance.

Closes are split-adjusted (Yahoo), so quantities before a recorded SPLIT are scaled
by the split ratio to stay on the same basis. Closes stored before Yahoo adjusted them
still jump by the ratio on the split day; for those the quantities aren't scaled.

The benchmark is measured over the same window as the portfolio (B-053). From inception the
portfolio's first day runs from its fills to the close, so the benchmark's first day does too:
from the benchmark's own average fill price that session when the portfolio bought it, otherwise
from its session mid, (high + low) / 2, a neutral stand-in for "when during the day the buys
filled" (daily bars carry no fill times). A first day of OPENING lots only enters at the close,
so the benchmark starts at that close, as it does when no range is known.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Iterable

from argus.market_calendar import NY, trade_session
from argus.models import TxnType
from argus.services.lots import TxnLike
from argus.services.splits import unadjusted

TRADING_DAYS = 252
# Annualized volatility and Sharpe from fewer daily returns than this are noise (a 4-session
# Sharpe of 3+ says nothing), so they're withheld with a reason instead.
MIN_RISK_SESSIONS = 20


@dataclass
class DayPoint:
    d: date
    value: float
    flow_in: float
    flow_out: float
    ret: float | None  # daily TWR return; None before the first holding
    index: float  # cumulative TWR index, starts at 1.0
    bench_index: float | None


def txn_session(ts: datetime, sessions: list[date]) -> date | None:
    """The trading session a transaction settles into: its NY date, or the next session if it was made
    after that day's close (after-hours money is invested from the next session on)."""
    d = trade_session(ts)
    for s in sessions:
        if s >= d:
            return s
    return None


def session_mid(high: float | None, low: float | None) -> float | None:
    return (high + low) / 2 if high and low else None


def day_base(start: float, in_session: float) -> tuple[float, bool]:
    """The base a session's return is measured on (module docstring), and whether the money bought in
    the session is an end-of-session flow on it: the session's starting value, unless the buys exceed
    it, then starting value plus the buys at their fills."""
    if start > 1e-9 and in_session <= start:
        return start, True
    return start + in_session, False


def benchmark_fill_ref(fills: list[tuple[float, float]], mid: float | None) -> float | None:
    """Where the benchmark starts for money put to work at fills during a session: the share-weighted
    average of the benchmark's own `fills` (qty, price) that session, else its session `mid`."""
    shares = sum(q for q, _ in fills)
    if shares > 0:
        return sum(q * px for q, px in fills) / shares
    return mid


def _split_factors(txns: list[TxnLike]) -> dict[str, list[tuple[date, float]]]:
    out: dict[str, list[tuple[date, float]]] = {}
    for t in txns:
        if t.type == TxnType.SPLIT:
            out.setdefault(t.symbol, []).append((t.ts.astimezone(NY).date(), t.qty))
    return out


def compute_series(txns: Iterable[TxnLike], sessions: list[date], closes: dict[str, dict[date, float]],
                   bench: dict[date, float] | None = None, bench_symbol: str | None = None,
                   bench_mid: float | None = None) -> list[DayPoint]:
    """Replay transactions over `sessions` (ascending trading days).

    `bench_symbol` and `bench_mid` (the benchmark's mid on the first session) start the benchmark
    where the portfolio's first day is measured from (module docstring); without them it starts at
    the first close."""
    txns = sorted(txns, key=lambda t: (t.ts, t.id or 0))
    if not txns or not sessions:
        return []
    splits = {sym: [(d, r) for d, r in ev if not unadjusted(closes.get(sym, {}), d, r)]
              for sym, ev in _split_factors(txns).items()}

    def adj(sym: str, when: date) -> float:
        # Pre-split quantities are scaled up to match split-adjusted closes.
        f = 1.0
        for d, ratio in splits.get(sym, []):
            if d > when:
                f *= ratio
        return f

    by_day: dict[date, list[TxnLike]] = {}
    for t in txns:
        s = txn_session(t.ts, sessions)
        if s is not None:
            by_day.setdefault(s, []).append(t)

    qty: dict[str, float] = {}
    last_close: dict[str, float] = {}
    prev_value = 0.0
    index = 1.0
    bench_base = None
    points: list[DayPoint] = []
    started = False

    for d in sessions:
        for sym, series in closes.items():
            if d in series:
                last_close[sym] = series[d]
        pre_in = in_session = flow_out = 0.0
        for t in by_day.get(d, []):
            kind = TxnType(t.type)
            if kind in (TxnType.BUY, TxnType.OPENING):
                qty[t.symbol] = qty.get(t.symbol, 0.0) + t.qty
                amount = (t.qty * t.price + (t.fee or 0.0) if kind == TxnType.BUY
                          else t.qty * adj(t.symbol, d) * last_close.get(t.symbol, t.price))
                if (t.ts if t.ts.tzinfo else t.ts.replace(tzinfo=UTC)).astimezone(NY).date() < d:
                    pre_in += amount
                else:
                    in_session += amount
            elif kind == TxnType.SELL:
                qty[t.symbol] = qty.get(t.symbol, 0.0) - t.qty
                flow_out += t.qty * t.price - (t.fee or 0.0)
            elif kind == TxnType.DIVIDEND:
                flow_out += t.amount
            elif kind == TxnType.FEE:
                flow_out -= t.amount
            elif kind == TxnType.SPLIT:
                # Share count changes, value doesn't: adj() stops scaling from this day on.
                qty[t.symbol] = qty.get(t.symbol, 0.0) * t.qty

        value = sum(q * adj(sym, d) * last_close.get(sym, 0.0) for sym, q in qty.items() if abs(q) > 1e-9)
        flow_in = pre_in + in_session
        base, end_flow = day_base(prev_value + pre_in, in_session)
        ret = None
        if base > 0:
            ret = (value + flow_out - (in_session if end_flow else 0.0)) / base - 1
            index *= 1 + ret
            started = True
        if started:
            b = None
            if bench and d in bench:
                if bench_base is None:
                    bench_base = (_bench_start(by_day.get(d, []), bench_symbol, bench_mid, adj(bench_symbol or "", d))
                                  if not points else None) or bench[d]
                b = bench[d] / bench_base
            points.append(DayPoint(d, value, flow_in, flow_out, ret, index, b))
        prev_value = value
    return points


def _bench_start(day_txns: list[TxnLike], symbol: str | None, mid: float | None, factor: float) -> float | None:
    """The benchmark's starting price on the portfolio's first session: None (its close) unless that
    day's money went in at fills."""
    if not any(TxnType(t.type) == TxnType.BUY for t in day_txns):
        return None
    # Fill prices are on that day's share basis; closes are split-adjusted, so scale them down alike.
    fills = [(t.qty * factor, t.price / factor) for t in day_txns if TxnType(t.type) == TxnType.BUY and t.symbol == symbol]
    return benchmark_fill_ref(fills, mid)


def summarize(points: list[DayPoint], risk_free_annual: float = 0.0, inception: bool = False) -> dict:
    """Stats over a (possibly rebased) slice of the series.

    A slice normally starts at its first day's close. With `inception` (the slice begins on
    the first flow) it starts before that day's flows instead: value 0, index 1.0, so day
    one's purchases count as invested and its close-vs-cost move counts as gain.
    """
    if not points:
        return {}
    start, end = points[0], points[-1]
    within = points if inception else points[1:]
    start_value = 0.0 if inception else start.value
    start_index = 1.0 if inception else start.index
    rets = [p.ret for p in within if p.ret is not None]
    twr = end.index / start_index - 1
    peak, mdd = start_index, 0.0
    for p in points:
        peak = max(peak, p.index)
        mdd = min(mdd, p.index / peak - 1)
    vol = None
    sharpe = None
    risk_note = None
    if len(rets) < MIN_RISK_SESSIONS:
        risk_note = f"needs {MIN_RISK_SESSIONS} sessions, has {len(rets)}"
    else:
        mean = sum(rets) / len(rets)
        sd = math.sqrt(sum((r - mean) ** 2 for r in rets) / (len(rets) - 1))
        vol = sd * math.sqrt(TRADING_DAYS)
        if sd > 0:
            sharpe = (mean - risk_free_annual / TRADING_DAYS) / sd * math.sqrt(TRADING_DAYS)
    bench = None
    # From inception the benchmark index starts at 1.0 before the first day, like the portfolio's.
    start_bench = 1.0 if inception else start.bench_index
    if start_bench and end.bench_index:
        bench = end.bench_index / start_bench - 1
    days = (end.d - start.d).days
    return {
        "start": start.d.isoformat(),
        "end": end.d.isoformat(),
        "sessions": len(points),
        "twr_pct": twr * 100,
        "benchmark_pct": bench * 100 if bench is not None else None,
        "excess_pct": (twr - bench) * 100 if bench is not None else None,
        "cagr_pct": ((1 + twr) ** (365 / days) - 1) * 100 if days >= 365 else None,
        "max_drawdown_pct": mdd * 100,
        "volatility_pct": vol * 100 if vol is not None else None,
        "sharpe": sharpe,
        # What volatility and Sharpe are measured on: this slice's daily TWR returns, not the
        # 1-year holdings history behind Analysis → Risk.
        "risk_sessions": len(rets),
        "risk_note": risk_note,
        "net_invested": (net := sum(p.flow_in - p.flow_out for p in within)),
        # Dollar profit over the slice: what the positions gained beyond money added.
        "gain": end.value - start_value - net,
        "start_value": start_value,
        "end_value": end.value,
    }
