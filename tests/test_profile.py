import pytest

from argus.errors import ArgusError
from tests.conftest import FakeQuotes


class FakeYahoo:
    def __init__(self):
        self.calls = 0

    def get_info(self, symbol):
        self.calls += 1
        return {"longName": "Coherent Corp.", "longBusinessSummary": "Lasers and optics.", "country": "United States",
                "city": "Saxonburg", "state": "PA", "fullTimeEmployees": 51478, "website": "https://www.coherent.com",
                "companyOfficers": [{"name": "Jim Anderson", "title": "CEO", "age": 60}]}


class FakeFinnhub:
    def get_profile(self, symbol):
        return {"ipo": "1987-10-13", "weburl": "https://other.example", "logo": ""}

    def get_peers(self, symbol):
        return ["APH", "COHR", "GLW", "IGM.TO"]

    def symbol_directory(self):
        return {}  # unavailable: falls back to dropping exchange-suffixed tickers


@pytest.fixture
def a(make_argus):
    a = make_argus([FakeQuotes("fake", {s: (100, 99) for s in ("COHR", "APH", "GLW", "LITE")})])
    a.market.profile_provider, a.market.directory = FakeYahoo(), FakeFinnhub()
    return a


def test_profile_merges_providers_and_is_cached(a):
    p = a.company_profile("cohr")
    assert p["city"] == "Saxonburg" and p["ipo"] == "1987-10-13" and p["website"] == "https://www.coherent.com"
    assert p["officers"] == [{"name": "Jim Anderson", "title": "CEO"}] and "logo" not in p
    assert p["suggested_peers"] == ["APH", "GLW"]  # the symbol itself is dropped
    a.company_profile("COHR")
    assert a.market.profile_provider.calls == 1


def test_peers_suggested_then_custom_then_reset(a):
    r = a.peers("COHR")
    assert (r["custom"], r["peers"]) == (False, ["APH", "GLW"])
    assert [row["symbol"] for row in r["rows"]] == ["COHR", "APH", "GLW"] and r["rows"][1]["price"] == 100

    assert a.set_peers("COHR", ["lite", "APH", "COHR", "LITE"])["peers"] == ["LITE", "APH"]
    assert a.peers("COHR", with_metrics=False)["custom"]
    with pytest.raises(ArgusError) as e:
        a.set_peers("COHR", ["LITM"])
    assert e.value.code == "UNKNOWN_SYMBOL" and a.peers("COHR", with_metrics=False)["peers"] == ["LITE", "APH"]

    assert a.set_peers("COHR", None) == {"symbol": "COHR", "peers": ["APH", "GLW"], "custom": False,
                                         "kind": "stock", "category": None}


def test_peer_lists_travel_in_snapshots(a, tmp_path):
    a.set_peers("COHR", ["LITE"])
    a.snapshots.dump(tmp_path / "s.json")
    assert a.snapshots.load(tmp_path / "s.json")["counts"]["peer_list"] == 1


def test_suggested_peers_keep_only_us_exchange_listings(a):
    from argus.providers.base import SymbolInfo

    class Dir(FakeFinnhub):
        def get_peers(self, symbol):
            return ["IGM.TO", "APH", "ONEXF", "GLW", "U.UN.TO"]

        def symbol_directory(self):
            return {"APH": SymbolInfo("APH", "AMPHENOL", "Common Stock", "XNYS"),
                    "GLW": SymbolInfo("GLW", "CORNING", "Common Stock", "XNYS"),
                    "ONEXF": SymbolInfo("ONEXF", "ONEX CORP", "Common Stock", "OOTC")}

    a.market.directory = Dir()
    assert a.company_profile("BN")["suggested_peers"] == ["APH", "GLW"]


class FakeFundYahoo:
    """QQQ-like fund whose category holds a near-clone, a looser match and a fund listing nothing."""
    PROFILES = {
        "QQQ": [("NVDA", 0.09), ("AAPL", 0.07), ("MSFT", 0.06), ("2330.TW", 0.01)],
        "QQQM": [("NVDA", 0.09), ("AAPL", 0.07), ("MSFT", 0.06)],
        "VUG": [("NVDA", 0.12), ("META", 0.04)],
        "BIGB": [],
    }

    def __init__(self):
        self.native = []

    def get_info(self, symbol):
        return {"longName": f"{symbol} Fund", "quoteType": "ETF", "category": "Large Growth", "fundFamily": "Invesco"}

    def similar_etfs(self, category, limit):
        assert category == "Large Growth"
        return ["BIGB", "VUG", "QQQ", "QQQM", "XYZ.TO"]  # largest first; includes the fund itself

    def get_fund_profile(self, symbol):
        rows = self.PROFILES.get(symbol)
        if rows is None:
            return {}
        return {"sectors": {"Technology": 0.6, "Healthcare": 0.1},
                "top_holdings": [{"symbol": s, "name": s, "weight": w} for s, w in rows],
                "asset_classes": {"stockPosition": 0.99, "cashPosition": 0.01}, "bond_ratings": {}}

    def get_quotes(self, symbols, native=False):
        from datetime import UTC, datetime
        from argus.providers.base import Quote
        if native:
            self.native += symbols
        return {s: Quote(s, 1000.0, 990.0, None, None, None, datetime.now(UTC), "yahoo", False) for s in symbols}


@pytest.fixture
def fund(make_argus):
    a = make_argus([FakeQuotes("fake", {s: (100, 98) for s in ("QQQ", "QQQM", "VUG", "BIGB", "NVDA", "AAPL", "MSFT")})])
    a.market.profile_provider, a.market.directory = FakeFundYahoo(), None
    return a


def test_fund_peers_come_from_the_category_most_overlap_first(fund):
    p = fund.company_profile("QQQ")
    assert p["suggested_peers"] == ["QQQM", "VUG", "BIGB"]  # overlap 22%, 9%, none; foreign and self dropped
    r = fund.peers("QQQ")
    assert (r["kind"], r["category"]) == ("fund", "Large Growth")
    assert "net_assets" in r["fields"] and "pe_forward" not in r["fields"]
    assert {row["symbol"]: row["overlap_pct"] for row in r["rows"]} == {"QQQ": None, "QQQM": 22.0, "VUG": 9.0,
                                                                        "BIGB": None}


def test_holdings_fall_back_to_yahoo_top_10_and_quote_foreign_listings_natively(fund):
    h = fund.fund_holdings("qqq")
    assert (h["fund"], h["source"], h["count"]) == (True, "yahoo", 4)
    assert [x["symbol"] for x in h["holdings"]] == ["NVDA", "AAPL", "MSFT", "2330.TW"]
    nvda, tsmc = h["holdings"][0], h["holdings"][3]
    assert (nvda["weight_pct"], nvda["change_pct"], nvda["us_listed"]) == (9.0, pytest.approx(1.0101, abs=1e-3), True)
    assert (tsmc["price"], tsmc["us_listed"]) == (1000.0, False)
    assert fund.market.profile_provider.native == ["2330.TW"]  # only the foreign listing keeps Yahoo's form
    assert h["sectors"][0] == {"sector": "Technology", "weight_pct": 60.0}
    assert h["asset_classes"] == {"stockPosition": 99.0, "cashPosition": 1.0}


NPORT_XML = """<?xml version="1.0"?>
<edgarSubmission xmlns="http://www.sec.gov/edgar/nport"><formData>
 <genInfo><repPdDate>2026-06-30</repPdDate></genInfo>
 <fundInfo><netAssets>1000000.00</netAssets></fundInfo>
 <invstOrSecs>
  <invstOrSec><name>Toyota Motor Corp</name><title>Toyota</title><cusip>000000000</cusip>
   <identifiers><isin value="JP3633400001"/></identifiers><valUSD>20000</valUSD><pctVal>2.0</pctVal>
   <currencyConditional curCd="JPY" exchangeRt="150"/><assetCat>EC</assetCat><invCountry>JP</invCountry></invstOrSec>
  <invstOrSec><name>Linde PLC</name><cusip>G54950103</cusip><identifiers><isin value="IE000S9YS762"/></identifiers>
   <valUSD>50000</valUSD><pctVal>5.0</pctVal><curCd>USD</curCd><assetCat>EC</assetCat><invCountry>IE</invCountry></invstOrSec>
  <invstOrSec><name>Apple Inc.</name><cusip>037833100</cusip><identifiers><isin value="US0378331005"/><ticker value="AAPL"/></identifiers>
   <valUSD>70000</valUSD><pctVal>7.0</pctVal><curCd>USD</curCd><assetCat>EC</assetCat><invCountry>US</invCountry></invstOrSec>
  <invstOrSec><name>Samsung Electronics GDR</name><identifiers><isin value="KR7005930003"/></identifiers>
   <valUSD>10000</valUSD><pctVal>1.0</pctVal><curCd>USD</curCd><assetCat>EC</assetCat><invCountry>US</invCountry></invstOrSec>
  <invstOrSec><name>Samsung Electronics</name><identifiers><isin value="KR7005930003"/></identifiers>
   <valUSD>15000</valUSD><pctVal>1.5</pctVal><currencyConditional curCd="KRW"/><assetCat>EC</assetCat><invCountry>KR</invCountry></invstOrSec>
  <invstOrSec><name>United States Treasury</name><cusip>91282CGH8</cusip><identifiers><isin value="US91282CGH88"/></identifiers>
   <valUSD>30000</valUSD><pctVal>3.0</pctVal><curCd>USD</curCd><assetCat>DBT</assetCat><invCountry>US</invCountry>
   <debtSec><maturityDt>2028-01-31</maturityDt><annualizedRt>3.5</annualizedRt></debtSec></invstOrSec>
  <invstOrSec><name>Cash fund</name><valUSD>4000</valUSD><pctVal>0.4</pctVal><curCd>USD</curCd>
   <assetCat>STIV</assetCat><invCountry>N/A</invCountry></invstOrSec>
 </invstOrSecs></formData></edgarSubmission>"""


def test_parse_nport_reads_every_holding():
    from argus.providers.sec_edgar import parse_nport

    d = parse_nport(NPORT_XML)
    assert (d["as_of"], d["net_assets"], d["count"]) == ("2026-06-30", 1000000.0, 7)
    assert [h["name"] for h in d["holdings"][:3]] == ["Apple Inc.", "Linde PLC", "United States Treasury"]
    toyota = next(h for h in d["holdings"] if h["name"].startswith("Toyota"))
    assert (toyota["currency"], toyota["cusip"], toyota["isin"]) == ("JPY", None, "JP3633400001")
    bond = d["holdings"][2]
    assert (bond["maturity"], bond["coupon_pct"], bond["asset_cat"]) == ("2028-01-31", 3.5, "DBT")
    assert d["countries"] == {"US": 11.0, "IE": 5.0, "JP": 2.0, "KR": 1.5}  # cash fund has no country
    assert parse_nport(NPORT_XML, keep=2)["count"] == 7


def test_sec_fund_holdings_asks_for_a_count_sec_accepts_and_takes_the_newest_filing(tmp_path):
    """SEC's browse-edgar started answering HTTP 400 to count=1, which left every ETF on Yahoo's top 10."""
    import httpx

    from argus.providers.sec_edgar import SecEdgarProvider

    folder = "https://www.sec.gov/Archives/edgar/data/1/0001"
    entry = "<entry><filing-date>{d}</filing-date><filing-href>{f}{n}/0001-index.htm</filing-href></entry>"

    def handler(req):
        if req.url.path.endswith("company_tickers_mf.json"):
            return httpx.Response(200, json={"fields": ["cik", "seriesId", "classId", "symbol"],
                                             "data": [[1, "S000000001", "C000000001", "QQQ"]]})
        if req.url.path == "/cgi-bin/browse-edgar":
            if req.url.params["count"] not in {str(n) for n in (10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 500)}:
                return httpx.Response(400, text="Invalid count")
            return httpx.Response(200, text="<feed>" + entry.format(d="2026-08-28", f=folder, n="2")
                                  + entry.format(d="2026-05-28", f=folder, n="1") + "</feed>")
        assert req.url.path.endswith("00012/primary_doc.xml"), req.url  # the newest filing's document
        return httpx.Response(200, text=NPORT_XML)

    sec = SecEdgarProvider("argus test@example.com", tmp_path, httpx.Client(transport=httpx.MockTransport(handler)))
    h = sec.fund_holdings("QQQ")
    assert (h["series_id"], h["filed"], h["count"]) == ("S000000001", "2026-08-28", 7)


def test_pick_listing_follows_the_currency_held():
    from argus.providers.openfigi import pick_listing, yahoo_symbol

    toyota = [{"ticker": "TOYOF", "exchCode": "US"}, {"ticker": "7203", "exchCode": "JT"}, {"ticker": "7203", "exchCode": "JP"}]
    assert pick_listing(toyota, "JPY", "JP") == ("7203", "JP")
    assert pick_listing(toyota, None, None, isin="JP3633400001") == ("7203", "JP")  # the ISIN names the country
    assert pick_listing(toyota, "USD", "JP") == ("TOYOF", "US")
    assert pick_listing([{"ticker": "2330", "exchCode": "TT (Taiwan Stock Exchange)"}], "TWD", "TW") == ("2330", "TT")
    assert pick_listing([{"ticker": "X", "exchCode": "ZZ"}], "USD", "US") is None
    assert [yahoo_symbol(*x) for x in [("BRK/B", "US"), ("700", "HK"), ("BP/", "LN"), ("BBD/B", "CN"), ("7203", "JP")]] == \
        ["BRK.B", "0700.HK", "BP.L", "BBD-B.TO", "7203.T"]
    assert yahoo_symbol("X", "ZZ") is None


class FakeSec:
    def fund_holdings(self, symbol):
        from argus.providers.sec_edgar import parse_nport
        return {"series_id": "S1", "filed": "2026-08-28", **parse_nport(NPORT_XML)}


class FakeFigi:
    batch = 2

    def __init__(self, fail_after=None):
        self.jobs, self.fail_after = [], fail_after

    def map(self, items):
        from argus.providers.base import ProviderError
        if self.fail_after is not None and len(self.jobs) >= self.fail_after:
            raise ProviderError("openfigi: rate limited")
        self.jobs += [(i["id_type"], i["id"]) for i in items]
        known = {"JP3633400001": ("7203", "JP"), "G54950103": ("LIN", "US"), "KR7005930003": ("005930", "KS")}
        return {i["id"]: known.get(i["id"]) for i in items}


def test_holdings_from_nport_get_tickers_once_and_merge_duplicate_lines(fund):
    fund.market.sec, fund.market.figi = FakeSec(), FakeFigi()
    h = fund.fund_holdings("QQQ")
    assert (h["source"], h["as_of"], h["filed"], h["count"]) == ("sec", "2026-06-30", "2026-08-28", 7)
    rows = {r["name"]: r for r in h["holdings"]}
    assert (rows["Apple Inc."]["symbol"], rows["Apple Inc."]["us_listed"]) == ("AAPL", True)  # the filing's own ticker
    assert (rows["Linde PLC"]["symbol"], rows["Linde PLC"]["us_listed"]) == ("LIN", True)
    assert rows["Toyota Motor Corp"]["symbol"] == "7203.T"
    # Both Samsung lines become one row; the GDR (USD, no CUSIP) is matched to the home listing.
    samsung = [r for r in h["holdings"] if r["symbol"] == "005930.KS"]
    assert len(samsung) == 1 and samsung[0]["weight_pct"] == 2.5 and samsung[0]["value_usd"] == 25000
    assert samsung[0]["country"] == "KR"
    assert rows["United States Treasury"]["symbol"] is None and rows["United States Treasury"]["kind"] == "bond"
    assert ("ID_CINS", "G54950103") in fund.market.figi.jobs  # a CUSIP starting with a letter is a CINS
    assert rows["Toyota Motor Corp"]["change_pct"] == pytest.approx(1.0101, abs=1e-3)
    assert h["countries"][0] == {"country": "US", "weight_pct": 11.0}

    asked = len(fund.market.figi.jobs)
    fund.fund_holdings("QQQ")
    assert len(fund.market.figi.jobs) == asked  # mappings are cached


def test_rate_limited_ticker_lookup_leaves_the_rest_for_later(fund):
    fund.market.sec, fund.market.figi = FakeSec(), FakeFigi(fail_after=2)
    h = fund.fund_holdings("QQQ")
    assert any("reload" in n for n in h["notes"])
    assert sum(1 for r in h["holdings"] if r["symbol"]) == 3  # AAPL from the filing + the first batch of two
    fund.market.figi.fail_after = None
    assert sum(1 for r in fund.fund_holdings("QQQ")["holdings"] if r["symbol"]) == 4


def test_holdings_of_a_stock_are_empty(a):
    h = a.fund_holdings("COHR")
    assert (h["fund"], h["holdings"], h["source"]) == (False, [], None)


def test_concurrent_first_requests_for_a_missing_profile_both_succeed(a):
    """The stock page asks for /api/profile and /api/holdings at once; both build the missing profile and
    write it. Before B-085 the second insert failed with a UNIQUE constraint (a 500 on first open)."""
    import threading
    from concurrent.futures import ThreadPoolExecutor

    from sqlalchemy import func, select

    from argus.db import session_scope
    from argus.models import CompanyProfile, FundProfile

    both_read = threading.Barrier(2, timeout=5)

    class RacingYahoo(FakeYahoo):
        def get_info(self, symbol):
            both_read.wait()  # neither has written yet: both saw the row missing
            return super().get_info(symbol)

        def get_fund_profile(self, symbol):
            both_read.wait()
            return {"top_holdings": [], "asset_classes": {}}

    a.market.profile_provider = RacingYahoo()
    with ThreadPoolExecutor(2) as pool:
        got = list(pool.map(lambda _: a.company_profile("COHR"), range(2)))
    assert [p["city"] for p in got] == ["Saxonburg"] * 2
    both_read.reset()
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda _: a.fund_profiles(["SPY"]), range(2)))
    with session_scope(a.engine) as s:
        assert s.scalar(select(func.count()).select_from(CompanyProfile)) == 1
        assert s.scalar(select(func.count()).select_from(FundProfile)) == 1


ATOM = """<feed><entry><content><filing-date>2026-11-28</filing-date>
<filing-href>https://www.sec.gov/Archives/edgar/data/1/000000000126000009/0000000001-26-000009-index.htm</filing-href>
<filing-type>NPORT-P/A</filing-type></content></entry>
<entry><content><filing-date>2026-11-25</filing-date>
<filing-href>https://www.sec.gov/Archives/edgar/data/1/000000000126000002/0000000001-26-000002-index.htm</filing-href>
<filing-type>NPORT-P</filing-type></content></entry>
<entry><content><filing-date>2026-08-28</filing-date>
<filing-href>https://www.sec.gov/Archives/edgar/data/1/000000000126000001/0000000001-26-000001-index.htm</filing-href>
<filing-type>NPORT-P</filing-type></content></entry></feed>"""


def sec_with(tmp_path, seen, submissions=None):
    """SecEdgarProvider over a fake EDGAR: XLV is a series in the fund ticker map, SPY only a company."""
    import httpx

    from argus.providers.sec_edgar import SecEdgarProvider

    def handler(r):
        seen.append(r.url)
        path = r.url.path
        if path.endswith("company_tickers_mf.json"):
            return httpx.Response(200, json={"fields": ["cik", "seriesId", "classId", "symbol"],
                                             "data": [[1, "S000006412", "C1", "XLV"]]})
        if path.endswith("company_tickers.json"):
            return httpx.Response(200, json={"0": {"cik_str": 884394, "ticker": "SPY", "title": "SPDR S&P 500"}})
        if path == "/cgi-bin/browse-edgar":
            # EDGAR answers 400 to any other count (round 035: count=1 broke every series lookup).
            ok = r.url.params.get("count") in {"10", "20", "40", "100"}
            return httpx.Response(200, text=ATOM) if ok else httpx.Response(400, text="Invalid count")
        if path.startswith("/submissions/"):
            return httpx.Response(200, json=submissions or {})
        if path.endswith("/primary_doc.xml"):
            return httpx.Response(200, text=NPORT_XML)
        return httpx.Response(404)

    return SecEdgarProvider("argus test", cache_dir=tmp_path, client=httpx.Client(transport=httpx.MockTransport(handler)))


def test_nport_lookup_by_series_asks_edgar_a_count_it_accepts_and_takes_the_newest_original(tmp_path):
    seen = []
    h = sec_with(tmp_path, seen).fund_holdings("XLV")
    browse = next(u for u in seen if u.path == "/cgi-bin/browse-edgar")
    assert dict(browse.params).items() >= {"action": "getcompany", "CIK": "S000006412", "type": "NPORT-P",
                                           "count": "10", "output": "atom"}.items()
    assert (h["series_id"], h["filed"], h["count"]) == ("S000006412", "2026-11-25", 7)  # the late amendment is skipped
    assert str(seen[-1]).endswith("/000000000126000002/primary_doc.xml")


def test_nport_lookup_for_a_trust_outside_the_fund_map_uses_its_submissions(tmp_path):
    seen = []
    subs = {"filings": {"recent": {"form": ["497", "NPORT-P", "NPORT-P"], "filingDate": ["2026-12-01", "2026-11-25", "2026-08-28"],
                                   "accessionNumber": ["0001-26-9", "0001410368-26-123764", "0001410368-26-089410"]}}}
    h = sec_with(tmp_path, seen, subs).fund_holdings("SPY")
    assert (h["series_id"], h["filed"]) == (None, "2026-11-25") and h["holdings"]
    assert str(seen[-1]) == "https://www.sec.gov/Archives/edgar/data/884394/000141036826123764/primary_doc.xml"
    assert not any(u.path == "/cgi-bin/browse-edgar" for u in seen)


def test_nport_lookup_without_a_filing_is_none(tmp_path):
    assert sec_with(tmp_path, [], {"filings": {"recent": {"form": ["497"], "filingDate": ["2026-12-01"],
                                                          "accessionNumber": ["0001-26-9"]}}}).fund_holdings("SPY") is None
    assert sec_with(tmp_path, []).fund_holdings("QQQ") is None  # in neither ticker map


def test_an_empty_fund_profile_is_asked_again_within_the_hour_but_a_stock_waits_a_week(fund):
    from datetime import timedelta

    from argus.db import session_scope
    from argus.models import CompanyProfile, FundProfile

    yahoo = fund.market.profile_provider
    fund.company_profile("SPY")  # quote_type ETF
    with session_scope(fund.engine) as s:
        s.add(CompanyProfile(symbol="COHR", data={"quote_type": "EQUITY"}))
    assert fund.fund_profiles(["SPY", "COHR"]) == {}  # Yahoo had nothing for either
    yahoo.PROFILES = {**yahoo.PROFILES, "SPY": [("META", 0.03)], "COHR": [("X", 0.5)]}
    assert fund.fund_profiles(["SPY"]) == {}  # still cached a little while
    with session_scope(fund.engine) as s:
        for fp in s.query(FundProfile):
            fp.as_of -= timedelta(hours=2)
    got = fund.fund_profiles(["SPY", "COHR"])
    assert list(got) == ["SPY"] and got["SPY"]["top_holdings"][0]["symbol"] == "META"
    from argus.services import analysis
    rows = [{"symbol": "SPY", "market_value": 1000.0, "type": "ETP"}]
    assert analysis.exposure(rows, {})["funds_without_profile"] == ["SPY"]
    meta = analysis.exposure(rows, got)["top_stock_exposure"][0]
    assert (meta["symbol"], meta["via_etfs"]) == ("META", pytest.approx(30.0))


def test_exposure_looks_through_a_fund_yahoo_has_no_profile_for_with_its_nport_holdings(fund):
    """B-239: Yahoo's profile for SPY and XLV failed once, and look-through showed them as 100% unclassified
    with no single-stock exposure, although SEC's N-PORT lists every holding."""

    class Yahoo(FakeFundYahoo):
        SECTORS = {"AAPL": "Technology", "LIN": "Basic Materials"}

        def get_info(self, symbol):
            if symbol in self.SECTORS:
                return {"longName": symbol, "quoteType": "EQUITY", "sector": self.SECTORS[symbol]}
            return super().get_info(symbol)

    fund.market.sec, fund.market.figi, fund.market.profile_provider = FakeSec(), FakeFigi(), Yahoo()
    fund.company_profile("SPY")  # an ETF Yahoo has no fund profile for
    p = fund.fund_profiles(["SPY"])["SPY"]
    # US listings only: AAPL by the filing's ticker, Linde through OpenFIGI; Toyota and Samsung trade abroad.
    assert [h["symbol"] for h in p["top_holdings"]] == ["AAPL", "LIN"]
    assert p["sectors"] == {"Technology": pytest.approx(0.07), "Basic Materials": pytest.approx(0.05)}

    from argus.services import analysis
    e = analysis.exposure([{"symbol": "SPY", "market_value": 1000.0, "type": "ETP"}], fund.fund_profiles(["SPY"]))
    assert e["funds_without_profile"] == []
    assert {r["key"]: round(r["value"], 2) for r in e["by_sector_lookthrough"]} == \
        {"Unclassified": 880.0, "Technology": 70.0, "Basic Materials": 50.0}
    assert {x["symbol"]: round(x["via_etfs"], 2) for x in e["top_stock_exposure"]} == {"AAPL": 70.0, "LIN": 50.0}


def test_issuer_names_meet_sec_titles_and_names_two_companies_share_are_dropped():
    from argus.providers.sec_edgar import issuer_index, issuer_key, match_issuer

    pairs = [("T-Mobile US Inc", "T-MOBILE US, INC."), ("Lowe's Cos Inc", "LOWES COMPANIES INC"),
             ("Cooper Cos Inc/The", "COOPER COMPANIES, INC."), ("O'Reilly Automotive Inc", "O REILLY AUTOMOTIVE INC"),
             ("Amazon.com Inc", "AMAZON COM INC"), ("US Bancorp", "US BANCORP DE"), ("CRH PLC", "CRH PUBLIC LTD CO"),
             ("Eli Lilly & Co", "ELI LILLY & Co"), ("Medtronic PLC", "Medtronic plc"),
             ("LyondellBasell Industries NV", "LyondellBasell Industries N.V."),
             # SEC's surname-first titles
             ("DR Horton Inc", "HORTON D R INC /DE/"), ("T Rowe Price Group Inc", "PRICE T ROWE GROUP INC"),
             ("JB Hunt Transport Services Inc", "HUNT J B TRANSPORT SERVICES INC"), ("W R Berkley Corp", "BERKLEY W R CORP")]
    index = issuer_index([{"cik": i, "ticker": f"T{i}", "name": sec} for i, (_, sec) in enumerate(pairs)])
    assert [match_issuer(index, nport) for nport, _ in pairs] == [f"T{i}" for i in range(len(pairs))]
    assert issuer_key("Intuit Inc") != issuer_key("Intel Corp") and match_issuer(index, "Intel Corp") is None
    index = issuer_index([{"cik": 1, "ticker": "ONB", "name": "OLD NATIONAL BANCORP /IN/"},
                          {"cik": 1, "ticker": "ONBPO", "name": "OLD NATIONAL BANCORP /IN/"},
                          {"cik": 2, "ticker": "FBP", "name": "FIRST BANCORP /PR/"},
                          {"cik": 3, "ticker": "FBNC", "name": "FIRST BANCORP /NC/"}])
    assert match_issuer(index, "Old National Bancorp") == "ONB"  # common shares first
    assert match_issuer(index, "First Bancorp") is None  # two First Bancorps: ambiguous


class NamedSec(FakeSec):
    def __init__(self):
        self.index_calls = 0

    def issuer_tickers(self):
        from argus.providers.sec_edgar import issuer_index
        self.index_calls += 1
        return issuer_index([{"cik": 1, "ticker": "LIN", "name": "Linde plc"},
                             {"cik": 2, "ticker": "TM", "name": "TOYOTA MOTOR CORP/"}])


def test_holdings_past_the_openfigi_budget_get_tickers_from_sec_issuer_names(fund):
    """B-241: SPY's N-PORT lines past the 100th had no ticker (OpenFIGI was only asked about the largest 100)
    and were all marked us_listed false, though SEC's company map names them."""
    fund.market.sec, fund.market.figi = NamedSec(), FakeFigi()
    fund.HOLDINGS_NAMED = 1  # only Apple (the filing's own ticker) is within the live-lookup budget
    rows = {r["name"]: r for r in fund.fund_holdings("QQQ")["holdings"]}
    assert fund.market.figi.jobs == []
    assert (rows["Linde PLC"]["symbol"], rows["Linde PLC"]["us_listed"]) == ("LIN", True)  # by issuer name
    # A yen line isn't matched by a US name map (Toyota's ADR is another listing), and OpenFIGI wasn't asked.
    assert (rows["Toyota Motor Corp"]["symbol"], rows["Toyota Motor Corp"]["us_listed"]) == (None, None)
    assert (rows["Samsung Electronics GDR"]["symbol"], rows["Samsung Electronics GDR"]["us_listed"]) == (None, False)
    assert rows["United States Treasury"]["us_listed"] is None and rows["Cash fund"]["us_listed"] is None

    fund.HOLDINGS_NAMED = 100  # OpenFIGI's answer, once asked, wins over the name match
    rows = {r["name"]: r for r in fund.fund_holdings("QQQ")["holdings"]}
    assert rows["Toyota Motor Corp"]["symbol"] == "7203.T" and rows["Linde PLC"]["symbol"] == "LIN"
    assert ("ID_CINS", "G54950103") in fund.market.figi.jobs


def test_exposure_counts_every_named_nport_holding_not_just_the_top_10(fund):
    fund.market.sec, fund.market.figi = NamedSec(), FakeFigi()
    fund.portfolio = lambda *a, **k: {"portfolio": {"name": "p"},
                                      "positions": [{"symbol": "QQQ", "market_value": 1000.0, "type": "ETP"},
                                                    {"symbol": "LIN", "market_value": 500.0, "sector": "Basic Materials"}]}
    fund.company_profile("QQQ")
    e = fund.exposure("p")
    via = {x["symbol"]: round(x["via_etfs"], 2) for x in e["top_stock_exposure"]}
    # Yahoo's top 10 for QQQ lists NVDA/MSFT; the filing (newer, complete) lists Apple, Linde, Toyota, Samsung.
    assert via == {"LIN": 50.0, "AAPL": 70.0, "7203.T": 20.0, "005930.KS": 25.0}
    assert e["lookthrough"] == [{"symbol": "QQQ", "source": "sec", "as_of": "2026-06-30", "holdings": 4,
                                 "unmatched_pct": 0.0}]
    assert {r["key"] for r in e["by_sector_lookthrough"]} >= {"Technology"}  # sectors still Yahoo's
