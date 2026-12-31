"""Market-wide data: index/commodity/currency history (Yahoo), the Treasury yield curve (treasury.gov),
FOMC meeting dates (federalreserve.gov) and US economic releases (Nasdaq's calendar). All free and
keyless; each piece is cached in memory and fails on its own.
"""

from __future__ import annotations

import csv
import html
import io
import json
import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

from argus.market_calendar import session_before, sessions_between
from argus.providers.base import ProviderError

log = logging.getLogger("argus.macro")

# Treasury retired its `daily-treasury-rates.csv/{year}/all` export in late 2026 (404, B-219); its rate pages
# now read static files: one CSV per year and one for the current month, same columns as before.
PARTIAL_TTL_S = 30  # quote rows some batches are missing from
TREASURY_BASE = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
TREASURY_YEAR_URL = TREASURY_BASE + "daily-treasury-rate-archives/par-yield-curve-rates-{year}.csv"
TREASURY_MONTH_URL = TREASURY_BASE + "current-month/par-yield-curve/csv/current-month.csv"
# A curve missing a source (last year's file, say) is fetched again sooner than a complete one.
TREASURY_TTL_S = 6 * 3600
TREASURY_RETRY_S = 30 * 60
FED_URL = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
NASDAQ_URL = "https://api.nasdaq.com/api/calendar/economicevents"
# By first three letters: the Fed writes "January" but also "Apr/May", "Oct/Nov" for meetings across a month end.
MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
# Nasdaq's calendar is off from what it looks like (raw feed checked Oct and Nov 2026, B-006).
# `?date=D` answers with the releases of the day before D; only when Nasdaq's answers flip (B-034) does a
# date answer with its own day, and then the next date repeats it. The "gmt" column is a clock at one
# fixed offset for every row, whatever the row's date: New York's offset at the time of the fetch (EDT
# in October, so November's payrolls showed "09:30"; EST since Nov 1, so October's showed an hour early).
# The offset is read off releases whose New York time never changes, and is New York's current one
# when no such row is in the answer.
NASDAQ_LAG = timedelta(days=1)
NASDAQ_ANCHORS = {"Initial Jobless Claims": "08:30", "Continuing Jobless Claims": "08:30", "Nonfarm Payrolls": "08:30",
                  "Unemployment Rate": "08:30", "Core CPI": "08:30", "Retail Sales": "08:30", "Housing Starts": "08:30",
                  "ISM Manufacturing PMI": "10:00", "ISM Non-Manufacturing PMI": "10:00", "JOLTS Job Openings": "10:00",
                  "CB Consumer Confidence": "10:00", "Michigan Consumer Sentiment": "10:00",
                  "Crude Oil Inventories": "10:30", "Natural Gas Storage": "10:30", "Fed Interest Rate Decision": "14:00"}
NY = ZoneInfo("America/New_York")
# Nasdaq's per-date answers shift within minutes, so a fetch can drop or misdate a whole day (B-034):
# rows seen since the last session are kept and merged into later fetches, and an answer with no rows
# for a trading day today is retried soon rather than held for the usual 6 h.
ECON_TTL_S = 6 * 3600
ECON_RETRY_S = 10 * 60
# Nasdaq also answers some dates with no rows at all, for hours, future days included (B-135): a fetch
# missing a trading day is held for an hour rather than 6 h. One that leaves today or the next two sessions
# (the days the brief speaks for) with nothing to show at all is retried as soon as a missing today (B-266).
ECON_GAP_S = 3600
ECON_NEAR_SESSIONS = 2
ECON_KEEP_DAYS = 7
# Bumped when the way rows are dated changes, so rows kept under the old dating are dropped, not doubled.
ECON_STORE_VERSION = 2
TENORS = ["1 Mo", "2 Mo", "3 Mo", "4 Mo", "6 Mo", "1 Yr", "2 Yr", "3 Yr", "5 Yr", "7 Yr", "10 Yr", "20 Yr", "30 Yr"]


def _short_http_error(e: Exception) -> str:
    """'404 Not Found' rather than httpx's paragraph with the URL and a docs link."""
    if isinstance(e, httpx.HTTPStatusError):
        return f"{e.response.status_code} {e.response.reason_phrase}".strip()
    return str(e) or type(e).__name__


class MacroProvider:
    def __init__(self, client: httpx.Client | None = None, cache_dir: Path | None = None):
        self._client = client or httpx.Client(timeout=20, follow_redirects=True,
                                              headers={"User-Agent": "Mozilla/5.0 (argus portfolio monitor)",
                                                       "Accept": "application/json, text/csv, text/html"})
        self._cache: dict[str, tuple[float, object, float]] = {}
        self._lock = threading.Lock()
        self._releases_path = cache_dir / "econ_releases.json" if cache_dir else None
        self._releases: dict[str, dict] | None = None  # "date|time|event" -> row, loaded on first use
        self._econ_answers: dict[date, list[dict]] = {}  # query date -> its last good answer (B-156)

    def _memo(self, key: str, ttl, fn):
        """`ttl` in seconds, or a function of the fetched value giving it."""
        with self._lock:
            hit = self._cache.get(key)
        if hit and time.monotonic() - hit[0] < hit[2]:
            return hit[1]
        try:
            value = fn()
        except Exception as e:  # noqa: BLE001
            if hit:  # stale beats nothing
                log.warning("%s refresh failed, serving cached: %s", key, e)
                return hit[1]
            raise ProviderError(f"{key}: {e}") from e
        with self._lock:
            self._cache[key] = (time.monotonic(), value, ttl(value) if callable(ttl) else ttl)
        return value

    # -- prices ------------------------------------------------------------------------------
    def closes(self, symbols: list[str], period: str = "13mo") -> dict[str, dict[date, float]]:
        """Daily closes for Yahoo symbols as given (^VIX, JPY=X, CL=F...), one batch download."""
        def fetch():
            from argus.providers.yahoo import _yf

            df = _yf().download(symbols, period=period, interval="1d", auto_adjust=False, group_by="ticker",
                             progress=False, threads=True)
            out: dict[str, dict[date, float]] = {}
            for s in symbols:
                try:
                    col = df[s]["Close"].dropna()
                except KeyError:
                    continue
                out[s] = {ts.date(): float(v) for ts, v in col.items()}
            return out
        return self._memo(f"closes:{','.join(symbols)}:{period}", 15 * 60, fetch)

    def intraday(self, symbols: list[str], period: str = "10d", interval: str = "30m") -> dict[str, list[tuple[datetime, float]]]:
        """Intraday closes (bar start, close) for Yahoo symbols, one batch download. The futures' daily
        bars don't hold their settles (B-016): the settles are read from these at the settle time."""
        def fetch():
            from argus.providers.yahoo import _yf

            df = _yf().download(symbols, period=period, interval=interval, auto_adjust=False, group_by="ticker",
                                progress=False, threads=True)
            out: dict[str, list[tuple[datetime, float]]] = {}
            for s in symbols:
                try:
                    col = df[s]["Close"].dropna()
                except KeyError:
                    continue
                out[s] = [(ts.to_pydatetime(), float(v)) for ts, v in col.items()]
            return out
        return self._memo(f"intraday:{','.join(symbols)}:{period}:{interval}", 5 * 60, fetch)

    def quote_rows(self, symbols: list[str], fields: str, ttl: float = 5 * 60) -> list[dict]:
        """Yahoo batch quote rows (100 symbols per request) for a fixed list, e.g. the breadth universe.
        When some batches fail (B-298) the rows of the others come back, kept only briefly; an error when all do."""
        from argus.providers.yahoo import YahooProvider

        def fetch():
            rows, failed = YahooProvider.quote_batches(symbols, fields)
            if failed and not rows:
                raise next(iter(failed.values()))
            return rows, failed

        return self._memo(f"quotes:{len(symbols)}:{hash(tuple(symbols))}:{fields}",
                          lambda got: min(ttl, PARTIAL_TTL_S) if got[1] else ttl, fetch)[0]

    # -- Treasury curve ----------------------------------------------------------------------
    def treasury_curve(self) -> dict[date, dict[str, float]]:
        """{date: {tenor: yield %}} for this year and last year (par yield curve, daily). Each file fails
        on its own: this year's alone gives today's curve; only when none answers is it an error."""
        def fetch():
            out: dict[date, dict[str, float]] = {}
            failed: list[str] = []
            year = date.today().year
            for name, url in ((f"{year - 1}", TREASURY_YEAR_URL.format(year=year - 1)),
                              (f"{year}", TREASURY_YEAR_URL.format(year=year)), ("current month", TREASURY_MONTH_URL)):
                try:
                    r = self._client.get(url)
                    r.raise_for_status()
                    rows = self.parse_treasury_csv(r.text)
                except Exception as e:  # noqa: BLE001
                    failed.append(f"{name}: {_short_http_error(e)}")
                    continue
                out.update(rows)
            if not out:
                raise RuntimeError("yield curve files didn't answer (" + "; ".join(failed) + ")")
            if failed:
                log.warning("treasury curve partly loaded: %s", "; ".join(failed))
            return out, bool(failed)
        curve, _ = self._memo("treasury", lambda v: TREASURY_RETRY_S if v[1] else TREASURY_TTL_S, fetch)
        return curve

    @staticmethod
    def parse_treasury_csv(text: str) -> dict[date, dict[str, float]]:
        rows = csv.DictReader(io.StringIO(text))
        if not rows.fieldnames or "Date" not in rows.fieldnames:
            raise ValueError("not a yield curve CSV")
        out = {}
        for row in rows:
            d = datetime.strptime(row["Date"], "%m/%d/%Y").date()
            out[d] = {t: float(row[t]) for t in TENORS if row.get(t) not in (None, "")}
        return out

    # -- FOMC --------------------------------------------------------------------------------
    def fomc_meetings(self) -> list[dict]:
        """Scheduled FOMC meetings (this year and next, as far as published). `projections` marks the
        meetings with a Summary of Economic Projections (dot plot)."""
        def fetch():
            text = self._client.get(FED_URL).text
            out = []
            for year in (date.today().year, date.today().year + 1):
                start = text.find(f"{year} FOMC Meetings")
                if start < 0:
                    continue
                end = text.find(" FOMC Meetings", start + 20)
                section = text[start:end if end > 0 else None]
                for month, days in re.findall(r'fomc-meeting__month[^>]*>\s*<strong>([^<]+)</strong>.*?fomc-meeting__date[^>]*>([^<]+)<',
                                              section, re.S):
                    names = [x.strip() for x in month.split("/")]
                    keys = [n[:3].lower() for n in names]
                    nums = re.findall(r"\d+", days)
                    if any(k not in MONTHS for k in keys) or not nums:
                        continue
                    m, first_m = MONTHS[keys[-1]], MONTHS[keys[0]]
                    last = int(nums[-1])
                    if len(keys) == 1 and len(nums) == 2 and int(nums[1]) < int(nums[0]):  # "31-1" under one month name
                        m = m % 12 + 1
                    rolls = m < first_m  # "Dec/Jan": the meeting ends in January of the next year
                    month = names[-1]
                    out.append({"date": date(year + rolls, m, last).isoformat(), "days": days.replace("*", "").strip(),
                                "month": month, "projections": "*" in days})
            return out
        return self._memo("fomc", 24 * 3600, fetch)

    # -- US economic releases ----------------------------------------------------------------
    @staticmethod
    def nasdaq_offset(days: list[tuple[date, list[dict]]]) -> timedelta:
        """The fixed UTC offset of the "gmt" clock in one fetch of Nasdaq's calendar: the most common one
        the anchor releases (fixed New York times) give, else New York's offset now."""
        votes: dict[timedelta, int] = {}
        for d, rows in days:
            for x in rows:
                m = re.fullmatch(r"(\d{1,2}):(\d{2})", x["gmt"] or "")
                et = NASDAQ_ANCHORS.get(x["eventName"])
                if not (m and et):
                    continue
                h, mi = map(int, et.split(":"))
                real = datetime(d.year, d.month, d.day, h, mi, tzinfo=NY)
                off = timedelta(hours=int(m[1]) - h, minutes=int(m[2]) - mi) + real.utcoffset()
                votes[off] = votes.get(off, 0) + 1
        return max(votes, key=votes.get) if votes else datetime.now(NY).utcoffset()

    @staticmethod
    def nasdaq_slot(day: date, gmt: str | None, offset: timedelta) -> tuple[date, str | None]:
        """(New York date, "HH:MM" Eastern) for a row of Nasdaq's calendar for `day`, its clock at
        `offset`; New York's offset is the one on that date. Non-clock values ("All Day", "Tentative")
        keep the day and the text as is."""
        m = re.fullmatch(r"(\d{1,2}):(\d{2})", gmt or "")
        if not m:
            return day, gmt
        t = datetime(day.year, day.month, day.day, int(m[1]), int(m[2]), tzinfo=timezone(offset)).astimezone(NY)
        return t.date(), t.strftime("%H:%M")

    @staticmethod
    def _nasdaq_days(queries: list[date], per_day: list[list[dict]]) -> list[tuple[date, list[dict]]]:
        """(release day, rows) for the answers to consecutive daily queries. A query answers with the
        day before, unless the next query repeats its rows: then it answered with its own day and the
        copy is skipped. Nothing else moves an answer, so a sparse day (Sunday's lone OPEC row on
        Monday's query) can't shift the days after it."""
        sig = lambda rows: [(x["gmt"], x["eventName"]) for x in rows]  # noqa: E731  actuals fill in between fetches
        out = []
        for i, (q, rows) in enumerate(zip(queries, per_day)):
            if i and rows and sig(rows) == sig(per_day[i - 1]):
                continue  # the copy of the previous answer, already placed
            own = bool(rows) and i + 1 < len(per_day) and sig(rows) == sig(per_day[i + 1])
            out.append((q if own else q - NASDAQ_LAG, rows))
        return out

    def economic_events(self, days: int = 21) -> list[dict]:
        """The rows of `economic_calendar`, without its note."""
        return self.economic_calendar(days)[0]

    def economic_calendar(self, days: int = 21) -> tuple[list[dict], str | None]:
        """(rows, note) for US releases from Nasdaq's economic calendar from the last trading session before
        today through the next `days` days. Times are Eastern; values are as published ("1,716K", "3.6%").
        Rows from that session through today are every row seen for those days, kept across fetches and
        restarts (B-034). Each day is queried on its own and fails on its own (B-156): a failed day falls
        back to its last good answer in this process, the other days and the kept rows still come back,
        and `note` says how many days Nasdaq didn't answer. Rows for days after today are kept too, a day's
        rows replaced by the next answer that has any (B-135): a trading day Nasdaq answers with no rows keeps
        the rows seen for it before, and `note` names it, saying whether earlier rows stand in."""
        clean = lambda v: (html.unescape(v or "").strip() or None)  # noqa: E731

        def day(d: date) -> list[dict] | str:
            """The day's US rows, or why the query failed ("403", "ReadTimeout")."""
            try:
                r = self._client.get(NASDAQ_URL, params={"date": d.isoformat()})
                r.raise_for_status()
                rows = ((r.json().get("data") or {}).get("rows")) or []
            except httpx.HTTPStatusError as e:
                return str(e.response.status_code)
            except Exception as e:  # noqa: BLE001
                return type(e).__name__
            return [{k: clean(x.get(k)) for k in ("gmt", "eventName", "actual", "consensus", "previous")}
                    for x in rows if x.get("country") == "United States" and x.get("eventName")]

        # New York's date, not the server's (UTC): after 8 pm ET the UTC date is already tomorrow and
        # today's releases, with their actuals, would drop off (B-034). In the key so the window rolls
        # at New York midnight rather than whenever the 6 h cache expires.
        today = datetime.now(NY).date()
        # From the last session, not yesterday: on a weekend, a Monday or after a holiday, yesterday has no
        # releases and the last session's actuals are the ones to read (B-126).
        start = session_before(today)
        complete = [False]
        gap = [False]
        trading_today = bool(sessions_between(today, today))
        near = {today, *sessions_between(today + timedelta(days=1), today + timedelta(days=10))[:ECON_NEAR_SESSIONS]}
        end = today + timedelta(days=days)

        def fetch():
            # From the query after the last session (that session's rows) to one past the last day, to
            # compare with.
            queries = [start + timedelta(days=i) for i in range(1, (today - start).days + days + 3)]
            with ThreadPoolExecutor(max_workers=7) as pool:
                got = list(pool.map(day, queries))
            failed = [why for why in got if isinstance(why, str)]
            for q, rows in zip(queries, got):
                if not isinstance(rows, str):
                    self._econ_answers[q] = rows
            per_day = [self._econ_answers.get(q, []) if isinstance(rows, str) else rows for q, rows in zip(queries, got)]
            for q in [q for q in list(self._econ_answers) if q < queries[0]]:
                self._econ_answers.pop(q, None)
            out = []
            answers = self._nasdaq_days(queries, per_day)
            offset = self.nasdaq_offset(answers)
            for d, rows in answers:
                if not start <= d <= end:
                    continue
                for x in rows:
                    when, time_et = self.nasdaq_slot(d, x["gmt"], offset)
                    out.append({"date": when.isoformat(), "time_et": time_et, "event": x["eventName"],
                                "actual": x["actual"], "consensus": x["consensus"], "previous": x["previous"]})
            fetched_today = any(e["date"] == today.isoformat() for e in out)
            complete[0] = not failed and (fetched_today or not trading_today)
            if not fetched_today and trading_today:
                log.warning("economic calendar: no rows for %s; per-query answers %s", today, [
                    (q.isoformat(), rows if isinstance(rows, str) else len(rows), rows[0]["eventName"] if rows and not isinstance(rows, str) else None)
                    for q, rows in zip(queries, got)])
            notes = []
            if failed:
                why = ", ".join(sorted(set(failed)))
                notes.append(f"{len(failed)} of {len(queries)} days unavailable ({why})")
                if len(failed) == len(queries):
                    notes[-1] += "; showing saved releases"
            rows = self._keep_releases(out, start, today, end)
            # A trading day with no US rows in this answer: Nasdaq lists something (bill auctions, Redbook,
            # claims) on every one, so an empty day is a gap in the feed, not a quiet day.
            fetched, shown = {e["date"] for e in out}, {e["date"] for e in rows}
            missing = [d for d in sessions_between(start, end) if d.isoformat() not in fetched]
            gap[0] = bool(missing)
            if any(d in near and d.isoformat() not in shown for d in missing):
                complete[0] = False
            if len(failed) == len(queries):
                missing = []  # every day is missing: the note above says so
            if missing:
                label = lambda ds: ", ".join(d.strftime("%a %m-%d") for d in ds)  # noqa: E731
                kept = [d for d in missing if d.isoformat() in shown]
                none = [d for d in missing if d.isoformat() not in shown]
                if none:
                    notes.append(f"no rows for {label(none)}")
                if kept:
                    notes.append(f"{label(kept)} missing from the latest answer, showing rows saved earlier")
            note = "Nasdaq calendar: " + "; ".join(notes) if notes else None
            if note:
                log.warning("economic calendar: %s", note)
            return rows, note

        # A fetch with a failed day, no rows for a trading day today, or nothing to show for one of the next
        # two sessions is retried soon; one missing another trading day within the hour.
        ttl = lambda _: ECON_RETRY_S if not complete[0] else ECON_GAP_S if gap[0] else ECON_TTL_S  # noqa: E731
        return self._memo(f"econ:{days}:{today.isoformat()}", ttl, fetch)

    def _load_releases(self) -> dict[str, dict]:
        """The kept store, read from disk on first use. Call with the lock held."""
        if self._releases is None:
            self._releases = {}
            if self._releases_path and self._releases_path.exists():
                try:
                    saved = json.loads(self._releases_path.read_text())
                    if isinstance(saved, dict) and saved.get("version") == ECON_STORE_VERSION:
                        self._releases = saved["rows"]
                    else:
                        log.info("econ_releases.json from an older dating of Nasdaq's rows: starting over")
                except (OSError, ValueError, KeyError) as e:
                    log.warning("econ_releases.json unreadable, starting over: %s", e)
        return self._releases

    def kept_releases(self, since: date) -> list[dict]:
        """Rows of the kept store dated `since` or later (the last ECON_KEEP_DAYS days and the days ahead
        seen so far), by date and time, without fetching: what the brief falls back on (B-038)."""
        with self._lock:
            rows = [dict(e) for e in self._load_releases().values() if e["date"] >= since.isoformat()]
        return sorted(rows, key=lambda e: (e["date"], e["time_et"] if re.fullmatch(r"\d{2}:\d{2}", e["time_et"] or "") else ""))

    def _keep_releases(self, rows: list[dict], start: date, today: date, end: date) -> list[dict]:
        """Merge the rows from `start` (the last session) through `end` into the kept store and return the
        window from the store. Through today, every row seen for a day: a later actual fills a blank, a row
        missing from this fetch stays. After today, a day in this fetch replaces the day's kept rows (times
        and consensus move before a release), and a day missing from it keeps them (B-135)."""
        recent = {(start + timedelta(days=i)).isoformat() for i in range((today - start).days + 1)}
        window = {(start + timedelta(days=i)).isoformat() for i in range((end - start).days + 1)}
        ahead = {e["date"] for e in rows if e["date"] in window - recent}
        # Nasdaq gives month-on-month and year-on-year rows the same name and time ("Core PCE Price
        # Index" twice at 08:30): the key counts repeats, in the order Nasdaq lists them.
        seen: dict[tuple, int] = {}

        def key(e: dict) -> str:
            k = (e["date"], e["time_et"], e["event"])
            seen[k] = seen.get(k, 0) + 1
            return "|".join(map(str, k + (seen[k],)))
        with self._lock:
            store = self._load_releases()
            for k in [k for k, e in store.items() if e["date"] in ahead]:
                del store[k]
            for e in rows:
                if e["date"] in ahead:
                    store[key(e)] = dict(e)
                elif e["date"] in recent:
                    k = key(e)
                    old = store.get(k, {})
                    store[k] = old | {f: v for f, v in e.items() if v is not None or f not in old}
            cutoff = (today - timedelta(days=ECON_KEEP_DAYS)).isoformat()
            for k in [k for k, e in store.items() if e["date"] < cutoff]:
                del store[k]
            kept = [dict(e) for e in store.values() if e["date"] in window]
            if self._releases_path:
                try:
                    self._releases_path.parent.mkdir(parents=True, exist_ok=True)
                    tmp = self._releases_path.with_suffix(".tmp")
                    tmp.write_text(json.dumps({"version": ECON_STORE_VERSION, "rows": store}))
                    tmp.replace(self._releases_path)
                except OSError as e:
                    log.warning("econ_releases.json not saved: %s", e)
        # By date, then clock time ("All Day" and "Tentative" first), as Nasdaq lists them.
        slot = lambda e: (e["date"], e["time_et"] if re.fullmatch(r"\d{2}:\d{2}", e["time_et"] or "") else "")  # noqa: E731
        return sorted(kept, key=slot)
