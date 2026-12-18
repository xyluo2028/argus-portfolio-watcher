from datetime import UTC, date, datetime, timedelta

import pytest

from argus.errors import ArgusError
from argus.market_calendar import session_before
from argus.providers.base import Quote
from argus.services.alerts import KINDS, check
from argus.services.events import EventsService
from argus.services.portfolio import TxnInput
from tests.conftest import FakeQuotes

TODAY = date(2026, 9, 28)
NOW = datetime(2026, 9, 28, 15, tzinfo=UTC)


def q(price, prev=100.0):
    return Quote("X", price, prev, None, None, None, NOW, "fake")


@pytest.mark.parametrize("kind,t,quote,m,cost,earn,fired", [
    ("price_above", 100, q(101), {}, None, None, True),
    ("price_below", 100, q(101), {}, None, None, False),
    ("day_move_pct", 3, q(96.5), {}, None, None, True),
    ("day_gain_pct", 3, q(96.5), {}, None, None, False),
    ("day_loss_pct", 3, q(96.5), {}, None, None, True),
    ("near_52w_high", 2, q(99), {"high_52w": 100}, None, None, True),
    ("near_52w_low", 2, q(99), {"low_52w": 90}, None, None, False),
    ("pe_above", 30, None, {"pe_ttm": 35}, None, None, True),
    ("below_cost_pct", 10, q(85), {}, 100, None, True),
    ("above_cost_pct", 10, q(105), {}, 100, None, False),
    ("earnings_within_days", 3, None, {}, None, TODAY + timedelta(days=2), True),
    ("earnings_within_days", 3, None, {}, None, TODAY + timedelta(days=5), False),
])
def test_alert_checks(kind, t, quote, m, cost, earn, fired):
    assert check(kind, t, quote, m, cost, earn, TODAY)[0] is fired


def test_alert_check_without_data_is_skipped():
    assert check("near_52w_high", 2, q(99), {}, None, None, TODAY) is None
    assert check("below_cost_pct", 5, q(99), {}, None, None, TODAY) is None
    assert set(KINDS) >= {"price_above", "earnings_within_days"}


def test_alert_fires_once_per_session(make_argus):
    a = make_argus([FakeQuotes("fake", {"AAA": (110, 100)})])
    alert = a.alerts.create("aaa", "day_gain_pct", 5, note="momentum")
    assert alert["label"] == "Up 5% or more in a day"
    first = a.evaluate_alerts()
    assert [f["symbol"] for f in first] == ["AAA"] and "+10.00%" in first[0]["message"]
    assert a.evaluate_alerts() == []  # same session: not again
    assert a.alerts.fired(since=date(2000, 1, 1))[0]["note"] == "momentum"
    a.alerts.set_active(alert["id"], False)
    assert a.alerts.list() == []


def test_alert_validation(make_argus):
    a = make_argus()
    with pytest.raises(ArgusError):
        a.alerts.create("AAA", "moon", 1)
    with pytest.raises(ArgusError):
        a.alerts.create("AAA", "price_above", -1)


def test_notes_and_due_reviews(make_argus):
    a = make_argus()
    n = a.notes.add("nvda", "AI capex cycle; exit if DC growth < 20%", kind="thesis", review_on=TODAY)
    a.notes.add("NVDA", "watch Blackwell ramp")
    assert [x["kind"] for x in a.notes.list("NVDA")] == ["thesis", "note"]
    assert [x["id"] for x in a.notes.list(due_by=TODAY)] == [n["id"]]
    a.notes.update(n["id"], archived=True)
    assert a.notes.list(due_by=TODAY) == []


@pytest.fixture
def note_cli(make_argus, monkeypatch):
    """The CLI against a test Argus, through the real `_argus` so `--as` picks the account."""
    import json

    from typer.testing import CliRunner

    import argus.app
    from argus import cli

    a = make_argus()
    monkeypatch.setattr(argus.app, "Argus", lambda: a)
    monkeypatch.setattr(cli, "_as_user", None)
    runner = CliRunner()

    def run(*args):
        r = runner.invoke(cli.app, [*args, "--json"])
        return r.exit_code, json.loads(r.output)
    return a, run


def test_cli_note_update_archive_and_list_all(note_cli):
    a, run = note_cli
    me = a.accounts.create("me", "correct horse battery")["id"]
    a.accounts.create("bot", None)
    from argus import access
    with access.acting_as(me):
        nid = a.notes.add("NVDA", "AI capex cycle", "thesis", TODAY)["id"]
        other = a.notes.add("AMD", "MI300 ramp")["id"]

    code, out = run("note", "update", str(nid), "--review-on", "2026-12-15", "--body", " new view ")
    assert code == 0 and out["data"]["review_on"] == "2026-12-15" and out["data"]["text"] == "new view"
    code, out = run("note", "update", str(nid), "--clear-review")
    assert out["data"]["review_on"] is None
    code, out = run("note", "archive", str(nid))
    assert code == 0 and out["data"]["archived"] is True
    assert [n["id"] for n in run("note", "list")[1]["data"]] == [other]
    assert {n["id"] for n in run("note", "list", "--all")[1]["data"]} == {nid, other}
    code, out = run("note", "update", str(nid), "--unarchive")
    assert out["data"]["archived"] is False and len(run("note", "list")[1]["data"]) == 2

    # Usage errors come back as the JSON envelope, not a traceback.
    for args in (("note", "update", str(nid)),
                 ("note", "update", str(nid), "--review-on", "15/12/2026"),
                 ("note", "update", str(nid), "--review-on", "2026-12-15", "--clear-review"),
                 ("note", "update", str(nid), "--text", "  ")):
        code, out = run(*args)
        assert code == 1 and out["error"]["code"] == "INVALID_ARG"

    # A missing note, and another account's note, are both just "not found".
    code, out = run("note", "archive", "999")
    assert code == 1 and out["error"]["code"] == "NOT_FOUND"
    for args in (("--as", "bot", "note", "archive", str(other)),
                 ("--as", "bot", "note", "update", str(other), "--text", "mine now")):
        code, out = run(*args)
        assert code == 1 and out["error"]["code"] == "NOT_FOUND"
    assert run("--as", "bot", "note", "list", "--all")[1]["data"] == []
    with access.acting_as(me):
        assert a.notes.list("AMD")[0]["text"] == "MI300 ramp" and not a.notes.list("AMD")[0]["archived"]


class FakeFinnhub:
    def __init__(self):
        self.calls = 0

    def earnings_calendar(self, symbol, start, end):
        self.calls += 1
        if symbol != "AAA":
            return []
        return [{"date": "2026-10-01", "hour": "amc", "epsEstimate": 1.0, "revenueEstimate": 5e9, "quarter": 3, "year": 2026},
                {"date": "2026-07-01", "hour": "bmo", "epsEstimate": 1.0, "epsActual": 1.2, "quarter": 2, "year": 2026}]

    def company_news(self, symbol, start, end):
        return [{"datetime": 1790366400, "headline": f"{symbol} does a thing", "source": "Wire", "url": "u"}]


class FakeYahoo:
    def get_calendar(self, symbol):
        return {"Ex-Dividend Date": date(2026, 10, 5)} if symbol == "AAA" else {}


def test_events_refresh_is_cached_and_filters_window(make_argus):
    a = make_argus()
    fh = FakeFinnhub()
    ev = EventsService(a.engine, fh, FakeYahoo())
    ev.refresh(["AAA", "ETF1"], today=TODAY)
    ev.refresh(["AAA", "ETF1"], today=TODAY)  # within 20h: no provider calls
    assert fh.calls == 2
    rows = ev.between(["AAA"], TODAY, TODAY + timedelta(days=30))
    assert [(r["kind"], r["date"], r.get("hour")) for r in rows] == [("earnings", "2026-10-01", "amc"),
                                                                     ("ex_dividend", "2026-10-05", None)]
    assert ev.next_earnings(["AAA", "ETF1"], TODAY) == {"AAA": date(2026, 10, 1)}
    assert ev.news("AAA")[0]["headline"] == "AAA does a thing"


class TruncatingNews:
    """Finnhub's company-news: items whose UTC date is in [start, end], only the newest `cap` of them."""
    def __init__(self, items, cap=30):
        self.items, self.cap, self.calls = items, cap, []

    def company_news(self, symbol, start, end):
        self.calls.append((start, end))
        got = [n for n in self.items if start <= datetime.fromtimestamp(n["datetime"], UTC).date() <= end]
        return sorted(got, key=lambda n: -n["datetime"])[:self.cap]


def test_news_keeps_last_session_items_behind_a_busy_weekend(make_argus):
    """B-190: 30 weekend headlines fill both the feed's answer and the limit; the session's 5 still show,
    but not what came after its close."""
    now = datetime.now(UTC)
    session = (now - timedelta(days=3)).date()
    at_session = datetime(session.year, session.month, session.day, 18, tzinfo=UTC)  # 13:00/14:00 New York
    weekend = [{"datetime": int((now - timedelta(minutes=10 * i)).timestamp()), "headline": f"weekend {i}",
                "source": "Wire", "url": f"w{i}"} for i in range(1, 31)]
    friday = [{"datetime": int((at_session + timedelta(minutes=i)).timestamp()), "headline": f"session {i}",
               "source": "Wire", "url": f"s{i}"} for i in range(5)]
    evening = [{"datetime": int((at_session + timedelta(hours=5)).timestamp()), "headline": "after the close",
                "source": "Wire", "url": "e"}]
    fh = TruncatingNews(weekend + friday + evening)
    ev = EventsService(make_argus().engine, fh)
    got = ev.news("NVDA", days=7, limit=25, session=session)
    assert [n["headline"] for n in got[:25]] == [f"weekend {i}" for i in range(1, 26)]
    assert {n["headline"] for n in got[25:]} == {f"session {i}" for i in range(5)}
    assert len(fh.calls) == 2 and fh.calls[1] == (session_before(session), session)  # the truncated answer
    # Cached per window: the brief's 2-day fetch neither reuses Research's answer nor replaces it (B-105).
    assert [n["headline"] for n in ev.news("NVDA", days=2, limit=3)] == ["weekend 1", "weekend 2", "weekend 3"]
    assert len(fh.calls) == 3
    assert len(ev.news("NVDA", days=7, limit=25, session=session)) == 30 and len(fh.calls) == 3


def test_news_window_reaches_back_to_the_session(make_argus):
    """A window shorter than the gap to the last session (a Monday after a long weekend) still covers it."""
    now = datetime.now(UTC)
    session = (now - timedelta(days=4)).date()
    item = {"datetime": int(datetime(session.year, session.month, session.day, 18, tzinfo=UTC).timestamp()),
            "headline": "session news", "source": "Wire", "url": "s"}
    fh = TruncatingNews([item])
    ev = EventsService(make_argus().engine, fh)
    assert [n["headline"] for n in ev.news("X", days=2, limit=5, session=session)] == ["session news"]
    assert fh.calls[0] == (session_before(session), now.date())


def test_daily_brief_shape(make_argus):
    a = make_argus([FakeQuotes("fake", {"AAA": (110, 100), "BBB": (95, 100), "SPY": (500, 495)})])
    a.portfolios.create_portfolio("growth")
    a.portfolios.add_transactions("growth", [TxnInput("BUY", "AAA", NOW - timedelta(days=30), 10, 90),
                                             TxnInput("BUY", "BBB", NOW - timedelta(days=30), 10, 100)])
    a.alerts.create("BBB", "day_loss_pct", 3)
    a.notes.add("AAA", "thesis", kind="thesis", review_on=datetime.now(UTC).date())
    b = a.daily_brief("growth", news=False)
    assert b["top_gainers"][0]["symbol"] == "AAA" and b["top_losers"][0]["symbol"] == "BBB"
    assert b["benchmark"]["symbol"] == "SPY" and b["totals"]["position_count"] == 2
    assert [(x["symbol"], x["held"], x["lists"]) for x in b["alerts_fired"]] == [("BBB", True, [])]
    assert b["theses_due"][0]["symbol"] == "AAA"


def test_brief_lists_watchlist_and_sold_today_alerts(make_argus):
    """A fired alert on a watchlist-only name, or on a position sold in the session, stays in the
    brief's alerts_fired (marked not held), as on the Dashboard (B-227)."""
    a = make_argus([FakeQuotes("fake", {"AAA": (110, 100), "BBB": (95, 100), "WWW": (90, 100), "SPY": (500, 495)})])
    a.portfolios.create_portfolio("growth")
    a.portfolios.add_transactions("growth", [TxnInput("BUY", "AAA", NOW - timedelta(days=30), 10, 90),
                                             TxnInput("BUY", "BBB", NOW - timedelta(days=30), 10, 100)])
    a.watchlists.add(["WWW"], name="candidates")
    a.alerts.create("AAA", "price_above", 105)
    a.alerts.create("BBB", "day_loss_pct", 3)
    a.alerts.create("WWW", "price_below", 95)
    a.evaluate_alerts()
    a.portfolios.add_transactions("growth", [TxnInput("SELL", "BBB", datetime.now(UTC), 10, 95)])
    b = a.daily_brief("growth", news=False)
    rows = {x["symbol"]: (x["held"], x["lists"]) for x in b["alerts_fired"]}
    assert rows == {"AAA": (True, []), "BBB": (False, []), "WWW": (False, ["candidates"])}
    assert b["alerts_fired"][0]["symbol"] == "AAA"


def test_notes_due_include_watchlist_symbols_marked_not_held(make_argus):
    # A due note on a watchlist-only name shows (held: false) beside held ones; archived and
    # untracked ones don't, nor one held only in another portfolio (B-183)
    from argus.market_calendar import NY

    a = make_argus([FakeQuotes("fake", {s: (100, 100) for s in ("AAA", "BBB", "WWW", "XXX", "ZZZ", "SPY")})])
    a.portfolios.create_portfolio("growth")
    a.portfolios.create_portfolio("income")
    a.portfolios.add_transactions("growth", [TxnInput("BUY", "AAA", NOW - timedelta(days=30), 10, 90)])
    a.portfolios.add_transactions("income", [TxnInput("BUY", "BBB", NOW - timedelta(days=30), 10, 90)])
    a.watchlists.add(["WWW"])
    a.watchlists.add(["XXX"], name="Ideas")
    today = datetime.now(NY).date()
    for sym in ("AAA", "BBB", "WWW", "ZZZ"):
        a.notes.add(sym, f"{sym} thesis", kind="thesis", review_on=today)
    a.notes.add("XXX", "overdue", review_on=today - timedelta(days=3))
    a.notes.add("ZZZ", "later", review_on=today + timedelta(days=30))
    archived = a.notes.add("WWW", "old view", review_on=today)["id"]
    a.notes.update(archived, archived=True)

    def rows(notes):
        return [(n["symbol"], n["text"], n["held"], n["lists"]) for n in notes]

    expected = [("XXX", "overdue", False, ["Ideas"]), ("AAA", "AAA thesis", True, []),
                ("WWW", "WWW thesis", False, ["Watchlist"])]
    assert rows(a.notes_due("growth")) == expected
    assert rows(a.daily_brief("growth", news=False)["theses_due"]) == expected
    # "all": held in any portfolio counts as held
    assert [(n["symbol"], n["held"]) for n in a.notes_due("all")] == [
        ("XXX", False), ("AAA", True), ("BBB", True), ("WWW", False)]


def test_notes_due_keep_the_newest_note_per_symbol(make_argus):
    # B-229: a newer note supersedes older ones (counted in `older`, not listed on their own); each row
    # says when it's due; a note written today for next week is this_week, not overdue; archived
    # notes are neither listed nor counted.
    from argus.db import session_scope
    from argus.market_calendar import NY
    from argus.models import Note

    a = make_argus([FakeQuotes("fake", {s: (100, 100) for s in ("AAA", "BBB", "CCC", "DDD", "SPY")})])
    a.portfolios.create_portfolio("growth")
    a.portfolios.add_transactions("growth", [TxnInput("BUY", s, NOW - timedelta(days=30), 10, 90)
                                             for s in ("AAA", "BBB", "CCC", "DDD")])
    today = datetime.now(NY).date()
    old = a.notes.add("AAA", "old AAA view", kind="thesis", review_on=today - timedelta(days=4))["id"]
    gone = a.notes.add("AAA", "archived AAA", review_on=today - timedelta(days=2))["id"]
    a.notes.update(gone, archived=True)
    new = a.notes.add("AAA", "new AAA view", kind="thesis", review_on=today + timedelta(days=5))["id"]
    a.notes.add("BBB", "BBB overdue", kind="thesis", review_on=today - timedelta(days=1))
    a.notes.add("CCC", "CCC today", review_on=today)
    # An overdue review superseded by a newer note pushing it past the week: not listed at all.
    a.notes.add("DDD", "DDD stale", review_on=today - timedelta(days=3))
    a.notes.add("DDD", "DDD next month", review_on=today + timedelta(days=30))
    # Backdate the first AAA note so creation order doesn't hinge on the clock's resolution.
    with session_scope(a.engine) as s:
        s.get(Note, old).created_at = datetime.now(UTC) - timedelta(days=10)

    due = a.notes_due("growth")
    assert [(n["symbol"], n["id"] if n["symbol"] == "AAA" else n["text"], n["when"], n["older"]) for n in due] == [
        ("BBB", "BBB overdue", "overdue", 0), ("CCC", "CCC today", "today", 0), ("AAA", new, "this_week", 1)]
    assert old not in {n["id"] for n in due} and gone not in {n["id"] for n in due}
    assert [(n["symbol"], n["when"], n["older"]) for n in a.daily_brief("growth", news=False)["theses_due"]] == [
        ("BBB", "overdue", 0), ("CCC", "today", 0), ("AAA", "this_week", 1)]


def test_full_sell_switches_off_position_alerts_and_drops_notes_from_due(make_argus):
    # B-191: selling all of a symbol held nowhere else switches off its price/cost alerts and takes
    # its earlier notes off the due list; nothing is deleted, and other alert kinds stay on.
    from argus.market_calendar import NY

    a = make_argus([FakeQuotes("fake", {s: (100, 100) for s in ("AAA", "BBB", "SPY")})])
    a.portfolios.create_portfolio("growth")
    a.portfolios.create_portfolio("income")
    a.portfolios.add_transactions("growth", [TxnInput("BUY", "AAA", NOW - timedelta(days=30), 10, 90),
                                             TxnInput("BUY", "BBB", NOW - timedelta(days=30), 10, 90)])
    a.portfolios.add_transactions("income", [TxnInput("BUY", "BBB", NOW - timedelta(days=30), 5, 90)])
    a.watchlists.add(["AAA"])
    exit_ = a.alerts.create("AAA", "price_below", 80)["id"]
    cost = a.alerts.create("AAA", "below_cost_pct", 10)["id"]
    move = a.alerts.create("AAA", "day_move_pct", 5)["id"]
    bbb = a.alerts.create("BBB", "price_below", 80)["id"]
    today = datetime.now(NY).date()
    note = a.notes.add("AAA", "exit below 80", kind="thesis", review_on=today)["id"]
    a.notes.add("BBB", "BBB thesis", kind="thesis", review_on=today)
    # Written days before the closing sell's session, reviewing on it: about the position (B-234).
    from argus.db import session_scope
    from argus.models import Note
    with session_scope(a.engine) as s:
        s.get(Note, note).created_at = datetime.now(UTC) - timedelta(days=5)

    def active():
        return {x["id"] for x in a.alerts.list()}

    # A partial sell changes nothing.
    out = a.add_transactions("growth", [TxnInput("SELL", "AAA", NOW - timedelta(days=1), 4, 100)])
    assert out["closed_positions"] == [] and active() == {exit_, cost, move, bbb}
    # The dry run of the closing sell previews what it would switch off, and switches off nothing.
    sell_all = TxnInput("SELL", "AAA", datetime.now(UTC), 6, 100)  # its session is the review day
    out = a.add_transactions("growth", [sell_all], dry_run=True)
    assert out["closed_positions"] == [{"symbol": "AAA", "still_held_elsewhere": False,
                                        "alerts_deactivated": [exit_, cost]}]
    assert active() == {exit_, cost, move, bbb}
    assert note in {n["id"] for n in a.notes_due("growth")}
    out = a.add_transactions("growth", [sell_all])
    assert out["closed_positions"] == [{"symbol": "AAA", "still_held_elsewhere": False,
                                        "alerts_deactivated": [exit_, cost]}]
    assert active() == {move, bbb}
    assert {x["id"] for x in a.alerts.list(include_inactive=True)} == {exit_, cost, move, bbb}
    assert [n["symbol"] for n in a.notes_due("growth")] == ["BBB"] == [n["symbol"] for n in a.notes_due("all")]
    assert note in {n["id"] for n in a.notes.list()}  # kept, just not due
    # A note written after the sale (a re-entry plan on a watched name) is due again.
    a.notes.add("AAA", "re-enter under 70", review_on=today)
    assert [n["text"] for n in a.notes_due("growth")] == ["re-enter under 70", "BBB thesis"]
    # Still held in another portfolio: its alert stays on and its note stays due.
    out = a.add_transactions("growth", [TxnInput("SELL", "BBB", NOW, 10, 100)])
    assert out["closed_positions"] == [{"symbol": "BBB", "still_held_elsewhere": True, "alerts_deactivated": []}]
    assert bbb in active()
    assert "BBB" in [n["symbol"] for n in a.notes_due("all")]
    out = a.add_transactions("income", [TxnInput("SELL", "BBB", NOW, 5, 100)], dry_run=True)
    assert out["closed_positions"] == [{"symbol": "BBB", "still_held_elsewhere": False, "alerts_deactivated": [bbb]}]


def test_notes_due_keep_a_sell_note_written_the_evening_of_the_sale(make_argus):
    # B-234: the trader sells at the session's mid (stamped 21:00 UTC) and writes the sell note with its
    # re-entry plan that evening (02:16 UTC the next day), seconds before recording the sale. That note,
    # like ADBE note 31 (sell 12-07, written 12-08 02:16 UTC, review 12-10), stays due and is marked
    # closed_position; a pre-sale note reviewing on or before the sell's session stays hidden.
    from argus.db import session_scope
    from argus.market_calendar import NY
    from argus.models import Note

    a = make_argus([FakeQuotes("fake", {s: (100, 100) for s in ("AAA", "BBB", "CCC", "SPY")})])
    a.portfolios.create_portfolio("growth")
    today = datetime.now(NY).date()
    session = today - timedelta(days=2)
    at = lambda d, h, m=0: datetime(d.year, d.month, d.day, h, m, tzinfo=UTC)  # noqa: E731
    a.portfolios.add_transactions("growth", [TxnInput("BUY", s, NOW - timedelta(days=30), 5, 90)
                                             for s in ("AAA", "BBB", "CCC")])
    a.watchlists.add(["AAA", "BBB", "CCC"], name="candidates")
    stale_aaa = a.notes.add("AAA", "AAA hold", review_on=session - timedelta(days=1))["id"]
    plan = a.notes.add("AAA", "Sell all; re-buy if FQ4 holds", review_on=session + timedelta(days=3))["id"]
    stale = a.notes.add("BBB", "BBB hold, review on the sell day", review_on=session)["id"]
    evening = a.notes.add("CCC", "Sold; check the close tomorrow", review_on=session)["id"]
    with session_scope(a.engine) as s:
        s.get(Note, stale_aaa).created_at = at(session - timedelta(days=6), 2, 16)
        s.get(Note, plan).created_at = at(session + timedelta(days=1), 2, 16)
        s.get(Note, stale).created_at = at(session - timedelta(days=4), 2, 16)
        s.get(Note, evening).created_at = at(session + timedelta(days=1), 2, 17)
    a.add_transactions("growth", [TxnInput("SELL", s, at(session, 21), 5, 100) for s in ("AAA", "BBB", "CCC")])

    due = a.notes_due("growth")
    assert [(n["id"], n["held"], n["closed_position"], n["older"]) for n in due] == [
        (evening, False, True, 0), (plan, False, True, 0)]
    assert stale not in {n["id"] for n in a.notes_due("all")}
    assert [(n["symbol"], n["closed_position"]) for n in a.daily_brief("growth", news=False)["theses_due"]] == [
        ("CCC", True), ("AAA", True)]
    # Bought back: an ordinary held row again, and the newest-note rule still applies.
    a.portfolios.add_transactions("growth", [TxnInput("BUY", "BBB", NOW, 5, 100)])
    assert {n["symbol"]: (n["id"], n["closed_position"]) for n in a.notes_due("growth")}["BBB"] == (stale, False)


def test_daily_brief_movers_keep_their_sign(make_argus):
    # Mostly up on the day: losers must not be padded with gainers (nor gainers with losers).
    a = make_argus([FakeQuotes("fake", {"AAA": (110, 100), "BBB": (101, 100), "CCC": (100, 100),
                                        "DDD": (99, 100), "SPY": (500, 495)})])
    a.portfolios.create_portfolio("growth")
    a.portfolios.add_transactions("growth", [TxnInput("BUY", s, NOW - timedelta(days=30), 10, 90)
                                             for s in ("AAA", "BBB", "CCC", "DDD")])
    b = a.daily_brief("growth", news=False)
    assert [m["symbol"] for m in b["top_gainers"]] == ["AAA", "BBB"]
    assert [m["symbol"] for m in b["top_losers"]] == ["DDD"]


def test_daily_brief_is_scoped_to_its_portfolio(make_argus):
    from argus.db import session_scope
    from argus.market_calendar import NY
    from argus.models import Event

    a = make_argus([FakeQuotes("fake", {"AAA": (95, 100), "BBB": (95, 100), "WWW": (95, 100), "SPY": (500, 495)})])
    a.portfolios.create_portfolio("growth")
    a.portfolios.create_portfolio("income")
    a.portfolios.add_transactions("growth", [TxnInput("BUY", "AAA", NOW - timedelta(days=30), 10, 90)])
    a.portfolios.add_transactions("income", [TxnInput("BUY", "BBB", NOW - timedelta(days=30), 10, 90)])
    a.watchlists.add(["WWW"])
    today = datetime.now(NY).date()
    a.events.refresh(["AAA", "BBB", "WWW"])  # mark fresh so the brief keeps the rows below
    with session_scope(a.engine) as s:
        for sym in ("AAA", "BBB", "WWW"):
            s.add(Event(symbol=sym, kind="earnings", d=today + timedelta(days=2), hour="amc", data={}, source="t"))
            s.add(Event(symbol=sym, kind="ex_dividend", d=today + timedelta(days=3), data={}, source="t"))
        # Reported today: it already happened, so it is recent, not upcoming.
        s.add(Event(symbol="BBB", kind="earnings", d=today, hour="bmo", data={"epsActual": 1.1}, source="t"))
    for sym in ("AAA", "BBB", "WWW"):
        a.alerts.create(sym, "day_loss_pct", 3)
        a.notes.add(sym, "thesis", kind="thesis", review_on=today)

    def pairs(rows):
        return [(e["symbol"], e["held"]) for e in rows]

    b = a.daily_brief("income", news=False)
    assert pairs(b["earnings_upcoming"]) == [("BBB", True)]
    assert pairs(b["dividends_upcoming"]) == [("BBB", True)]
    assert [(e["symbol"], e["date"]) for e in b["earnings_recent"]] == [("BBB", today.isoformat())]
    # Every alert of the account that fired, not only this portfolio's holdings (B-227).
    assert sorted((x["symbol"], x["held"], tuple(x["lists"])) for x in b["alerts_fired"]) == [
        ("AAA", False, ()), ("BBB", True, ()), ("WWW", False, ("Watchlist",))]
    assert b["alerts_fired"][0]["symbol"] == "BBB"  # held first
    assert [(x["symbol"], x["held"]) for x in b["theses_due"]] == [("BBB", True), ("WWW", False)]

    g = a.daily_brief("growth", news=False)
    assert pairs(g["earnings_upcoming"]) == pairs(g["dividends_upcoming"]) == [("AAA", True)]
    assert g["earnings_recent"] == []
    assert {x["symbol"]: x["held"] for x in g["alerts_fired"]} == {"AAA": True, "BBB": False, "WWW": False}
    assert [(x["symbol"], x["held"]) for x in g["theses_due"]] == [("AAA", True), ("WWW", False)]


def test_daily_brief_dividends_use_the_coming_up_window(make_argus):
    # An ex-date 9 days out shows in the Dashboard's Coming up (14 days), so the brief lists it too;
    # its earnings stay a 7-day look (B-136)
    from argus.app import EVENTS_DAYS_AHEAD
    from argus.db import session_scope
    from argus.market_calendar import NY
    from argus.models import Event

    a = make_argus([FakeQuotes("fake", {"TTT": (100, 100), "SPY": (500, 495)})])
    a.portfolios.create_portfolio("p")
    a.portfolios.add_transactions("p", [TxnInput("BUY", "TTT", NOW - timedelta(days=30), 10, 90)])
    today = datetime.now(NY).date()
    a.events.refresh(["TTT"])  # mark fresh so the brief keeps the rows below
    with session_scope(a.engine) as s:
        for days in (9, 13, 15):
            s.add(Event(symbol="TTT", kind="ex_dividend", d=today + timedelta(days=days), data={}, source="t"))
        s.add(Event(symbol="TTT", kind="earnings", d=today + timedelta(days=10), hour="amc", data={}, source="t"))

    b = a.daily_brief("p", news=False)
    assert EVENTS_DAYS_AHEAD == 14
    assert (b["dividends_days_ahead"], b["earnings_days_ahead"]) == (14, 7)
    assert [e["date"] for e in b["dividends_upcoming"]] == [(today + timedelta(days=d)).isoformat() for d in (9, 13)]
    assert all(e["held"] for e in b["dividends_upcoming"])
    assert b["earnings_upcoming"] == []
    coming_up = a.upcoming_events(refresh=False, portfolio="p")["upcoming"]  # what the Dashboard shows
    assert [e for e in coming_up if e["kind"] != "earnings"] == b["dividends_upcoming"]


def test_daily_brief_reads_every_named_watchlist(make_argus):
    from argus.db import session_scope
    from argus.market_calendar import NY
    from argus.models import Event

    a = make_argus([FakeQuotes("fake", {"AAA": (100, 100), "NVDA": (110, 100), "TSLA": (80, 100),
                                        "KO": (101, 100), "SPY": (500, 495)})])
    a.portfolios.create_portfolio("growth")
    a.portfolios.add_transactions("growth", [TxnInput("BUY", "AAA", NOW - timedelta(days=30), 10, 90)])
    # No list named "Watchlist" at all: only named lists, NVDA on two of them.
    a.watchlists.add(["NVDA", "KO"], name="candidates")
    a.watchlists.add(["TSLA", "NVDA", "AAA"], name="growth-candidates")
    today = datetime.now(NY).date()
    a.events.refresh(["AAA", "NVDA", "TSLA", "KO"])  # mark fresh so the brief keeps the rows below
    with session_scope(a.engine) as s:
        s.add(Event(symbol="NVDA", kind="earnings", d=today + timedelta(days=2), hour="amc", data={}, source="t"))
        s.add(Event(symbol="TSLA", kind="earnings", d=today - timedelta(days=2), hour="amc",
                    data={"epsActual": 0.5}, source="t"))
        s.add(Event(symbol="KO", kind="earnings", d=today + timedelta(days=30), hour="bmo", data={}, source="t"))
        s.add(Event(symbol="AAA", kind="earnings", d=today + timedelta(days=3), hour="bmo", data={}, source="t"))

    b = a.daily_brief("growth", news=False)
    assert [(m["symbol"], m["change_pct"], m["lists"]) for m in b["watchlist_movers"]] == [
        ("NVDA", pytest.approx(10), ["candidates", "growth-candidates"]),
        ("TSLA", pytest.approx(-20), ["growth-candidates"])]
    we = b["watchlist_earnings"]
    assert [(e["symbol"], e["lists"], e["held"]) for e in we["upcoming"]] == [
        ("NVDA", ["candidates", "growth-candidates"], False), ("AAA", ["growth-candidates"], True)]
    assert [(e["symbol"], e["date"]) for e in we["recent"]] == [("TSLA", (today - timedelta(days=2)).isoformat())]
    # The portfolio's own earnings still list only its holdings (B-033).
    assert [e["symbol"] for e in b["earnings_upcoming"]] == ["AAA"]


@pytest.mark.parametrize("hour,hm,actual,happened", [
    ("bmo", (9, 0), None, False), ("bmo", (10, 0), None, True),
    ("amc", (15, 0), None, False), ("amc", (16, 30), None, True),
    (None, (8, 0), 1.0, True), (None, (15, 0), None, False),
    (None, (23, 0), None, True),  # dated a session that has closed (B-208)
])
def test_todays_earnings_count_as_happened_once_reported_or_past_their_time(hour, hm, actual, happened):
    from argus.app import _event_happened
    from argus.market_calendar import NY

    now = datetime(2026, 10, 20, *hm, tzinfo=NY)
    e = {"symbol": "X", "kind": "earnings", "date": "2026-10-20", "hour": hour}
    if actual is not None:
        e["epsActual"] = actual
    assert _event_happened(e, now) is happened
    assert _event_happened(e | {"date": "2026-10-19"}, now) is True
    assert _event_happened({**e, "date": "2026-10-21", "epsActual": None}, now) is False


@pytest.mark.parametrize("hm,happened", [((15, 0), False), ((18, 0), True)])
def test_todays_ex_date_has_happened_once_its_session_closes(hm, happened):
    # NVDA's 12-02 ex-date still listed as coming up on the evening of 12-02 (B-208)
    from argus.app import _event_happened
    from argus.market_calendar import NY

    now = datetime(2026, 12, 2, *hm, tzinfo=NY)
    for kind in ("ex_dividend", "dividend_pay"):
        assert _event_happened({"symbol": "X", "kind": kind, "date": "2026-12-02"}, now) is happened
    # On a day with no session, today's events are still ahead (the last session was Friday).
    sat = datetime(2026, 12, 5, 18, tzinfo=NY)
    assert _event_happened({"symbol": "X", "kind": "ex_dividend", "date": "2026-12-05"}, sat) is False


def test_coming_up_leaves_out_events_on_or_before_the_last_session(make_argus, monkeypatch):
    # Evening of 12-02 after the close: the 12-02 ex-date and a past earnings date are behind us,
    # in the Dashboard's Coming up (/api/events) and the brief alike (B-208)
    import argus.app as app_mod
    from argus.db import session_scope
    from argus.market_calendar import NY
    from argus.models import Event

    evening = datetime(2026, 12, 2, 18, tzinfo=NY)

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return evening.astimezone(tz) if tz else evening.astimezone(UTC).replace(tzinfo=None)

    monkeypatch.setattr(app_mod, "datetime", Clock)
    a = make_argus([FakeQuotes("fake", {"TTT": (100, 100), "SPY": (500, 495)})])
    a.portfolios.create_portfolio("p")
    a.portfolios.add_transactions("p", [TxnInput("BUY", "TTT", datetime(2026, 10, 1, 15, tzinfo=UTC), 10, 90)])
    a.events.refresh(["TTT"])
    with session_scope(a.engine) as s:
        s.add(Event(symbol="TTT", kind="ex_dividend", d=date(2026, 12, 2), data={}, source="t"))
        s.add(Event(symbol="TTT", kind="ex_dividend", d=date(2026, 12, 3), data={}, source="t"))
        s.add(Event(symbol="TTT", kind="earnings", d=date(2026, 11, 30), hour=None, data={"epsActual": 1.0}, source="t"))
        s.add(Event(symbol="TTT", kind="earnings", d=date(2026, 12, 9), hour="amc", data={}, source="t"))

    ev = a.upcoming_events(refresh=False, portfolio="p")
    upcoming = [(e["kind"], e["date"]) for e in ev["upcoming"] if not e.get("estimated")]
    assert upcoming == [("ex_dividend", "2026-12-03"), ("earnings", "2026-12-09")]
    assert {("ex_dividend", "2026-12-02"), ("earnings", "2026-11-30")} <= {(e["kind"], e["date"]) for e in ev["recent"]}
    b = a.daily_brief("p", news=False)
    assert [e["date"] for e in b["dividends_upcoming"] if not e.get("estimated")] == ["2026-12-03"]
    assert all(e["date"] > "2026-12-02" for e in b["earnings_upcoming"] + b["dividends_upcoming"])


@pytest.mark.parametrize("day", [None, "2026-10-28", "2026-11-27", "2026-11-30", "2026-12-24", "2026-12-28",
                                 "2026-12-31", "2027-01-30", "2027-02-26", "2027-02-28", "2027-03-01",
                                 "2027-05-28", "2027-07-29"])
def test_dividend_events_follow_ex_date_ownership_and_projection(make_argus, freeze_today, day):
    from argus.db import session_scope
    from argus.market_calendar import NY, session_before, session_on_or_after
    from argus.models import DividendHistory, Event
    from argus.services.dividends import add_months

    if day:
        freeze_today(date.fromisoformat(day))
    today = datetime.now(NY).date()
    a = make_argus([FakeQuotes("fake", {s: (100, 100) for s in ("JJJ", "MMM", "AAA", "SPY")})])
    ex, pay = today - timedelta(days=20), today + timedelta(days=3)
    a.portfolios.create_portfolio("late")
    a.portfolios.create_portfolio("early")
    a.portfolios.add_transactions("late", [TxnInput("BUY", "JJJ", datetime.now(UTC) - timedelta(days=10), 10, 90),
                                           TxnInput("BUY", "MMM", datetime.now(UTC) - timedelta(days=200), 10, 90),
                                           TxnInput("BUY", "AAA", datetime.now(UTC) - timedelta(days=200), 10, 90)])
    a.portfolios.add_transactions("early", [TxnInput("BUY", "JJJ", datetime.now(UTC) - timedelta(days=30), 5, 90)])
    # MMM and AAA pay monthly; their next ex-date lands about here: on the same day of the month as
    # their history when every month has that day, else (the 29th-31st) they're month-end payers
    # going ex on each month's last trading day, and so is their next ex-date.
    def usual(d: date) -> date:
        return session_before(add_months(d.replace(day=1), 1)) if month_end else d

    target = today + timedelta(days=3)
    while (month_end := target.day > 28) and usual(target) <= today:  # a holiday 05-31 moves May's to today
        target += timedelta(days=1)
    monthly = [[usual(add_months(target, -k)).isoformat(), 0.25] for k in range(6, 0, -1)]
    a.events.refresh(["JJJ", "MMM", "AAA"])  # mark fresh so the rows below stay
    with session_scope(a.engine) as s:
        for sym, data in (("JJJ", [[add_months(ex, -3).isoformat(), 1.0], [ex.isoformat(), 1.0]]),
                          ("MMM", monthly), ("AAA", monthly)):
            s.add(DividendHistory(symbol=sym, as_of=datetime.now(UTC), data=data))
        s.add(Event(symbol="JJJ", kind="dividend_pay", d=pay, data={}, source="t"))
        s.add(Event(symbol="AAA", kind="ex_dividend", d=target - timedelta(days=1), data={}, source="t"))

    # (1) "late" bought JJJ after its ex-date: not owed the payment; "early" is
    b = a.daily_brief("late", news=False)
    assert [e["symbol"] for e in b["dividends_upcoming"] if e["kind"] == "dividend_pay"] == []
    early = a.upcoming_events(refresh=False, portfolio="early")["upcoming"]
    assert [(e["symbol"], e["held"], e["entitled"], e["ex_date"]) for e in early] == [("JJJ", True, True, ex.isoformat())]
    assert early[0]["amount"] == pytest.approx(5.0)
    jjj = a.upcoming_events(refresh=False, symbols=["JJJ"])["upcoming"]  # stock page: any portfolio
    assert [(e["kind"], e["held"], e["entitled"]) for e in jjj] == [("dividend_pay", True, True)]

    # (2) + (3) MMM's projected ex-date (moved to a trading day) shows as an estimate, the same date as
    # the Dividends page; AAA's announced ex-date replaces its estimate
    est = session_on_or_after(usual(target)).isoformat()
    div = {h["symbol"]: h for h in a.dividends("late")["holdings"]}
    assert div["MMM"]["next_ex_date_est"] == est
    rows = [(e["symbol"], e["date"], e.get("estimated", False), e["held"]) for e in b["dividends_upcoming"]]
    assert rows == sorted([("MMM", est, True, True), ("AAA", (target - timedelta(days=1)).isoformat(), False, True)],
                          key=lambda r: (r[1], r[0]))
    mmm = next(e for e in b["dividends_upcoming"] if e["symbol"] == "MMM")
    assert mmm["amount"] == pytest.approx(2.5)


def test_dividend_events_separate_held_now_from_entitled(make_argus):
    """B-181: `held` is a current position; `entitled` (and the amount) follows the ex-date."""
    from argus.db import session_scope
    from argus.market_calendar import NY
    from argus.models import DividendHistory, Event
    from argus.services.dividends import add_months

    today = datetime.now(NY).date()
    ex, pay = today - timedelta(days=20), today + timedelta(days=3)
    a = make_argus([FakeQuotes("fake", {s: (100, 100) for s in ("KKK", "LLL", "NNN", "SPY")})])
    a.portfolios.create_portfolio("p")
    now = datetime.now(UTC)
    a.portfolios.add_transactions("p", [TxnInput("BUY", "KKK", now - timedelta(days=10), 10, 90),   # after the ex-date
                                        TxnInput("BUY", "LLL", now - timedelta(days=30), 4, 90),    # before it ...
                                        TxnInput("SELL", "LLL", now - timedelta(days=5), 4, 95)])   # ... sold since
    a.events.refresh(["KKK", "LLL"])
    with session_scope(a.engine) as s:
        for sym in ("KKK", "LLL"):
            s.add(DividendHistory(symbol=sym, as_of=now, data=[[add_months(ex, -3).isoformat(), 0.5], [ex.isoformat(), 0.5]]))
            s.add(Event(symbol=sym, kind="dividend_pay", d=pay, data={}, source="t"))
    rows = {e["symbol"]: e for e in a.upcoming_events(refresh=False, symbols=["KKK", "LLL"])["upcoming"]
            if e["kind"] == "dividend_pay"}
    assert (rows["KKK"]["held"], rows["KKK"]["entitled"], rows["KKK"]["amount"]) == (True, False, 0)
    assert (rows["LLL"]["held"], rows["LLL"]["entitled"]) == (False, True)
    assert rows["LLL"]["amount"] == pytest.approx(2.0)
    # The portfolio's own calendar (and so the brief) lists the payments it's owed, a sold position's too
    # (B-247); KKK's isn't owed and its ex-date is out of the window, so it stays out
    pays = [(e["symbol"], e["held"], e["entitled"]) for e in a.upcoming_events(refresh=False, portfolio="p")["upcoming"]
            if e["kind"] == "dividend_pay"]
    assert pays == [("LLL", False, True)]
    brief = a.daily_brief("p", news=False)["dividends_upcoming"]
    assert [(e["symbol"], e["kind"]) for e in brief if e["kind"] == "dividend_pay"] == [("LLL", "dividend_pay")]
    # With the ex-date in the window, KKK's unowed payment shows beside it (amount 0); LLL's ex-date shows
    # (owed), and a symbol the portfolio never held stays out
    a.portfolios.create_portfolio("q")
    a.portfolios.add_transactions("q", [TxnInput("BUY", "NNN", now - timedelta(days=400), 1, 90)])
    with session_scope(a.engine) as s:
        for sym in ("KKK", "LLL", "NNN"):
            s.add(Event(symbol=sym, kind="ex_dividend", d=ex, data={}, source="t"))
        s.add(Event(symbol="NNN", kind="dividend_pay", d=pay, data={}, source="t"))
    wide = a.upcoming_events(refresh=False, portfolio="p", days_back=30)
    rows = [(e["symbol"], e["kind"], e["entitled"]) for e in wide["recent"] + wide["upcoming"]]
    assert sorted(rows) == [("KKK", "dividend_pay", False), ("KKK", "ex_dividend", False),
                            ("LLL", "dividend_pay", True), ("LLL", "ex_dividend", True)]


def test_announced_ex_date_replaces_a_distant_estimate_and_projections_cross_the_year_end(make_argus):
    from argus.db import session_scope
    from argus.market_calendar import NY
    from argus.models import DividendHistory, Event
    from argus.services.dividends import add_months

    today = datetime.now(NY).date()
    a = make_argus([FakeQuotes("fake", {s: (100, 100) for s in ("KKK", "JJJ", "SPY")})])
    a.portfolios.create_portfolio("inc")
    a.portfolios.add_transactions("inc", [TxnInput("BUY", s, datetime.now(UTC) - timedelta(days=400), 10, 90)
                                          for s in ("KKK", "JJJ")])
    guess, declared = today + timedelta(days=19), today + timedelta(days=5)  # KO-style: 14 days apart
    a.events.refresh(["KKK", "JJJ"])  # mark fresh so the rows below stay
    with session_scope(a.engine) as s:
        s.add(DividendHistory(symbol="KKK", as_of=datetime.now(UTC),
                              data=[[add_months(guess, -3 * k).isoformat(), 0.5] for k in range(4, 0, -1)]))
        s.add(DividendHistory(symbol="JJJ", as_of=datetime.now(UTC),
                              data=[[add_months(today - timedelta(days=10), -3 * k).isoformat(), 1.0]
                                    for k in range(3, -1, -1)]))
        s.add(Event(symbol="KKK", kind="ex_dividend", d=declared, data={}, source="t"))
        s.add(Event(symbol="KKK", kind="dividend_pay", d=guess, data={}, source="t"))

    # one December-style payment: the declared ex-date with the expected amount, and its pay date
    rows = [e for e in a.upcoming_events(days_ahead=40, refresh=False, portfolio="inc")["upcoming"]
            if e["symbol"] == "KKK"]
    assert [(e["kind"], e["date"], e.get("estimated", False)) for e in rows] == [
        ("ex_dividend", declared.isoformat(), False), ("dividend_pay", guess.isoformat(), False)]
    assert [e["amount"] for e in rows] == [pytest.approx(5.0), pytest.approx(5.0)]
    assert rows[1]["ex_date"] == declared.isoformat()
    div = {h["symbol"]: h for h in a.dividends("inc")["holdings"]}
    assert (div["KKK"]["next_ex_date_est"], div["KKK"]["next_ex_date_announced"]) == (declared.isoformat(), True)

    # a window reaching into next year gets next year's estimates; the Dividends page always has a next date
    days = (date(today.year + 1, 1, 1) - today).days + 100
    jjj = [e for e in a.upcoming_events(days_ahead=days, refresh=False, portfolio="inc")["upcoming"]
           if e["symbol"] == "JJJ"]
    assert any(e["date"] > f"{today.year}-12-31" and e["estimated"] for e in jjj)
    assert div["JJJ"]["next_ex_date_est"] is not None


@pytest.mark.parametrize("day", ["2026-11-06", "2026-12-05", "2026-12-19", "2026-12-28", "2027-01-05",
                                 "2027-02-03"])
def test_december_double_payer_on_the_dividends_page(make_argus, freeze_today, day):
    # A Vanguard bond fund's two December payments both land in December, none in January (B-141)
    from argus.db import session_scope
    from argus.models import DividendHistory
    from tests.test_dividends import _vanguard_bond_history

    today = freeze_today(date.fromisoformat(day))
    a = make_argus([FakeQuotes("fake", {s: (72, 72) for s in ("BND", "SPY")})])
    a.portfolios.create_portfolio("inc")
    a.portfolios.add_transactions("inc", [TxnInput("BUY", "BND", datetime.now(UTC) - timedelta(days=900), 100, 72)])
    with session_scope(a.engine) as s:
        s.add(DividendHistory(symbol="BND", as_of=datetime.now(UTC),
                              data=[list(x) for x in _vanguard_bond_history(today - timedelta(days=2))]))
    d = a.dividends("inc")
    ev = [e["ex_date"] for e in d["holdings"][0]["events"]]
    assert [x for x in ev if x[5:7] == "01"] == []
    second = {2026: "2026-12-18", 2027: "2027-12-20"}[today.year]  # 12-18-2027 is a Saturday
    assert [x for x in ev if x[5:7] == "12"] == [f"{today.year}-12-01", second]
    assert d["by_month"][11]["projected"] + d["by_month"][11]["received"] == pytest.approx(2 * 24.0)


# -- close below / above a moving average (B-170) ----------------------------------------------

def _sessions(n: int) -> list[date]:
    """The last `n` completed sessions, oldest first."""
    from argus.market_calendar import market_status
    d = date.fromisoformat(market_status()["last_session"])
    out = [d]
    while len(out) < n:
        out.append(session_before(out[-1]))
    return out[::-1]


def _bars(closes: list[float]):
    from argus.market_calendar import NY
    from argus.providers.base import Bar
    return [Bar(datetime.combine(d, datetime.min.time(), NY).astimezone(UTC), c, c, c, c, 1000)
            for d, c in zip(_sessions(len(closes)), closes)]


def test_sma_state_finds_the_crossing_session():
    from argus.services.alerts import sma_state

    days = [date(2026, 1, 1) + timedelta(days=i) for i in range(8)]
    st = sma_state(days, [10, 10, 10, 10, 10, 10, 9, 8], 3)  # above/at -> below on day 7
    assert st["side"] == "below" and st["since"] == days[6].isoformat() and st["close"] == 8
    assert check("close_below_sma", 3, None, st, None, None, TODAY)[0] is True
    assert check("close_above_sma", 3, None, st, None, None, TODAY)[0] is False
    up = sma_state(days, [10, 9, 8, 7, 6, 5, 9, 12], 3)
    assert up["side"] == "above" and up["since"] == days[6].isoformat()
    # Below for the whole history: no crossing seen, so nothing to fire on.
    assert sma_state(days, [10, 9, 8, 7, 6, 5, 4, 3], 3)["since"] is None
    short = sma_state(days[:2], [10, 9], 3)
    assert "only 2 daily closes" in short["reason"]
    assert check("close_below_sma", 3, None, short, None, None, TODAY) is None


def _sma_argus(make_argus, closes):
    from tests.conftest import FakeHistory
    return make_argus([FakeQuotes("fake", {"XLV": (closes[-1], closes[-2])})], history=FakeHistory(_bars(closes)))


def _backdate(a, alert_id, days=60):
    from argus.db import session_scope
    from argus.models import Alert
    with session_scope(a.engine) as s:
        s.get(Alert, alert_id).created_at = datetime.now(UTC) - timedelta(days=days)


def test_close_below_sma_fires_once_on_the_crossing(make_argus):
    from argus.market_calendar import market_status

    a = _sma_argus(make_argus, [182.0] * 59 + [178.4])  # XLV closes under its 50-day on the last session
    alert = a.alerts.create("XLV", "close_below_sma", 50, note="exit rule")
    assert alert["label"] == "Closes below the 50-day moving average"
    assert alert["now"]["side"] == "below" and alert["now"]["close"] == 178.4
    _backdate(a, alert["id"])  # made before that session closed
    session = date.fromisoformat(market_status()["last_session"])
    fired = a.alerts.evaluate({}, lambda s: {}, lambda acct: {}, {}, session)
    assert [f["symbol"] for f in fired] == ["XLV"]
    assert "closed 178.40 < 50-day average 181.93" in fired[0]["message"]
    detail = a.alerts.fired(since=date(2000, 1, 1))[0]["detail"]
    assert detail == {"period": 50, "session": session.isoformat(), "close": 178.4, "sma": 181.928,
                      "since": session.isoformat()}
    # Later sessions while it stays below the same crossing: not again.
    later = session + timedelta(days=1)
    assert a.alerts.evaluate({}, lambda s: {}, lambda acct: {}, {}, later) == []

    # The record travels with the account's snapshot (scripts/sim.py save / load).
    doc = a.account_snapshots.export()
    assert doc["tables"]["alert_event"][0]["detail"]["sma"] == 181.928
    a.account_snapshots.restore(doc, replace=True, dry_run=False)
    assert a.alerts.fired(since=date(2000, 1, 1))[0]["detail"] == detail


def test_close_below_sma_no_fire_while_already_below(make_argus):
    # Crossed three sessions ago, before the alert was made: already below, nothing to fire.
    a = _sma_argus(make_argus, [182.0] * 57 + [178.0, 177.0, 176.5])
    alert = a.alerts.create("XLV", "close_below_sma", 50)
    assert "Already below: fires after a close back above it" in alert["now"]["text"]
    assert a.evaluate_alerts() == []


def test_close_below_sma_with_too_little_history(make_argus):
    # Too little history for a 200-day average: no fire, and the reply says why.
    b = _sma_argus(make_argus, [100.0] * 119 + [80.0])
    long_ = b.alerts.create("XLV", "close_below_sma", 200)
    _backdate(b, long_["id"])
    assert long_["now"]["reason"] == "only 120 daily closes; a 200-day average needs 200"
    assert "can't judge the 200-day average yet" in long_["now"]["text"]
    assert b.evaluate_alerts() == []
    with pytest.raises(ArgusError):
        b.alerts.create("XLV", "close_above_sma", 37)  # the period must be one the UI offers


class _HistoryBySymbol:
    """Daily bars per symbol; a symbol it doesn't know has no history. Counts downloads per symbol."""
    name = "fake"

    def __init__(self, bars: dict):
        self.bars = bars
        self.calls: list[str] = []

    def get_history(self, symbol, start, end, interval):
        self.calls.append(symbol)
        return [b for b in self.bars.get(symbol, []) if b.ts >= start]


def test_alert_list_shows_where_the_close_stands(make_argus):
    # B-250: each active price or moving-average rule says where the last close stands against its level.
    from argus.market_calendar import market_status

    session = market_status()["last_session"]
    hist = _HistoryBySymbol({"TMUS": _bars([150.0] * 59 + [155.86]), "XLV": _bars([182.0] * 59 + [178.4])})
    a = make_argus([FakeQuotes("fake", {"TMUS": (155.86, 150.0), "XLV": (178.4, 182.0), "ZZZZ": (5.0, 5.0)})],
                   history=hist)
    price = a.alerts.create("TMUS", "price_below", 150, note="exit")
    avg = a.alerts.create("XLV", "close_below_sma", 50)
    move = a.alerts.create("XLV", "day_move_pct", 5)
    none = a.alerts.create("ZZZZ", "price_above", 10)  # no daily history at all
    off = a.alerts.create("TMUS", "price_above", 170)
    a.alerts.set_active(off["id"], False)

    hist.calls.clear()
    rows = {r["id"]: r for r in a.alerts.list(include_inactive=True)}
    assert rows[price["id"]]["now"] == {"session": session, "close": 155.86, "level": 150.0, "distance_pct": 3.91,
                                        "side": "above"}
    n = rows[avg["id"]]["now"]
    assert (n["close"], n["level"], n["distance_pct"], n["side"], n["period"], n["since"]) == (
        178.4, 181.928, -1.94, "below", 50, session)
    assert rows[move["id"]]["now"] is None  # a percent kind has no level
    assert rows[none["id"]]["now"] == {"reason": "no daily closes"}
    assert rows[off["id"]]["now"] is None  # inactive
    assert sorted(hist.calls) == ["TMUS", "ZZZZ"]  # one download per symbol at most; XLV's was cached on creation
    hist.calls.clear()
    a.alerts.list()
    assert hist.calls.count("ZZZZ") <= 1 and "TMUS" not in hist.calls

    # The background check doesn't compute it.
    assert all("now" not in r for r in a.alerts.list(now=False))


def test_alert_list_now_survives_a_failing_download(make_argus):
    # One symbol's download failing doesn't take the others' `now` with it.
    class Flaky(_HistoryBySymbol):
        def get_history(self, symbol, start, end, interval):
            if symbol == "BAD":
                from argus.providers.base import ProviderError
                raise ProviderError("Yahoo down")
            return super().get_history(symbol, start, end, interval)

    a = make_argus([FakeQuotes("fake", {"TMUS": (155.86, 150.0)})], history=Flaky({"TMUS": _bars([150.0] * 60)}))
    a.alerts.create("TMUS", "price_below", 140)
    a.alerts.create("BAD", "price_below", 10)
    rows = {r["symbol"]: r["now"] for r in a.alerts.list()}
    assert rows["TMUS"]["side"] == "above" and rows["TMUS"]["distance_pct"] == 7.14
    assert "Yahoo down" in rows["BAD"]["reason"]
