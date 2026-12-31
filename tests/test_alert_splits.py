"""Price alerts set before a stock split (B-311): judged on today's share basis, held while only the
quote shows the split, and never adjusted twice or stored over."""

from datetime import UTC, date, datetime, time, timedelta

import pytest

from argus.db import session_scope
from argus.market_calendar import NY, session_date, sessions_between
from argus.models import Alert
from argus.providers.base import Bar, ProviderError, Quote
from argus.services.alerts import split_basis
from argus.services.portfolio import TxnInput
from tests.conftest import FakeQuotes

DAY = date(2027, 1, 12)  # a Tuesday: the split date, frozen at noon New York time
BEFORE = datetime(2026, 11, 16, 2, tzinfo=UTC)


class Yahoo:
    """Daily history per symbol: `closes` {date: close}, and the splits it reports."""

    def __init__(self):
        self.closes: dict[str, dict[date, float]] = {}
        self.splits: dict[str, dict[date, float]] = {}
        self.calls: list[str] = []
        self.down = False

    def get_history(self, symbol, start, end, interval):
        self.calls.append(symbol)
        if self.down:
            raise ProviderError("Yahoo down")
        return [Bar(datetime.combine(d, time(0), NY).astimezone(UTC), c, c, c, c, 1e6,
                    split=self.splits.get(symbol, {}).get(d, 0.0))
                for d, c in sorted(self.closes.get(symbol, {}).items())
                if datetime.combine(d, time(0), NY) >= start]

    def flat(self, symbol, price, last=date(2027, 1, 11)):
        self.closes[symbol] = {d: price for d in sessions_between(date(2024, 12, 2), last)}

    def split(self, symbol, ratio, price, day=DAY):
        """Yahoo reports the split: the history before it is re-based, and `day`'s bar carries it."""
        self.closes[symbol] = {d: c / ratio for d, c in self.closes[symbol].items() if d < day} | {day: price}
        self.splits[symbol] = {day: ratio}


@pytest.fixture
def world(make_argus, freeze_today):
    freeze_today(DAY)
    hist, quotes = Yahoo(), FakeQuotes("fake", {})
    a = make_argus([quotes], history=hist)
    a.settings.__dict__["quote_max_age_s"] = 0
    return a, hist, quotes


def _alert(a, symbol, kind, level, created=BEFORE):
    row = a.alerts.create(symbol, kind, level)
    with session_scope(a.engine) as s:
        s.get(Alert, row["id"]).created_at = created
    return row["id"]


def _rows(a, **kw):
    return {r["id"]: r for r in a.alerts.list(**kw)}


def _meta(world, price=352.6):
    """META at 705.19 with its history cached, then quoted at `price` after a 2-for-1."""
    a, hist, quotes = world
    hist.flat("META", 705.19)
    a.market.daily_closes_many(["META"], date(2026, 1, 2))
    quotes.prices["META"] = (price, 352.595)
    return a, hist, quotes


def _yahoo_reports(a, hist, symbol, ratio, price):
    hist.split(symbol, ratio, price)
    a.market.recheck_daily(symbol)


def test_level_is_judged_on_todays_share_basis(world):
    a, hist, quotes = _meta(world)
    exit_ = _alert(a, "META", "price_below", 560)
    take = _alert(a, "META", "price_above", 720)
    _yahoo_reports(a, hist, "META", 2.0, 352.6)
    a.market.daily_closes_many(["META"], date(2026, 1, 2))

    assert a.evaluate_alerts() == [] and a.evaluate_alerts() == []
    row = _rows(a)[exit_]
    assert row["threshold"] == 560 and row["label"] == "Price at or below $280.00"  # as set; as judged
    assert row["now"]["level"] == 280 and row["now"]["distance_pct"] == pytest.approx(25.9, abs=0.1)
    assert row["split"]["status"] == "adjusted" and row["split"]["level"] == 280
    assert row["split"]["splits"] == [{"date": "2027-01-12", "ratio": 2.0, "label": "2:1", "source": "yahoo"}]
    assert row["split"]["text"] == "Set at $560.00 before the 2:1 split on 2027-01-12; adjusted to $280.00."

    quotes.prices["META"] = (279.5, 352.595)
    [f] = a.evaluate_alerts()
    assert f["alert_id"] == exit_ and f["detail"]["split"]["level"] == 280
    assert f["message"] == ("META: price 279.50 ≤ 280.00. Set at $560.00 before the 2:1 split on 2027-01-12; "
                            "adjusted to $280.00.")
    assert a.alerts.fired(since=DAY)[0]["detail"]["split"]["threshold"] == 560
    quotes.prices["META"] = (361.0, 352.595)
    assert [x["alert_id"] for x in a.evaluate_alerts()] == [take]  # 720 is 360

    with session_scope(a.engine) as s:  # the stored rule never changes
        assert s.get(Alert, exit_).threshold == 560
    off = a.alerts.set_active(exit_, False)
    assert (off["threshold"], off["split"]["level"]) == (560, 280)
    assert _rows(a, include_inactive=True)[exit_]["label"] == "Price at or below $280.00"
    assert a.alerts.set_active(exit_, True)["split"]["level"] == 280  # still set before the split


def test_split_only_in_the_quote_holds_the_alert_until_yahoo_reports_it(world):
    a, hist, quotes = _meta(world, price=279.0)  # under the adjusted level too
    exit_ = _alert(a, "META", "price_below", 560)
    assert a.evaluate_alerts() == []
    row = _rows(a)[exit_]
    assert row["split"]["status"] == "held" and row["label"] == "Price at or below $560.00"
    assert row["split"]["text"] == row["now"]["reason"] == (
        "Held: META's quote looks like a 2:1 split on 2027-01-12 that Yahoo hasn't reported yet. "
        "Set at $560.00; the level would be $280.00.")
    _yahoo_reports(a, hist, "META", 2.0, 279.0)
    [f] = a.evaluate_alerts()  # a held alert asks for the history itself
    assert f["alert_id"] == exit_ and "adjusted to $280.00" in f["message"]


def test_alert_set_after_the_split_and_percent_alerts_are_as_before(world):
    a, hist, quotes = _meta(world, price=340.0)
    after = _alert(a, "META", "price_below", 345, created=datetime.now(UTC))
    pct = _alert(a, "META", "day_loss_pct", 3)
    fired = {f["alert_id"]: f["message"] for f in a.evaluate_alerts()}
    assert fired == {after: "META: price 340.00 ≤ 345.00", pct: "META: -3.57% on the day"}
    _yahoo_reports(a, hist, "META", 2.0, 340.0)
    rows = _rows(a)
    assert "split" not in rows[after] and "split" not in rows[pct]
    assert a.market.splits(["META"]) and rows[after]["now"]["level"] == 345


def test_symbol_without_a_split_and_a_real_crash_fire(world):
    a, hist, quotes = world
    hist.flat("AAA", 100.0)
    a.market.daily_closes_many(["AAA"], date(2026, 1, 2))
    quotes.prices["AAA"] = (45.0, 100.0)  # the previous close agrees with history: no split
    low = _alert(a, "AAA", "price_below", 80)
    [f] = a.evaluate_alerts()
    assert f == {"alert_id": low, "account_id": f["account_id"], "symbol": "AAA", "kind": "price_below",
                 "message": "AAA: price 45.00 ≤ 80.00", "note": None}
    assert "split" not in _rows(a)[low]


def test_reverse_split(world):
    a, hist, quotes = world
    hist.flat("PENY", 1.0)
    a.market.daily_closes_many(["PENY"], date(2026, 1, 2))
    quotes.prices["PENY"] = (10.2, 10.0)
    up, down = _alert(a, "PENY", "price_above", 1.5), _alert(a, "PENY", "price_below", 0.8)
    assert a.evaluate_alerts() == []
    assert "1:10 split" in _rows(a)[up]["split"]["text"] and _rows(a)[up]["split"]["status"] == "held"
    _yahoo_reports(a, hist, "PENY", 0.1, 10.2)
    assert a.evaluate_alerts() == []
    rows = _rows(a)
    assert (rows[up]["split"]["level"], rows[down]["split"]["level"]) == (15, 8)
    quotes.prices["PENY"] = (7.9, 10.0)
    assert [f["alert_id"] for f in a.evaluate_alerts()] == [down]


def test_split_is_learned_before_firing_on_an_instance_without_history(world):
    """A restored account (a new VM) has the alert but no bars and no splits, and the symbol is held in no
    portfolio and on no watchlist: the history is downloaded before the alert fires, not after."""
    a, hist, quotes = world
    hist.flat("META", 705.19)
    hist.split("META", 2.0, 352.6)
    quotes.prices["META"] = (352.6, 352.595)
    exit_ = _alert(a, "META", "price_below", 560)
    assert a.market.splits(["META"]) == {}
    assert a.evaluate_alerts() == []
    assert _rows(a)[exit_]["split"]["status"] == "adjusted"


def test_warm_up_covers_alert_symbols_not_held(world):
    a, hist, quotes = world
    hist.flat("META", 705.19)
    hist.split("META", 2.0, 352.6)
    quotes.prices["META"] = (352.6, 352.595)
    _alert(a, "META", "price_above", 1000)
    a.warm_caches()
    assert a.market.splits(["META"]) == {"META": [(DAY, 2.0)]}


def test_alert_still_fires_and_says_so_when_history_is_down(world):
    a, hist, quotes = world
    hist.down = True
    quotes.prices["AAA"] = (45.0, 46.0)
    _alert(a, "AAA", "price_below", 80)
    [f] = a.evaluate_alerts()
    assert f["message"].startswith("AAA: price 45.00 ≤ 80.00. Couldn't check for a split") and "Yahoo down" in f["message"]


def test_streamed_first_trade_after_the_split_does_not_fire(world):
    """The stream's first trade of the session takes yesterday's last price (old basis) as previous close."""
    a, hist, quotes = _meta(world)
    exit_ = _alert(a, "META", "price_below", 560)
    live = Quote("META", 352.6, 705.19, 352.6, 352.6, 352.6, datetime.now(UTC), "finnhub-ws")
    assert a.evaluate_alerts({"META": live}) == []  # the provider's previous close shows the split
    assert _rows(a)[exit_]["split"]["status"] == "held"


def test_quote_from_before_a_known_split_is_held():
    s = split_basis("META", 800, BEFORE, [(DAY, 2.0)], None, date(2027, 1, 11))
    assert s["status"] == "held" and s["level"] == 400 and "from before the 2:1 split" in s["text"]
    assert split_basis("META", 800, BEFORE, [(DAY, 2.0)], (DAY, 2.0), DAY)["status"] == "adjusted"


def test_set_before_means_an_earlier_new_york_date():
    known = [(DAY, 2.0)]
    evening = datetime(2027, 1, 12, 2, tzinfo=UTC)  # 21:00 on 01-11 in New York
    assert split_basis("META", 560, evening, known)["level"] == 280
    assert split_basis("META", 280, datetime(2027, 1, 12, 14, 31, tzinfo=UTC), known) is None


def test_two_splits_multiply_and_a_moved_date_counts_once():
    s = split_basis("X", 100, BEFORE, [(date(2026, 12, 1), 4.0), (DAY, 0.5)])
    assert s["factor"] == 2 and s["level"] == 50
    assert s["text"] == ("Set at $100.00 before the 4:1 split on 2026-12-01 and the 1:2 split on 2027-01-12; "
                         "adjusted to $50.00.")
    assert split_basis("X", 100, BEFORE, [(DAY, 2.0), (DAY + timedelta(days=1), 2.0)])["factor"] == 2


def test_suspected_split_seen_before_the_open_is_dated_the_next_session(world):
    a, hist, quotes = world
    hist.flat("META", 705.19)
    a.market.daily_closes_many(["META"], date(2026, 1, 2))
    q = Quote("META", 352.595, 361.0, None, None, None, datetime(2027, 1, 11, 21, tzinfo=UTC), "yahoo")
    assert session_date(q.as_of) == date(2027, 1, 11)
    assert a.market.split_suspects({"META": q}) == {"META": (DAY, 2.0)}


def test_restored_backup_keeps_when_the_alert_was_set(world):
    a, hist, quotes = _meta(world)
    _alert(a, "META", "price_below", 560)
    _yahoo_reports(a, hist, "META", 2.0, 352.6)
    a.alerts.list()
    a.account_snapshots.restore(a.account_snapshots.export(), replace=True, dry_run=False)
    [row] = a.alerts.list()
    assert (row["threshold"], row["split"]["level"]) == (560, 280)


def test_cost_alert_needs_the_split_recorded(world):
    """Out of B-311's scope: a cost alert compares with the ledger, right once the SPLIT is recorded."""
    a, hist, quotes = _meta(world)
    a.portfolios.create_portfolio("p")
    a.portfolios.add_transactions("p", [TxnInput("BUY", "META", BEFORE, 1.5764, 634.35)])
    a.portfolios.add_transactions("p", [TxnInput("SPLIT", "META", datetime.combine(DAY, time(9, 30), NY), 2)])
    _alert(a, "META", "below_cost_pct", 15)
    assert a.evaluate_alerts() == []
