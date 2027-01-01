from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace

import pytest

from argus.providers.base import Bar, ProviderError, SymbolInfo
from argus.services import screener as sc

TICKERS = [{"cik": 1, "ticker": "AAA", "name": "Alpha"}, {"cik": 1, "ticker": "AAA-B", "name": "Alpha"},
           {"cik": 2, "ticker": "BBB", "name": "Beta"}, {"cik": 3, "ticker": "CCC", "name": "Gamma"},
           {"cik": 4, "ticker": "DDD", "name": "No data"}]
ANNUAL = {"revenue": {1: 1000.0, 2: 500.0, 3: 10.0}, "net_income": {1: 200.0, 2: -50.0, 3: 900.0},
          "operating_income": {1: 250.0}, "gross_profit": {1: 600.0}, "cfo": {1: 300.0}, "capex": {1: 100.0}}
PRIOR = {"revenue": {1: 800.0, 2: 500.0}, "net_income": {1: 100.0}}
INSTANT = {"assets": {1: 2000.0}, "liabilities": {1: 1000.0}, "equity": {1: 1000.0, 2: -5.0},
           "current_assets": {1: 600.0}, "current_liabilities": {1: 300.0}, "cash": {}, "long_term_debt": {}}


def _rows():
    rows = sc.build_rows(TICKERS, ANNUAL, PRIOR, INSTANT)
    quotes = {"AAA": {"price": 50.0, "market_cap": 4000.0, "exchange": "NYSE", "exchange_code": "NYQ", "quote_type": "EQUITY"},
              "BBB": {"price": 5.0, "market_cap": 1000.0, "exchange": "Other OTC", "exchange_code": "PNK", "quote_type": "EQUITY"},
              "CCC": {"price": 9.0, "market_cap": 900.0, "exchange": "NasdaqGS", "exchange_code": "NMS", "quote_type": "EQUITY"}}
    return sc.add_prices(rows, quotes)


def test_build_rows_derives_ratios_one_row_per_company():
    rows = {r["symbol"]: r for r in _rows()}
    assert set(rows) == {"AAA", "BBB", "CCC"}  # one per CIK (first ticker); DDD has no figures
    a = rows["AAA"]
    assert a["revenue_growth_pct"] == pytest.approx(25) and a["earnings_growth_pct"] == pytest.approx(100)
    assert (a["gross_margin_pct"], a["net_margin_pct"], a["fcf_margin_pct"]) == pytest.approx((60, 20, 20))
    assert (a["roe_pct"], a["roa_pct"], a["debt_to_equity"], a["current_ratio"]) == pytest.approx((20, 10, 1, 2))
    assert (a["pe"], a["ps"], a["pb"], a["fcf_yield_pct"]) == pytest.approx((20, 4, 4, 5))
    b = rows["BBB"]
    assert b["pe"] is None and b["roe_pct"] is None and b["pb"] is None  # a loss, negative equity
    c = rows["CCC"]
    assert c["revenue_unreliable"] and c["net_margin_pct"] is None and c["ps"] is None  # profit 90x revenue


def test_build_rows_rejects_net_income_in_thousands():
    # Proxy pay-versus-performance tables tag net income in thousands as dollars, and SEC frames
    # serve the latest filing: LOAR-like 72,146 on $496M revenue, ESTC-like prior year = this year / 1000.
    tickers = [{"cik": 1, "ticker": "LOAR", "name": "Loar"}, {"cik": 2, "ticker": "ESTC", "name": "Elastic"}]
    annual = {"revenue": {1: 496_283_000.0, 2: 1_739_331_000.0}, "net_income": {1: 72_146.0, 2: 367_766_000.0}}
    prior = {"revenue": {1: 402_819_000.0, 2: 1_483_296_000.0}, "net_income": {1: 22_231.0, 2: 367_766.0}}
    rows = {r["symbol"]: r for r in sc.add_prices(sc.build_rows(tickers, annual, prior, {}), {
        "LOAR": {"market_cap": 5.9e9, "quote_type": "EQUITY"}, "ESTC": {"market_cap": 1e10, "quote_type": "EQUITY"}})}
    loar, estc = rows["LOAR"], rows["ESTC"]
    assert loar["net_income"] is None and loar["pe"] is None and loar["net_margin_pct"] is None
    assert loar["revenue"] == 496_283_000.0 and loar["ps"] == pytest.approx(5.9e9 / 496_283_000)
    assert estc["net_income"] == 367_766_000.0 and estc["pe"] == pytest.approx(1e10 / 367_766_000)
    assert estc["net_income_prev"] is None and estc["earnings_growth_pct"] is None


def test_net_income_without_revenue_is_checked_against_eps_and_balance_sheet():
    """B-047: with no revenue for B-005's check, net income 1000x off either way got through (RCMT's
    $16.3B on a $228M market cap, BANR's $195,382 at a $2.5B bank). EPS x diluted shares rescales it,
    the balance sheet bounds it, and a proxy's net loss shown as a positive amount takes EPS's sign."""
    names = ["RCMT", "BANR", "MDLN", "REAL", "CYTK", "PLRX", "DYN", "ENLV", "GOOD"]
    tickers = [{"cik": i, "ticker": s, "name": s} for i, s in enumerate(names, 1)]
    annual = {"net_income": {1: 16_334_000_000.0, 2: 195_382.0, 3: 1_157_000_000_000.0, 4: 41_799_000_000.0,
                             5: -785_000_000.0, 6: 149_300_000.0, 7: -446.2, 8: 1_235_528_000.0, 9: 1_075_000_000.0},
              "eps_diluted": {1: 2.14, 2: 5.64, 3: -0.01, 4: -0.70, 5: -6.54, 6: -2.43, 7: -1.9, 8: 25.48, 9: 2.35},
              # CYTK-like: shares tagged in thousands, so EPS x shares alone would shrink a genuine loss 1000x
              "diluted_shares": {1: 7_635_740.0, 2: 34_656_802.0, 3: 810e6, 4: 116_512_265.0, 5: 120_000.0,
                                 6: 61_366_887.0, 7: 100e6, 8: 48_498_891.0, 9: 457e6}}
    prior = {"net_income": {1: 13_327_000_000.0, 2: 168_898.0}, "eps_diluted": {1: 1.75, 2: 4.90},
             "diluted_shares": {1: 7_600_000.0, 2: 34_500_000.0}}
    instant = {"assets": {1: 133e6, 2: 18e9, 3: 40e9, 4: 404e6, 5: 1.3e9, 6: 170e6, 7: 1.2e9, 9: 25e9},
               "equity": {1: 53e6, 2: 2.13e9, 3: 11.8e9, 4: -354e6, 5: 500e6, 6: 127e6, 7: 930e6, 9: 3.9e9}}
    caps = {"RCMT": 228e6, "BANR": 2.55e9, "MDLN": 52e9, "REAL": 1.4e9, "CYTK": 8e9, "PLRX": 39e6, "DYN": 3.3e9,
            "ENLV": 2.2e6, "GOOD": 34.6e9}
    rows = {r["symbol"]: r for r in sc.add_prices(sc.build_rows(tickers, annual, prior, instant),
                                                  {s: {"market_cap": c, "quote_type": "EQUITY"} for s, c in caps.items()})}
    rcmt, banr = rows["RCMT"], rows["BANR"]
    assert (rcmt["net_income"], rcmt["net_income_prev"]) == pytest.approx((16_334_000, 13_327_000))  # too large
    assert rcmt["pe"] == pytest.approx(228e6 / 16_334_000) and rcmt["roe_pct"] == pytest.approx(16_334_000 / 53e6 * 100)
    assert (banr["net_income"], banr["net_income_prev"]) == pytest.approx((195_382_000, 168_898_000))  # too small
    assert banr["pe"] == pytest.approx(2.55e9 / 195_382_000)
    mdln = rows["MDLN"]  # 29x its assets and EPS can't explain it: dropped
    assert mdln["net_income"] is None and mdln["pe"] is None and mdln["roe_pct"] is None
    assert rows["REAL"]["net_income"] == pytest.approx(-41_799_000) and rows["REAL"]["pe"] is None
    assert rows["CYTK"]["net_income"] == -785_000_000.0
    assert rows["PLRX"]["net_income"] == -149_300_000.0 and rows["PLRX"]["pe"] is None
    assert rows["DYN"]["net_income"] is None  # -$446 at a $1.2B company, no EPS to rescale by
    # EPS matches and there's no balance sheet, but a profit 560x the market cap gets no P/E
    assert rows["ENLV"]["net_income"] == 1_235_528_000.0 and rows["ENLV"]["pe"] is None
    good = rows["GOOD"]
    assert good["net_income"] == 1_075_000_000.0 and good["pe"] == pytest.approx(34.6e9 / 1.075e9)


def test_ttm_net_income_without_revenue_is_checked_too():
    # RCMT-like: the year is rescaled before TTM adds the quarters since; a TTM anchored on a later
    # fiscal year with the same 1000x figure is rescaled on its own.
    tickers = [{"cik": 1, "ticker": "RCMT", "name": "RCM"}, {"cik": 2, "ticker": "NXT", "name": "Next"}]
    annual = {"net_income": {1: 16_334_000_000.0, 2: 10e6}, "eps_diluted": {1: 2.14, 2: 1.0},
              "diluted_shares": {1: 7_635_740.0, 2: 10e6}}
    instant = {"assets": {1: 133e6, 2: 50e6}, "equity": {1: 53e6, 2: 20e6}}
    quarters = {1: {"period": "CY2026Q3", "revenue": 70e6, "net_income_delta": 1_231_000.0, "eps_diluted_delta": 0.23},
                2: {"period": "CY2026Q3", "revenue": 30e6, "net_income_delta": 1e6, "eps_diluted_delta": 0.1,
                    "ttm_base": {"revenue": None, "operating_income": None, "net_income": 12e9, "eps_diluted": 1.2}}}
    rows = {r["symbol"]: r for r in sc.build_rows(tickers, annual, {}, instant, quarters, 2025)}
    assert rows["RCMT"]["net_income_ttm"] == pytest.approx(17_565_000)
    assert rows["NXT"]["net_income_ttm"] == pytest.approx(12_001_000)


def test_screen_filters_sorts_and_skips_otc():
    rows = _rows()
    r = sc.screen(rows, {"market_cap": [500, None]}, sort="market_cap")
    assert [x["symbol"] for x in r["rows"]] == ["AAA", "CCC"]  # BBB is OTC
    assert [x["symbol"] for x in sc.screen(rows, {}, include_otc=True, sort="market_cap", descending=False)["rows"]] == ["CCC", "BBB", "AAA"]
    # BBB (a loss) has no P/E and drops out; CCC's P/E stands even though its revenue is unreliable
    assert {x["symbol"] for x in sc.screen(rows, {"pe": [None, 25]}, include_otc=True)["rows"]} == {"AAA", "CCC"}
    with pytest.raises(ValueError):
        sc.screen(rows, {"nope": [1, 2]})


def test_screen_says_when_rows_are_truncated_and_pages_with_offset():
    rows = _rows()
    first = sc.screen(rows, {}, include_otc=True, limit=2)
    assert (first["matches"], first["offset"], first["limit"], first["truncated"]) == (3, 0, 2, True)
    assert [x["symbol"] for x in first["rows"]] == ["AAA", "BBB"]
    rest = sc.screen(rows, {}, include_otc=True, limit=2, offset=2)
    assert [x["symbol"] for x in rest["rows"]] == ["CCC"] and rest["offset"] == 2 and rest["truncated"]
    assert sc.screen(rows, {}, include_otc=True, limit=3)["truncated"] is False
    assert sc.screen(rows, {}, include_otc=True, offset=9)["rows"] == []


def test_screen_symbols_find_dash_share_classes_from_a_dot():
    tickers = [{"cik": 1, "ticker": "BRK-B", "name": "Berkshire"}, {"cik": 2, "ticker": "AAA", "name": "Alpha"}]
    rows = sc.add_prices(sc.build_rows(tickers, {"revenue": {1: 100.0, 2: 50.0}}, {}, {}),
                         {"BRK-B": {"market_cap": 1e12, "quote_type": "EQUITY"}, "AAA": {"market_cap": 1e9, "quote_type": "EQUITY"}})
    for q in ("BRK.B", "brk-b", "BRK/B"):
        r = sc.screen(rows, {}, symbols=[q, "NOPE"])
        assert [x["symbol"] for x in r["rows"]] == ["BRK-B"] and r["symbols_not_matched"] == ["NOPE"]
    assert "symbols_not_matched" not in sc.screen(rows, {})


# Quarterly frames for an INCY-like company (cik 1): FY2025 looked great, the latest quarter swung to a
# loss. Revenue in quarters 1-3 of 2026 and 2025 (and nothing for Q4: few companies file one).
Q_FRAMES = {
    "revenue": {"CY2026Q3": {1: 300.0, 2: 90.0}, "CY2026Q2": {1: 280.0, 2: 85.0, 3: 50.0}, "CY2026Q1": {1: 260.0, 2: 80.0},
                "CY2025Q3": {1: 250.0}, "CY2025Q2": {1: 240.0, 3: 40.0}, "CY2025Q1": {1: 230.0}},
    "operating_income": {"CY2026Q3": {1: -200.0}, "CY2026Q2": {1: 60.0}, "CY2026Q1": {1: 50.0},
                         "CY2025Q3": {1: 70.0}, "CY2025Q2": {1: 70.0}, "CY2025Q1": {1: 60.0}},
    "net_income": {"CY2026Q3": {1: -180.0}, "CY2026Q2": {1: 50.0}, "CY2026Q1": {1: 40.0},
                   "CY2025Q3": {1: 60.0}, "CY2025Q2": {1: 55.0}, "CY2025Q1": {1: 45.0}},
}
RECENT = ["CY2026Q3", "CY2026Q2", "CY2026Q1"]


def test_latest_quarter_growth_and_ttm_labelled():
    latest = sc.latest_quarters(Q_FRAMES, RECENT, 2025)
    assert latest[1]["period"] == "CY2026Q3" and latest[3]["period"] == "CY2026Q2"  # 3 hasn't filed Q3 yet
    rows = sc.add_prices(sc.build_rows(TICKERS, ANNUAL, PRIOR, INSTANT, latest, 2025, {1: "2025-12-31"}),
                         {"AAA": {"market_cap": 4000.0, "quote_type": "EQUITY"}})
    a = next(r for r in rows if r["symbol"] == "AAA")
    assert (a["fiscal_year"], a["fiscal_year_end"], a["latest_quarter"], a["ttm_through"]) == (2025, "2025-12-31", "Q3 2026", "Q3 2026")
    assert a["revenue_growth_q_yoy_pct"] == pytest.approx(20)  # 300 vs 250
    # TTM = FY2025 + Q1-Q3 2026 - Q1-Q3 2025: revenue 1000 + 840 - 720, op income 250 - 90 - 200, net income 200 - 90 - 160
    assert a["revenue_ttm"] == pytest.approx(1120) and a["net_income_ttm"] == pytest.approx(-50)
    assert a["operating_margin_ttm_pct"] == pytest.approx(-40 / 1120 * 100)
    assert a["pe"] == pytest.approx(20) and a["pe_ttm"] is None and a["roe_ttm_pct"] == pytest.approx(-5)
    c = next(r for r in rows if r["symbol"] == "CCC")
    # Gamma's revenue is unreliable (no TTM), and it has no year-ago quarter; Beta had no Q3 2025
    assert c["latest_quarter"] == "Q2 2026" and c["revenue_growth_q_yoy_pct"] == pytest.approx(25) and c["revenue_ttm"] is None
    b = next(r for r in sc.build_rows(TICKERS, ANNUAL, PRIOR, INSTANT, latest, 2025) if r["symbol"] == "BBB")
    assert b["latest_quarter"] == "Q3 2026" and b["revenue_growth_q_yoy_pct"] is None and b["ttm_through"] is None
    # A filter on the latest quarter: the screen drops rows without one
    assert [r["symbol"] for r in sc.screen(rows, {"revenue_growth_q_yoy_pct": [None, 22]}, today=TODAY)["rows"]] == ["AAA"]


TODAY = date(2026, 11, 18)


def test_a_stale_latest_quarter_is_flagged_and_fails_quarter_filters():
    # D's case: SEC's frames still end at Q1 2026 in November, though its Q2 and Q3 10-Qs are filed.
    # EEE (cik 5) has AAA's Q1 figures only; AAA's Q3 is a fiscal quarter ending 27 Sep.
    frames = {k: {p: v | ({5: v[1]} if p in ("CY2026Q1", "CY2025Q1") else {}) for p, v in by_p.items()}
              for k, by_p in Q_FRAMES.items()}
    tickers = [TICKERS[0], {"cik": 5, "ticker": "EEE", "name": "Stale"}]
    annual = {k: v | {5: v[1]} for k, v in ANNUAL.items()}
    latest = sc.latest_quarters(frames, RECENT, 2025, ends={"CY2026Q3": {1: "2026-09-27"}})
    quotes = {s: {"market_cap": 4000.0, "quote_type": "EQUITY"} for s in ("AAA", "EEE")}
    rows = sc.add_prices(sc.build_rows(tickers, annual, PRIOR | {"revenue": PRIOR["revenue"] | {5: 800.0}},
                                       INSTANT, latest, 2025), quotes)
    assert [(r["symbol"], r["latest_quarter"], r["quarter_end"]) for r in rows] == [
        ("AAA", "Q3 2026", "2026-09-27"), ("EEE", "Q1 2026", "2026-03-31")]
    assert next(r for r in rows if r["symbol"] == "EEE")["revenue_growth_q_yoy_pct"] == pytest.approx(260 / 230 * 100 - 100)
    hits = sc.screen(rows, {"revenue_growth_q_yoy_pct": [10, None]}, today=TODAY)["rows"]
    assert [(r["symbol"], r["quarter_stale"]) for r in hits] == [("AAA", False)]  # 13% growth, 7 months old: out
    every = {r["symbol"]: r for r in sc.screen(rows, {}, today=TODAY)["rows"]}
    eee = every["EEE"]
    assert eee["quarter_stale"] and eee["latest_quarter"] == "Q1 2026" and eee["pe"] == pytest.approx(20)  # FY figures stay
    assert all(eee[f] is None for f in sc.QUARTER_FIGURES)
    assert (eee["revenue_q"], eee["revenue_q_prev"], eee["ttm_through"]) == (None, None, None)  # B-184
    assert eee["revenue"] is not None and eee["revenue_growth_pct"] is not None  # FY figures stay
    aaa = every["AAA"]
    assert aaa["revenue_q"] is not None and aaa["revenue_q_prev"] is not None and aaa["ttm_through"] == "Q3 2026"
    # A filter on the latest quarter's revenue passes the current row only
    assert [r["symbol"] for r in sc.screen(rows, {"revenue_q": [1, None]}, today=TODAY)["rows"]] == ["AAA"]
    assert [r["symbol"] for r in sc.screen(rows, {"revenue_q": [1, None]}, today=date(2026, 7, 31))["rows"]] == ["AAA", "EEE"]
    assert not sc.screen(rows, {"operating_margin_ttm_pct": [None, None]}, today=TODAY)["rows"][1:]  # only AAA has TTM
    # The same row with its quarter still current (four months after it ended) passes.
    assert [r["symbol"] for r in sc.screen(rows, {"revenue_growth_q_yoy_pct": [10, None]}, today=date(2026, 7, 31))["rows"]] == ["AAA", "EEE"]


def test_ttm_is_the_year_when_the_latest_quarter_closes_it():
    frames = {"revenue": {"CY2025Q4": {1: 300.0}, "CY2024Q4": {1: 200.0}}}
    latest = sc.latest_quarters(frames, ["CY2025Q4", "CY2025Q3", "CY2025Q2"], 2025)
    a = sc.build_rows(TICKERS[:1], ANNUAL, PRIOR, INSTANT, latest, 2025)[0]
    assert a["revenue_growth_q_yoy_pct"] == pytest.approx(50) and a["revenue_ttm"] == 1000.0 and a["net_income_ttm"] == 200.0
    # A laggard whose newest quarter is still in the fiscal year gets growth but no TTM
    stale = sc.latest_quarters({"revenue": {"CY2025Q2": {1: 300.0}}}, ["CY2026Q1", "CY2025Q4", "CY2025Q3", "CY2025Q2"], 2025)
    assert sc.build_rows(TICKERS[:1], ANNUAL, PRIOR, INSTANT, stale, 2025)[0]["revenue_ttm"] is None


def test_ttm_counts_quarters_since_a_non_december_fiscal_year_closed():
    assert sc._closing_quarter("2026-02-01", 2025) == (2025, 4) and sc._closing_quarter("2026-02-28", 2025) == (2026, 1)
    assert sc._closing_quarter("2026-06-27", 2025) == (2026, 2) and sc._closing_quarter(None, 2025) == (2025, 4)
    # A fiscal year to March 2026 already holds CY2026Q1: TTM to Q3 2026 adds only Q2 and Q3 (less 2025's)
    latest = sc.latest_quarters(Q_FRAMES, RECENT, 2025, {1: "2026-03-31"})
    a = sc.build_rows(TICKERS[:1], ANNUAL, PRIOR, INSTANT, latest, 2025)[0]
    assert a["revenue_ttm"] == pytest.approx(1000 + 580 - 490) and a["net_income_ttm"] == pytest.approx(200 - 130 - 115)
    # One to June 2026 adds Q3 alone; one to June 2025 would need five quarters, more than were fetched
    june = sc.latest_quarters(Q_FRAMES, RECENT, 2025, {1: "2026-06-27"})
    assert sc.build_rows(TICKERS[:1], ANNUAL, PRIOR, INSTANT, june, 2025)[0]["revenue_ttm"] == pytest.approx(1050)
    old = sc.latest_quarters(Q_FRAMES, RECENT, 2025, {1: "2025-06-30"})
    assert sc.build_rows(TICKERS[:1], ANNUAL, PRIOR, INSTANT, old, 2025)[0]["revenue_ttm"] is None


def test_a_year_smaller_than_its_quarters_is_dropped_with_its_ttm():
    # FIX: a Q1 2026 10-Q tagged Q1 2025's revenue (and operating income) as calendar 2025's, and SEC's
    # CY2025 frame serves it. FY revenue 230 < Q3 2025's 250: no FY revenue, margins, P/S or TTM.
    annual = {"revenue": {1: 230.0}, "net_income": {1: 200.0}, "operating_income": {1: 60.0}, "gross_profit": {1: 90.0}}
    latest = sc.latest_quarters(Q_FRAMES, RECENT, 2025)
    a = sc.add_prices(sc.build_rows(TICKERS[:1], annual, PRIOR, INSTANT, latest, 2025),
                      {"AAA": {"market_cap": 4000.0, "quote_type": "EQUITY"}})[0]
    assert a["revenue_unreliable"] and a["revenue"] is None and a["ps"] is None
    assert a["net_margin_pct"] is None and a["gross_margin_pct"] is None and a["revenue_ttm"] is None
    assert a["operating_margin_ttm_pct"] is None
    # TTM below its newest quarter (a year short of a quarter's worth, mixed tags): flagged, no TTM
    short = {"revenue": {1: 255.0}, "net_income": {1: 200.0}}
    frames = {"revenue": {"CY2026Q3": {1: 300.0}, "CY2026Q2": {1: 100.0}, "CY2026Q1": {1: 100.0},
                          "CY2025Q3": {1: 250.0}, "CY2025Q2": {1: 250.0}, "CY2025Q1": {1: 250.0}}}
    b = sc.build_rows(TICKERS[:1], short, PRIOR, INSTANT, sc.latest_quarters(frames, RECENT, 2025), 2025)[0]
    assert b["revenue"] == 255.0 and b["revenue_unreliable"] and b["revenue_ttm"] is None and b["net_income_ttm"] is None
    # The healthy case is untouched
    ok = sc.build_rows(TICKERS[:1], ANNUAL, PRIOR, INSTANT, latest, 2025)[0]
    assert not ok["revenue_unreliable"] and ok["revenue_ttm"] == pytest.approx(1120)


class _FakeSec:
    def __init__(self):
        self.periods = set()

    def company_tickers(self):
        return TICKERS[:1]

    def frame(self, concept, unit, period):
        self.periods.add(period)
        if period == "CY2025":
            vals = {"Revenues": 1000.0, "NetIncomeLoss": 200.0, "OperatingIncomeLoss": 250.0}
            return {1: {"val": vals[concept], "end": "2025-12-31"}} if concept in vals else {}
        concept_key = {"Revenues": "revenue", "OperatingIncomeLoss": "operating_income", "NetIncomeLoss": "net_income"}.get(concept)
        v = Q_FRAMES.get(concept_key, {}).get(period, {}).get(1)
        end = "2026-09-27" if (concept, period) == ("Revenues", "CY2026Q3") else None  # a fiscal quarter
        return {1: {"val": v, "end": end}} if v is not None else {}


class _FakeYahoo:
    def market_caps(self, symbols):
        return {"AAA": {"price": 10.0, "market_cap": 4000.0, "quote_type": "EQUITY"}}, set()


def test_net_income_is_the_parents_share():
    def f(vals, accn="10-K"):
        return {cik: {"val": v, "accn": accn} for cik, v in vals.items()}
    # 1: a proxy's consolidated figure; 2: genuine; 3: no NCI; 6: consolidated but tagged so in the 10-K itself
    ni = f({2: 500.0, 3: 90.0, 6: 80.0}) | f({1: 6794.0}, "DEF 14A")
    pl = f({1: 6794.0, 2: 560.0, 3: 90.0, 4: 70.0, 5: 40.0, 6: 80.0})  # 4, 5: only ProfitLoss
    nci = f({1: 1464.0, 2: 60.0, 5: 4.0, 6: 10.0})
    assert sc.attributable_income(ni, pl, nci) == {1: 5330.0, 2: 500.0, 3: 90.0, 4: 70.0, 5: 36.0, 6: 80.0}
    assert sc.attributable_income(ni, {}, {}) == {1: 6794.0, 2: 500.0, 3: 90.0, 6: 80.0}


def test_nci_kept_when_the_minoritys_units_are_in_diluted_shares():
    """B-188: QSR's NCI (exchangeable partnership units) is in its diluted share count, so diluted EPS is
    on consolidated income and P/E needs it; LNG's (Cheniere Partners) is not, so its parent's share stays."""
    def f(vals, accn="10-K"):
        return {cik: {"val": v, "accn": accn} for cik, v in vals.items()}
    # 1: LNG-like, proxy NetIncomeLoss; 2: QSR-like, proxy NetIncomeLoss; 3: QSR-like quarter, only ProfitLoss;
    # 4: LNG-like quarter, only ProfitLoss; 5: QSR-like but no EPS frames (falls back to B-185's rule);
    # 6: a tiny NCI that EPS's cent rounding can't resolve; 7: diluted income between the two (preferred dividends)
    ni = f({1: 6794.0, 2: 1075.0, 5: 1075.0}, "DEF 14A")
    pl = f({1: 6794.0, 2: 1075.0, 3: 704.0, 4: 1486.0, 5: 1075.0, 6: 802.0, 7: 100.0})
    nci = f({1: 1464.0, 2: 299.0, 3: 162.0, 4: 316.0, 5: 299.0, 6: 2.0, 7: 20.0})
    eps = f({1: 24.13, 2: 2.35, 3: 1.54, 4: 5.65, 6: 1.5, 7: 0.9})
    shares = f({1: 220.3, 2: 457.0, 3: 457.0, 4: 206.9, 6: 535.0, 7: 100.0})
    assert sc.attributable_income(ni, pl, nci, eps, shares) == {
        1: 5330.0, 2: 1075.0, 3: 704.0, 4: 1170.0, 5: 776.0, 6: 800.0, 7: 80.0}


def test_build_uses_attributable_net_income(tmp_path):
    from datetime import date

    class Sec(_FakeSec):
        def frame(self, concept, unit, period):
            if period == "CY2025" and concept in ("NetIncomeLoss", "ProfitLoss"):  # consolidated, NetIncomeLoss from a proxy
                return {1: {"val": 240.0, "end": "2025-12-31", "accn": "proxy" if concept == "NetIncomeLoss" else "10-K"}}
            if period == "CY2025" and concept == "NetIncomeLossAttributableToNoncontrollingInterest":
                return {1: {"val": 40.0, "end": "2025-12-31"}}
            return super().frame(concept, unit, period)

    svc = sc.ScreenerService(tmp_path, Sec(), _FakeYahoo())
    svc.build(today=date(2026, 11, 17))
    row = svc.load()["rows"][0]
    assert row["net_income"] == 200.0 and row["pe"] == pytest.approx(20)


def test_build_reads_capex_under_either_tag_and_never_calls_ocf_fcf(tmp_path):
    """B-262: PNW tags capex as PaymentsToAcquireProductiveAssets, which the screener didn't read, so its FCF
    was its operating cash flow (15% FCF yield on negative FCF). Capex now comes from the statements' tags,
    and without capex there is no FCF."""
    def sec(capex: dict):
        class Sec(_FakeSec):
            def frame(self, concept, unit, period):
                if period == "CY2025" and concept == "NetCashProvidedByUsedInOperatingActivities":
                    return {1: {"val": 1805.0, "end": "2025-12-31"}}
                if period == "CY2025" and concept in capex:
                    return {1: {"val": capex[concept], "end": "2025-12-31"}}
                return super().frame(concept, unit, period)
        return Sec()

    def row(capex):
        svc = sc.ScreenerService(tmp_path, sec(capex), _FakeYahoo())
        svc.build(today=date(2026, 11, 17))
        return svc.load()["rows"][0]

    pnw = row({"PaymentsToAcquireProductiveAssets": 2624.0})
    assert pnw["fcf"] == pytest.approx(-819.0)
    assert pnw["fcf_margin_pct"] == pytest.approx(-81.9) and pnw["fcf_yield_pct"] == pytest.approx(-819 / 4000 * 100)
    both = row({"PaymentsToAcquirePropertyPlantAndEquipment": 2000.0, "PaymentsToAcquireProductiveAssets": 2624.0})
    assert both["fcf"] == pytest.approx(-195.0)  # the PP&E tag first, as before
    none = row({})
    assert none["fcf"] is None and none["fcf_margin_pct"] is None and none["fcf_yield_pct"] is None


def test_build_rows_leaves_fcf_blank_without_capex():
    rows = sc.add_prices(sc.build_rows(TICKERS[:1], ANNUAL | {"capex": {}}, PRIOR, INSTANT),
                         {"AAA": {"price": 50.0, "market_cap": 4000.0, "quote_type": "EQUITY"}})
    assert rows[0]["fcf"] is None and rows[0]["fcf_margin_pct"] is None and rows[0]["fcf_yield_pct"] is None


def test_build_keeps_consolidated_income_when_diluted_eps_does(tmp_path):
    from datetime import date

    class Sec(_FakeSec):
        def frame(self, concept, unit, period):
            if period == "CY2025" and concept in ("NetIncomeLoss", "ProfitLoss"):
                return {1: {"val": 240.0, "end": "2025-12-31", "accn": "proxy" if concept == "NetIncomeLoss" else "10-K"}}
            if period == "CY2025" and concept == "NetIncomeLossAttributableToNoncontrollingInterest":
                return {1: {"val": 40.0, "end": "2025-12-31"}}
            if period == "CY2025" and (concept, unit) == ("EarningsPerShareDiluted", "USD-per-shares"):
                return {1: {"val": 0.6, "end": "2025-12-31"}}  # x 400 shares = 240: the minority is in the count
            if period == "CY2025" and (concept, unit) == ("WeightedAverageNumberOfDilutedSharesOutstanding", "shares"):
                return {1: {"val": 400.0, "end": "2025-12-31"}}
            return super().frame(concept, unit, period)

    svc = sc.ScreenerService(tmp_path, Sec(), _FakeYahoo())
    svc.build(today=date(2026, 11, 17))
    row = svc.load()["rows"][0]
    assert row["net_income"] == 240.0 and row["pe"] == pytest.approx(4000 / 240)


# ESRT-like (B-192): a REIT whose operating partnership's units are in diluted shares, so diluted EPS is
# on consolidated income less a preferred dividend; $M and M shares. Only Q2 2026's EPS is close enough to
# ProfitLoss to tell; the year has no NCI frame. TTM 72.98 + (2.995 - 39.554 + 5.895) - (15.778 + 11.385 + 13.645).
ESRT = {"ProfitLoss": {"CY2025": 72.98, "CY2025Q1": 15.778, "CY2025Q2": 11.385, "CY2025Q3": 13.645,
                       "CY2026Q1": 2.995, "CY2026Q2": -39.554, "CY2026Q3": 5.895},
        "NetIncomeLossAttributableToNoncontrollingInterest": {"CY2025Q1": 5.508, "CY2025Q2": 3.815, "CY2025Q3": 4.61,
                                                               "CY2026Q1": 0.71, "CY2026Q2": -14.782, "CY2026Q3": 1.763},
        "EarningsPerShareDiluted": {"CY2025": 0.25, "CY2025Q1": 0.05, "CY2025Q2": 0.04, "CY2025Q3": 0.05,
                                    "CY2026Q1": 0.01, "CY2026Q2": -0.15, "CY2026Q3": 0.02},
        "WeightedAverageNumberOfDilutedSharesOutstanding": {"CY2025": 270.04, "CY2025Q1": 269.529, "CY2025Q2": 269.951,
                                                            "CY2025Q3": 270.357, "CY2026Q1": 269.348, "CY2026Q2": 268.947,
                                                            "CY2026Q3": 270.115}}


def test_ttm_income_on_one_basis_and_no_pe_on_a_ttm_loss_per_share(tmp_path):
    from datetime import date

    class Sec(_FakeSec):
        def frame(self, concept, unit, period):
            if concept == "NetIncomeLoss":
                return {}  # ESRT tags only ProfitLoss
            if concept in ESRT:
                v = ESRT[concept].get(period)
                return {1: {"val": v, "end": None, "accn": f"10-Q {period}"}} if v is not None else {}
            return super().frame(concept, unit, period)

    svc = sc.ScreenerService(tmp_path, Sec(), _FakeYahoo())
    svc.build(today=date(2026, 11, 17))
    row = svc.load()["rows"][0]
    # Every quarter consolidated, like the year (was 12.968: three quarters each year less their NCI)
    assert row["net_income_ttm"] == pytest.approx(1.508) and row["ttm_through"] == "Q3 2026"
    assert row["eps_diluted_ttm"] == pytest.approx(-0.01, abs=0.001) and row["pe_ttm"] is None  # share-weighted
    assert row["net_income"] == pytest.approx(72.98) and row["pe"] == pytest.approx(4000 / 72.98)


def test_no_pe_ttm_on_a_ttm_loss_per_share():
    rows = [{"symbol": s, "net_income": 10.0, "net_income_ttm": 10.0, "revenue": 100.0, "equity": 50.0, "fcf": None,
             "eps_diluted_ttm": eps} for s, eps in (("A", -0.01), ("B", 0.0), ("C", 0.5), ("D", None))]
    quotes = {s: {"market_cap": 200.0} for s in "ABCD"}
    assert [r["pe_ttm"] for r in sc.add_prices(rows, quotes)] == [None, None, 20.0, 20.0]


def test_a_stray_profit_against_a_loss_per_share_takes_the_reports_loss():
    """B-195: NetIncomeLoss from a proxy (another filing than diluted EPS, which only the reports carry) that
    is a profit where EPS x diluted shares is a loss gives way to that loss; a profit the EPS filing itself
    shows stands. $M and M shares."""
    def f(vals, accn="10-K"):
        return {cik: {"val": v, "accn": accn} for cik, v in vals.items()}
    # 1: HLIT, the proxy's 1.216 against the 10-K's -0.38 x 114.182; 2: BILL-like, the 10-K's ProfitLoss
    # shows the proxy's profit too (diluted EPS negative from a convertible's numerator adjustment);
    # 3: LYV-like, ProfitLoss less NCI in the 10-K matches it (redeemable NCI accretion); 4: LBRA-like,
    # profit and loss per share in the same filing; 5: ODYS-like, shares tagged in thousands; 6: a loss
    # where EPS shows a profit; 7: EPS without a filing to compare
    ni = f({1: 1.216, 2: 23.8, 3: 496.0, 5: 17.035, 6: -11.2, 7: 5.0}, "DEF 14A") | f({4: 65.8})
    pl, nci = f({2: 23.8, 3: 690.7}), f({3: 194.7})
    eps = f({1: -0.38, 2: -0.07, 3: -0.24, 4: -0.01, 5: -1.07, 6: 0.25}) | {7: {"val": -1.0}}
    shares = f({1: 114.182, 2: 103.9, 3: 231.8, 4: 968.0, 5: 0.0159, 6: 45.0, 7: 10.0})
    out = sc.attributable_income(ni, pl, nci, eps, shares)
    assert out[1] == pytest.approx(-43.38916) and out[5] == pytest.approx(-17.013)
    assert {k: out[k] for k in (2, 3, 4, 6, 7)} == {2: 23.8, 3: 496.0, 4: 65.8, 6: -11.2, 7: 5.0}


def test_build_takes_the_reports_loss_over_a_proxys_profit(tmp_path):
    """B-195: HLIT's screener row had the proxy's +$1.2M FY and +$9.3M TTM (P/E 870) for a -$43.3M year."""
    from datetime import date

    class Sec(_FakeSec):
        def frame(self, concept, unit, period):
            if period == "CY2025" and concept == "NetIncomeLoss":
                return {1: {"val": 200.0, "end": "2025-12-31", "accn": "proxy"}}
            if period == "CY2025" and (concept, unit) == ("EarningsPerShareDiluted", "USD-per-shares"):
                return {1: {"val": -0.6, "end": "2025-12-31", "accn": "10-K"}}
            if period == "CY2025" and (concept, unit) == ("WeightedAverageNumberOfDilutedSharesOutstanding", "shares"):
                return {1: {"val": 400.0, "end": "2025-12-31", "accn": "10-K"}}
            return super().frame(concept, unit, period)

    svc = sc.ScreenerService(tmp_path, Sec(), _FakeYahoo())
    svc.build(today=date(2026, 11, 17))
    row = svc.load()["rows"][0]
    # TTM -240 + (40 + 50 - 180) - (45 + 55 + 60)
    assert row["net_income"] == pytest.approx(-240) and row["net_income_ttm"] == pytest.approx(-490)
    assert row["pe"] is None and row["pe_ttm"] is None and row["eps_diluted"] == -0.6


def test_no_pe_on_a_loss_per_share():
    """B-195: a profit the statements show, but a loss for common shareholders (preferred dividends,
    redeemable NCI accretion: LYV, COHR), gets no P/E, like a TTM loss per share (B-192)."""
    rows = [{"symbol": s, "net_income": 10.0, "revenue": 100.0, "equity": 50.0, "fcf": None,
             "eps_diluted": eps} for s, eps in (("A", -0.24), ("B", 0.0), ("C", 0.5), ("D", None))]
    quotes = {s: {"market_cap": 200.0} for s in "ABCD"}
    assert [r["pe"] for r in sc.add_prices(rows, quotes)] == [None, None, 20.0, 20.0]


def test_full_year_net_income_follows_the_sign_of_diluted_eps():
    """B-200: a profit against a full-year loss per share (preferred dividends, redeemable NCI accretion)
    passed margin and ROE screens: LYV +$496M at ROE 108.6% on EPS -0.24. The row takes EPS x diluted
    shares, a loss against a profit per share goes, and TTM follows only where the year did."""
    names = ["LYV", "COHR", "FMCC", "ODYS", "TMC", "NOSH", "AAPL", "ESRT"]
    tickers = [{"cik": i, "ticker": s, "name": s} for i, s in enumerate(names, 1)]
    annual = {"revenue": {1: 25.2e9, 2: 5.81e9, 3: 23e9, 4: 1e9, 5: 1e9, 6: 1e9, 7: 416e9, 8: 768e6},
              "net_income": {1: 496e6, 2: 49.4e6, 3: 10.7e9, 4: 17e6, 5: -320e6, 6: 20e6, 7: 112e9, 8: 73e6},
              "eps_diluted": {1: -0.24, 2: -0.52, 3: -0.02, 4: -1.07, 5: 0.83, 6: -0.5, 7: 7.46, 8: 0.25},
              # ODYS-like shares in thousands; FMCC's 3.2B must not be read as thousands
              "diluted_shares": {1: 231.8e6, 2: 154.8e6, 3: 3.234e9, 4: 15_900.0, 5: 330e6, 7: 15e9, 8: 290e6}}
    prior = {"revenue": {1: 23e9}, "net_income": {1: 300e6}, "eps_diluted": {1: -0.5}, "diluted_shares": {1: 230e6}}
    instant = {"equity": {1: 456.8e6, 2: 11.3e9, 7: 112e9, 8: 1e9}}
    quarters = {c: {"period": "CY2026Q3", "net_income_delta": d, "eps_diluted_delta": e}
                for c, d, e in ((1, -345e6, 0.07), (2, 914e6, 5.35), (8, -71.5e6, -0.26))}
    rows = {r["symbol"]: r for r in sc.build_rows(tickers, annual, prior, instant, quarters, 2025)}
    lyv, cohr = rows["LYV"], rows["COHR"]
    assert lyv["net_income"] == pytest.approx(-0.24 * 231.8e6) and lyv["net_income_prev"] == pytest.approx(-115e6)
    assert lyv["roe_pct"] < 0 and lyv["net_margin_pct"] < 0 and lyv["earnings_growth_pct"] is None
    assert lyv["net_income_ttm"] == pytest.approx(-0.17 * 231.8e6) and lyv["roe_ttm_pct"] < 0
    assert cohr["net_income"] == pytest.approx(-80.496e6) and cohr["roe_pct"] < 0
    assert cohr["net_income_ttm"] == pytest.approx(963.4e6)  # TTM EPS +4.83 agrees: it stands
    assert rows["FMCC"]["net_income"] == pytest.approx(-64.68e6)
    assert rows["ODYS"]["net_income"] == pytest.approx(-17.013e6)
    assert rows["TMC"]["net_income"] is None and rows["TMC"]["net_margin_pct"] is None
    assert rows["NOSH"]["net_income"] is None  # no shares to turn EPS into income
    assert rows["AAPL"]["net_income"] == 112e9
    assert rows["ESRT"]["net_income"] == 73e6 and rows["ESRT"]["net_income_ttm"] == pytest.approx(1.5e6)
    passing = {r["symbol"] for r in sc.screen(sc.add_prices(list(rows.values()), {}), {"roe_pct": [0, None]}, include_otc=True)["rows"]}
    assert passing == {"AAPL", "ESRT"}


def test_eps_decides_the_period_before_the_usual_basis():
    """B-192: a company's usual basis (`consolidated`) only fills the periods its EPS can't tell."""
    def f(vals):
        return {cik: {"val": v, "accn": "10-Q"} for cik, v in vals.items()}
    pl, nci = f({1: 100.0, 2: 100.0, 3: 100.0}), f({1: 30.0, 2: 30.0, 3: 30.0})
    eps = f({1: 0.7, 2: 0.85, 3: 0.85})  # 1: parent's share (70); 2, 3: neither (a preferred dividend)
    shares = f({1: 100.0, 2: 100.0, 3: 100.0})
    assert sc.attributable_income({}, pl, nci, eps, shares, consolidated={1, 2}) == {1: 70.0, 2: 100.0, 3: 70.0}


def test_build_fetches_quarterly_frames(tmp_path):
    from datetime import date
    sec = _FakeSec()
    svc = sc.ScreenerService(tmp_path, sec, _FakeYahoo())
    svc.build(today=date(2026, 11, 17))
    # and, for fiscal fourth quarters, the quarters before them and the years either side
    assert {"CY2026Q4", "CY2026Q4I", "CY2026Q3", "CY2025Q1", "CY2026Q3I", "CY2025Q4", "CY2024Q2", "CY2024", "CY2026"} <= sec.periods
    row = svc.load()["rows"][0]
    assert (row["fiscal_year_end"], row["latest_quarter"], row["quarter_end"]) == ("2025-12-31", "Q3 2026", "2026-09-27")
    assert row["revenue_growth_q_yoy_pct"] == pytest.approx(20) and row["revenue_ttm"] == pytest.approx(1120)
    assert row["pe"] == pytest.approx(20) and row["pe_ttm"] is None


# An August fiscal year (cik 7, Costco-like dates but 13-week quarters): SEC frames have its first three
# fiscal quarters, not the fourth, which was filed only inside the 10-K's full year.
AUG_SPANS = {2025: {7: ("2024-09-02", "2025-08-31")}, 2026: {7: ("2025-09-01", "2026-08-30")}}
AUG_YEARS = {2025: {"revenue": {7: 400.0}, "operating_income": {7: 40.0}, "net_income": {7: 30.0}},
             2026: {"revenue": {7: 480.0}, "operating_income": {7: 52.0}, "net_income": {7: 39.0}}}


def _aug_frames():
    q = {"revenue": [120.0, 95.0, 90.0, 140.0, 110.0, 105.0], "operating_income": [12.0, 9.0, 9.0, 15.0, 12.0, 11.0],
         "net_income": [9.0, 7.0, 7.0, 11.0, 9.0, 8.0]}
    periods = ["CY2024Q4", "CY2025Q1", "CY2025Q2", "CY2025Q4", "CY2026Q1", "CY2026Q2"]
    return {k: {p: {7: v} for p, v in zip(periods, vals, strict=True)} for k, vals in q.items()}


AUG_ENDS = {"CY2024Q4": {7: "2024-11-24"}, "CY2025Q1": {7: "2025-02-16"}, "CY2025Q2": {7: "2025-05-11"},
            "CY2025Q4": {7: "2025-11-23"}, "CY2026Q1": {7: "2026-02-15"}, "CY2026Q2": {7: "2026-05-10"}}
PERIODS = {*RECENT, "CY2025Q3", "CY2025Q2", "CY2025Q1"}


def _aug_row(frames, years=AUG_YEARS):
    ends = {p: dict(v) for p, v in AUG_ENDS.items()}
    derived = sc.derive_fiscal_q4(frames, years, AUG_SPANS, PERIODS, ends)
    for p, by_cik in derived.items():
        ends.setdefault(p, {}).update(by_cik)
    latest = sc.latest_quarters(frames, RECENT, 2025, {7: "2025-08-31"}, ends, years[2026], {7: "2026-08-30"}, derived)
    tickers = [{"cik": 7, "ticker": "AUG", "name": "August FY"}]
    rows = sc.build_rows(tickers, years[2025], {"revenue": {7: 380.0}}, {"equity": {7: 200.0}}, latest, 2025, {7: "2025-08-31"})
    return sc.add_prices(rows, {"AUG": {"market_cap": 780.0, "quote_type": "EQUITY"}})


def test_a_missing_fiscal_q4_is_derived_from_the_year():
    frames = _aug_frames()
    a = _aug_row(frames)[0]
    # Q4 FY2026 = 480 - 140 - 110 - 105 = 125 (CY2026Q3, ending with the year); FY2025's = 400 - 305 = 95
    assert frames["revenue"]["CY2026Q3"][7] == 125.0 and frames["revenue"]["CY2025Q3"][7] == 95.0
    assert frames["net_income"]["CY2026Q3"][7] == 11.0 and frames["operating_income"]["CY2026Q3"][7] == 14.0
    assert (a["latest_quarter"], a["quarter_end"], a["quarter_derived"]) == ("Q3 2026", "2026-08-30", True)
    assert a["revenue_q"] == 125.0 and a["revenue_growth_q_yoy_pct"] == pytest.approx(125 / 95 * 100 - 100)
    # The quarter closes FY2026, so TTM is that year (not FY2025, the calendar-aligned year of the row)
    assert (a["ttm_through"], a["revenue_ttm"], a["net_income_ttm"]) == ("Q3 2026", 480.0, 39.0)
    assert a["pe_ttm"] == pytest.approx(20) and a["operating_margin_ttm_pct"] == pytest.approx(52 / 480 * 100)
    r = sc.screen([a], {"pe_ttm": [None, 25]}, today=TODAY)
    assert r["matches"] == 1 and not r["rows"][0]["quarter_stale"] and r["excluded_no_ttm"] == 0


def test_a_negative_fiscal_q4_is_not_derived():
    # A year below its three quarters (a mis-tagged fact, B-178): no Q4, the row stays at Q2 2026 and stale
    frames = _aug_frames()
    years = AUG_YEARS | {2026: AUG_YEARS[2026] | {"revenue": {7: 300.0}}}
    a = _aug_row(frames, years)[0]
    assert "CY2026Q3" not in frames["revenue"] and frames["net_income"]["CY2026Q3"][7] == 11.0  # flows derived alone
    assert (a["latest_quarter"], a["quarter_derived"]) == ("Q2 2026", False)
    r = sc.screen([a], {"pe_ttm": [None, 25]}, today=TODAY)
    assert r["matches"] == 0 and r["excluded_no_ttm"] == 1  # stale: counted, not silently gone
    assert sc.screen([a], {"pe_ttm": [None, 25], "market_cap": [1000, None]}, today=TODAY)["excluded_no_ttm"] == 0
    # Not a full year, or two quarters ending on the same day (a 16-week quarter): no Q4 either
    for spans, ends in ((AUG_SPANS | {2026: {7: ("2026-01-01", "2026-08-30")}}, AUG_ENDS),
                        (AUG_SPANS, AUG_ENDS | {"CY2026Q1": {7: "2026-05-10"}})):
        frames = _aug_frames()
        sc.derive_fiscal_q4(frames, AUG_YEARS, spans, PERIODS, ends)
        assert "CY2026Q3" not in frames["revenue"]
    # A quarter SEC does have is never overwritten
    frames = _aug_frames()
    frames["revenue"]["CY2026Q3"] = {7: 130.0}
    assert sc.derive_fiscal_q4(frames, AUG_YEARS, AUG_SPANS, PERIODS, AUG_ENDS).get("CY2026Q3", {}) == {}
    assert frames["revenue"]["CY2026Q3"][7] == 130.0


def test_ttm_anchors_on_a_fiscal_year_closed_after_the_calendar_year():
    # Microsoft: FY to June 2026 is the CY2026 frame. Its latest quarter (Q3 2026) is five quarters past
    # FY2025 but one past FY2026: TTM = FY2026 + Q3 2026 - Q3 2025.
    nxt = {"revenue": {1: 1100.0}, "operating_income": {1: 300.0}, "net_income": {1: 260.0}}
    latest = sc.latest_quarters(Q_FRAMES, RECENT, 2025, {1: "2025-06-30"}, None, nxt, {1: "2026-06-30"})
    a = sc.build_rows(TICKERS[:1], ANNUAL, PRIOR, INSTANT, latest, 2025)[0]
    assert a["revenue_ttm"] == pytest.approx(1150) and a["net_income_ttm"] == pytest.approx(260 - 240)
    assert a["ttm_through"] == "Q3 2026" and a["revenue"] == 1000.0  # the FY columns stay on calendar 2025
    # A next year that closes after the latest quarter is ignored
    later = sc.latest_quarters(Q_FRAMES, RECENT, 2025, {1: "2025-12-31"}, None, nxt, {1: "2026-12-31"})
    assert sc.build_rows(TICKERS[:1], ANNUAL, PRIOR, INSTANT, later, 2025)[0]["revenue_ttm"] == pytest.approx(1120)


def _wait(cond, timeout=5.0):
    import time
    end = time.monotonic() + timeout
    while not cond():
        assert time.monotonic() < end, "timed out"
        time.sleep(0.01)


def test_startup_builds_the_universe_in_the_job_a_screen_reuses(make_argus, monkeypatch):
    """B-027: the live hub starts the build at startup, in the background job (building + progress show),
    and a screen run meanwhile waits on that build instead of starting a second one."""
    import asyncio
    import threading
    import time

    import argus.live as live_mod

    a = make_argus()
    gate, calls = threading.Event(), []

    def build(progress=lambda _: None):
        calls.append(1)
        progress("SEC ticker map")
        gate.wait(5)
        now = time.time()
        a.screener._mem = {"rows": _rows(), "fundamentals_at": "x", "prices_at": "x", "fiscal_year": 2025,
                           "version": sc.UNIVERSE_VERSION, "fundamentals_ts": now, "prices_ts": now}
    monkeypatch.setattr(a.screener, "build", build)
    monkeypatch.setattr(a, "warm_caches", lambda: {})
    monkeypatch.setattr(live_mod, "WARM_START_DELAY_S", 3600)

    async def startup():  # the warm loop's first moments: the build starts before the warm-up delay
        task = asyncio.create_task(live_mod.LiveHub(a)._warm_loop())
        while not calls:
            await asyncio.sleep(0.01)
        task.cancel()
    asyncio.run(startup())
    _wait(lambda: a.screener_progress is not None)
    st = a.screener_status()
    assert (st["built"], st["building"], st["progress"]) == (False, True, "SEC ticker map")

    r = a.screen_stocks()
    assert r["status"]["building"] and r["rows"] == []
    a.warm_screener()  # the full warm-up later on doesn't start another either
    gate.set()
    _wait(lambda: not a.job_running("screener"))
    assert calls == [1]
    assert a.screener_status()["built"] and a.screen_stocks()["matches"] > 0


def test_a_fresh_cached_universe_is_loaded_without_a_build(make_argus, monkeypatch):
    import json
    import time

    a = make_argus()
    now = time.time()
    a.screener.path.parent.mkdir(parents=True, exist_ok=True)
    a.screener.path.write_text(json.dumps({"rows": _rows(), "fundamentals_at": "x", "prices_at": "x",
                                           "fiscal_year": 2025, "version": sc.UNIVERSE_VERSION,
                                           "fundamentals_ts": now, "prices_ts": now}))
    monkeypatch.setattr(a.screener, "build", lambda *_: pytest.fail("rebuilt a fresh universe"))
    a.warm_screener()
    assert not a.job_running("screener") and a.screener_status()["built"]
    assert a.screener.largest(5) == ["AAA", "CCC"]


# BYND-like (B-202): a 1-for-30 reverse split restated only in the Q3 2026 10-Q. SEC frames serve each
# period's latest-filed fact, so the year and Q1/Q2 2026 (and Q1/Q2 2025, restated in them) stay on the
# old share count while Q3 2025 and Q3 2026 are on the new one. {period: (EPS, diluted shares, filing)}.
SPLIT_FRAMES = {"CY2025": (-1.83, 180_919_958, "fy-25"), "CY2024": (-2.43, 66_004_815, "fy-25"),
                "CY2025Q1": (-0.80, 76_194_916, "q1-26"), "CY2025Q2": (-0.42, 76_491_594, "q2-26"),
                "CY2025Q3": (-37.96, 2_555_696, "q3-26"), "CY2026Q1": (-0.06, 455_272_616, "q1-26"),
                "CY2026Q2": (-0.06, 591_868_891, "q2-26"), "CY2026Q3": (-4.32, 19_152_391, "q3-26")}
# Each filing's facts as SEC's companyconcept serves them: (start, end, EPS, shares). Every filing repeats
# a period an earlier one reported, which is how share_basis places it.
SPLIT_FILINGS = {
    ("fy-24", "10-K", "2025-02-26"): [("2024-01-01", "2024-12-31", -2.43, 66_004_815)],
    ("q1-25", "10-Q", "2025-05-07"): [("2025-01-01", "2025-03-29", -0.80, 76_194_916)],
    ("q2-25", "10-Q", "2025-08-06"): [("2025-03-30", "2025-06-28", -0.42, 76_491_594)],
    ("q3-25", "10-Q", "2025-11-05"): [("2025-06-29", "2025-09-27", -1.27, 76_670_868)],
    ("fy-25", "10-K", "2026-02-25"): [("2025-01-01", "2025-12-31", -1.83, 180_919_958),
                                     ("2024-01-01", "2024-12-31", -2.43, 66_004_815)],
    ("q1-26", "10-Q", "2026-05-06"): [("2026-01-01", "2026-03-28", -0.06, 455_272_616),
                                     ("2025-01-01", "2025-03-29", -0.80, 76_194_916)],
    ("q2-26", "10-Q", "2026-08-05"): [("2026-03-29", "2026-06-27", -0.06, 591_868_891),
                                     ("2025-03-30", "2025-06-28", -0.42, 76_491_594)],
    ("q3-26", "10-Q", "2026-11-04"): [("2026-06-28", "2026-09-26", -4.32, 19_152_391),
                                     ("2025-06-29", "2025-09-27", -37.96, 2_555_696)],
}


def _split_sec(filings=SPLIT_FILINGS):
    import httpx
    from argus.providers.sec_edgar import SecEdgarProvider

    def concept(request):
        eps = "EarningsPerShareDiluted" in request.url.path
        rows = [{"start": s, "end": e, "val": v if eps else n, "accn": accn, "form": form, "filed": filed}
                for (accn, form, filed), facts in filings.items() for s, e, v, n in facts]
        return httpx.Response(200, json={"units": {"USD/shares" if eps else "shares": rows}})
    provider = SecEdgarProvider("argus test", client=httpx.Client(transport=httpx.MockTransport(concept)))

    class Sec(_FakeSec):
        def frame(self, concept, unit, period):
            i = {"EarningsPerShareDiluted": 0, "WeightedAverageNumberOfDilutedSharesOutstanding": 1}.get(concept)
            if i is not None:
                got = SPLIT_FRAMES.get(period)
                return {1: {"val": got[i], "end": None, "accn": got[2]}} if got else {}
            return super().frame(concept, unit, period)

        def share_basis_for(self, cik, filings):
            return provider.share_basis_for(cik, filings)
    return Sec()


def test_ttm_eps_on_the_newest_share_basis_across_a_reverse_split(tmp_path):
    svc = sc.ScreenerService(tmp_path, _split_sec(), _FakeYahoo())
    svc.build(today=date(2026, 11, 17))
    row = svc.load()["rows"][0]
    # Was -1.83 + (-0.06 + 0.80) + (-0.06 + 0.42) + (-4.32 + 37.96) = +32.91, old and new shares mixed. On
    # the Q3 2026 basis (x30 for the older filings), Q1-Q3 2026 sum to -7.92 and Q4 2025, weighted by its
    # share count (sixfold the rest of the year's), is -8.56: -16.48, as the stock page's -16.80 near enough.
    assert row["eps_diluted_ttm"] == pytest.approx(-16.48, abs=0.01)
    assert row["eps_diluted"] == pytest.approx(-54.9)  # the year on today's shares too
    assert row["pe_ttm"] is None
    assert sc.rest_of_year_eps(-1.0, 100.0, []) == (pytest.approx(-1.0), pytest.approx(100.0))  # the year itself
    # A year's share count below its quarters' (WTRG's 195M in a later filing against 276-282M) can't be
    # their weighted average: the plain difference stands.
    assert sc.rest_of_year_eps(5.69, 195.0, [(1.03, 276.0), (0.38, 281.0), (0.33, 282.0)]) == (pytest.approx(3.95), None)


def test_ttm_eps_dropped_when_a_filings_share_basis_cant_be_placed(tmp_path):
    # Without the Q1 and Q2 2025 10-Qs, nothing places the Q1 and Q2 2026 ones, and a split falls after them.
    filings = {k: v for k, v in SPLIT_FILINGS.items() if k[0] not in ("q1-25", "q2-25")}
    svc = sc.ScreenerService(tmp_path, _split_sec(filings), _FakeYahoo())
    svc.build(today=date(2026, 11, 17))
    row = svc.load()["rows"][0]
    assert row["eps_diluted_ttm"] is None and row["eps_diluted"] == pytest.approx(-54.9)


def test_share_basis_ignored_when_it_pulls_the_frames_share_counts_apart(tmp_path):
    # ECHO-like: a restated comparative reads as a 1000-for-1 split of the 10-K's filing, but the frames'
    # share counts agree (the Q2 2026 issue aside); rescaling would make them 1000x apart.
    class Sec(_FakeSec):
        def frame(self, concept, unit, period):
            if concept == "EarningsPerShareDiluted" and period in SPLIT_FRAMES:
                return {1: {"val": -0.5, "end": None, "accn": "fy-25" if period == "CY2025" else "q"}}
            if concept == "WeightedAverageNumberOfDilutedSharesOutstanding" and period in SPLIT_FRAMES:
                return {1: {"val": 130e6 if period == "CY2026Q2" else 100e6, "end": None,
                            "accn": "fy-25" if period == "CY2025" else "q"}}
            return super().frame(concept, unit, period)

        def share_basis_for(self, cik, filings):
            return {"eps": {"fy-25": 1000.0, "q": 1.0}, "unknown": []}

    svc = sc.ScreenerService(tmp_path, Sec(), _FakeYahoo())
    svc.build(today=date(2026, 11, 17))
    row = svc.load()["rows"][0]
    assert row["eps_diluted"] == -0.5 and row["eps_diluted_ttm"] == pytest.approx(-0.5)


# B-257: a SEC 429 on a cold build aborted the whole screener build, and the status then hid it.

def _throttle_sec(monkeypatch, responses):
    """A SecEdgarProvider whose requests get `responses` in turn (status, headers); sleeps are recorded."""
    import httpx
    from argus.providers import sec_edgar as se

    monkeypatch.setattr(se, "_NEXT_REQUEST", [0.0])
    monkeypatch.setattr(se, "_THROTTLED_UNTIL", [0.0])
    calls, waits = [], []
    clock = [1000.0]
    monkeypatch.setattr(se.time, "monotonic", lambda: clock[0])

    def handler(request):
        calls.append(request.url.path)
        status, headers = responses.pop(0) if responses else (200, {})
        return httpx.Response(status, headers=headers, json={"data": [{"cik": 1, "val": 5.0, "end": "2025-12-31"}]})
    p = se.SecEdgarProvider("argus test", client=httpx.Client(transport=httpx.MockTransport(handler)))

    def sleep(s):
        waits.append(round(s, 2))
        clock[0] += s
    p._sleep = sleep
    return p, calls, waits


def test_sec_retries_a_429_after_retry_after_then_backs_off(monkeypatch):
    p, calls, waits = _throttle_sec(monkeypatch, [(429, {"Retry-After": "7"}), (429, {}), (200, {})])
    assert p.frame("Revenues", "USD", "CY2025") == {1: {"val": 5.0, "end": "2025-12-31", "start": None, "accn": None}}
    assert len(calls) == 3 and waits == [7.0, 5.0]  # Retry-After, then the second attempt's backoff step


def test_sec_gives_up_after_its_retries_and_stops_retrying_while_blocked(monkeypatch):
    from argus.providers import sec_edgar as se
    from argus.providers.base import ProviderError

    p, calls, waits = _throttle_sec(monkeypatch, [(429, {})] * 10)
    with pytest.raises(ProviderError, match="HTTP 429"):
        p.frame("Revenues", "USD", "CY2025")
    assert len(calls) == len(se.RETRY_BACKOFF_S) + 1 and waits == list(se.RETRY_BACKOFF_S)
    with pytest.raises(ProviderError, match="HTTP 429"):  # still blocked: one try, no long waits
        p.frame("Revenues", "USD", "CY2024")
    assert len(calls) == len(se.RETRY_BACKOFF_S) + 2
    assert all(w <= se.MIN_REQUEST_INTERVAL_S for w in waits[len(se.RETRY_BACKOFF_S):])


def test_sec_requests_keep_under_ten_a_second(monkeypatch):
    p, calls, waits = _throttle_sec(monkeypatch, [])
    for period in ("CY2023", "CY2024", "CY2025"):
        p.frame("Revenues", "USD", period)
    assert len(calls) == 3 and waits == [0.15, 0.15]  # one process-wide pace, below SEC's 10 a second


CONTRACT = "RevenueFromContractWithCustomerExcludingAssessedTax"
TOTAL_Q = {"CY2025": 19976.0, "CY2025Q1": 5444.0, "CY2025Q2": 4641.0, "CY2025Q3": 4441.0,
           "CY2026Q1": 5868.0, "CY2026Q2": 5732.0, "CY2026Q3": 6173.0}
CONTRACT_Q = {"CY2025": 19464.0, "CY2025Q1": 5306.0, "CY2025Q2": 4506.0, "CY2025Q3": 4294.0,
              "CY2026Q1": 6587.0, "CY2026Q2": 5694.0, "CY2026Q3": 6097.0}


def _revenue_row(tmp_path, tags):
    """The built row of a calendar-year company with these {tag: {period: value}} frames."""
    def fact(p, v):
        y, q = int(p[2:6]), int(p[7:] or 0)
        start, end = (f"{y}-01-01", f"{y}-12-31") if not q else (f"{y}-{3 * q - 2:02d}-01", sc._quarter_end(p))
        return {1: {"val": v, "start": start, "end": end, "accn": p}}

    class Sec(_FakeSec):
        def frame(self, concept, unit, period):
            v = tags.get(concept, {}).get(period)
            return fact(period, v) if v is not None else {}

    svc = sc.ScreenerService(tmp_path, Sec(), _FakeYahoo())
    svc.build(today=date(2026, 11, 17))
    return svc.load()["rows"][0]


def test_total_revenue_over_contract_revenue_as_on_the_statements(tmp_path):
    """B-265: the larger tag per period took LNG's contract revenue for Q1 2026 alone (TTM 23,942)."""
    r = _revenue_row(tmp_path, {"Revenues": TOTAL_Q, CONTRACT: CONTRACT_Q})
    assert (r["revenue"], r["revenue_ttm"], r["revenue_q"]) == (19976.0, 23223.0, 6173.0)
    assert r["revenue_growth_q_yoy_pct"] == pytest.approx(39.0, abs=0.01)


def test_ttm_revenue_stays_on_the_tag_that_covers_it(tmp_path):
    # SRE: no Revenues for the first quarters. The year is the total, TTM contract revenue throughout.
    gaps = {p: v for p, v in TOTAL_Q.items() if not p.endswith("Q1")}
    r = _revenue_row(tmp_path, {"Revenues": gaps, CONTRACT: CONTRACT_Q})
    assert r["revenue"] == 19976.0 and r["revenue_ttm"] == 19464 - (5306 + 4506 + 4294) + 6587 + 5694 + 6097
    # The other way round, a gap in contract revenue doesn't matter
    r = _revenue_row(tmp_path, {"Revenues": TOTAL_Q, CONTRACT: {p: v for p, v in CONTRACT_Q.items() if not p.endswith("Q1")}})
    assert r["revenue_ttm"] == 23223.0


def test_a_revenue_tag_switch_or_a_partial_line(tmp_path):
    # Switched to contract revenue in 2026: both tags' periods count.
    old = {p: v for p, v in TOTAL_Q.items() if p < "CY2026"}
    new = {p: v for p, v in CONTRACT_Q.items() if p > "CY2026"}
    r = _revenue_row(tmp_path, {"Revenues": old, CONTRACT: new})
    assert r["revenue"] == 19976.0 and r["revenue_q"] == 6097.0 and r["revenue_ttm"] == 19976 - 14526 + 18378
    # HAS: Revenues above contract revenue, but costs + operating income say that is the total.
    gross = {p: v * 1.2 for p, v in CONTRACT_Q.items()}
    r = _revenue_row(tmp_path, {"Revenues": gross, CONTRACT: CONTRACT_Q, "CostsAndExpenses": {"CY2025": 15464.0},
                                "OperatingIncomeLoss": {"CY2025": 4000.0}})
    assert (r["revenue"], r["revenue_q"]) == (19464.0, 6097.0)


def test_a_universe_from_another_version_is_stale(tmp_path):
    import json
    import time

    svc = sc.ScreenerService(tmp_path, _FakeSec(), _FakeYahoo())
    now = time.time()
    svc.path.write_text(json.dumps({"rows": [], "fundamentals_at": "x", "fiscal_year": 2025, "fundamentals_ts": now, "prices_ts": now}))
    assert svc.status()["stale"]  # saved before versions
    svc.build(today=date(2026, 11, 17))
    assert not svc.status()["stale"]


def test_a_failing_frame_is_skipped_and_the_build_completes(tmp_path):
    from argus.providers.base import ProviderError

    class Sec(_FakeSec):
        def frame(self, concept, unit, period):
            if concept == "RevenueFromContractWithCustomerIncludingAssessedTax":
                raise ProviderError(f"sec frames/us-gaap/{concept}/USD/{period}.json: HTTP 429")
            return super().frame(concept, unit, period)

    svc = sc.ScreenerService(tmp_path, Sec(), _FakeYahoo())
    st = svc.build(today=date(2026, 11, 17))
    assert st["built"] and st["companies"] == 1
    assert "RevenueFromContractWithCustomerIncludingAssessedTax CY2025" in st["skipped_frames"]
    assert svc.load()["rows"][0]["revenue"] == 1000.0  # from the frames that answered


def test_a_build_sec_mostly_fails_is_not_saved(tmp_path):
    from argus.providers.base import ProviderError

    class Sec(_FakeSec):
        def frame(self, concept, unit, period):
            raise ProviderError("sec: HTTP 429")

    svc = sc.ScreenerService(tmp_path, Sec(), _FakeYahoo())
    with pytest.raises(ProviderError, match="SEC failed on"):
        svc.build(today=date(2026, 11, 17))
    assert svc.load() is None


def test_a_failed_build_is_reported_not_hidden_as_not_built(make_argus, monkeypatch):
    import time

    from argus.providers.base import ProviderError

    a = make_argus()
    monkeypatch.setattr(a.macro, "quote_rows", lambda *_a, **_k: [])
    for name in ("closes", "treasury_curve", "fomc_meetings", "economic_calendar"):
        monkeypatch.setattr(a.macro, name, lambda *_a, **_k: None)

    def build(progress=lambda _: None):
        raise ProviderError("sec frames/us-gaap/Revenues/USD/CY2025.json: HTTP 429")
    monkeypatch.setattr(a.screener, "build", build)
    a.rebuild_screener()
    _wait(lambda: not a.job_running("screener"))
    st = a.screener_status()
    assert (st["built"], st["building"]) == (False, False)
    assert st["last_error"] == "sec frames/us-gaap/Revenues/USD/CY2025.json: HTTP 429" and st["last_error_at"]
    assert st["waiting"].startswith("screener universe build failed under a minute ago: sec frames") and "not built yet" not in st["waiting"]
    assert st["waiting"].endswith("(retried after 5 minutes)")
    assert a.market_context()["errors"]["breadth"] == st["waiting"]
    # A screen (the page polls) doesn't start another build straight away; a rebuild does
    assert not a.screen_stocks()["status"]["building"] and not a.job_running("screener")

    def ok(progress=lambda _: None):  # the next build succeeding clears it
        now = time.time()
        a.screener._mem = {"rows": _rows(), "fundamentals_at": "x", "prices_at": "x", "fiscal_year": 2025,
                           "version": sc.UNIVERSE_VERSION, "fundamentals_ts": now, "prices_ts": now}
    monkeypatch.setattr(a.screener, "build", ok)
    a.rebuild_screener()
    _wait(lambda: not a.job_running("screener"))
    assert a.screener_status()["built"] and a.screener_status()["last_error"] is None


# B-270: 12-week quarters with one of 16 weeks. SEC frames hold one fact per company and calendar quarter,
# so two fiscal quarters nearest the same one leave a hole beside it. Real figures in $M; (start, end, value, form, filed).
CONTRACT = "RevenueFromContractWithCustomerExcludingAssessedTax"
KROGER = [("2025-02-02", "2025-05-24", 45118, "10-Q", "2025-06-27"), ("2025-05-25", "2025-08-16", 33940, "10-Q", "2025-09-19"),
          ("2025-08-17", "2025-11-08", 33859, "10-Q", "2025-12-12"), ("2025-02-02", "2025-08-16", 79058, "10-Q", "2025-09-19"),
          ("2025-02-02", "2025-11-08", 112917, "10-Q", "2025-12-12"), ("2025-02-02", "2026-01-31", 147642, "10-K", "2026-03-31"),
          ("2026-02-01", "2026-05-23", 46121, "10-Q", "2026-06-26"), ("2026-05-24", "2026-08-15", 34621, "10-Q", "2026-09-18"),
          ("2026-02-01", "2026-08-15", 80742, "10-Q", "2026-09-18"), ("2026-08-16", "2026-11-07", 34874, "10-Q", "2026-12-11"),
          ("2026-02-01", "2026-11-07", 115616, "10-Q", "2026-12-11"), ("2025-02-02", "2025-11-08", 112917, "10-Q", "2026-12-11")]
KROGER_FRAMES = {"CY2025": 5, "CY2025Q2": 0, "CY2025Q3": 2, "CY2026Q2": 6, "CY2026Q3": 9}
COSTCO = [("2024-09-02", "2024-11-24", 62151, "10-Q", "2024-12-18"), ("2024-11-25", "2025-02-16", 63723, "10-Q", "2025-03-13"),
          ("2025-02-17", "2025-05-11", 63205, "10-Q", "2025-06-05"), ("2024-09-02", "2025-05-11", 189079, "10-Q", "2025-06-05"),
          ("2024-09-02", "2025-08-31", 275235, "10-K", "2025-10-08"), ("2025-09-01", "2025-11-23", 67307, "10-Q", "2025-12-17"),
          ("2025-11-24", "2026-02-15", 69597, "10-Q", "2026-03-11"), ("2026-02-16", "2026-05-10", 70527, "10-Q", "2026-06-03"),
          ("2025-09-01", "2026-05-10", 207431, "10-Q", "2026-06-03"), ("2025-09-01", "2026-08-30", 303154, "10-K", "2026-10-07"),
          ("2026-08-31", "2026-11-22", 75767, "10-Q", "2026-12-16")]
COSTCO_FRAMES = {"CY2024Q4": 0, "CY2025": 4, "CY2025Q1": 2, "CY2025Q4": 5, "CY2026": 9, "CY2026Q1": 7}


def _facts(rows, tag=CONTRACT, unit="USD"):
    return {"facts": {"us-gaap": {tag: {"units": {unit: [
        {"start": s, "end": e, "val": v, "form": form, "filed": filed, "accn": filed} for s, e, v, form, filed in rows]}}}}}


def _facts_build(tmp_path, rows, frames, facts=None, today=date(2026, 12, 24)):
    from argus.providers.base import ProviderError
    from argus.providers.sec_edgar import filed_ttm

    class Sec:
        looked = 0

        def company_tickers(self):
            return TICKERS[:1]

        def frame(self, concept, unit, period):
            if concept != CONTRACT or period not in frames:
                return {}
            s, e, v, _, filed = rows[frames[period]]
            return {1: {"val": v, "start": s, "end": e, "accn": filed}}

        def filed_ttm_for(self, cik):
            self.looked += 1
            if facts == "down":
                raise ProviderError("sec: HTTP 503")
            return filed_ttm(facts or _facts(rows))

    sec = Sec()
    svc = sc.ScreenerService(tmp_path, sec, _FakeYahoo())
    svc.build(today=today)
    return svc.load()["rows"][0], sec.looked


def test_kroger_ttm_when_a_16_week_quarter_crowds_out_the_next(tmp_path):
    row, _ = _facts_build(tmp_path, KROGER, KROGER_FRAMES)
    assert row["revenue_ttm"] == 147642 + 115616 - 112917 == 150341
    assert (row["quarter_end"], row["revenue_q"], row["revenue_q_prev"]) == ("2026-11-07", 34874, 33859)
    assert row["ttm_through"] == "Q3 2026"
    down, _ = _facts_build(tmp_path, KROGER, KROGER_FRAMES, facts="down")  # the build stands, the TTM stays empty
    assert down["revenue_ttm"] is None and down["revenue_q"] == 34874


def test_costco_moves_on_to_the_quarter_the_frames_lack(tmp_path):
    """Its frames stop at the quarter to 10 May, so the row read as stale beside current statements."""
    row, _ = _facts_build(tmp_path, COSTCO, COSTCO_FRAMES)
    assert row["revenue_ttm"] == 303154 + 75767 - 67307 == 311614
    assert (row["quarter_end"], row["latest_quarter"], row["ttm_through"]) == ("2026-11-22", "Q4 2026", "Q4 2026")
    assert (row["revenue_q"], row["revenue_q_prev"]) == (75767, 67307)
    assert not sc.with_staleness(row, date(2026, 12, 24))["quarter_stale"]
    framed, _ = _facts_build(tmp_path, COSTCO, COSTCO_FRAMES | {"CY2026Q4": 10})  # once SEC's frames have it: the same
    assert {k: framed[k] for k in sc.QUARTER_FIGURES if k in framed} == {k: row[k] for k in sc.QUARTER_FIGURES if k in row}
    # Right after the 10-K the TTM is the year itself, and its 16-week quarter the year less 36 weeks
    oct_, _ = _facts_build(tmp_path, COSTCO[:-1], COSTCO_FRAMES, today=date(2026, 10, 20))
    assert (oct_["revenue_ttm"], oct_["quarter_end"]) == (303154, "2026-08-30")
    assert (oct_["revenue_q"], oct_["revenue_q_prev"]) == (303154 - 207431, 275235 - 189079)


# B-274: Oracle's year to 31 May; its quarter to 30 November is filed in December, under the calendar quarter
# still running. Real figures in $M.
ORACLE = [("2025-06-01", "2026-05-31", 67357, "10-K", "2026-06-20"), ("2025-06-01", "2025-08-31", 14926, "10-Q", "2026-09-15"),
          ("2025-09-01", "2025-11-30", 16058, "10-Q", "2026-12-15"), ("2026-06-01", "2026-08-31", 19345, "10-Q", "2026-09-15"),
          ("2026-09-01", "2026-11-30", 22089, "10-Q", "2026-12-15")]
ORACLE_FRAMES = {"CY2025": 0, "CY2025Q3": 1, "CY2025Q4": 2, "CY2026Q3": 3, "CY2026Q4": 4}


def test_a_quarter_filed_in_the_current_calendar_quarter_is_the_latest(tmp_path):
    row, looked = _facts_build(tmp_path, ORACLE, ORACLE_FRAMES)
    assert (row["quarter_end"], row["latest_quarter"], row["ttm_through"]) == ("2026-11-30", "Q4 2026", "Q4 2026")
    assert (row["revenue_q"], row["revenue_q_prev"]) == (22089, 16058)
    assert row["revenue_ttm"] == 67357 + 19345 + 22089 - 14926 - 16058 == 77807 and looked == 0


def test_without_a_newer_filing_the_quarter_before_stands(tmp_path):
    frames = {p: i for p, i in ORACLE_FRAMES.items() if p != "CY2026Q4"}  # 404: nothing filed for it yet
    row, _ = _facts_build(tmp_path, ORACLE, frames)
    assert (row["quarter_end"], row["revenue_q"], row["revenue_q_prev"]) == ("2026-08-31", 19345, 14926)
    assert row["revenue_ttm"] == 67357 + 19345 - 14926 == 71776


def test_a_build_stands_when_sec_fails_on_the_current_quarter(tmp_path):
    from argus.providers.base import ProviderError

    class Sec(_FakeSec):
        def frame(self, concept, unit, period):
            if period.startswith("CY2026Q4"):
                raise ProviderError("sec: HTTP 503")
            return super().frame(concept, unit, period)

    svc = sc.ScreenerService(tmp_path, Sec(), _FakeYahoo())
    assert "Revenues CY2026Q4" in svc.build(today=date(2026, 11, 17))["skipped_frames"]
    assert svc.load()["rows"][0]["latest_quarter"] == "Q3 2026"


def test_facts_dated_after_today_are_ignored(tmp_path):
    """A mistyped date (ONEN's and BFNH's balance sheets for next 31 December) is nobody's latest quarter."""
    rows = [*ORACLE[:4], ("2026-10-01", "2026-12-31", 5, "10-Q", "2026-05-15")]
    row, _ = _facts_build(tmp_path, rows, ORACLE_FRAMES)
    assert (row["quarter_end"], row["revenue_ttm"]) == ("2026-08-31", 71776)


def test_companies_with_a_ttm_from_frames_are_not_looked_up(tmp_path):
    quarters = [("2025-01-01", "2025-03-31"), ("2025-04-01", "2025-06-30"), ("2025-07-01", "2025-09-30"),
                ("2026-01-01", "2026-03-31"), ("2026-04-01", "2026-06-30"), ("2026-07-01", "2026-09-30")]
    rows = [(s, e, 100 + i, "10-Q", e) for i, (s, e) in enumerate(quarters)] + [("2025-01-01", "2025-12-31", 420, "10-K", "2026-02-01")]
    frames = {"CY2025Q1": 0, "CY2025Q2": 1, "CY2025Q3": 2, "CY2026Q1": 3, "CY2026Q2": 4, "CY2026Q3": 5, "CY2025": 6}
    row, looked = _facts_build(tmp_path, rows, frames)
    assert row["revenue_ttm"] == 420 + 9 and looked == 0
    # One 10-Q missing from SEC's data: the next one's nine months cover it
    ytd = [("2025-01-01", "2025-09-30", 303, "10-Q", "2025-10-30"), ("2026-01-01", "2026-09-30", 312, "10-Q", "2026-10-30")]
    del frames["CY2026Q2"]
    row, looked = _facts_build(tmp_path, rows, frames, _facts([*rows[:4], *rows[5:], *ytd]))
    assert row["revenue_ttm"] == 420 + 312 - 303 and looked == 1


def test_filed_ttm_is_empty_rather_than_approximate():
    from argus.providers.sec_edgar import filed_ttm

    def ttm(rows):
        got = filed_ttm(_facts(rows))
        return got and got["revenue"]

    assert ttm(KROGER) == 150341
    gone = [r for r in KROGER if r[:2] != ("2026-02-01", "2026-11-07")]
    assert ttm(gone) is None  # no year to date to the newest quarter: weeks would be missing
    assert ttm([r for r in KROGER if r[:2] != ("2025-02-02", "2025-11-08")]) is None  # nor the year-ago one
    assert ttm([r for r in KROGER if r[3] != "10-K"]) is None  # nor the year (a 10-Q's isn't one)
    # Comparatives restated since (a business sold): the year still includes it
    assert ttm([*KROGER[:-1], ("2025-02-02", "2025-11-08", 100000, "10-Q", "2026-12-11")]) is None
    # A 53-week year: 371 days in the window, still end to end
    long_year = [("2025-02-02", "2025-05-24", 160, "10-Q", "2025-06-27"), ("2025-02-02", "2026-02-07", 530, "10-K", "2026-04-01"),
                 ("2026-02-08", "2026-05-30", 165, "10-Q", "2026-07-01")]
    assert ttm(long_year) == 530 + 165 - 160


def test_filed_ttm_weights_eps_and_takes_the_parents_income():
    from argus.providers.sec_edgar import filed_ttm
    periods = [("2025-02-02", "2025-11-08", "10-Q", "2025-12-12"), ("2025-02-02", "2026-01-31", "10-K", "2026-03-31"),
               ("2026-02-01", "2026-11-07", "10-Q", "2026-12-11")]

    def line(tag, vals, unit="USD"):
        return _facts([(s, e, v, form, filed) for (s, e, form, filed), v in zip(periods, vals, strict=True)], tag, unit)["facts"]["us-gaap"]

    facts = _facts(KROGER)
    facts["facts"]["us-gaap"] |= line("ProfitLoss", (80, 110, 100)) | line("NetIncomeLossAttributableToNoncontrollingInterest", (8, 10, 9)) \
        | line("OperatingIncomeLoss", (90, 130, 120)) | line("EarningsPerShareDiluted", (0.72, 1.0, 0.91), "USD/shares") \
        | line("WeightedAverageNumberOfDilutedSharesOutstanding", (100, 100, 100), "shares")
    got = filed_ttm(facts)
    assert (got["net_income"], got["operating_income"]) == (100 + 91 - 72, 130 + 120 - 90)
    assert got["eps_diluted"] == pytest.approx(1.0 + 0.91 - 0.72)


# B-279: on 1 January the last calendar year becomes one that hardly anyone has reported. Companies by ticker:
# {period: (start, end, revenue)}; other concepts in EXTRA.
def _year(end_year, revenue, md="12-31"):
    return (f"{end_year - (md != '12-31')}-{'01-01' if md == '12-31' else '07-01'}", f"{end_year}-{md}", revenue)


def _year_build(tmp_path, companies, today, extra=None, reports=None):
    class Sec(_FakeSec):
        def company_tickers(self):
            return [{"cik": i, "ticker": t, "name": t} for i, t in enumerate(companies, 1)]

        def frame(self, concept, unit, period):
            self.periods.add(period)
            self.asked.add((concept, period))
            source = companies if concept == "Revenues" else (extra or {}).get(concept, {})
            return {i: {"start": f[0], "end": f[1], "val": f[2], "accn": f[3] if len(f) > 3 else None}
                    for i, t in enumerate(companies, 1) if (f := source.get(t, {}).get(period))}

        def filed_ttm_for(self, cik):
            return None

        def annual_income_for(self, cik, end):
            return (reports or {}).get((list(companies)[cik - 1], end))

    sec = Sec()
    sec.asked = set()
    svc = sc.ScreenerService(tmp_path, sec, _FakeYahoo())
    svc.build(today=today)
    return {r["symbol"]: r for r in svc.load()["rows"]}, svc.status(), sec


QUARTER_DATES = {1: ("01-01", "03-31"), 2: ("04-01", "06-30"), 3: ("07-01", "09-30"), 4: ("10-01", "12-31")}


def _quarters(year, *revenues):
    return {f"CY{year}Q{q}": (f"{year}-{QUARTER_DATES[q][0]}", f"{year}-{QUARTER_DATES[q][1]}", v) for q, v in enumerate(revenues, 1)}


# A calendar-year company: 1000 in 2025 (800 in 2024), then three quarters of 300 against 240
CALENDAR = {"CY2024": _year(2024, 800.0), "CY2025": _year(2025, 1000.0), **_quarters(2025, 240.0, 240.0, 240.0), **_quarters(2026, 300.0, 300.0, 300.0)}
FY = ("fiscal_year", "fiscal_year_end", "revenue", "revenue_prev")


def test_an_early_january_build_keeps_companies_on_the_year_before(tmp_path):
    companies = {"CAL": CALENDAR,
                 "JUN": {"CY2025": _year(2025, 100.0, "06-30"), "CY2026": _year(2026, 120.0, "06-30")},  # filed in August
                 "GONE": {"CY2024": _year(2024, 70.0)},  # out of the December build too
                 "LATE": {"CY2025": _year(2025, 50.0, "06-30")}}  # its year to June 2026 was due by October
    rows, status, _ = _year_build(tmp_path, companies, date(2027, 1, 4))
    assert set(rows) == {"CAL", "JUN"}
    assert [rows["CAL"][k] for k in FY] == [2025, "2025-12-31", 1000, 800]
    assert [rows["JUN"][k] for k in FY] == [2026, "2026-06-30", 120, 100]
    assert rows["CAL"]["revenue_growth_pct"] == pytest.approx(25) and rows["JUN"]["revenue_growth_pct"] == pytest.approx(20)
    # the latest quarter and the TTM go on from the company's own year
    assert (rows["CAL"]["latest_quarter"], rows["CAL"]["revenue_ttm"]) == ("Q3 2026", 1000 + 900 - 720)
    assert status["fiscal_years"] == [2025, 2026]
    dec, status, _ = _year_build(tmp_path, companies, date(2026, 12, 25))
    assert dec["CAL"] == rows["CAL"] and set(dec) == {"CAL", "JUN", "LATE"} and status["fiscal_years"] == [2025]


def test_february_mixes_filers_and_non_filers(tmp_path):
    filed = CALENDAR | {"CY2026": _year(2026, 1250.0)}
    extra = {"NetCashProvidedByUsedInOperatingActivities": {"WAIT": {"CY2025": _year(2025, 90.0)}, "FILED": {"CY2025": _year(2025, 90.0), "CY2026": _year(2026, 200.0)}},
             "PaymentsToAcquirePropertyPlantAndEquipment": {"WAIT": {"CY2025": _year(2025, 40.0)}, "FILED": {"CY2025": _year(2025, 40.0), "CY2026": _year(2026, 50.0)}},
             "NetIncomeLoss": {"WAIT": {"CY2025": _year(2025, 100.0)}, "PROXY": {"CY2025": _year(2025, 100.0), "CY2026": _year(2026, 130.0)},
                               "FILED": {"CY2025": _year(2025, 100.0), "CY2026": _year(2026, 150.0)}, "BANK": {"CY2025": _year(2025, 10.0), "CY2026": _year(2026, 12.0)}}}
    companies = {"WAIT": CALENDAR, "FILED": filed, "PROXY": CALENDAR, "BANK": {},
                 "ROLL": CALENDAR | {"CY2026": ("2025-10-01", "2026-09-30", 1180.0)}}  # AMZN's 10-Q has a twelve-month column
    rows, status, _ = _year_build(tmp_path, companies, date(2027, 2, 15), extra)
    for s in ("WAIT", "PROXY", "ROLL"):  # PROXY: only the proxy's net income is in, not the 10-K
        assert [rows[s][k] for k in FY] == [2025, "2025-12-31", 1000, 800]
        assert rows[s]["revenue_ttm"] == 1180
    assert [rows["FILED"][k] for k in FY] == [2026, "2026-12-31", 1250, 1000]
    # its fourth quarter is the year less the other three, and the TTM the year itself
    assert (rows["FILED"]["latest_quarter"], rows["FILED"]["revenue_q"], rows["FILED"]["revenue_ttm"]) == ("Q4 2026", 350, 1250)
    assert (rows["WAIT"]["fcf"], rows["FILED"]["fcf"]) == (50, 150)
    assert rows["FILED"]["earnings_growth_pct"] == pytest.approx(50) and rows["PROXY"]["net_income"] == 100
    assert (rows["BANK"]["fiscal_year"], rows["BANK"]["net_income"], rows["BANK"]["net_income_prev"]) == (2026, 12, 10)  # never had revenue
    assert (status["fiscal_year"], status["fiscal_years"]) == (2025, [2025, 2026])


def test_a_company_that_stopped_filing_leaves_in_april(tmp_path):
    companies = {"CAL": CALENDAR, "FILED": CALENDAR | {"CY2026": _year(2026, 1250.0)}}
    assert set(_year_build(tmp_path, companies, date(2027, 4, 10))[0]) == {"CAL", "FILED"}
    assert set(_year_build(tmp_path, companies, date(2027, 4, 12))[0]) == {"FILED"}


def test_a_build_late_in_the_year_reads_one_base_year(tmp_path):
    companies = {"CAL": CALENDAR, "ROLL": {"CY2024": _year(2024, 70.0), "CY2025": ("2024-10-01", "2025-09-30", 80.0)}}
    rows, status, sec = _year_build(tmp_path, companies, date(2026, 12, 25))
    assert {r["fiscal_year"] for r in rows.values()} == {2025} and set(rows) == {"CAL", "ROLL"}
    assert {c for c, p in sec.asked if p == "CY2023"} == {"NetIncomeLoss", "ProfitLoss"}  # only to see whose years skip a frame
    assert status["fiscal_years"] == [2025]
    assert ("Revenues", "CY2023") in _year_build(tmp_path, companies, date(2026, 9, 1))[2].asked


def test_a_mistyped_year_end_stays_out_after_that_day(tmp_path):
    """Filed in May 2026 for 31 December 2026: a date typed wrong, also once it's past (ONEN, BFNH)."""
    slip = ("2026-01-01", "2026-12-31", 5.0, "0001493152-26-022633")
    rows, _, _ = _year_build(tmp_path, {"CAL": CALENDAR | {"CY2026": slip}}, date(2027, 1, 4))
    assert [rows["CAL"][k] for k in FY] == [2025, "2025-12-31", 1000, 800]
    assert not sc.misdated({"end": "2026-12-31", "accn": "0001493152-27-000633"}, date(2027, 2, 1))


def test_the_previous_year_is_found_where_fiscal_years_skip_a_frame(tmp_path):
    """B-316: SEC has Seagate's year to 27 June 2025 in CY2024 and its next, to 3 July 2026, in CY2026."""
    jun25, jul26 = ("2024-06-29", "2025-06-27"), ("2025-06-28", "2026-07-03")
    companies = {"CAL": CALENDAR, "STX": {"CY2023": ("2023-07-01", "2024-06-28", 70.0), "CY2024": (*jun25, 100.0), "CY2026": (*jul26, 134.0)},
                 "GAP": {"CY2024": _year(2024, 50.0, "06-30"), "CY2026": _year(2026, 90.0, "06-30")},  # no report for 2025
                 "ROLL": {"CY2024": (*jun25, 100.0), "CY2025": ("2025-01-01", "2025-12-31", 120.0), "CY2026": (*jul26, 134.0)}}
    extra = {"NetIncomeLoss": {"STX": {"CY2023": ("2023-07-01", "2024-06-28", 5.0), "CY2024": (*jun25, 10.0), "CY2026": (*jul26, 15.0)},
                               "GAP": {"CY2024": _year(2024, 5.0, "06-30"), "CY2026": _year(2026, 9.0, "06-30")},
                               "ROLL": {"CY2024": (*jun25, 10.0), "CY2026": (*jul26, 15.0)}}}
    growth = ("revenue_growth_pct", "earnings_growth_pct")
    rows, _, _ = _year_build(tmp_path, companies, date(2027, 1, 4), extra)
    for s in ("STX", "ROLL"):  # ROLL: CY2025 holds twelve months that aren't the year before
        assert [rows[s][k] for k in FY] == [2026, "2026-07-03", 134, 100]
        assert [rows[s][k] for k in growth] == pytest.approx([34, 50])
    assert rows["GAP"]["revenue"] == 90 and rows["GAP"]["revenue_prev"] is rows["GAP"]["net_income_prev"] is None
    assert rows["CAL"]["revenue_growth_pct"] == pytest.approx(25)
    # A proxy's figure for that year gives way to the annual report's (WDC)
    extra["NetIncomeLoss"]["STX"]["CY2024"] = (*jun25, 8.0, "proxy")
    extra["EarningsPerShareDiluted"] = {"STX": {"CY2024": (*jun25, 1.0, "10-K")}}
    reports = {("STX", "2025-06-27"): 10.0}
    assert _year_build(tmp_path, companies, date(2027, 1, 4), extra, reports)[0]["STX"]["net_income_prev"] == 10
    # Also once the build reads one base year
    late, _, sec = _year_build(tmp_path, companies, date(2027, 11, 1), extra, reports)
    assert [late["STX"][k] for k in growth] == pytest.approx([34, 50]) and ("Revenues", "CY2024") in sec.asked


def test_a_year_that_didnt_end_a_year_earlier_gives_no_growth(tmp_path):
    """B-316: when two fiscal years share a frame, the one before it is two years older; or the year changed."""
    companies = {"TWO": {"CY2024": ("2022-07-02", "2023-06-30", 80.0), "CY2025": ("2024-06-29", "2025-06-27", 100.0)},
                 "SPHR": {"CY2024": _year(2024, 80.0, "06-30"), "CY2025": _year(2025, 100.0)},
                 "LONG": {"CY2024": ("2023-09-30", "2024-09-28", 80.0), "CY2025": ("2024-09-29", "2025-10-03", 100.0)},  # 53 weeks
                 "LIVE": {"CY2024": ("2023-10-01", "2024-09-30", 80.0), "CY2025": ("2024-10-01", "2025-09-30", 100.0)}}
    extra = {"NetIncomeLoss": {t: {p: (*f[:2], f[2] / 10) for p, f in by.items()} for t, by in companies.items()}}
    extra["NetIncomeLoss"]["LIVE"]["CY2024"] = _year(2024, 8.0)  # dated by the calendar year in its proxy
    rows, _, _ = _year_build(tmp_path, companies, date(2026, 12, 25), extra)
    for s in ("TWO", "SPHR"):
        assert rows[s]["revenue"] == 100 and rows[s]["net_income"] == 10
        assert all(rows[s][k] is None for k in ("revenue_prev", "net_income_prev", "revenue_growth_pct", "earnings_growth_pct"))
    assert rows["LIVE"]["earnings_growth_pct"] == pytest.approx(25)
    assert rows["LONG"]["revenue_growth_pct"] == rows["LONG"]["earnings_growth_pct"] == pytest.approx(25)


def test_a_12_week_filer_without_recent_quarters_doesnt_stop_the_build(tmp_path):
    old = {"CY2024": _year(2024, 800.0), "CY2025": _year(2025, 1000.0),
           "CY2025Q1": ("2025-01-05", "2025-03-29", 1.0), "CY2025Q3": ("2025-06-22", "2025-09-13", 1.0)}
    rows, _, _ = _year_build(tmp_path, {"CAL": CALENDAR, "OLD": old}, date(2026, 11, 17))
    assert rows["OLD"]["latest_quarter"] in (None, "Q3 2025")


# B-282: the quarter a company's data stops at leaves the four the build reads.
def _sheets(ends):
    """{concept: {ticker: {period: fact}}} for balance sheets of 500 in assets, half of it equity, at {ticker: end}."""
    def facts(value):
        return {t: {f"CY{e[:4]}Q{(int(e[5:7]) + 2) // 3}I": (None, e, value) for e in es} for t, es in ends.items()}
    return {"Assets": facts(500.0), "StockholdersEquity": facts(250.0), "Liabilities": facts(250.0)}


SHEET_RATIOS = ("pb", "roe_pct", "roa_pct", "debt_to_equity")


def test_a_company_keeps_its_last_balance_sheet_when_its_quarter_leaves_the_window(tmp_path):
    q1 = CALENDAR.keys() - {"CY2026Q2", "CY2026Q3"}
    companies = {"CUR": CALENDAR, "NEE": {p: CALENDAR[p] for p in q1},  # its later 10-Qs aren't in SEC's data
                 "DTE": {p: CALENDAR[p] for p in ("CY2024", "CY2025")},  # nor is any quarter's revenue
                 "BIO": {p: CALENDAR[p] for p in q1}}  # no revenue since, but it does report
    extra = _sheets({"CUR": ["2026-03-31", "2026-09-30"], "NEE": ["2025-12-31", "2026-03-31"], "DTE": ["2026-03-31"], "BIO": ["2026-09-30"]})
    extra["StockholdersEquity"]["NEE"]["CY2025Q4I"] = (None, "2025-12-31", 200.0)
    del extra["Liabilities"]["CUR"]["CY2026Q3I"], extra["Liabilities"]["CUR"]["CY2026Q1I"]
    extra["Liabilities"]["CUR"]["CY2025Q4I"] = (None, "2025-12-31", 250.0)
    extra["NetIncomeLoss"] = {t: {"CY2025": _year(2025, 100.0)} for t in companies}
    dec, _, _ = _year_build(tmp_path, companies, date(2026, 12, 28), extra)
    today = date(2027, 1, 4)
    jan, _, sec = _year_build(tmp_path, companies, today, extra)
    assert [jan["NEE"][k] for k in SHEET_RATIOS[1:]] == [dec["NEE"][k] for k in SHEET_RATIOS[1:]] == pytest.approx([40, 20, 1])
    assert dec["NEE"]["revenue_ttm"] == 1060 and jan["NEE"]["revenue_ttm"] is jan["NEE"]["ttm_through"] is None  # withheld in both
    for s in ("NEE", "DTE"):
        row = sc.with_staleness(jan[s], today)
        assert (row["latest_quarter"], row["quarter_end"], row["quarter_stale"]) == ("Q1 2026", "2026-03-31", True)
        assert row["equity"] == 250 and all(row[f] is None for f in sc.QUARTER_FIGURES if f in row)
    # One with a newer balance sheet isn't stuck at its last quarter with revenue, and none is mixed with an old one
    assert jan["BIO"]["latest_quarter"] is None and jan["BIO"]["equity"] == 250
    assert jan["CUR"] == dec["CUR"] and jan["CUR"]["latest_quarter"] == "Q3 2026" and jan["CUR"]["debt_to_equity"] is None
    assert not {p for p in sec.periods if p.endswith("I")} - {f"CY{p}I" for p in ("2027Q1", "2026Q4", "2026Q3", "2026Q2", "2026Q1", "2025Q4")}


def test_equity_from_the_tags_used_where_stockholders_equity_is_missing(tmp_path):
    """B-295: AVGO, V, PG and CAT tag only the total with the minority's share, partnerships the partners' equity."""
    q3, q2, q1, q4 = "CY2026Q3I", "CY2026Q2I", "CY2026Q1I", "CY2025Q4I"
    ends = {q3: "2026-09-30", q2: "2026-06-30", q1: "2026-03-31", q4: "2025-12-31"}

    def sheet(**values):
        return {t: {p: (None, ends[p], v) for p, v in by.items()} for t, by in values.items()}

    names = ("PLAIN", "MINOR", "OTHER", "BOTH", "HIDDEN", "EARNS", "ZERO", "GAP", "ROUND", "LP", "LAG", "OLDSE")
    companies = {t: CALENDAR for t in names} | {"AGED": {p: f for p, f in CALENDAR.items() if p not in ("CY2026Q2", "CY2026Q3")}}
    total = {t: {q3: 250.0} for t in names if t not in ("LP", "LAG", "OLDSE")}
    extra = {
        "Assets": sheet(**{t: {q3: 500.0} for t in names}, AGED={q1: 500.0}),
        "Liabilities": sheet(**{t: {q3: 200.0} for t in names}, AGED={q1: 200.0}),
        "StockholdersEquity": sheet(BOTH={q3: 210.0}, ZERO={q4: 240.0}, OLDSE={q2: 205.0}),
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest":
            sheet(**total | {"ZERO": {q3: 250.0, q4: 240.0}, "LAG": {q2: 250.0}, "OLDSE": {q3: 250.0}, "AGED": {q1: 250.0}}),
        "MinorityInterest": sheet(MINOR={q3: 50.0}, BOTH={q3: 30.0}, HIDDEN={q4: 20.0}, AGED={q1: 50.0}),
        "OtherMinorityInterests": sheet(OTHER={q3: 50.0}),
        "PartnersCapital": sheet(LP={q3: 200.0}),
        "NetIncomeLoss": {t: {"CY2025": _year(2025, 100.0)} for t in companies},
        "ProfitLoss": {"GAP": {"CY2025": _year(2025, 110.0)}, "ROUND": {"CY2025": _year(2025, 100.01)}},
        "NetIncomeLossAttributableToNoncontrollingInterest":
            {"EARNS": {"CY2026Q2": ("2026-04-01", "2026-06-30", 3.0)}, "ZERO": {"CY2025": _year(2025, 3.0)}}}
    rows, _, _ = _year_build(tmp_path, companies, date(2027, 1, 4), extra)
    equity = {t: r["equity"] for t, r in rows.items()}
    assert equity == {
        "PLAIN": 250, "MINOR": 200, "OTHER": 200, "AGED": 200, "LP": 200, "ROUND": 250,
        "BOTH": 210,  # the company's own figure stands
        "ZERO": 250,  # both tags alike in December: no minority left
        "HIDDEN": None, "EARNS": None, "GAP": None,  # a minority interest whose amount the quarter doesn't give
        "LAG": None,  # not beside a newer quarter's liabilities
        "OLDSE": 205}  # as before
    assert [rows["MINOR"][k] for k in SHEET_RATIOS[1:]] == pytest.approx([50, 20, 1])
    assert rows["AGED"]["quarter_end"] == "2026-03-31"


def test_a_balance_sheet_goes_once_the_next_annual_report_is_overdue(tmp_path):
    companies = {"JUN": {"CY2025": _year(2025, 100.0, "06-30"), "CY2026": _year(2026, 120.0, "06-30")}}
    extra = _sheets({"JUN": ["2025-12-31"]})  # 465 days old on 10 April 2027
    kept = _year_build(tmp_path, companies, date(2027, 3, 31), extra)[0]["JUN"]
    assert (kept["equity"], kept["latest_quarter"]) == (250, "Q4 2025")
    gone = _year_build(tmp_path, companies, date(2027, 4, 12), extra)[0]["JUN"]
    assert (gone["revenue"], gone["equity"], gone["debt_to_equity"], gone["latest_quarter"]) == (120, None, None, None)
    # by the day within a quarter too: a September year end's sheet is 465 days old on 8 January 2027
    extra = _sheets({"JUN": ["2025-09-30"]})
    assert _year_build(tmp_path, companies, date(2026, 12, 28), extra)[0]["JUN"]["equity"] == 250
    assert _year_build(tmp_path, companies, date(2027, 1, 9), extra)[0]["JUN"]["equity"] is None


def test_an_aged_quarters_revenue_goes_at_the_same_age(tmp_path):
    companies = {"JUN": {"CY2025": _year(2025, 100.0, "06-30"), "CY2026": _year(2026, 120.0, "06-30"),
                         "CY2025Q3": ("2025-06-15", "2025-09-15", 30.0)}}
    assert _year_build(tmp_path, companies, date(2026, 12, 23))[0]["JUN"]["latest_quarter"] == "Q3 2025"
    assert _year_build(tmp_path, companies, date(2026, 12, 28))[0]["JUN"]["latest_quarter"] is None


def test_market_cap_from_sec_shares_where_yahoo_has_none(tmp_path):
    """B-297: Yahoo quotes MCY, WMK and NGL without a market cap. SEC's share count fills it for a company's
    own common shares only, never for a security that isn't the parent's common stock."""
    types = {"MCY": "Common Stock", "NGL": "MLP", "HAS": "Common Stock", "YRD": "ADR", "TPTS": "PUBLIC", "UHAL": "Common Stock",
             "UHAL.B": "Common Stock", "ASTI": "Common Stock", "OLD": "Common Stock", "NOSH": "Common Stock", "DOWN": "Common Stock",
             "QUIET": "Common Stock", "FUND": "Common Stock", "TWOD": "", "MCYN": "PUBLIC"}
    order = ["MCY", "NGL", "HAS", "YRD", "TPTS", "UHAL", "ASTI", "OLD", "NOSH", "DOWN", "QUIET", "FUND", "TWOD", "PCG-PE"]
    cik = {s: i for i, s in enumerate(order, 1)}
    today = datetime.now(UTC).date()
    now = today.year * 4 + (today.month - 1) // 3
    recent, old = (today - timedelta(days=40)).isoformat(), (today - timedelta(days=sc.STALE_QUARTER_DAYS + 1)).isoformat()

    class Sec:
        def company_tickers(self):
            return [{"cik": c, "ticker": s, "name": s} for s, c in cik.items()] \
                + [{"cik": cik["UHAL"], "ticker": "UHAL-B", "name": "UHAL"}, {"cik": cik["MCY"], "ticker": "MCYN", "name": "MCY"}]

        def frame(self, concept, unit, period, taxonomy="us-gaap"):
            assert (concept, unit, taxonomy) == ("EntityCommonStockSharesOutstanding", "shares", "dei")
            if period == f"{sc._period(now - 1)}I":  # an earlier report's count gives way to the newer one
                return {cik["MCY"]: {"val": 99.0, "end": old}}
            return {c: {"val": 50.0, "end": old if s == "OLD" else recent} for s, c in cik.items() if s != "NOSH"} \
                if period == f"{sc._period(now)}I" else {}

    asked = []

    class Yahoo:
        def market_caps(self, symbols):
            return {s: {"price": 10.0, "market_cap": 777.0 if s == "HAS" else None,
                        "quote_type": "ETF" if s == "FUND" else "EQUITY"} for s in symbols}, set()

        def get_history(self, symbol, start, end, interval="1d"):
            asked.append(symbol)
            assert start.date().isoformat() == recent
            if symbol == "DOWN":
                raise ProviderError("yahoo history DOWN: 429")
            split = 0.1 if symbol == "ASTI" else 0.0
            return [] if symbol == "QUIET" else [Bar(start, 10, 10, 10, 10, 1, split), Bar(start, 10, 10, 10, 10, 1)]

    class Directory:
        def symbol_directory(self):
            return {s: SymbolInfo(s, s, t) for s, t in types.items()}

    def rows(directory):
        svc = sc.ScreenerService(tmp_path, Sec(), Yahoo(), directory)
        svc._save({"version": sc.UNIVERSE_VERSION, "fiscal_year": 2025, "fundamentals_at": "", "fundamentals_ts": 0, "rows": [
            {"symbol": s, "cik": c, "revenue": 250.0, "net_income": 25.0, "net_income_ttm": 50.0, "equity": 100.0, "fcf": 5.0}
            for s, c in cik.items()]})
        svc.refresh_prices()
        return {r["symbol"]: r for r in svc.load()["rows"]}

    got = rows(Directory())
    assert {s: r["market_cap"] for s, r in got.items() if r["market_cap"] is not None} == {"MCY": 500.0, "NGL": 500.0, "HAS": 777.0}
    assert got["MCY"]["pe_ttm"] == 10 and got["MCY"]["pe"] == 20 and got["MCY"]["pb"] == 5 and got["MCY"]["ps"] == 2
    assert [got[s]["market_cap_source"] for s in ("MCY", "HAS", "PCG-PE")] == ["sec shares x price", "yahoo", None]
    # Only a common stock with a current count costs a request
    assert asked == ["MCY", "NGL", "ASTI", "DOWN", "QUIET"]

    class NoDirectory:
        def symbol_directory(self):
            raise ProviderError("finnhub /stock/symbol: rate limited")

    for directory in (NoDirectory(), None):  # what a symbol is isn't known: Yahoo's figures stand alone
        assert [s for s, r in rows(directory).items() if r["market_cap"] is not None] == ["HAS"]


def test_market_cap_lookups_are_capped(tmp_path, monkeypatch):
    """Yahoo leaving out every market cap must not become a request per company."""
    monkeypatch.setattr(sc, "MAX_CAP_LOOKUPS", 2)
    today = datetime.now(UTC).date()
    sec = SimpleNamespace(company_tickers=lambda: [], frame=lambda *a: {c: {"val": 5.0, "end": today.isoformat()} for c in range(5)})
    yahoo = SimpleNamespace(get_history=lambda s, start, end: [Bar(start, 1, 1, 1, 1, 1)])
    directory = SimpleNamespace(symbol_directory=lambda: {f"S{c}": SymbolInfo(f"S{c}", None, "Common Stock") for c in range(5)})
    svc = sc.ScreenerService(tmp_path, sec, yahoo, directory)
    quotes = {f"S{c}": {"price": 1.0, "market_cap": None, "quote_type": "EQUITY"} for c in range(5)}
    assert svc._shares_yahoo_lacks([{"symbol": f"S{c}", "cik": c} for c in range(5)], quotes, today) == {"S0": 5.0, "S1": 5.0}


# -- quote batches that fail during a refresh (B-309) -----------------------------------
class _FlakyYahoo:
    """Quotes for every symbol but those in `failed`."""
    def __init__(self):
        self.failed, self.price = set(), 10.0

    def market_caps(self, symbols):
        return {s: {"price": self.price, "market_cap": self.price * 100, "exchange": "NasdaqGS", "exchange_code": "NMS",
                    "quote_type": "EQUITY"} for s in symbols if s not in self.failed}, self.failed & set(symbols)


def _bare_universe(svc, symbols=("BIG", "MID", "NEW")):
    svc._save({"version": sc.UNIVERSE_VERSION, "fiscal_year": 2025, "fundamentals_at": "", "fundamentals_ts": 1e12, "rows": [
        {"symbol": s, "cik": i, "revenue": 500.0, "net_income": 100.0, "equity": 100.0, "fcf": 5.0} for i, s in enumerate(symbols)]})


def test_failed_prices_keep_the_previous_ones_and_are_due_again_soon(tmp_path, monkeypatch):
    yahoo = _FlakyYahoo()
    svc = sc.ScreenerService(tmp_path, None, yahoo)
    _bare_universe(svc)
    assert svc.status() == {"built": False}  # no prices yet: not ready to screen (B-272)
    yahoo.failed = {"NEW"}
    svc.refresh_prices()
    first_at = svc.status()["prices_at"]
    yahoo.failed, yahoo.price = {"BIG", "NEW"}, 20.0
    st = svc.refresh_prices()
    rows = {r["symbol"]: r for r in svc.load()["rows"]}
    assert (rows["BIG"]["price"], rows["BIG"]["pe"], rows["BIG"]["price_at"], rows["BIG"]["otc"]) == (10.0, 10.0, first_at, False)
    assert rows["MID"]["price"] == 20.0 and "price_at" not in rows["MID"] and rows["NEW"]["price"] is None
    assert (st["prices_not_current"], st["prices_missing"], st["prices_stale"]) == (2, 1, True)

    assert not svc.prices_due()  # not at once, but long before the usual 4 hours
    now = sc.time.time()
    monkeypatch.setattr(sc.time, "time", lambda: now + sc.PRICES_RETRY_S + 1)
    assert svc.prices_due()
    yahoo.failed = {"BIG", "MID", "NEW"}  # nothing answers: the prices are as old as they were
    before = st["prices_at"]
    st = svc.refresh_prices()
    assert st["prices_at"] == before and st["prices_not_current"] == 3
    assert {r["symbol"]: r.get("price_at") for r in svc.load()["rows"]} == {"BIG": first_at, "MID": before, "NEW": None}

    yahoo.failed = set()
    st = svc.refresh_prices()
    assert (st["prices_not_current"], st["prices_missing"], st["prices_stale"]) == (0, 0, False) and not svc.prices_due()
    recovered = svc.load()["rows"]
    _bare_universe(svc)
    svc.refresh_prices()
    assert recovered == svc.load()["rows"]  # exactly the rows of a refresh that never failed


def test_a_rebuild_keeps_the_previous_prices_until_new_ones_are_in(tmp_path):
    class Yahoo(_FakeYahoo):
        seen = None

        def market_caps(self, symbols):
            self.seen = svc.status()["built"] and [r["price"] for r in svc.load()["rows"]]
            return super().market_caps(symbols) if not self.down else ({}, set(symbols))

    yahoo = Yahoo()
    yahoo.down = False
    svc = sc.ScreenerService(tmp_path, _FakeSec(), yahoo)
    svc.build(today=date(2026, 10, 24))
    assert yahoo.seen is False  # a first build isn't built until its prices are in
    yahoo.down = True
    st = svc.build(today=date(2026, 10, 24))
    assert yahoo.seen == [10.0]
    row = svc.load()["rows"][0]
    assert row["price"] == 10.0 and row["market_cap"] == 4000.0 and row["pe"] == 20 and row["price_at"] == st["prices_at"]
    assert (st["built"], st["prices_not_current"], st["prices_missing"]) == (True, 1, 0)


def test_lost_prices_are_fetched_again_without_a_screen(make_argus, monkeypatch):
    a = make_argus()
    a.screener.yahoo = yahoo = _FlakyYahoo()
    _bare_universe(a.screener)
    yahoo.failed = {"BIG"}
    a.screener.refresh_prices()
    assert a.screen_stocks()["status"]["prices_missing"] == 1
    a.retry_screener_prices()
    assert not a.job_running("screener")  # a few minutes first
    yahoo.failed = set()
    a.screener._mem["prices_ts"] -= sc.PRICES_RETRY_S + 1
    a.retry_screener_prices()
    _wait(lambda: not a.job_running("screener"))
    assert a.screener_status()["prices_not_current"] == 0 and a.screen_stocks()["matches"] == 3
    a.screener._mem["prices_ts"] = 1  # merely old: the next screen refreshes them, not the retry
    a.retry_screener_prices()
    assert not a.job_running("screener")
