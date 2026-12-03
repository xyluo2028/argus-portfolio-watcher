from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta

import pytest

from argus.services.performance import compute_series, summarize


@dataclass
class T:
    id: int
    type: str
    symbol: str
    ts: datetime
    qty: float = 0.0
    price: float = 0.0
    fee: float = 0.0
    amount: float = 0.0


D = [date(2026, 9, d) for d in (21, 22, 23, 24, 25)]


def at(d: date, hour=20):  # 16:00 ET
    return datetime(d.year, d.month, d.day, hour, tzinfo=UTC)


def test_opening_lot_enters_at_market_value_not_cost():
    closes = {"X": {D[0]: 200, D[1]: 210}}
    pts = compute_series([T(1, "OPENING", "X", at(D[0]), 10, 50)], D[:2], closes)
    assert pts[0].ret == pytest.approx(0)          # no fake gain from the $50 cost
    assert pts[1].ret == pytest.approx(0.05)
    assert pts[1].index == pytest.approx(1.05)


def test_buy_in_middle_is_a_flow_not_performance():
    closes = {"X": {D[0]: 100, D[1]: 100, D[2]: 110}}
    txns = [T(1, "BUY", "X", at(D[0]), 10, 100), T(2, "BUY", "X", at(D[1]), 10, 100)]
    pts = compute_series(txns, D[:3], closes)
    assert [round(p.ret, 6) for p in pts] == [0, 0, 0.1]
    assert pts[-1].value == 2200


def test_buy_below_close_counts_the_same_day_gain():
    pts = compute_series([T(1, "BUY", "X", at(D[0]), 10, 90)], D[:1], {"X": {D[0]: 99}})
    assert pts[0].ret == pytest.approx(0.1)


def test_sell_proceeds_leave_the_portfolio():
    closes = {"X": {D[0]: 100, D[1]: 120}}
    txns = [T(1, "BUY", "X", at(D[0]), 10, 100), T(2, "SELL", "X", at(D[1]), 5, 120)]
    pts = compute_series(txns, D[:2], closes)
    assert pts[1].value == 600
    assert pts[1].ret == pytest.approx(0.2)  # (600 + 600 proceeds) / 1000 - 1


def test_buy_at_the_close_that_rose_from_its_fill_never_lowers_the_day():
    # B-174 (r023): a buy stamped 16:00 ET is end-of-session money, so the day's return is the gain,
    # its fill-to-close move included, over what was invested when the session began.
    closes = {"X": {D[0]: 100, D[1]: 110}, "Y": {D[1]: 99}}
    held = [T(1, "BUY", "X", at(D[0]), 10, 100)]
    alone = compute_series(held, D[:2], closes)
    pts = compute_series([*held, T(2, "BUY", "Y", at(D[1]), 5, 90)], D[:2], closes, {D[0]: 500, D[1]: 520}, "SPY")
    assert alone[1].ret == pytest.approx(0.10)
    assert pts[1].ret == pytest.approx((10 * 10 + 5 * 9) / 1000)  # not 145 / (1000 + 450)
    assert pts[1].flow_in == pytest.approx(450)
    s = summarize(pts, inception=True)
    assert s["twr_pct"] >= summarize(alone, inception=True)["twr_pct"]
    assert s["benchmark_pct"] == pytest.approx(4.0)  # the benchmark's own close to close
    # A buy at its closing price changes nothing.
    flat = compute_series([*held, T(2, "BUY", "Y", at(D[1]), 5, 99)], D[:2], closes)
    assert flat[1].ret == pytest.approx(alone[1].ret)


def test_sell_at_the_close_is_an_end_of_session_flow_too():
    # The mirror: the shares sold count from the prior close to their fill, over the session's start.
    closes = {"X": {D[0]: 100, D[1]: 110}}
    txns = [T(1, "BUY", "X", at(D[0]), 10, 100), T(2, "SELL", "X", at(D[1]), 4, 105)]
    pts = compute_series(txns, D[:2], closes)
    assert pts[1].ret == pytest.approx((6 * 10 + 4 * 5) / 1000)


def test_buys_bigger_than_the_session_start_join_the_base():
    # One $100 share left, then $1000 bought at the close: measured over the start alone that buy's
    # 1% would read as a 10% day, so the fills join the base.
    closes = {"X": {D[0]: 100, D[1]: 100}, "Y": {D[1]: 101}}
    txns = [T(1, "BUY", "X", at(D[0]), 1, 100), T(2, "BUY", "Y", at(D[1]), 10, 100)]
    pts = compute_series(txns, D[:2], closes)
    assert pts[1].ret == pytest.approx(1110 / 1100 - 1)


def test_dividend_counts_as_return():
    closes = {"X": {D[0]: 100, D[1]: 100}}
    txns = [T(1, "BUY", "X", at(D[0]), 10, 100), T(2, "DIVIDEND", "X", at(D[1]), amount=10)]
    assert compute_series(txns, D[:2], closes)[1].ret == pytest.approx(0.01)


def test_split_adjusted_closes_with_recorded_split():
    # Yahoo closes are split-adjusted backwards: a 4:1 split on D[2] shows 25 before and after.
    closes = {"X": {D[0]: 25, D[1]: 25, D[2]: 25}}
    txns = [T(1, "BUY", "X", at(D[0]), 10, 100), T(2, "SPLIT", "X", at(D[2], 13), qty=4)]
    pts = compute_series(txns, D[:3], closes)
    assert [round(p.value) for p in pts] == [1000, 1000, 1000]
    assert all(abs(p.ret) < 1e-9 for p in pts)


def test_weekend_trade_maps_to_next_session_and_benchmark_rebased():
    closes = {"X": {D[0]: 100, D[1]: 100}}
    pts = compute_series([T(1, "BUY", "X", datetime(2026, 9, 20, 15, tzinfo=UTC), 1, 100)], D[:2], closes,
                         bench={D[0]: 500, D[1]: 505})
    assert pts[0].d == D[0] and pts[0].bench_index == 1.0 and pts[1].bench_index == pytest.approx(1.01)


def test_summary_stats():
    closes = {"X": {D[0]: 100, D[1]: 110, D[2]: 99, D[3]: 108.9, D[4]: 108.9}}
    pts = compute_series([T(1, "BUY", "X", at(D[0]), 1, 100)], D, closes, bench={d: 100 + i for i, d in enumerate(D)})
    s = summarize(pts)
    assert s["twr_pct"] == pytest.approx(8.9)
    assert s["max_drawdown_pct"] == pytest.approx(-10)
    assert s["benchmark_pct"] == pytest.approx(4)
    assert s["excess_pct"] == pytest.approx(4.9)
    assert s["cagr_pct"] is None
    assert s["gain"] == pytest.approx(8.9)


def test_volatility_and_sharpe_withheld_on_a_short_series():
    # 4 daily returns: annualizing them gives a meaningless Sharpe, so both are null with a reason.
    closes = {"X": {D[0]: 100, D[1]: 110, D[2]: 99, D[3]: 108.9, D[4]: 108.9}}
    s = summarize(compute_series([T(1, "BUY", "X", at(D[0]), 1, 100)], D, closes))
    assert s["volatility_pct"] is None and s["sharpe"] is None
    assert s["risk_sessions"] == 4
    assert s["risk_note"] == "needs 20 sessions, has 4"


def test_volatility_and_sharpe_from_20_sessions():
    days = [date.fromordinal(date(2026, 8, 3).toordinal() + i) for i in range(21)]
    closes = {"X": {d: 100 * (1.01 if i % 2 else 1.0) * (1 + i / 1000) for i, d in enumerate(days)}}
    s = summarize(compute_series([T(1, "BUY", "X", at(days[0]), 1, 100)], days, closes))
    assert s["risk_sessions"] == 20 and s["risk_note"] is None
    assert s["volatility_pct"] > 0 and s["sharpe"] is not None
    # One session fewer and they're withheld again.
    assert summarize(compute_series([T(1, "BUY", "X", at(days[0]), 1, 100)], days[:20], closes))["sharpe"] is None


def test_summary_on_day_one_counts_the_purchase_as_invested():
    # Bought today at 100 + 1 fee, closed at 99: the slice starts before the buy.
    pts = compute_series([T(1, "BUY", "X", at(D[0]), 10, 100, fee=1)], D[:1], {"X": {D[0]: 99}})
    s = summarize(pts, inception=True)
    assert s["start_value"] == 0 and s["end_value"] == pytest.approx(990)
    assert s["net_invested"] == pytest.approx(1001)
    assert s["gain"] == pytest.approx(-11)  # = unrealized P&L
    assert s["twr_pct"] == pytest.approx((990 / 1001 - 1) * 100)


def test_summary_of_a_later_slice_starts_at_its_first_close():
    closes = {"X": {D[0]: 99, D[1]: 108.9}}
    pts = compute_series([T(1, "BUY", "X", at(D[0]), 10, 100)], D[:2], closes)
    s = summarize(pts[1:])
    assert s["start_value"] == pytest.approx(1089) and s["net_invested"] == 0 and s["gain"] == 0
    s = summarize(pts)
    assert s["start_value"] == pytest.approx(990) and s["gain"] == pytest.approx(99)
    assert s["twr_pct"] == pytest.approx(10)


def test_dividend_on_its_ex_date_offsets_the_price_drop():
    # Price-only closes fall by the dividend on the ex-date; as income that day nets to zero.
    closes = {"X": {D[0]: 100, D[1]: 99}}
    txns = [T(1, "BUY", "X", at(D[0]), 10, 100), T(2, "DIVIDEND", "X", at(D[1], 4), amount=10)]
    pts = compute_series(txns, D[:2], closes)
    assert pts[1].ret == pytest.approx(0) and pts[1].flow_out == 10
    assert summarize(pts, inception=True)["gain"] == pytest.approx(0)


def test_after_close_buy_is_invested_from_the_next_session():
    # 22:15 ET on D[0] is after the close: the flow belongs to D[1] and D[0]'s return ignores it.
    closes = {"X": {D[0]: 100, D[1]: 110}}
    txns = [T(1, "OPENING", "X", at(D[0], 15), 10, 50), T(2, "BUY", "X", datetime(2026, 9, 22, 2, 15, tzinfo=UTC), 1, 101)]
    pts = compute_series(txns, D[:2], closes)
    assert pts[0].flow_in == pytest.approx(1000) and pts[0].value == pytest.approx(1000)
    assert pts[1].flow_in == pytest.approx(101)
    assert pts[1].ret == pytest.approx(11 * 110 / (1000 + 101) - 1)


def test_after_close_sell_still_holds_the_shares_through_the_session():
    # Sold 22:18 ET on D[1]: D[1]'s step is the 18 shares' move, matching the summary's Day P&L (B-117).
    closes = {"X": {D[0]: 100, D[1]: 95, D[2]: 97}}
    txns = [T(1, "OPENING", "X", at(D[0], 15), 18, 50), T(2, "SELL", "X", datetime(2026, 9, 23, 2, 18, tzinfo=UTC), 6, 95)]
    pts = compute_series(txns, D[:3], closes)
    assert pts[1].flow_out == pytest.approx(0) and pts[1].value - pts[0].value == pytest.approx(18 * -5)
    assert pts[2].flow_out == pytest.approx(6 * 95) and pts[2].value == pytest.approx(12 * 97)


# -- B-134: the last session's close from quotes while Yahoo lags its daily bar -------------------

OCT = [date(2026, 10, d) for d in (20, 21, 22, 23)]


def _session_quote(sym, price, prev, d=OCT[-1]):
    from argus.market_calendar import NY
    from argus.providers.base import Quote
    return Quote(sym, price, prev, prev, price, prev, datetime.combine(d, time(16, 5), NY), "fake")


def test_session_close_from_quote_only_extends_history():
    from argus.services.market import session_close_from_quote
    q = _session_quote("X", 110, 102)
    assert session_close_from_quote(OCT[2], q, OCT[3]) == 110          # history a session behind: filled
    assert session_close_from_quote(OCT[3], q, OCT[3]) is None         # the real bar is there
    assert session_close_from_quote(None, q, OCT[3]) is None           # nothing to extend
    assert session_close_from_quote(OCT[2], _session_quote("X", 110, 102, OCT[2]), OCT[3]) is None  # older quote


def _perf_argus(make_argus, monkeypatch, closes, spy_quote):
    import argus.app as app_mod
    from argus.services.portfolio import TxnInput

    class Provider:
        name = "fake"

        def get_quotes(self, symbols):
            return {"SPY": spy_quote} if "SPY" in symbols else {}

    a = make_argus([Provider()])
    a.portfolios.create_portfolio("p")
    a.portfolios.add_transactions("p", [TxnInput("BUY", "X", at(OCT[0], 18), 10, 100)])
    monkeypatch.setattr(app_mod, "market_status", lambda *_: {"last_session": OCT[-1].isoformat(), "session": "closed",
                                                              "is_trading_day": False})
    monkeypatch.setattr(app_mod, "sessions_between", lambda s, e: [d for d in OCT if s <= d <= e])
    monkeypatch.setattr(a.market, "daily_closes_many", lambda syms, start: {s: dict(c) for s, c in closes.items()})
    return a


def test_performance_values_the_last_session_from_quotes_until_its_bar_arrives(make_argus, monkeypatch):
    """Yahoo's daily bars end a session before the quotes' session: that session is valued at the
    quotes' close, the benchmark too, so the last step equals Day P&L and excess return isn't null."""
    closes = {"X": dict(zip(OCT[:3], (100, 101, 102))), "SPY": dict(zip(OCT[:3], (600, 603, 606)))}
    x = _session_quote("X", 110, 102)
    a = _perf_argus(make_argus, monkeypatch, closes, _session_quote("SPY", 612, 606))
    perf = a.performance("p", live_quotes={"X": x})
    last, prev = perf["series"][-1], perf["series"][-2]
    assert last["d"] == "2026-10-23" and last["value"] == pytest.approx(1100)
    assert last["bench_pct"] == pytest.approx(2.0)
    assert perf["summary"]["benchmark_pct"] == pytest.approx(2.0) and perf["summary"]["excess_pct"] is not None
    assert perf["closes_from_quotes"] == {"date": "2026-10-23", "symbols": ["SPY", "X"]}
    day_pnl = a.portfolio("p", live_quotes={"X": x})["totals"]["day_pnl"]
    assert last["value"] - prev["value"] == pytest.approx(day_pnl) == pytest.approx(80)
    assert len(perf["series"]) == len(OCT)  # the filled close is one point, used once
    assert 10 * 110 not in [p["value"] for p in perf["series"][:-1]]


def test_performance_uses_the_real_bar_once_it_is_stored(make_argus, monkeypatch):
    closes = {"X": dict(zip(OCT, (100, 101, 102, 108))), "SPY": dict(zip(OCT, (600, 603, 606, 609)))}
    a = _perf_argus(make_argus, monkeypatch, closes, _session_quote("SPY", 612, 606))
    perf = a.performance("p", live_quotes={"X": _session_quote("X", 110, 102)})
    assert perf["series"][-1]["value"] == pytest.approx(1080) and perf["series"][-1]["bench_pct"] == pytest.approx(1.5)
    assert perf["closes_from_quotes"] is None


def test_earnings_reaction_after_the_close_uses_the_report_days_close_from_the_quote(make_argus, monkeypatch):
    """An after-close report on the last session, whose daily bar Yahoo hasn't published: the base is
    that session's close from the quote, not the day before's, so after hours shows the real move."""
    from dataclasses import replace

    from argus.errors import ArgusError
    from argus.market_calendar import NY, market_status
    from argus.providers.base import Bar

    report = date.fromisoformat(market_status()["last_session"])  # real dates: the after-hours path is recent-only
    bars = [Bar(datetime.combine(report - timedelta(days=k), time(), NY), 135, 136, 134, 135.27, 1e6) for k in (2, 1)]
    q = replace(_session_quote("DUOL", 128.0, 135.27, report), ext_price=143.29, ext_session="post",
                ext_as_of=datetime.combine(report, time(19), NY))
    a = make_argus()
    monkeypatch.setattr(a.market, "get_financials", lambda *a_, **k: (_ for _ in ()).throw(ArgusError("NOT_CONFIGURED", "x")))
    monkeypatch.setattr(a.market, "get_history", lambda *a_: bars)
    monkeypatch.setattr(a.market, "get_quotes", lambda syms, *a_: ({"DUOL": q}, {}))
    monkeypatch.setattr(a.events, "report_history", lambda s: [{"date": report.isoformat(), "hour": "amc",
                                                               "eps_estimate": 0.8, "eps_actual": 1.0}])
    monkeypatch.setattr(a.events, "refresh", lambda syms: {"failed": []})
    monkeypatch.setattr(a.events, "between", lambda *a_: [])
    monkeypatch.setattr(a.events, "results_history", lambda s: [])
    r = a.earnings_history("DUOL")["reports"][0]["reaction"]
    assert (r["base_date"], r["base_close"]) == (report.isoformat(), 128.0)
    assert r["close_pct"] == pytest.approx((143.29 / 128 - 1) * 100) and r["label"] == "after hours"

    # Once the real bar is stored, it's the base.
    bars.append(Bar(datetime.combine(report, time(), NY), 135, 136, 127, 127.5, 1e6))
    r = a.earnings_history("DUOL")["reports"][0]["reaction"]
    assert r["base_close"] == 127.5


# B-053: on the first session the benchmark runs over the same window as the portfolio, from the fills.
NOV = [date(2026, 11, 13), date(2026, 11, 16)]


def test_first_day_benchmark_starts_at_its_own_fill_when_bought():
    # Bought SPY at 752.66 and X at 100 intraday; SPY closed 754.37 (prior close 757.12 is irrelevant).
    txns = [T(1, "BUY", "SPY", at(NOV[0], 18), 2, 752.66), T(2, "BUY", "X", at(NOV[0], 18), 10, 100)]
    closes = {"SPY": {NOV[0]: 754.37}, "X": {NOV[0]: 101}}
    pts = compute_series(txns, NOV[:1], closes, closes["SPY"], "SPY", bench_mid=760)
    s = summarize(pts, inception=True)
    bench = 754.37 / 752.66 - 1
    assert s["benchmark_pct"] == pytest.approx(bench * 100)
    assert s["twr_pct"] == pytest.approx((2 * 754.37 + 1010) / (2 * 752.66 + 1000) * 100 - 100)
    assert s["excess_pct"] == pytest.approx(s["twr_pct"] - s["benchmark_pct"])
    # Later days chain on from that start, not from the first close.
    closes2 = {"SPY": {NOV[0]: 754.37, NOV[1]: 760}, "X": {NOV[0]: 101, NOV[1]: 101}}
    pts = compute_series(txns, NOV, closes2, closes2["SPY"], "SPY", bench_mid=760)
    assert summarize(pts, inception=True)["benchmark_pct"] == pytest.approx((760 / 752.66 - 1) * 100)
    # A slice starting at a later close still compares close to close.
    assert summarize(pts)["benchmark_pct"] == pytest.approx((760 / 754.37 - 1) * 100)


def test_first_day_benchmark_not_held_starts_at_its_session_mid():
    pts = compute_series([T(1, "BUY", "X", at(NOV[0], 18), 10, 100)], NOV[:1], {"X": {NOV[0]: 101}},
                         {NOV[0]: 754.37}, "SPY", bench_mid=(758 + 750) / 2)
    s = summarize(pts, inception=True)
    assert s["benchmark_pct"] == pytest.approx((754.37 / 754 - 1) * 100)
    assert s["excess_pct"] == pytest.approx(1 - (754.37 / 754 - 1) * 100)
    # No range known: the benchmark starts at the first close, as before.
    pts = compute_series([T(1, "BUY", "X", at(NOV[0], 18), 10, 100)], NOV[:1], {"X": {NOV[0]: 101}},
                         {NOV[0]: 754.37}, "SPY")
    assert summarize(pts, inception=True)["benchmark_pct"] == 0


def test_first_day_of_opening_lots_starts_the_benchmark_at_the_close():
    # OPENING lots enter at the close, so the portfolio's first day is flat; so is the benchmark's.
    pts = compute_series([T(1, "OPENING", "X", at(NOV[0], 18), 10, 50)], NOV[:1], {"X": {NOV[0]: 101}},
                         {NOV[0]: 754.37}, "SPY", bench_mid=754)
    s = summarize(pts, inception=True)
    assert s["twr_pct"] == pytest.approx(0) and s["benchmark_pct"] == pytest.approx(0)


def _first_day_argus(make_argus, monkeypatch, buy_spy: bool):
    import argus.app as app_mod
    from argus.market_calendar import NY
    from argus.providers.base import Quote
    from argus.services.portfolio import TxnInput

    spy = Quote("SPY", 754.37, 757.12, 756, 758, 750, datetime.combine(NOV[0], time(16, 5), NY), "fake")
    x = Quote("X", 101, 99, 99, 102, 98, datetime.combine(NOV[0], time(16, 5), NY), "fake")

    class Provider:
        name = "fake"

        def get_quotes(self, symbols):
            return {s: q for s, q in (("SPY", spy), ("X", x)) if s in symbols}

    a = make_argus([Provider()])
    a.portfolios.create_portfolio("p")
    buys = [TxnInput("BUY", "X", at(NOV[0], 18), 10, 100)]
    if buy_spy:
        buys.append(TxnInput("BUY", "SPY", at(NOV[0], 18), 2, 752.66))
    a.portfolios.add_transactions("p", buys)
    monkeypatch.setattr(app_mod, "market_status", lambda *_: {"last_session": NOV[0].isoformat(), "session": "closed",
                                                              "is_trading_day": False})
    monkeypatch.setattr(app_mod, "sessions_between", lambda s, e: [d for d in NOV if s <= d <= e])
    monkeypatch.setattr(a.market, "daily_closes_many",
                        lambda syms, start: {s: {NOV[0]: {"SPY": 754.37, "X": 101}[s]} for s in syms})
    monkeypatch.setattr(a.market, "session_range", lambda sym, d: (758, 750) if (sym, d) == ("SPY", NOV[0]) else None)
    return a, {"SPY": spy, "X": x}


@pytest.mark.parametrize("buy_spy", [True, False])
def test_first_day_performance_and_dashboard_measure_the_benchmark_from_the_fills(make_argus, monkeypatch, buy_spy):
    a, quotes = _first_day_argus(make_argus, monkeypatch, buy_spy)
    start = 752.66 if buy_spy else 754.0  # its own fill, else the session mid (758 + 750) / 2
    bench = (754.37 / start - 1) * 100
    perf = a.performance("p", live_quotes=quotes)
    s = perf["summary"]
    assert s["benchmark_pct"] == pytest.approx(bench)
    assert s["excess_pct"] == pytest.approx(s["twr_pct"] - bench)
    assert perf["series"][-1]["bench_pct"] == pytest.approx(bench)  # the chart agrees with the stat
    # The Dashboard tile compares the same window: the whole base was bought today, so it matches.
    t = a.portfolio("p", live_quotes=quotes)["totals"]
    assert t["bought_in_session"] and t["benchmark_day_pct"] == pytest.approx(bench)
    assert t["day_pnl_pct"] == pytest.approx(s["twr_pct"])


def test_dashboard_benchmark_day_change_blends_held_and_bought_today():
    from argus.services.portfolio import PortfolioService
    from argus.market_calendar import NY
    from argus.providers.base import Quote
    from argus.services.lots import Lot, PositionState

    q = Quote("SPY", 101, 100, 100, 104, 98, datetime.combine(NOV[0], time(16, 5), NY), "fake")
    # $3000 held through the prior close, $1000 bought today: SPY's mid is 101, so that part is flat.
    pct = PortfolioService._benchmark_day_pct("SPY", {}, {"SPY": q}, 4000, 1000)
    assert pct == pytest.approx(3000 / 4000 * 1.0)
    # Nothing bought today: the plain day change.
    assert PortfolioService._benchmark_day_pct("SPY", {}, {"SPY": q}, 4000, 0) == pytest.approx(1.0)
    # SPY itself bought today at 100.5: that fill is the reference.
    pos = PositionState("SPY", lots=[Lot(1, "SPY", datetime.combine(NOV[0], time(11), NY), "BUY", 2, 100.5)])
    assert PortfolioService._benchmark_day_pct("SPY", {"SPY": pos}, {"SPY": q}, 1000, 1000) == pytest.approx(
        (101 / 100.5 - 1) * 100)
