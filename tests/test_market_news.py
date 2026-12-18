"""B-245: market-wide news (Finnhub's general feed) on GET /api/market-news, Markets and the brief.
B-249: only items that bear on markets, plus market wraps from holdings' cached company news."""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from argus.api.server import create_app
from argus.providers.base import ProviderError
from argus.services import events as events_mod
from argus.services.portfolio import TxnInput
from tests.conftest import FakeQuotes

T = int(datetime(2026, 12, 14, 18, tzinfo=UTC).timestamp())


def _row(minutes, headline, source="CNBC", summary="", url=None):
    return {"datetime": T + minutes * 60, "headline": headline, "source": source, "summary": summary,
            "url": url or f"https://x/{minutes}", "category": "top news", "related": ""}


class _General:
    def __init__(self, rows=(), fail=None, company=None):
        self.rows, self.fail, self.calls = list(rows), fail, 0
        self.company, self.company_calls = company or {}, []

    def general_news(self):
        self.calls += 1
        if self.fail:
            raise self.fail
        return self.rows

    def company_news(self, symbol, start, end):
        self.company_calls.append(symbol)
        return self.company.get(symbol, [])

    def earnings_calendar(self, symbol, start, end):
        return []


def test_items_are_newest_first_one_per_headline_and_cleaned():
    rows = [
        _row(0, "US Equity Indexes Drop as Hacking, Outages Hit Big Tech", "MT Newswires", "Stocks fell..."),
        _row(30, "Shutdown deadline looms - Reuters", "Reuters", "Shutdown deadline looms  Reuters"),
        _row(10, "US equity indexes drop as hacking, outages hit Big Tech", "Bloomberg"),  # same story, newer
        _row(20, "S&amp;P 500 slips", "CNBC", "Tech  led the   decline."),
        {"datetime": T, "headline": "", "source": "CNBC"},  # no headline: skipped
    ]
    got = events_mod.market_items(rows)
    assert [n["headline"] for n in got] == ["Shutdown deadline looms", "S&P 500 slips",
                                            "US equity indexes drop as hacking, outages hit Big Tech"]
    assert [n["source"] for n in got] == ["Reuters", "CNBC", "Bloomberg"]
    assert got[0]["summary"] is None  # the headline echoed back with the source isn't a summary
    assert got[1]["summary"] == "Tech led the decline."
    assert got[0]["ts"] == datetime.fromtimestamp(T + 1800, UTC).isoformat()
    assert set(got[0]) == {"ts", "headline", "source", "url", "summary"}


def test_market_news_is_cached_briefly_and_limited(make_argus, monkeypatch):
    a = make_argus()
    fh = _General([_row(i, f"Stocks story {i}") for i in range(30)])
    a.events.finnhub = fh
    out = a.market_news(10)
    assert out["errors"] == {} and len(out["items"]) == 10 and out["items"][0]["headline"] == "Stocks story 29"
    a.market_news(3)
    assert fh.calls == 1  # served from the cache
    later = datetime.now(UTC) + events_mod.MARKET_NEWS_TTL + timedelta(seconds=1)
    a.events._market_news = (a.events._market_news[0] - (later - datetime.now(UTC)), a.events._market_news[1])
    a.market_news()
    assert fh.calls == 2


def test_market_news_off_or_failing_is_an_error_entry_not_a_500(make_argus):
    a = make_argus()
    a.events.finnhub = None
    out = a.market_news()
    assert out["items"] == [] and "FINNHUB_API_KEY" in out["errors"]["finnhub"]

    a.events.finnhub = fh = _General(fail=ProviderError("finnhub /news: HTTP 502"))
    out = a.market_news()
    assert out["items"] == [] and "502" in out["errors"]["finnhub"]
    fh.fail = None
    fh.rows = [_row(0, "Stocks back again")]
    assert [n["headline"] for n in a.market_news()["items"]] == ["Stocks back again"]  # a failure isn't cached

    a.events.finnhub = None
    a.events._market_news = None
    with TestClient(create_app(a, start_hub=False), base_url="http://localhost") as c:
        r = c.get("/api/market-news")
    assert r.status_code == 200 and r.json()["items"] == [] and r.json()["errors"]["finnhub"]


def test_brief_carries_the_top_market_headlines(make_argus):
    from argus import app as app_mod
    a = make_argus([FakeQuotes("fake", {"AAA": (11, 10), "SPY": (500, 495)})])
    # Eight stories on different topics (the brief takes two per topic at most), all since the last close.
    stories = ["Fed holds", "Inflation cools", "Payrolls beat", "Tariffs widen", "GDP revised", "Yields climb",
               "Jobless claims fall", "Crude jumps"]
    now = int(datetime.now(UTC).timestamp())
    a.events.finnhub = _General([{**_row(i, h), "datetime": now - 60 * (8 - i)} for i, h in enumerate(stories)])
    a.portfolios.create_portfolio("p")
    a.portfolios.add_transactions("p", [TxnInput("BUY", "AAA", datetime.now(UTC) - timedelta(days=30), 10, 9)])
    got = a.daily_brief("p")["market_news"]
    assert [n["headline"] for n in got] == stories[::-1][:app_mod.BRIEF_MARKET_NEWS]
    assert "market_news" not in a.daily_brief("p", news=False)


# B-249: the general feed of 2026-12-15; the first four bear on markets, the rest are general interest.
MARKET = [
    ("COMMENTARY: Trading Day: S&P 500 posts lowest close since April", ""),
    ("Oil prices fall to four-month low as demand worries outweigh shipping threats", ""),
    ("How falling oil prices can take pressure off the Fed and help stocks",
     "Every weekday, the Investing Club releases the Homestretch; an actionable afternoon update."),
    ("UnitedHealth issues mixed 2027 outlook as it cuts costs",
     "UnitedHealth issued its 2027 guidance ahead of an investor day on Wednesday."),
    ("US monthly producer prices ease; underlying trend firmer", ""),
    ("UK job market softens ahead of BoE decision, data worries resurface", ""),
]
GENERAL = [
    ("World leaders chart own course, expose rifts with Trump at G20", ""),
    ("Starbucks CEO says the coffee giant's turnaround is gaining steam",
     "Starbucks CEO Brian Niccol said his turnaround strategy is paying off."),
    ("What the Uncle Nearest case teaches founders about telling investors the truth",
     "Mandi Woodruff-Santos writes about leading with honesty and the challenges facing Black female founders."),
    ("Iraq PM escalates crackdown on powerful Iran-backed militia", ""),
    ("Driverless taxi begins service in Seoul as South Korea chases US, China", ""),
    ("Separatist militants kill 10 civilians, soldier in Pakistan days after Barrick mine attack, army says", ""),
    ("OpenAI's Altman, Brockman try to shape DC's AI regulation push",
     "OpenAI CEO Sam Altman and President Greg Brockman will share their vision for safety standards."),
]


def test_market_news_keeps_market_items_and_drops_general_interest():
    for h, summary in MARKET:
        assert events_mod.is_market_item({"headline": h, "summary": summary}), h
    for h, summary in GENERAL:
        assert not events_mod.is_market_item({"headline": h, "summary": summary}), h
    # A market word in the summary alone is enough.
    assert events_mod.is_market_item({"headline": "Pfizer looks ahead", "summary": "Revenue to fall $5 billion."})


def test_filtered_feed_and_empty_when_nothing_bears_on_markets(make_argus):
    a = make_argus()
    rows = [_row(i, h, summary=s) for i, (h, s) in enumerate(MARKET[:4] + GENERAL)]
    a.events.finnhub = _General(rows)
    got = [n["headline"] for n in a.market_news(10)["items"]]
    assert sorted(got) == sorted(h for h, _ in MARKET[:4])

    a.events._market_news = None
    a.events.finnhub = _General([_row(i, h, summary=s) for i, (h, s) in enumerate(GENERAL)])
    assert a.market_news(10) == {"items": [], "errors": {}}  # empty, not the unfiltered feed


def test_market_wraps_from_cached_company_news():
    for h in ["Dow Dives 786 Points as American Express, Visa Slide: Stock Market Today",
              "S&P 500 posts lowest close since April", "Nasdaq jumps 2% as chip stocks rally",
              "Stocks fall as Treasury yields climb", "Stock Futures Rise After the S&P 500 Slides Back Into a Correction",
              "Stock Market Today: Wall Street Sinks at Midday"]:
        assert events_mod.MARKET_WRAP.search(h), h
    for h in ["Meta Platforms (NASDAQ:META) shares rise 2%", "Meta stock falls after report",
              "Dow Inc to close plant in Texas", "Zuckerberg unveils new glasses",
              "Meta Stocks Move Lower After Global Instagram, Facebook and WhatsApp Outage"]:
        assert not events_mod.MARKET_WRAP.search(h), h


def test_wrap_from_a_holdings_news_reaches_market_news_and_the_brief(make_argus):
    a = make_argus([FakeQuotes("fake", {"AAA": (11, 10), "SPY": (500, 495)})])
    now = int(datetime.now(UTC).timestamp())
    wrap = "Dow Dives 786 Points as American Express, Visa Slide: Stock Market Today"
    company = {"AAA": [
        {"datetime": now - 600, "headline": wrap, "source": "Barron's", "url": "https://x/wrap", "summary": ""},
        {"datetime": now - 300, "headline": "AAA wins a contract", "source": "CNBC", "url": "https://x/aaa", "summary": ""},
        {"datetime": now - 4 * 86400, "headline": "Nasdaq falls 1%: Stock Market Today", "source": "Barron's",
         "url": "https://x/old", "summary": ""},  # older than WRAP_WINDOW
    ]}
    a.events.finnhub = fh = _General([_row(-60, "Starbucks CEO says the coffee giant's turnaround is gaining steam"),
                                      {**_row(0, "Oil prices fall to four-month low"), "datetime": now - 900}],
                                     company=company)
    # Nothing cached yet: no wrap and no company request of its own.
    assert [n["headline"] for n in a.market_news()["items"]] == ["Oil prices fall to four-month low"]
    assert fh.company_calls == []

    a.portfolios.create_portfolio("p")
    a.portfolios.add_transactions("p", [TxnInput("BUY", "AAA", datetime.now(UTC) - timedelta(days=30), 10, 9)])
    got = a.daily_brief("p")["market_news"]  # the brief fetches AAA's news first, then picks the wrap up
    assert [n["headline"] for n in got] == [wrap, "Oil prices fall to four-month low"]
    assert got[0]["source"] == "Barron's" and set(got[0]) == {"ts", "headline", "source", "url", "summary"}
    assert [n["headline"] for n in a.market_news()["items"]] == [wrap, "Oil prices fall to four-month low"]


# r040: the general feed of 2026-12-16. Each passed on a word that is a market word only in context:
# "psychologist shares phrases", "sold hospital bonds" (an ethics story), an Indian unit's IPO.
OFF_TOPIC_R040 = [
    ("Use 5 phrases to respond to family 'guilt traps' during the holidays—without causing a fight, says "
     "Harvard-trained psychologist",
     "Clinical psychologist Sabrina Romanoff shares phrases for handling unsolicited advice, unfair comparisons "
     "and claims on your time during the holiday season."),
    ("Dr. Oz missed ethics deadline, sold hospital bonds on day of federal funding announcement",
     "Oz has been a leading figure in the Trump administration's crackdown on fraud, waste and abuse in federal "
     "healthcare programs."),
    ("Carlsberg's India unit draws SBI, Blackrock as investors in $119.7 million IPO anchor book", ""),
    ("EXCLUSIVE: Global confectionery, cola giants rally against India's near-school food curbs", ""),
]
ON_TOPIC_R040 = [
    ("Jim Cramer calls Starbucks a buy as shares slide but business momentum builds", ""),
    ("Oil settles 3% higher on surprise US crude draw, Middle East tanker attacks", ""),
    ("Iran says oil tankers on fire in Hormuz, announces new 'phase of management'", ""),
    ("Treasury bonds rally as traders price in a January cut", ""),
    ("Reddit IPO priced above range on NYSE debut", ""),
]


def test_r040_off_topic_items_are_dropped():
    for h, summary in OFF_TOPIC_R040:
        assert not events_mod.is_market_item({"headline": h, "summary": summary}), h
    for h, summary in ON_TOPIC_R040:
        assert events_mod.is_market_item({"headline": h, "summary": summary}), h


def test_brief_ranks_market_news_by_relevance_before_recency(make_argus):
    from argus.models import Instrument
    from argus.db import session_scope
    a = make_argus([FakeQuotes("fake", {"LNG": (200, 198), "SPY": (500, 495)})])
    now = int(datetime.now(UTC).timestamp())
    rows = [  # newest first: Cramer and a lifestyle-ish market piece are newer than the oil news
        ("Jim Cramer's top 10 things to watch in the stock market Wednesday",
         "Futures are largely in the green this morning."),
        ("Jim Cramer explains why Wall Street needs some bad news — but not too much of it", ""),
        ("Why we don't agree with a Salesforce sell call — plus, can the market hang on here",
         "Every weekday, the Investing Club releases the Homestretch."),
        ("Jefferies sees US small caps outperforming in 2027, sets market target", ""),
        ("Retailers' stock picks for the holiday season", ""),
        ("Two oil tankers hit by drones near Iraq's Basra port, third targeted further offshore", ""),
        ("Oil settles 3% higher on surprise US crude draw, Middle East tanker attacks", ""),
        ("Cheniere ships record LNG cargoes as Asian demand jumps", ""),
        ("COMMENTARY: Trading Day: S&P 500 posts lowest close since April", ""),
    ]
    old = "Stock Market Today: Dow falls as hot inflation lifts Treasury yields"  # relevant, but a week old
    a.events.finnhub = _General([{**_row(0, h, summary=s), "datetime": now - 60 * (i + 1),
                                  "url": f"https://x/{i}"} for i, (h, s) in enumerate(rows)]
                                + [{**_row(0, old), "datetime": now - 8 * 86400, "url": "https://x/old"}])
    a.portfolios.create_portfolio("p")
    a.portfolios.add_transactions("p", [TxnInput("BUY", "LNG", datetime.now(UTC) - timedelta(days=30), 10, 150)])
    with session_scope(a.engine) as s:
        s.merge(Instrument(symbol="LNG", name="CHENIERE ENERGY INC", type="Common Stock", sector="Energy"))
    got = [n["headline"] for n in a.daily_brief("p")["market_news"]]
    assert got[:3] == [rows[5][0], rows[6][0], rows[7][0]]  # oil and the held company's news, newest first
    assert got[3] == rows[8][0]  # an index move
    assert not any("Cramer" in h for h in got) and old not in got
    # Markets' list stays newest first.
    assert [n["headline"] for n in a.market_news(3)["items"]] == [h for h, _ in rows[:3]]


def test_brief_market_news_one_story_twice_at_most_and_the_sessions_wrap(make_argus):
    """r041: four oil / tanker / Iran items filled the brief with the previous evening's futures preview while
    the session's wrap (a Cramer "stocks soared" piece) and Micron's beat were left out."""
    from argus.models import Instrument
    from argus.db import session_scope
    from argus.market_calendar import market_status, session_before
    from zoneinfo import ZoneInfo
    ny = ZoneInfo("America/New_York")
    last = datetime.fromisoformat(market_status()["last_session"]).date()
    prev = session_before(last)

    def at(d, h, m=0):
        return int(datetime(d.year, d.month, d.day, h, m, tzinfo=ny).timestamp())
    wrap = "Jim Cramer says Wall Street’s worst fears didn’t materialize — and stocks soared"
    micron = "Micron beats on earnings as revenue more than quadruples"
    futures = "S&P 500, Nasdaq Futures Gain Amid Uptick In Chipmaker Stocks — META, ANT, NVDA, AVGO In Focus"
    oil = ["Oil prices settle up 4% as Iran attacks more tankers",
           "Iran hits at least eight oil tankers in a day, sources say",
           "Iran says two tankers hit mines during oil transfers as part of new Hormuz management phase",
           "Oil prices surge 3% as Iran escalates attacks on Middle East tankers"]
    rows = [(wrap, "CNBC's Jim Cramer said Thursday's market rally was driven less by positive developments.",
             at(last, 18, 15)),
            (micron, "Micron is in the midst of a growth surge due to AI demand and price hikes for memory.",
             at(last, 16, 12)),
            ("Cramer's Kimberly-Clark buy level — plus, Amazon's trillion-dollar ambitions",
             "Every weekday, the Investing Club releases the Homestretch.", at(last, 15, 37)),
            (oil[0], "", at(last, 14, 45)), (oil[1], "", at(last, 13, 40)), (oil[2], "", at(last, 13, 39)),
            (oil[3], "", at(last, 11, 4)),
            (futures, "", at(prev, 19, 34)),  # after the previous close, but the session it previews is over
            ("Stock Market Today: Dow falls as hot inflation lifts Treasury yields", "", at(prev, 15))]  # before it
    a = make_argus([FakeQuotes("fake", {"LNG": (200, 198), "NXPI": (220, 210), "SPY": (500, 495)})])
    a.events.finnhub = _General([{**_row(0, h, summary=s), "datetime": t, "url": f"https://x/{i}"}
                                 for i, (h, s, t) in enumerate(rows)])
    a.portfolios.create_portfolio("p")
    a.portfolios.add_transactions("p", [TxnInput("BUY", x, datetime.now(UTC) - timedelta(days=30), 10, 150)
                                        for x in ("LNG", "NXPI")])
    with session_scope(a.engine) as s:
        s.merge(Instrument(symbol="LNG", name="CHENIERE ENERGY INC", type="Common Stock", sector="Energy"))
        s.merge(Instrument(symbol="NXPI", name="NXP SEMICONDUCTORS NV", type="Common Stock", sector="Technology"))
    got = [n["headline"] for n in a.daily_brief("p")["market_news"]]
    assert len(got) == 5
    assert sum(h in oil for h in got) == 2
    assert wrap in got and micron in got
    assert futures not in got and not any(h.startswith("Stock Market Today") for h in got)
    # The brief takes only what Markets lists now: an item pushed out of its 10 newest isn't picked.
    assert set(got) <= {n["headline"] for n in a.market_news()["items"]}


def test_wrap_terms_score_as_an_index_move():
    from argus.services.events import rank_market_news
    items = [{"ts": "2026-12-17T20:00:00+00:00", "headline": "Retailers' stock picks for the holiday season"},
             {"ts": "2026-12-17T19:00:00+00:00", "headline": "Jim Cramer says stocks soared on relief"},
             {"ts": "2026-12-17T18:00:00+00:00", "headline": "Tech sell-off deepens into the close"}]
    assert [n["headline"] for n in rank_market_news(items)][:2] == [items[1]["headline"], items[2]["headline"]]
