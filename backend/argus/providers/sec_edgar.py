"""SEC EDGAR adapter: XBRL "companyfacts" (official reported financials) and N-PORT
(a fund's complete holdings), both free.

EDGAR requires a descriptive User-Agent with contact info and allows 10 req/s.
10-Q cash-flow facts are year-to-date, and Q4 is rarely filed as a 3-month
value, so single quarters are derived by differencing cumulative periods.

N-PORT is filed monthly but only each quarter's last month is public, about 60 days
later, so holdings are 2-5 months old.
"""

from __future__ import annotations

import json
import logging
import re
import threading
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from datetime import time as dtime
from fractions import Fraction
from itertools import pairwise
from pathlib import Path
from typing import Any

import httpx

from argus.market_calendar import NY, session_before
from argus.providers.base import ProviderError

log = logging.getLogger("argus.sec")

TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
FRAMES_MAX_AGE_S = 7 * 24 * 3600
FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
CONCEPT_URL = "https://data.sec.gov/api/xbrl/companyconcept/CIK{cik:010d}/us-gaap/{tag}.json"
TICKERS_MAX_AGE_S = 7 * 24 * 3600
FACTS_MAX_AGE_S = 24 * 3600
FUND_TICKERS_URL = "https://www.sec.gov/files/company_tickers_mf.json"
FILINGS_URL = "https://www.sec.gov/cgi-bin/browse-edgar"
NPORT_LATEST_MAX_AGE_S = 24 * 3600
NPORT_KEEP = 500  # holdings kept per fund (by weight); the rest only count toward totals
# A 10-Q is due 40-45 days after the quarter and a 10-K 60-90 days after the year, so a latest period
# older than this means SEC's XBRL data lacks a newer report. That happens: companyfacts can lag a
# filing by months (KO's and NEE's Q2 2026 10-Qs were filed in July and still missing in October).
STALE_QUARTER_DAYS = 135
STALE_YEAR_DAYS = 365 + 100
# The reported statements count as stale sooner: by ~120 days the next quarter's earnings release is
# usually out (NVDA reports ~3 weeks after its quarter, its 10-Q ~2 weeks later), so they no longer
# show the latest quarter even while the 10-Q is still within its deadline.
STATEMENTS_STALE_DAYS = 120
SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
SUBMISSIONS_MAX_AGE_S = 6 * 3600  # a filing or NT notice can land any day
SIC_MAX_AGE_S = 90 * 24 * 3600  # a company's industry code hardly ever changes
# Days after the period end a report is due, by filer status (SEC Forms 10-Q and 10-K, General Instructions).
DEADLINE_DAYS = {"large accelerated": {"10-Q": 40, "10-K": 60}, "accelerated": {"10-Q": 40, "10-K": 75},
                 "non-accelerated": {"10-Q": 45, "10-K": 90}}
NT_EXTENSION_DAYS = {"10-Q": 5, "10-K": 15}  # Rule 12b-25: a timely NT form extends the deadline
FILING_INDEX_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/{accession}-index.htm"
RECENT_FILINGS_LIMIT = 20
INSIDER_WINDOW_DAYS = 90  # Form 4s are counted over this window rather than listed: they'd crowd out the rest
# Forms worth listing on a stock (amendments, "/A", count as their form); Form 4s are only counted.
FILING_FORMS = {
    "8-K": "Current report", "10-Q": "Quarterly report", "10-K": "Annual report",
    "NT 10-Q": "Late 10-Q notice", "NT 10-K": "Late 10-K notice", "20-F": "Annual report (foreign)",
    "40-F": "Annual report (Canadian)", "6-K": "Foreign issuer report", "S-1": "Registration (IPO/offering)",
    "S-3": "Shelf registration", "S-3ASR": "Shelf registration", "SC 13D": "Activist stake (5%+)",
    "SC 13G": "Passive stake (5%+)", "SCHEDULE 13D": "Activist stake (5%+)", "SCHEDULE 13G": "Passive stake (5%+)",
    "DEF 14A": "Proxy statement", "3": "New insider (initial ownership)",
}
# 8-K items (SEC Form 8-K, General Instructions B), in plain words.
EIGHT_K_ITEMS = {
    "1.01": "Material agreement", "1.02": "Agreement terminated", "1.03": "Bankruptcy or receivership",
    "1.04": "Mine safety", "1.05": "Cybersecurity incident", "2.01": "Acquisition or disposal completed",
    "2.02": "Results of operations", "2.03": "New debt or obligation", "2.04": "Debt acceleration",
    "2.05": "Exit or restructuring costs", "2.06": "Impairment", "3.01": "Delisting or listing-rule notice",
    "3.02": "Unregistered share sale", "3.03": "Change to shareholders' rights",
    "4.01": "Auditor change", "4.02": "Past financials no longer reliable", "5.01": "Change in control",
    "5.02": "Officer/director change", "5.03": "Bylaws or fiscal year change",
    "5.04": "Benefit plan trading blackout", "5.05": "Code of ethics change", "5.06": "Shell company status change",
    "5.07": "Shareholder vote results", "5.08": "Director nominations", "6.01": "ABS information",
    "6.02": "ABS servicer or trustee change", "6.03": "ABS credit enhancement change",
    "6.04": "ABS distribution failure", "6.05": "ABS securities act updating", "7.01": "Regulation FD disclosure",
    "8.01": "Other events", "9.01": "Financial statements and exhibits",
}
# SEC allows 10 requests a second; the screener's share-basis checks make hundreds in a row.
MIN_REQUEST_INTERVAL_S = 0.15
# SEC still answers 429 at times (B-257: hundreds in a row on a cold screener build), and may keep doing
# so for a while: back off and retry, honouring Retry-After, with every request in the process waiting.
# Once the retries run out SEC is blocking us; for THROTTLED_S after that each request is tried once, so a
# build of hundreds of requests fails in minutes rather than hours.
RETRY_STATUSES = {429, 503}
RETRY_BACKOFF_S = (2.0, 5.0, 15.0, 30.0)
RETRY_AFTER_MAX_S = 60.0
THROTTLED_S = 300.0
# One pace for every SecEdgarProvider in the process, so the limit holds however many there are.
_PACE = threading.Lock()
_NEXT_REQUEST = [0.0]  # time.monotonic() before which no request may start
_THROTTLED_UNTIL = [0.0]


def retry_after_s(value: str | None) -> float | None:
    """Seconds from a Retry-After header (delta-seconds; an HTTP date counts as unknown)."""
    try:
        return min(max(float(value), 0.0), RETRY_AFTER_MAX_S) if value else None
    except ValueError:
        return None


@dataclass(frozen=True)
class Concept:
    field: str
    tags: tuple[str, ...]  # tried in order across us-gaap then ifrs-full
    additive: bool = True  # EPS is not: YTD differencing doesn't apply (see _derive_q4_eps)
    fallback: tuple[str, ...] = ()  # only fill periods the chosen tag leaves empty
    less: tuple[str, ...] = ()  # subtracted from a fallback fact where the same period is tagged
    # Positive in any going business, so a year smaller than one of its quarters, or a derived fiscal
    # Q4 below zero beside a positive year and 9 months, means a mis-tagged fact (see series_for).
    positive: bool = False
    # A `positive` line a business can still lose money on in one quarter: a seasonal company's off
    # quarter (LYV's fiscal Q4 is an operating loss every year), so its 10-K year rightly sits below its
    # 9 months. A year from an annual report stands; only a year a 10-Q tags (B-178's FIX) is suspect.
    trust_annual: bool = False


# Revenue tags, shared with the screener. Revenue including assessed tax (sales taxes, VAT) is gross of
# tax, so it only counts when a company tags nothing else for the period, as Rambus and BioCryst do.
REVENUE_TAGS = ("RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet")
REVENUE_FALLBACK_TAGS = ("RevenueFromContractWithCustomerIncludingAssessedTax",)
# A filer tagging both usually means the total by the second and one line of it by the first (B-265: LNG,
# PAYX; AMT's contract revenue is a tenth of its total). See revenue_is_partial and total_first.
CONTRACT_REVENUE, TOTAL_REVENUE = REVENUE_TAGS[:2]
# Pairs that add up to total revenue: (costs, profit). OperatingExpenses is all costs at utilities (ED);
# where it leaves out the cost of sales, the sum matches neither tag.
REVENUE_IDENTITIES = (("CostsAndExpenses", "OperatingIncomeLoss"), ("OperatingExpenses", "OperatingIncomeLoss"),
                      ("CostOfRevenue", "GrossProfit"), ("CostOfGoodsAndServicesSold", "GrossProfit"))
# The us-gaap capex tags, shared with the screener (B-262: PNW and other utilities tag only the second).
CAPEX_TAGS = ("PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets")

CONCEPTS: tuple[Concept, ...] = (
    Concept("revenue", (*REVENUE_TAGS, "Revenue"), fallback=REVENUE_FALLBACK_TAGS,  # "Revenue": ifrs-full
            positive=True),
    Concept("gross_profit", ("GrossProfit",), positive=True),
    Concept("operating_income", ("OperatingIncomeLoss", "ProfitLossFromOperatingActivities"), positive=True,
            trust_annual=True),
    # The parent's share, as diluted EPS and the screener use (B-205). ProfitLoss is consolidated, the
    # noncontrolling interests' share included, so it only fills periods NetIncomeLoss leaves empty, less
    # that share where it's tagged; a company without NCI tags ProfitLoss alone, and it stands.
    Concept("net_income", ("NetIncomeLoss", "ProfitLossAttributableToOwnersOfParent"), fallback=("ProfitLoss",),
            less=("NetIncomeLossAttributableToNoncontrollingInterest", "ProfitLossAttributableToNoncontrollingInterests")),
    Concept("eps_diluted", ("EarningsPerShareDiluted", "DilutedEarningsLossPerShare"), additive=False),
    Concept("operating_cash_flow", ("NetCashProvidedByUsedInOperatingActivities",
                                    "CashFlowsFromUsedInOperatingActivities")),
    # NVDA tags capex as PaymentsToAcquireProductiveAssets since late 2020 ("purchases related to property
    # and equipment and intangible assets"); the tag with the newest data wins (_pick_series).
    Concept("capex", (CAPEX_TAGS[0], "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities",
                      *CAPEX_TAGS[1:])),
)

# Balance-sheet lines at each period end, for ROE and ROA beside the TTM income (as the screener's
# roe_ttm_pct: the parent's equity, matching the parent's net income, and total assets at the newest end).
INSTANTS = {"equity": ("StockholdersEquity", "EquityAttributableToOwnersOfParent"), "total_assets": ("Assets",)}
# Many companies leave StockholdersEquity out (B-295: AVGO, V, PG, CAT). Partnerships tag the partners' equity
# instead (EPD, MPLX); the others only the total with the minority's share, which comes off it, under the first
# of these tags they use (WEC the second, UE the third). See equity_less_minority. Shared with the screener.
PARTNERS_EQUITY = "PartnersCapital"
TOTAL_EQUITY = "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"
MINORITY_TAGS = ("MinorityInterest", "OtherMinorityInterests", "MinorityInterestInOperatingPartnerships")
MINORITY_INCOME = "NetIncomeLossAttributableToNoncontrollingInterest"

# Weighted diluted share count, for a fiscal Q4 the filer tags as a 3-month period.
DILUTED_SHARES_TAGS = ("WeightedAverageNumberOfDilutedSharesOutstanding", "AdjustedWeightedAverageShares")
BASIC_SHARES_TAGS = ("WeightedAverageNumberOfSharesOutstandingBasic",)
# The same period's weighted share count restated by more than this between two filings is a stock split
# (a 5-for-4 is 1.25); restatements for other reasons move it by a few percent at most.
SPLIT_MIN_RATIO = 1.2
SHARE_BASIS_VERSION = 1  # bump when share_basis changes, so cached bases are worked out again

ANNUAL_FORMS = {"10-K", "10-K/A", "20-F", "20-F/A", "40-F", "40-F/A"}
# Financial reports. The same fact also turns up in proxy statements (DEF 14A), 8-Ks and registration
# statements filed later; those must not displace the report's copy.
REPORT_FORMS = ANNUAL_FORMS | {"10-Q", "10-Q/A", "6-K", "6-K/A", "10-KT", "10-QT"}


class SecEdgarProvider:
    name = "sec"

    def __init__(self, user_agent: str | None, cache_dir: Path | None = None, client: httpx.Client | None = None):
        self._ua = user_agent
        self._cache_dir = cache_dir
        self._client = client or httpx.Client(timeout=20.0)
        self._sleep = time.sleep
        self._issuers: tuple[float, dict[str, str]] | None = None

    def _wait_turn(self) -> None:
        with _PACE:
            wait = _NEXT_REQUEST[0] - time.monotonic()
            if wait > 0:
                self._sleep(wait)
            _NEXT_REQUEST[0] = time.monotonic() + MIN_REQUEST_INTERVAL_S

    def _back_off(self, seconds: float) -> None:
        with _PACE:  # every caller waits it out, not just this one
            _NEXT_REQUEST[0] = max(_NEXT_REQUEST[0], time.monotonic() + seconds)

    def _get(self, url: str, **kw) -> httpx.Response:
        """GET with SEC's pace, retrying a 429/503 after Retry-After or the next RETRY_BACKOFF_S step."""
        retries = 0 if time.monotonic() < _THROTTLED_UNTIL[0] else len(RETRY_BACKOFF_S)
        for attempt in range(retries + 1):
            self._wait_turn()
            try:
                r = self._client.get(url, headers={"User-Agent": self._ua, "Accept-Encoding": "gzip"}, **kw)
            except httpx.HTTPError as e:
                raise ProviderError(f"sec {url}: {e}") from e
            if r.status_code not in RETRY_STATUSES:
                _THROTTLED_UNTIL[0] = 0.0
                return r
            if attempt == retries:
                _THROTTLED_UNTIL[0] = time.monotonic() + THROTTLED_S
                return r
            wait = retry_after_s(r.headers.get("Retry-After")) or RETRY_BACKOFF_S[attempt]
            log.info("sec %s: HTTP %s, retrying in %.0f s", url, r.status_code, wait)
            self._back_off(wait)
        return r

    def _fetch_json(self, url: str, cache_name: str | None, max_age: int) -> dict:
        cache = self._cache_dir / "sec" / cache_name if self._cache_dir and cache_name else None
        if cache and cache.exists() and time.time() - cache.stat().st_mtime < max_age:
            return json.loads(cache.read_text())
        if not self._ua:
            raise ProviderError("SEC EDGAR needs SEC_USER_AGENT in .env, e.g. 'argus you@example.com'.")
        r = self._get(url)
        if r.status_code == 404:
            raise ProviderError("sec: no XBRL financials for this company (ETFs and funds have none).")
        if r.status_code != 200:
            raise ProviderError(f"sec {url}: HTTP {r.status_code}")
        data = r.json()
        if cache:
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps(data))
        return data

    def _fetch_text(self, url: str, params: dict | None = None) -> str:
        if not self._ua:
            raise ProviderError("SEC EDGAR needs SEC_USER_AGENT in .env, e.g. 'argus you@example.com'.")
        r = self._get(url, params=params, timeout=60.0)
        if r.status_code != 200:
            raise ProviderError(f"sec {url}: HTTP {r.status_code}")
        return r.text

    def fund_series(self, symbol: str) -> str | None:
        """The fund series (e.g. S000006416) an ETF or mutual fund ticker belongs to."""
        doc = self._fetch_json(FUND_TICKERS_URL, "company_tickers_mf.json", TICKERS_MAX_AGE_S)
        want = symbol.upper().replace(".", "-")
        i, s = doc["fields"].index("symbol"), doc["fields"].index("seriesId")
        return next((row[s] for row in doc["data"] if str(row[i]).upper() == want), None)

    def fund_holdings(self, symbol: str) -> dict | None:
        """Complete holdings from the latest public N-PORT filing, or None if the fund files none.
        Parsed filings are cached for good (they never change); the latest-filing lookup for a day."""
        series = self.fund_series(symbol)
        # Some ETFs aren't in SEC's fund ticker map: SPY is a unit investment trust, a registrant of its
        # own with no series, yet it files N-PORT. Its company CIK finds those.
        cik = None if series is not None else self.cik_for(symbol)
        key = series or (f"CIK{cik:010d}" if cik is not None else None)
        if key is None:
            return None
        latest = self._cache_dir / "sec" / f"nport-latest-{key}.json" if self._cache_dir else None
        if latest and latest.exists() and time.time() - latest.stat().st_mtime < NPORT_LATEST_MAX_AGE_S:
            filing = json.loads(latest.read_text())
        else:
            filing = self._latest_nport_series(series) if series else self._latest_nport_cik(cik)
            if latest:
                latest.parent.mkdir(parents=True, exist_ok=True)
                latest.write_text(json.dumps(filing))
        if filing is None:
            return None
        folder = filing["index"].rsplit("/", 1)[0]
        parsed = self._cache_dir / "sec" / f"nport-{folder.rsplit('/', 1)[1]}.json" if self._cache_dir else None
        if parsed and parsed.exists():
            data = json.loads(parsed.read_text())
        else:
            data = parse_nport(self._fetch_text(f"{folder}/primary_doc.xml"))
            if parsed:
                parsed.write_text(json.dumps(data))
        return {"series_id": series, "filed": filing["filed"], **data}

    def _latest_nport_series(self, series: str) -> dict | None:
        """{"index", "filed"} of a fund series' newest N-PORT. EDGAR's company browser filters a trust's
        filings by series; it answers 400 to a `count` outside 10, 20, ... 100, 500."""
        atom = self._fetch_text(FILINGS_URL, nport_browse_params(series))
        return latest_nport_from_atom(atom)

    def _latest_nport_cik(self, cik: int) -> dict | None:
        subs = self._fetch_json(SUBMISSIONS_URL.format(cik=cik), f"submissions/CIK{cik:010d}.json",
                                SUBMISSIONS_MAX_AGE_S)
        return latest_nport_from_submissions(subs, cik)

    def cik_for(self, symbol: str) -> int | None:
        rows = self._fetch_json(TICKERS_URL, "company_tickers.json", TICKERS_MAX_AGE_S)
        want = symbol.upper().replace(".", "-")
        for row in rows.values():
            if row.get("ticker", "").upper() == want:
                return int(row["cik_str"])
        return None

    def company_tickers(self) -> list[dict]:
        """SEC's ticker map: [{"cik", "ticker", "name"}], in SEC's own order (roughly largest first).
        A company with several share classes appears once per ticker."""
        rows = self._fetch_json(TICKERS_URL, "company_tickers.json", TICKERS_MAX_AGE_S)
        return [{"cik": int(r["cik_str"]), "ticker": r["ticker"], "name": r.get("title")} for r in rows.values()]

    def issuer_tickers(self) -> dict[str, str]:
        """issuer_key(company name) -> ticker, from SEC's ticker map (cached for a week; the index is
        rebuilt hourly). A name two companies share is left out; a company with several tickers keeps
        the first, as SEC lists common shares ahead of preferreds."""
        if self._issuers is not None and time.monotonic() - self._issuers[0] < 3600:
            return self._issuers[1]
        index = issuer_index(self.company_tickers())
        self._issuers = (time.monotonic(), index)
        return index

    def frame(self, concept: str, unit: str, period: str, taxonomy: str = "us-gaap") -> dict[int, dict]:
        """One XBRL fact per company for a period ("CY2025" = a calendar year, "CY2026Q1I" = an
        instant at that quarter's end): {cik: {"val", "end", "start"?, "accn"}} (accn: the filing it came from). Cached for a week; a period
        nobody reported yet comes back empty."""
        url = f"https://data.sec.gov/api/xbrl/frames/{taxonomy}/{concept}/{unit}/{period}.json"
        try:
            data = self._fetch_json(url, f"frames/{taxonomy}-{concept}-{unit}-{period}.json", FRAMES_MAX_AGE_S)
        except ProviderError as e:
            if "no XBRL" in str(e):  # 404: nobody has reported this concept for this period (yet)
                return {}
            raise
        return {int(r["cik"]): {"val": r["val"], "end": r.get("end"), "start": r.get("start"), "accn": r.get("accn")}
                for r in data.get("data", [])}

    def share_basis_for(self, cik: int, filings: set[str]) -> dict:
        """share_basis for one company from its diluted EPS and weighted diluted share counts alone (two
        small companyconcept requests instead of the whole companyfacts), as {"eps": {accn: factor},
        "unknown": [accn]}. Cached for a week, unless a filing in `filings` is newer than the cache."""
        cache = self._cache_dir / "sec" / "basis" / f"CIK{cik:010d}.json" if self._cache_dir else None
        if cache and cache.exists() and time.time() - cache.stat().st_mtime < FRAMES_MAX_AGE_S:
            got = json.loads(cache.read_text())
            if got.get("v") == SHARE_BASIS_VERSION and filings <= got["eps"].keys() | set(got["unknown"]):
                return got
        tags = {}
        for tag in ("EarningsPerShareDiluted", DILUTED_SHARES_TAGS[0]):
            try:
                tags[tag] = self._fetch_json(CONCEPT_URL.format(cik=cik, tag=tag), None, 0)
            except ProviderError as e:
                if "no XBRL" not in str(e):  # 404: the company never tagged it
                    raise
        basis = share_basis({"facts": {"us-gaap": tags}})
        got = {"v": SHARE_BASIS_VERSION, "eps": basis["eps"], "unknown": sorted(basis["unknown"])}
        if cache:
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps(got))
        return got

    def filed_ttm_for(self, cik: int) -> dict | None:
        """filed_ttm from the company's facts (one request, cached for a day and shared with its statements)."""
        return filed_ttm(self._fetch_json(FACTS_URL.format(cik=cik), f"CIK{cik:010d}.json", FACTS_MAX_AGE_S))

    def annual_income_for(self, cik: int, end: str) -> float | None:
        """NetIncomeLoss of the fiscal year to `end` as the annual report gives it, as on the statements; a frame
        may serve a later proxy's. From the company's facts, as filed_ttm_for."""
        facts = self._fetch_json(FACTS_URL.format(cik=cik), f"CIK{cik:010d}.json", FACTS_MAX_AGE_S)
        rows = facts.get("facts", {}).get("us-gaap", {}).get("NetIncomeLoss", {}).get("units", {}).get("USD", [])
        return series_for(rows, "annual", additive=True).get(date.fromisoformat(end))

    def filings(self, symbol: str, today: date | None = None) -> dict | None:
        """From one read of EDGAR's submissions index (cached for a few hours): `status`, when the next
        10-Q/10-K is due and whether it's overdue (see filing_status), and `recent`, the filings that
        matter (see recent_filings). None without a CIK (ETFs)."""
        cik = self.cik_for(symbol)
        if cik is None:
            return None
        subs = self._fetch_json(SUBMISSIONS_URL.format(cik=cik), f"submissions/CIK{cik:010d}.json",
                                SUBMISSIONS_MAX_AGE_S)
        return {"status": filing_status(subs, today), "recent": recent_filings(subs, cik, today)}

    def results_filings(self, symbol: str, max_age_s: int = SUBMISSIONS_MAX_AGE_S) -> list[dict]:
        """When the company's results came out, from its 8-Ks with item 2.02 (see results_from_submissions),
        out of the submissions index `filings` reads. Empty without a CIK (ETFs)."""
        cik = self.cik_for(symbol)
        if cik is None:
            return []
        return results_from_submissions(self._fetch_json(
            SUBMISSIONS_URL.format(cik=cik), f"submissions/CIK{cik:010d}.json", max_age_s))

    def is_reit(self, symbol: str) -> bool:
        """Whether EDGAR files the company under SIC 6798, real estate investment trusts."""
        cik = self.cik_for(symbol)
        if cik is None:
            return False
        subs = self._fetch_json(SUBMISSIONS_URL.format(cik=cik), f"submissions/CIK{cik:010d}.json", SIC_MAX_AGE_S)
        return str(subs.get("sic")) == "6798"

    def get_financials(self, symbol: str, period: str = "quarterly", limit: int = 8) -> dict:
        cik = self.cik_for(symbol)
        if cik is None:
            raise ProviderError(f"sec: {symbol} not found in EDGAR (ETFs and funds have no financials).")
        facts = self._fetch_json(FACTS_URL.format(cik=cik), f"CIK{cik:010d}.json", FACTS_MAX_AGE_S)
        return build_financials(facts, period=period, limit=limit)


def _pick_series(facts: dict, concept: Concept) -> tuple[list[dict], str | None]:
    """Choose the candidate tag with the most recent data.

    Filers switch tags over time (e.g. Revenues -> RevenueFromContractWith...), so
    the first tag that exists may be a stale series.
    """
    best: tuple[str, list[dict], str] | None = None
    for taxonomy in ("us-gaap", "ifrs-full"):
        tax = facts.get("facts", {}).get(taxonomy, {})
        for tag in concept.tags:
            for unit, rows in tax.get(tag, {}).get("units", {}).items():
                if not rows:
                    continue
                latest = max(r.get("end", "") for r in rows)
                if best is None or latest > best[0]:
                    best = (latest, rows, unit)
    return (best[1], best[2]) if best else ([], None)


def revenue_is_partial(pairs: list[tuple[float, float, bool, list[tuple[str, float]]]]) -> bool:
    """Whether a filer's `Revenues` is not its total but one line of it (B-265), shared with the screener.
    `pairs`: for each period tagged both ways, `Revenues`, contract revenue, whether one filing reports
    both, and the sums of costs and profit (REVENUE_IDENTITIES) as (profit tag, sum). Size alone can't tell: hedging losses take
    a true total below contract revenue (LNG, OXY, and WMB in every period). So the filer's own costs plus
    profit decide where they match one tag and not the other (NTAP's and LE's `Revenues` is a segment's;
    HAS's is above its net revenue); gross profit doesn't vouch for contract revenue below `Revenues`, as
    it is often worked out on product sales alone (DDS leaves out service charges). Without that, hedges swing both ways, so a `Revenues` below contract
    revenue in three quarters of the periods is a part (ARES), judged within filings: across them a
    restatement for a sold business looks the same (KN)."""
    differ = [(t, c, same, sums) for t, c, same, sums in pairs if abs(t - c) > 5e-4 * abs(c)]
    votes = 0
    for t, c, _, sums in differ:
        tol = min(abs(t - c) / 5, 1e-3 * max(abs(t), abs(c)))
        votes += (any(abs(s - c) <= tol and (profit != "GrossProfit" or c > t) for profit, s in sums)
                  - any(abs(s - t) <= tol for _, s in sums))
    if votes:
        return votes > 0
    below = [t < c for t, c, same, _ in differ if same]
    return bool(below) and sum(below) >= 0.75 * len(below)


def total_first(total: set, contract: set) -> bool:
    """Which of the two tags a run of periods takes its revenue from, given the needed periods each covers:
    `Revenues`, unless only contract revenue covers them all (SRE leaves `Revenues` out of some quarters),
    so growth and TTM don't mix the two. The other tag then only fills periods the first leaves empty."""
    return contract <= total or not total <= contract


def _both_revenues(facts: dict, picked: list[dict], period: str) -> tuple[dict[date, float], set[date]] | None:
    """Revenue per period end for a filer that tags both `Revenues` and contract revenue, each tag's
    quarters derived from its own facts only, and the ends withheld (series_for). None where `picked`
    (_pick_series' choice, the tag with the newest data) stands: a filer with one of the two tags, one whose
    newest revenue is under a third, or a partial `Revenues` that outlived contract revenue."""
    total_rows, unit = _pick_series(facts, Concept("revenue", (TOTAL_REVENUE,)))
    contract_rows, contract_unit = _pick_series(facts, Concept("revenue", (CONTRACT_REVENUE,)))
    if not total_rows or not contract_rows or unit != contract_unit or not (picked is total_rows or picked is contract_rows):
        return None
    # A proxy's pay table tags any measure as `Revenues` (QNST's).
    total_rows = [r for r in total_rows if "start" in r and (r.get("form", "") in REPORT_FORMS or not r.get("form"))]
    since = max(date.fromisoformat(r["end"]) for r in picked) - timedelta(days=3 * 366)

    def recent(rows: list[dict]) -> dict[tuple[date, date], float]:
        return {k: v for k, (v, _) in _duration_rows(rows).items() if k[1] > since}

    sums: dict[tuple[date, date], list[tuple[str, float]]] = {}
    for pair in REVENUE_IDENTITIES:
        costs, profit = (recent(_pick_series(facts, Concept(tag, (tag,)))[0]) for tag in pair)
        for k in costs.keys() & profit.keys():
            sums.setdefault(k, []).append((pair[1], costs[k] + profit[k]))

    def reported(rows: list[dict]) -> dict[tuple[str | None, str, float], set[str]]:
        out: dict[tuple[str | None, str, float], set[str]] = {}
        for r in rows:
            out.setdefault((r.get("start"), r["end"], float(r["val"])), set()).add(_filing(r))
        return out

    a, b, a_filings, b_filings = recent(total_rows), recent(contract_rows), reported(total_rows), reported(contract_rows)
    pairs = []
    for k in a.keys() & b.keys():
        s, e = k[0].isoformat(), k[1].isoformat()
        pairs.append((a[k], b[k], bool(a_filings[s, e, a[k]] & b_filings[s, e, b[k]]), sums.get(k, [])))
    contract_withheld: set[date] = set()
    contract = series_for(contract_rows, period, True, True, contract_withheld)
    if revenue_is_partial(pairs):
        return (contract, contract_withheld) if picked is contract_rows else None
    total_withheld: set[date] = set()
    total = series_for(total_rows, period, True, True, total_withheld)
    # The periods growth and TTM read: two years, or eight quarters.
    needed = set(sorted(total.keys() | contract.keys(), reverse=True)[:8 if period == "quarterly" else 2])
    if total_first(total.keys() & needed, contract.keys() & needed):
        first, other, gone = total, contract, total_withheld
    else:
        first, other, gone = contract, total, contract_withheld
    return {end: v for end, v in other.items() if end not in gone} | first, gone


def _duration_rows(rows: list[dict]) -> dict[tuple[date, date], tuple[float, str]]:
    """Dedupe by (start, end): financial reports over other filings, a full year from an annual report
    over a 10-Q's copy, then the latest (restatements win). A 10-Q has no full-year column, so a year it
    tags is a mistake: FIX's Q1 2026 10-Q tagged Q1 2025's revenue as the whole of 2025."""
    best: dict[tuple[date, date], tuple[float, str, tuple[bool, bool, str]]] = {}
    for r in rows:
        if "start" not in r:
            continue
        key = (date.fromisoformat(r["start"]), date.fromisoformat(r["end"]))
        form = r.get("form", "")
        rank = (form in REPORT_FORMS, _is_year((key[1] - key[0]).days) and form in ANNUAL_FORMS, r.get("filed", ""))
        if key not in best or rank > best[key][2]:
            best[key] = (float(r["val"]), form, rank)
    return {k: (v[0], v[1]) for k, v in best.items()}


def _is_quarter(days: int) -> bool:
    return 80 <= days <= 100


def _is_year(days: int) -> bool:
    return 350 <= days <= 380


def series_for(rows: list[dict], period: str, additive: bool, positive: bool = False,
               withheld: set[date] | None = None, trust_annual: bool = False) -> dict[date, float]:
    """One value per period end. For a `positive` line, a year smaller than a shorter period inside it
    (a quarter or year to date) is dropped, and so is a quarter derived below zero from a positive
    year and year to date; the ends of the periods left empty that way go into `withheld`. With
    `trust_annual`, a year from an annual report is exempt (see Concept.trust_annual)."""
    durations = _duration_rows(rows)
    trusted = {key for key, (_, form) in durations.items()
               if trust_annual and form in ANNUAL_FORMS and _is_year((key[1] - key[0]).days)}
    if positive:
        # Only against a profitable shorter period: a loss-maker's year is rightly below its 9 months
        # (BYND's operating loss, B-211).
        for (start, end), (v, _) in list(durations.items()):
            if (start, end) not in trusted and _is_year((end - start).days) and any(
                    s >= start and e <= end and (s, e) != (start, end) and pv > v and pv > 0
                    for (s, e), (pv, _) in durations.items()):
                del durations[(start, end)]
                if withheld is not None:
                    withheld.add(end)
    if period == "annual":
        return {end: v for (start, end), (v, form) in durations.items()
                if _is_year((end - start).days) and (form in ANNUAL_FORMS or not form)}

    quarters: dict[date, float] = {
        end: v for (start, end), (v, _) in durations.items() if _is_quarter((end - start).days)
    }
    if additive:
        # Cumulative facts sharing a start date: YTD(n) - YTD(n-1) is a single quarter.
        by_start: dict[date, list[tuple[date, float]]] = {}
        for (start, end), (v, _) in durations.items():
            if (end - start).days <= 380:
                by_start.setdefault(start, []).append((end, v))
        for start, series in by_start.items():
            series.sort()
            for (e1, v1), (e2, v2) in zip(series, series[1:]):
                if _is_quarter((e2 - e1).days) and e2 not in quarters:
                    if positive and v1 > 0 and v2 > 0 and v2 < v1 and (start, e2) not in trusted:
                        if withheld is not None:
                            withheld.add(e2)
                        continue
                    quarters[e2] = v2 - v1
    return quarters


def freshness(latest_period: str | None, period: str = "quarterly", today: date | None = None) -> dict:
    """How old SEC's latest period is, and `stale` once a newer report should have been filed."""
    if latest_period is None:
        return {"latest_period": None, "latest_period_age_days": None, "stale": False}
    age = ((today or date.today()) - date.fromisoformat(latest_period)).days
    limit = STATEMENTS_STALE_DAYS if period == "quarterly" else STALE_YEAR_DAYS
    return {"latest_period": latest_period, "latest_period_age_days": age, "stale": age > limit}


def _filer_deadlines(category: str | None) -> dict[str, int]:
    c = (category or "").lower()
    for key in ("non-accelerated", "large accelerated", "accelerated"):  # "accelerated" is in all three
        if key in c:
            return DEADLINE_DAYS[key]
    return DEADLINE_DAYS["large accelerated"]  # unknown: the earliest deadline, so nothing reads late


def _next_period_end(end: date) -> date:
    """The quarter after `end`: three months on for month-end calendars, 13 weeks on for 52/53-week
    ones (NVDA's quarters end on the last Sunday of a month; the odd 14-week quarter is missed)."""
    if (end + timedelta(days=1)).day != 1:
        return end + timedelta(weeks=13)
    y, m = divmod(end.month + 3, 12)  # the month after the quarter's last month, 0-based: then step back a day
    return date(end.year + y, m + 1, 1) - timedelta(days=1)


def _business_day(d: date) -> date:
    """A deadline on a weekend moves to the Monday (federal holidays are not modeled)."""
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def filing_status(submissions: dict, today: date | None = None) -> dict | None:
    """The last 10-Q/10-K filed, the report expected next (the quarter after it), its SEC deadline by
    filer status (large accelerated when unknown), whether an NT 10-Q/NT 10-K was filed for it, and
    `overdue` once the deadline (extended by the NT form) has passed without it. None for companies
    that file no 10-Q/10-K (foreign filers' 20-F/6-K)."""
    today = today or date.today()
    recent = submissions.get("filings", {}).get("recent", {})
    rows = sorted(({"form": f, "filed": fd, "period": rd} for f, fd, rd in
                   zip(recent.get("form", []), recent.get("filingDate", []), recent.get("reportDate", []))),
                  key=lambda r: (r["period"] or "", r["filed"]), reverse=True)
    reports = [r for r in rows if r["form"] in ("10-Q", "10-K") and r["period"]]
    if not reports:
        return None
    last = reports[0]
    last_end = date.fromisoformat(last["period"])
    next_end = _next_period_end(last_end)
    # Three 10-Qs since the last 10-K: the fiscal year ends with the next quarter.
    quarters_since_k = next((i for i, r in enumerate(reports) if r["form"] == "10-K"), None)
    if quarters_since_k is None:
        fye = submissions.get("fiscalYearEnd") or ""
        near_fye = len(fye) == 4 and abs((next_end - date(next_end.year, int(fye[:2]), min(int(fye[2:]), 28))).days) <= 10
        next_form = "10-K" if near_fye else "10-Q"
    else:
        next_form = "10-K" if quarters_since_k >= 3 else "10-Q"
    category = submissions.get("category") or None
    due = _business_day(next_end + timedelta(days=_filer_deadlines(category)[next_form]))
    nt = next((r for r in rows if r["form"] == f"NT {next_form}" and r["filed"] > next_end.isoformat()), None)
    deadline = _business_day(due + timedelta(days=NT_EXTENSION_DAYS[next_form])) if nt else due
    overdue = today > deadline
    return {"last_form": last["form"], "last_period_end": last["period"], "last_filed": last["filed"],
            "filer_category": category, "next_form": next_form, "next_period_end": next_end.isoformat(),
            "next_due": due.isoformat(), "nt_filed": nt["filed"] if nt else None,
            "extended_due": deadline.isoformat() if nt else None, "overdue": overdue,
            "overdue_since": (deadline + timedelta(days=1)).isoformat() if overdue else None}


def _base_form(form: str) -> str:
    return form[:-2] if form.endswith("/A") else form


def recent_filings(submissions: dict, cik: int, today: date | None = None, limit: int = RECENT_FILINGS_LIMIT) -> dict:
    """The newest `limit` filings of the forms in FILING_FORMS, newest first: form, plain-language
    description, filing and report dates, 8-K items with labels, and the filing index on sec.gov.
    Form 4s (insider trades) are counted over the last INSIDER_WINDOW_DAYS instead of listed."""
    today = today or date.today()
    recent = submissions.get("filings", {}).get("recent", {})
    n = len(recent.get("form", []))
    col = lambda key, i: (recent.get(key) or [""] * n)[i] or ""  # noqa: E731 - older payloads lack some columns
    order = sorted(range(n), key=lambda i: (col("filingDate", i), col("acceptanceDateTime", i), -i), reverse=True)
    since = (today - timedelta(days=INSIDER_WINDOW_DAYS)).isoformat()
    listed, form4, last_form4 = [], 0, None
    for i in order:
        form, filed = col("form", i), col("filingDate", i)
        base = _base_form(form)
        if base == "4":
            if filed >= since:
                form4 += 1
            last_form4 = last_form4 or filed
            continue
        if base not in FILING_FORMS or len(listed) >= limit:
            continue
        acc = col("accessionNumber", i)
        items = [c.strip() for c in col("items", i).split(",") if c.strip()] if base == "8-K" else []
        listed.append({
            "form": form, "description": FILING_FORMS[base] + (" (amended)" if form != base else ""),
            "filed": filed, "report_date": col("reportDate", i) or None,
            "items": [{"item": it, "label": EIGHT_K_ITEMS.get(it, "Item " + it)} for it in items],
            "url": FILING_INDEX_URL.format(cik=cik, acc=acc.replace("-", ""), accession=acc) if acc else None,
        })
    return {"filings": listed, "form4_count": form4, "form4_window_days": INSIDER_WINDOW_DAYS,
            "last_form4": last_form4}


def results_from_submissions(submissions: dict) -> list[dict]:
    """Each 8-K with item 2.02 (results of operations; not its amendments), newest first, as {"date",
    "hour", "filed"}: the day the results came out and bmo, dmh, amc or None (unknown).

    That's the filing date and the time SEC accepted it, except around the night:
    - accepted before the open with the session before as its event date: results out after that close (NXPI);
    - submitted after 17:30, so dated the next business day: sent ahead of that morning's release (PEP),
      unless its event date is the evening it was sent.
    Otherwise the event date is ignored: companies often give the quarter's board meeting or similar."""
    recent = submissions.get("filings", {}).get("recent", {})
    out = []
    for form, filed, accepted, event, items in zip(*(recent.get(k) or [] for k in (
            "form", "filingDate", "acceptanceDateTime", "reportDate", "items"))):
        if form != "8-K" or not filed or "2.02" not in [x.strip() for x in (items or "").split(",")]:
            continue
        day, hour = date.fromisoformat(filed), None
        at = datetime.fromisoformat(accepted).astimezone(NY) if accepted else None
        if at is not None and at.date() < day:
            if event == at.date().isoformat():
                day = at.date()
            else:
                hour = "bmo"
        elif at is not None:
            hour = "bmo" if at.time() < dtime(9, 30) else "amc" if at.time() >= dtime(16) else "dmh"
            if hour == "bmo" and event == session_before(day).isoformat():
                day, hour = session_before(day), "amc"
        out.append({"date": day.isoformat(), "hour": hour, "filed": filed})
    return sorted(out, key=lambda r: r["filed"], reverse=True)


def with_filing_status(financials: dict, status: dict | None) -> dict:
    """The statements plus `filing_status`; also `stale` once the next report is overdue (for annual
    statements, only the next 10-K counts)."""
    overdue = bool(status and status["overdue"] and (financials.get("period") != "annual" or status["next_form"] == "10-K"))
    return financials | {"filing_status": status, "stale": financials.get("stale", False) or overdue}


def build_financials(facts: dict, period: str = "quarterly", limit: int = 8, today: date | None = None) -> dict:
    if period not in ("quarterly", "annual"):
        raise ValueError("period must be 'quarterly' or 'annual'")
    by_end: dict[date, dict] = {}
    units: dict[str, str] = {}
    withheld: dict[str, set[date]] = {}
    basis = share_basis(facts)
    for concept in CONCEPTS:
        rows, unit = _pick_series(facts, concept)
        if concept.field == "eps_diluted":
            rows = _rebase(rows, basis, per_share=True)
        if concept.less:
            # A proxy's pay-versus-performance NetIncomeLoss is consolidated (B-185: QSR's DEF 14A tags
            # its ProfitLoss so): the reports' ProfitLoss less NCI fills those periods instead.
            rows = [r for r in rows if r.get("form", "") in REPORT_FORMS or not r.get("form")]
        values = series_for(rows, period, concept.additive, concept.positive,
                            withheld.setdefault(concept.field, set()), concept.trust_annual)
        if concept.field == "revenue" and (both := _both_revenues(facts, rows, period)):
            values, withheld["revenue"] = both
        if concept.fallback:
            spare, spare_unit = _pick_series(facts, Concept(concept.field, concept.fallback, concept.additive))
            if concept.less:
                spare = _less(spare, spare_unit, *_pick_series(facts, Concept(concept.field, concept.less)))
            if unit is None or spare_unit == unit:
                unit = unit or spare_unit
                values = series_for(spare, period, concept.additive, concept.positive) | values
        if not values:
            continue
        units[concept.field] = unit or ""
        for end, v in values.items():
            by_end.setdefault(end, {"period_end": end.isoformat()})[concept.field] = v
    # Left empty rather than published wrong; `withheld` names the lines so a reader knows why.
    for field, ends in withheld.items():
        for end in sorted(ends):
            if end in by_end and field not in by_end[end]:
                by_end[end].setdefault("withheld", []).append(field)
    for field, tags in INSTANTS.items():
        rows, unit = _pick_series(facts, Concept(field, tags))
        values = _instant_rows(rows)
        if field == "equity":
            spare, unit = _filled_equity(facts, unit)
            values = spare | values
        for end, v in values.items():
            if end in by_end:
                by_end[end][field] = v
                units.setdefault(field, unit or "")
    if period == "quarterly":
        _derive_q4_eps(facts, by_end, units, basis)
        # Tagged 3-month diluted weighted share counts, for income on EPS's footing (see ttm_figures).
        share_rows, share_unit = _pick_series(facts, Concept("diluted_shares", DILUTED_SHARES_TAGS, additive=False))
        for (start, end), (v, _) in _duration_rows(_rebase(share_rows, basis, per_share=False)).items():
            if _is_quarter((end - start).days) and end in by_end and v > 0:
                by_end[end]["diluted_shares"] = v
                units.setdefault("diluted_shares", share_unit or "shares")
    periods = [by_end[e] for e in sorted(by_end, reverse=True)[:limit]]
    for p in periods:
        if p.get("operating_cash_flow") is not None and p.get("capex") is not None:
            p["free_cash_flow"] = p["operating_cash_flow"] - p["capex"]
        if p.get("revenue"):
            for f, out in (("gross_profit", "gross_margin_pct"), ("operating_income", "operating_margin_pct"),
                           ("net_income", "net_margin_pct")):
                if p.get(f) is not None:
                    p[out] = p[f] / p["revenue"] * 100
    splits = [{"filed": f, "shares_ratio": round(r, 4), "eps_factor": round(1 / r, 4)} for f, r in basis["splits"]]
    return {"company": facts.get("entityName"), "period": period, "units": units, "periods": periods,
            **({"eps_split_adjusted": splits} if splits else {}),
            **freshness(periods[0]["period_end"] if periods else None, period, today)}


def _instant_rows(rows: list[dict]) -> dict[date, float]:
    """A balance-sheet value per date: a financial report's copy over other filings, then the latest."""
    best: dict[date, tuple[float, tuple[bool, str]]] = {}
    for r in rows:
        if "start" in r or "end" not in r:
            continue
        end, rank = date.fromisoformat(r["end"]), (r.get("form", "") in REPORT_FORMS, r.get("filed", ""))
        if end not in best or rank > best[end][1]:
            best[end] = (float(r["val"]), rank)
    return {end: v for end, (v, _) in best.items()}


def has_minority_income(net_income: float | None, profit_loss: float | None, minority: float | None) -> bool:
    """Whether a period's income shows a minority interest: a share of it tagged, or consolidated income
    (ProfitLoss) that isn't the parent's. Under a thousandth of the income is rounding (BIIB)."""
    size = max(abs(net_income or 0), abs(profit_loss or 0))
    gap = profit_loss - net_income if profit_loss is not None and net_income is not None else 0
    return max(abs(minority or 0), abs(gap)) > size / 1000


def equity_less_minority(total: float, at: Any, minority: dict[Any, float], earned: set[Any], since: Any) -> float | None:
    """The parent's equity at `at` from `total`, which includes the minority interest. `minority`: {date: the
    minority interest reported}; `earned`: the ends of the periods whose income shows one (has_minority_income);
    both sorted alike, dates or quarter numbers. Without an amount at `at`, the total stands only if nothing
    after `since` (a year earlier) points to a minority interest, or nothing since it was last reported as
    zero. Otherwise None: the share isn't known (SO's 10-Qs don't give it, and it was 7% in the 10-K)."""
    if at in minority:
        return total - minority[at]
    last = max((d for d in minority if since < d < at), default=None)
    if last is not None:
        if minority[last]:
            return None
        since = last
    return None if any(since < d <= at for d in earned) else total


def _filled_equity(facts: dict, unit: str | None) -> tuple[dict[date, float], str]:
    """Equity per date in `unit` (USD when None) from the tags used where StockholdersEquity is missing."""
    unit = unit or "USD"
    tax = facts.get("facts", {}).get("us-gaap", {})

    def rows(tag: str) -> list[dict]:
        return tax.get(tag, {}).get("units", {}).get(unit, [])

    minority: dict[date, float] = {}
    for tag in MINORITY_TAGS:
        minority = _instant_rows(rows(tag)) | minority
    parent, whole, share = (_duration_rows(rows(tag)) for tag in ("NetIncomeLoss", "ProfitLoss", MINORITY_INCOME))
    earned = {k[1] for k in whole.keys() | share.keys()
              if has_minority_income(*(f[k][0] if k in f else None for f in (parent, whole, share)))}
    total = _instant_rows(rows(TOTAL_EQUITY))
    for end, v in _instant_rows(rows("StockholdersEquity")).items():  # the same figure: no minority then
        if total.get(end) == v:
            minority.setdefault(end, 0.0)
    out = {end: equity_less_minority(v, end, minority, earned, end - timedelta(days=350)) for end, v in total.items()}
    return {end: v for end, v in out.items() if v is not None} | _instant_rows(rows(PARTNERS_EQUITY)), unit


def _less(rows: list[dict], unit: str | None, minus: list[dict], minus_unit: str | None) -> list[dict]:
    """rows with the same period's value in `minus` (deduped as _duration_rows does) taken off each."""
    if not minus or minus_unit != unit:
        return rows
    off = _duration_rows(minus)
    out = []
    for r in rows:
        k = (date.fromisoformat(r["start"]), date.fromisoformat(r["end"])) if "start" in r else None
        out.append({**r, "val": float(r["val"]) - off[k][0]} if k in off else r)
    return out


def _filing(r: dict) -> str:
    return r.get("accn") or r.get("filed", "")


def share_basis(facts: dict) -> dict:
    """Each filing's share basis relative to the newest filing's, from the weighted share counts it
    restates: a report repeats prior periods beside the new one, and after a split it repeats them on the
    new share count. {"eps": {filing: factor}} turns a per-share figure filed there into today's shares
    (x30 after a 1-for-30 reverse split), {"shares": {...}} a share count; "splits": [(filed, ratio)]
    (ratio: new shares per old share). A share count restated without an EPS for a shared period moving
    too is a unit slip (shares tagged in thousands), not a split. A filing that repeats no earlier
    period has no evidence of its own: it takes the basis of the filing before it, unless a split falls
    between that one and the next filing with evidence, when it can't be placed and lands in "unknown"
    (its per-share figures go)."""
    rows = []
    for tags in (DILUTED_SHARES_TAGS, BASIC_SHARES_TAGS):
        rows += _pick_series(facts, Concept("shares", tags, additive=False))[0]
    eps_rows, _ = _pick_series(facts, next(c for c in CONCEPTS if c.field == "eps_diluted"))
    filed: dict[str, str] = {}
    counts: dict[str, dict[tuple, float]] = {}
    eps: dict[str, dict[tuple, float]] = {}
    for r in (*rows, *eps_rows):
        if r.get("form", "") not in REPORT_FORMS:
            continue
        filed[_filing(r)] = max(filed.get(_filing(r), ""), r.get("filed", ""))
    for src, into in ((rows, counts), (eps_rows, eps)):
        for r in src:
            if _filing(r) in filed and "start" in r and r["val"]:
                into.setdefault(_filing(r), {})[(r["start"], r["end"])] = float(r["val"])
    order = sorted(filed, key=lambda f: (filed[f], f))
    level: dict[str, float] = {}
    known: set[str] = set()
    splits: list[tuple[str, float]] = []
    for i, f in enumerate(order):
        mine = counts.get(f, {})
        # The newest earlier filing sharing a period, one with evidence of its own if there is one.
        older = [g for g in reversed(order[:i]) if mine.keys() & counts.get(g, {}).keys()]
        g = next((g for g in older if g in known), older[0] if older else None)
        if g is None:
            level[f] = level[order[i - 1]] if i else 1.0
            if not i:
                known.add(f)
            continue
        ratios = sorted(mine[k] / counts[g][k] for k in mine.keys() & counts[g].keys())
        ratio = ratios[len(ratios) // 2]
        # The largest EPS both filings report for one period, the least blurred by rounding to the cent.
        both = sorted((min(abs(a), abs(b)), a / b) for k in eps.get(f, {}).keys() & eps.get(g, {}).keys()
                      if (a := eps[f][k]) * (b := eps[g][k]) > 0)
        if _same(ratio, 1.0) or not both or _same(both[-1][1], 1.0):
            ratio = 1.0
        elif abs((nice := float(Fraction(ratio).limit_denominator(100))) / ratio - 1) < 0.01:
            ratio = nice  # weighted counts are rounded: 2,555,696 / 76,670,868 is a 1-for-30
        level[f] = level[g] * ratio
        known.add(f)
    # Filings on another basis than the filings either side of them, which agree, are an artifact, not a
    # split and its reversal (B-202: CRC's 10-K and the 10-Q after it "confirmed" a 1e-6 split every
    # year, undone by the next 10-Q; UPXI's and LSBK's 10-Qs likewise).
    runs: list[list[str]] = []
    for f in (f for f in order if f in known):
        if runs and _same(level[f], level[runs[-1][0]]):
            runs[-1].append(f)
        else:
            runs.append([f])
    for before, run, after in zip(runs, runs[1:], runs[2:], strict=False):
        if _same(level[before[0]], level[after[0]]):
            for f in run:
                level[f] = level[before[0]]
    for i, f in enumerate(order):
        if i and f not in known:
            level[f] = level[order[i - 1]]
        elif i and not _same(level[f], level[order[i - 1]]):
            splits.append((filed[f], level[f] / level[order[i - 1]]))
    latest = level[order[-1]] if order else 1.0
    unknown = set()
    for i, f in enumerate(order):
        if f in known:
            continue
        before = next((level[g] for g in reversed(order[:i]) if g in known), None)
        after = next((level[g] for g in order[i + 1:] if g in known), None)
        if before is not None and after is not None and not _same(before, after):
            unknown.add(f)
    return {"eps": {f: level[f] / latest for f in order}, "shares": {f: latest / level[f] for f in order},
            "unknown": unknown, "splits": splits}


def _same(a: float, b: float) -> bool:
    return 1 / SPLIT_MIN_RATIO < a / b < SPLIT_MIN_RATIO


def _rebase(rows: list[dict], basis: dict, per_share: bool) -> list[dict]:
    """Rows restated on the newest filing's share basis (see share_basis); a filing whose basis can't be
    placed drops out, so its figures can't be mixed with another basis."""
    factors = basis["eps" if per_share else "shares"]
    out = []
    for r in rows:
        f = _filing(r)
        if f in basis["unknown"]:
            continue
        k = factors.get(f, 1.0)
        out.append(r if k == 1.0 else {**r, "val": round(float(r["val"]) * k, 4)})
    return out


def _derive_q4_eps(facts: dict, by_end: dict[date, dict], units: dict[str, str], basis: dict | None = None) -> None:
    """Fill diluted EPS for fiscal-Q4 quarters the 10-K reports only as a full year, every figure first
    put on the newest filing's share basis (see share_basis). Q4 net income over a tagged 3-month diluted
    share count is closest to what the company would report; otherwise the full year less the 9-month
    year to date, each weighted by its diluted share count when both are tagged (BYND's share count went
    up sixfold in Q4 2025: the plain difference of the two EPS turned a Q4 loss into a profit), else
    less the three reported quarters. A Q4 share count the weighting puts at or below zero can't be
    reconciled, and the quarter is left without EPS. `eps_diluted_derived` names the method."""
    basis = basis or share_basis(facts)
    eps_rows, eps_unit = _pick_series(facts, next(c for c in CONCEPTS if c.field == "eps_diluted"))
    eps_rows = _rebase(eps_rows, basis, per_share=True)
    if not eps_rows:
        return
    durations = _duration_rows(eps_rows)
    quarters = sorted((s, e, v) for (s, e), (v, _) in durations.items() if _is_quarter((e - s).days))
    share_rows, _ = _pick_series(facts, Concept("diluted_shares", DILUTED_SHARES_TAGS, additive=False))
    shares = {k: v for k, (v, _) in _duration_rows(_rebase(share_rows, basis, per_share=False)).items()}
    q4_shares = {e: v for (s, e), v in shares.items() if _is_quarter((e - s).days)}
    per_share_ok = units.get("net_income") is not None and eps_unit == f"{units['net_income']}/shares"
    for (start, end), (year_eps, form) in durations.items():
        p = by_end.get(end)
        if not _is_year((end - start).days) or (form and form not in ANNUAL_FORMS) or p is None \
                or p.get("eps_diluted") is not None:
            continue
        if per_share_ok and p.get("net_income") is not None and q4_shares.get(end):
            eps, method = p["net_income"] / q4_shares[end], "net_income_per_share"
        elif ytd := next(((e, v) for (s, e), (v, _) in durations.items()
                          if s == start and e < end and _is_quarter((end - e).days)), None):
            ytd_end, ytd_eps = ytd
            ys, ts = shares.get((start, end)), shares.get((start, ytd_end))
            if ys and ts:
                days, ytd_days = (end - start).days, (ytd_end - start).days
                q4 = (ys * days - ts * ytd_days) / (days - ytd_days)
                if q4 <= 0:
                    continue
                eps = (year_eps * ys - ytd_eps * ts) / q4
            else:
                eps = year_eps - ytd_eps
            method = "annual_less_ytd"
        else:
            # Q1-Q3 back to back from the fiscal year's start, leaving one quarter before its end.
            chain, edge = [], start
            for s, e, v in quarters:
                if 0 <= (s - edge).days <= 7 and e < end and len(chain) < 3:
                    chain.append(v)
                    edge = e
            if len(chain) < 3 or not _is_quarter((end - edge).days):
                continue
            eps, method = year_eps - sum(chain), "annual_less_quarters"
        p["eps_diluted"], p["eps_diluted_derived"] = round(eps, 2), method
        units.setdefault("eps_diluted", eps_unit or "")


def ttm_free_cash_flow(financials: dict) -> tuple[float, str] | None:
    """Operating cash flow - capex over the last four reported quarters, with the latest quarter's end,
    from build_financials' quarterly output. None unless the four newest quarters all have it, are
    back to back and in USD (the figure sits beside prices and market cap)."""
    units = financials.get("units", {})
    if units.get("operating_cash_flow") != "USD" or units.get("capex") != "USD":
        return None
    last4 = _last_four_quarters(financials)
    if last4 is None or any(p.get("free_cash_flow") is None for p in last4):
        return None
    return sum(p["free_cash_flow"] for p in last4), last4[0]["period_end"]


def _last_four_quarters(financials: dict) -> list[dict] | None:
    """The four newest quarters of build_financials' quarterly output, if back to back."""
    return _newest_quarters(financials, 4)


def _newest_quarters(financials: dict, n: int) -> list[dict] | None:
    """The n newest quarters of build_financials' quarterly output, if back to back."""
    last = financials.get("periods", [])[:n]
    if len(last) < n:
        return None
    ends = [date.fromisoformat(p["period_end"]) for p in last]
    return last if all(_is_quarter((a - b).days) for a, b in pairwise(ends)) else None


# EPS growth beyond this (either way) means the base was close to zero: 0.02 -> 2.43 is "+12,050%",
# which says nothing a reader can use. Such growth, and growth from a loss (base <= 0), is not meaningful.
EPS_GROWTH_MAX_PCT = 1000.0


def eps_growth_pct(current: float, base: float) -> float | None:
    """Growth from base to current EPS, or None when it isn't meaningful: a zero or negative base
    (a loss turning into a profit, or a smaller loss) or a base near zero (|growth| > EPS_GROWTH_MAX_PCT)."""
    if base <= 0:
        return None
    g = (current / base - 1) * 100
    return g if abs(g) <= EPS_GROWTH_MAX_PCT else None


def ttm_figures(financials: dict) -> dict[str, float | None]:
    """Trailing figures over the same four newest quarters as ttm_free_cash_flow, so they agree with
    each other and with the quarterly statements: revenue_ttm, eps_ttm (the quarters' diluted EPS
    summed), gross/operating/net margin and fcf_margin_pct (the quarters' sums ÷ their revenue) and
    revenue_growth_q_yoy_pct (the newest quarter vs the one ending a year earlier), and from the same
    diluted EPS eps_growth_yoy_pct (TTM vs the four quarters before) and eps_growth_q_yoy_pct (the
    newest quarter vs a year earlier). An EPS growth SEC can work out but that isn't meaningful (a loss
    or near-zero base, see eps_growth_pct) is present as None, so no provider's figure stands in for it.
    Without capex in
    every quarter there's no FCF margin; ocf_margin_pct (operating cash flow ÷ revenue) stands in, so
    nothing divides another source's FCF by SEC revenue. roe_pct and roa_pct take the net margin's
    income over the newest quarter's equity and total assets. A figure is left out when a quarter lacks it
    or it isn't in US dollars (it sits beside prices). `_signs` holds the signs of SEC's operating and
    net income, for vetting a provider's figure where SEC has none of its own."""
    units, out = financials.get("units", {}), {}
    last4 = _last_four_quarters(financials)
    usd_rev = units.get("revenue") == "USD"
    if last4 and usd_rev and all(p.get("revenue") for p in last4):
        rev = out["revenue_ttm"] = sum(p["revenue"] for p in last4)
        for f, key in (("gross_profit", "gross_margin_pct"), ("operating_income", "operating_margin_pct"),
                       ("net_income", "net_margin_pct"), ("operating_cash_flow", "ocf_margin_pct")):
            if units.get(f) == "USD" and all(p.get(f) is not None for p in last4):
                out[key] = sum(p[f] for p in last4) / rev * 100
        if (out.get("net_margin_pct") or 0) > 0 and units.get("eps_diluted") == "USD/shares" \
                and all(p.get("eps_diluted") is not None for p in last4) and sum(p["eps_diluted"] for p in last4) < 0:
            # A profit for the parent but a loss per share: common shareholders' income is a loss (LYV's
            # redeemable NCI accretion, preferred dividends). As in the screener (B-200), the margin takes
            # the income EPS is computed on, TTM EPS x the quarters' mean diluted shares, or none (B-205).
            shares = [p["diluted_shares"] for p in last4 if p.get("diluted_shares")]
            out["net_margin_pct"] = (sum(p["eps_diluted"] for p in last4) * sum(shares) / len(shares) / rev * 100
                                     if shares else None)
        if fcf := ttm_free_cash_flow(financials):
            out["fcf_margin_pct"] = fcf[0] / rev * 100
            out.pop("ocf_margin_pct", None)
        if "net_margin_pct" in out:
            # On the net margin's footing, so the three agree in sign (B-211). Equity at or below zero
            # makes ROE meaningless (a loss over negative equity reads as a positive return): None.
            income = out["net_margin_pct"] * rev / 100 if out["net_margin_pct"] is not None else None
            newest = last4[0]
            if units.get("equity") == "USD" and newest.get("equity") is not None:
                out["roe_pct"] = income / newest["equity"] * 100 if income is not None and newest["equity"] > 0 else None
            if units.get("total_assets") == "USD" and newest.get("total_assets"):
                out["roa_pct"] = income / newest["total_assets"] * 100 if income is not None else None
    # Operating income's sign when each of the newest quarters reporting it (two or more) agrees, so a
    # withheld quarter doesn't let a provider's opposite-signed margin through.
    signs = {}
    op = [p["operating_income"] for p in financials.get("periods", [])[:4] if p.get("operating_income") is not None]
    if units.get("operating_income") == "USD" and len(op) >= 2 and (all(v < 0 for v in op) or all(v > 0 for v in op)):
        signs["operating_margin_pct"] = 1 if op[0] > 0 else -1
    if out.get("net_margin_pct"):
        signs["roe_pct"] = signs["roa_pct"] = 1 if out["net_margin_pct"] > 0 else -1
    if signs:
        out["_signs"] = signs
    if last4 and units.get("eps_diluted") == "USD/shares" and all(p.get("eps_diluted") is not None for p in last4):
        out["eps_ttm"] = round(sum(p["eps_diluted"] for p in last4), 4)
    periods = financials.get("periods", [])
    if periods and usd_rev and periods[0].get("revenue") is not None:
        newest = date.fromisoformat(periods[0]["period_end"])
        prior = next((p for p in periods[1:] if _is_year((newest - date.fromisoformat(p["period_end"])).days)), None)
        if prior and prior.get("revenue", 0) > 0:
            out["revenue_growth_q_yoy_pct"] = (periods[0]["revenue"] / prior["revenue"] - 1) * 100
    if units.get("eps_diluted") == "USD/shares":
        last8 = _newest_quarters(financials, 8)
        if last8 and all(p.get("eps_diluted") is not None for p in last8):
            out["eps_growth_yoy_pct"] = eps_growth_pct(sum(p["eps_diluted"] for p in last8[:4]),
                                                       sum(p["eps_diluted"] for p in last8[4:]))
        if periods and periods[0].get("eps_diluted") is not None:
            newest = date.fromisoformat(periods[0]["period_end"])
            prior = next((p for p in periods[1:] if _is_year((newest - date.fromisoformat(p["period_end"])).days)), None)
            if prior and prior.get("eps_diluted") is not None:
                out["eps_growth_q_yoy_pct"] = eps_growth_pct(periods[0]["eps_diluted"], prior["eps_diluted"])
    return out


TTM_RESTATED = 0.01  # a year-ago year to date restated by more than this is on another basis than its year


def _ttm_window(rows: list[dict], restated_ok: bool = False) -> tuple[tuple[date, date], ...] | None:
    """The periods (year, year to date, the same year to date a year before) that give a TTM to the newest
    period `rows` report, as the year + the second - the third; the year alone when nothing is newer. The
    window runs from the day after the third to the end of the second, so no week is missing or counted
    twice whatever the quarters' lengths (12, 16 or 17 weeks, a 53-week year). None when a period isn't
    filed, the year isn't the one just before the year to date, or the filings disagree on the third one's
    figure (discontinued operations taken out of the comparatives, but not of the year)."""
    durations = _duration_rows(rows)
    years = [k for k, (_, form) in durations.items() if _is_year((k[1] - k[0]).days) and form in ANNUAL_FORMS]
    if not years:
        return None
    year, newest = max(years, key=lambda k: k[1]), max(end for _, end in durations)
    if newest == year[1]:
        return (year,)
    now = (year[1] + timedelta(days=1), newest)
    then = next((k for k in durations if k[0] == year[0] and k[1] < year[1] and _is_year((newest - k[1]).days)), None)
    if now not in durations or then is None:
        return None
    filed = [float(r["val"]) for r in rows if (r.get("start"), r["end"]) == (then[0].isoformat(), then[1].isoformat())]
    if not restated_ok and max(filed) - min(filed) > TTM_RESTATED * max(map(abs, filed)):
        return None
    return year, now, then


def _quarter_to(durations: dict[tuple[date, date], tuple[float, str]], end: date) -> float | None:
    """The fiscal quarter (12 to 17 weeks) ending on `end`: tagged, or one year to date less the one before."""
    def ok(days: int) -> bool:
        return 80 <= days <= 122
    if tagged := [v for (s, e), (v, _) in durations.items() if e == end and ok((e - s).days)]:
        return tagged[0]
    return next((v - before for (s, e), (v, _) in durations.items() if e == end
                 for (s2, e2), (before, _) in durations.items() if s2 == s and ok((end - e2).days)), None)


def filed_ttm(facts: dict) -> dict | None:
    """TTM revenue, operating income, net income and diluted EPS to the newest quarter in a company's own
    facts, from its last full year and the years to date (see _ttm_window), for the screener, whose frames
    hold one fiscal quarter per calendar quarter and no years to date. Lines as on the statements, in USD:
    {"end", "revenue_q", "revenue_q_prev", "revenue", "operating_income", "net_income", "eps_diluted"}, a
    line left None where its window isn't filed or ends elsewhere. None without a TTM revenue."""
    concepts = {c.field: c for c in CONCEPTS}

    def reports(concept: Concept, unit: str = "USD") -> list[dict]:
        rows, got = _pick_series(facts, concept)
        return [r for r in rows if "start" in r and r.get("form") in REPORT_FORMS] if got == unit else []

    def total(durations: dict[tuple[date, date], tuple[float, str]], window: tuple[tuple[date, date], ...]) -> float:
        year, *ytd = (durations[k][0] for k in window)
        return year + (ytd[0] - ytd[1] if ytd else 0)

    # On the statements' choice of revenue tag: the one whose year (and quarter) is the figure they show.
    shown = {period: {p["period_end"]: p.get("revenue") for p in build_financials(facts, period)["periods"]}
             for period in ("annual", "quarterly")}
    best: tuple[date, dict[tuple[date, date], tuple[float, str]], tuple[tuple[date, date], ...]] | None = None
    for tag in (TOTAL_REVENUE, CONTRACT_REVENUE, *REVENUE_TAGS[2:], *REVENUE_FALLBACK_TAGS):
        rows = reports(Concept("revenue", (tag,)))
        if not (window := _ttm_window(rows)):
            continue
        durations, end = _duration_rows(rows), window[1 if len(window) > 1 else 0][1]
        quarter = shown["quarterly"].get(end.isoformat())
        if shown["annual"].get(window[0][1].isoformat()) == durations[window[0]][0] \
                and quarter in (None, _quarter_to(durations, end)) and (best is None or end > best[0]):
            best = end, durations, window
    if best is None or best[0].isoformat() < max(shown["quarterly"], default=""):
        return None
    end, revenue, window = best
    prior = next((e for _, e in revenue if _is_year((end - e).days)), None)
    out = {"end": end.isoformat(), "revenue": total(revenue, window), "revenue_q": _quarter_to(revenue, end),
           "revenue_q_prev": _quarter_to(revenue, prior) if prior else None,
           "operating_income": None, "net_income": None, "eps_diluted": None}
    income = concepts["net_income"]
    parts = _less(reports(Concept("net_income", income.fallback)), "USD", reports(Concept("net_income", income.less)), "USD")
    for field, rows in (("operating_income", reports(concepts["operating_income"])),
                        ("net_income", reports(income)), ("net_income", parts)):
        if out[field] is None and _ttm_window(rows) == window:
            out[field] = total(_duration_rows(rows), window)
    basis = share_basis(facts)
    eps = _rebase(reports(concepts["eps_diluted"], "USD/shares"), basis, per_share=True)
    counts = _duration_rows(_rebase(reports(Concept("diluted_shares", DILUTED_SHARES_TAGS, additive=False), "shares"), basis, per_share=False))
    if _ttm_window(eps, restated_ok=True) == window and all(k in counts for k in window):
        # Each period's EPS by its share count, over the window's mean count: the count can move a lot within it.
        per_share, signs = _duration_rows(eps), (1, 1, -1)
        weights = [sign * ((k[1] - k[0]).days + 1) for k, sign in zip(window, signs, strict=False)]
        shares = sum(w * counts[k][0] for k, w in zip(window, weights, strict=True)) / sum(weights)
        if shares > 0:
            out["eps_diluted"] = sum(sign * per_share[k][0] * counts[k][0] for k, sign in zip(window, signs, strict=False)) / shares
    return out


def _num_or_none(v: str | None) -> float | None:
    try:
        return float(v) if v not in (None, "", "N/A") else None
    except ValueError:
        return None


def nport_browse_params(series: str) -> dict:
    """EDGAR company-browser query for a fund series' N-PORT filings, newest first (count 10: the
    smallest it accepts)."""
    return {"action": "getcompany", "CIK": series, "type": "NPORT-P", "dateb": "", "owner": "include",
            "count": "10", "output": "atom"}


def latest_nport_from_atom(atom: str) -> dict | None:
    """The newest N-PORT in an EDGAR company-browser Atom feed, as {"index", "filed"}; None when empty.
    Amendments are skipped: one filed late can restate an older quarter."""
    entries = []
    for e in re.findall(r"<entry>(.*?)</entry>", atom, re.S):
        href, filed, form = (re.search(rf"<{tag}>(.*?)</{tag}>", e) for tag in ("filing-href", "filing-date", "filing-type"))
        if href and (form is None or form.group(1) == "NPORT-P"):
            entries.append((filed.group(1) if filed else "", href.group(1)))
    if not entries:
        return None
    filed, href = max(entries, key=lambda x: x[0])
    return {"index": href, "filed": filed or None}


def latest_nport_from_submissions(subs: dict, cik: int) -> dict | None:
    """The newest N-PORT (not an amendment) in a registrant's submissions index, as {"index", "filed"}."""
    recent = subs.get("filings", {}).get("recent", {})
    rows = [(d, a) for f, d, a in zip(recent.get("form", []), recent.get("filingDate", []),
                                      recent.get("accessionNumber", []), strict=False) if f == "NPORT-P"]
    if not rows:
        return None
    filed, accn = max(rows)
    return {"index": f"https://www.sec.gov/Archives/edgar/data/{cik}/{accn.replace('-', '')}/{accn}-index.htm",
            "filed": filed}


# Words that end a company name without telling companies apart ("Cooper Cos Inc/The", "CRH PUBLIC LTD CO",
# "US BANCORP DE").
_NAME_TAIL = {"inc", "incorporated", "corp", "corporation", "co", "company", "plc", "public", "ltd", "limited",
              "llc", "lp", "sa", "nv", "ag", "se", "the", "new", "class", "cl", "a", "b", "c", "shs", "de"}


def _name_words(name: str | None) -> list[str]:
    n = re.sub(r"[/\\][a-z ]*[/\\]?", " ", (name or "").lower().replace("&", " and "))
    words = re.sub(r"[^a-z0-9 ]", "", re.sub(r"[.,\-]", " ", n)).split()
    while words and words[0] == "the":
        words = words[1:]
    out: list[str] = []
    initial = False
    for w in words:  # initials run together ("D R" -> "dr", "N V" -> "nv") so "HORTON D R" meets "DR Horton"
        if len(w) == 1 and w.isalpha() and initial:
            out[-1] += w
        else:
            out.append("companies" if w == "cos" else w)
        initial = len(w) == 1 and w.isalpha()
    while len(out) > 1 and out[-1] in _NAME_TAIL:
        out = out[:-1]
    return out


def issuer_key(name: str | None) -> str:
    """A company name reduced so N-PORT's issuer names meet SEC's ticker-map titles: case, punctuation,
    spacing, a state tag (/DE/) and legal suffixes dropped ("T-Mobile US Inc" and "T-MOBILE US, INC." ->
    "tmobileus"; "Lowe's Cos Inc" and "LOWES COMPANIES INC" -> "lowescompanies")."""
    return "".join(_name_words(name))


def _loose_key(name: str | None) -> str:
    """issuer_key in any word order, for SEC's surname-first titles ("HORTON D R INC", "PRICE T ROWE GROUP")."""
    return "~" + "".join(sorted(_name_words(name)))


def issuer_index(tickers: list[dict]) -> dict[str, str]:
    """Name keys -> ticker for company_tickers() rows (see match_issuer); a name two companies (CIKs)
    share is dropped, and a company with several tickers keeps the first."""
    out: dict[str, tuple[str, int]] = {}
    clash: set[str] = set()
    for r in tickers:
        for k in {issuer_key(r["name"]), _loose_key(r["name"])} - {"", "~"}:
            if k in out and out[k][1] != r["cik"]:
                clash.add(k)
            out.setdefault(k, (r["ticker"], r["cik"]))
    return {k: t for k, (t, _) in out.items() if k not in clash}


def match_issuer(index: dict[str, str], name: str | None) -> str | None:
    """The ticker issuer_index gives a company name: exact key first, else the same words in any order."""
    return index.get(issuer_key(name)) or index.get(_loose_key(name)) if name else None


def parse_nport(xml: str, keep: int = NPORT_KEEP) -> dict:
    """N-PORT primary_doc.xml -> report date, totals and holdings sorted by weight (percent of net
    assets; negative for shorts). Country and asset-category weights cover every holding."""
    root = ET.fromstring(xml.encode())
    text = lambda el, path: (el.findtext(path) or "").strip() or None  # noqa: E731
    holdings, countries, categories = [], {}, {}
    for inv in root.iterfind(".//{*}invstOrSec"):
        weight = _num_or_none(text(inv, "{*}pctVal")) or 0.0
        ids = inv.find("{*}identifiers")
        ident = lambda tag: (ids.find(f"{{*}}{tag}").get("value") if ids is not None and ids.find(f"{{*}}{tag}") is not None else None)  # noqa: E731
        h = {"name": text(inv, "{*}name"), "title": text(inv, "{*}title"), "cusip": text(inv, "{*}cusip"),
             "isin": ident("isin"), "ticker": ident("ticker"), "weight_pct": weight,
             "value_usd": _num_or_none(text(inv, "{*}valUSD")),
             "currency": text(inv, "{*}curCd") or (cc.get("curCd") if (cc := inv.find("{*}currencyConditional")) is not None else None),
             "asset_cat": text(inv, "{*}assetCat"), "issuer_cat": text(inv, "{*}issuerCat"),
             "country": text(inv, "{*}invCountry") if text(inv, "{*}invCountry") != "N/A" else None}
        if h["cusip"] in ("000000000", "N/A"):
            h["cusip"] = None
        debt = inv.find("{*}debtSec")
        if debt is not None:
            h["maturity"] = text(debt, "{*}maturityDt")
            h["coupon_pct"] = _num_or_none(text(debt, "{*}annualizedRt"))
        holdings.append(h)
        if h["country"]:
            countries[h["country"]] = countries.get(h["country"], 0.0) + weight
        if h["asset_cat"]:
            categories[h["asset_cat"]] = categories.get(h["asset_cat"], 0.0) + weight
    holdings.sort(key=lambda h: -h["weight_pct"])
    return {"as_of": text(root, ".//{*}repPdDate"), "net_assets": _num_or_none(text(root, ".//{*}netAssets")),
            "count": len(holdings), "holdings": holdings[:keep],
            "countries": dict(sorted(countries.items(), key=lambda kv: -kv[1])),
            "asset_categories": dict(sorted(categories.items(), key=lambda kv: -kv[1]))}
