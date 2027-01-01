"""Earnings and dividend calendar for held/watched symbols, plus recent earnings results and news.

Refreshed at most once per day per symbol (cached in the `event` table); ETFs simply have
no earnings rows.
"""

from __future__ import annotations

import html
import logging
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import UTC, date, datetime, time, timedelta
from typing import Callable

from sqlalchemy import Engine, delete, select

from argus.db import session_scope, upsert
from argus.market_calendar import NY, market_status, session_before
from argus.models import Event, RefreshLog
from argus.providers.base import ProviderError
from argus.services.earnings import (CONFIRM_AFTER_DAYS, CONFIRM_BEFORE_DAYS, LATE_DAYS, MATCH_DAYS, confirm_dates,
                                     differs, has_result, timing)

log = logging.getLogger("argus.events")

REFRESH_EVERY = timedelta(hours=20)
LOOKBACK_DAYS = 100  # a full quarter back, so the last report is always known
HORIZON_DAYS = 100
REFRESH_KEY = "events100"  # RefreshLog prefix; renamed when the window changes so stored events refetch
NEWS_TTL = timedelta(hours=1)
MARKET_NEWS_TTL = timedelta(minutes=5)
SESSION_NEWS_CAP = 10  # a session's headlines kept beyond `limit` when newer ones would push them out
CALENDAR_KINDS = ("earnings", "ex_dividend", "dividend_pay")  # what `refresh` stores
REPORTS = ("earnings", "eps_report")  # kinds whose past rows are reports that happened
AWAITING_REFRESH = timedelta(hours=2)  # how often a report whose date passed without a result is re-asked
AWAITING_DAYS = 5  # ... for this many days after the date
AWAITING_NOTE = "Date passed with no result yet; the date may be unconfirmed."


def _to_date(v) -> date | None:
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def _store(s, sym: str, rows: list[Event], today: date, actual: str, stored) -> None:
    """Replace the `stored` rows (a select of Event) with a provider's answer. Dates the answer no
    longer lists are dropped (a moved or cancelled report or dividend), except a past earnings report
    with its actual: providers' answers for past weeks come and go, and a report that happened stays
    happened. A row the answer still lists keeps the stored figures it now leaves out."""
    got = {(r.kind, r.d): r for r in rows}
    reported = [r.d for r in rows if r.kind in REPORTS and (r.data or {}).get(actual) is not None]
    for old in s.scalars(stored):
        new = got.get((old.kind, old.d))
        if new is not None:
            new.data = {**(old.data or {}), **{k: v for k, v in (new.data or {}).items() if v is not None}}
            new.hour = new.hour or old.hour
        elif not (old.kind in REPORTS and old.d <= today and (old.data or {}).get(actual) is not None) \
                or any(abs((d - old.d).days) <= 3 for d in reported):  # the same report, re-dated
            s.delete(old)
    s.flush()
    for r in rows:
        _put(s, r)


def _put(s, e: Event) -> None:
    """Write one event. An upsert, because the CLI or an MCP process may be storing the same one."""
    upsert(s, Event, symbol=e.symbol, kind=e.kind, d=e.d, hour=e.hour, data=e.data, source=e.source)


def _text(v) -> str:
    return re.sub(r"\s+", " ", html.unescape(v or "")).strip()


def _headline_key(h: str) -> str:
    return re.sub(r"[^0-9a-z]+", " ", h.casefold()).strip()


# Market news keeps what bears on markets (B-249): Finnhub's general feed is half world news (summits,
# militias, founder essays). A word on the headline or summary keeps an item; nothing else does. Words
# that also fit general interest ("investors", "CEO", "deal", "AI") are left out on purpose.
_MOVE = (r"rall\w*|slid\w*|slide|slump\w*|drop\w*|fall\w*|fell|rise|rises|rising|rose|gain\w*|clos\w*|dive\w*|"
         r"jump\w*|tumbl\w*|sink\w*|sank|records?|soar\w*|surg\w*|climb\w*|slip\w*|plung\w*|retreat\w*|"
         r"rebound\w*|higher|lower")
MARKET_WORDS = re.compile(r"\b(?:" + "|".join([
    r"stocks?", r"shares (?:of|in|" + _MOVE + r")", r"equit(?:y|ies)", r"indexes", r"indices", r"s&p(?: 500)?",
    r"dow(?: jones)?", r"nasdaq", r"russell 2000", r"wall street", r"markets?", r"sell-?off",
    r"treasur(?:y|ies)", r"yields?", r"fed", r"federal reserve", r"central banks?", r"boe", r"ecb",
    r"boj", r"rate (?:cuts?|hikes?)", r"interest rates?", r"inflation", r"cpi", r"producer prices",
    r"consumer prices", r"payrolls?", r"jobless", r"unemployment", r"jobs (?:report|data)", r"job market",
    r"labor market", r"gdp", r"recession", r"econom(?:y|ic|ies)", r"oil", r"crude", r"brent", r"opec",
    r"lng", r"natural gas", r"gold", r"silver", r"copper", r"commodit(?:y|ies)", r"earnings", r"profits?",
    r"revenue", r"outlook", r"guidance", r"forecasts?", r"quarterly", r"dividends?", r"buybacks?",
    r"mergers?", r"acquisitions?", r"sectors?", r"tariffs?", r"shutdown", r"budget", r"deficit",
    r"debt ceiling", r"fiscal", r"taxes", r"tax (?:cuts?|bill)", r"dollar", r"currenc(?:y|ies)", r"bitcoin",
]) + r")\b", re.I)
# Words that are market words only in context (r040): "psychologist shares phrases", an official who
# "sold hospital bonds" (an ethics story), "Carlsberg's India unit ... IPO anchor book", "cola giants rally
# against India's curbs". They keep an item only when it reads as none of lifestyle / personal advice,
# celebrity or politics-ethics, or a listing or story outside the US.
WEAK_WORDS = re.compile(r"\b(?:shares|bonds?|ipos?|listings?|rall(?:y|ies|ied))\b", re.I)
OFF_TOPIC = re.compile(r"\b(?:" + "|".join([
    r"holidays?", r"family", r"families", r"parents?", r"parenting", r"psycholog\w*", r"relationships?",
    r"dating", r"weddings?", r"wellness", r"phrases", r"tips", r"how to", r"your money", r"credit scores?",
    r"side hustles?", r"ethics", r"scandal", r"celebrit\w*", r"disclosures?", r"conflicts? of interest",
    r"india\w*", r"china", r"chinese", r"hong kong", r"japan\w*", r"korea\w*", r"london", r"europe\w*",
    r"mumbai", r"shanghai", r"shenzhen", r"tokyo", r"australia\w*", r"canad\w*", r"brazil\w*",
]) + r")\b", re.I)


# A market wrap ("Dow Dives 786 Points as American Express, Visa Slide: Stock Market Today", "World stocks
# under pressure, dollar gains"): an index or the market named, then how it moved. "(NASDAQ:META)", Dow
# Inc. and "Meta Stocks Move Lower" aren't one: "stocks" counts only opening the headline or a clause.
_STATE = (r"ends?|ended|finish\w*|mixed|flat|little changed|steady|steadies|under pressure|muted|subdued|"
          r"hesita\w*|waver\w*|wobbl\w*|struggl\w*|stall\w*|edge[sd]?|advance[sd]?|decline[sd]?|eke[sd]?")
MARKET_WRAP = re.compile(
    r"stock market today|\bhow (?:the )?major (?:u\.?s\.? )?stock indexes fared|"
    r"(?:\b(?:dow(?: jones)?(?! inc| chemical)|s&p(?: 500)?|nasdaq(?! ?:|-listed)|wall st(?:reet)?|stock market)|"
    r"(?:^|[-,:\u2013\u2014] ?|\bsays )(?:stocks(?! to\b)|stock futures|"
    r"(?:u\.?s\.?|world|global) (?:stocks|shares(?! (?:of|in)\b)|equities|equity (?:indexes|markets)|markets)))"
    r"(?![\w-])[^.:;]*?\b(?:points?|" + _MOVE + "|" + _STATE + r")\b", re.I)
WRAP_WINDOW = timedelta(days=2)  # or since the last close, if that is longer ago


def is_market_item(n: dict) -> bool:
    text = f"{n.get('headline') or ''} \n {n.get('summary') or ''}"
    return bool(MARKET_WORDS.search(text) or (WEAK_WORDS.search(text) and not OFF_TOPIC.search(text)))


# The brief's few market headlines are the most relevant, not the newest (r040: Cramer pieces and an
# ethics story filled it while oil rose 3% on tanker attacks): an index move, a market-moving term
# (oil, the Fed, rates, economic data, tariffs) and a held company score 2 each, a held sector's words
# 1; opinion pieces (Cramer, the Investing Club) lose 1. Ties go to the newer item.
MARKET_MOVING = re.compile(r"\b(?:" + "|".join([
    r"oil", r"crude", r"brent", r"wti", r"opec", r"fed", r"federal reserve", r"fomc", r"powell",
    r"rate (?:cuts?|hikes?)", r"interest rates?", r"yields?", r"treasur(?:y|ies)", r"inflation", r"cpi", r"ppi",
    r"producer prices", r"consumer prices", r"payrolls?", r"jobs (?:report|data)", r"jobless", r"unemployment",
    r"gdp", r"recession", r"tariffs?",
]) + r")\b", re.I)
COMMENTARY = re.compile(r"\bcramer\b|mad money|investing club", re.I)
SECTOR_WORDS = {
    "Energy": r"oil|crude|brent|wti|opec|natural gas|lng|energy|tankers?|pipelines?|refiner(?:y|ies)",
    "Technology": r"tech|chips?|chipmakers?|semiconductors?|software|cloud|ai",
    "Communication Services": r"telecom|wireless|5g|advertising|ad market|social media|streaming",
    "Financial Services": r"banks?|banking|lenders?|insurers?|brokers?|credit",
    "Healthcare": r"health ?care|drugs?|drugmakers?|pharma\w*|biotech|medicare|medicaid",
    "Consumer Cyclical": r"retail\w*|consumers?|automakers?|auto sales|vehicles?|housing|homebuilders?",
    "Consumer Defensive": r"grocer\w*|food|beverages?|consumer staples",
    "Industrials": r"industrials?|manufacturing|airlines?|defen[cs]e|aerospace|railroads?",
    "Utilities": r"utilit(?:y|ies)|power prices|electricity",
    "Real Estate": r"real estate|reits?|mortgages?|housing",
    "Basic Materials": r"metals?|copper|gold|steel|aluminum|chemicals?|mining|miners?",
}


# A rally or sell-off wrap names no index ("Jim Cramer says Wall Street's worst fears didn't materialize
# — and stocks soared", r041): it gets the index-move score too, and the opinion demotion doesn't apply.
WRAP_TERMS = re.compile(r"\bstocks? (?:" + _MOVE + r"|end|finish\w*)\b|\b(?:rall(?:y|ies|ied)|sell-?offs?|rout)\b",
                        re.I)
# Another country's market as the subject ("Gulf stocks mixed", "Nikkei slips, tracking Wall Street lower"):
# looked for only before the wrap's own subject, as "Wall Street ends higher on China hopes" is a US wrap.
FOREIGN = re.compile(r"\b(?:" + "|".join([
    r"gulf", r"uae", r"dubai", r"abu dhabi", r"saudi", r"beirut", r"israel\w*", r"egypt\w*", r"tur(?:key|kish)",
    r"asian?", r"asia-pacific", r"japan\w*", r"tokyo", r"nikkei", r"china", r"chinese", r"shanghai", r"hong kong",
    r"hang seng", r"korea\w*", r"kospi", r"taiwan\w*", r"india\w*", r"sensex", r"nifty", r"australia\w*", r"asx",
    r"europe\w*", r"stoxx", r"german\w*", r"dax", r"french", r"uk", r"british", r"london", r"ftse", r"russia\w*",
    r"canad\w*", r"toronto", r"tsx", r"brazil\w*", r"mexic\w*", r"latin america\w*", r"south africa\w*",
    r"emerging", r"foreign",
]) + r")\b", re.I)
# An opinion on where the market is going, or a list of picks, isn't how the session went ("Could Another 40%
# Rally Be Coming?", "4 S&P 500 Stocks That ... Can Rebound"), unless it also says how the session ended.
OUTLOOK = re.compile(r"^\d+ |\?|\b(?:could|can|will|would|should|might|sees?|expects?|forecasts?|predicts?|outlook|"
                     r"targets?|strategists?|s&p 500 (?:\w+ )?stock)\b", re.I)
ENDED = re.compile(r"\b(?:ends|ended|closes|closed|finishes|finished|settles|settled)\b", re.I)
FUTURES = re.compile(r"\bfutures\b", re.I)
# Written for a session's open or during it: stale once that session closed (r048: "...in Focus at the Opening
# Bell", "US Stocks Fall In Morning Trade"). A list to watch in the week or year ahead isn't, nor are oil futures.
PREVIEW = re.compile(
    r"\bopening bell\b|\bpre-?market\b|\bintraday\b|\bmid-?day\b|\b(?:before|ahead of) the (?:open|bell)\b|"
    r"\bat the open\b|\bopen(?:s|ed)? (?:higher|lower|mixed|flat)\b|"
    r"\b(?:morning|early|afternoon) trad(?:e|ing)\b|"
    r"\b(?:to watch|things we.re watching)\b(?!.*\b(?:week|month|year|20\d\d)\b)|"
    r"(?:^|\b(?:stock|index|equity|dow(?: jones)?|nasdaq(?: 100)?|s&p(?: 500)?|u\.?s\.?|wall street) )futures\b", re.I)


def _index_move(headline: str) -> bool:
    """Whether a headline says how the US or the world market moved (not a foreign one, not an outlook)."""
    m = MARKET_WRAP.search(headline) or WRAP_TERMS.search(headline)
    return bool(m and not FOREIGN.search(headline[:m.start()])
                and (ENDED.search(headline) or not OUTLOOK.search(headline)))


def _session_wrap(headline: str) -> bool:
    return bool(MARKET_WRAP.search(headline) and _index_move(headline) and not PREVIEW.search(headline))


# Words that don't make two headlines one story (r041: four oil / tanker / Iran items filled the top 5).
TOPIC_STOP = frozenset("""
    the and for with from into over amid after before about than that this what why how who are was were has have
    had its his her their they them you your our not but can could would will may might says said sees see new
    more most just plus here there also all any some out off per via day days week weeks year years today
    tonight morning afternoon evening monday tuesday wednesday thursday friday saturday sunday stock stocks
    market markets share shares price prices wall street investor investors trader traders trading jim cramer
    club investing mad money top things watch record high higher low lower up down percent point points
    earnings report reports quarter quarterly revenue profit profits analyst analysts buy sell sources source
    under pressure world global
    two three four five six seven eight nine ten least first second big biggest best worst
""".split())


_MOVED = re.compile(_MOVE + "|" + _STATE)  # "stocks fall" and "yields fall" aren't one story


def _topic_terms(headline: str) -> set[str]:
    words = re.findall(r"[a-z][a-z0-9&]*", headline.casefold().replace("\u2019", "'").replace("'s ", " "))
    stems = {w[:-1] if w.endswith("s") and not w.endswith("ss") and len(w) > 3 else w
             for w in words if len(w) >= 3 and w not in TOPIC_STOP}
    return {w for w in stems - TOPIC_STOP if not _MOVED.fullmatch(w)}


def rank_market_news(items: list[dict], about: list[Callable[[str], bool]] = (),
                     sectors: list[str | None] = (), moves_since: datetime | None = None) -> list[dict]:
    """Market news most relevant first (see MARKET_MOVING): `about` tests whether a text names a held
    company, `sectors` are the held symbols' sectors. An index move from before `moves_since` is out of
    date and scores nothing for it."""
    words = [SECTOR_WORDS[x] for x in dict.fromkeys(sectors) if x in SECTOR_WORDS]
    sector_re = re.compile(r"\b(?:" + "|".join(words) + r")\b", re.I) if words else None

    def score(n: dict) -> int:
        text = f"{n['headline']} \n {n.get('summary') or ''}"
        move = _index_move(n["headline"])
        current = move and not (moves_since and datetime.fromisoformat(n["ts"]) < moves_since)
        return (2 * current + 2 * bool(MARKET_MOVING.search(text))
                + 2 * any(a(text) for a in about) + bool(sector_re and sector_re.search(text))
                - (not move and bool(COMMENTARY.search(text))))
    return sorted(items, key=lambda n: (-score(n), -datetime.fromisoformat(n["ts"]).timestamp()))


def pick_market_news(items: list[dict], limit: int, since: datetime, opened: datetime, closed: datetime,
                     reopens: datetime, about: list[Callable[[str], bool]] = (),
                     sectors: list[str | None] = (), per_topic: int = 2) -> list[dict]:
    """The brief's `limit` market headlines (B-249) after the session that ran from `opened` to `closed`;
    `reopens` is the next session's open and `since` the close before (older items are dropped).

    Publication time decides what a headline is worth: a wrap published between `closed` and `reopens`
    tells how the session went, so the one closest to the close comes first, whatever else is newer or
    scores higher. Previews and intraday items (PREVIEW) from before the close are dropped, and index moves
    from before it no longer score once there is a wrap (nor, without one, from before the open). The rest
    follow by `rank_market_news`. At most `per_topic` items per story: the picks linked by a shared
    headline word other than TOPIC_STOP ("oil", "tanker", "Iran") are one, and so are the session's wraps."""
    def ts(n: dict) -> datetime:
        return datetime.fromisoformat(n["ts"])

    def stale(n: dict) -> bool:
        return ts(n) < since or (ts(n) < opened and bool(FUTURES.search(n["headline"]))) \
            or (ts(n) < closed and bool(PREVIEW.search(n["headline"])))
    items = [n for n in items if not stale(n)]
    wraps = [n for n in items if closed <= ts(n) < reopens and _session_wrap(n["headline"])]
    ranked = rank_market_news(items, about, sectors, closed if wraps else opened)
    if wraps:
        lead = min(wraps, key=lambda n: (bool(COMMENTARY.search(n["headline"])), ts(n)))
        ranked = [lead] + [n for n in ranked if n is not lead]
    out: list[dict] = []
    stories: list[tuple[set[str], int]] = []  # the picks' stories: their words, and how many picks
    wraps_left = per_topic
    for n in ranked:
        if len(out) == limit:
            break
        is_wrap = any(n is w for w in wraps)
        terms = _topic_terms(n["headline"])
        same = [x for x in stories if x[0] & terms]
        count = 1 + sum(c for _, c in same)
        if count > per_topic or (is_wrap and not wraps_left):
            continue
        wraps_left -= is_wrap
        stories = [x for x in stories if x not in same] + [(terms.union(*(w for w, _ in same)), count)]
        out.append(n)
    return out


def market_items(raw: list[dict]) -> list[dict]:
    """Finnhub general-news rows, newest first, one per headline. Reuters items come through Google News
    as "Headline - Reuters" with the headline repeated as the summary: the suffix and the echo go."""
    seen, out = set(), []
    for n in sorted(raw, key=lambda n: -(n.get("datetime") or 0)):
        source = _text(n.get("source")) or None
        headline = _text(n.get("headline"))
        if source and headline.casefold().endswith(f" - {source.casefold()}"):
            headline = headline[: -len(source) - 3].rstrip()
        key = _headline_key(headline)
        if not key or key in seen or not n.get("datetime"):
            continue
        seen.add(key)
        summary = _text(n.get("summary"))
        if source and summary.casefold().endswith(source.casefold()):
            echo = summary[: -len(source)].rstrip(" -")
            summary = "" if _headline_key(echo) == key else summary
        out.append({"ts": datetime.fromtimestamp(n["datetime"], UTC).isoformat(), "headline": headline,
                    "source": source, "url": n.get("url") or None,
                    "summary": None if not summary or _headline_key(summary) == key else summary})
    return out


class EventsService:
    def __init__(self, engine: Engine, finnhub=None, yahoo=None, sec=None):
        self.engine = engine
        self.finnhub = finnhub
        self.yahoo = yahoo
        self.sec = sec
        self._news: dict[tuple, tuple[datetime, list[dict]]] = {}  # (symbol, days, session) -> (time, items)
        self._market_news: tuple[datetime, list[dict]] | None = None
        self._reports_failed: dict[str, datetime] = {}  # symbol -> last failed fetch of Yahoo's report dates
        self._locks: dict[str, threading.Lock] = {}  # RefreshLog key -> lock held while it is refreshed

    # -- refresh --------------------------------------------------------------
    @contextmanager
    def _refreshing(self, prefix: str, symbols: list[str]):
        """Hold the symbols' locks for one kind of refresh. A page's requests arrive together and all find
        the same symbols due: the first fetches them, and the others wait here, check again what is due and
        find it done. Only due symbols are locked, so fresh ones are read without waiting; the locks are
        taken in order and never nested across kinds, so two refreshes can't block each other (B-317)."""
        held: list[threading.Lock] = []
        try:
            for key in sorted({f"{prefix}:{x}" for x in symbols}):
                lock = self._locks.setdefault(key, threading.Lock())
                lock.acquire()
                held.append(lock)
            yield
        finally:
            for lock in held:
                lock.release()

    def _fresh(self, prefix: str, symbols, within: timedelta) -> set[str]:
        """The symbols whose `prefix` refresh ran less than `within` ago."""
        now = datetime.now(UTC)
        with session_scope(self.engine) as s:
            return {r.key.split(":", 1)[1] for r in s.scalars(select(RefreshLog).where(
                RefreshLog.key.in_([f"{prefix}:{x}" for x in symbols]))) if now - r.at < within}

    def _stale(self, symbols: list[str], force: bool, today: date) -> list[str]:
        """Symbols due a refresh: daily, or every couple of hours while a report whose date passed
        has no result yet (so it shows as reported soon after the numbers come out)."""
        if force:
            return symbols
        now = datetime.now(UTC)
        with session_scope(self.engine) as s:
            waiting = {e.symbol for e in s.scalars(select(Event).where(
                Event.symbol.in_(symbols), Event.kind == "earnings",
                Event.d >= today - timedelta(days=AWAITING_DAYS), Event.d <= today))
                if (e.data or {}).get("epsActual") is None and (e.data or {}).get("revenueActual") is None}
            fresh = {sym for r in s.scalars(select(RefreshLog).where(
                RefreshLog.key.in_([f"{REFRESH_KEY}:{x}" for x in symbols])))
                if now - r.at < (AWAITING_REFRESH if (sym := r.key.split(":", 1)[1]) in waiting else REFRESH_EVERY)}
        return [x for x in symbols if x not in fresh]

    def refresh(self, symbols: list[str], force: bool = False, today: date | None = None) -> dict:
        today = today or datetime.now(UTC).date()
        start, end = today - timedelta(days=LOOKBACK_DAYS), today + timedelta(days=HORIZON_DAYS)
        refreshed: list[str] = []
        failed: dict[str, str] = {}
        for sym in self._stale(symbols, force, today):
            with self._refreshing(REFRESH_KEY, [sym]):
                if not self._stale([sym], force, today):
                    continue  # another request refreshed it meanwhile
                rows: list[Event] = []
                try:
                    rows += self._earnings(sym, start, end)
                    rows += self._dividends(sym, start, end)
                except ProviderError as e:
                    failed[sym] = str(e)
                    continue
                with session_scope(self.engine) as s:
                    # Only the kinds this calendar fills: Yahoo's report dates and Finnhub's EPS history
                    # share the table, and wiping them here lost last quarter's report on every refresh.
                    _store(s, sym, rows, today, "epsActual", select(Event).where(
                        Event.symbol == sym, Event.kind.in_(CALENDAR_KINDS), Event.d >= start, Event.d <= end))
                    upsert(s, RefreshLog, key=f"{REFRESH_KEY}:{sym}", at=datetime.now(UTC))
                refreshed.append(sym)
        self._refresh_filings(symbols, today)
        return {"refreshed": refreshed, "failed": failed}

    def _refresh_filings(self, symbols: list[str], today: date) -> None:
        """Store when results came out by SEC's 8-Ks (`results_8k` events) for the symbols that need it: those
        with a report date that passed without a result. Reads then need no request. Asked at most every
        couple of hours per symbol, failures included; the submissions index may be cached already."""
        if self.sec is None:
            return
        with session_scope(self.engine) as s:
            waiting = {e.symbol for e in s.scalars(select(Event).where(
                Event.symbol.in_(symbols), Event.kind.in_(REPORTS),
                Event.d >= today - timedelta(days=LATE_DAYS), Event.d <= today)) if not has_result(e.data or {})}
        for sym in sorted(waiting - self._fresh("results8k", waiting, AWAITING_REFRESH)):
            with self._refreshing("results8k", [sym]):
                if not self._fresh("results8k", [sym], AWAITING_REFRESH):
                    self._fetch_filings(sym)

    def _fetch_filings(self, sym: str) -> None:
        now = datetime.now(UTC)
        try:
            filed = self.sec.results_filings(sym, int(AWAITING_REFRESH.total_seconds()))
        except ProviderError as e:
            log.warning("results filings %s: %s", sym, e)
            filed = None
        with session_scope(self.engine) as s:
            if filed is not None:
                s.execute(delete(Event).where(Event.symbol == sym, Event.kind == "results_8k"))
                for f in filed:  # newest first: of two on one day the earlier stays
                    _put(s, Event(symbol=sym, kind="results_8k", d=date.fromisoformat(f["date"]), hour=f["hour"],
                                  data={"filed": f["filed"]}, source="sec"))
            upsert(s, RefreshLog, key=f"results8k:{sym}", at=now)

    def _confirm(self, rows: list[dict]) -> list[dict]:
        """Report rows (dicts with symbol, date, hour) with the dates that passed without a result moved to
        when the results came out: Yahoo's report that has its EPS, else an 8-K with item 2.02 (confirm_dates)."""
        today = datetime.now(NY).date()
        need = {r["symbol"] for r in rows if r["date"] <= today.isoformat() and not has_result(r)}
        if not need:
            return rows
        known: dict[str, list[dict]] = {sym: [] for sym in need}
        with session_scope(self.engine) as s:
            for e in s.scalars(select(Event).where(Event.symbol.in_(need), Event.kind.in_(("eps_report", "results_8k")))):
                source = "sec_8k" if e.kind == "results_8k" else "yahoo"
                if source == "sec_8k" or has_result(e.data or {}):
                    known[e.symbol].append({"date": e.d.isoformat(), "hour": e.hour, "source": source})
        out = [r for r in rows if r["symbol"] not in need]
        for sym, confirmed in known.items():
            out += confirm_dates([r for r in rows if r["symbol"] == sym], confirmed, today)
        return sorted(out, key=lambda r: (r["date"], r["symbol"]))

    def _earnings(self, sym: str, start: date, end: date) -> list[Event]:
        out: dict[date, Event] = {}
        if self.finnhub is not None:
            for r in self.finnhub.earnings_calendar(sym, start, end):
                d = _to_date(r.get("date"))
                if d is None:
                    continue
                data = {k: r.get(k) for k in ("epsEstimate", "epsActual", "revenueEstimate", "revenueActual",
                                              "quarter", "year")}
                if data.get("epsActual") is not None and data.get("epsEstimate"):
                    data["epsSurprisePct"] = (data["epsActual"] / data["epsEstimate"] - 1) * 100 \
                        if data["epsEstimate"] > 0 else None
                out[d] = Event(symbol=sym, kind="earnings", d=d, hour=r.get("hour") or None, data=data,
                               source="finnhub")
        if not out and self.yahoo is not None:
            cal = self.yahoo.get_calendar(sym)
            for v in cal.get("Earnings Date") or []:
                d = _to_date(v)
                if d and start <= d <= end:
                    out[d] = Event(symbol=sym, kind="earnings", d=d, hour=None,
                                   data={"epsEstimate": cal.get("Earnings Average"),
                                         "revenueEstimate": cal.get("Revenue Average")}, source="yahoo")
        return list(out.values())

    def _dividends(self, sym: str, start: date, end: date) -> list[Event]:
        if self.yahoo is None:
            return []
        cal = self.yahoo.get_calendar(sym)
        out = []
        for key, kind in (("Ex-Dividend Date", "ex_dividend"), ("Dividend Date", "dividend_pay")):
            d = _to_date(cal.get(key))
            if d and start <= d <= end:
                out.append(Event(symbol=sym, kind=kind, d=d, hour=None, data={}, source="yahoo"))
        return out

    # -- queries --------------------------------------------------------------
    def latest_results(self, symbols: list[str]) -> dict[str, dict]:
        """Most recent reported quarter per symbol from Finnhub's earnings history (EPS actual vs
        estimate; `period` is the fiscal quarter end, not the report date). Cached ~a day."""
        if self.finnhub is None or not symbols:
            return {}
        fresh = self._fresh("results", symbols, REFRESH_EVERY)
        for sym in [x for x in symbols if x not in fresh]:
            with self._refreshing("results", [sym]):
                if not self._fresh("results", [sym], REFRESH_EVERY):
                    self._fetch_results(sym)
        out: dict[str, dict] = {}
        with session_scope(self.engine) as s:
            for e in s.scalars(select(Event).where(Event.symbol.in_(symbols), Event.kind == "eps_result")
                               .order_by(Event.d)):
                out[e.symbol] = {"period": e.d.isoformat(), **(e.data or {})}
        return out

    def _fetch_results(self, sym: str) -> None:
        now = datetime.now(UTC)
        try:
            rows = self.finnhub.earnings_surprises(sym)
        except ProviderError as e:
            log.warning("earnings results %s: %s", sym, e)
            return
        with session_scope(self.engine) as s:
            s.execute(delete(Event).where(Event.symbol == sym, Event.kind == "eps_result"))
            for r in rows:
                d = _to_date(r.get("period"))
                if d is not None and r.get("actual") is not None:
                    _put(s, Event(symbol=sym, kind="eps_result", d=d, hour=None, source="finnhub", data={
                        "epsActual": r.get("actual"), "epsEstimate": r.get("estimate"),
                        "epsSurprisePct": r.get("surprisePercent"), "quarter": r.get("quarter"),
                        "year": r.get("year")}))
            upsert(s, RefreshLog, key=f"results:{sym}", at=now)

    def results_history(self, symbol: str) -> list[dict]:
        """Finnhub's EPS history for one symbol (last ~4 quarters, adjusted), refreshed ~daily."""
        self.latest_results([symbol])
        with session_scope(self.engine) as s:
            return [{"period": e.d.isoformat(), **(e.data or {})}
                    for e in s.scalars(select(Event).where(Event.symbol == symbol, Event.kind == "eps_result"))]

    def _refresh_reports(self, symbols: list[str], retry: timedelta = timedelta(0)) -> None:
        """Yahoo's report dates and EPS for the symbols due them (~daily); a failed one after `retry`."""
        if self.yahoo is None or not hasattr(self.yahoo, "get_earnings_dates"):
            return

        def due(symbols: list[str]) -> list[str]:
            now = datetime.now(UTC)
            fresh = self._fresh("epsdates", symbols, REFRESH_EVERY)
            return [x for x in symbols if x not in fresh and now - self._reports_failed.get(x, now - retry) >= retry]
        if todo := due(symbols):
            with self._refreshing("epsdates", todo):
                self._fetch_reports(due(todo))

    def _fetch_reports(self, symbols: list[str]) -> None:
        if not symbols:
            return
        now = datetime.now(UTC)

        def fetch(sym: str) -> list[dict] | None:
            try:
                return self.yahoo.get_earnings_dates(sym, limit=24)
            except ProviderError as e:
                log.warning("earnings dates %s: %s", sym, e)
                return None
        with ThreadPoolExecutor(max_workers=8) as pool:
            fetched = dict(zip(symbols, pool.map(fetch, symbols)))
        for symbol, rows in fetched.items():
            if rows is None:
                self._reports_failed[symbol] = now
                continue
            events = [Event(symbol=symbol, kind="eps_report", d=r["at"].astimezone(NY).date(),
                            hour=timing(r["at"], None), source="yahoo",
                            data={"eps_estimate": r.get("eps_estimate"), "eps_actual": r.get("eps_actual"),
                                  "surprise_pct": r.get("surprise_pct")}) for r in rows]
            with session_scope(self.engine) as s:
                _store(s, symbol, events, now.astimezone(NY).date(), "eps_actual",
                       select(Event).where(Event.symbol == symbol, Event.kind == "eps_report"))
                upsert(s, RefreshLog, key=f"epsdates:{symbol}", at=now)

    def eps_disputed(self, rows: list[dict], refresh: bool = True) -> list[str]:
        """The symbols of `rows` (reports with Finnhub's EPS) for which Yahoo has a materially different actual
        for what may be the same report: whose figure is on the estimate's basis has to be worked out (B-269)."""
        mine = [r for r in rows if r.get("epsActual") is not None and r.get("source") == "finnhub"
                and r.get("eps_source") != "yahoo"]
        syms = sorted({r["symbol"] for r in mine})
        if not syms:
            return []
        if refresh:
            self._refresh_reports(syms, AWAITING_REFRESH)
        yahoo: dict[str, list[tuple[date, float]]] = {}
        with session_scope(self.engine) as s:
            for e in s.scalars(select(Event).where(Event.symbol.in_(syms), Event.kind == "eps_report")):
                yahoo.setdefault(e.symbol, []).append((e.d, (e.data or {}).get("eps_actual")))

        def same_report(r: dict, d: date) -> bool:
            if r["date"]:
                return abs((d - date.fromisoformat(r["date"])).days) <= CONFIRM_AFTER_DAYS
            return -45 <= (d - date.fromisoformat(r["period"])).days <= MATCH_DAYS  # as earnings._pair_results
        return sorted({r["symbol"] for r in mine
                       if any(differs(a, r["epsActual"]) and same_report(r, d) for d, a in yahoo.get(r["symbol"], []))})

    def report_history(self, symbol: str) -> list[dict]:
        """Yahoo's earnings report dates with timing and EPS estimate/actual (years back, plus the next
        one), refreshed ~daily. Kept as `eps_report` events so they survive provider outages."""
        self._refresh_reports([symbol])
        with session_scope(self.engine) as s:
            rows = [{"symbol": symbol, "date": e.d.isoformat(), "hour": e.hour, **(e.data or {})}
                    for e in s.scalars(select(Event).where(Event.symbol == symbol, Event.kind == "eps_report")
                                       .order_by(Event.d))]
        return self._confirm(rows)

    def between(self, symbols: list[str], start: date, end: date, kinds: list[str] | None = None) -> list[dict]:
        """Stored events by date. An earnings row is dated when the results came out, once that's known,
        rather than by the provider's passed date (_confirm), and is in the window by that date."""
        with session_scope(self.engine) as s:
            q = select(Event).where(Event.symbol.in_(symbols), Event.d >= start - timedelta(days=CONFIRM_AFTER_DAYS),
                                    Event.d <= end + timedelta(days=CONFIRM_BEFORE_DAYS))
            if kinds:
                q = q.where(Event.kind.in_(kinds))
            rows = [{"symbol": e.symbol, "kind": e.kind, "date": e.d.isoformat(), "hour": e.hour,
                     **{k: v for k, v in (e.data or {}).items() if v is not None}, "source": e.source}
                    for e in s.scalars(q.order_by(Event.d, Event.symbol))]
        earnings = self._confirm([r for r in rows if r["kind"] == "earnings"])
        rows = sorted([r for r in rows if r["kind"] != "earnings"] + earnings,
                      key=lambda r: (r["date"], r["symbol"], r["kind"]))
        return [r for r in rows if start.isoformat() <= r["date"] <= end.isoformat()]

    def with_results(self, rows: list[dict]) -> list[dict]:
        """`between` rows, with Yahoo's stored EPS (estimate, actual, surprise) on an earnings row whose
        calendar entry has no actual but Yahoo's report within 2 days does, else Finnhub's EPS history for
        the same fiscal quarter: the report happened."""
        need = [r for r in rows if r["kind"] == "earnings" and r.get("epsActual") is None
                and r.get("revenueActual") is None]
        if not need:
            return rows
        with session_scope(self.engine) as s:
            yahoo = [(e.symbol, e.d, e.data or {}) for e in s.scalars(select(Event).where(
                Event.symbol.in_({r["symbol"] for r in need}), Event.kind == "eps_report"))
                if (e.data or {}).get("eps_actual") is not None]
            results = {(e.symbol, e.data.get("quarter"), e.data.get("year")): e.data for e in s.scalars(select(Event).where(
                Event.symbol.in_({r["symbol"] for r in need}), Event.kind == "eps_result")) if e.data}
        for r in need:
            d = date.fromisoformat(r["date"])
            if hit := next((x for sym, yd, x in yahoo if sym == r["symbol"] and abs((yd - d).days) <= 2), None):
                r.update({"epsActual": hit["eps_actual"], "epsEstimate": hit.get("eps_estimate"),
                          "epsSurprisePct": hit.get("surprise_pct"), "eps_source": "yahoo"})
            elif r.get("quarter") and (hit := results.get((r["symbol"], r["quarter"], r.get("year")))):
                r.update({k: hit.get(k) for k in ("epsActual", "epsEstimate", "epsSurprisePct")})
        return rows

    @staticmethod
    def happened(row: dict) -> bool:
        """Whether an earnings row's results are out: it has an actual, or a source that dates the release."""
        return has_result(row) or bool(row.get("confirmed"))

    def next_earnings(self, symbols: list[str], today: date) -> dict[str, date]:
        out: dict[str, date] = {}
        for e in self.between(symbols, today, today + timedelta(days=HORIZON_DAYS), ["earnings"]):
            out.setdefault(e["symbol"], date.fromisoformat(e["date"]))
        return out

    def news(self, symbol: str, days: int = 3, limit: int = 5, session: date | None = None) -> list[dict]:
        """Recent headlines (Finnhub), newest first, cached for an hour per symbol and window.

        With `session` (a trading day), the headlines that session traded on (from the previous close to
        its close) are kept too, up to SESSION_NEWS_CAP beyond `limit`: on a Monday a busy weekend would
        otherwise push Friday's news out of `limit`, and out of Finnhub's answer, which holds only the
        newest ~250 items of the window."""
        if self.finnhub is None:
            return []
        now = datetime.now(UTC)
        key = (symbol, days, session)
        hit = self._news.get(key)
        if hit and now - hit[0] < NEWS_TTL:
            items = hit[1]
        else:
            start = now.date() - timedelta(days=days)
            if session:
                lo, hi = (datetime.combine(d, time(16), NY).timestamp() for d in (session_before(session), session))
                start = min(start, datetime.fromtimestamp(lo, UTC).date())
            try:
                raw = self.finnhub.company_news(symbol, start, now.date())
                # The answer doesn't reach back past the previous close: truncated (or nothing there). Ask
                # for the session's days on their own; Finnhub's dates are UTC dates.
                if session and raw and min(n.get("datetime", 0) for n in raw) > lo:
                    raw += self.finnhub.company_news(symbol, datetime.fromtimestamp(lo, UTC).date(),
                                                     datetime.fromtimestamp(hi, UTC).date())
            except ProviderError as e:
                log.warning("news %s: %s", symbol, e)
                return []
            seen, items = set(), []
            for n in sorted(raw, key=lambda n: -n.get("datetime", 0)):
                if n.get("headline") and (n.get("url"), n.get("headline")) not in seen:
                    seen.add((n.get("url"), n.get("headline")))
                    items.append({"ts": datetime.fromtimestamp(n["datetime"], UTC).isoformat(),
                                  "headline": n.get("headline"), "source": n.get("source"), "url": n.get("url"),
                                  "summary": n.get("summary") or None,
                                  "_session": bool(session) and lo < n["datetime"] <= hi})
            self._news[key] = (now, items)
        out = items[:limit] + [n for n in items[limit:] if n["_session"]][:SESSION_NEWS_CAP]
        return [{k: v for k, v in n.items() if k != "_session"} for n in out]

    def market_news(self) -> list[dict]:
        """Market-wide headlines (Finnhub's general feed): politics, macro, index moves that no one
        company's news carries, only those that bear on markets (`is_market_item`; none left is an empty
        list). Cached for MARKET_NEWS_TTL; a failure raises ProviderError and isn't cached."""
        if self.finnhub is None:
            raise ProviderError("Finnhub is off (no FINNHUB_API_KEY)")
        now = datetime.now(UTC)
        if self._market_news and now - self._market_news[0] < MARKET_NEWS_TTL:
            return self._market_news[1]
        items = [n for n in market_items(self.finnhub.general_news()) if is_market_item(n)]
        self._market_news = (now, items)
        return items

    def with_market_wraps(self, items: list[dict]) -> list[dict]:
        """`items` (market news) plus the market-wrap headlines (`MARKET_WRAP`) of the last WRAP_WINDOW
        (since the last close over a long weekend) in company news already cached (the brief's and research's fetches): no request of its own. Newest
        first, one per headline."""
        since = min(datetime.now(UTC) - WRAP_WINDOW, datetime.fromisoformat(market_status()["last_close"]))
        seen, out = {_headline_key(n["headline"]) for n in items}, list(items)
        for _, cached in list(self._news.values()):
            for n in cached:
                key = _headline_key(n["headline"])
                if key not in seen and MARKET_WRAP.search(n["headline"]) and datetime.fromisoformat(n["ts"]) >= since:
                    seen.add(key)
                    out.append({"ts": n["ts"], "headline": _text(n["headline"]), "source": n.get("source"),
                                "url": n.get("url"), "summary": _text(n.get("summary")) or None})
        return sorted(out, key=lambda n: n["ts"], reverse=True) if len(out) > len(items) else items
