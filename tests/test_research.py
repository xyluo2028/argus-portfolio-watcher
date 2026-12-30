from datetime import date

import pandas as pd
import pytest

from argus.services import research as r


def _st(**years):
    """Statements with two fiscal years: each kwarg row=(latest, prior)."""
    bs_rows = {"Total Assets", "Long Term Debt", "Current Assets", "Current Liabilities", "Ordinary Shares Number",
               "Working Capital", "Retained Earnings", "Total Liabilities Net Minority Interest"}
    cf_rows = {"Operating Cash Flow"}
    out = {"years": ["2026-01-31", "2025-01-31"], "balance": {}, "income": {}, "cashflow": {}}
    for k, v in years.items():
        name = k.replace("_", " ")
        part = "balance" if name in bs_rows else "cashflow" if name in cf_rows else "income"
        out[part][name] = list(v)
    return out


GOOD = _st(Net_Income=(120, 100), Total_Assets=(1000, 1000), Operating_Cash_Flow=(150, 110),
           Long_Term_Debt=(100, 200), Current_Assets=(500, 400), Current_Liabilities=(200, 200),
           Ordinary_Shares_Number=(100, 100), Total_Revenue=(800, 700), Gross_Profit=(400, 300))


def test_piotroski_all_pass_and_missing_lines_are_unknown():
    p = r.piotroski(GOOD)
    assert (p["score"], p["out_of"], p["label"]) == (9, 9, "strong")
    partial = {**GOOD, "balance": {k: v for k, v in GOOD["balance"].items() if k != "Current Assets"}}
    p2 = r.piotroski(partial)
    assert p2["out_of"] == 8 and next(t for t in p2["tests"] if "Current ratio" in t["test"])["pass"] is None
    assert r.piotroski({"years": ["2026"]})["available"] is False


def test_piotroski_counts_failures():
    bad = _st(Net_Income=(-50, 10), Total_Assets=(1000, 1000), Operating_Cash_Flow=(-20, 5),
              Long_Term_Debt=(300, 100), Current_Assets=(300, 400), Current_Liabilities=(300, 200),
              Ordinary_Shares_Number=(130, 100), Total_Revenue=(600, 700), Gross_Profit=(200, 300))
    p = r.piotroski(bad)
    passed = [t["test"] for t in p["tests"] if t["pass"]]
    # Losing less cash (-20) than accounting profit (-50) still passes the accrual test, as Piotroski defines it.
    assert passed == ["Cash flow exceeds net income (quality of earnings)"] and p["label"] == "weak"


def test_altman_z_zones():
    st = _st(Total_Assets=(1000, 1000), Working_Capital=(200, 0), Retained_Earnings=(300, 0), EBIT=(150, 0),
             Total_Liabilities_Net_Minority_Interest=(500, 0), Total_Revenue=(1000, 0))
    z = r.altman_z(st, market_cap=1500)
    expected = 1.2 * 0.2 + 1.4 * 0.3 + 3.3 * 0.15 + 0.6 * 3.0 + 1.0
    assert z["z"] == pytest.approx(expected) and z["zone"] == "safe"
    assert r.altman_z(st, market_cap=None)["available"] is False
    assert r.altman_z(st, 1500, sector="Financial Services")["caveat"]


def test_insider_summary_counts_only_open_market_trades():
    rows = [
        {"name": "A", "change": -1000, "transactionPrice": 50, "transactionCode": "S", "transactionDate": "2026-09-01"},
        {"name": "B", "change": 200, "transactionPrice": 40, "transactionCode": "P", "transactionDate": "2026-08-01"},
        {"name": "C", "change": 5000, "transactionPrice": 0, "transactionCode": "A", "transactionDate": "2026-07-01"},
        {"name": "D", "change": -999, "transactionPrice": 10, "transactionCode": "S", "transactionDate": "2025-01-01"},  # too old
    ]
    s = r.insider_summary(rows, today=date(2026, 10, 9))
    assert s["since"] == "2025-10-09"
    assert (s["buy_count"], s["buy_value"], s["sell_count"], s["sell_value"]) == (1, 8000, 1, 50000)
    assert [x["kind"] for x in s["recent"]] == ["Sale", "Buy", "Award"]


def _trade(name, change, share, code="S", day="2026-09-01", **kw):
    return {"name": name, "change": change, "share": share, "transactionCode": code, "transactionPrice": 50,
            "transactionDate": day, "filingDate": "2026-09-03", "isDerivative": False} | kw


def _insider_rows(*rows):
    """Finnhub lists the newest row first."""
    return r.insider_summary(list(rows), today=date(2026, 10, 9))["recent"]


def test_insider_day_change_covers_all_the_days_lots():
    got = _insider_rows(_trade("A", -494, 236), _trade("A", -3023, 730), _trade("A", -2222, 3752), _trade("A", -1247, 5974),
                        _trade("A", -779, 7221, day="2026-08-01"))  # 730: Finnhub rounds fractions, off by one is the same holding
    assert [x["held_after"] for x in got] == [236, 730, 3752, 5974, 7221]
    assert [x["day_change_pct"] for x in got[:4]] == [pytest.approx((236 / 7221 - 1) * 100)] * 4
    assert got[4]["day_change_pct"] == pytest.approx(-779 / 8000 * 100)  # another day stands alone
    assert _insider_rows(_trade("B", 200, 1000, "P"))[0]["day_change_pct"] == pytest.approx(25)


def test_insider_day_change_counts_an_exercise_sold_the_same_day():
    """The option row counts units of the option, not shares: it has no percentage and stays out of the sum."""
    option, sale, exercised = _insider_rows(_trade("A", -2000, 39000, "M", isDerivative=True), _trade("A", -2000, 25000),
                                            _trade("A", 2000, 27000, "M"))
    assert (option["held_after"], option["day_change_pct"]) == (39000, None)
    assert sale["day_change_pct"] == 0 and exercised["day_change_pct"] is None


@pytest.mark.parametrize("rows", [
    [_trade("A", -400, 72000), _trade("A", -80, 4900)],  # two accounts
    [_trade("A", -100, 800), _trade("A", -100, 900), _trade("A", -100, 800), _trade("A", -100, 900)],  # filing and its amendment
    [_trade("A", -100, None)], [_trade("A", -100, 800), _trade("A", -100, None)], [_trade("A", None, 800)],  # missing figure
    [_trade("A", 500, 500, "P")],  # nothing held before
    [_trade("A", -100, 0), _trade("A", 100, 101, "M")],  # a rounding remainder isn't a holding
])
def test_insider_day_change_is_blank_when_the_rows_dont_add_up(rows):
    assert {x["day_change_pct"] for x in _insider_rows(*rows)} == {None}


def test_valuation_bands_percentile_and_losses_left_out():
    hist = [{"period": f"{y}-{m:02d}-28", "v": v} for (y, m), v in zip(
        [(2022, 3), (2022, 6), (2022, 9), (2023, 3), (2024, 3), (2025, 3), (2026, 3)], [40, 30, -5, 20, 50, 60, 10])]
    b = r.valuation_bands({"peTTM": hist}, {"peTTM": 25.0}, today=date(2026, 10, 9))
    pe = b[0]
    assert pe["label"] == "P/E" and pe["min"] == 10 and pe["max"] == 60 and pe["points"] == 6  # -5 dropped
    assert pe["percentile"] == pytest.approx(2 / 6 * 100)  # 10 and 20 are at or below 25


def test_band_rerated_at_a_new_current_value():
    hist = [{"period": f"{y}-03-28", "v": v} for y, v in zip(range(2021, 2027), [40, 30, -5, 20, 50, 10])]
    pe = r.valuation_bands({"peTTM": hist}, {"peTTM": 25.0}, today=date(2026, 10, 9))[0]
    moved = r.with_current(pe, 45.0)
    assert moved["current"] == 45.0 and moved["percentile"] == pytest.approx(3 / 4 * 100)  # 2021 is outside 5 years
    assert r.with_current(pe, None)["percentile"] is None and moved["median"] == pe["median"]


def test_tone():
    assert r.tone("Nvidia beats estimates, shares surge on record growth")["label"] == "positive"
    assert r.tone("Shares plunge after guidance cut and SEC probe")["label"] == "negative"
    assert r.tone("Company to present at conference")["label"] == "neutral"


def test_tone_analyst_actions():  # B-226
    wf = "Wells Fargo Cuts T-Mobile Stock to Underweight, Calling Starlink a “Negative Catalyst”"
    # The summary's upbeat words don't outvote the action in the headline.
    t = r.tone(f"{wf}. Subscriber growth stays strong and record gains continue.", headline=wf)
    assert t["label"] == "negative" and t["score"] == -1.0 and t["analyst_action"] == "down"
    assert r.tone(wf)["label"] == "negative"
    assert r.tone("Morgan Stanley Upgrades X to Overweight")["label"] == "positive"
    assert r.tone("Sell T-Mobile Stock, Says Wells Fargo. Yes, It's SpaceX's Starlink.")["label"] == "negative"
    assert r.tone("Wells Fargo Downgrades T-Mobile US to Underweight, Lowers Price Target to $156")["label"] == "negative"
    assert r.tone("Analyst raises Apple to buy on services strength")["label"] == "positive"
    assert r.tone("Starlink is a threat; negative read for carriers")["label"] == "negative"
    assert r.tone("Firm reiterates sell rating")["label"] == "negative"
    assert r.tone("Firm starts coverage with buy rating, sees overweight upside")["label"] == "positive"
    assert r.tone("Stock slips as shares slip further")["label"] == "negative"
    # A roundup naming both an upgrade and a downgrade isn't one action.
    assert "analyst_action" not in r.tone("Micron upgraded, Instacart downgraded: Wall Street's top analyst calls")


def test_analyst_action_needs_an_action_not_a_look_back():  # B-235
    old = "Musk: Second SpaceX Launchpad Operational 'Next Month.' That T-Mobile Downgrade Looks Downright Prescient"
    assert r.analyst_action(old) is None and "analyst_action" not in r.tone(old)
    assert r.analyst_action("Why the downgrade of Apple was wrong") is None
    assert r.analyst_action("Carriers brace for an iPhone upgrade cycle") is None
    assert r.analyst_action("Downgrade: Wells Fargo moves T-Mobile to underweight") == "down"
    assert r.analyst_action("Upgrade to Buy for Apple at Jefferies") == "up"
    assert r.analyst_action("T-Mobile upgraded to Overweight at Morgan Stanley") == "up"
    assert r.analyst_action("Wells Fargo downgrades T-Mobile") == "down"


def test_growth_profile_history_and_forward():
    quarterly = [{"period_end": f"{y}-{m:02d}-28", "revenue": rev, "net_income": ni, "gross_margin_pct": 60.0}
                 for (y, m), rev, ni in zip([(2025, 3), (2025, 6), (2025, 9), (2025, 12), (2026, 3), (2026, 6)],
                                            [100, 110, 120, 130, 150, 165], [10, 11, 12, 13, 20, 22])]
    annual = [{"period_end": f"{y}-12-31", "revenue": rev, "net_income": rev / 10}
              for y, rev in [(2020, 100), (2021, 120), (2022, 150), (2023, 200), (2024, 260), (2025, 330)]]
    analyst = {"revenue_estimate": {"0y": {"avg": 700.0, "low": 650.0, "high": 750.0, "growth": 0.4, "numberOfAnalysts": 9}},
               "earnings_estimate": {"0y": {"avg": 2.0, "growth": 0.5, "numberOfAnalysts": 8, "yearAgoEps": 1.33}},
               "growth_estimates": {"0y": {"stockTrend": 0.5, "indexTrend": 0.12}, "LTG": {"stockTrend": None, "indexTrend": 0.1}}}
    g = r.growth_profile(quarterly, annual, {"eps_growth_5y_pct": 30.0, "peg": 0.8}, analyst)
    q = g["quarters"][0]  # newest first
    assert q["period_end"] == "2026-06-28" and q["revenue_yoy_pct"] == pytest.approx(50) and q["net_income_yoy_pct"] == pytest.approx(100)
    assert g["quarters"][-1]["revenue_yoy_pct"] is None  # nothing a year before the oldest quarter
    assert g["filed_cagr"]["revenue_5y"] == pytest.approx(((330 / 100) ** (1 / 5) - 1) * 100)
    assert g["filed_cagr"]["revenue_3y"] == pytest.approx(((330 / 150) ** (1 / 3) - 1) * 100)
    assert g["reported"]["eps_5y"] == 30.0 and g["peg"] == 0.8
    fy = next(f for f in g["forward"] if f["horizon"] == "0y")
    assert (fy["revenue_growth_pct"], fy["eps_growth_pct"], fy["index_eps_growth_pct"]) == pytest.approx((40, 50, 12))
    assert [f["horizon"] for f in g["forward"]] == ["0y"]  # LTG has only the index's figure: skipped


class _ColdFinnhub:
    """Fundamentals provider and ratio history in one, like Finnhub's /stock/metric."""
    name = "finnhub"

    def __init__(self):
        self.metric_calls, self.fail = 0, False
        self.series = {k: [{"period": f"{y}-{m:02d}-28", "v": v + y - 2021 + m / 10}
                           for y in range(2021, 2026) for m in (3, 6, 9, 12)]
                       for k, v in (("peTTM", 20.0), ("psTTM", 2.0), ("pb", 3.0), ("evEbitdaTTM", 12.0))}
        self._fetched = False

    def get_metrics(self, symbol):
        from argus.providers.base import ProviderError
        self.metric_calls += 1
        if self.fail:
            raise ProviderError("finnhub: 429 rate limited")
        self._fetched = True
        return {"pe_ttm": 22.0, "ps_ttm": 2.1204, "pb": 4.0, "ev_ebitda": 14.0,
                "revenue_growth_q_yoy_pct": 18.31, "revenue_growth_yoy_pct": 25.0}

    def ratio_series(self, symbol):
        if not self._fetched:
            self.get_metrics(symbol)
        return self.series

    def insider_transactions(self, symbol, since):
        return []


def test_research_cold_fundamentals_are_fetched_and_partial_results_not_kept(make_argus):
    fh = _ColdFinnhub()
    a = make_argus(fundamentals=[fh])
    a.market.directory = fh
    assert a.market.cached_fundamentals(["BCRX"]) == {}  # cold cache

    fh.fail = True  # the first build hits a rate limit: nothing to fill the bands with
    first = a.research("BCRX")
    assert first["partial"] and all(b["current"] is None for b in first["valuation"] or [{"current": None}])
    assert a.research("BCRX")["as_of"] == first["as_of"]  # kept briefly, not rebuilt on every call
    a._research["BCRX"] = (a._research["BCRX"][0] - a.RESEARCH_RETRY_S - 1, first)  # ...but not as final

    fh.fail = False
    fh.metric_calls = 0
    out = a.research("BCRX")
    bands = {b["key"]: b for b in out["valuation"]}
    assert bands["psTTM"]["current"] == 2.1204 and bands["psTTM"]["percentile"] is not None
    assert bands["peTTM"]["current"] == 22.0 and bands["evEbitdaTTM"]["current"] == 14.0
    assert out["growth"]["reported"]["revenue_q_yoy"] == 18.31
    assert fh.metric_calls == 1  # the ratio history came with the fundamentals call
    assert not out["partial"] and "fundamentals" not in out["errors"]
    assert a.market.cached_fundamentals(["BCRX"])["BCRX"]["metrics"]["ps_ttm"] == 2.1204  # stored

    # A complete result is cached for the hour; a warm build doesn't refetch fundamentals.
    assert a.research("BCRX")["as_of"] == out["as_of"]
    a.research("BCRX", refresh=True)
    assert fh.metric_calls == 1


def _month(period, sb=0, b=0, h=0, s=0, ss=0):
    return {"period": period, "strongBuy": sb, "buy": b, "hold": h, "sell": s, "strongSell": ss}


def test_analyst_consensus_all_buys_is_never_none():
    # INOD: Yahoo sends recommendationKey "none" and no mean while 4 analysts rate it a buy.
    info = {"recommendationKey": "none", "recommendationMean": None, "numberOfAnalystOpinions": 4}
    c = r.analyst_consensus(info, [_month("0m", sb=1, b=3)])
    assert c == {"count": 4, "rating": "buy", "rating_mean": 1.75, "rating_source": "counts", "target_count": 4}
    assert r.analyst_consensus(info, [_month("0m", sb=3, b=1)])["rating"] == "strong_buy"


def test_analyst_consensus_comes_from_the_counts_not_yahoo_headline():
    # KRYS: Yahoo says "strong buy", mean 1.25, 9 analysts; the counts beside it are 1 strong buy, 10 buy, 1 hold.
    info = {"recommendationKey": "strong_buy", "recommendationMean": 1.25, "numberOfAnalystOpinions": 9}
    trend = [_month("-1m", sb=5, b=1), _month("0m", sb=1, b=10, h=1)]
    c = r.analyst_consensus(info, trend)
    assert (c["count"], c["rating"], c["rating_mean"], c["rating_source"]) == (12, "buy", 2.0, "counts")
    assert c["target_count"] == 9  # Yahoo's count is the number of price targets
    assert r.analyst_consensus({}, [_month("0m", h=2, s=3, ss=1)])["rating"] == "sell"


def test_analyst_consensus_falls_back_to_yahoo_without_counts():
    info = {"recommendationKey": "hold", "recommendationMean": 2.8, "numberOfAnalystOpinions": 5}
    assert r.analyst_consensus(info, []) == {"count": 5, "rating": "hold", "rating_mean": 2.8,
                                             "rating_source": "yahoo", "target_count": 5}
    # "none" with a mean: label the mean rather than show "none"
    assert r.analyst_consensus(info | {"recommendationKey": "none", "recommendationMean": 1.9}, [])["rating"] == "buy"
    assert r.analyst_consensus({}, [_month("0m")])["rating"] is None  # no coverage at all


def test_revision_counts_flagged_when_7_days_exceed_30_days():  # B-112
    revs = {
        "0q": {"upLast7days": 0.0, "upLast30days": 0.0, "downLast30days": 16.0, "downLast7Days": 18.0, "currency": "USD"},
        "+1q": {"upLast7days": 1.0, "upLast30days": 0.0, "downLast30days": 2.0, "downLast7Days": 2.0},
        "0y": {"upLast7days": 0.0, "upLast30days": 1.0, "downLast30days": 1.0, "downLast7Days": 1.0},
        "+1y": {"upLast7days": None, "upLast30days": 3.0, "downLast30days": None, "downLast7Days": 1.0},
    }
    out = r.check_revisions(revs)
    assert out["0q"]["revisions_consistent"] is False and "down 18 in 7 days > 16 in 30 days" in out["0q"]["revisions_note"]
    assert out["+1q"]["revisions_consistent"] is False and "up 1 in 7 days > 0 in 30 days" in out["+1q"]["revisions_note"]
    # a consistent period keeps its counts and carries no note; a missing count isn't a contradiction
    assert out["0y"] == revs["0y"] | {"revisions_consistent": True, "revisions_note": None}
    assert out["+1y"]["revisions_consistent"] is True
    assert out["0q"]["downLast30days"] == 16.0  # the raw counts stay for whoever wants them
    assert r.check_revisions(None) is None


# -- B-059: tone and brief headlines count only items about the company --------------------------

def test_short_names_strip_legal_suffixes():
    assert r.short_names("NVIDIA Corporation") == ["NVIDIA"]
    assert r.short_names("Rambus Inc.") == ["Rambus"]
    assert r.short_names("Adobe Inc") == ["Adobe"]
    assert r.short_names("Meta Platforms, Inc.") == ["Meta Platforms", "Meta"]
    assert r.short_names("The Home Depot, Inc.") == ["Home Depot"]  # "Home" alone is too generic
    assert r.short_names("Alphabet Inc. Class A") == ["Alphabet"]
    assert r.short_names("Brookfield Asset Management Holdings Ltd.") == ["Brookfield Asset Management", "Brookfield"]
    assert r.short_names("Coca-Cola Company (The)") == ["Coca-Cola"]
    assert r.short_names(None) == []


def test_about_matcher_names_the_company_not_others():
    about = r.about_matcher("NVDA", ["NVIDIA Corporation"])
    assert about("Nvidia issues fast-vesting stock grants to retain staff")  # case-insensitive short name
    assert about("Dow Jones Top Movers: NVDA, COIN slide")
    assert not about("Argan Q3 Earnings Call Highlights")
    assert not about("4 Monthly Dividend Stocks to Buy That Yield 5% to 10%")
    assert not about("NVDAX fund flows")  # the ticker as a whole word only
    rmbs = r.about_matcher("RMBS", ["Rambus Inc."])
    assert rmbs("Rambus falls after guidance") and not rmbs("Micron soars on HBM demand")
    # One-letter tickers only in ticker form, not as a capital letter in a sentence.
    o = r.about_matcher("O", ["Realty Income Corporation"])
    assert o("Realty Income raises its dividend") and o("Buy $O for income") and o("NYSE: O hits a high")
    assert not o("O Canada: Verizon free cash flow climbs") and not o("Income stocks to buy")
    assert r.about_matcher("BRK-B", [None])("Berkshire (BRK.B) buys more")


def test_short_names_drop_trailing_country_word():
    # B-224: headlines say "T-Mobile", not "T-Mobile US".
    assert r.short_names("T-Mobile US, Inc.") == ["T-Mobile US", "T-Mobile"]
    assert r.short_names("Cheniere Energy, Inc.") == ["Cheniere Energy", "Cheniere"]
    # Not when what's left is too short or a generic word.
    assert r.short_names("Bank USA") == ["Bank USA"]
    assert r.short_names("Energy US Inc") == ["Energy US"]
    assert r.short_names("AB US Inc") == ["AB US"]
    tmus = r.about_matcher("TMUS", ["T-Mobile US, Inc."])
    assert tmus("Wells Fargo Cuts T-Mobile Stock to Underweight") and tmus("Sell T-Mobile Stock, Says Wells Fargo")
    assert not tmus("Verizon adds subscribers")
    lng = r.about_matcher("LNG", ["Cheniere Energy, Inc."])
    assert lng("Cheniere beats estimates") and not lng("Energy stocks rally")


class _News:
    def __init__(self, items):
        self.items = items

    def company_news(self, symbol, start, end):
        return self.items

    def earnings_calendar(self, symbol, start, end):
        return []


class _Directory:
    def __init__(self, names):
        self.names = names

    def symbol_directory(self):
        from argus.providers.base import SymbolInfo
        return {s: SymbolInfo(s, n, "Common Stock") for s, n in self.names.items()}


def _item(i, headline, summary=""):
    from datetime import UTC, datetime, timedelta
    ts = int((datetime.now(UTC) - timedelta(hours=i + 1)).timestamp())
    return {"datetime": ts, "headline": headline, "summary": summary, "source": "Wire", "url": f"u{i}", "related": "BCRX"}


BCRX_NEWS = [_item(0, "Pfizer soars on record quarter"),  # another company only: excluded
             _item(1, "BioCryst beats estimates"),  # the short name: kept, positive
             _item(2, "Biotech roundup", "BCRX fell after the FDA delayed a decision"),  # the ticker in the summary
             _item(3, "Moderna jumps, Novavax surges")]


def test_research_tone_counts_only_items_about_the_company(make_argus):
    fh = _ColdFinnhub()
    a = make_argus(fundamentals=[fh])
    a.market.directory = _Directory({"BCRX": "BioCryst Pharmaceuticals, Inc."})
    a.events.finnhub = _News(BCRX_NEWS)
    out = a.research("BCRX")
    assert [n["about"] for n in out["news"]] == [False, True, True, False]  # all still listed
    assert out["news_tone"] == {"positive": 1, "neutral": 0, "negative": 1, "considered": 2, "total": 4}


def test_brief_headlines_are_about_the_holding(make_argus):
    from datetime import UTC, datetime, timedelta
    from argus.services.portfolio import TxnInput
    from tests.test_p2 import FakeQuotes

    a = make_argus([FakeQuotes("fake", {"BCRX": (11, 10), "SPY": (500, 495)})])
    a.market.directory = _Directory({"BCRX": "BioCryst Pharmaceuticals, Inc."})
    a.events.finnhub = _News(BCRX_NEWS)
    a.portfolios.create_portfolio("p")
    a.portfolios.add_transactions("p", [TxnInput("BUY", "BCRX", datetime.now(UTC) - timedelta(days=30), 10, 9)])
    got = a.daily_brief("p")["headlines"]["BCRX"]
    # Headline mentions first, then the summary-only one; the Pfizer and Moderna stories are left out.
    assert [n["headline"] for n in got] == ["BioCryst beats estimates", "Biotech roundup"]


# -- B-225: the brief's headlines cover every holding and the last session on a weekend ------------

class _NewsBySymbol:
    def __init__(self, items):
        self.items, self.calls = items, []

    def company_news(self, symbol, start, end):
        self.calls.append(symbol)
        return self.items.get(symbol, [])

    def earnings_calendar(self, symbol, start, end):
        return []


def _brief_portfolio(make_argus, quotes, names, news):
    from datetime import UTC, datetime, timedelta
    from argus.services.portfolio import TxnInput
    from tests.test_p2 import FakeQuotes

    a = make_argus([FakeQuotes("fake", quotes | {"SPY": (500, 495)})])
    a.market.directory = _Directory(names)
    a.events.finnhub = _NewsBySymbol(news)
    a.portfolios.create_portfolio("p")
    a.portfolios.add_transactions("p", [TxnInput("BUY", s, datetime.now(UTC) - timedelta(days=30), 10, 9)
                                        for s in quotes])
    return a


def test_brief_headlines_cover_every_holding(make_argus):
    # Seven holdings: the middle mover (the 4th by change) used to get none.
    moves = {"AAA": (13, 10), "BBB": (12, 10), "CCC": (11, 10), "DDD": (10.1, 10), "EEE": (9, 10),
             "FFF": (8, 10), "GGG": (7, 10)}
    names = {s: f"{s.title()}corp Inc." for s in moves}
    news = {s: [_item(i, f"{s.title()}corp story {i}") for i in range(3)] for s in moves}
    a = _brief_portfolio(make_argus, moves, names, news)
    got = a.daily_brief("p")["headlines"]
    assert set(got) == set(moves)
    assert [n["headline"] for n in got["DDD"]] == ["Dddcorp story 0", "Dddcorp story 1"]  # two each, newest first


def test_brief_headlines_cap_by_biggest_absolute_move(make_argus):
    from argus import app as app_mod
    moves = {f"S{i:02d}": (10 + (i if i % 2 else -i) / 10, 10) for i in range(1, 16)}  # 15 holdings
    names = {s: f"{s}corp Inc." for s in moves}
    a = _brief_portfolio(make_argus, moves, names, {s: [_item(0, f"{s}corp news")] for s in moves})
    got = a.daily_brief("p")["headlines"]
    assert len(got) == app_mod.BRIEF_HEADLINE_SYMBOLS
    assert set(got) == {f"S{i:02d}" for i in range(4, 16)}  # the three smallest moves are left out


def test_brief_headlines_on_a_weekend_keep_fridays_session(make_argus, monkeypatch):
    """A Sunday-evening brief: Friday's session news for a holding that barely moved, and what came after
    Friday's close, are in; a crowd of weekend items doesn't push them out; Thursday's are too old."""
    from datetime import UTC, datetime
    from argus import app as app_mod

    sunday = datetime(2026, 12, 7, 2, 13, tzinfo=UTC)  # Sunday 21:13 New York
    real = app_mod.market_status
    monkeypatch.setattr(app_mod, "market_status", lambda now=None: real(now or sunday))

    def at(y, mo, d, h, mi, headline):
        return {"datetime": int(datetime(y, mo, d, h, mi, tzinfo=UTC).timestamp()), "headline": headline,
                "summary": "", "source": "Wire", "url": headline}
    roundups = [at(2026, 12, 6, 12, i, f"Weekend market roundup {i}") for i in range(40)]
    news = {
        "INTU": roundups + [at(2026, 12, 4, 19, 12, "Intuit Cuts Revenue Outlook"),
                            at(2026, 12, 3, 15, 0, "Intuit old news from Thursday")],
        "LNG": roundups + [at(2026, 12, 4, 22, 59, "Cheniere Energy to join the S&P 500")],
        "META": [at(2026, 12, 6, 14, 0, "Meta launches a new model")],
    }
    names = {"INTU": "Intuit Inc.", "LNG": "Cheniere Energy, Inc.", "META": "Meta Platforms, Inc."}
    a = _brief_portfolio(make_argus, {"META": (11, 10), "LNG": (10.05, 10), "INTU": (9.98, 10)}, names, news)
    got = a.daily_brief("p")["headlines"]
    assert [n["headline"] for n in got["INTU"]] == ["Intuit Cuts Revenue Outlook"]
    assert [n["headline"] for n in got["LNG"]] == ["Cheniere Energy to join the S&P 500"]
    assert [n["headline"] for n in got["META"]] == ["Meta launches a new model"]
    assert len(a.events.finnhub.calls) <= 6  # one fetch each, plus the session's days when the answer stops short


# -- B-244: a bundle whose Yahoo sections came back empty is a failure, cached only briefly ---------

class _Yahoo:
    name = "yahoo"

    def __init__(self, info, analyst):
        self.info, self.analyst, self.calls = info, analyst, 0

    def get_info(self, symbol, refresh=False):
        self.calls += 1
        return self.info

    def get_analyst(self, symbol, refresh=False):
        return self.analyst

    def get_statements(self, symbol):
        return {}


NXPI_INFO = {"quoteType": "EQUITY", "maxAge": 86400, "longName": "NXP Semiconductors N.V.", "numberOfAnalystOpinions": 28,
             "targetMeanPrice": 300.89, "recommendationKey": "buy", "recommendationMean": 1.9}
NXPI_ANALYST = {"recommendations": [_month("0m", sb=8, b=14, h=6)], "eps_trend": {"0y": {"current": 11.2}},
                "eps_revisions": None, "institutions": None}


def test_research_empty_yahoo_sections_are_errors_and_refetched(make_argus):
    fh = _ColdFinnhub()
    a = make_argus(fundamentals=[fh])
    a.market.directory = fh
    a.market.profile_provider = y = _Yahoo({}, {k: None for k in NXPI_ANALYST})

    first = a.research("NXPI")
    assert first["partial"] and "info" in first["errors"] and "analyst" in first["errors"]
    assert a.research("NXPI")["as_of"] == first["as_of"]  # kept briefly...
    a._research["NXPI"] = (a._research["NXPI"][0] - a.RESEARCH_RETRY_S - 1, first)  # ...then rebuilt

    y.info, y.analyst = NXPI_INFO, NXPI_ANALYST
    out = a.research("NXPI")
    assert out["as_of"] != first["as_of"] and not out["partial"]
    assert "info" not in out["errors"] and "analyst" not in out["errors"]
    assert out["analysts"]["target_mean"] == 300.89 and out["analysts"]["count"] == 28
    calls = y.calls
    assert a.research("NXPI")["as_of"] == out["as_of"] and y.calls == calls  # a full bundle keeps the hour


def test_research_funds_and_uncovered_stocks_without_analysts_are_not_flagged(make_argus):
    fh = _ColdFinnhub()
    a = make_argus(fundamentals=[fh])
    a.market.directory = fh
    empty = {k: None for k in NXPI_ANALYST}
    a.market.profile_provider = _Yahoo({"quoteType": "ETF", "longName": "SPDR S&P 500 ETF"}, empty)
    out = a.research("SPY")
    assert out["fund"] and not out["errors"].get("analyst") and not out["errors"].get("info") and not out["partial"]

    a.market.profile_provider = _Yahoo({"quoteType": "EQUITY", "longName": "Tiny Co"}, empty)  # no coverage
    out = a.research("TINY")
    assert "analyst" not in out["errors"] and not out["partial"]


# What yfinance returns when Yahoo refuses both requests behind `info`, or only the company summary (B-296).
INFO_STUB = {"trailingPegRatio": None}
INFO_QUOTE_ONLY = {"symbol": "NXPI", "quoteType": "EQUITY", "longName": "NXP Semiconductors N.V.", "marketCap": 6.8e10,
                   "averageAnalystRating": "1.9 - Buy", "trailingPegRatio": None}


@pytest.mark.parametrize("failed", [{}, INFO_STUB, {"trailingPegRatio": 1.4}, INFO_QUOTE_ONLY])
def test_yahoo_does_not_keep_an_empty_answer(monkeypatch, failed):
    from argus.providers import yahoo

    real = {"quoteType": "EQUITY", "maxAge": 86400, "trailingPegRatio": None}  # sparse, but Yahoo's
    answers = [failed, real]

    class T:
        def __init__(self, sym):
            self.info = answers.pop(0)
    monkeypatch.setattr(yahoo, "_yf", lambda: type("yf", (), {"Ticker": T}))
    p = yahoo.YahooProvider()
    assert p.get_info("NXPI") == {} and p.get_info("NXPI") == real
    assert p.get_info("NXPI") == real  # a real answer is kept
    calls = []
    monkeypatch.setattr(yahoo, "_yf", lambda: type("yf", (), {"Ticker": lambda s: calls.append(s) or object()}))
    p.get_analyst("NXPI")
    p.get_analyst("NXPI")
    assert len(calls) == 2  # all-empty analyst data is asked for again


def test_research_marks_inconsistent_estimate_revisions(make_argus):  # B-112
    fh = _ColdFinnhub()
    a = make_argus(fundamentals=[fh])
    a.market.directory = fh
    revs = {"0q": {"upLast7days": 0.0, "upLast30days": 0.0, "downLast30days": 16.0, "downLast7Days": 18.0},
            "0y": {"upLast7days": 1.0, "upLast30days": 2.0, "downLast30days": 1.0, "downLast7Days": 0.0}}
    a.market.profile_provider = _Yahoo(NXPI_INFO, NXPI_ANALYST | {"eps_revisions": revs})
    got = a.research("NXPI")["estimates"]["revisions"]
    assert got["0q"]["revisions_consistent"] is False and got["0q"]["revisions_note"]
    assert got["0y"]["revisions_consistent"] is True and got["0y"]["revisions_note"] is None


# -- B-276: an answer with only some of its parts filled isn't complete ----------------------------

class _Ticker:
    """yfinance as it behaves: a failed request is an empty frame, and "no estimates" is a frame with the
    periods but no columns. The index's growth comes back even when the company's requests failed."""
    info: dict = {}
    ratings, estimates = True, True  # True: filled; False: the request failed; None: Yahoo has none
    calls: list = []

    def __init__(self, symbol):
        self.symbol = symbol

    @property
    def recommendations(self):
        _Ticker.calls.append(self.symbol)
        return pd.DataFrame([_month("0m", sb=4, b=15, h=10)] if self.ratings else [])

    @property
    def eps_trend(self):
        periods = pd.Index(["0q", "+1q", "0y", "+1y"], name="period")
        if self.estimates is False:
            return pd.DataFrame()
        return pd.DataFrame({"current": [4.4, 4.0, 15.2, 18.33]} if self.estimates else {}, index=periods)

    eps_revisions = revenue_estimate = earnings_estimate = institutional_holders = pd.DataFrame()
    growth_estimates = pd.DataFrame({"indexTrend": [0.3, 0.17]}, index=["0y", "+1y"])


@pytest.fixture
def ticker(monkeypatch):
    from argus.providers import yahoo

    t = type("T", (_Ticker,), {"info": NXPI_INFO})
    monkeypatch.setattr(_Ticker, "calls", [])
    monkeypatch.setattr(yahoo, "_yf", lambda: type("yf", (), {"Ticker": t}))
    return t


@pytest.mark.parametrize("ratings, estimates, named", [
    (False, False, "EPS estimates or monthly ratings"), (True, False, "EPS estimates"), (False, True, "monthly ratings")])
def test_research_names_a_partial_analyst_answer_and_asks_again(make_argus, ticker, ratings, estimates, named):
    from argus.providers.yahoo import YahooProvider

    a = make_argus()
    a.market.profile_provider = y = YahooProvider()
    y.get_statements = lambda symbol: {}
    a.market.save_fundamentals("NXPI", (({"market_cap": 6.7e10}, {"market_cap": "finnhub"}), {}))
    ticker.ratings, ticker.estimates = ratings, estimates

    first = a.research("NXPI")
    assert first["errors"]["analyst"] == f"Yahoo returned no {named}" and first["partial"]
    n = len(_Ticker.calls)
    assert a.research("NXPI")["as_of"] == first["as_of"] and len(_Ticker.calls) == n  # not on every call
    ticker.ratings = ticker.estimates = True
    a._research["NXPI"] = (a._research["NXPI"][0] - a.RESEARCH_RETRY_S - 1, first)
    out = a.research("NXPI")
    assert "analyst" not in out["errors"] and out["estimates"]["trend"]["+1y"]["current"] == 18.33
    assert out["analysts"]["trend"]


def test_research_refresh_asks_yahoo_even_with_a_complete_answer_in_memory(make_argus, ticker):
    from argus.providers.yahoo import YahooProvider

    a = make_argus()
    a.market.profile_provider = y = YahooProvider()
    y.get_statements = lambda symbol: {}
    a.market.save_fundamentals("NXPI", (({"market_cap": 6.7e10}, {"market_cap": "finnhub"}), {}))
    assert "analyst" not in a.research("NXPI")["errors"] and len(_Ticker.calls) == 1
    a._research.clear()
    a.research("NXPI")
    assert len(_Ticker.calls) == 1  # a complete answer is kept, also when the bundle is rebuilt

    ticker.info = NXPI_INFO | {"targetMeanPrice": 310.0}
    out = a.research("NXPI", refresh=True)
    assert len(_Ticker.calls) == 2 and out["analysts"]["target_mean"] == 310.0

    ticker.estimates = False  # a refresh that comes back partial says so, and doesn't replace the good answer
    assert a.research("NXPI", refresh=True)["errors"]["analyst"] == "Yahoo returned no EPS estimates"
    assert y.get_analyst("NXPI")["eps_trend"] and len(_Ticker.calls) == 3


@pytest.mark.parametrize("info, ratings, estimates", [
    ({"quoteType": "EQUITY"}, False, None),                                 # uncovered small cap (SEB)
    ({"quoteType": "EQUITY"}, True, None),                                  # old ratings, no estimates (WRLD)
    ({"quoteType": "EQUITY", "numberOfAnalystOpinions": 1}, False, None),   # one price target, nothing else (PWRL)
    ({"quoteType": "EQUITY", "numberOfAnalystOpinions": 1}, False, True),   # one analyst, no ratings (OXLC)
    ({"quoteType": "ETF"}, False, False)])
def test_research_without_coverage_is_not_flagged_or_asked_for_again(make_argus, ticker, info, ratings, estimates):
    from argus.providers.yahoo import YahooProvider

    a = make_argus()
    a.market.profile_provider = y = YahooProvider()
    y.get_statements = lambda symbol: {}
    ticker.info, ticker.ratings, ticker.estimates = info | {"maxAge": 86400}, ratings, estimates
    out = a.research("TINY")
    assert "analyst" not in out["errors"]
    if not out["fund"] and not estimates:
        assert out["estimates"]["trend"] is None
    n = len(_Ticker.calls)
    y.get_analyst("TINY")
    assert len(_Ticker.calls) == n


def test_yahoo_does_not_keep_a_partial_answer_it_cannot_judge(ticker):
    from argus.providers.yahoo import YahooProvider

    y = YahooProvider()
    ticker.info, ticker.ratings, ticker.estimates = {}, False, None  # `info` failed too: coverage unknown
    y.get_analyst("NXPI")
    y.get_analyst("NXPI")
    assert len(_Ticker.calls) == 2


# -- B-296: what yfinance leaves of a failed company-data request isn't an answer ------------------

@pytest.mark.parametrize("left", [INFO_STUB, INFO_QUOTE_ONLY])
def test_research_names_a_failed_company_data_request_and_recovers(make_argus, ticker, left):
    from argus.providers.base import ProviderError
    from argus.providers.yahoo import YahooProvider

    a = make_argus()
    a.market.profile_provider = y = YahooProvider()
    y.get_statements = lambda symbol: {}
    a.market.save_fundamentals("NXPI", (({"market_cap": 6.7e10}, {"market_cap": "finnhub"}), {}))
    ticker.info, ticker.ratings, ticker.estimates = left, False, False

    first = a.research("NXPI")
    assert first["partial"] and first["errors"]["info"] == "Yahoo returned no company data"
    assert first["errors"]["analyst"] == "Yahoo returned no EPS estimates"
    with pytest.raises(ProviderError, match="no data"):
        y.get_metrics("NXPI")

    ticker.info, ticker.ratings, ticker.estimates = NXPI_INFO, True, True
    a._research["NXPI"] = (a._research["NXPI"][0] - a.RESEARCH_RETRY_S - 1, first)  # no refresh needed
    out = a.research("NXPI")
    assert "info" not in out["errors"] and "analyst" not in out["errors"] and not out["partial"]
    assert out["analysts"]["target_mean"] == 300.89 and out["estimates"]["trend"]["+1y"]["current"] == 18.33


def test_dcf_inputs_without_company_data_are_kept_only_briefly(make_argus, monkeypatch):
    from argus.services import valuation as valuation_mod

    a = make_argus()
    a.market.profile_provider = y = _Yahoo({}, NXPI_ANALYST)
    a.market.get_financials = lambda *args, **kw: {"periods": []}
    monkeypatch.setattr(valuation_mod, "build", lambda sym, price, metrics, q, an, series, analyst, statements, info, today:
                        {"market_cap": None, "price": 1.0, "analyst_target": info.get("targetMeanPrice")})

    def later(seconds):
        a._valuation["NXPI"] = (a._valuation["NXPI"][0] - seconds, *a._valuation["NXPI"][1:])
    assert a.valuation("NXPI")["analyst_target"] is None
    y.info = NXPI_INFO
    later(a.RESEARCH_RETRY_S + 1)
    assert a.valuation("NXPI")["analyst_target"] == 300.89
    calls = y.calls
    later(a.RESEARCH_RETRY_S + 1)
    a.valuation("NXPI")
    assert y.calls == calls  # complete inputs keep the hour
