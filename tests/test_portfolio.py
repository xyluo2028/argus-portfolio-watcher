from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace

import pytest

from argus.errors import ArgusError
from argus.providers.base import Quote
from argus.services.portfolio import TxnInput


def at(y, m, d, h=16):
    return datetime(y, m, d, h, tzinfo=UTC)


@pytest.fixture
def argus(make_argus):
    a = make_argus()
    a.portfolios.create_portfolio("growth")
    return a


def test_dry_run_previews_without_writing(argus):
    r = argus.portfolios.add_transactions("growth", [TxnInput("BUY", "nvda.o", at(2026, 9, 1), 10, 100)], dry_run=True)
    assert r["positions"][0]["after"]["qty"] == 10 and r["positions"][0]["before"]["qty"] == 0
    assert argus.portfolios.list_transactions("growth") == []


def test_idempotency_key_makes_retries_noops(argus):
    item = lambda: TxnInput("BUY", "NVDA", at(2026, 9, 1), 10, 100, external_id="k1")  # noqa: E731
    argus.portfolios.add_transactions("growth", [item()])
    r = argus.portfolios.add_transactions("growth", [item()])
    assert r["skipped_existing"] == ["k1"] and r["inserted_ids"] == []
    assert len(argus.portfolios.list_transactions("growth")) == 1


def test_oversell_rejected_and_nothing_written(argus):
    argus.portfolios.add_transactions("growth", [TxnInput("BUY", "NVDA", at(2026, 9, 1), 10, 100)])
    with pytest.raises(ArgusError) as e:
        argus.portfolios.add_transactions("growth", [TxnInput("SELL", "NVDA", at(2026, 9, 2), 11, 120)])
    assert e.value.code == "INSUFFICIENT_SHARES"
    assert len(argus.portfolios.list_transactions("growth")) == 1


def test_delete_that_would_break_history_is_refused(argus):
    buy = argus.portfolios.add_transactions("growth", [TxnInput("BUY", "X", at(2026, 9, 1), 10, 100)])["inserted_ids"][0]
    argus.portfolios.add_transactions("growth", [TxnInput("SELL", "X", at(2026, 9, 2), 10, 120)])
    with pytest.raises(ArgusError):
        argus.portfolios.delete_transaction(buy)


def test_soft_delete_hides_but_keeps(argus):
    tid = argus.portfolios.add_transactions("growth", [TxnInput("BUY", "X", at(2026, 9, 1), 1, 1)])["inserted_ids"][0]
    argus.portfolios.delete_transaction(tid)
    assert argus.portfolios.list_transactions("growth") == []
    assert argus.portfolios.list_transactions("growth", include_deleted=True)[0]["deleted"] is True


def test_summary_day_pnl_uses_cost_for_lots_bought_in_quote_session(argus):
    session_close = at(2026, 9, 25, 20)  # Fri 16:00 ET
    argus.portfolios.add_transactions("growth", [
        TxnInput("OPENING", "X", at(2026, 8, 25), 10, 50),                     # old holding
        TxnInput("BUY", "X", session_close - timedelta(hours=3), 5, 104),     # bought that Friday
    ])
    q = {"X": Quote("X", 110.0, 100.0, None, None, None, session_close, "fake")}
    s = argus.portfolios.summary("growth", q)
    row = s["positions"][0]
    assert row["day_pnl"] == pytest.approx(10 * (110 - 100) + 5 * (110 - 104))
    assert row["unrealized_pnl"] == pytest.approx(15 * 110 - (500 + 520))
    assert row["weight_pct"] == pytest.approx(100)
    # The day's buy is end-of-session money (B-174): its fill-to-close gain counts, its cost isn't in the base.
    assert s["totals"]["day_pnl_pct"] == pytest.approx(130 / (10 * 100) * 100)
    # Day % is the stock's own move (B-162); the position's return on Day P&L's base is its own field.
    assert row["change_pct"] == pytest.approx(10)
    assert row["position_day_pct"] == pytest.approx(130 / (10 * 100 + 5 * 104) * 100)
    assert row["traded_in_session"] is True


def test_day_pct_of_position_bought_today_is_the_stocks_move(argus):
    # Bought well above the prior close: the quote is +1.70% on the day, the position only +0.17% (B-162:
    # Day % shows the quote's move, the position's own return is position_day_pct).
    session_close = at(2026, 9, 25, 20)
    argus.portfolios.add_transactions("growth", [TxnInput("BUY", "X", session_close - timedelta(hours=2), 10, 107.82)])
    q = {"X": Quote("X", 108.0, 106.2, None, None, None, session_close, "fake")}
    row = argus.portfolios.summary("growth", q)["positions"][0]
    assert row["day_pnl"] == pytest.approx(10 * (108 - 107.82))
    assert row["change_pct"] == pytest.approx(q["X"].change_pct) == pytest.approx((108 / 106.2 - 1) * 100)
    assert row["position_day_pct"] == pytest.approx((108 / 107.82 - 1) * 100) and row["traded_in_session"]
    # Held from before: both are the quote's own change.
    q = {"X": Quote("X", 108.0, 106.2, None, None, None, session_close + timedelta(days=3), "fake")}
    row = argus.portfolios.summary("growth", q)["positions"][0]
    assert row["change_pct"] == row["position_day_pct"] == pytest.approx(q["X"].change_pct)
    assert row["traded_in_session"] is False


def test_day_pct_is_the_stocks_move_after_a_same_day_add_and_partial_sell(argus):
    # r029: XLV partly sold and SPY added in the 12-01 session. Day % stays each stock's move vs its
    # previous close, as the quote shows it; Day P&L ($) keeps the fills (B-162).
    session_close = at(2026, 12, 1, 21)
    argus.portfolios.add_transactions("growth", [
        TxnInput("BUY", "XLV", at(2026, 11, 13, 21), 6, 188),
        TxnInput("BUY", "SPY", at(2026, 11, 13, 21), 3, 700),
        TxnInput("SELL", "XLV", session_close, 2.75, 182.535),
        TxnInput("BUY", "SPY", session_close, 0.7057, 736.84),
    ])
    q = {"XLV": Quote("XLV", 180.0, 182.5, None, None, None, session_close, "fake"),
         "SPY": Quote("SPY", 740.0, 733.84, None, None, None, session_close, "fake")}
    rows = {r["symbol"]: r for r in argus.portfolios.summary("growth", q)["positions"]}
    xlv, spy = rows["XLV"], rows["SPY"]
    assert xlv["change_pct"] == pytest.approx((180 / 182.5 - 1) * 100)
    assert spy["change_pct"] == pytest.approx((740 / 733.84 - 1) * 100)
    xlv_day = 3.25 * (180 - 182.5) + 2.75 * (182.535 - 182.5)
    spy_day = 3 * (740 - 733.84) + 0.7057 * (740 - 736.84)
    assert xlv["day_pnl"] == pytest.approx(xlv_day) and spy["day_pnl"] == pytest.approx(spy_day)
    assert xlv["position_day_pct"] == pytest.approx(xlv_day / (6 * 182.5) * 100)
    assert spy["position_day_pct"] == pytest.approx(spy_day / (3 * 733.84 + 0.7057 * 736.84) * 100)
    assert xlv["traded_in_session"] and spy["traded_in_session"]


def test_buy_after_the_close_at_the_close_price_leaves_the_session_alone(argus):
    session_close = at(2026, 9, 25, 20)  # Fri 16:00 ET
    argus.portfolios.add_transactions("growth", [
        TxnInput("BUY", "X", at(2026, 9, 1), 10, 50),
        TxnInput("BUY", "X", at(2026, 9, 26, 2), 5, 110),  # Fri 22:00 ET, at the close price
    ])
    q = {"X": Quote("X", 110.0, 100.0, None, None, None, session_close, "fake")}
    s = argus.portfolios.summary("growth", q)
    row = s["positions"][0]
    assert row["day_pnl"] == pytest.approx(100) and row["market_value"] == pytest.approx(1650)
    assert row["change_pct"] == pytest.approx(10)  # the stock's own move, so the brief's movers show it
    assert s["totals"]["day_pnl_pct"] == pytest.approx(10)  # base is Thursday's 1000, not 1550
    assert s["totals"]["ext_pnl"] == pytest.approx(0)
    q = {"X": Quote("X", 110.0, 100.0, None, None, None, session_close, "fake",
                    ext_price=111.0, ext_as_of=at(2026, 9, 26, 1), ext_session="post")}
    assert argus.portfolios.summary("growth", q)["totals"]["ext_pnl"] == pytest.approx(15 * 1)


def test_buy_after_the_close_at_a_post_market_price_shows_only_after_hours(argus):
    session_close = at(2026, 9, 25, 20)
    argus.portfolios.add_transactions("growth", [
        TxnInput("BUY", "HD", at(2026, 9, 1), 10, 300),
        TxnInput("BUY", "HD", at(2026, 9, 26, 2) + timedelta(minutes=15), 1, 317),
    ])
    q = {"HD": Quote("HD", 319.38, 320.0, None, None, None, session_close, "fake")}
    s = argus.portfolios.summary("growth", q)
    row = s["positions"][0]
    assert row["day_pnl"] == pytest.approx(10 * (319.38 - 320))
    assert row["change_pct"] == pytest.approx(q["HD"].change_pct)
    assert s["totals"]["day_pnl_pct"] == pytest.approx(10 * (319.38 - 320) / 3200 * 100)
    # No after-hours trade yet: the fill-to-close gain is after-hours money.
    assert s["totals"]["ext_pnl"] == pytest.approx(319.38 - 317) and s["totals"]["ext_session"] == "post"
    q = {"HD": Quote("HD", 319.38, 320.0, None, None, None, session_close, "fake",
                     ext_price=317.5, ext_as_of=at(2026, 9, 26, 1), ext_session="post")}
    row = argus.portfolios.summary("growth", q)["positions"][0]
    assert row["day_pnl"] == pytest.approx(10 * (319.38 - 320))
    assert row["ext_pnl"] == pytest.approx(10 * (317.5 - 319.38) + (317.5 - 317))
    # Next session: the lot's day runs from its fill, which is how the performance series counts the flow.
    monday = at(2026, 9, 28, 20)
    q = {"HD": Quote("HD", 322.0, 319.38, None, None, None, monday, "fake")}
    assert argus.portfolios.summary("growth", q)["positions"][0]["day_pnl"] == pytest.approx(
        10 * (322 - 319.38) + (322 - 317))


def test_sell_after_the_close_at_the_close_price_leaves_the_session_alone(argus):
    session_close = at(2026, 9, 25, 20)  # Fri 16:00 ET
    q = {"X": Quote("X", 110.0, 100.0, None, None, None, session_close, "fake"),
         "Y": Quote("Y", 45.0, 50.0, None, None, None, session_close, "fake")}
    argus.portfolios.add_transactions("growth", [
        TxnInput("BUY", "X", at(2026, 9, 1), 18, 50),
        TxnInput("BUY", "Y", at(2026, 9, 1), 4, 40),
    ])
    before = argus.portfolios.summary("growth", q)
    argus.portfolios.add_transactions("growth", [
        TxnInput("SELL", "X", at(2026, 9, 26, 2), 6, 110),  # Fri 22:00 ET, at the close price
        TxnInput("SELL", "Y", at(2026, 9, 26, 2), 4, 45),  # sold out
    ])
    s = argus.portfolios.summary("growth", q)
    row = s["positions"][0]
    assert row["qty"] == 12 and row["market_value"] == pytest.approx(1320)
    assert row["day_pnl"] == pytest.approx(18 * 10) and row["change_pct"] == pytest.approx(10)
    assert [r["symbol"] for r in s["positions"]] == ["X"]  # nothing held in Y, but its session still counts
    assert s["totals"]["day_pnl"] == pytest.approx(before["totals"]["day_pnl"]) == pytest.approx(180 - 20)
    assert s["totals"]["day_pnl_pct"] == pytest.approx(before["totals"]["day_pnl_pct"])
    assert s["totals"]["day_pnl_pct"] == pytest.approx(160 / (1800 + 200) * 100)
    assert s["totals"]["ext_pnl"] is None
    # After hours, only the shares still held count.
    q["X"] = Quote("X", 110.0, 100.0, None, None, None, session_close, "fake",
                   ext_price=111.0, ext_as_of=at(2026, 9, 26, 1), ext_session="post")
    s = argus.portfolios.summary("growth", q)
    assert s["totals"]["ext_pnl"] == pytest.approx(12 * 1)
    assert s["totals"]["day_pnl"] == pytest.approx(160)


def test_sell_after_the_close_at_a_post_market_price_leaves_the_session_alone(argus):
    session_close = at(2026, 9, 25, 20)
    argus.portfolios.add_transactions("growth", [
        TxnInput("BUY", "GLD", at(2026, 9, 1), 10, 300),
        TxnInput("BUY", "GLD", at(2026, 9, 25, 15), 8, 330),  # bought in the session: its day runs from the fill
        TxnInput("SELL", "GLD", at(2026, 9, 26, 2) + timedelta(minutes=18), 14, 317),
    ])
    q = {"GLD": Quote("GLD", 319.38, 320.0, None, None, None, session_close, "fake",
                      ext_price=317.0, ext_as_of=at(2026, 9, 26, 2), ext_session="post")}
    s = argus.portfolios.summary("growth", q)
    row = s["positions"][0]
    day = 10 * (319.38 - 320) + 8 * (319.38 - 330)
    assert row["qty"] == 4 and row["day_pnl"] == pytest.approx(day)
    assert s["totals"]["day_pnl"] == pytest.approx(day)
    assert s["totals"]["day_pnl_pct"] == pytest.approx(day / (10 * 320) * 100)  # the session's buy: B-174
    assert row["ext_pnl"] == pytest.approx(4 * (317 - 319.38))  # the 14 sold aren't held after hours
    # Next session: the 4 left count from Friday's close, and the 14 sold Friday night (Monday money) from
    # Friday's close to their fill, as the performance series' Monday step does (4*322 + 14*317 - 18*319.38).
    q = {"GLD": Quote("GLD", 322.0, 319.38, None, None, None, at(2026, 9, 28, 20), "fake")}
    assert argus.portfolios.summary("growth", q)["totals"]["day_pnl"] == pytest.approx(
        4 * (322 - 319.38) + 14 * (317 - 319.38))


def test_sell_dated_exactly_at_the_close_keeps_the_session(argus):
    # The sim's fills are stamped 16:00 ET (21:00Z), the close itself (B-117, r022).
    session_close = at(2026, 11, 20, 21)
    q = {"NVDA": Quote("NVDA", 125.53, 146.0, None, None, None, session_close, "fake"),
         "SPY": Quote("SPY", 689.81, 715.87, None, None, None, session_close, "fake"),
         "XLV": Quote("XLV", 177.24, 177.46, None, None, None, session_close, "fake")}
    argus.portfolios.add_transactions("growth", [
        TxnInput("BUY", "NVDA", at(2026, 11, 18, 21), 6, 155),
        TxnInput("BUY", "SPY", at(2026, 11, 13, 21), 4, 750),
        TxnInput("BUY", "XLV", at(2026, 11, 13, 21), 6, 188),
    ])
    before = argus.portfolios.summary("growth", q)
    held = 6 * (125.53 - 146) + 4 * (689.81 - 715.87) + 6 * (177.24 - 177.46)
    assert before["totals"]["day_pnl"] == pytest.approx(held)
    # Sold at the closing price, exactly at the close: nothing about the session changes.
    argus.portfolios.add_transactions("growth", [
        TxnInput("SELL", "NVDA", session_close, 6, 125.53),
        TxnInput("SELL", "SPY", session_close, 1.5, 689.81),
    ])
    s = argus.portfolios.summary("growth", q)
    assert s["totals"]["day_pnl"] == pytest.approx(held)
    assert s["totals"]["day_pnl_pct"] == pytest.approx(before["totals"]["day_pnl_pct"])
    spy = next(r for r in s["positions"] if r["symbol"] == "SPY")
    assert spy["qty"] == 2.5 and spy["day_pnl"] == pytest.approx(4 * (689.81 - 715.87))
    assert spy["change_pct"] == pytest.approx(q["SPY"].change_pct)
    assert [r["symbol"] for r in s["positions"]] == ["SPY", "XLV"]  # NVDA sold out, its session still counts


def test_sell_in_the_session_counts_to_its_fill_like_the_performance_step(argus):
    # Filled above the close (the sim's session mid) but stamped at the close: an in-session sale, like a
    # buy at the close (B-046), so the sold shares' session runs from the prior close to the fill.
    from argus.services.performance import compute_series
    session_close = at(2026, 11, 20, 21)
    q = {"NVDA": Quote("NVDA", 125.53, 146.0, None, None, None, session_close, "fake"),
         "SPY": Quote("SPY", 689.81, 715.87, None, None, None, session_close, "fake")}
    argus.portfolios.add_transactions("growth", [
        TxnInput("BUY", "NVDA", at(2026, 11, 18, 21), 6, 155),
        TxnInput("BUY", "SPY", at(2026, 11, 13, 21), 4, 750),
        TxnInput("SELL", "NVDA", session_close, 6, 134.1125),
        TxnInput("SELL", "SPY", session_close, 1.5, 702.521),
        TxnInput("BUY", "SPY", at(2026, 11, 20, 18), 1, 700),  # bought in the session too
    ])
    s = argus.portfolios.summary("growth", q)
    # FIFO: the SPY sale takes 1.5 of the 4 old shares; the 1 bought today runs from its fill.
    day = 6 * (134.1125 - 146) + 2.5 * (689.81 - 715.87) + 1.5 * (702.521 - 715.87) + (689.81 - 700)
    assert s["totals"]["day_pnl"] == pytest.approx(day)
    start = 6 * 146 + 4 * 715.87  # the session's buy is end-of-session money, outside the base (B-174)
    assert s["totals"]["day_pnl_pct"] == pytest.approx(day / start * 100)
    spy = next(r for r in s["positions"] if r["symbol"] == "SPY")
    spy_day = 2.5 * (689.81 - 715.87) + 1.5 * (702.521 - 715.87) + (689.81 - 700)
    assert spy["day_pnl"] == pytest.approx(spy_day)
    assert spy["change_pct"] == pytest.approx(q["SPY"].change_pct)  # the stock's move (B-162)
    assert spy["position_day_pct"] == pytest.approx(spy_day / (4 * 715.87 + 700) * 100)
    # The same as the performance series' step for the session.
    d0, d1 = date(2026, 11, 19), date(2026, 11, 20)
    txns = [SimpleNamespace(**(t | {"ts": datetime.fromisoformat(t["ts"])}))
            for t in argus.portfolios.list_transactions("growth")]
    pts = compute_series(txns, [d0, d1], {"NVDA": {d0: 146.0, d1: 125.53}, "SPY": {d0: 715.87, d1: 689.81}})
    step = pts[1].value + pts[1].flow_out - pts[1].flow_in - pts[0].value
    assert s["totals"]["day_pnl"] == pytest.approx(step)
    assert s["totals"]["day_pnl_pct"] == pytest.approx(pts[1].ret * 100)


def test_position_closed_in_the_session_is_listed_so_rows_add_up_to_day_pnl(argus):
    # B-221 (r033): ADBE fully sold at the session mid; its session P&L is in totals.day_pnl, so it's
    # listed in closed_today and the held rows plus the closed ones reconcile with the total.
    session_close = at(2026, 12, 7, 21)
    q = {"ADBE": Quote("ADBE", 221.5, 218.60, None, None, None, session_close, "fake"),
         "SPY": Quote("SPY", 689.81, 695.0, None, None, None, session_close, "fake")}
    argus.portfolios.add_transactions("growth", [
        TxnInput("BUY", "ADBE", at(2026, 11, 18, 21), 4.9821, 230),
        TxnInput("BUY", "SPY", at(2026, 11, 13, 21), 4, 700),
    ])
    assert argus.portfolios.summary("growth", q)["closed_today"] == []  # nothing closed: nothing listed
    argus.portfolios.add_transactions("growth", [TxnInput("SELL", "ADBE", session_close, 4.9821, 220.89)])
    s = argus.portfolios.summary("growth", q)
    [c] = s["closed_today"]
    assert c["symbol"] == "ADBE" and c["qty"] == pytest.approx(4.9821)
    assert c["price"] == pytest.approx(220.89) and c["prev_close"] == 218.60
    assert c["day_pnl"] == pytest.approx(4.9821 * (220.89 - 218.60))
    assert [r["symbol"] for r in s["positions"]] == ["SPY"]
    rows = sum(r["day_pnl"] for r in s["positions"]) + sum(c["day_pnl"] for c in s["closed_today"])
    assert rows == pytest.approx(s["totals"]["day_pnl"])
    # The next session: the sale is history, nothing closed in it.
    nxt = {k: Quote(k, v.price, v.price, None, None, None, at(2026, 12, 8, 21), "fake") for k, v in q.items()}
    assert argus.portfolios.summary("growth", nxt)["closed_today"] == []


def test_buy_at_the_close_is_end_of_session_money_for_the_day_and_the_benchmark(argus):
    # B-174 (r023): NVDA bought 16:00 ET below its close. Day P&L keeps its fill-to-close move; Day % is
    # over the session's starting value, as the performance step is; SPY's day is its close to close.
    from argus.services.performance import compute_series
    session_close = at(2026, 11, 23, 21)
    q = {"SPY": Quote("SPY", 722.29, 689.81, None, 725, 700, session_close, "fake"),
         "NVDA": Quote("NVDA", 165.05, 160.0, None, 166, 158, session_close, "fake")}
    argus.portfolios.add_transactions("growth", [TxnInput("BUY", "SPY", at(2026, 11, 13, 21), 10, 700)])
    before = argus.portfolios.summary("growth", q)["totals"]
    argus.portfolios.add_transactions("growth", [TxnInput("BUY", "NVDA", session_close, 4.2627, 164.215)])
    t = argus.portfolios.summary("growth", q)["totals"]
    held = 10 * (722.29 - 689.81)
    assert t["day_pnl"] == pytest.approx(held + 4.2627 * (165.05 - 164.215))
    assert t["day_pnl_pct"] == pytest.approx(t["day_pnl"] / (10 * 689.81) * 100)
    assert t["day_pnl_pct"] > before["day_pnl_pct"]  # a buy that rose to the close never lowers the day
    assert t["bought_in_session"]
    assert t["benchmark_day_pct"] == pytest.approx(q["SPY"].change_pct) == pytest.approx(before["benchmark_day_pct"])
    d0, d1 = date(2026, 11, 20), date(2026, 11, 23)
    txns = [SimpleNamespace(**(x | {"ts": datetime.fromisoformat(x["ts"])}))
            for x in argus.portfolios.list_transactions("growth")]
    pts = compute_series(txns, [d0, d1], {"SPY": {d0: 689.81, d1: 722.29}, "NVDA": {d1: 165.05}})
    assert t["day_pnl_pct"] == pytest.approx(pts[1].ret * 100)


def test_summary_without_quotes_leaves_market_fields_empty(argus):
    argus.portfolios.add_transactions("growth", [TxnInput("BUY", "X", at(2026, 9, 1), 2, 10)])
    s = argus.portfolios.summary("growth")
    assert s["totals"]["market_value"] is None and s["totals"]["cost_basis"] == 20


def test_unknown_portfolio_lists_existing(argus):
    with pytest.raises(ArgusError) as e:
        argus.portfolios.get_portfolio("nope")
    assert "growth" in e.value.hint


def test_weekend_quote_counts_friday_buys_against_cost(argus):
    # Yahoo stamps quotes with fetch time; a Sunday fetch still belongs to Friday's session.
    argus.portfolios.add_transactions("growth", [
        TxnInput("OPENING", "X", at(2026, 8, 27), 6, 212.93),
        TxnInput("BUY", "X", at(2026, 9, 25, 20), 3, 176),
    ])
    sunday = at(2026, 9, 27, 18)
    q = {"X": Quote("X", 177.71, 172.16, None, None, None, sunday, "yahoo")}
    row = argus.portfolios.summary("growth", q)["positions"][0]
    assert row["day_pnl"] == pytest.approx(6 * (177.71 - 172.16) + 3 * (177.71 - 176))  # 38.43, as Investing.com


def test_all_view_merges_positions_across_portfolios(argus):
    argus.portfolios.create_portfolio("income")
    argus.portfolios.add_transactions("growth", [TxnInput("BUY", "X", at(2026, 9, 1), 10, 50),
                                                 TxnInput("BUY", "Y", at(2026, 9, 1), 5, 20)])
    argus.portfolios.add_transactions("income", [TxnInput("BUY", "X", at(2026, 9, 2), 10, 70),
                                                 TxnInput("SELL", "X", at(2026, 9, 3), 4, 80)])
    now = at(2026, 9, 25, 20)
    q = {"X": Quote("X", 100.0, 100.0, None, None, None, now, "fake"),
         "Y": Quote("Y", 40.0, 40.0, None, None, None, now, "fake")}
    s = argus.portfolios.summary("all", q)
    x = next(r for r in s["positions"] if r["symbol"] == "X")
    assert s["portfolio"]["name"] == "all" and s["totals"]["position_count"] == 2
    assert x["qty"] == 16 and x["cost_basis"] == pytest.approx(500 + 6 * 70)  # FIFO stayed within "income"
    assert x["realized_pnl"] == pytest.approx(4 * (80 - 70))
    assert x["weight_pct"] == pytest.approx(1600 / (1600 + 200) * 100)


def test_all_view_is_read_only_and_reserved(argus):
    with pytest.raises(ArgusError) as e:
        argus.portfolios.add_transactions("all", [TxnInput("BUY", "X", at(2026, 9, 1), 1, 1)])
    assert e.value.code == "INVALID_ARG"
    with pytest.raises(ArgusError):
        argus.portfolios.create_portfolio("All")


def test_edit_transaction_replaces_row_and_keeps_history_valid(argus):
    ids = argus.portfolios.add_transactions("growth", [TxnInput("BUY", "X", at(2026, 9, 1), 10, 50)])["inserted_ids"]
    argus.portfolios.add_transactions("growth", [TxnInput("SELL", "X", at(2026, 9, 5), 8, 60)])

    preview = argus.portfolios.edit_transaction(ids[0], price=40, dry_run=True)
    assert preview["position"]["after"]["realized_pnl"] == pytest.approx(8 * (60 - 40))
    assert argus.portfolios.list_transactions("growth")[0]["price"] == 50  # dry run wrote nothing

    with pytest.raises(ArgusError):
        argus.portfolios.edit_transaction(ids[0], qty=5)  # the later SELL of 8 needs at least 8
    out = argus.portfolios.edit_transaction(ids[0], qty=12, price=40)
    rows = argus.portfolios.list_transactions("growth", include_deleted=True)
    assert [(r["qty"], r["deleted"]) for r in rows if r["type"] == "BUY"] == [(10, True), (12, False)]
    assert out["after"]["ts"] == out["before"]["ts"]  # untouched fields carry over
    assert argus.portfolios.positions("growth")["X"].qty == 4


class FakeProfiles:
    def __init__(self):
        self.calls = []

    def get_info(self, symbol):
        self.calls.append(symbol)
        return {"quoteType": "ETF"} if symbol == "BSV" else {"sector": "Technology"}


def test_trades_fill_instrument_metadata_so_funds_are_not_stocks(make_argus):
    from argus.services.analysis import is_fund

    a = make_argus()
    a.market.profile_provider = prof = FakeProfiles()
    a.portfolios.create_portfolio("growth")
    a.portfolios.add_transactions("growth", [TxnInput("BUY", "BSV", at(2026, 10, 1), 20, 76.11)])
    row = a.portfolio("growth", with_quotes=False)["positions"][0]
    assert row["sector"] == "ETF" and is_fund(row, {})
    a.portfolios.add_transactions("growth", [TxnInput("BUY", "BSV", at(2026, 10, 2), 1, 76)])
    a.portfolio("growth", with_quotes=False)
    assert prof.calls == ["BSV"]  # known sector: no further lookups


def test_metadata_failure_never_blocks_a_trade(make_argus):
    class Broken:
        def get_info(self, symbol):
            raise RuntimeError("yahoo down")

    a = make_argus()
    a.market.profile_provider = Broken()
    a.portfolios.create_portfolio("growth")
    assert a.portfolios.add_transactions("growth", [TxnInput("BUY", "X", at(2026, 9, 1), 1, 10)])["inserted_ids"]
    assert a.portfolio("growth", with_quotes=False)["positions"][0]["symbol"] == "X"


def test_events_follow_the_selected_portfolio(make_argus):
    from argus.db import session_scope
    from argus.market_calendar import NY
    from argus.models import Event

    a = make_argus([FakeQuotesAll()])
    for name, sym in (("growth", "MU"), ("fixed-income", "BND")):
        a.portfolios.create_portfolio(name)
        a.portfolios.add_transactions(name, [TxnInput("BUY", sym, at(2026, 9, 1), 1, 10)])
    a.watchlists.add(["BNS"])
    soon = datetime.now(NY).date() + timedelta(days=3)
    with session_scope(a.engine) as s:
        for sym in ("MU", "BND", "BNS"):
            s.add(Event(symbol=sym, kind="ex_dividend", d=soon, data={}, source="test"))

    syms = lambda **kw: [e["symbol"] for e in a.upcoming_events(refresh=False, **kw)["upcoming"]]  # noqa: E731
    assert syms(portfolio="fixed-income") == ["BND"]
    assert syms(portfolio="growth") == ["MU"]
    assert syms(portfolio="all") == syms() == ["BND", "BNS", "MU"]
    assert syms(symbols=["mu"]) == ["MU"]


class FakeQuotesAll:
    name = "fake"

    def get_quotes(self, symbols):
        return {s: Quote(s, 10.0, 10.0, None, None, None, datetime.now(UTC), "fake") for s in symbols}


def test_earnings_overview_uses_calendar_then_eps_history(make_argus):
    from argus.db import session_scope
    from argus.market_calendar import NY
    from argus.models import Event, Instrument

    class FH:
        calls = 0

        def earnings_surprises(self, symbol):
            FH.calls += 1
            return [{"period": "2026-06-30", "actual": 2.0, "estimate": 1.9, "surprisePercent": 5.3, "quarter": 2,
                     "year": 2027}, {"period": "2026-03-31", "actual": 1.5, "estimate": 1.6, "surprisePercent": -6.2}]

    a = make_argus()
    a.events.finnhub = FH()
    a.portfolios.create_portfolio("growth")
    a.portfolios.add_transactions("growth", [TxnInput("BUY", s, at(2026, 9, 1), 1, 10) for s in ("MU", "NVDA", "BND")])
    today = datetime.now(NY).date()
    with session_scope(a.engine) as s:
        s.merge(Instrument(symbol="BND", type="ETP"))
        s.add(Event(symbol="MU", kind="earnings", d=today - timedelta(days=7), data={"epsActual": 33.4, "epsEstimate": 32.6}, source="t"))
        s.add(Event(symbol="NVDA", kind="earnings", d=today + timedelta(days=40), hour="amc", data={"epsEstimate": 2.5}, source="t"))
    a.events.refresh = lambda syms, **kw: {"refreshed": [], "failed": {}}

    rows = {r["symbol"]: r for r in a.earnings_overview("growth")["rows"]}
    assert rows["MU"]["last"]["epsActual"] == 33.4 and rows["MU"]["next"] is None
    assert rows["NVDA"]["last"]["period"] == "2026-06-30" and rows["NVDA"]["last"]["epsSurprisePct"] == 5.3  # newest
    assert rows["NVDA"]["next"]["hour"] == "amc"
    assert rows["BND"]["last"] is None  # funds don't report earnings: no lookup
    a.earnings_overview("growth")
    assert FH.calls == 1  # NVDA only, then cached


def test_ex_dividend_day_reconciles_with_day_pnl(make_argus, monkeypatch, freeze_today):
    """PG goes ex $1.089 on 10-23: the quote's previous close is dividend-adjusted (Day P&L leaves the
    dividend out), the price-only close history isn't, so the dividend must count as income there."""
    from datetime import date

    import argus.app as app_mod
    from tests.conftest import FakeQuotes

    freeze_today(date(2026, 10, 24))  # the day after; later, PG's January estimate would count too

    class Divs:
        def get_dividends(self, symbol):
            return [("2026-07-24", 1.0568), ("2026-10-23", 1.089)] if symbol == "PG" else []

        def get_info(self, symbol):
            return {"sector": "Consumer Defensive"}

    a = make_argus([FakeQuotes("fake", {"PG": (161.02, 164.501), "KO": (70.0, 70.0)})])
    a.market.profile_provider = Divs()
    a.portfolios.create_portfolio("inc")
    a.portfolios.add_transactions("inc", [TxnInput("BUY", "PG", at(2026, 10, 20), 31, 165.59),
                                          TxnInput("BUY", "KO", at(2026, 10, 23), 5, 70)])  # after KO's ex: n/a
    tot = a.portfolio("inc")["totals"]
    assert tot["dividends_accrued"] == pytest.approx(33.759) and tot["dividends"] == pytest.approx(33.759)
    assert tot["day_pnl"] == pytest.approx(31 * (161.02 - 164.501))

    sessions = [date(2026, 10, d) for d in (20, 21, 22, 23)]
    monkeypatch.setattr(app_mod, "market_status", lambda *a: {"last_session": "2026-10-23", "session": "closed",
                                                             "is_trading_day": False})
    monkeypatch.setattr(app_mod, "sessions_between", lambda s, e: list(sessions))
    monkeypatch.setattr(a.market, "daily_closes_many", lambda syms, start: {
        "PG": dict(zip(sessions, (165.59, 165.59, 165.59, 161.02))),
        "KO": {d: 70.0 for d in sessions}, "SPY": {d: 600.0 for d in sessions}})
    perf = a.performance("inc")
    pg_day = perf["series"][-1]["value"] - 5 * 70 - perf["series"][-2]["value"] + perf["series"][-1]["flow_out"]
    assert pg_day == pytest.approx(tot["day_pnl"])  # the ex-date's change equals Day P&L
    assert perf["summary"]["dividends_accrued"] == pytest.approx(33.759)
    assert perf["summary"]["gain"] == pytest.approx(31 * (161.02 - 165.59) + 33.759)

    # Recording the payment replaces the estimate: counted once, as a DIVIDEND.
    a.portfolios.add_transactions("inc", [TxnInput("DIVIDEND", "PG", at(2026, 10, 24), amount=33.76)])
    tot = a.portfolio("inc")["totals"]
    assert tot["dividends_accrued"] == 0 and tot["dividends"] == pytest.approx(33.76)


def test_passed_estimated_ex_date_counts_before_the_history_shows_it(make_argus):
    """B-129: a monthly fund went ex days ago (the quote's previous close already dropped by the
    dividend) but the dividend history still ends a month back: count the estimate as income."""
    from datetime import date

    from argus.market_calendar import NY, session_on_or_after
    from argus.services.dividends import add_months
    from tests.conftest import FakeQuotes

    today = datetime.now(NY).date()
    last = add_months(today - timedelta(days=5), -1)
    hist = [(add_months(last, -k).isoformat(), 0.22) for k in range(6)]
    est = session_on_or_after(add_months(last, 1))

    class Divs:
        rows = hist

        def get_dividends(self, symbol):
            return self.rows if symbol == "BND" else []

        def get_info(self, symbol):
            return {}

    a = make_argus([FakeQuotes("fake", {"BND": (71.3, 71.52)})])
    a.market.profile_provider = Divs()
    a.portfolios.create_portfolio("inc")
    a.portfolios.add_transactions("inc", [TxnInput("BUY", "BND", at(*add_months(last, -2).timetuple()[:3]), 100, 72)])
    tot = a.portfolio("inc")["totals"]
    assert tot["dividends_accrued"] == pytest.approx(3 * 22.0)  # two months of history + the estimate
    received = [x for h in a.dividends("inc")["holdings"] for x in h["events"] if x["ex_date"] == est.isoformat()]
    if est.year == today.year:  # the Dividends page counts this calendar year's
        assert len(received) == 1 and received[0]["estimated"] and received[0]["amount"] == pytest.approx(22.0)
    assert date.fromisoformat(a.dividends("inc")["holdings"][0]["next_ex_date_est"]) > today


def test_dividend_refresh_keeps_a_row_yahoo_dropped(make_argus):
    """B-133: Yahoo's answer lost the last ex-date it served yesterday; the stored row is kept."""
    from argus.db import session_scope
    from argus.models import DividendHistory

    day = datetime.now(UTC).date()
    d1, d2, d3 = ((day - timedelta(days=n)).isoformat() for n in (95, 65, 35))

    class Divs:
        def get_dividends(self, symbol):
            return [(d1, 0.25), (d2, 0.254)]

    a = make_argus([])
    a.market.profile_provider = Divs()
    stored = [[d1, 0.25], [d2, 0.253], [d3, 0.255]]
    with session_scope(a.engine) as s:
        s.add(DividendHistory(symbol="BND", as_of=datetime.now(UTC) - a.DIVIDEND_MAX_AGE * 2, data=stored))
    want = [(d1, 0.25), (d2, 0.254), (d3, 0.255)]  # d2 restated by the new answer, d3 kept
    assert a.dividend_histories(["BND"])["BND"] == want
    with session_scope(a.engine) as s:
        assert [tuple(x) for x in s.get(DividendHistory, "BND").data] == want
