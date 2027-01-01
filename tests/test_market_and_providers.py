import dataclasses
import json
from datetime import UTC, date, datetime, timedelta

import httpx
import pytest

from argus.providers.base import Bar, SymbolInfo
from argus.providers.finnhub import FinnhubProvider
from argus.providers.sec_edgar import build_financials, ttm_figures
from tests.conftest import FakeHistory, FakeQuotes


def test_quote_fallback_and_cache(make_argus):
    primary = FakeQuotes("primary", {"AAA": (10, 9)})
    backup = FakeQuotes("backup", {"AAA": (99, 98), "BBB": (20, 19)})
    a = make_argus([primary, backup])

    quotes, errors = a.market.get_quotes(["AAA", "BBB", "ZZZ"])
    assert quotes["AAA"].source == "primary" and quotes["BBB"].source == "backup"
    assert set(errors) == {"ZZZ"}
    assert backup.calls == [["BBB", "ZZZ"]]

    a.market.get_quotes(["AAA", "BBB"])  # served from cache
    assert len(primary.calls) == 1


def test_provider_outage_falls_back(make_argus):
    a = make_argus([FakeQuotes("down", {}, fail=True), FakeQuotes("up", {"AAA": (1, 1)})])
    quotes, errors = a.market.get_quotes(["AAA"])
    assert quotes["AAA"].source == "up" and errors == {}


def test_daily_history_is_cached(make_argus):
    now = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    bars = [Bar(now - timedelta(days=i), 1, 2, 0.5, 1.5, 100) for i in range(400, -1, -1)]
    hist = FakeHistory(bars)
    a = make_argus(history=hist)
    first = a.market.get_history("AAA", "1y")
    second = a.market.get_history("AAA", "6mo")
    assert hist.calls == 1
    assert 360 <= len(first) <= 367 and len(second) < len(first)


def test_yahoo_history_drops_bars_without_a_close(monkeypatch):
    # Yahoo served SPY's 2026-11-02 bar (the first session after DST ended) with Close NaN.
    import pandas as pd

    from argus.providers import yahoo

    nan = float("nan")
    idx = pd.DatetimeIndex(["2026-10-29", "2026-10-30", "2026-11-02"]).tz_localize("America/New_York")
    df = pd.DataFrame({"Open": [768.79, 761.38, 759.45], "High": [770.76, 761.46, 763.85],
                       "Low": [765.0, 754.0, 757.0], "Close": [769.36, 755.72, nan],
                       "Volume": [40299600, nan, 50778592]}, index=idx)

    class Ticker:
        def __init__(self, sym):
            pass

        def history(self, **kw):
            return df

    monkeypatch.setattr(yahoo, "_yf", lambda: type("yf", (), {"Ticker": Ticker}))
    bars = yahoo.YahooProvider().get_history("SPY", datetime(2026, 10, 28, tzinfo=UTC), None)
    assert [b.c for b in bars] == [769.36, 755.72]
    assert bars[1].v == 0.0


def test_incomplete_bar_is_skipped_and_filled_once_the_close_arrives(make_argus, monkeypatch):
    from argus.market_calendar import market_status
    from argus.services import market

    last_close = datetime.fromisoformat(market_status()["last_close"])
    good = [Bar(last_close - timedelta(days=i), 1, 2, 0.5, 1.5, 100) for i in range(40, 0, -1)]
    hist = FakeHistory(good + [Bar(last_close, 1.4, 1.6, 1.3, float("nan"), 100)])
    a = make_argus(history=hist)

    bars = a.market.get_history("AAA", "1mo")
    assert bars and bars[-1].ts < last_close and all(b.c == 1.5 for b in bars)
    a.market.get_history("AAA", "1mo")
    assert hist.calls == 1  # the missing session isn't re-asked on every read

    # A bad bar never replaces a stored good one; the good bars of the same batch still land.
    a.market._store_bars("AAA", "1d", [Bar(good[-1].ts, 1, 2, 0.5, None, 1), Bar(good[-1].ts + timedelta(hours=1), 1, 2, 0.5, 1.7, 1)])
    stored = {b.ts: b.c for b in a.market.get_history("AAA", "1mo")}
    assert stored[good[-1].ts] == 1.5 and stored[good[-1].ts + timedelta(hours=1)] == 1.7

    # Yahoo fills the close in later: the next attempt after the back-off stores it.
    hist.bars = good + [Bar(last_close, 1.4, 1.6, 1.3, 1.55, 100)]
    a.market._behind["AAA"] -= market.BEHIND_RETRY_S
    bars = a.market.get_history("AAA", "1mo")
    assert hist.calls == 2 and bars[-1].ts == last_close and bars[-1].c == 1.55


def test_finnhub_quote_parsing_and_unknown_symbol():
    def handler(req: httpx.Request):
        sym = req.url.params["symbol"]
        body = ({"c": 341.07, "d": 5.15, "dp": 1.53, "h": 341.67, "l": 334.53, "o": 336.04, "pc": 335.92,
                 "t": 1790366400} if sym == "AAPL" else {"c": 0, "d": None, "dp": None, "h": 0, "l": 0, "o": 0,
                                                         "pc": 0, "t": 0})
        assert req.headers["X-Finnhub-Token"] == "test-key"
        return httpx.Response(200, json=body)

    client = httpx.Client(base_url="https://finnhub.test", transport=httpx.MockTransport(handler))
    fh = FinnhubProvider("test-key", client=client)
    q = fh.get_quotes(["AAPL", "NOPE"])
    assert list(q) == ["AAPL"]
    assert q["AAPL"].prev_close == 335.92 and q["AAPL"].change_pct == pytest.approx(1.5331, abs=1e-3)
    assert q["AAPL"].as_of == datetime(2026, 9, 25, 20, tzinfo=UTC)


def test_finnhub_metrics_mapping():
    metric = {"peTTM": 28.3, "pb": 45.1, "marketCapitalization": 5430000, "netProfitMarginTTM": 55.8}
    client = httpx.Client(base_url="https://finnhub.test",
                          transport=httpx.MockTransport(lambda r: httpx.Response(200, json={"metric": metric})))
    m = FinnhubProvider("k", client=client).get_metrics("NVDA")
    assert m["pe_ttm"] == 28.3 and m["market_cap"] == 5.43e12 and m["net_margin_pct"] == 55.8
    assert m["ps_ttm"] is None


@pytest.mark.parametrize("growth, peg_ttm", [(0.87, 112.93), (-21.7, None), (0.0, None), (None, None)])
def test_finnhub_peg_is_trailing_and_kept_apart_from_the_expected_peg(growth, peg_ttm):
    # NOW, Oct 2026: GAAP EPS growth of 0.87% makes the trailing PEG 112.93.
    metric = {"peTTM": 86.67, "pegTTM": 112.93, "epsGrowthTTMYoy": growth}
    client = httpx.Client(base_url="https://finnhub.test",
                          transport=httpx.MockTransport(lambda r: httpx.Response(200, json={"metric": metric})))
    m = FinnhubProvider("k", client=client).get_metrics("NOW")
    assert "peg" not in m  # "peg" is the expected-growth PEG, from Yahoo only
    assert m["peg_ttm"] == peg_ttm


def test_fundamentals_beta_names_its_source_and_window(make_argus):
    # The provider's beta (5y monthly vs the S&P 500) is labeled apart from the Risk card's 1y daily one (B-021).
    class Finnhub:
        name = "finnhub"

        def __init__(self, beta):
            self.beta = beta

        def get_metrics(self, symbol):
            return {"beta": self.beta, "pe_ttm": 20.0}

    class Yahoo:
        name = "yahoo"

        def get_metrics(self, symbol):
            return {"beta": 1.38}

    a = make_argus(fundamentals=[Finnhub(1.46), Yahoo()])
    out = a.fundamentals("ADBE")
    assert (out["metrics"]["beta"], out["beta_basis"]) == (1.46, "Finnhub, 5y monthly vs S&P 500")
    assert a.symbol_fundamentals(["ADBE"])["beta_basis"] == {"ADBE": "Finnhub, 5y monthly vs S&P 500"}
    b = make_argus(fundamentals=[Finnhub(None), Yahoo()])
    assert b.market.get_fundamentals("LNG", ["beta"])["beta_basis"] == "Yahoo, 5y monthly vs S&P 500"
    assert "beta_basis" not in b.market.get_fundamentals("LNG", ["pe_ttm"])
    c = make_argus(fundamentals=[Finnhub(None)])
    assert c.market.get_fundamentals("NOB", ["beta", "pe_ttm"])["beta_basis"] is None


def test_peg_column_never_falls_back_to_the_trailing_one(make_argus):
    class Finnhub:
        name = "finnhub"

        def get_metrics(self, symbol):
            return {"pe_ttm": 86.67, "peg_ttm": 112.93}

    class Yahoo:
        name = "yahoo"

        def __init__(self, peg):
            self.peg = peg

        def get_metrics(self, symbol):
            return {"pe_forward": 28.6, "peg": self.peg}

    a = make_argus(fundamentals=[Finnhub(), Yahoo(1.01)])
    m = a.market.get_fundamentals("NOW", ["peg", "peg_ttm"])
    assert (m["metrics"], m["sources"]) == ({"peg": 1.01, "peg_ttm": 112.93}, {"peg": "yahoo", "peg_ttm": "finnhub"})
    b = make_argus(fundamentals=[Finnhub(), Yahoo(None)])  # same database: use a fresh symbol
    assert b.market.get_fundamentals("XYZ", ["peg"])["metrics"]["peg"] is None


def _fact(start, end, val, form="10-Q", filed="2026-01-01"):
    return {"start": start, "end": end, "val": val, "form": form, "filed": filed}


def test_sec_quarters_derive_q4_and_ytd_cash_flow():
    facts = {"entityName": "TestCo", "facts": {"us-gaap": {
        "Revenues": {"units": {"USD": [
            _fact("2025-01-01", "2025-03-31", 100), _fact("2025-04-01", "2025-06-30", 110),
            _fact("2025-07-01", "2025-09-30", 120),
            # Q4 is only filed as part of the full year:
            _fact("2025-01-01", "2025-12-31", 460, form="10-K", filed="2026-02-01"),
            # 6- and 9-month YTD duplicates of the same quarters must not double count:
            _fact("2025-01-01", "2025-06-30", 210), _fact("2025-01-01", "2025-09-30", 330),
        ]}},
        "NetCashProvidedByUsedInOperatingActivities": {"units": {"USD": [
            _fact("2025-01-01", "2025-03-31", 30), _fact("2025-01-01", "2025-06-30", 70),
            _fact("2025-01-01", "2025-09-30", 100),
            _fact("2025-01-01", "2025-12-31", 150, form="10-K"),
        ]}},
        "EarningsPerShareDiluted": {"units": {"USD/shares": [
            _fact("2025-01-01", "2025-03-31", 1.0), _fact("2025-01-01", "2025-12-31", 4.2, form="10-K"),
        ]}},
    }}}
    q = {p["period_end"]: p for p in build_financials(facts, "quarterly")["periods"]}
    assert [q[e]["revenue"] for e in ("2025-03-31", "2025-06-30", "2025-09-30", "2025-12-31")] == [100, 110, 120, 130]
    assert [q[e]["operating_cash_flow"] for e in ("2025-03-31", "2025-06-30", "2025-09-30", "2025-12-31")] == [30, 40, 30, 50]
    assert "eps_diluted" not in q["2025-12-31"]  # Q2 and Q3 EPS missing: nothing to derive Q4 from
    annual = build_financials(facts, "annual")["periods"][0]
    assert (annual["revenue"], annual["eps_diluted"]) == (460, 4.2)


def test_sec_derives_fiscal_q4_eps():
    """10-Ks report EPS for the full year only; quarterly statements fill fiscal Q4 from it."""
    ni = lambda *rows: [_fact(s, e, v, form="10-K" if e == "2025-09-30" else "10-Q") for s, e, v in rows]  # noqa: E731
    eps = [  # fiscal year Oct-Sep, with a reported quarter outside it that must be left alone
        _fact("2024-10-01", "2024-12-31", 1.0), _fact("2025-01-01", "2025-03-31", 1.1),
        _fact("2025-04-01", "2025-06-30", 1.2), _fact("2024-10-01", "2025-09-30", 4.6, form="10-K"),
        _fact("2025-10-01", "2025-12-31", 1.4),
    ]
    facts = {"facts": {"us-gaap": {
        "NetIncomeLoss": {"units": {"USD": ni(("2024-10-01", "2024-12-31", 100), ("2025-01-01", "2025-03-31", 110),
                                               ("2025-04-01", "2025-06-30", 120), ("2024-10-01", "2025-06-30", 330),
                                               ("2024-10-01", "2025-09-30", 460),
                                               ("2025-10-01", "2025-12-31", 140))}},
        "EarningsPerShareDiluted": {"units": {"USD/shares": eps}},
    }}}
    q = {p["period_end"]: p for p in build_financials(facts, "quarterly")["periods"]}
    assert (q["2025-09-30"]["eps_diluted"], q["2025-09-30"]["eps_diluted_derived"]) == (1.3, "annual_less_quarters")
    assert [q[e]["eps_diluted"] for e in ("2024-12-31", "2025-03-31", "2025-06-30", "2025-12-31")] == [1.0, 1.1, 1.2, 1.4]
    assert not any("eps_diluted_derived" in q[e] for e in ("2024-12-31", "2025-03-31", "2025-06-30", "2025-12-31"))
    assert build_financials(facts, "annual")["periods"][0]["eps_diluted"] == 4.6

    # The 9-month year-to-date figure shares the 10-K's basis, so it wins over the quarters (here a
    # pre-IPO Q1 on another share basis that would wreck the subtraction):
    eps[0] = _fact("2024-10-01", "2024-12-31", 9000.0)
    ytd = _fact("2024-10-01", "2025-06-30", 3.25)
    facts["facts"]["us-gaap"]["EarningsPerShareDiluted"]["units"]["USD/shares"] = [*eps, ytd]
    p = {p["period_end"]: p for p in build_financials(facts)["periods"]}["2025-09-30"]
    assert (p["eps_diluted"], p["eps_diluted_derived"]) == (1.35, "annual_less_ytd")

    # A tagged 3-month diluted share count beats both: Q4 net income (460 - 330) / 104 shares.
    facts["facts"]["us-gaap"]["WeightedAverageNumberOfDilutedSharesOutstanding"] = {"units": {"shares": [
        _fact("2025-07-01", "2025-09-30", 104, form="10-K"), _fact("2024-10-01", "2025-09-30", 100, form="10-K")]}}
    p = {p["period_end"]: p for p in build_financials(facts)["periods"]}["2025-09-30"]
    assert (p["eps_diluted"], p["eps_diluted_derived"]) == (1.25, "net_income_per_share")

    # Without Q4 net income there's no quarter row to fill, and nothing is invented:
    del facts["facts"]["us-gaap"]["NetIncomeLoss"]
    assert "2025-09-30" not in {p["period_end"] for p in build_financials(facts)["periods"]}


def _split_facts(q2_comparative=True, slip=False):
    """B-199: a 1-for-10 reverse split between Q2 and Q3 2026. The Q3 2026 10-Q restates its comparatives
    on the new share count; the 10-K and the earlier 10-Qs stay on the old one."""
    eps, shares, ni = [], [], []

    def filing(accn, filed, form="10-Q", *periods):
        for start, end, e, s in periods:
            eps.append(_fact(start, end, e, form, filed) | {"accn": accn})
            shares.append(_fact(start, end, s, form, filed) | {"accn": accn})
            ni.append(_fact(start, end, e * s, form, filed) | {"accn": accn})
    m = 1_000_000
    filing("q1-25", "2025-05-01", "10-Q", ("2025-01-01", "2025-03-31", -1.0, 100 * m))
    filing("q2-25", "2025-08-01", "10-Q", ("2025-04-01", "2025-06-30", -1.0, 100 * m),
           ("2025-01-01", "2025-06-30", -2.0, 100 * m))
    filing("q3-25", "2025-11-01", "10-Q", ("2025-07-01", "2025-09-30", -1.0, 100 * m),
           ("2025-01-01", "2025-09-30", -3.0, 100 * m))
    # A sixfold share issue in Q4: the plain difference of the year's and 9 months' EPS would be wrong.
    filing("fy-25", "2026-02-15", "10-K", ("2025-01-01", "2025-12-31", -1.68, 250 * m))
    filing("q1-26", "2026-05-01", "10-Q", ("2026-01-01", "2026-03-31", -0.2, 600 * m),
           ("2025-01-01", "2025-03-31", -1.0, 100_000 if slip else 100 * m))  # shares in thousands: a slip
    filing("q2-26", "2026-08-01", "10-Q", ("2026-04-01", "2026-06-30", -0.2, 600 * m),
           *([("2025-04-01", "2025-06-30", -1.0, 100 * m)] if q2_comparative else []))
    filing("q3-26", "2026-11-01", "10-Q", ("2026-07-01", "2026-09-30", -2.0, 60 * m),
           ("2025-07-01", "2025-09-30", -10.0, 10 * m), ("2025-01-01", "2025-09-30", -30.0, 10 * m))
    return {"facts": {"us-gaap": {"EarningsPerShareDiluted": {"units": {"USD/shares": eps}},
                                  "WeightedAverageNumberOfDilutedSharesOutstanding": {"units": {"shares": shares}},
                                  "NetIncomeLoss": {"units": {"USD": ni}}}}}


def test_sec_eps_put_on_one_share_basis_across_a_reverse_split():
    from argus.providers.sec_edgar import ttm_figures
    fin = build_financials(_split_facts())
    q = {p["period_end"]: p for p in fin["periods"]}
    # Before: Q4 2025 = -1.68 (old basis) - (-30.00) (new) = +28.32, and EPS TTM +25.92 for a loss-maker.
    # Now every figure is on the Q3 2026 basis (x10 for the older filings), and Q4 is weighted by shares:
    # (-16.8 x 25M - -30 x 10M) / Q4's 69M or so shares.
    assert q["2025-12-31"]["eps_diluted"] == pytest.approx(-1.73, abs=0.01)
    assert q["2025-12-31"]["eps_diluted_derived"] == "annual_less_ytd"
    assert [q[e]["eps_diluted"] for e in ("2026-09-30", "2026-06-30", "2026-03-31", "2025-09-30", "2025-03-31")] \
        == [-2.0, -2.0, -2.0, -10.0, -10.0]
    assert fin["eps_split_adjusted"] == [{"filed": "2026-11-01", "shares_ratio": 0.1, "eps_factor": 10.0}]
    assert ttm_figures(fin)["eps_ttm"] == pytest.approx(-7.73, abs=0.01)
    assert build_financials(_split_facts(), "annual")["periods"][0]["eps_diluted"] == -16.8

    # A share count restated 1000-fold with its EPS unchanged is a unit slip, not a split:
    slipped = build_financials(_split_facts(slip=True))
    assert [p.get("eps_diluted") for p in slipped["periods"]] == [p.get("eps_diluted") for p in fin["periods"]]

    # A filing that repeats no earlier period, with the split somewhere around it, can't be placed:
    # its EPS goes, and with it EPS TTM, rather than being summed on the wrong basis.
    lost = build_financials(_split_facts(q2_comparative=False))
    assert "eps_diluted" not in {p["period_end"]: p for p in lost["periods"]}["2026-06-30"]
    assert "eps_ttm" not in ttm_figures(lost)


def _cash_flow_facts(ocf_ytd, capex_ytd):
    """Calendar-2025 10-Q YTD cash flow plus the 10-K year; Q4 is derived by differencing."""
    ends = ("2025-03-31", "2025-06-30", "2025-09-30", "2025-12-31")
    rows = lambda vals: [_fact("2025-01-01", e, v, form="10-K" if e.endswith("12-31") else "10-Q")  # noqa: E731
                         for e, v in zip(ends, vals)]
    return {"facts": {"us-gaap": {
        "NetCashProvidedByUsedInOperatingActivities": {"units": {"USD": rows(ocf_ytd)}},
        "PaymentsToAcquirePropertyPlantAndEquipment": {"units": {"USD": rows(capex_ytd)}},
    }}}


def test_sec_share_basis_ignores_a_split_the_next_filing_undoes():
    """B-202: CRC's 10-K tags a share count in millions and restates an EPS, which reads as a 1e-6 split
    confirmed by the EPS move; the next 10-Q is back on units. A basis that flips back is an artifact."""
    from argus.providers.sec_edgar import share_basis
    eps, shares = [], []
    for accn, filed, form, periods in (
            ("q1-25", "2025-05-01", "10-Q", [("2025-01-01", "2025-03-31", -1.0, 100e6)]),
            ("fy-25", "2026-02-15", "10-K", [("2025-01-01", "2025-12-31", -4.0, 100.0),
                                            ("2025-01-01", "2025-03-31", -1.5, 100.0)]),
            ("q1-26", "2026-05-01", "10-Q", [("2026-01-01", "2026-03-31", -1.0, 100e6),
                                            ("2025-01-01", "2025-03-31", -1.0, 100e6)])):
        for start, end, e, n in periods:
            eps.append(_fact(start, end, e, form, filed) | {"accn": accn})
            shares.append(_fact(start, end, n, form, filed) | {"accn": accn})
    basis = share_basis({"facts": {"us-gaap": {"EarningsPerShareDiluted": {"units": {"USD/shares": eps}},
                                               "WeightedAverageNumberOfDilutedSharesOutstanding": {"units": {"shares": shares}}}}})
    assert basis["eps"] == {"q1-25": 1.0, "fy-25": 1.0, "q1-26": 1.0} and basis["splits"] == []


def test_sec_ttm_free_cash_flow_sums_four_quarters():
    from argus.providers.sec_edgar import ttm_free_cash_flow

    # Quarterly OCF 30/40/30/50, capex 10/10/5/15: FCF 20+30+25+35.
    facts = _cash_flow_facts((30, 70, 100, 150), (10, 20, 25, 40))
    assert ttm_free_cash_flow(build_financials(facts, "quarterly", 4)) == (110, "2025-12-31")
    # Three quarters aren't a year:
    assert ttm_free_cash_flow(build_financials(_cash_flow_facts((30, 70, 100), (10, 20, 25)))) is None
    # A gap between quarters isn't a trailing year either:
    gap = {"units": {"operating_cash_flow": "USD", "capex": "USD"}, "periods": [
        {"period_end": e, "free_cash_flow": 1.0} for e in ("2025-12-31", "2025-09-30", "2025-06-30", "2024-12-31")]}
    assert ttm_free_cash_flow(gap) is None
    # Nor are foreign-currency filings next to US-dollar prices:
    eur = facts | {"facts": {"us-gaap": {k: {"units": {"EUR": v["units"]["USD"]}}
                                         for k, v in facts["facts"]["us-gaap"].items()}}}
    assert ttm_free_cash_flow(build_financials(eur)) is None


def test_sec_capex_from_productive_assets_tag():
    """B-255: NVDA tags capex as PaymentsToAcquireProductiveAssets (its PP&E tag stops in 2020), so
    its FCF was always empty; the tag with the newer data is used."""
    from argus.providers.sec_edgar import ttm_free_cash_flow

    facts = _cash_flow_facts((30, 70, 100, 150), (10, 20, 25, 40))
    gaap = facts["facts"]["us-gaap"]
    gaap["PaymentsToAcquireProductiveAssets"] = gaap.pop("PaymentsToAcquirePropertyPlantAndEquipment")
    gaap["PaymentsToAcquirePropertyPlantAndEquipment"] = {"units": {"USD": [_fact("2020-01-01", "2020-03-31", 99)]}}
    assert ttm_free_cash_flow(build_financials(facts, "quarterly", 4)) == (110, "2025-12-31")


def test_sec_financials_flag_a_stale_latest_quarter():
    """SEC's companyfacts can lag a 10-Q by months (KO's Q2 2026, filed in July, was still missing in
    October): the statements say which period they end at and flag it once a newer one is overdue."""
    from datetime import date

    facts = _cash_flow_facts((30, 70, 100, 150), (10, 20, 25, 40))
    fin = build_financials(facts, "quarterly", today=date(2026, 4, 30))  # 120 days after 2025-12-31
    assert (fin["latest_period"], fin["latest_period_age_days"], fin["stale"]) == ("2025-12-31", 120, False)
    fin = build_financials(facts, "quarterly", today=date(2026, 5, 1))
    assert (fin["latest_period"], fin["latest_period_age_days"], fin["stale"]) == ("2025-12-31", 121, True)
    # A year is overdue later: the next 10-K comes ~60-90 days after the next year end.
    assert build_financials(facts, "annual", today=date(2026, 5, 16))["stale"] is False
    assert build_financials(facts, "annual", today=date(2027, 4, 15))["stale"] is True
    assert build_financials({"facts": {}})["latest_period"] is None
    assert build_financials({"facts": {}})["stale"] is False


def _submissions(filings, category="Large accelerated filer", fye="0131"):
    """EDGAR submissions JSON: filings as (form, filed, period)."""
    return {"category": category, "fiscalYearEnd": fye,
            "filings": {"recent": {"form": [f for f, _, _ in filings], "filingDate": [d for _, d, _ in filings],
                                   "reportDate": [p for _, _, p in filings]}}}


# NVDA's 52/53-week calendar: quarters end on the last Sunday of Apr/Jul/Oct, the year in late January.
NVDA_FILINGS = [("10-Q", "2026-08-26", "2026-07-26"), ("8-K", "2026-08-26", "2026-08-26"),
                ("10-Q", "2026-05-20", "2026-04-26"), ("10-K", "2026-02-25", "2026-01-25"),
                ("10-Q", "2025-11-19", "2025-10-26")]


def test_sec_filing_status_on_time_overdue_and_nt():
    from argus.providers.sec_edgar import filing_status

    # The quarter after 2026-07-26 ends 13 weeks later; a large accelerated filer's 10-Q is due 40 days on.
    st = filing_status(_submissions(NVDA_FILINGS), date(2026, 12, 3))
    assert (st["last_form"], st["last_period_end"], st["next_form"], st["next_period_end"], st["next_due"]) == \
        ("10-Q", "2026-07-26", "10-Q", "2026-10-25", "2026-12-04")
    assert (st["overdue"], st["overdue_since"], st["nt_filed"]) == (False, None, None)
    st = filing_status(_submissions(NVDA_FILINGS), date(2026, 12, 5))
    assert (st["overdue"], st["overdue_since"]) == (True, "2026-12-05")

    # An NT 10-Q extends the deadline by five days (12-09); overdue only after that.
    nt = [("NT 10-Q", "2026-12-07", "2026-10-25")] + NVDA_FILINGS
    st = filing_status(_submissions(nt), date(2026, 12, 8))
    assert (st["nt_filed"], st["extended_due"], st["overdue"]) == ("2026-12-07", "2026-12-09", False)
    assert filing_status(_submissions(nt), date(2026, 12, 10))["overdue_since"] == "2026-12-10"

    # Filed: the next one is the 10-K after three 10-Qs, due 60 days after the year.
    filed = [("10-Q", "2026-12-02", "2026-10-25")] + NVDA_FILINGS
    st = filing_status(_submissions(filed), date(2026, 12, 3))
    assert (st["next_form"], st["next_period_end"], st["next_due"], st["overdue"]) == \
        ("10-K", "2027-01-24", "2027-03-25", False)

    # Calendar quarters, a smaller (non-accelerated) filer: 45 days for a 10-Q (a Saturday: Monday).
    small = [("10-K", "2026-03-20", "2025-12-31"), ("10-Q", "2026-08-12", "2026-06-30")]
    st = filing_status(_submissions(small, "Non-accelerated filer<br>Smaller reporting company", "1231"), date(2026, 11, 16))
    assert (st["next_form"], st["next_period_end"], st["next_due"], st["overdue"]) == \
        ("10-Q", "2026-09-30", "2026-11-16", False)
    st = filing_status(_submissions(small[:1] + [("10-Q", "2026-11-10", "2026-09-30"), ("10-Q", "2026-08-12", "2026-06-30"),
                                                  ("10-Q", "2026-05-12", "2026-03-31")], "Accelerated filer"), date(2027, 3, 1))
    assert (st["next_form"], st["next_due"]) == ("10-K", "2027-03-16")  # 75 days after 2026-12-31
    # Unknown filer status takes the large accelerated deadlines; foreign filers have no 10-Q/10-K.
    assert filing_status(_submissions(small, category=""), date(2026, 11, 1))["next_due"] == "2026-11-09"
    assert filing_status(_submissions([("20-F", "2026-04-01", "2025-12-31")])) is None


def test_financials_are_stale_once_the_next_report_is_overdue():
    from argus.providers.sec_edgar import filing_status, with_filing_status

    facts = _cash_flow_facts((30, 70, 100, 150), (10, 20, 25, 40))  # latest quarter 2025-12-31
    subs = _submissions([("10-Q", "2026-05-01", "2025-12-31"), ("10-K", "2025-11-01", "2025-09-30")], fye="0930")
    on_time = with_filing_status(build_financials(facts, today=date(2026, 2, 20)), filing_status(subs, date(2026, 2, 20)))
    assert on_time["stale"] is False and on_time["filing_status"]["next_due"] == "2026-05-11"
    late = with_filing_status(build_financials(facts, today=date(2026, 3, 1)), filing_status(subs, date(2026, 5, 12)))
    assert late["stale"] is True and late["filing_status"]["overdue_since"] == "2026-05-12"
    # Annual statements wait for the 10-K, not a 10-Q:
    annual = with_filing_status(build_financials(facts, "annual", today=date(2026, 5, 12)), filing_status(subs, date(2026, 5, 12)))
    assert annual["stale"] is False
    assert with_filing_status(on_time, None)["filing_status"] is None


def test_market_financials_carry_filing_status(settings):
    from argus.db import make_engine
    from argus.services.market import MarketService

    st = dataclasses.replace(settings, sec_user_agent="argus test@example.com")
    facts = _cash_flow_facts((30, 70, 100, 150), (10, 20, 25, 40))
    sec = _FakeSec(facts)
    m = MarketService(make_engine(st.db_path), st, [], None, [], sec=sec)
    out = m.get_financials("ACME")
    assert out["filing_status"]["next_form"] == "10-Q" and out["stale"] is True
    assert [f["form"] for f in out["recent_filings"]["filings"]] == ["10-Q"]
    # SEC's submissions failing leaves the statements without a filing status or filings:
    sec.status_error = "sec https://data.sec.gov/...: HTTP 503"
    out = m.get_financials("ACME")
    assert out["filing_status"] is None and out["recent_filings"] is None


def test_recent_filings_list_8k_items_newest_first_and_only_forms_that_matter():
    from argus.providers.sec_edgar import recent_filings

    # NVDA's submissions as of 2026-12-03, in EDGAR's order (newest first), with some out of order.
    rows = [("3", "2026-12-02", "2026-11-22", "", "0001197649-26-000015"),
            ("4", "2026-11-23", "2026-11-19", "", "0001696841-26-000016"),
            ("8-K", "2026-11-12", "2026-11-11", "5.02,9.01", "0001045810-26-000082"),
            ("8-K", "2026-11-23", "2026-11-22", "5.02,9.01", "0001045810-26-000090"),
            ("144", "2026-11-19", "", "", "0001921094-26-001223"),
            ("8-K", "2026-11-17", "2026-11-17", "2.02,9.01", "0001045810-26-000088"),
            ("13F-HR", "2026-11-16", "2026-09-30", "", "0001045810-26-000084"),
            ("4/A", "2026-10-13", "2026-09-09", "", "0002152188-26-000007"),
            ("8-K/A", "2026-09-03", "2026-09-02", "8.01,7.99", "0001045810-26-000078"),
            ("10-Q", "2026-08-26", "2026-07-26", "", "0001045810-26-000070"),
            ("4", "2026-08-01", "2026-07-30", "", "0001197647-26-000001"),
            ("SCHEDULE 13G/A", "2026-07-01", "", "", "0000102909-26-000001")]
    subs = {"filings": {"recent": {"form": [r[0] for r in rows], "filingDate": [r[1] for r in rows],
                                   "reportDate": [r[2] for r in rows], "items": [r[3] for r in rows],
                                   "accessionNumber": [r[4] for r in rows]}}}
    out = recent_filings(subs, 1045810, date(2026, 12, 3))
    got = out["filings"]
    assert [(f["form"], f["filed"]) for f in got] == [
        ("3", "2026-12-02"), ("8-K", "2026-11-23"), ("8-K", "2026-11-17"), ("8-K", "2026-11-12"),
        ("8-K/A", "2026-09-03"), ("10-Q", "2026-08-26"), ("SCHEDULE 13G/A", "2026-07-01")]
    assert got[0]["description"] == "New insider (initial ownership)"
    assert got[1]["items"] == [{"item": "5.02", "label": "Officer/director change"},
                               {"item": "9.01", "label": "Financial statements and exhibits"}]
    assert got[2]["items"][0] == {"item": "2.02", "label": "Results of operations"}
    assert got[4]["items"] == [{"item": "8.01", "label": "Other events"}, {"item": "7.99", "label": "Item 7.99"}]
    assert got[4]["description"] == "Current report (amended)" and got[5]["items"] == []
    assert got[1]["report_date"] == "2026-11-22" and got[6]["report_date"] is None
    assert got[1]["url"] == "https://www.sec.gov/Archives/edgar/data/1045810/000104581026000090/0001045810-26-000090-index.htm"
    # Form 4s (and 4/As) are counted over the last 90 days, not listed: 144s and 13Fs are left out.
    assert (out["form4_count"], out["last_form4"]) == (2, "2026-11-23")
    assert len(recent_filings(subs, 1045810, date(2026, 12, 3), limit=3)["filings"]) == 3
    assert recent_filings({}, 1) == {"filings": [], "form4_count": 0, "form4_window_days": 90, "last_form4": None}


class _FakeSec:
    def __init__(self, facts=None, error=None):
        self.facts, self.error = facts, error

    def get_financials(self, symbol, period="quarterly", limit=8):
        from argus.providers.base import ProviderError

        if self.error:
            raise ProviderError(self.error)
        return build_financials(self.facts, period, limit)

    status_error = None

    def filings(self, symbol, today=None):
        from argus.providers.base import ProviderError
        from argus.providers.sec_edgar import filing_status, recent_filings

        if self.status_error:
            raise ProviderError(self.status_error)
        subs = _submissions([("10-Q", "2026-05-01", "2025-12-31")], fye="0930")
        return {"status": filing_status(subs, today), "recent": recent_filings(subs, 1, today)}


def test_fcf_ttm_comes_from_sec_quarters_else_provider(settings):
    from argus.db import make_engine
    from argus.services.market import MarketService

    st = dataclasses.replace(settings, sec_user_agent="argus test@example.com")
    engine = make_engine(st.db_path)
    yahoo = _Fund("yahoo", {"fcf_ttm": 16.5, "revenue_ttm": 440.0})
    sec = _FakeSec(_cash_flow_facts((30, 70, 100, 150), (10, 20, 25, 40)))
    m = MarketService(engine, st, [], None, [yahoo], sec=sec)
    out = m.get_fundamentals("MSFT", ["fcf_ttm", "revenue_ttm"])
    assert out["metrics"] == {"fcf_ttm": 110, "revenue_ttm": 440.0}
    assert out["sources"] == {"fcf_ttm": "sec", "revenue_ttm": "yahoo"}
    # The SEC figure says which quarters it covers, and the 2025 quarters are long overdue for a newer one:
    sec_cov = out["sec"]
    assert sec_cov["fcf_ttm_quarters"] == ["2025-12-31", "2025-09-30", "2025-06-30", "2025-03-31"]
    assert (sec_cov["fcf_ttm_through"], sec_cov["latest_period"]) == ("2025-12-31", "2025-12-31")
    assert sec_cov["stale"] is True
    assert sec_cov["latest_period_age_days"] > 135

    # An SEC hiccup keeps yesterday's SEC figure rather than switching to the provider's:
    sec.error = "sec https://data.sec.gov/...: HTTP 503"
    out = m.get_fundamentals("MSFT", ["fcf_ttm"], refresh=True)
    assert (out["metrics"]["fcf_ttm"], out["sources"]["fcf_ttm"]) == (110, "sec")
    assert out["sec"]["fcf_ttm_through"] == "2025-12-31"  # with its coverage

    # Not in EDGAR (an ETF), or too few quarters: the provider's figure, labeled as such.
    sec.error = "sec: SPY not found in EDGAR (ETFs and funds have no financials)."
    out = m.get_fundamentals("SPY", ["fcf_ttm"])
    assert (out["metrics"]["fcf_ttm"], out["sources"]["fcf_ttm"]) == (16.5, "yahoo")
    sec.error, sec.facts = None, _cash_flow_facts((30, 70), (10, 20))
    out = m.get_fundamentals("NEWCO", ["fcf_ttm"])
    assert (out["metrics"]["fcf_ttm"], out["sources"]["fcf_ttm"]) == (16.5, "yahoo")
    assert (out["sec"]["latest_period"], out["sec"]["fcf_ttm_quarters"]) == ("2025-06-30", None)
    # Without SEC_USER_AGENT there's no SEC path at all:
    plain = MarketService(engine, settings, [], None, [yahoo], sec=_FakeSec(error="must not be called"))
    assert plain.get_fundamentals("KO", ["fcf_ttm"])["sources"]["fcf_ttm"] == "yahoo"


def _quarterly_facts():
    """Five back-to-back quarters (Rambus-like, in $M), each tagged as its own 3-month period."""
    q = [("2025-07-01", "2025-09-30", 178.513, 0.44, 82.483), ("2025-10-01", "2025-12-31", 190.244, 0.58, 93.3),
         ("2026-01-01", "2026-03-31", 180.189, 0.55, 71.574), ("2026-04-01", "2026-06-30", 207.385, 0.61, 52.178),
         ("2026-07-01", "2026-09-30", 218.289, 0.69, 95.879)]
    col = lambda i: [_fact(x[0], x[1], x[2 + i]) for x in q]  # noqa: E731
    return {"facts": {"us-gaap": {
        "Revenues": {"units": {"USD": col(0)}},
        "EarningsPerShareDiluted": {"units": {"USD/shares": col(1)}},
        "NetCashProvidedByUsedInOperatingActivities": {"units": {"USD": [
            _fact(a, b, fcf + 10) for a, b, _, _, fcf in q]}},
        "PaymentsToAcquirePropertyPlantAndEquipment": {"units": {"USD": [_fact(a, b, 10) for a, b, *_ in q]}},
    }}}


def test_sec_ttm_figures_share_one_window():
    from argus.providers.sec_edgar import ttm_figures

    fin = build_financials(_quarterly_facts(), "quarterly", 8)
    t = ttm_figures(fin)
    rev = 218.289 + 207.385 + 180.189 + 190.244
    assert t["revenue_ttm"] == pytest.approx(rev)
    assert t["eps_ttm"] == pytest.approx(2.43)
    assert t["revenue_growth_q_yoy_pct"] == pytest.approx((218.289 / 178.513 - 1) * 100)  # +22.3%
    assert t["fcf_margin_pct"] == pytest.approx(312.931 / rev * 100)  # 39.3%: same quarters on both sides
    # Four quarters but no year-ago one: TTM figures, no quarterly growth.
    assert "revenue_growth_q_yoy_pct" not in ttm_figures(build_financials(_quarterly_facts(), "quarterly", 4))
    # Foreign-currency revenue doesn't sit beside dollar prices:
    eur = {"units": {**fin["units"], "revenue": "EUR"}, "periods": fin["periods"]}
    assert set(ttm_figures(eur)) == {"eps_ttm", "eps_growth_q_yoy_pct"}


def test_valuation_card_takes_sec_quarters_when_providers_lag(settings):
    """After a 10-Q, Yahoo's revenue and Finnhub's quarterly growth can run a quarter behind SEC's
    statements on the same page (RMBS: $756M and +20.4% through Q2 vs $796M and +22.3% through Q3).
    SEC's quarters then supply revenue, EPS, growth and FCF margin from one window."""
    from argus.app import Argus
    from argus.services.market import MarketService

    st = dataclasses.replace(settings, sec_user_agent="argus test@example.com")
    yahoo = _Fund("yahoo", {"revenue_ttm": 756.331, "eps_ttm": 2.42, "fcf_ttm": 202.3, "_period_end": "2026-06-30"})
    finnhub = _Fund("finnhub", {"revenue_growth_q_yoy_pct": 20.43, "pe_ttm": 39.6})
    sec = _FakeSec(_quarterly_facts())
    a = Argus(st, market_factory=lambda engine, s: MarketService(engine, s, [], None, [finnhub, yahoo], sec=sec))
    fields = ["revenue_ttm", "eps_ttm", "revenue_growth_q_yoy_pct", "fcf_ttm", "fcf_margin_pct", "pe_ttm"]
    out = a.fundamentals("RMBS", fields)
    m, src = out["metrics"], out["sources"]
    assert m["revenue_ttm"] == pytest.approx(796.107)
    assert m["eps_ttm"] == pytest.approx(2.43)
    assert m["revenue_growth_q_yoy_pct"] == pytest.approx(22.28, abs=0.01)
    assert m["fcf_margin_pct"] == pytest.approx(39.31, abs=0.01)
    assert {k: src[k] for k in fields} == {"revenue_ttm": "sec", "eps_ttm": "sec", "revenue_growth_q_yoy_pct": "sec",
                                           "fcf_ttm": "sec", "fcf_margin_pct": "sec", "pe_ttm": "sec"}
    assert out["sec"]["ttm_quarters"] == ["2026-09-30", "2026-06-30", "2026-03-31", "2025-12-31"]
    # The portfolio views show the same figure:
    assert a.symbol_fundamentals(["RMBS"])["metrics"]["RMBS"]["fcf_margin_pct"] == pytest.approx(m["fcf_margin_pct"])

    # Same quarter on both sides (BLLN: Finnhub's -12.8% vs SEC's +64.4%): SEC's still wins.
    yahoo.data = yahoo.data | {"_period_end": "2026-09-30"}
    out = a.fundamentals("RMBS", fields, refresh=True)
    assert out["sources"]["revenue_growth_q_yoy_pct"] == "sec"

    # A provider a quarter ahead (earnings out, SEC's XBRL not caught up, as KO's): the providers' figures,
    # while FCF margin stays SEC's FCF over SEC's revenue for the same quarters.
    yahoo.data = yahoo.data | {"_period_end": "2026-12-31"}
    out = a.fundamentals("RMBS", fields, refresh=True)
    assert {k: out["sources"][k] for k in ("revenue_ttm", "eps_ttm", "revenue_growth_q_yoy_pct")} == {
        "revenue_ttm": "yahoo", "eps_ttm": "yahoo", "revenue_growth_q_yoy_pct": "finnhub"}
    assert out["metrics"]["fcf_margin_pct"] == pytest.approx(39.31, abs=0.01)
    assert out["sec"]["ttm_quarters"] is None

    # Not in EDGAR (an ETF, a foreign filer): the providers' figures, FCF margin from them.
    sec.error = "sec: SPY not found in EDGAR (ETFs and funds have no financials)."
    out = a.fundamentals("SPY", fields)
    assert out["sources"]["revenue_ttm"] == "yahoo" and out["metrics"]["eps_ttm"] == 2.42
    assert out["metrics"]["fcf_margin_pct"] == pytest.approx(202.3 / 756.331 * 100)


def _eps_facts(eps):
    """Back-to-back quarters ending 2024-09-30 onward with the given diluted EPS (oldest first) and revenue."""
    ends = ["2024-09-30", "2024-12-31", "2025-03-31", "2025-06-30", "2025-09-30", "2025-12-31", "2026-03-31",
            "2026-06-30", "2026-09-30"][-len(eps):]
    starts = [(date.fromisoformat(e) - timedelta(days=89)).replace(day=1).isoformat() for e in ends]
    q = list(zip(starts, ends, eps))
    return {"facts": {"us-gaap": {
        "Revenues": {"units": {"USD": [_fact(a, b, 100.0) for a, b, _ in q]}},
        "EarningsPerShareDiluted": {"units": {"USD/shares": [_fact(a, b, v) for a, b, v in q]}},
    }}}


# TGTX's SEC quarters: 0.67 TTM through 2026-09-30 vs 2.79 a year earlier; the latest 0.35 vs 2.43.
TGTX_EPS = [0.02, 0.16, 0.03, 0.17, 2.43, 0.15, 0.12, 0.05, 0.35]


def test_sec_eps_growth_and_when_it_is_not_meaningful():
    from argus.providers.sec_edgar import eps_growth_pct, ttm_figures

    t = ttm_figures(build_financials(_eps_facts(TGTX_EPS), "quarterly", 8))
    assert t["eps_growth_yoy_pct"] == pytest.approx((0.67 / 2.79 - 1) * 100)  # -76.0%
    assert t["eps_growth_q_yoy_pct"] == pytest.approx((0.35 / 2.43 - 1) * 100)  # -85.6%
    # Fewer than eight quarters: a quarter's growth, no TTM growth.
    assert "eps_growth_yoy_pct" not in ttm_figures(build_financials(_eps_facts(TGTX_EPS[-5:]), "quarterly", 8))
    # From a loss, or from a base near zero (TGTX's 0.02 -> 2.43 would be +12,050%): not meaningful,
    # present as None so no provider's figure stands in.
    assert eps_growth_pct(0.5, -0.2) is None and eps_growth_pct(0.5, 0.0) is None
    assert eps_growth_pct(2.43, 0.02) is None and eps_growth_pct(-1.0, 0.05) is None
    assert eps_growth_pct(-0.1, 0.4) == pytest.approx(-125.0)  # into a loss from a real base: shown
    t = ttm_figures(build_financials(_eps_facts([-0.3, -0.2, -0.1, -0.1, -0.1, 0.2, 0.2, 0.3, 0.4]), "quarterly", 8))
    assert t["eps_growth_yoy_pct"] is None and "eps_growth_yoy_pct" in t
    assert t["eps_growth_q_yoy_pct"] is None and "eps_growth_q_yoy_pct" in t


def test_eps_growth_comes_from_sec_quarters_with_finnhub_as_fallback(settings):
    """TGTX: Finnhub's "EPS growth YoY +633.7%" sat beside SEC's $0.67 TTM EPS, down from 2.79 (-76%);
    latest quarter -71.5% vs SEC's -85.6%. SEC's quarters now supply both, as B-009 did for revenue."""
    from argus.app import Argus
    from argus.services.market import MarketService

    st = dataclasses.replace(settings, sec_user_agent="argus test@example.com")
    finnhub = _Fund("finnhub", {"eps_growth_yoy_pct": 633.73, "eps_growth_q_yoy_pct": -71.45, "eps_ttm": 0.9})
    yahoo = _Fund("yahoo", {"_period_end": "2026-09-30"})
    sec = _FakeSec(_eps_facts(TGTX_EPS))
    a = Argus(st, market_factory=lambda engine, s: MarketService(engine, s, [], None, [finnhub, yahoo], sec=sec))
    fields = ["eps_ttm", "eps_growth_yoy_pct", "eps_growth_q_yoy_pct"]
    out = a.fundamentals("TGTX", fields)
    m, src = out["metrics"], out["sources"]
    assert m["eps_growth_yoy_pct"] == pytest.approx(-75.99, abs=0.01)
    assert m["eps_growth_q_yoy_pct"] == pytest.approx(-85.60, abs=0.01)
    assert {k: src[k] for k in fields} == dict.fromkeys(fields, "sec")
    # The dashboard's tabs show the same figures:
    assert a.symbol_fundamentals(["TGTX"])["metrics"]["TGTX"]["eps_growth_yoy_pct"] == pytest.approx(-75.99, abs=0.01)

    # A provider a quarter ahead of SEC's XBRL: Finnhub's figures, labeled as Finnhub's.
    yahoo.data = {"_period_end": "2026-12-31"}
    out = a.fundamentals("TGTX", fields, refresh=True)
    assert (out["metrics"]["eps_growth_yoy_pct"], out["sources"]["eps_growth_yoy_pct"]) == (633.73, "finnhub")
    assert out["sources"]["eps_growth_q_yoy_pct"] == "finnhub"

    # SEC's growth isn't meaningful (from a loss): blank with source sec, not Finnhub's figure.
    yahoo.data = {"_period_end": "2026-09-30"}
    sec.facts = _eps_facts([-0.3, -0.2, -0.1, -0.1, -0.1, 0.2, 0.2, 0.3, 0.4])
    out = a.fundamentals("LOSS", fields)
    assert out["metrics"]["eps_growth_yoy_pct"] is None and out["sources"]["eps_growth_yoy_pct"] == "sec"
    assert out["metrics"]["eps_growth_q_yoy_pct"] is None and out["sources"]["eps_growth_q_yoy_pct"] == "sec"

    # Not in EDGAR: Finnhub's.
    sec.error = "sec: SPY not found in EDGAR (ETFs and funds have no financials)."
    out = a.fundamentals("SPY", fields)
    assert (out["metrics"]["eps_growth_yoy_pct"], out["sources"]["eps_growth_yoy_pct"]) == (633.73, "finnhub")


def test_pe_is_the_current_price_over_the_eps_shown(settings):
    """RMBS: Finnhub's P/E 35.7 sat beside SEC's $2.43 EPS at $91.03 (37.5); BLLN 142.7 vs 162.9. P/E is
    now the price ÷ the EPS on the card, with that EPS's source, everywhere the card's figures go."""
    from argus.app import Argus
    from argus.services.market import MarketService

    st = dataclasses.replace(settings, sec_user_agent="argus test@example.com")
    quotes = FakeQuotes("finnhub", {"RMBS": (91.03, 88.91), "SPY": (600.0, 598.0), "LOSS": (5.0, 5.0)})
    yahoo = _Fund("yahoo", {"eps_ttm": 2.42, "pe_ttm": 36.9, "_period_end": "2026-06-30"})
    finnhub = _Fund("finnhub", {"pe_ttm": 35.7258})
    sec = _FakeSec(_quarterly_facts())
    a = Argus(st, market_factory=lambda engine, s: MarketService(engine, s, [quotes], None, [finnhub, yahoo], sec=sec))

    # SEC's EPS: P/E is the price over it, labeled sec, on the card, the portfolio tab, compare and watchlists.
    out = a.fundamentals("RMBS", ["eps_ttm", "pe_ttm"])
    assert (out["metrics"]["eps_ttm"], out["sources"]["eps_ttm"]) == (pytest.approx(2.43), "sec")
    assert out["metrics"]["pe_ttm"] == pytest.approx(91.03 / 2.43)  # 37.5, not Finnhub's 35.7
    assert out["sources"]["pe_ttm"] == "sec"
    assert a.symbol_fundamentals(["RMBS"])["metrics"]["RMBS"]["pe_ttm"] == pytest.approx(91.03 / 2.43)
    assert a.market.get_fundamentals("RMBS", ["pe_ttm"])["metrics"]["pe_ttm"] == pytest.approx(91.03 / 2.43)
    # It follows the price, not the price when the fundamentals were cached:
    quotes.prices["RMBS"] = (100.0, 91.03)
    a.market.store_quotes(quotes.get_quotes(["RMBS"]).values())
    assert a.fundamentals("RMBS", ["pe_ttm"])["metrics"]["pe_ttm"] == pytest.approx(100 / 2.43)

    # A provider's EPS (not in EDGAR): the price over that EPS, labeled with that provider.
    sec.error = "sec: SPY not found in EDGAR (ETFs and funds have no financials)."
    out = a.fundamentals("SPY", ["eps_ttm", "pe_ttm"])
    assert (out["metrics"]["pe_ttm"], out["sources"]["pe_ttm"]) == (pytest.approx(600 / 2.42), "yahoo")


    # Losses: no meaningful P/E, rather than the provider's.
    yahoo.data = {"eps_ttm": -0.4, "pe_ttm": 12.0}
    out = a.fundamentals("LOSS", ["eps_ttm", "pe_ttm"])
    assert out["metrics"]["pe_ttm"] is None and out["sources"]["pe_ttm"] == "yahoo"
    # No EPS at all: the provider's own P/E stands.
    yahoo.data = {}
    out = a.fundamentals("LOSS", ["pe_ttm"], refresh=True)
    assert (out["metrics"]["pe_ttm"], out["sources"]["pe_ttm"]) == (35.7258, "finnhub")


def test_cli_pe_comes_from_the_quote_fundamentals_fetches(settings, monkeypatch):
    """B-182: `argus fundamentals DE` gave pe_ttm null beside SEC's $18 EPS until the server had quoted DE
    (the CLI read the provider's metrics without a quote). fundamentals() hands its own quote to the P/E
    step, so the CLI matches the API on a cold quote cache, even when nothing reaches the cache."""
    from typer.testing import CliRunner

    from argus import cli
    from argus.app import Argus
    from argus.services.market import MarketService

    quotes = FakeQuotes("finnhub", {"DE": (644.75, 640.0)})
    finnhub = _Fund("finnhub", {"eps_ttm": 18.0, "pe_ttm": None})
    a = Argus(settings, market_factory=lambda engine, s: MarketService(engine, s, [quotes], None, [finnhub]))
    monkeypatch.setattr(a.market, "store_quotes", lambda qs: None)  # the price can't come via the cache
    assert a.market.last_prices(["DE"]) == {}
    monkeypatch.setattr(cli, "_argus", lambda: a)
    r = CliRunner().invoke(cli.app, ["fundamentals", "de", "--json"])
    assert r.exit_code == 0, r.output
    d = json.loads(r.output)["data"]
    assert d["symbol"] == "DE" and d["metrics"]["eps_ttm"] == 18.0
    assert d["metrics"]["pe_ttm"] == pytest.approx(644.75 / 18.0)
    assert d["sources"]["pe_ttm"] == "finnhub"


def test_last_price_is_the_newer_of_quote_and_close(settings):
    from argus.db import make_engine
    from argus.providers.base import Quote
    from argus.services.market import MarketService

    m = MarketService(make_engine(settings.db_path), settings, [], None, [])
    old, new = datetime(2026, 10, 27, 20, tzinfo=UTC), datetime(2026, 10, 28, 20, tzinfo=UTC)
    m.store_quotes([Quote("A", 10.0, 9.0, None, None, None, old, "finnhub"),
                    Quote("B", 20.0, 19.0, None, None, None, new, "finnhub")])
    m._store_bars("A", "1d", [Bar(old - timedelta(hours=6), 1, 1, 1, 10.5, 1), Bar(new - timedelta(hours=6), 1, 1, 1, 11.0, 1)])
    m._store_bars("B", "1d", [Bar(old - timedelta(hours=6), 1, 1, 1, 19.5, 1)])
    m._store_bars("C", "1d", [Bar(old - timedelta(hours=6), 1, 1, 1, 30.0, 1)])
    assert m.last_prices(["A", "B", "C", "D"]) == {"A": 11.0, "B": 20.0, "C": 30.0}


def _margin_facts(capex: bool = True, gross: bool = True):
    """_quarterly_facts plus gross profit, operating and net income; capex optional (HRMY, TOST: SEC's
    filings tag none in recent quarters)."""
    facts = _quarterly_facts()
    g = facts["facts"]["us-gaap"]
    q = [(f["start"], f["end"], f["val"]) for f in g["Revenues"]["units"]["USD"]]
    cols = {"GrossProfit": 0.8, "OperatingIncomeLoss": 0.25, "NetIncomeLoss": 0.2} if gross else \
        {"OperatingIncomeLoss": 0.25, "NetIncomeLoss": 0.2}
    for tag, share in cols.items():
        g[tag] = {"units": {"USD": [_fact(a, b, v * share) for a, b, v in q]}}
    if not capex:
        del g["PaymentsToAcquirePropertyPlantAndEquipment"]
    return facts


def test_sec_ttm_margins_and_ocf_margin_without_capex():
    from argus.providers.sec_edgar import ttm_figures

    t = ttm_figures(build_financials(_margin_facts(), "quarterly", 8))
    assert (t["gross_margin_pct"], t["operating_margin_pct"], t["net_margin_pct"]) == pytest.approx((80, 25, 20))
    assert "ocf_margin_pct" not in t  # FCF margin is there
    # No capex: no FCF margin, and operating cash flow over the same quarters' revenue in its place.
    t = ttm_figures(build_financials(_margin_facts(capex=False), "quarterly", 8))
    rev = 218.289 + 207.385 + 180.189 + 190.244
    assert "fcf_margin_pct" not in t
    assert t["ocf_margin_pct"] == pytest.approx((312.931 + 40) / rev * 100)


def _nci_facts(parent: bool = True, nci: bool = True, eps=(1.69, 1.05, -1.85, -1.11), shares=True):
    """LYV-like quarters (millions): consolidated ProfitLoss positive over the year, the parent's
    NetIncomeLoss after the minority's share still positive, but diluted EPS summing to a loss (redeemable
    NCI accretion comes off common shareholders' income)."""
    q = [("2025-10-01", "2025-12-31", 6313.5, -151.5, 50.6),
         ("2026-01-01", "2026-03-31", 3793.0, -380.0, 9.1),
         ("2026-04-01", "2026-06-30", 7666.9, 402.9, 108.4),
         ("2026-07-01", "2026-09-30", 10105.0, 566.9, 119.0)]
    g = {"Revenues": {"units": {"USD": [_fact(a, b, r) for a, b, r, _, _ in q]}},
         "ProfitLoss": {"units": {"USD": [_fact(a, b, pl) for a, b, _, pl, _ in q]}},
         "EarningsPerShareDiluted": {"units": {"USD/shares": [_fact(a, b, e) for (a, b, *_), e in zip(q, eps[::-1])]}}}
    if nci:
        g["NetIncomeLossAttributableToNoncontrollingInterest"] = {"units": {"USD": [_fact(a, b, n) for a, b, _, _, n in q]}}
    if parent:
        g["NetIncomeLoss"] = {"units": {"USD": [_fact(a, b, round(pl - n, 1)) for a, b, _, pl, n in q]}}
    if shares:
        g["WeightedAverageNumberOfDilutedSharesOutstanding"] = {"units": {"shares": [
            _fact(a, b, s) for (a, b, *_), s in zip(q, (230.0, 232.4, 244.0, 256.4))]}}
    return {"facts": {"us-gaap": g}}


def test_sec_net_income_is_the_parents_share_and_margin_follows_eps():
    """B-205: LYV's statements and stock page took net income attributable to the parent, but the TTM
    net margin was +0.54% beside EPS TTM -0.22 (common shareholders' income is a loss)."""
    from argus.providers.sec_edgar import ttm_figures

    parent = [round(pl - n, 1) for pl, n in ((566.9, 119.0), (402.9, 108.4), (-380.0, 9.1), (-151.5, 50.6))]
    fin = build_financials(_nci_facts(), "quarterly", 8)
    assert [p["net_income"] for p in fin["periods"]] == pytest.approx(parent)  # NetIncomeLoss, not ProfitLoss
    # No NetIncomeLoss: ProfitLoss less the minority's share; no NCI tagged either: ProfitLoss as filed.
    assert [p["net_income"] for p in build_financials(_nci_facts(parent=False), "quarterly", 8)["periods"]] == \
        pytest.approx(parent)
    assert [p["net_income"] for p in build_financials(_nci_facts(parent=False, nci=False), "quarterly", 8)["periods"]] \
        == pytest.approx([566.9, 402.9, -380.0, -151.5])
    assert [p["diluted_shares"] for p in fin["periods"]] == [256.4, 244.0, 232.4, 230.0]
    # QSR: NetIncomeLoss only in proxies (pay versus performance, consolidated), the 10-K and 10-Qs tag
    # ProfitLoss and the NCI share: the year and its derived Q4 are the parent's.
    qsr = {"facts": {"us-gaap": {
        "NetIncomeLoss": {"units": {"USD": [_fact("2025-01-01", "2025-12-31", 1075, "DEF 14A")]}},
        "ProfitLoss": {"units": {"USD": [_fact("2025-01-01", "2025-09-30", 920),
                                         _fact("2025-01-01", "2025-12-31", 1075, "10-K")]}},
        "NetIncomeLossAttributableToNoncontrollingInterest": {"units": {"USD": [
            _fact("2025-01-01", "2025-09-30", 257), _fact("2025-01-01", "2025-12-31", 299, "10-K")]}}}}}
    assert build_financials(qsr, "annual")["periods"][0]["net_income"] == 776
    assert build_financials(qsr, "quarterly")["periods"][0]["net_income"] == 776 - 663

    t = ttm_figures(fin)
    rev = 6313.5 + 3793.0 + 7666.9 + 10105.0
    assert sum(parent) > 0 and t["eps_ttm"] == pytest.approx(-0.22)
    # A profit against a loss per share: EPS x mean diluted shares, negative like EPS.
    assert t["net_margin_pct"] == pytest.approx(-0.22 * (256.4 + 244.0 + 232.4 + 230.0) / 4 / rev * 100)
    # Without share counts it can't be put on EPS's footing: present as None, so no provider's stands in.
    t = ttm_figures(build_financials(_nci_facts(shares=False), "quarterly", 8))
    assert t["net_margin_pct"] is None and "net_margin_pct" in t
    # EPS agreeing with the profit: the parent's net income over revenue, unchanged.
    t = ttm_figures(build_financials(_nci_facts(eps=(1.69, 1.05, -1.25, -0.61)), "quarterly", 8))
    assert t["net_margin_pct"] == pytest.approx(sum(parent) / rev * 100)


def test_valuation_card_net_margin_follows_eps_sign(settings):
    """B-205: the card's net margin agrees in sign with EPS TTM, and Finnhub's (the parent's share over
    revenue, positive) doesn't fill in when SEC can't put it on EPS's footing."""
    from argus.app import Argus
    from argus.services.market import MarketService

    st = dataclasses.replace(settings, sec_user_agent="argus test@example.com")
    finnhub = _Fund("finnhub", {"net_margin_pct": 0.54})
    sec = _FakeSec(_nci_facts())
    a = Argus(st, market_factory=lambda engine, s: MarketService(engine, s, [], None, [finnhub], sec=sec))
    out = a.fundamentals("LYV", ["net_margin_pct", "eps_ttm"])
    assert out["metrics"]["net_margin_pct"] < 0 and out["metrics"]["eps_ttm"] < 0
    assert out["sources"]["net_margin_pct"] == "sec"
    sec.facts = _nci_facts(shares=False)
    out = a.fundamentals("LYV", ["net_margin_pct"], refresh=True)
    assert out["metrics"]["net_margin_pct"] is None and out["sources"]["net_margin_pct"] == "sec"


def _loss_facts(year_op: bool = True, balance: bool = True):
    """BYND-like quarters (millions): operating losses every quarter, fiscal Q4 only as the year less 9
    months (the year's loss rightly bigger than the 9 months'), a net loss, negative equity."""
    q = [("2025-07-01", "2025-09-30", 70.2, -98.1, -97.0), ("2026-01-01", "2026-03-31", 58.2, -41.1, -28.5),
         ("2026-04-01", "2026-06-30", 68.8, -30.8, 16.4), ("2026-07-01", "2026-09-30", 64.5, -93.0, -82.8)]
    ytd = [("2025-01-01", "2025-09-30", 200.0, -200.0, -300.0, "10-Q"),
           ("2025-01-01", "2025-12-31", 261.6, -333.6, -400.0, "10-K")]
    g = {tag: {"units": {"USD": [_fact(a, b, row[i]) for a, b, *row in q] +
                         [_fact(a, b, row[i], form) for a, b, *row, form in ytd if year_op or tag != "OperatingIncomeLoss"
                          or form != "10-K"]}}
         for i, tag in enumerate(("Revenues", "OperatingIncomeLoss", "NetIncomeLoss"))}
    if balance:
        inst = lambda end, v: {"end": end, "val": v, "form": "10-Q", "filed": "2026-11-01"}  # noqa: E731
        g["StockholdersEquity"] = {"units": {"USD": [inst("2025-12-31", -1.0), inst("2026-09-30", -6.6)]}}
        g["Assets"] = {"units": {"USD": [inst("2025-12-31", 614.7), inst("2026-09-30", 435.4)]}}
    return {"facts": {"us-gaap": g}}


def test_statement_equity_where_stockholders_equity_is_missing():
    """B-295: CAT's 10-Qs tag only the total with the minority's share, which comes off where it's reported;
    a minority interest of unknown size leaves the equity empty."""
    from argus.providers.sec_edgar import ttm_figures

    def equity(own=None, **tags):
        facts = _loss_facts(balance=False)
        rows = lambda by: {"units": {"USD": [{"end": e, "val": v, "form": "10-Q", "filed": "2026-11-01"} for e, v in by.items()]}}  # noqa: E731
        facts["facts"]["us-gaap"] |= {tag: rows(by) for tag, by in tags.items()} | ({"StockholdersEquity": rows(own)} if own else {})
        fin = build_financials(facts, "quarterly", 8)
        return {p["period_end"]: p["equity"] for p in fin["periods"] if "equity" in p}, fin

    total = "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"
    both = {"2026-06-30": 90.0, "2026-09-30": 100.0}
    got, fin = equity(**{total: both})
    assert got == both and fin["units"]["equity"] == "USD" and ttm_figures(fin)["roe_pct"] < 0
    # Filled per date, and a date with both tags keeps the company's own figure
    got, _ = equity({"2026-06-30": 80.0}, **{total: both}, MinorityInterest={"2026-06-30": 7.0, "2026-09-30": 12.0})
    assert got == {"2026-06-30": 80.0, "2026-09-30": 88.0}
    # An amount only for June says nothing about September's; none at all in June leaves that one
    assert equity(**{total: both}, MinorityInterest={"2026-06-30": 7.0})[0] == {"2026-06-30": 83.0}
    facts = _loss_facts(balance=False)["facts"]["us-gaap"]
    facts["NetIncomeLossAttributableToNoncontrollingInterest"] = {"units": {"USD": [_fact("2026-07-01", "2026-09-30", 5.0)]}}
    facts[total] = {"units": {"USD": [{"end": e, "val": v, "form": "10-Q", "filed": "2026-11-01"} for e, v in both.items()]}}
    periods = build_financials({"facts": {"us-gaap": facts}}, "quarterly", 8)["periods"]
    assert {p["period_end"]: p["equity"] for p in periods if "equity" in p} == {"2026-06-30": 90.0}
    assert equity(PartnersCapital=both)[0] == both


def test_sec_roe_roa_and_operating_margin_for_a_loss_maker():
    """B-211: BYND's derived Q4 operating loss was withheld (a year below its 9 months looked mis-tagged),
    so no SEC operating margin; ROE and ROA had no SEC figures at all."""
    from argus.providers.sec_edgar import ttm_figures

    fin = build_financials(_loss_facts(), "quarterly", 8)
    assert fin["periods"][3]["operating_income"] == pytest.approx(-133.6) and "withheld" not in fin["periods"][3]
    assert (fin["periods"][0]["equity"], fin["periods"][0]["total_assets"]) == (-6.6, 435.4)
    t = ttm_figures(fin)
    rev, ni = 64.5 + 68.8 + 58.2 + 61.6, -82.8 + 16.4 - 28.5 - 100.0
    assert t["operating_margin_pct"] == pytest.approx((-93.0 - 30.8 - 41.1 - 133.6) / rev * 100)
    assert t["net_margin_pct"] == pytest.approx(ni / rev * 100)
    assert "roe_pct" in t and t["roe_pct"] is None  # a loss over negative equity isn't a return
    assert t["roa_pct"] == pytest.approx(ni / 435.4 * 100)
    # A positive year a 10-Q tags below a profitable 9 months is still a mis-tag (B-178); a 10-K's isn't
    # (B-215, test_sec_seasonal_operating_loss_in_q4_stands).
    fix = {"facts": {"us-gaap": {
        "Revenues": {"units": {"USD": [_fact("2025-01-01", "2025-09-30", 900), _fact("2025-01-01", "2025-12-31", 1200, "10-K")]}},
        "OperatingIncomeLoss": {"units": {"USD": [
            _fact("2025-01-01", "2025-09-30", 300), _fact("2025-01-01", "2025-12-31", 90, "10-Q", "2026-04-23")]}}}}}
    assert build_financials(fix, "quarterly")["periods"][0]["withheld"] == ["operating_income"]


def _seasonal_facts():
    """LYV-like (millions): concerts make Q2 and Q3, so the fiscal Q4 is an operating loss and the 10-K
    year (1251.2) sits below the 9 months (1393.9). Q4 is only the year less 9 months."""
    q = [("2025-01-01", "2025-03-31", 3380.0, 114.8), ("2025-04-01", "2025-06-30", 7010.0, 486.7),
         ("2025-07-01", "2025-09-30", 8500.0, 792.4), ("2026-01-01", "2026-03-31", 3500.0, -370.5),
         ("2026-04-01", "2026-06-30", 7500.0, 521.9), ("2026-07-01", "2026-09-30", 9000.0, 892.0)]
    ytd = [("2025-01-01", "2025-09-30", 18890.0, 1393.9, "10-Q"), ("2025-01-01", "2025-12-31", 25200.0, 1251.2, "10-K"),
           ("2024-01-01", "2024-09-30", 17000.0, 1064.0, "10-Q"), ("2024-01-01", "2024-12-31", 23160.0, 824.5, "10-K")]
    return {"facts": {"us-gaap": {
        tag: {"units": {"USD": [_fact(a, b, row[i]) for a, b, *row in q] +
                       [_fact(a, b, row[i], form) for a, b, *row, form in ytd]}}
        for i, tag in enumerate(("Revenues", "OperatingIncomeLoss"))}}}


def test_sec_seasonal_operating_loss_in_q4_stands():
    """B-215: LYV's 10-K operating income was dropped as mis-tagged (a positive year below its profitable
    9 months), so no annual figure, no Q4 and Finnhub's operating margin beside SEC's other figures."""
    from argus.providers.sec_edgar import ttm_figures

    annual = {p["period_end"]: p for p in build_financials(_seasonal_facts(), "annual")["periods"]}
    assert annual["2025-12-31"]["operating_income"] == 1251.2 and annual["2024-12-31"]["operating_income"] == 824.5
    assert not any("withheld" in p for p in annual.values())
    fin = build_financials(_seasonal_facts(), "quarterly")
    q = {p["period_end"]: p for p in fin["periods"]}
    assert q["2025-12-31"]["operating_income"] == pytest.approx(1251.2 - 1393.9) and "withheld" not in q["2025-12-31"]
    assert ttm_figures(fin)["operating_margin_pct"] == pytest.approx(
        (892.0 + 521.9 - 370.5 + 1251.2 - 1393.9) / (9000 + 7500 + 3500 + 25200 - 18890) * 100)
    # Revenue is positive in every quarter: a 10-K year below its 9 months is still dropped.
    bad = _seasonal_facts()
    bad["facts"]["us-gaap"]["Revenues"]["units"]["USD"][-3]["val"] = 18000.0
    annual_rev = {p["period_end"]: p for p in build_financials(bad, "annual")["periods"]}
    assert "revenue" not in annual_rev["2025-12-31"] and annual_rev["2025-12-31"]["withheld"] == ["revenue"]


def test_stock_page_profit_figures_agree_with_sec_in_sign(settings):
    """B-211: BYND showed Finnhub's operating margin +125%, ROE +28.9% and ROA +57.9% beside an SEC net
    margin of -120%. SEC's own figures win; a provider's that SEC can't replace and whose sign its income
    contradicts is blanked, labelled as SEC's; a profitable company keeps the provider's."""
    from argus.app import Argus
    from argus.services.market import MarketService

    st = dataclasses.replace(settings, sec_user_agent="argus test@example.com")
    fields = ["operating_margin_pct", "net_margin_pct", "roe_pct", "roa_pct"]
    finnhub = _Fund("finnhub", {"operating_margin_pct": 125.37, "roe_pct": 28.9, "roa_pct": 57.91, "roi_pct": 3.5})
    sec = _FakeSec(_loss_facts())
    a = Argus(st, market_factory=lambda engine, s: MarketService(engine, s, [], None, [finnhub], sec=sec))
    out = a.fundamentals("BYND", fields)
    m, src = out["metrics"], out["sources"]
    assert m["operating_margin_pct"] < 0 and m["net_margin_pct"] < 0 and m["roa_pct"] < 0
    assert m["roe_pct"] is None
    assert all(src[f] == "sec" for f in fields)
    # No SEC operating margin (a quarter missing) nor balance sheet: Finnhub's figures go, their sign
    # contradicting every reported quarter's operating loss and the TTM net loss.
    sec.facts = _loss_facts(year_op=False, balance=False)
    out = a.fundamentals("BYND", fields + ["roi_pct"], refresh=True)
    assert all(out["metrics"][f] is None and out["sources"][f] == "sec" for f in ("operating_margin_pct", "roe_pct",
                                                                                     "roa_pct"))
    assert out["metrics"]["roi_pct"] == 3.5  # not vetted: no SEC counterpart
    # Profitable, no balance sheet in SEC's facts: Finnhub's ROE and ROA agree in sign and stand.
    finnhub.data = {"roe_pct": 33.2, "roa_pct": 19.7}
    sec.facts = _margin_facts()
    out = a.fundamentals("MSFT", fields, refresh=True)
    assert out["metrics"]["operating_margin_pct"] == pytest.approx(25) and out["sources"]["operating_margin_pct"] == "sec"
    assert (out["metrics"]["roe_pct"], out["sources"]["roe_pct"]) == (33.2, "finnhub")
    assert (out["metrics"]["roa_pct"], out["sources"]["roa_pct"]) == (19.7, "finnhub")


def test_valuation_card_margins_and_fcf_margin_from_one_source(settings):
    """MSFT: Finnhub's margins ran a quarter behind the SEC revenue/EPS/FCF on the same card. HRMY/TOST:
    SEC tags no capex, so the card showed Yahoo FCF ÷ SEC revenue (19.0% vs ~37% OCF margin on SEC)."""
    from argus.app import Argus
    from argus.services.market import MarketService

    st = dataclasses.replace(settings, sec_user_agent="argus test@example.com")
    yahoo = _Fund("yahoo", {"revenue_ttm": 756.331, "fcf_ttm": 182.8, "_period_end": "2026-06-30"})
    finnhub = _Fund("finnhub", {"gross_margin_pct": 79.0, "operating_margin_pct": 24.0, "net_margin_pct": 19.0,
                                "roe_pct": 30.0})
    sec = _FakeSec(_margin_facts())
    a = Argus(st, market_factory=lambda engine, s: MarketService(engine, s, [], None, [finnhub, yahoo], sec=sec))
    fields = ["gross_margin_pct", "operating_margin_pct", "net_margin_pct", "fcf_ttm", "fcf_margin_pct",
              "ocf_margin_pct", "roe_pct"]
    out = a.fundamentals("MSFT", fields)
    m, src = out["metrics"], out["sources"]
    assert (m["gross_margin_pct"], m["operating_margin_pct"], m["net_margin_pct"]) == pytest.approx((80, 25, 20))
    assert {k: src[k] for k in ("gross_margin_pct", "operating_margin_pct", "net_margin_pct", "fcf_margin_pct")} == \
        dict.fromkeys(("gross_margin_pct", "operating_margin_pct", "net_margin_pct", "fcf_margin_pct"), "sec")
    assert m.get("ocf_margin_pct") is None and src["roe_pct"] == "finnhub"
    assert out["sec"]["ttm_quarters"] == ["2026-09-30", "2026-06-30", "2026-03-31", "2025-12-31"]

    # A margin SEC lacks falls back to the provider's, labeled as such:
    sec.facts = _margin_facts(gross=False)
    out = a.fundamentals("MSFT", fields, refresh=True)
    assert (out["metrics"]["gross_margin_pct"], out["sources"]["gross_margin_pct"]) == (79.0, "finnhub")
    assert out["sources"]["operating_margin_pct"] == "sec"

    # Providers a quarter ahead of SEC: their margins, not SEC's older ones.
    yahoo.data = yahoo.data | {"_period_end": "2026-12-31"}
    out = a.fundamentals("MSFT", fields, refresh=True)
    assert {out["sources"][k] for k in ("operating_margin_pct", "net_margin_pct")} == {"finnhub"}
    yahoo.data = yahoo.data | {"_period_end": "2026-06-30"}

    # No SEC capex (HRMY): Yahoo's FCF stays labeled yahoo, but isn't divided by SEC revenue; SEC's
    # operating cash flow margin over the same quarters stands in.
    sec.facts = _margin_facts(capex=False)
    out = a.fundamentals("HRMY", fields, refresh=True)
    m, src = out["metrics"], out["sources"]
    assert (m["fcf_ttm"], src["fcf_ttm"]) == (182.8, "yahoo")
    assert m.get("fcf_margin_pct") is None and "fcf_margin_pct" not in src
    assert src["ocf_margin_pct"] == "sec" and m["ocf_margin_pct"] == pytest.approx(352.931 / 796.107 * 100)
    assert a.symbol_fundamentals(["HRMY"])["metrics"]["HRMY"]["fcf_margin_pct"] is None

    # Both from one provider (SEC behind, so Yahoo supplies revenue too): that provider's ratio, labeled.
    yahoo.data = yahoo.data | {"_period_end": "2026-12-31"}
    out = a.fundamentals("HRMY", fields, refresh=True)
    assert out["sources"]["fcf_margin_pct"] == "yahoo"
    assert out["metrics"]["fcf_margin_pct"] == pytest.approx(182.8 / 756.331 * 100)
    assert out["metrics"].get("ocf_margin_pct") is None


def test_provider_ahead_of_sec():
    from datetime import date

    from argus.services.market import provider_ahead_of_sec

    assert provider_ahead_of_sec("2026-09-30", ["2026-06-30"]) is False
    assert provider_ahead_of_sec("2026-04-03", ["2026-04-03"]) is False
    assert provider_ahead_of_sec("2026-04-03", ["2026-07-03"]) is True
    assert provider_ahead_of_sec("2025-12-27", ["2026-01-02"]) is False  # 52/53-week calendars
    assert provider_ahead_of_sec(None, []) is True
    # No provider period: SEC counts as behind once a newer report is overdue.
    assert provider_ahead_of_sec(date.today().isoformat(), []) is False
    assert provider_ahead_of_sec("2020-03-31", []) is True


def test_sec_prefers_restated_value():
    facts = {"facts": {"us-gaap": {"Revenues": {"units": {"USD": [
        _fact("2025-01-01", "2025-03-31", 100, filed="2025-05-01"),
        _fact("2025-01-01", "2025-03-31", 95, filed="2026-05-01"),
    ]}}}}}
    assert build_financials(facts)["periods"][0]["revenue"] == 95
    json.dumps(build_financials(facts))  # serializable


def test_sec_revenue_including_assessed_tax_only_fills_gaps():
    incl = "RevenueFromContractWithCustomerIncludingAssessedTax"
    # Rambus and BioCryst tag revenue only this way:
    only = {"facts": {"us-gaap": {incl: {"units": {"USD": [
        _fact("2025-01-01", "2025-03-31", 100), _fact("2025-01-01", "2025-06-30", 210),
        _fact("2025-01-01", "2025-12-31", 460, form="10-K"),
    ]}}, "GrossProfit": {"units": {"USD": [_fact("2025-01-01", "2025-03-31", 60)]}}}}}
    q = {p["period_end"]: p for p in build_financials(only)["periods"]}
    assert (q["2025-03-31"]["revenue"], q["2025-06-30"]["revenue"]) == (100, 110)
    assert q["2025-03-31"]["gross_margin_pct"] == 60
    assert build_financials(only, "annual")["periods"][0]["revenue"] == 460
    # It's gross of sales taxes, so a net figure wins wherever the company tags one:
    both = {"facts": {"us-gaap": {
        incl: {"units": {"USD": [_fact("2025-01-01", "2025-03-31", 101), _fact("2025-04-01", "2025-06-30", 112)]}},
        "Revenues": {"units": {"USD": [_fact("2025-04-01", "2025-06-30", 110)]}},
    }}}
    q = {p["period_end"]: p["revenue"] for p in build_financials(both)["periods"]}
    assert q == {"2025-06-30": 110, "2025-03-31": 101}


CONTRACT = "RevenueFromContractWithCustomerExcludingAssessedTax"
LNG_QUARTERS = [("01-01", "03-31"), ("04-01", "06-30"), ("07-01", "09-30")]


def _year(year, quarters, total, filed="2026-11-01"):
    """A calendar year's facts as 10-Qs and the 10-K tag them: three quarters, the 9 months and the year."""
    rows = [_fact(f"{year}-{a}", f"{year}-{b}", v, filed=filed) for (a, b), v in zip(LNG_QUARTERS, quarters)]
    rows.append(_fact(f"{year}-01-01", f"{year}-09-30", sum(quarters), filed=filed))
    return rows + ([_fact(f"{year}-01-01", f"{year}-12-31", total, form="10-K", filed=filed)] if total else [])


def _gaap(**tags):
    return {"facts": {"us-gaap": {tag: {"units": {"USD": rows}} for tag, rows in tags.items()}}}


def _revenues(facts, period="quarterly", **kw):
    return {p["period_end"]: p["revenue"] for p in build_financials(facts, period, **kw)["periods"] if "revenue" in p}


def test_total_revenue_wins_over_contract_revenue_even_when_smaller():
    """B-265: LNG's hedging losses took its Q1 2026 total below contract revenue. Every quarter, the derived
    Q4 included, is the total's, so TTM is 19,976 - 14,526 + 17,773."""
    total = _year(2025, (5444, 4641, 4441), 19976) + _year(2026, (5868, 5732, 6173), None)
    contract = _year(2025, (5306, 4506, 4294), 19464) + _year(2026, (6587, 5694, 6097), None)
    facts = _gaap(Revenues=total, **{CONTRACT: contract})
    q = build_financials(facts)
    got = {p["period_end"]: p["revenue"] for p in q["periods"]}
    assert got["2026-03-31"] == 5868 and got["2025-12-31"] == 19976 - 14526
    ttm = ttm_figures(q)
    assert ttm["revenue_ttm"] == 23223 and ttm["revenue_growth_q_yoy_pct"] == pytest.approx(39.0, abs=0.01)
    assert _revenues(facts, "annual") == {"2025-12-31": 19976}


def test_total_revenue_includes_what_contract_revenue_leaves_out():
    # PAYX: interest on funds held for clients is in Revenues only.
    facts = _gaap(Revenues=[_fact("2025-06-01", "2026-05-31", 6512.0, "10-K"), _fact("2026-09-01", "2026-11-30", 1626.0)],
                  **{CONTRACT: [_fact("2025-06-01", "2026-05-31", 6301.1, "10-K"), _fact("2026-09-01", "2026-11-30", 1576.1)]})
    assert _revenues(facts, "annual") == {"2026-05-31": 6512.0} and _revenues(facts) == {"2026-11-30": 1626.0}


def test_revenue_tag_switch_keeps_the_full_history():
    old = _year(2017, (10, 20, 30), 100) + _year(2018, (11, 21, 31), 110)
    new = _year(2018, (11, 21, 31), 110) + _year(2019, (12, 22, 32), 120)
    for facts in (_gaap(Revenues=old, **{CONTRACT: new}), _gaap(Revenues=new, **{CONTRACT: old})):
        got = _revenues(facts, limit=20)
        assert len(got) == 12 and (got["2017-12-31"], got["2018-12-31"], got["2019-12-31"]) == (40, 47, 54)
        assert _revenues(facts, "annual") == {"2019-12-31": 120, "2018-12-31": 110, "2017-12-31": 100}
    assert len(_revenues(_gaap(Revenues=old), limit=20)) == 8  # one tag only


def test_partial_revenues_line_does_not_replace_contract_revenue():
    contract = _year(2025, (100, 110, 120), 450)
    # NTAP: Revenues is one segment's. Always below contract revenue, with or without costs + profit to check.
    part = _year(2025, (90, 99, 108), 405)
    want = {"2025-03-31": 100, "2025-06-30": 110, "2025-09-30": 120, "2025-12-31": 120}
    assert _revenues(_gaap(Revenues=part, **{CONTRACT: contract})) == want
    # HAS: Revenues is above net revenue, but costs + operating income add up to contract revenue.
    gross = _year(2025, (115, 126, 138), 517)
    costs, profit = _year(2025, (80, 90, 100), 370), _year(2025, (20, 20, 20), 80)
    ident = {"CostsAndExpenses": costs, "OperatingIncomeLoss": profit}
    assert _revenues(_gaap(Revenues=gross, **{CONTRACT: contract}, **ident)) == want
    # WMB: below contract revenue in every period, yet costs + operating income add up to it: the total.
    assert _revenues(_gaap(Revenues=contract, **{CONTRACT: gross}, **ident)) == want
    # DDS: gross profit worked out on product sales doesn't make contract revenue the total.
    sales = {"CostOfRevenue": costs, "GrossProfit": profit}
    assert _revenues(_gaap(Revenues=gross, **{CONTRACT: contract}, **sales))["2025-03-31"] == 115


def test_revenue_quarters_stay_on_the_tag_that_covers_them():
    # SRE: Revenues lacks the first quarters, so the quarters are contract revenue's; the year is the total.
    contract = _year(2025, (100, 110, 120), 450) + _year(2026, (105, 115, 125), None)
    total = [r for r in _year(2025, (109, 120, 131), 490) + _year(2026, (114, 125, 136), None) if not r["end"].endswith("03-31")]
    facts = _gaap(Revenues=total, **{CONTRACT: contract})
    q = build_financials(facts)
    assert ttm_figures(q)["revenue_ttm"] == 120 + 105 + 115 + 125
    assert _revenues(facts, "annual") == {"2025-12-31": 490}


def test_screener_revenue_covers_statement_tags():
    from argus.providers.sec_edgar import CONCEPTS
    from argus.services.screener import CONTRACT_REVENUE, OTHER_REVENUE, REVENUE_FALLBACK_TAGS, TOTAL_REVENUE

    revenue = next(c for c in CONCEPTS if c.field == "revenue")
    us_gaap = [t for t in (*revenue.tags, *revenue.fallback) if t != "Revenue"]  # ifrs-full has no frames
    assert set(us_gaap) <= {TOTAL_REVENUE, CONTRACT_REVENUE, *REVENUE_FALLBACK_TAGS, *OTHER_REVENUE}


class _Fund:
    def __init__(self, name, data):
        self.name, self.data = name, data

    def get_metrics(self, symbol):
        return self.data


def test_price_currency_fields_prefer_yahoo_ratios_keep_order(make_argus):
    fh = _Fund("finnhub", {"pe_ttm": 9.0, "high_52w": 1425.0, "low_52w": 617.0, "market_cap": 1.4e11})
    yh = _Fund("yahoo", {"pe_ttm": 8.8, "high_52w": 81.4, "low_52w": 33.5, "market_cap": 7.5e9, "pe_forward": 7.0})
    a = make_argus(fundamentals=[fh, yh])
    out = a.market.get_fundamentals("VIST")
    assert out["metrics"]["pe_ttm"] == 9.0 and out["sources"]["pe_ttm"] == "finnhub"
    assert out["metrics"]["high_52w"] == 81.4 and out["sources"]["market_cap"] == "yahoo"
    assert out["metrics"]["pe_forward"] == 7.0 and "_version" not in out["sources"]


def test_finnhub_symbol_directory_follows_redirect_to_file(tmp_path):
    rows = [{"symbol": "AAPL", "description": "APPLE INC", "type": "Common Stock", "mic": "XNAS"}]

    def handler(request):
        if request.url.path == "/stock/symbol":
            return httpx.Response(302, headers={"location": "https://static.finnhub.test/USf.json"})
        return httpx.Response(200, json=rows)

    client = httpx.Client(base_url="https://finnhub.test", transport=httpx.MockTransport(handler))
    d = FinnhubProvider("k", cache_dir=tmp_path, client=client).symbol_directory()
    assert d["AAPL"].name == "APPLE INC" and d["AAPL"].exchange == "XNAS"


class FakeDirectory:
    def __init__(self, rows):
        self.rows = {r[0]: SymbolInfo(*r) for r in rows}

    def symbol_directory(self):
        return self.rows


def test_search_ranking(settings):
    from argus.db import make_engine
    from argus.services.market import MarketService

    m = MarketService(make_engine(settings.db_path), settings, [], None, [], directory=FakeDirectory([
        ("APPLF", "ALPHAPOLIS CO LTD", "Common Stock", "OOTC"),
        ("AIT", "APPLIED INDUSTRIAL TECH", "Common Stock", "XNYS"),
        ("AAPL", "APPLE INC", "Common Stock", "XNAS"),
        ("AAPX", "T-REX 2X LONG APPLE", "ETP", "BATS"),
        ("BRKU", "DIREXION DAILY BRKB BULL", "ETP", "XNAS"),
        ("BRK.B", "BERKSHIRE HATHAWAY INC-CL B", "Common Stock", "XNYS"),
        ("SB.PRC", "SAFE BULKERS PFD C", "Common Stock", "XNYS"),
        ("S", "SENTINELONE INC", "Common Stock", "XNYS"),
        ("SOFI", "SOFI TECHNOLOGIES", "Common Stock", "XNAS"),
    ]))
    syms = lambda q, **kw: [r["symbol"] for r in m.search(q, 5, **kw)]  # noqa: E731
    assert syms("appl") == ["AAPL", "AAPX", "AIT", "APPLF"]  # closest name word, stock before ETP, OTC last
    assert syms("brk")[0] == "BRK.B"                           # share class counts as a 3-letter ticker
    assert syms("s") == ["S", "SOFI", "SB.PRC"]                 # exact first, preferreds last
    assert syms("s", prefer={"SOFI"})[:2] == ["S", "SOFI"] and syms("so", prefer={"SOFI"})[0] == "SOFI"
    assert syms("  ") == []


def test_sec_fy_revenue_holding_a_quarter_is_not_used():
    from argus.providers.sec_edgar import ttm_figures

    # FIX: the Q1 2026 10-Q tagged Q1 2025's revenue, gross profit and operating income as calendar
    # 2025 (filed after the 10-K, so it used to win), making Q4 = FY - 9 months come out at -$4.6B.
    def facts(with_10k: bool):
        rows = {"Revenues": (1831, 2173, 2451, 9102), "GrossProfit": (403, 510, 608, 2196)}
        out = {}
        for tag, (q1, q2, q3, fy) in rows.items():
            r = [_fact("2025-01-01", "2025-03-31", q1), _fact("2025-04-01", "2025-06-30", q2),
                 _fact("2025-07-01", "2025-09-30", q3), _fact("2025-01-01", "2025-06-30", q1 + q2),
                 _fact("2025-01-01", "2025-09-30", q1 + q2 + q3),
                 _fact("2025-01-01", "2025-12-31", q1, form="10-Q", filed="2026-04-23")]
            if with_10k:
                r.append(_fact("2025-01-01", "2025-12-31", fy, form="10-K", filed="2026-02-19"))
            out[tag] = {"units": {"USD": r}}
        out["NetIncomeLoss"] = {"units": {"USD": [_fact("2025-01-01", "2025-09-30", 700),
                                                  _fact("2025-01-01", "2025-12-31", 1000, form="10-K")]}}
        return {"facts": {"us-gaap": out}}

    q = {p["period_end"]: p for p in build_financials(facts(True))["periods"]}
    assert q["2025-12-31"]["revenue"] == 9102 - 6455 and q["2025-12-31"]["gross_profit"] == 2196 - 1521
    assert "withheld" not in q["2025-12-31"]
    assert build_financials(facts(True), "annual")["periods"][0]["revenue"] == 9102
    # Only the bad copy: the year is smaller than its quarters, so it isn't a year and Q4 isn't derived
    q = {p["period_end"]: p for p in build_financials(facts(False))["periods"]}
    assert "revenue" not in q["2025-12-31"] and "gross_margin_pct" not in q["2025-12-31"]
    assert q["2025-12-31"]["withheld"] == ["revenue", "gross_profit"] and q["2025-12-31"]["net_income"] == 300
    a = build_financials(facts(False), "annual")["periods"][0]
    assert "revenue" not in a and a["withheld"] == ["revenue", "gross_profit"]
    assert "revenue_ttm" not in ttm_figures(build_financials(facts(False)))


def test_sec_negative_derived_q4_of_a_positive_line_is_withheld():
    # A "year" holding 6 months: bigger than any quarter, less than 9 months to date, so Q4 would be
    # negative. Year facts are checked against the year to date too; a 9 months less than its 6 months
    # (no year involved) is caught when differencing.
    facts = {"facts": {"us-gaap": {
        "Revenues": {"units": {"USD": [
            _fact("2025-01-01", "2025-03-31", 100), _fact("2025-04-01", "2025-06-30", 110),
            _fact("2025-07-01", "2025-09-30", 120), _fact("2025-01-01", "2025-09-30", 330),
            _fact("2025-01-01", "2025-12-31", 210, form="10-K")]}},
        "NetIncomeLoss": {"units": {"USD": [  # a Q4 loss is real for net income: kept
            _fact("2025-01-01", "2025-09-30", 30), _fact("2025-01-01", "2025-12-31", 10, form="10-K")]}},
    }}}
    q4 = {p["period_end"]: p for p in build_financials(facts)["periods"]}["2025-12-31"]
    assert "revenue" not in q4 and q4["withheld"] == ["revenue"] and q4["net_income"] == -20
    nine_short = {"facts": {"us-gaap": {"Revenues": {"units": {"USD": [
        _fact("2025-01-01", "2025-03-31", 100), _fact("2025-01-01", "2025-06-30", 210),
        _fact("2025-01-01", "2025-09-30", 110)]}}}}}
    q3 = {p["period_end"]: p for p in build_financials(nine_short)["periods"]}
    assert "2025-09-30" not in q3 and q3["2025-06-30"]["revenue"] == 110


def test_sec_prefers_report_filings_over_later_proxy_copies():
    from argus.providers.sec_edgar import _duration_rows

    rows = [{"start": "2024-01-29", "end": "2025-01-26", "val": 72.88, "form": "10-K", "filed": "2025-02-26"},
            {"start": "2024-01-29", "end": "2025-01-26", "val": 72.88, "form": "DEF 14A", "filed": "2026-05-12"},
            {"start": "2023-01-30", "end": "2024-01-28", "val": 29.0, "form": "10-K", "filed": "2024-02-21"},
            {"start": "2023-01-30", "end": "2024-01-28", "val": 29.76, "form": "10-K/A", "filed": "2024-06-01"}]
    d = _duration_rows(rows)
    from datetime import date as D
    assert d[(D(2024, 1, 29), D(2025, 1, 26))] == (72.88, "10-K")       # the proxy copy doesn't displace it
    assert d[(D(2023, 1, 30), D(2024, 1, 28))] == (29.76, "10-K/A")     # a later report (restatement) still wins


def test_yahoo_history_skips_a_session_without_a_close(monkeypatch):
    # AEHR, 2026-10-23: Yahoo's bar had open/high/low but a NaN close.
    import pandas as pd

    from argus.providers.yahoo import YahooProvider

    nan = float("nan")
    df = pd.DataFrame({"Open": [65.14, nan, 55.06], "High": [65.49, 60.28, 57.83], "Low": [62.9, 54.6, 54.22],
                       "Close": [63.88, 55.65, nan], "Volume": [1345400, nan, 1820190]},
                      index=pd.to_datetime(["2026-10-21", "2026-10-22", "2026-10-23"]).tz_localize("America/New_York"))

    class T:
        def __init__(self, s):
            pass

        def history(self, **kw):
            return df

    monkeypatch.setattr("argus.providers.yahoo._yf", lambda: type("yf", (), {"Ticker": T}))
    bars = YahooProvider().get_history("AEHR", datetime(2026, 10, 20, tzinfo=UTC), None, "1d")
    assert [b.c for b in bars] == [63.88, 55.65]  # the closeless session is skipped
    assert (bars[1].o, bars[1].v) == (55.65, 0.0)  # a missing open/volume doesn't sink the bar


def test_a_bar_without_a_close_never_breaks_the_history_cache(make_argus):
    # A provider handing back a NaN close used to fail the whole insert (price_bar.c is NOT NULL),
    # so every performance request for the portfolio returned a 500.
    from datetime import date, timedelta

    from argus.providers.base import Bar
    from tests.conftest import FakeHistory

    today = date.today()
    days = [today - timedelta(days=d) for d in (6, 5, 4)]
    bars = [Bar(datetime(d.year, d.month, d.day, 4, tzinfo=UTC), 10, 11, 9, c, 100) for d, c in zip(days, (10.0, 10.5, float("nan")))]
    a = make_argus(history=FakeHistory(bars))
    closes = a.market.daily_closes("AEHR", today - timedelta(days=10))
    assert sorted(closes.values()) == [10.0, 10.5]


def _history_argus(make_argus, monkeypatch, last_session, bar_days, quote):
    """Argus whose stored daily bars end on bar_days[-1] and whose quote provider serves `quote`."""
    import argus.app as app_mod
    from argus.market_calendar import NY

    class Provider:
        name = "fake"
        calls = 0

        def get_quotes(self, symbols):
            Provider.calls += 1
            return {quote.symbol: quote} if quote and quote.symbol in symbols else {}

    a = make_argus([Provider()])
    bars = [Bar(datetime.combine(d, datetime.min.time(), NY).astimezone(UTC), 100 + i, 102 + i, 99 + i, 101 + i, 1e6)
            for i, d in enumerate(bar_days)]
    monkeypatch.setattr(app_mod, "market_status", lambda *_: {"last_session": last_session.isoformat()})
    monkeypatch.setattr(a.market, "get_history", lambda sym, period, interval: list(bars))
    return a, Provider


def _quote(d, hh, price=110.0, sym="ADBE"):
    from datetime import time as dtime

    from argus.market_calendar import NY
    from argus.providers.base import Quote
    return Quote(sym, price, 103.0, 104.0, 112.0, 103.5, datetime.combine(d, dtime(hh, 0), NY), "fake")


NOV13, NOV16 = date(2026, 11, 13), date(2026, 11, 16)  # Friday, Monday


def test_history_appends_a_provisional_bar_while_yahoos_is_late(make_argus, monkeypatch):
    """B-175: after the 11-16 close the stored bars still ended on 11-13; the session's bar comes
    from the quote's regular-session OHLC, marked provisional, with indicators one longer too."""
    days = [date(2026, 11, d) for d in (10, 11, 12, 13)]
    a, _ = _history_argus(make_argus, monkeypatch, NOV16, days, _quote(NOV16, 16))
    out = a.history("ADBE", "1mo", "1d", ["sma2"])
    assert len(out["bars"]) == 5
    last = out["bars"][-1]
    assert last["ts"].startswith("2026-11-16T05:00")  # New York midnight, like the stored bars
    assert (last["o"], last["h"], last["l"], last["c"], last["v"]) == (104.0, 112.0, 103.5, 110.0, None)
    assert last["provisional"] is True and not any(b.get("provisional") for b in out["bars"][:-1])
    assert len(out["indicators"]["sma2"]) == 5 and out["indicators"]["sma2"][-1] == pytest.approx((104 + 110) / 2)
    from sqlalchemy import func, select

    from argus.db import session_scope
    from argus.models import PriceBar
    with session_scope(a.engine) as s:
        assert s.scalar(select(func.count()).select_from(PriceBar)) == 0  # never stored


def test_history_returns_the_real_bar_once_it_arrives(make_argus, monkeypatch):
    days = [date(2026, 11, d) for d in (12, 13, 16)]
    a, provider = _history_argus(make_argus, monkeypatch, NOV16, days, _quote(NOV16, 16))
    out = a.history("ADBE", "1mo")
    assert [b["c"] for b in out["bars"]] == [101, 102, 103] and not any("provisional" in b for b in out["bars"])
    assert provider.calls == 0  # no quote needed


def test_history_adds_nothing_intraday_or_on_a_weekend(make_argus, monkeypatch):
    # Mid-session on 11-16: the last completed session (11-13) has its bar; the quote is today's.
    a, _ = _history_argus(make_argus, monkeypatch, NOV13, [date(2026, 11, 12), NOV13], _quote(NOV16, 12))
    assert len(a.history("ADBE", "1mo")["bars"]) == 2
    # Bars a session behind but the quote is of a later session: no bar for a session it doesn't describe.
    a, _ = _history_argus(make_argus, monkeypatch, NOV13, [date(2026, 11, 11), date(2026, 11, 12)], _quote(NOV16, 12))
    assert len(a.history("ADBE", "1mo")["bars"]) == 2
    # Saturday: the quote's fetch time maps to Friday 11-13, whose bar is stored.
    a, _ = _history_argus(make_argus, monkeypatch, NOV13, [date(2026, 11, 12), NOV13], _quote(date(2026, 11, 14), 10))
    assert len(a.history("ADBE", "1mo")["bars"]) == 2
    # Intraday intervals are never filled.
    a, _ = _history_argus(make_argus, monkeypatch, NOV16, [NOV13], _quote(NOV16, 16))
    assert len(a.history("ADBE", "5d", "1h")["bars"]) == 1


class _Analyst:
    """Yahoo's research half: the EPS estimate trend."""

    def __init__(self, year):
        self.year = year

    def get_analyst(self, symbol):
        return {"eps_trend": {"+1y": self.year} if self.year else {}}


class _Bars:
    name = "fake"

    def __init__(self, closes):
        today = datetime.now(UTC).date()
        days = [today - timedelta(days=i) for i in range(len(closes) - 1, -1, -1)]
        self.bars = [Bar(datetime(d.year, d.month, d.day, 21, tzinfo=UTC), c, c, c, c, 1) for d, c in zip(days, closes)]

    def get_history(self, symbol, start, end, interval):
        return [b for b in self.bars if b.ts >= start]

    def through_session(self):
        """(last completed session, the closes through it): what the SMAs and the alerts average."""
        from argus.market_calendar import market_status

        session = date.fromisoformat(market_status()["last_session"])
        return session, [b.c for b in self.bars if b.ts.date() <= session]


def test_fundamentals_fill_sma_and_forward_pe_when_yahoo_comes_back_empty(settings):
    """B-255: Yahoo's summary answered NVDA with nothing, which left forward P/E/EPS and the 50/200-day
    averages null with `errors: {}`. The empty answer is now Yahoo's error, kept with the cached row,
    and the fields come from Argus's own daily closes and the analysts' next-year EPS estimate."""
    from argus.app import Argus
    from argus.providers.base import ProviderError
    from argus.services.market import MarketService

    class EmptyYahoo:
        name = "yahoo"

        def get_metrics(self, symbol):
            raise ProviderError(f"yahoo: returned no data for {symbol}")

    closes = [100.0 + i for i in range(400)]  # one a calendar day: plenty for 200 sessions
    analyst = _Analyst({"current": 16.62, "currency": "USD"})
    fh = _Fund("finnhub", {"pe_ttm": 15.0, "market_cap": 3e12})
    bars = _Bars(closes)
    session, done = bars.through_session()
    a = Argus(settings, market_factory=lambda engine, s: MarketService(
        engine, s, [FakeQuotes("q", {"NVDA": (137.77, 123.28)})], bars, [fh, EmptyYahoo()],
        profile_provider=analyst))
    for refresh in (True, False):  # fetched, then the cached row: the failure is still reported
        out = a.fundamentals("NVDA", refresh=refresh)
        m, src = out["metrics"], out["sources"]
        assert m["sma50"] == pytest.approx(sum(done[-50:]) / 50) and src["sma50"] == f"history through {session}"
        assert m["sma200"] == pytest.approx(sum(done[-200:]) / 200) and src["sma200"] == f"history through {session}"
        assert m["eps_forward"] == 16.62 and src["eps_forward"] == "estimates"
        assert m["pe_forward"] == pytest.approx(137.77 / 16.62) and src["pe_forward"] == "estimates"
        assert out["errors"] == {"yahoo": "yahoo: returned no data for NVDA"}

    # A loss expected next year: forward EPS shown, forward P/E not meaningful (null, from the estimates).
    analyst.year = {"current": -0.5}
    out = a.fundamentals("LOSS", ["eps_forward", "pe_forward"])
    assert out["metrics"] == {"eps_forward": -0.5, "pe_forward": None} and out["sources"]["pe_forward"] == "estimates"

    # No estimate and too little history: still null, each with the source that came up short.
    analyst.year = None
    a.market.history_provider = _Bars(closes[:120])
    out = a.fundamentals("THIN", ["sma50", "sma200", "pe_forward"])
    assert out["metrics"]["sma50"] is not None and out["metrics"]["sma200"] is None
    assert out["metrics"]["pe_forward"] is None and "pe_forward" not in out["sources"]
    assert out["errors"]["estimates"] == "Yahoo returned no next-year EPS estimate"
    assert "too few for the 200-day average" in out["errors"]["history"]
    assert out["errors"]["yahoo"] == "yahoo: returned no data for THIN"



def test_batch_fundamentals_share_the_fallbacks_and_their_errors(settings):
    """B-258: the portfolio, watchlist and Compare views read the cached rows in bulk, which skipped
    B-255's fallbacks: META's forward P/E and SMAs were null there (`errors: {}`) beside 21.1 on its
    own page. Every view now shows the same figures, and a field still empty names its source."""
    from argus.app import Argus
    from argus.providers.base import ProviderError
    from argus.services.market import MarketService

    class EmptyYahoo:
        name = "yahoo"

        def get_metrics(self, symbol):
            raise ProviderError(f"yahoo: returned no data for {symbol}")

    class Counting(_Analyst):
        calls = 0

        def get_analyst(self, symbol):
            Counting.calls += 1
            return {"eps_trend": {"+1y": {"current": 33.7, "currency": "USD"}} if symbol == "META" else {}}

    closes = [100.0 + i for i in range(400)]
    session, done = _Bars(closes).through_session()
    a = Argus(settings, market_factory=lambda engine, s: MarketService(
        engine, s, [FakeQuotes("q", {"META": (499.0, 490.0), "THIN": (499.0, 490.0)})], _Bars(closes),
        [_Fund("finnhub", {"pe_ttm": 25.0, "market_cap": 1.8e12}), EmptyYahoo()], profile_provider=Counting(None)))
    a.watchlists.add(["META", "THIN"])
    fields = ["eps_forward", "pe_forward", "sma50", "sma200"]

    batch = a.watchlist_fundamentals()
    assert batch["pending"] == ["META", "THIN"]  # fetched in the background
    a.market.refresh_fundamentals(["META", "THIN"])
    calls = Counting.calls
    single = a.fundamentals("META")  # quote = the last close: both views price alike
    batch = a.watchlist_fundamentals()
    assert Counting.calls == calls  # the estimate is stored with the row, not asked for on each read
    m, src = batch["metrics"]["META"], batch["sources"]["META"]
    assert m["eps_forward"] == 33.7 and src["eps_forward"] == "estimates"
    assert m["pe_forward"] == pytest.approx(499.0 / 33.7) and src["pe_forward"] == "estimates"
    assert m["sma50"] == pytest.approx(sum(done[-50:]) / 50) and src["sma50"] == f"history through {session}"
    assert m["sma200"] == pytest.approx(sum(done[-200:]) / 200) and src["sma200"] == f"history through {session}"
    assert {f: m[f] for f in fields} == pytest.approx({f: single["metrics"][f] for f in fields})
    # No estimate for THIN: its forward figures stay null and say why, per symbol.
    assert batch["metrics"]["THIN"].get("eps_forward") is None and batch["metrics"]["THIN"].get("pe_forward") is None
    assert batch["errors"]["THIN"]["estimates"] == "Yahoo returned no next-year EPS estimate"
    assert batch["errors"]["THIN"] == a.fundamentals("THIN")["errors"]
    assert batch["errors"]["META"] == {"yahoo": "yahoo: returned no data for META"}

    for out in (a.compare(["META", "THIN"], fields), a.compare(["META", "THIN"], full=True)):
        rows = {r["symbol"]: r for r in out["rows"]}
        assert {f: rows["META"][f] for f in fields} == pytest.approx({f: single["metrics"][f] for f in fields})
        assert "estimates: Yahoo returned no next-year EPS estimate" in out["errors"]["THIN"]
    # Compare names the sources only when a field asked for is still empty.
    assert "META" not in a.compare(["META"], fields)["errors"]

    # Too little history: the 200-day average stays null with the reason, in the batch as on its own.
    a.market.history_provider = _Bars(closes[:120])
    batch = a.symbol_fundamentals(["SHORT"], wait=True)
    assert batch["metrics"]["SHORT"]["sma50"] is not None and batch["metrics"]["SHORT"]["sma200"] is None
    assert "too few for the 200-day average" in batch["errors"]["SHORT"]["history"]


def test_forward_eps_is_the_next_year_consensus_over_yahoos_forward_eps(settings):
    """B-264: Yahoo's `forwardEps` (META 35.56) is another horizon than Research's +1y consensus (33.71),
    and it won whenever Yahoo's summary answered. The +1y estimate now wins in every view, forward P/E
    follows from it; Yahoo's figure is only the fallback, under its own source."""
    from argus.app import Argus
    from argus.providers.base import ProviderError
    from argus.services.market import MarketService

    class Flaky(_Analyst):
        fail = False

        def get_analyst(self, symbol):
            if self.fail:
                raise ProviderError("yahoo: 401 Unauthorized")
            return super().get_analyst(symbol)

    analyst = Flaky({"current": 33.709, "currency": "USD"})
    yahoo = _Fund("yahoo", {"eps_forward": 35.558, "pe_forward": 20.32, "pe_ttm": 25.0})
    a = Argus(settings, market_factory=lambda engine, s: MarketService(
        engine, s, [FakeQuotes("q", {"META": (712.5, 700.0)})], _Bars([712.5] * 10),
        [_Fund("finnhub", {"market_cap": 1.8e12}), yahoo], profile_provider=analyst))
    a.watchlists.add(["META"])
    fields = ["eps_forward", "pe_forward"]

    def views():
        single = a.fundamentals("META", fields)
        batch = a.watchlist_fundamentals()
        row = {r["symbol"]: r for r in a.compare(["META"], fields)["rows"]}["META"]
        return single, batch["metrics"]["META"], batch["sources"]["META"], row

    a.fundamentals("META", refresh=True)
    single, bm, bsrc, row = views()
    for m, src in ((single["metrics"], single["sources"]), (bm, bsrc)):
        assert m["eps_forward"] == 33.709 and src["eps_forward"] == "estimates"
        assert m["pe_forward"] == pytest.approx(712.5 / 33.709) and src["pe_forward"] == "estimates"
    assert row["eps_forward"] == 33.709 and row["pe_forward"] == pytest.approx(712.5 / 33.709)
    assert "estimates" not in single["errors"]

    # The estimate fetch fails on a refresh: the stored estimate stands, not Yahoo's figure.
    analyst.fail = True
    out = a.fundamentals("META", fields, refresh=True)
    assert out["metrics"]["eps_forward"] == 33.709 and out["sources"]["eps_forward"] == "estimates"
    assert out["metrics"]["pe_forward"] == pytest.approx(712.5 / 33.709)

    # No +1y estimate at all: Yahoo's forward EPS and P/E, named as Yahoo's, with the reason.
    analyst.fail, analyst.year = False, None
    out = a.fundamentals("NEW", fields, refresh=True)
    assert out["metrics"] == {"eps_forward": 35.558, "pe_forward": 20.32}
    assert out["sources"] == {"eps_forward": "yahoo", "pe_forward": "yahoo"}
    assert out["errors"]["estimates"] == "Yahoo returned no next-year EPS estimate"


def test_moving_averages_are_the_alerts_not_the_providers_lagging_ones(settings):
    """B-263: Yahoo's fiftyDayAverage/twoHundredDayAverage ran one session behind (SPY 200d 735.88 vs
    736.18 in the close-above-SMA200 alert). Every view now averages Argus's closes through the last
    completed session, the alert's level; the provider's figure is only the fallback."""
    from argus.app import Argus
    from argus.services.market import MarketService

    closes = [100.0 + i for i in range(400)]
    bars = _Bars(closes)
    session, done = bars.through_session()
    lag = {"sma50": sum(done[-51:-1]) / 50, "sma200": sum(done[-201:-1]) / 200}  # one bar behind
    a = Argus(settings, market_factory=lambda engine, s: MarketService(
        engine, s, [FakeQuotes("q", {"SPY": (done[-1], done[-2]), "NEW": (done[-1], done[-2])})], bars,
        [_Fund("yahoo", {"pe_ttm": 25.0} | lag)]))
    a.watchlists.add(["SPY"])
    a.market.refresh_fundamentals(["SPY"])
    want = {"sma50": a.close_vs_sma("SPY", 50)["sma"], "sma200": a.close_vs_sma("SPY", 200)["sma"]}
    assert want == pytest.approx({"sma50": sum(done[-50:]) / 50, "sma200": sum(done[-200:]) / 200})
    assert want["sma200"] != pytest.approx(lag["sma200"])
    single = a.fundamentals("SPY")
    batch = a.watchlist_fundamentals()
    rows = {r["symbol"]: r for r in a.compare(["SPY"], ["sma50", "sma200"])["rows"]}
    for m, src in ((single["metrics"], single["sources"]), (batch["metrics"]["SPY"], batch["sources"]["SPY"]),
                   (rows["SPY"], None)):
        assert {k: m[k] for k in want} == pytest.approx(want)
        if src is not None:
            assert src["sma50"] == src["sma200"] == f"history through {session}"

    # Too short a history for the 200-day average: the provider's figure stays, with its source.
    a.market.history_provider = _Bars(closes[:120])
    out = a.fundamentals("NEW", ["sma50", "sma200"])
    assert out["metrics"]["sma200"] == pytest.approx(lag["sma200"]) and out["sources"]["sma200"] == "yahoo"
    assert out["sources"]["sma50"].startswith("history") and "history" not in out["errors"]

def test_yahoo_empty_summary_is_an_error(monkeypatch):
    from argus.providers.base import ProviderError
    from argus.providers.yahoo import YahooProvider

    y = YahooProvider()
    monkeypatch.setattr(y, "get_info", lambda symbol: {})
    with pytest.raises(ProviderError, match="no data"):
        y.get_metrics("NVDA")
    monkeypatch.setattr(y, "get_info", lambda symbol: {"forwardPE": 8.3, "fiftyDayAverage": 177.9})
    assert y.get_metrics("NVDA")["pe_forward"] == 8.3


def _yahoo_info(monkeypatch, infos, holdings):
    """A YahooProvider on a fake yfinance: `infos` per symbol, and per symbol the fund's (P/E, P/B) as
    Yahoo sends them (an exception is raised)."""
    import pandas as pd

    import argus.providers.yahoo as mod

    class Funds:
        def __init__(self, symbol):
            self.symbol = symbol

        @property
        def equity_holdings(self):
            got = holdings[self.symbol]
            if isinstance(got, Exception):
                raise got
            return pd.DataFrame({"Average": ["Price/Earnings", "Price/Book"], self.symbol: got,
                                 "Category Average": [pd.NA, pd.NA]}).set_index("Average")

    class Ticker:
        def __init__(self, symbol):
            self.info, self.funds_data = infos.get(symbol, {}), Funds(symbol)

    monkeypatch.setattr(mod, "_yf", lambda: type("yf", (), {"Ticker": Ticker}))
    y = mod.YahooProvider()
    y.get_analyst = lambda symbol, refresh=False: {}
    y.get_extended = lambda symbols: {}
    return y


SPY_INFO = {"quoteType": "ETF", "maxAge": 86400, "priceToBook": 1.72, "netExpenseRatio": 0.09, "totalAssets": 7.8e11}
CO_INFO = {"quoteType": "EQUITY", "maxAge": 86400, "priceToBook": 3.3, "trailingEps": 10.4}


@pytest.mark.parametrize("averages, pb", [
    ((0.04498, 0.2045), 1 / 0.2045),  # upside down, as Yahoo sends them
    ((0.0, 0.0), None),               # bonds, gold
    ((22.2, 4.9), None),              # not upside down after all: don't guess
    ((None, 0.2045), None),
])
def test_fund_pb_is_its_holdings_average(monkeypatch, averages, pb):  # B-288
    y = _yahoo_info(monkeypatch, {}, {"SPY": averages})
    assert y.get_fund_pb("SPY") == (pytest.approx(pb) if pb else None)


def test_a_funds_wrong_yahoo_pb_is_never_shown(make_argus, monkeypatch):  # B-288
    infos = {"SPY": SPY_INFO, "GLD": SPY_INFO, "TMUS": CO_INFO}
    y = _yahoo_info(monkeypatch, infos, {"SPY": (0.045, 0.2), "GLD": (0.0, 0.0)})
    a = make_argus([FakeQuotes("q", dict.fromkeys(infos, (100, 99)))], fundamentals=[y])
    a.market.profile_provider = y
    a.watchlists.add(["SPY", "GLD", "TMUS"])
    want = {"SPY": pytest.approx(5), "GLD": None, "TMUS": 3.3}  # the company's is Yahoo's own
    assert {s: a.fundamentals(s)["metrics"]["pb"] for s in want} == want
    assert a.fundamentals("SPY")["sources"]["pb"] == "fund_holdings"
    assert {s: m.get("pb") for s, m in a.watchlist_fundamentals()["metrics"].items()} == want
    assert {i["symbol"]: i["metrics"]["pb"] for i in a.watchlist()["items"]} == want
    for full in (True, False):
        assert {r["symbol"]: r.get("pb") for r in a.compare(list(want), full=full)["rows"]} == want


def _due(a, symbol):
    """The wait after a failure is over: the row's next read may ask again."""
    from argus.db import session_scope
    from argus.models import Fundamental

    with session_scope(a.engine) as s:
        row = s.get(Fundamental, symbol)
        past = (datetime.now(UTC) - timedelta(seconds=1)).isoformat()
        row.sources = row.sources | {"_retry": row.sources["_retry"] | {"at": past}}


def test_a_stored_wrong_fund_pb_does_not_survive_a_yahoo_failure(make_argus, monkeypatch):  # B-288
    from argus.db import session_scope, upsert
    from argus.models import Fundamental

    infos, holdings = {}, {"SPY": RuntimeError("HTTP 401")}
    y = _yahoo_info(monkeypatch, infos, holdings)
    fh = _Fund("finnhub", {"beta": 1.0})
    a = make_argus(fundamentals=[fh, y])
    a.market.profile_provider = y
    with session_scope(a.engine) as s:  # as stored before the fix
        for sym, m in (("SPY", {"pb": 1.72, "expense_ratio_pct": 0.09, "net_assets": 7.8e11}),
                       ("TMUS", {"pb": 3.3, "eps_ttm": 10.4})):
            upsert(s, Fundamental, symbol=sym, as_of=datetime.now(UTC), metrics=m,
                   sources=dict.fromkeys(m, "yahoo") | {"_version": 20})
    stored = a.market.cached_fundamentals(["SPY", "TMUS"])  # read before any refresh
    assert "pb" not in stored["SPY"]["metrics"] and stored["TMUS"]["metrics"]["pb"] == 3.3

    # Yahoo's company data fails, so nothing says SPY is a fund: its other figures stay, the P/B doesn't.
    out = a.fundamentals("SPY", refresh=True)
    assert "yahoo" in out["errors"] and out["metrics"]["expense_ratio_pct"] == 0.09 and out["metrics"]["pb"] is None
    assert a.fundamentals("TMUS", refresh=True)["metrics"]["pb"] == 3.3

    infos["SPY"] = SPY_INFO  # company data back, holdings not: blank, and it says why
    out = a.fundamentals("SPY", refresh=True)
    assert out["metrics"]["pb"] is None and "fund_holdings" in out["errors"]

    holdings["SPY"] = (0.045, 0.2)
    assert a.fundamentals("SPY")["metrics"]["pb"] is None  # not asked again at once, but well within the day
    _due(a, "SPY")
    assert a.fundamentals("SPY")["metrics"]["pb"] == pytest.approx(5)
    holdings["SPY"] = RuntimeError("HTTP 401")  # a good figure outlasts either failure
    assert a.fundamentals("SPY", refresh=True)["metrics"]["pb"] == pytest.approx(5)
    y._info.clear()
    infos["SPY"] = {}
    out = a.fundamentals("SPY", refresh=True)
    assert "yahoo" in out["errors"] and out["metrics"]["pb"] == pytest.approx(5)


# -- B-310: a row some provider failed for is asked for again soon ------------------------------

class _FlakyYahoo:
    """Yahoo's company figures and analyst answers, each of which can fail; counts its requests."""

    name = "yahoo"

    def __init__(self):
        self.metrics: dict | None = {"ps_ttm": 9.0, "eps_forward": 35.0, "pe_forward": 20.0}
        self.trend: dict | None = {"+1y": {"current": 33.69, "currency": "USD"}}  # None: the request failed
        self.calls = 0

    def get_metrics(self, symbol):
        from argus.providers.base import ProviderError

        self.calls += 1
        if self.metrics is None:
            raise ProviderError(f"yahoo: returned no data for {symbol}")
        return self.metrics

    def get_analyst(self, symbol, refresh=False):
        return {"eps_trend": self.trend}

    def get_info(self, symbol, refresh=False):
        return {"quoteType": "EQUITY", "maxAge": 86400}

    def get_statements(self, symbol):
        return {}


def _flaky_argus(settings):
    from argus.app import Argus
    from argus.services.market import MarketService

    y, fh = _FlakyYahoo(), _Fund("finnhub", {"beta": 1.2})
    a = Argus(settings, market_factory=lambda engine, s: MarketService(
        engine, s, [FakeQuotes("q", {"META": (700.0, 690.0)})], _Bars([700.0] * 10), [fh, y], profile_provider=y))
    a.watchlists.add(["META"])
    return a, y, fh


def _wait_s(a, symbol="META"):
    """How long until the stored row may be asked for again."""
    from argus.db import session_scope
    from argus.models import Fundamental

    with session_scope(a.engine) as s:
        return (datetime.fromisoformat(s.get(Fundamental, symbol).sources["_retry"]["at"]) - datetime.now(UTC)).total_seconds()


def test_failed_fundamentals_are_asked_for_again_after_two_minutes(settings):
    a, y, _ = _flaky_argus(settings)
    y.metrics = y.trend = None
    out = a.fundamentals("META")
    assert out["metrics"]["eps_forward"] is None and out["metrics"]["ps_ttm"] is None
    assert set(out["errors"]) >= {"yahoo", "estimates"} and "returned no" not in out["errors"]["estimates"]
    y.metrics, y.trend = {"ps_ttm": 9.0}, {"+1y": {"current": 33.69, "currency": "USD"}}
    assert a.fundamentals("META")["metrics"]["ps_ttm"] is None and y.calls == 1  # not at once
    assert 110 < _wait_s(a) <= 120

    _due(a, "META")
    out = a.fundamentals("META")
    assert out["metrics"]["ps_ttm"] == 9.0 and out["metrics"]["eps_forward"] == 33.69 and y.calls == 2
    assert not {"yahoo", "estimates"} & set(out["errors"])
    # A good row is kept for the day again.
    row = a.market._cached_rows(["META"])["META"]
    assert row["fresh"] and "_retry" not in row["sources"]
    a.fundamentals("META")
    assert y.calls == 2


def test_repeated_failures_wait_longer_each_time(settings):
    a, y, fh = _flaky_argus(settings)
    y.metrics = None
    waits = []
    for calls in range(1, 9):
        for _ in range(3):
            a.fundamentals("META")  # only the first read asks
        assert y.calls == calls
        waits.append(round(_wait_s(a) / 60))
        _due(a, "META")
    assert waits == [2, 4, 8, 16, 32, 60, 60, 60]
    a.fundamentals("META")
    a.fundamentals("META", refresh=True)  # forced before the wait is over: the wait doesn't grow
    assert a.market._cached_rows(["META"])["META"]["sources"]["_retry"]["n"] == 9

    y.metrics = {"ps_ttm": 9.0}
    a.fundamentals("META", refresh=True)
    y.metrics = None
    a.fundamentals("META", refresh=True)
    assert 110 < _wait_s(a) <= 120  # counted afresh after an answer


def test_a_total_outage_keeps_the_row_and_waits_too(settings):
    from argus.providers.base import ProviderError

    a, y, fh = _flaky_argus(settings)
    before = a.fundamentals("META")

    def down(symbol):
        y.calls += 1
        raise ProviderError("down")
    fh.get_metrics, y.get_metrics = down, down
    out = a.fundamentals("META", refresh=True)
    assert out["as_of"] == before["as_of"] and out["metrics"]["eps_forward"] == 33.69
    assert {"yahoo", "finnhub"} <= set(out["errors"])
    calls = y.calls
    a.fundamentals("META")
    assert y.calls == calls and 110 < _wait_s(a) <= 120


def test_the_portfolio_views_retry_a_failed_row_as_soon(settings):
    import time

    a, y, _ = _flaky_argus(settings)
    y.metrics = None
    a.market.refresh_fundamentals(["META"])
    assert a.watchlist_fundamentals()["pending"] == []
    y.metrics = {"ps_ttm": 9.0}
    a._fund_attempted["META"] = time.monotonic() - 125  # the last try, two minutes ago: not the 15 of a symbol without a row
    _due(a, "META")
    assert a.watchlist_fundamentals()["pending"] == ["META"]
    while a.job_running("fundamentals"):
        time.sleep(0.01)
    out = a.watchlist_fundamentals()
    assert out["pending"] == [] and out["metrics"]["META"]["ps_ttm"] == 9.0 and "yahoo" not in out["errors"].get("META", {})


def test_a_failed_estimate_request_uses_researchs(settings):
    a, y, _ = _flaky_argus(settings)
    y.trend = None
    out = a.fundamentals("META")
    assert out["metrics"]["eps_forward"] == 35.0 and out["sources"]["eps_forward"] == "yahoo"  # Yahoo's other figure
    assert "estimates" in out["errors"]

    y.trend = {"+1y": {"current": 33.69, "currency": "USD"}}
    assert a.research("META")["estimates"]["trend"]["+1y"]["current"] == 33.69
    y.trend = None
    for out in (a.fundamentals("META"), a.fundamentals("META", refresh=True)):  # the stored row, and another failure
        assert out["metrics"]["eps_forward"] == 33.69 and out["sources"]["eps_forward"] == "estimates"
        assert out["metrics"]["pe_forward"] == pytest.approx(700 / 33.69) and out["sources"]["pe_forward"] == "estimates"
        assert "estimates" not in out["errors"]
    batch = a.watchlist_fundamentals()
    assert batch["metrics"]["META"]["eps_forward"] == 33.69 and "estimates" not in batch["errors"].get("META", {})
    assert _wait_s(a) <= 120  # still asked for again
    assert y.calls == 2


def test_research_and_fundamentals_racing_for_the_estimate(settings):
    """META on 12-31: Research got the estimate while the fundamentals it fetched alongside didn't."""
    a, y, _ = _flaky_argus(settings)
    good = y.trend  # only Research says whether to refresh
    y.get_analyst = lambda symbol, refresh=None: {"eps_trend": None if refresh is None else good}
    a._build_research("META")
    out = a.fundamentals("META")
    assert out["metrics"]["eps_forward"] == 33.69 and "estimates" not in out["errors"]


def test_an_old_research_estimate_is_not_used(settings):
    import time

    from argus.services.market import HELD_ESTIMATE_MAX_AGE_S

    a, y, _ = _flaky_argus(settings)
    y.trend = None
    a.fundamentals("META")
    a.market._held_estimates["META"] = (time.monotonic() - HELD_ESTIMATE_MAX_AGE_S - 1, 33.69)
    assert a.fundamentals("META")["sources"]["eps_forward"] == "yahoo"


@pytest.mark.parametrize("trend, fund, why", [
    ({}, False, "Yahoo returned no next-year EPS estimate"),  # uncovered: Yahoo's periods without figures
    ({"+1y": {"current": 80.0, "currency": "TWD"}}, False, "next-year EPS estimate is in TWD, not USD"),
    (None, True, "Yahoo returned no next-year EPS estimate"),  # a fund has none to ask for
])
def test_no_estimate_is_an_answer_kept_for_the_day(settings, trend, fund, why):
    a, y, _ = _flaky_argus(settings)
    a.fundamentals("META")  # an estimate from when it was covered
    y.trend, y.metrics = trend, {"ps_ttm": 9.0, "_fund": fund}
    out = a.fundamentals("META", refresh=True)
    assert out["errors"]["estimates"] == why
    assert out["metrics"]["eps_forward"] is None
    row = a.market._cached_rows(["META"])["META"]
    assert row["fresh"] and "_retry" not in row["sources"]


def test_annual_income_is_the_reports_not_a_later_proxys(monkeypatch):
    """B-316: WDC's proxy tags its income from continuing operations as the year's NetIncomeLoss."""
    from argus.providers.sec_edgar import SecEdgarProvider

    year = {"start": "2024-06-29", "end": "2025-06-27"}
    rows = [year | {"val": 1889.0, "form": "10-K", "filed": "2026-08-14"}, year | {"val": 1643.0, "form": "DEF 14A", "filed": "2026-10-05"}]
    sec = SecEdgarProvider("test")
    monkeypatch.setattr(sec, "_fetch_json", lambda *a: {"facts": {"us-gaap": {"NetIncomeLoss": {"units": {"USD": rows}}}}})
    assert sec.annual_income_for(1, "2025-06-27") == 1889 and sec.annual_income_for(1, "2024-06-28") is None
