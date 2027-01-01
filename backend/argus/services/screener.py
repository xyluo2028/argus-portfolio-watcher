"""Screener over the US-listed universe, built on SEC XBRL "frames" (one fact per company per period)
plus a Yahoo batch quote for price, market cap and exchange.

Fundamentals are each company's latest reported year (with the year before for growth) and the most recent
quarter-end balance sheet it filed. The year is last calendar year or, while a company's report for it may
still be on its way, the one before (awaiting_year): from January to March the two are mixed. Companies
whose fiscal year doesn't end near December are placed in the calendar year their fiscal year mostly covers
(SEC's own alignment). On top of the
year, quarterly frames give each company's latest quarter (revenue growth against the same quarter a
year earlier) and trailing-twelve-month revenue, operating income and net income, as the year plus
this year's quarters minus the same quarters a year earlier. Net income is the parent's share, as on
the statements (attributable_income). TTM is anchored on each company's newest
closed fiscal year (the year after the calendar year when that has ended, as at Apple or Microsoft), and
a fiscal fourth quarter, which SEC frames lack whenever it was only filed inside the 10-K's full year, is
derived as the year less its first three quarters (derive_fiscal_q4). Frames hold one fiscal quarter per
calendar quarter, so 12- and 16-week quarters (Costco, Kroger, AutoZone) push one another out; the few
companies left without a TTM get it from their own facts (_fill_ttm). A company with nothing in the current
calendar quarter and the three before it keeps its last balance sheet until its next annual report is overdue,
under that quarter's name, so it reads as stale. The universe is rebuilt weekly in the background; prices
refresh every few hours.
"""

from __future__ import annotations

import json
import logging
import math
import time
from collections import Counter
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from argus.providers.base import ProviderError
from argus.providers.sec_edgar import (
    CAPEX_TAGS,
    CONTRACT_REVENUE,
    MINORITY_INCOME,
    MINORITY_TAGS,
    PARTNERS_EQUITY,
    REVENUE_FALLBACK_TAGS,
    REVENUE_IDENTITIES,
    REVENUE_TAGS,
    SPLIT_MIN_RATIO,
    STALE_QUARTER_DAYS,
    STALE_YEAR_DAYS,
    TOTAL_EQUITY,
    TOTAL_REVENUE,
    equity_less_minority,
    has_minority_income,
    revenue_is_partial,
    total_first,
)

log = logging.getLogger("argus.screener")

# Beside the statements' choice between total and contract revenue (pick_revenue): tags that may be a
# component; safe here since a screen takes the largest.
OTHER_REVENUE = (*REVENUE_TAGS[2:], "OperatingLeasesIncomeStatementLeaseRevenue", "RevenuesNetOfInterestExpense")
# Banks rarely tag total revenue: it is net interest income plus noninterest income.
BANK_REVENUE = ("InterestIncomeExpenseNet", "NoninterestIncome")
# Net income attributable to the parent, which the statements show. Frames serve each company's latest-filed
# fact, and a proxy's pay-versus-performance table often tags *consolidated* net income (noncontrolling
# interests included) as NetIncomeLoss; see attributable_income for how ProfitLoss and the NCI share fix it.
NET_INCOME, PROFIT_LOSS, NCI = "NetIncomeLoss", "ProfitLoss", MINORITY_INCOME
EPS_DILUTED, DILUTED_SHARES = "EarningsPerShareDiluted", "WeightedAverageNumberOfDilutedSharesOutstanding"
ANNUAL = {"net_income": (NET_INCOME,), "operating_income": ("OperatingIncomeLoss",),
          "gross_profit": ("GrossProfit",), "cfo": ("NetCashProvidedByUsedInOperatingActivities",),
          "capex": CAPEX_TAGS}
INSTANT = {"assets": "Assets", "liabilities": "Liabilities", "equity": "StockholdersEquity",
           "current_assets": "AssetsCurrent", "current_liabilities": "LiabilitiesCurrent",
           "cash": "CashAndCashEquivalentsAtCarryingValue", "long_term_debt": "LongTermDebtNoncurrent"}
OTC_CODES = {"PNK", "OQX", "OQB", "OTC", "OBB", "OEM", "OGM"}  # Yahoo exchange codes for OTC markets
# The flows summed into TTM figures. Diluted EPS's sum only vetoes a P/E TTM on a TTM loss per share (B-192).
QUARTERLY = ("revenue", "operating_income", "net_income", "eps_diluted")
FUNDAMENTALS_MAX_AGE_S = 7 * 24 * 3600
MAX_SKIPPED_FRAMES = 0.2  # share of a build's frames SEC may fail on before the build counts as failed
PRICES_MAX_AGE_S = 4 * 3600
PRICES_RETRY_S = 5 * 60  # after a refresh in which some of Yahoo's quote batches failed (B-309)
UNIVERSE_VERSION = 7  # bump when a build's figures change, so a saved universe is rebuilt (B-265, B-270, B-274, B-279, B-282, B-295, B-316)
TWELVE_WEEK_DAYS = range(80, 87)  # start to end; a 13-week quarter is 90, a calendar one 89-91
COMMON_TYPES = {"Common Stock", "REIT", "MLP"}  # Finnhub's types for a company's own shares or units (ADRs are a ratio of them)
MAX_CAP_LOOKUPS = 100  # companies per price refresh whose splits are read for a market cap Yahoo lacks (about 25 need it)
MAX_FACT_LOOKUPS = 100  # companies per build whose own facts are read for a TTM (about 60 need it)

# Fields a screen can filter or sort on, with a label and unit for the UI.
FIELDS = {
    "market_cap": ("Market cap", "$"), "price": ("Price", "$"),
    "revenue": ("Revenue", "$"), "revenue_growth_pct": ("Revenue growth", "%"),
    "revenue_growth_q_yoy_pct": ("Revenue growth", "%"), "revenue_q": ("Revenue", "$"),
    "net_income": ("Net income", "$"), "earnings_growth_pct": ("Earnings growth", "%"),
    "gross_margin_pct": ("Gross margin", "%"), "operating_margin_pct": ("Operating margin", "%"),
    "net_margin_pct": ("Net margin", "%"), "fcf_margin_pct": ("FCF margin", "%"), "fcf_yield_pct": ("FCF yield", "%"),
    "operating_margin_ttm_pct": ("Operating margin TTM", "%"),
    "pe": ("P/E", "x"), "pe_ttm": ("P/E TTM", "x"), "ps": ("P/S", "x"), "pb": ("P/B", "x"),
    "roe_pct": ("ROE", "%"), "roe_ttm_pct": ("ROE TTM", "%"), "roa_pct": ("ROA", "%"), "debt_to_equity": ("Liabilities / equity", "x"),
    "current_ratio": ("Current ratio", "x"),
}
# The period each field covers: the calendar-aligned fiscal year, the latest quarter (vs a year earlier, or itself), the trailing
# twelve months to it, or the latest balance sheet (ROE/ROA put a year's income over it). Shown in the
# table header so a FY figure is never read as current.
PERIODS = {"revenue": "fy", "revenue_growth_pct": "fy", "net_income": "fy", "earnings_growth_pct": "fy",
           "gross_margin_pct": "fy", "operating_margin_pct": "fy", "net_margin_pct": "fy", "fcf_margin_pct": "fy",
           "fcf_yield_pct": "fy", "pe": "fy", "ps": "fy", "roe_pct": "fy", "roa_pct": "fy",
           "revenue_growth_q_yoy_pct": "quarter", "revenue_q": "qtr", "operating_margin_ttm_pct": "ttm", "pe_ttm": "ttm", "roe_ttm_pct": "ttm",
           "pb": "mrq", "debt_to_equity": "mrq", "current_ratio": "mrq"}
# Withheld from a row whose latest quarter is stale (see screen): every figure of that quarter (and its
# year-ago companion) and the TTM figures built on it, which would otherwise pass for current.
QUARTER_FIGURES = ("revenue_q", "revenue_q_prev", "revenue_growth_q_yoy_pct", "ttm_through", "revenue_ttm", "net_income_ttm", "operating_margin_ttm_pct",
                   "roe_ttm_pct", "pe_ttm", "eps_diluted_ttm")


def _div(a, b):
    return a / b if a is not None and b not in (None, 0) else None


def _pct(a, b):
    v = _div(a, b)
    return v * 100 if v is not None else None


def _growth(now, before):
    return (now / before - 1) * 100 if now is not None and before not in (None, 0) and before > 0 else None


def _plausible_income(income, revenue, eps=None, shares=None, size=None):
    """Net income, rescaled or None when its scale is implausible. SEC frames serve each company's
    latest-filed fact, and for NetIncomeLoss that is often the proxy statement's pay-versus-performance
    table, tagged in the filer's presentation units (thousands or millions) as if they were dollars:
    a figure 1000x or 1e6x too small, or as large when the filer's scale is off the other way (B-047:
    RCMT's $16.3B on a $228M market cap). The frames API doesn't say which filing a fact came from, so
    judge on scale. Under 0.1% of revenue in size, it's dropped (a genuine near-breakeven year loses its
    meaningless P/E and growth). With no revenue to check against (banks, REITs, pre-revenue companies:
    B-005's guard let BANR's $195,382 through), or over twice revenue, it is checked by
    _income_by_scale against diluted EPS x shares and the company's `size`."""
    if income is not None and revenue and abs(income) < abs(revenue) / 1000:
        return None
    if revenue is None or (income is not None and abs(income) > 2 * abs(revenue)):
        return _income_by_scale(income, eps, shares, size)
    return income


def _income_by_scale(income, eps, shares, size):
    """Net income checked against the company's `size` (the larger of total assets and equity, in size)
    and diluted EPS x diluted weighted shares (the income EPS is computed on). A profit over the whole
    balance sheet, a loss over ten times it, or either under 0.1% of it, 1000x or 1e6x off EPS x shares,
    is rescaled; EPS x shares alone can't tell, as some filers tag shares in thousands (CYTK's $785M loss
    would shrink to $785K), and cash-burning companies often lose more than their assets. Then
    it's dropped when still under 0.001% or over 10x `size`: no real year earns or loses ten times a
    company's balance sheet. And it's made a loss when EPS x shares shows the same figure as one: a
    proxy table showing a net loss as a positive amount (PLRX's -$149M as +$149M; the other way round,
    it's usually EPS that lost its sign, so a loss stands)."""
    if income is None:
        return None
    if eps and shares and income:
        r = income / (eps * shares)
        scale = next((x for f in (1e3, 1e6) for x in (f, 1 / f) if x / 2 < abs(r) < 2 * x), None)
        if scale and size and ((income > size or abs(income) > 10 * size) if scale > 1 else abs(income) < size / 1000):
            income /= scale
        elif scale:
            scale = None
        if r < 0 and income > 0 and (scale or 0.8 < -r < 1.25):
            income = -income
    if size and not size / 1e5 <= abs(income) <= 10 * size:
        return None
    return income


def _common_income(income, eps, shares):
    """Net income on the same footing as diluted EPS: a full year whose income and EPS disagree in sign
    (B-200). A profit against a loss per share is real but isn't common shareholders' (LYV's redeemable
    NCI accretion, COHR's and HPE's preferred dividends, BILL's convertible adjustment): margins, ROE and
    growth take EPS x diluted weighted shares instead, the income EPS is computed on, scaled by 1000 or
    1e6 when shares are tagged in thousands or millions (the factor that brings it nearest the profit).
    No scaling may make the share count over 10 billion (FMCC's -0.02 x 3.2B is -$65M, not -$65B, however
    far it is from its $10.7B profit). Without shares, or a loss against a profit per share (usually one of
    the two lost its sign, and which can't be told), it's None."""
    if income is None or not eps or (income > 0) == (eps > 0):
        return income
    if income > 0 and shares:
        x = eps * shares
        return min((x * f for f in (1, 1e3, 1e6) if f == 1 or shares * f <= 1e10), key=lambda v: abs(math.log(-v / income)))
    return None


def attributable_income(net_income: dict[int, dict], profit_loss: dict[int, dict], nci: dict[int, dict],
                        eps_diluted: dict[int, dict] | None = None, diluted_shares: dict[int, dict] | None = None,
                        consolidated: set[int] | None = None) -> dict[int, float]:
    """Each company's net income attributable to the parent for one period, from its NetIncomeLoss,
    ProfitLoss (consolidated, NCI included) and NCI-share frames ({cik: {"val", "accn"}}). NetIncomeLoss
    is preferred, as on the statements, except when it came from another filing than ProfitLoss and is
    nearer ProfitLoss than ProfitLoss less the NCI share: a proxy's pay-versus-performance table tagging
    consolidated income as NetIncomeLoss, which SEC frames serve as the latest-filed fact (B-185:
    Cheniere's CY2025 frame is its DEF 14A's 6.79B, while its 10-K says 6.79B ProfitLoss - 1.46B NCI =
    5.33B). Then the parent's share is ProfitLoss less NCI. A company tagging only ProfitLoss gets it,
    less any NCI share.

    Except when the minority's units are in the share count (B-188): Restaurant Brands' NCI is the RBI
    partnership's units, exchangeable into common shares and counted in diluted EPS and market cap, so
    its P/E needs consolidated income. When diluted EPS x diluted weighted shares (the income diluted EPS
    is computed on) matches ProfitLoss, ProfitLoss is kept (QSR's CY2025: 2.35 x 457M = 1,074M against
    ProfitLoss 1,075M and 776M after NCI; Cheniere's: 24.13 x 220.3M = 5,316M against 6,794M and 5,330M).
    Where this period's EPS frames can't tell (eps_basis), the company's usual basis decides: `consolidated`,
    from build, holds those whose EPS shows ProfitLoss in more of the periods it uses than the parent's share
    (B-192: ESRT's matched ProfitLoss in one quarter, the others were a preferred dividend off both and fell
    to the parent's share, so its TTM mixed the two: 13.0M where its quarters add up to 1.5M).

    Last, a profit from another filing than diluted EPS, where EPS x diluted weighted shares is a loss, is
    replaced by that loss (B-195). EPS only comes from the reports, so the profit is a stray fact SEC frames
    served as the latest filed: a proxy table printing the net loss as a positive amount or another
    measure altogether (HLIT's CY2025 frame is its DEF 14A's +1.2M, its 10-K's EPS -0.38 x 114.2M = the
    statements' -43.3M; BYND, STEM, UPLD, MYSZ, GWAV likewise). A profit EPS's own filing shows (as the
    figure itself or as ProfitLoss, less any NCI share) stands, as on the statements: a loss per share can
    come from preferred dividends or redeemable NCI accretion (LYV, COHR); add_prices gives such a row no
    P/E. A loss where EPS shows a profit stands too."""
    consolidated, eps_diluted, diluted_shares = consolidated or set(), eps_diluted or {}, diluted_shares or {}
    basis = eps_basis(profit_loss, nci, eps_diluted, diluted_shares)
    out = {cik: f["val"] for cik, f in net_income.items() if f["val"] is not None}
    source = {cik: net_income[cik].get("accn") for cik in out}  # the filing each figure came from
    for cik, f in profit_loss.items():
        pl, share = f["val"], (nci.get(cik) or {}).get("val") or 0
        if pl is None:
            continue
        ni = net_income.get(cik)
        if cik not in out or (share and ni.get("accn") != f.get("accn") and abs(out[cik] - pl) < abs(share) / 2):
            out[cik] = pl if basis.get(cik, cik in consolidated) else pl - share
            source[cik] = f.get("accn")
    for cik, v in out.items():
        e, s = eps_diluted.get(cik) or {}, diluted_shares.get(cik) or {}
        if v > 0 and (e.get("val") or 0) < 0 and s.get("val") and e.get("accn") and source[cik] and e["accn"] != source[cik]:
            f = profit_loss.get(cik) or {}
            pl, share = f.get("val"), (nci.get(cik) or {}).get("val") or 0
            if f.get("accn") == e["accn"] and pl is not None and min(abs(v - pl), abs(v - pl + share)) <= abs(v) / 100:
                continue  # EPS's own filing shows the same profit (BILL's ProfitLoss, LYV's ProfitLoss less NCI)
            x = e["val"] * s["val"]
            # Shares tagged in thousands (ODYS: -1.07 x 15,900 = -17,013 against the proxy's 17.0M)
            out[cik] = next((x * f for f in (1e3, 1e6) if 0.8 < -x * f / v < 1.25), x)
    return out


def eps_basis(profit_loss: dict[int, dict], nci: dict[int, dict], eps_diluted: dict[int, dict],
              diluted_shares: dict[int, dict]) -> dict[int, bool]:
    """Which income diluted EPS is computed on in this period's frames, where they tell: True when diluted
    EPS x diluted weighted shares matches ProfitLoss (B-188: the minority's units are exchangeable into
    common and counted in the shares, so P/E needs consolidated income), False when it matches ProfitLoss
    less the NCI share (the parent's share, as usual)."""
    out = {}
    for cik, f in profit_loss.items():
        pl, share = f["val"], (nci.get(cik) or {}).get("val") or 0
        eps, shares = (eps_diluted.get(cik) or {}).get("val"), (diluted_shares.get(cik) or {}).get("val")
        if pl is None or not share or eps is None or not shares:
            continue
        # Within a tenth of the NCI share, and only when EPS's cent rounding can tell them apart
        # (a 2M NCI at 500M shares can't): looser, preferred dividends and rounding flip ~80 companies.
        err, tol = max(abs(eps * shares - pl), 0.005 * shares), abs(share) / 10
        if err < tol:
            out[cik] = True
        elif max(abs(eps * shares - (pl - share)), 0.005 * shares) < tol:
            out[cik] = False
    return out


def _quarter_label(period: str) -> str:
    """"CY2026Q3" -> "Q3 2026"."""
    return f"{period[6:]} {period[2:6]}"


def _quarter_end(period: str) -> str:
    """"CY2026Q3" -> "2026-09-30", for a fact whose frame row carries no end date."""
    y, q = int(period[2:6]), int(period[7:])
    return (date(y + q // 4, q % 4 * 3 + 1, 1) - timedelta(days=1)).isoformat()


def _closing_quarter(fy_end: str | None, fiscal_year: int) -> tuple[int, int]:
    """The calendar quarter a fiscal year's last quarter is aligned to: the one whose end is nearest the
    fiscal year's end (a year to 1 Feb closes in Q4, one to 28 Feb in Q1, one to 27 Jun in Q2)."""
    if not fy_end:
        return fiscal_year, 4
    d = date.fromisoformat(fy_end)
    ends = [(y, q, date(y, 3 * q, 30 if q in (2, 3) else 31)) for y in (d.year - 1, d.year) for q in (1, 2, 3, 4)]
    y, q, _ = min(ends, key=lambda e: abs((e[2] - d).days))
    return y, q


def _quarter_index(period: str) -> int:
    """"CY2026Q3" -> a running quarter number (year * 4 + quarter - 1), so quarters subtract."""
    return int(period[2:6]) * 4 + int(period[7:]) - 1


def _period(index: int) -> str:
    """A running quarter number (year * 4 + quarter - 1) -> "CY2026Q3"."""
    return f"CY{index // 4}Q{index % 4 + 1}"


def full_year(start: str | None, end: str | None) -> bool:
    """A fiscal year's fact spans 330-380 days (52/53-week years included); anything else is a mis-tag."""
    return bool(start and end) and 330 <= (date.fromisoformat(end) - date.fromisoformat(start)).days <= 380


def misdated(fact: dict, today: date) -> bool:
    """A fact for a period that hasn't ended, now or when it was filed (the year is in its accession number):
    a mistyped date, which would make it the company's latest (B-274: a May 2026 filing has an equity for 31
    December 2026, which from January is no longer in the future)."""
    end, accn = fact.get("end") or "", fact.get("accn") or ""
    filed_in = accn[11:13] if len(accn) == 20 else ""
    return end > today.isoformat() or (filed_in.isdigit() and end[2:] == f"{filed_in}-12-31")


def awaiting_year(newer: dict[int, str], older: dict[int, str], today: date) -> set[int]:
    """The companies to show on the older of two calendar-aligned years (B-279: in January hardly anyone has
    reported last year, and the universe fell to a tenth). `newer`, `older`: {cik: the year's end}. They have
    no figure for the newer one yet, or one that isn't the fiscal year after the older (Amazon's 10-Qs give
    the twelve months to September, which would then be compared with the year to December). Only until
    STALE_YEAR_DAYS after the older year's end, when the next 10-K is overdue: past that, a company without
    one has stopped reporting, as before."""
    return {cik for cik, end in older.items() if (today - date.fromisoformat(end)).days <= STALE_YEAR_DAYS
            and not full_year(end, newer.get(cik))}


def _follows(ends: set[str], older: set[str]) -> bool:
    """Whether a fiscal year ending on one of `ends` comes right after one ending on one of `older`."""
    return any(full_year(a, b) for a in older for b in ends)


def years_skipping_a_frame(now: dict[int, set[str]], before: dict[int, set[str]], earlier: dict[int, set[str]]) -> set[int]:
    """The companies whose previous fiscal year is two calendar-aligned years back, not one (B-316): SEC files a
    year ending around 1 July under either calendar year, so Seagate's to 27 June 2025 is in CY2024, its next, to
    3 July 2026, in CY2026, and CY2025 has none. `now`, `before`, `earlier`: {cik: the ends its figures have}
    in a calendar-aligned year and the two before it."""
    return {cik for cik, ends in now.items()
            if _follows(ends, earlier.get(cik, set())) and not _follows(ends, before.get(cik, set()))}


def year_earlier(prior: dict[int, float], before: dict[int, set[str]], now: dict[int, set[str]]) -> dict[int, float]:
    """`prior` without the companies whose year before ended anything but a year earlier, as after a change of
    fiscal year (SPHR's year to June 2024 beside 2025), or when two of their years share a frame and the older
    one isn't served: no growth rather than a longer stretch's (B-316). `before`, `now`: {cik: the two years' ends}."""
    return {cik: v for cik, v in prior.items()
            if not before.get(cik) or not now.get(cik) or _follows(now[cik], before[cik])}


def rest_of_year_eps(total: float, total_shares: float | None,
                     parts: list[tuple[float, float | None]]) -> tuple[float, float | None]:
    """Diluted EPS summed over a fiscal year's quarters other than `parts` [(EPS, diluted shares)], and
    their share count: their net income (the year's less the parts') over their weighted shares (four
    times the year's less the parts'), as the stock page derives a fiscal Q4 (B-199). The plain
    difference of the EPS is wrong when the share count moves within the year (BYND's rose sixfold in
    Q4 2025 and turned a Q4 loss into a profit), but it stands, with no share count, when counts are
    missing, too far apart to be on one footing (shares tagged in thousands), or leave the rest under
    half the smallest of them (a year's count that isn't the quarters' weighted average)."""
    k = 4 - len(parts)
    counts = [s for _, s in parts]
    plain = total - sum(e for e, _ in parts), None
    if k <= 0 or not total_shares or not all(counts):
        return plain
    low, high = min([total_shares, *counts]), max([total_shares, *counts])
    shares = (4 * total_shares - sum(counts)) / k
    if high > 100 * low or shares < low / 2:
        return plain
    return (total * total_shares - sum(e * s for e, s in parts)) / shares, shares


def derive_fiscal_q4(frames: dict[str, dict[str, dict[int, float]]], annual: dict[int, dict[str, dict[int, float]]],
                     spans: dict[int, dict[int, tuple[str, str]]], targets: set[str],
                     ends: dict[str, dict[int, str]] | None = None,
                     shares: dict[str, dict[int, float]] | None = None) -> dict[str, dict[int, str]]:
    """Fill in the fiscal fourth quarters SEC frames lack. Most companies file Q4 only inside the 10-K's
    full year, so a fiscal year ending in August-October leaves no frame for its calendar-aligned closing
    quarter (Apple's FY2026 to 26 Sep: CY2026Q3 is empty) and the latest quarter looks months old.
    Q4 = FY less the year's other three quarters, all four from the same frames (`annual`: {FY: {concept:
    {cik: value}}}, aligned like the quarterly ones), so no per-company facts are fetched. Only for a
    full year (`spans`: {FY: {cik: (start, end)}} of its revenue fact) whose three quarters are all there,
    end inside it on distinct dates (`ends`: revenue fact end dates; Costco's 16-week quarter leaves two
    fiscal quarters in one calendar frame and none in the next, so it gets no Q4), and never a negative
    quarter out of a positive year and quarters (B-178: a mis-tagged year). Fills `frames` in place for
    the closing quarters in `targets`; returns {period: {cik: fiscal year end}} of the revenue ones.
    `shares`: {period: {cik: weighted diluted shares}}; with the year's (`annual`'s "diluted_shares"),
    Q4's diluted EPS is weighted by them (rest_of_year_eps) and Q4's count is filled in too."""
    ends, shares = ends or {}, shares if shares is not None else {}
    derived: dict[str, dict[int, str]] = {}
    for fy, by_concept in annual.items():
        for cik, (start, end) in spans.get(fy, {}).items():
            if not full_year(start, end):
                continue
            cy, cq = _closing_quarter(end, fy)
            i = cy * 4 + cq - 1
            closing, *rest = [_period(i - j) for j in range(4)]
            if closing not in targets:
                continue
            q_ends = [ends.get(p, {}).get(cik) for p in rest]
            if any(q_ends) and (len(set(q_ends)) < 3 or not all(e and start < e < end for e in q_ends)):
                continue
            for concept, f in frames.items():
                total = by_concept.get(concept, {}).get(cik)
                quarters = [f.get(p, {}).get(cik) for p in rest]
                if total is None or cik in f.get(closing, {}) or any(v is None for v in quarters):
                    continue
                if concept == "eps_diluted":
                    year_shares = by_concept.get("diluted_shares", {}).get(cik)
                    counts = [shares.get(p, {}).get(cik) for p in rest]
                    q4, q4_shares = rest_of_year_eps(total, year_shares, list(zip(quarters, counts, strict=True)))
                    if q4_shares is not None and cik not in shares.get(closing, {}):
                        shares.setdefault(closing, {})[cik] = q4_shares
                else:
                    q4 = total - sum(quarters)
                if q4 < 0 and total > 0 and all(v > 0 for v in quarters):
                    continue
                f.setdefault(closing, {})[cik] = q4
                if concept == "revenue":
                    derived.setdefault(closing, {})[cik] = end
    return derived


def pick_revenue(total: dict[str, dict[int, dict]], contract: dict[str, dict[int, dict]], sums: dict[str, dict[int, list[tuple[str, float]]]],
                 years: list[str], quarters: list[str], needed: list[str],
                 ) -> tuple[dict[str, dict[int, dict]], dict[str, dict[int, dict]], dict[str, dict[int, str]]]:
    """Revenue facts per period from the `Revenues` and contract revenue frames ({period: {cik: fact}}), by
    the statements' rules (revenue_is_partial, total_first), so both surfaces show one figure (B-265: the
    larger of the two took LNG's contract revenue for one quarter of its TTM). `years` and `quarters` name
    the periods (years oldest first; the last may not have closed); `needed` are the quarters growth and
    TTM may use; `sums`: {period: {cik: [(profit tag, costs + profit)]}}.
    Returns the facts; the years' facts on the quarters' tag for the companies whose years come from the
    other one (SRE), as TTM adds quarters to a year; and the fiscal fourth quarters derived within one tag,
    as derive_fiscal_q4 returns them."""
    both = set().union(*(f.keys() for f in total.values())) & set().union(*(f.keys() for f in contract.values()))
    # Each tag's fiscal fourth quarters first, from its own facts, so a tag isn't found lacking one.
    tags, derived = [], []
    for by_period in (total, contract):
        facts = {p: {cik: f for cik, f in by_period.get(p, {}).items() if f["val"] is not None} for p in (*years, *quarters)}
        mine = {p: {cik: f for cik, f in facts[p].items() if cik in both} for p in facts}
        vals = {p: {cik: f["val"] for cik, f in mine[p].items()} for p in mine}
        spans = {int(y[2:]): {cik: (f.get("start"), f.get("end")) for cik, f in mine[y].items()} for y in years}
        q4 = derive_fiscal_q4({"revenue": (q := {p: vals[p] for p in quarters})}, {int(y[2:]): {"revenue": vals[y]} for y in years},
                              spans, set(needed), {p: {cik: f["end"] for cik, f in mine[p].items() if f.get("end")} for p in quarters})
        for p, by_cik in q4.items():
            for cik, end in by_cik.items():
                facts[p][cik] = {"val": q[p][cik], "end": end, "start": None, "accn": None}
        tags.append(facts)
        derived.append(q4)
    total, contract = tags
    partial, contract_years, contract_quarters = set(), set(), set()

    def reads(cik: int) -> list[str]:
        """The latest quarter, the quarters since the newest closed year and the same a year before, and
        that year: what growth and TTM take from (as latest_quarters)."""
        has = lambda p: total[p].get(cik) or contract[p].get(cik)  # noqa: E731
        latest = next((_quarter_index(p) for p in sorted(needed, key=_quarter_index, reverse=True) if has(p)), None)
        fy = next((y for y in reversed(years) if has(y)), None)
        if latest is None or fy is None:
            return [p for p in (*needed, fy) if p]
        y, q = _closing_quarter(has(fy).get("end"), int(fy[2:]))
        since = {latest, *range(y * 4 + q, latest + 1)}
        return [fy, *(p for i in since for p in (_period(i), _period(i - 4)) if p in total)]

    for cik in both:
        pairs = [(a["val"], b["val"], a.get("accn") is not None and a.get("accn") == b.get("accn"), sums.get(p, {}).get(cik, []))
                 for p in (*years, *quarters) if (a := total[p].get(cik)) and (b := contract[p].get(cik))]
        if revenue_is_partial(pairs):
            partial.add(cik)
            continue
        for periods, into in ((years[:2], contract_years), (reads(cik), contract_quarters)):
            if not total_first({p for p in periods if cik in total[p]}, {p for p in periods if cik in contract[p]}):
                into.add(cik)
    whole = {p: {cik: f for cik, f in total[p].items() if cik not in partial} for p in total}

    def merged(p: str, contract_first: set[int]) -> dict[int, dict]:
        return contract[p] | whole[p] | {cik: contract[p][cik] for cik in contract_first & contract[p].keys()}

    out = {y: merged(y, contract_years) for y in years} | {p: merged(p, contract_quarters) for p in quarters}
    as_quarters = {y: {cik: f for cik, f in merged(y, contract_quarters).items() if cik in both and f is not out[y][cik]} for y in years}
    q4_ends: dict[str, dict[int, str]] = {}
    for facts, q4 in zip(tags, derived, strict=True):
        for p, by_cik in q4.items():
            q4_ends.setdefault(p, {}).update({cik: end for cik, end in by_cik.items() if out[p].get(cik) is facts[p][cik]})
    return out, as_quarters, q4_ends


def latest_quarters(frames: dict[str, dict[str, dict[int, float]]], periods: list[str], fiscal_year: int,
                    fy_end: dict[int, str] | None = None, ends: dict[str, dict[int, str]] | None = None,
                    next_year: dict[str, dict[int, float]] | None = None, next_fy_end: dict[int, str] | None = None,
                    derived: dict[str, dict[int, str]] | None = None,
                    shares: dict[str, dict[int, float]] | None = None, aged: list[str] | None = None) -> dict[int, dict]:
    """Each company's latest quarter and what its TTM flows add to the fiscal year. `frames`:
    {concept: {"CY2026Q3": {cik: value}}} for the quarters in `periods` (newest first, calendar-aligned
    like the annual frames) and the same quarters a year earlier. The latest quarter is the newest one
    with revenue. TTM to it is the fiscal year plus the quarters since the year closed minus the same
    quarters a year before, every one of them needed (so at most len(periods) of them); when the latest
    quarter closes the year, it is the year itself. The year is added in build_rows, once it is checked.
    `revenue_q_max` (the largest quarter of the fiscal year) and `revenue_q_max_ttm` (of the TTM window)
    are floors for the year and the TTM revenue. `ends`: {period: {cik: the revenue fact's end date}},
    so `end` is the company's own quarter end (a fiscal quarter can end weeks off the calendar one).
    `next_year`/`next_fy_end`: the following fiscal year's flows and end, for the companies whose year
    after `fiscal_year` has closed by their latest quarter; TTM is anchored on it instead (`ttm_base`,
    else Microsoft's year to June 2025 is five quarters behind September 2026). `derived`: the quarters
    derive_fiscal_q4 filled in, flagged on the row. `shares` ({period: {cik: diluted shares}}): diluted
    EPS's TTM is also given as the quarters since the year (`eps_diluted_now`) and the ones a year
    before with their share counts (`eps_diluted_then`), for build_rows to weight (rest_of_year_eps).
    `aged`: the quarters before `periods`, newest first, for the companies with none of them. By then they
    are always stale, so they only name the latest quarter (`aged` on the row) and give no TTM (B-282)."""
    rev, fy_end, ends, shares = frames.get("revenue", {}), fy_end or {}, ends or {}, shares or {}
    next_year, next_fy_end, derived = next_year or {}, next_fy_end or {}, derived or {}
    out: dict[int, dict] = {}
    known = [*periods, *(aged or [])]
    for cik in set().union(*(rev.get(p, {}).keys() for p in known)):
        period = next(p for p in known if cik in rev.get(p, {}))
        y, q = int(period[2:6]), int(period[7:])
        row = {"period": period, "end": ends.get(period, {}).get(cik) or _quarter_end(period),
               "revenue": rev[period][cik], "revenue_prev": rev.get(f"CY{y - 1}Q{q}", {}).get(cik),
               "derived": cik in derived.get(period, {}), "aged": period not in periods}
        cy, cq = _closing_quarter(fy_end.get(cik), fiscal_year)
        if cik in next_fy_end:
            ny, nq = _closing_quarter(next_fy_end[cik], fiscal_year + 1)
            if ny * 4 + nq <= y * 4 + q:
                cy, cq = ny, nq
                row["ttm_base"] = {k: next_year.get(k, {}).get(cik) for k in (*QUARTERLY, "diluted_shares")}
        since = (y * 4 + q) - (cy * 4 + cq)  # quarters reported since the fiscal year closed
        in_year = [v for p, by_cik in rev.items() if p.startswith(f"CY{fiscal_year}Q") and (v := by_cik.get(cik)) is not None]
        if in_year:
            row["revenue_q_max"] = max(in_year)
        row["revenue_q_max_ttm"] = rev[period][cik]
        if 0 <= since <= len(periods) and not row["aged"]:
            span = [(y * 4 + q - 1 - j) for j in range(since)]  # quarter indices, newest first
            span = [(f"CY{i // 4}Q{i % 4 + 1}", f"CY{i // 4 - 1}Q{i % 4 + 1}") for i in span]
            for concept in QUARTERLY:
                f = frames.get(concept, {})
                vals = [(f.get(now, {}).get(cik), f.get(then, {}).get(cik)) for now, then in span]
                if all(a is not None and b is not None for a, b in vals):
                    row[f"{concept}_delta"] = sum(a - b for a, b in vals)
                    if concept == "eps_diluted":
                        row["eps_diluted_now"] = sum(a for a, _ in vals)
                        row["eps_diluted_then"] = [(b, shares.get(then, {}).get(cik)) for (_, b), (_, then) in zip(vals, span, strict=True)]
                    if concept == "revenue" and vals:
                        row["revenue_q_max_ttm"] = max(a for a, _ in vals)
        out[cik] = row
    return out


def crowded_quarters(spans: dict[str, dict[int, tuple[str | None, str | None]]], revenue: dict[str, dict[int, float]]) -> set[int]:
    """The companies on 12-week quarters whose frames have a hole between their first and last quarter.
    SEC files each fact under the calendar quarter it is nearest, one per company, so when two fiscal
    quarters are nearest the same one, only the later-filed is served and the calendar quarter beside it is
    empty: Kroger's 16-week Q1 fills CY2026Q2 and its Q3 displaces its Q2 in CY2026Q3. `spans`: {period:
    {cik: (start, end)}} of the revenue facts; `revenue`: {period: {cik: value}}, derived quarters included."""
    days: dict[int, list[int]] = {}
    for by_cik in spans.values():
        for cik, (start, end) in by_cik.items():
            if start and end:
                days.setdefault(cik, []).append((date.fromisoformat(end) - date.fromisoformat(start)).days)
    out = set()
    for cik, got in days.items():
        if 2 * sum(d in TWELVE_WEEK_DAYS for d in got) >= len(got):
            held = [_quarter_index(p) for p, by_cik in revenue.items() if cik in by_cik]
            if len(held) <= max(held) - min(held):
                out.add(cik)
    return out


def build_rows(tickers: list[dict], annual: dict[str, dict[int, float]], prior: dict[str, dict[int, float]],
               instant: dict[str, dict[int, float]], quarters: dict[int, dict] | None = None,
               fiscal_year: int | None = None, fy_end: dict[int, str] | None = None, older: set[int] | None = None) -> list[dict]:
    """One row per company (its first-listed ticker) with any annual figure. Prices come later.
    `quarters` comes from latest_quarters; `fy_end` is the end date of each company's fiscal year; `older`
    are the companies whose figures are for the year before `fiscal_year` (awaiting_year)."""
    quarters, fy_end = quarters or {}, fy_end or {}
    seen: set[int] = set()
    rows = []
    for t in tickers:
        cik = t["cik"]
        if cik in seen:
            continue
        seen.add(cik)
        a = {k: v.get(cik) for k, v in annual.items()}
        if a.get("revenue") is None and a.get("net_income") is None:
            continue
        p = {k: v.get(cik) for k, v in prior.items()}
        i = {k: v.get(cik) for k, v in instant.items()}
        size = max((abs(v) for v in (i.get("assets"), i.get("equity")) if v), default=None)
        a["net_income"] = _plausible_income(a.get("net_income"), a.get("revenue"), a.get("eps_diluted"), a.get("diluted_shares"), size)
        p["net_income"] = _plausible_income(p.get("net_income"), p.get("revenue") or a.get("revenue"),
                                            p.get("eps_diluted"), p.get("diluted_shares"), size)
        # The years' net income on EPS's footing for the row; TTM adds quarters to the year as filed
        ni = _common_income(a["net_income"], a.get("eps_diluted"), a.get("diluted_shares"))
        p["net_income"] = _common_income(p["net_income"], p.get("eps_diluted"), p.get("diluted_shares"))
        # No capex read is no FCF, not operating cash flow as FCF (B-262: PNW's 15% FCF yield on negative FCF)
        fcf = a["cfo"] - a["capex"] if a.get("cfo") is not None and a.get("capex") is not None else None
        rev = a.get("revenue")
        # Profit more than twice revenue (mark-to-market gains, a mis-tagged revenue line): margins
        # and revenue multiples would mislead, so leave them out for this company.
        odd = rev is not None and a.get("net_income") is not None and abs(a["net_income"]) > 2 * abs(rev)
        lq = quarters.get(cik, {})
        # A year smaller than one of its quarters is a mis-tagged fact (FIX's Q1 2026 10-Q tagged
        # Q1 2025's revenue, operating income and gross profit as calendar 2025's, and SEC's frame
        # serves it); the lines filed with it go too.
        if rev is not None and lq.get("revenue_q_max") is not None and rev < lq["revenue_q_max"]:
            odd = True
        if odd:
            a = a | {"revenue": None, "gross_profit": None, "operating_income": None}
        base = lq.get("ttm_base", a)  # the newest closed fiscal year
        if base is a and not odd and "ttm_base_revenue" in lq:  # on the quarters' revenue tag (pick_revenue)
            base = a | {"revenue": lq["ttm_base_revenue"]}
        ttm = {k: base[k] + lq[f"{k}_delta"] if base.get(k) is not None and f"{k}_delta" in lq else None for k in QUARTERLY}
        if ttm["eps_diluted"] is not None and "eps_diluted_then" in lq:  # the year's other quarters weighted by shares
            rest, _ = rest_of_year_eps(base["eps_diluted"], base.get("diluted_shares"), lq["eps_diluted_then"])
            ttm["eps_diluted"] = lq["eps_diluted_now"] + rest
        ttm = lq.get("ttm", ttm)  # from the company's own facts (_fill_ttm)
        ttm["net_income"] = _plausible_income(ttm["net_income"], ttm["revenue"], ttm["eps_diluted"], a.get("diluted_shares"), size)
        # and follows when the year had a profit against a loss per share too (LYV's NCI accretion runs on).
        # TTM EPS alone is too noisy to decide (summed and derived quarters, splits).
        if (a.get("net_income") or 0) > 0 and (a.get("eps_diluted") or 0) < 0 and (ttm["net_income"] or 0) > 0:
            ttm["net_income"] = _common_income(ttm["net_income"], ttm["eps_diluted"], a.get("diluted_shares"))
        if ttm["revenue"] is not None and ttm["revenue"] < (lq.get("revenue_q_max_ttm") or 0):
            odd = True  # twelve months can't be less than one of their quarters: tags mixed across periods
            ttm = dict.fromkeys(QUARTERLY)
        if ttm["revenue"] is not None and ttm["revenue"] <= 0:  # tags mixed across periods
            ttm = dict.fromkeys(QUARTERLY)
        rows.append({
            "symbol": t["ticker"], "name": t["name"], "cik": cik,
            "revenue": a.get("revenue"), "revenue_prev": p.get("revenue"), "revenue_unreliable": odd,
            "revenue_growth_pct": _growth(a.get("revenue"), p.get("revenue")),
            "net_income": ni, "net_income_prev": p.get("net_income"), "eps_diluted": a.get("eps_diluted"),
            "earnings_growth_pct": _growth(ni, p.get("net_income")),
            "gross_margin_pct": _pct(a.get("gross_profit"), a.get("revenue")),
            "operating_margin_pct": _pct(a.get("operating_income"), a.get("revenue")),
            "net_margin_pct": _pct(ni, a.get("revenue")),
            "fcf": fcf, "fcf_margin_pct": _pct(fcf, a.get("revenue")),
            "roe_pct": _pct(ni, i.get("equity")) if (i.get("equity") or 0) > 0 else None,
            "roa_pct": _pct(ni, i.get("assets")),
            "debt_to_equity": _div(i.get("liabilities"), i.get("equity")) if (i.get("equity") or 0) > 0 else None,
            "current_ratio": _div(i.get("current_assets"), i.get("current_liabilities")),
            "equity": i.get("equity"), "cash": i.get("cash"),
            "fiscal_year": fiscal_year - 1 if older and cik in older else fiscal_year, "fiscal_year_end": fy_end.get(cik),
            "latest_quarter": _quarter_label(lq["period"]) if lq else None, "quarter_end": lq.get("end"),
            "quarter_derived": bool(lq.get("derived")),
            "revenue_q": lq.get("revenue"), "revenue_q_prev": lq.get("revenue_prev"),
            "revenue_growth_q_yoy_pct": _growth(lq.get("revenue"), lq.get("revenue_prev")),
            "ttm_through": _quarter_label(lq["period"]) if any(ttm[k] is not None for k in ("revenue", "operating_income", "net_income")) else None,
            "revenue_ttm": ttm["revenue"], "net_income_ttm": ttm["net_income"], "eps_diluted_ttm": ttm["eps_diluted"],
            "operating_margin_ttm_pct": _pct(ttm["operating_income"], ttm["revenue"]),
            "roe_ttm_pct": _pct(ttm["net_income"], i.get("equity")) if (i.get("equity") or 0) > 0 else None,
        })
    return rows


def kept_quotes(rows: list[dict], priced_at: str | None) -> dict[str, dict]:
    """{symbol: quote} for add_prices from rows that already have a price, for when Yahoo doesn't answer.
    `price_at` is when that price was fetched."""
    return {r["symbol"]: {k: r.get(k) for k in ("price", "market_cap", "market_cap_source", "exchange", "otc", "quote_type")}
            | {"price_at": r.get("price_at") or priced_at} for r in rows if r.get("price") is not None}


def add_prices(rows: list[dict], quotes: dict[str, dict], sec_shares: dict[str, float] | None = None) -> list[dict]:
    """Price, market cap, exchange and the valuation ratios that need them. `sec_shares` are the shares
    outstanding of the companies Yahoo gives no market cap for (ScreenerService._shares_yahoo_lacks).
    A row whose price is an earlier one (kept_quotes) has `price_at`."""
    out = []
    for r in rows:
        q = quotes.get(r["symbol"]) or {}
        mcap, source = q.get("market_cap"), q.get("market_cap_source") or "yahoo"
        if mcap is None and q.get("price") and r["symbol"] in (sec_shares or {}):
            mcap, source = q["price"] * sec_shares[r["symbol"]], "sec shares x price"
        # No P/E on a loss per share either (B-192: ESRT's -0.01 TTM diluted EPS; B-195: LYV's profit
        # is the parent's, but redeemable NCI accretion leaves common shareholders a loss)
        pe = _div(mcap, r["net_income"]) if (r.get("net_income") or 0) > 0 \
            and (r.get("eps_diluted") is None or r["eps_diluted"] > 0) else None
        pe_ttm = _div(mcap, r.get("net_income_ttm")) if (r.get("net_income_ttm") or 0) > 0 \
            and (r.get("eps_diluted_ttm") is None or r["eps_diluted_ttm"] > 0) else None
        # Without revenue, a profit above the whole market cap is a mis-scaled figure build_rows couldn't
        # prove wrong (B-047: ENLV's $1.2B, EPS to match, on a $2M company) or a one-off gain; a P/E
        # under 1 misleads either way, and topped every P/E sort.
        pe = None if pe is not None and pe < 1 and r.get("revenue") is None else pe
        pe_ttm = None if pe_ttm is not None and pe_ttm < 1 and r.get("revenue_ttm") is None else pe_ttm
        r = r | {"price": q.get("price"), "market_cap": mcap,
                 "market_cap_source": source if mcap is not None else None, "exchange": q.get("exchange"),
                 "otc": q["otc"] if "otc" in q else q.get("exchange_code") in OTC_CODES, "quote_type": q.get("quote_type"),
                 "pe": pe, "pe_ttm": pe_ttm,
                 "ps": _div(mcap, r["revenue"]) if (r.get("revenue") or 0) > 0 else None,
                 "pb": _div(mcap, r["equity"]) if (r.get("equity") or 0) > 0 else None,
                 "fcf_yield_pct": _pct(r.get("fcf"), mcap)}
        r.pop("price_at", None)
        if q.get("price_at"):
            r["price_at"] = q["price_at"]
        out.append(r)
    return out


def with_staleness(row: dict, today: date) -> dict:
    """`quarter_stale` once the latest quarter ended more than STALE_QUARTER_DAYS ago: a newer 10-Q is due
    but SEC's XBRL frames lack it (they can lag a filing by months: D's Q2 and Q3 2026 10-Qs, filed in
    July and October, were still missing in November). Its latest-quarter and TTM figures are withheld
    so they neither pass a filter nor read as current; `latest_quarter` and `quarter_end` say why."""
    end = row.get("quarter_end")
    stale = end is not None and (today - date.fromisoformat(end)).days > STALE_QUARTER_DAYS
    return row | {"quarter_stale": stale} | (dict.fromkeys(QUARTER_FIGURES) if stale else {})


def universe_symbol(raw: str) -> str:
    """The universe keeps SEC's dash form for share classes (BRK-B), so BRK.B and BRK/B find it too."""
    return raw.strip().upper().replace(".", "-").replace("/", "-")


def screen(rows: list[dict], filters: dict[str, list], sort: str = "market_cap", descending: bool = True,
           limit: int = 100, include_otc: bool = False, today: date | None = None, offset: int = 0,
           symbols: list[str] | None = None) -> dict:
    """`filters`: {field: [min, max]} (either bound may be null). Rows missing a filtered field drop out,
    as do a stale quarter's figures (see with_staleness). `excluded_no_ttm` counts the rows dropped only
    for a quarter or TTM figure they lack because their latest quarter is stale or they have no TTM, so a
    screen says how much of the universe it can't see. `symbols` keeps only those companies (dot or dash
    share classes); `symbols_not_matched` lists the ones that didn't come back. Rows are the page
    [offset, offset + limit) of the sorted matches; `truncated` says more matches lie beyond it."""
    unknown = [f for f in [*filters, sort] if f not in FIELDS]
    if unknown:
        raise ValueError(f"Unknown fields: {', '.join(unknown)}")
    today = today or datetime.now(UTC).date()
    wanted = {universe_symbol(s) for s in symbols if s.strip()} if symbols else None
    hits, no_ttm = [], 0
    for r in rows:
        if wanted is not None and r["symbol"] not in wanted:
            continue
        r = with_staleness(r, today)
        if not include_otc and r.get("otc"):
            continue
        if r.get("quote_type") not in (None, "EQUITY"):
            continue
        fails = [f for f, (lo, hi) in filters.items()
                 if (v := r.get(f)) is None or (lo is not None and v < lo) or (hi is not None and v > hi)]
        if not fails:
            hits.append(r)
        elif (r["quarter_stale"] or r.get("ttm_through") is None) and all(f in QUARTER_FIGURES and r.get(f) is None for f in fails):
            no_ttm += 1
    hits.sort(key=lambda r: (r.get(sort) is None, -(r.get(sort) or 0) if descending else (r.get(sort) or 0)))
    offset, limit = max(offset, 0), max(limit, 0)
    page = hits[offset:offset + limit]
    out = {"matches": len(hits), "excluded_no_ttm": no_ttm, "offset": offset, "limit": limit,
           "truncated": offset > 0 or offset + len(page) < len(hits), "rows": page}
    if wanted is not None:
        out["symbols_not_matched"] = sorted(wanted - {r["symbol"] for r in hits})
    return out


class ScreenerService:
    """Builds and caches the universe (JSON under the cache dir); `screen` filters it."""

    def __init__(self, cache_dir: Path, sec, yahoo, directory=None):
        self.path = cache_dir / "screener_universe.json"
        self.sec, self.yahoo = sec, yahoo
        self.directory = directory  # FinnhubProvider (symbol_directory) or None
        self._mem: dict | None = None

    def load(self) -> dict | None:
        if self._mem is None and self.path.exists():
            self._mem = json.loads(self.path.read_text())
        return self._mem

    def largest(self, n: int) -> list[str]:
        """The n largest listed (not OTC) operating companies by market cap, largest first."""
        u = self.load()
        if not u:
            return []
        rows = [r for r in u["rows"] if r.get("market_cap") and not r.get("otc") and r.get("quote_type") == "EQUITY"]
        return [r["symbol"] for r in sorted(rows, key=lambda r: -r["market_cap"])[:n]]

    def largest_unpriced(self, n: int) -> int:
        """About how many of the n largest companies `largest` leaves out because their quotes failed and
        there's no earlier price. Their size isn't known, so they count by their place in SEC's list, which
        runs from the largest company down."""
        u = self.load()
        failed = set((u or {}).get("prices_failed", []))
        if not failed:
            return 0
        seen = unpriced = 0
        for r in u["rows"]:
            unknown = r["symbol"] in failed and r.get("price") is None
            unpriced += unknown
            seen += unknown or bool(r.get("market_cap") and not r.get("otc") and r.get("quote_type") == "EQUITY")
            if seen == n:
                break
        return unpriced

    def prices_due(self) -> bool:
        """Whether to fetch prices again: they are old, or the last refresh lost some and that's a while ago."""
        u = self.load() or {}
        age = time.time() - u.get("prices_ts", 0)
        return age > (PRICES_RETRY_S if u.get("prices_failed") else PRICES_MAX_AGE_S)

    def status(self) -> dict:
        """`built` once prices have been fetched too: until then every market-cap screen has 0 matches (B-272).
        `prices_not_current` counts the companies whose quotes failed at the last refresh, `prices_missing`
        those of them with no earlier price either; `prices_stale` while there are any."""
        u = self.load()
        if not u or "prices_ts" not in u:
            return {"built": False}
        failed = set(u.get("prices_failed", []))
        return {"built": True, "fundamentals_at": u["fundamentals_at"], "prices_at": u.get("prices_at"),
                "fiscal_year": u["fiscal_year"], "fiscal_years": u.get("fiscal_years", [u["fiscal_year"]]), "companies": len(u["rows"]),
                "stale": u.get("version") != UNIVERSE_VERSION or time.time() - u["fundamentals_ts"] > FUNDAMENTALS_MAX_AGE_S,
                "prices_stale": bool(failed) or time.time() - u["prices_ts"] > PRICES_MAX_AGE_S,
                "prices_not_current": len(failed),
                "prices_missing": sum(r["symbol"] in failed and r.get("price") is None for r in u["rows"]) if failed else 0,
                "skipped_frames": u.get("skipped_frames", [])}

    def build(self, progress: Callable[[str], None] = lambda _: None, today: date | None = None) -> dict:
        """Fetch frames (about 305 SEC requests, 20 more until October for the year
        before or for companies whose years skip a frame, each cached a week) and prices; save the universe."""
        today = today or datetime.now(UTC).date()
        year = today.year - 1  # the latest calendar year companies can have reported in full
        # SEC's year before ends by June, so from mid-October no company can still be waiting on last year's report
        base_years = [y for y in (year, year - 1) if y == year or (today - date(year, 6, 30)).days <= STALE_YEAR_DAYS]
        progress("SEC ticker map")
        tickers = self.sec.company_tickers()

        fetched: set[tuple[str, str]] = set()
        skipped: list[str] = []
        empty: set[tuple[str, str]] = set()  # not cached by the provider, so not asked for again

        def served(concept: str, unit: str, period: str) -> dict[int, dict]:
            """A frame, or none when SEC fails on it (B-257: a 429 on one concept aborted the whole build);
            the figures it would add are missing for that period, as for companies that didn't tag it.
            Mistyped dates are dropped (misdated)."""
            if (concept, period) in empty:
                return {}
            fetched.add((concept, period))
            try:
                got = self.sec.frame(concept, unit, period)
            except ProviderError as e:
                log.warning("screener frame %s %s skipped: %s", concept, period, e)
                skipped.append(f"{concept} {period}")
                got = {}
            if not got:
                empty.add((concept, period))
            return {cik: f for cik, f in got.items() if not misdated(f, today)}

        def ends_in(*facts: dict[int, dict]) -> dict[int, set[str]]:
            out: dict[int, set[str]] = {}
            for by_cik in facts:
                for cik, f in by_cik.items():
                    if f.get("end"):
                        out.setdefault(cik, set()).add(f["end"])
            return out

        def year_ends(y_: int) -> dict[int, set[str]]:
            return ends_in(*(served(c, "USD", f"CY{y_}") for c in (NET_INCOME, PROFIT_LOSS)))

        # {"CY2025": the companies without a year there whose CY2024 one is the year before their CY2026 one}
        moved = {f"CY{y_ - 1}": years_skipping_a_frame(*(year_ends(y_ - i) for i in range(3))) for y_ in base_years}

        def frame(concept: str, unit: str, period: str) -> dict[int, dict]:
            """A frame as served, with the years of the companies it skips from the frame before (`moved`)."""
            got = served(concept, unit, period)
            if ciks := moved.get(period):
                older = served(concept, unit, f"CY{int(period[2:]) - 1}")
                got |= {cik: older[cik] for cik in ciks & older.keys()}
                if concept == NET_INCOME:
                    # A proxy's figure can be another measure (WDC's is before discontinued operations), and there
                    # are few enough of these companies to read the annual report's
                    reports = served(EPS_DILUTED, "USD-per-shares", f"CY{int(period[2:]) - 1}")
                    for cik in ciks & older.keys():
                        accn = (reports.get(cik) or {}).get("accn")
                        if accn and accn != older[cik].get("accn") and (v := self._annual_income(cik, older[cik]["end"])) is not None:
                            got[cik] = older[cik] | {"val": v, "accn": accn}
            return got

        def best(concepts: tuple[str, ...], period: str) -> dict[int, float]:
            """The largest value across alternative tags."""
            out: dict[int, float] = {}
            for c in concepts:
                for cik, f in frame(c, "USD", period).items():
                    if f["val"] is not None and (cik not in out or f["val"] > out[cik]):
                        out[cik] = f["val"]
            return out

        def revenue(period: str, picked: dict[str, dict[int, dict]], ends: dict[int, str] | None = None,
                    span: dict[int, tuple[str, str]] | None = None) -> dict[int, float]:
            """Revenue from pick_revenue's facts, or a larger value under the tags that can hold a total it
            misses: companies often tag a revenue *component* besides it, which is never larger."""
            facts = dict(picked[period])
            others = [frame(c, "USD", period) for c in OTHER_REVENUE]
            nii, fees = (frame(c, "USD", period) for c in BANK_REVENUE)
            others.append({cik: nii[cik] | {"val": (nii[cik]["val"] or 0) + (fees[cik]["val"] or 0)} for cik in nii.keys() & fees.keys()})
            for by_cik in others:
                for cik, f in by_cik.items():
                    if f["val"] is not None and (cik not in facts or f["val"] > facts[cik]["val"]):
                        facts[cik] = f
            for cik, f in facts.items():
                if ends is not None and f.get("end"):
                    ends[cik] = f["end"]
                if span is not None:
                    span[cik] = (f.get("start"), f.get("end"))
            return {cik: f["val"] for cik, f in facts.items()}

        # The current calendar quarter and the three before it, newest first ("CY2026Q4"). SEC files a fiscal
        # quarter under the calendar one it is nearest, so one ended in November is filed in December under
        # Q4 (B-274: Micron, Oracle). In a quarter's first weeks its frames are empty.
        now = today.year * 4 + (today.month - 1) // 3
        recent = [_period(now - i) for i in range(4)]
        # The two before them, for the companies with nothing in those four: their newer filings aren't in SEC's
        # data (B-282: NextEra, Duke), or they only report yearly (PDD). Up to STALE_YEAR_DAYS old, as for the
        # base year: every annual report has a balance sheet, so by then a newer one is overdue.
        aged = [_period(now - 4), _period(now - 5)]
        overdue = (today - timedelta(days=STALE_YEAR_DAYS)).isoformat()  # an older quarter end isn't used
        # Those quarters and the same ones a year earlier: latest-quarter growth and, with the
        # year, TTM flows (any quarters since the base year are among them).
        periods = [*recent, *(f"CY{int(p[2:6]) - 1}{p[6:]}" for p in recent)]
        # Plus the three before the oldest: the other quarters of any fiscal year closing in one of
        # `periods`, to derive its fourth quarter from.
        support = [_period(now - i) for i in (10, 9, 8)]

        income_frames: dict[str, tuple] = {}

        def income_inputs(period: str) -> tuple:
            if period not in income_frames:
                income_frames[period] = (*(frame(c, "USD", period) for c in (NET_INCOME, PROFIT_LOSS, NCI)),
                                         frame(EPS_DILUTED, "USD-per-shares", period),
                                         frame(DILUTED_SHARES, "shares", period))
            return income_frames[period]

        # Each company's usual basis across the years and quarters used, for the periods whose EPS can't
        # tell (B-192): consolidated when more of them show the minority's units in the share count.
        votes: dict[int, int] = {}
        all_periods = [*(f"CY{y_}" for y_ in range(base_years[-1] - 1, year + 2)), *periods, *support]
        for period in all_periods:
            _, pl, nci, eps_f, shares = income_inputs(period)
            for cik, units in eps_basis(pl, nci, eps_f, shares).items():
                votes[cik] = votes.get(cik, 0) + (1 if units else -1)
        consolidated = {cik for cik, v in votes.items() if v > 0}

        def net_income(period: str) -> dict[int, float]:
            return attributable_income(*income_inputs(period), consolidated=consolidated)

        progress("share bases")
        basis = self._share_bases({p: income_inputs(p)[3] for p in all_periods}, {p: income_inputs(p)[4] for p in all_periods})

        def rebased(period: str, i: int, per_share: bool) -> dict[int, float]:
            """Diluted EPS (i=3) or weighted diluted shares (i=4) on each company's newest share basis."""
            out = {}
            for cik, f in income_inputs(period)[i].items():
                b = basis.get(cik)
                if f["val"] is None or (b and f.get("accn") in b["unknown"]):
                    continue
                k = b["eps"].get(f.get("accn"), 1.0) if b else 1.0
                out[cik] = f["val"] * k if per_share else f["val"] / k
            return out

        def eps(period: str) -> dict[int, float]:
            return rebased(period, 3, per_share=True)

        def shares(period: str) -> dict[int, float]:
            return rebased(period, 4, per_share=False)

        def figures(year: int) -> tuple:
            """What build_rows takes for the companies on base year `year`: its figures, the year before's,
            the latest quarters with their TTM, the fiscal year ends, the companies whose quarters crowd one
            another out, when each company's year ended (revenue tagged or not), and the companies whose
            annual report is in, not just a net income, which a proxy statement gives too."""
            fy_end: dict[int, str] = {}
            q_ends: dict[str, dict[int, str]] = {}  # each quarter's revenue fact end dates
            spans: dict[int, dict[int, tuple[str, str]]] = {}  # {FY: {cik: its revenue fact's (start, end)}}
            annual, prior, nxt = {}, {}, {}  # nxt: the fiscal years after `year` that have already closed
            progress(f"annual figures, calendar {year}")
            rev_years, rev_quarters = [f"CY{y_}" for y_ in (year - 1, year, year + 1)], [*periods, *support]
            by_tag = {c: {p: frame(c, "USD", p) for p in (*rev_years, *rev_quarters)} for c in (TOTAL_REVENUE, CONTRACT_REVENUE, *REVENUE_FALLBACK_TAGS)}
            contract = by_tag[CONTRACT_REVENUE]
            for c in REVENUE_FALLBACK_TAGS:  # the larger: some move between the two (RRX), or slip a unit in one (PLXS)
                for p, f in by_tag[c].items():
                    contract[p] = contract[p] | {cik: x for cik, x in f.items() if x["val"] is not None
                                                 and ((contract[p].get(cik) or {}).get("val") is None or x["val"] > contract[p][cik]["val"])}
            sums: dict[str, dict[int, list[tuple[str, float]]]] = {p: {} for p in rev_years[:2]}  # two years tell a total from a part
            for pair in REVENUE_IDENTITIES:
                for p in sums:
                    costs, profit = (frame(c, "USD", p) for c in pair)
                    for cik in costs.keys() & profit.keys():
                        if costs[cik]["val"] is not None and profit[cik]["val"] is not None:
                            sums[p].setdefault(cik, []).append((pair[1], costs[cik]["val"] + profit[cik]["val"]))
            picked, as_quarters, q4_ends = pick_revenue(by_tag[TOTAL_REVENUE], contract, sums, rev_years, rev_quarters, periods)
            annual["revenue"] = revenue(f"CY{year}", picked, fy_end, spans.setdefault(year, {}))
            prior["revenue"] = revenue(f"CY{year - 1}", picked, span=spans.setdefault(year - 1, {}))
            nxt["revenue"] = revenue(f"CY{year + 1}", picked, span=spans.setdefault(year + 1, {}))
            # The years as TTM and the derived quarters need them: on the tag the quarters are on
            ttm_years = {y_: d["revenue"] | {cik: v for cik, v in revenue(f"CY{y_}", as_quarters).items() if cik in as_quarters[f"CY{y_}"]}
                         for d, y_ in ((annual, year), (prior, year - 1), (nxt, year + 1))}
            for k, concepts in ANNUAL.items():
                if k == "net_income":
                    annual[k] = net_income(f"CY{year}")
                elif k == "capex":  # in tag order, not the largest: ProductiveAssets may add intangibles to PP&E
                    annual[k] = {}
                    for c in concepts:
                        for cik, f in frame(c, "USD", f"CY{year}").items():
                            if f["val"] is not None:
                                annual[k].setdefault(cik, f["val"])
                else:
                    annual[k] = best(concepts, f"CY{year}")
            prior["net_income"] = net_income(f"CY{year - 1}")
            prior_operating = best(ANNUAL["operating_income"], f"CY{year - 1}")
            nxt["operating_income"] = best(ANNUAL["operating_income"], f"CY{year + 1}")
            nxt["net_income"] = net_income(f"CY{year + 1}")
            for d, y_ in ((annual, year), (prior, year - 1), (nxt, year + 1)):
                d["eps_diluted"] = eps(f"CY{y_}")
            for d, y_ in ((annual, year), (prior, year - 1), (nxt, year + 1)):  # to check net income without revenue
                d["diluted_shares"] = shares(f"CY{y_}")

            progress("latest quarters")
            q_spans: dict[str, dict[int, tuple[str, str]]] = {}  # and their (start, end)
            flows = {"revenue": lambda p: revenue(p, picked, q_ends.setdefault(p, {}), q_spans.setdefault(p, {})), "operating_income": lambda p: best(ANNUAL["operating_income"], p),
                     "net_income": net_income, "eps_diluted": eps}
            frames = {k: {p: fetch(p) for p in [*periods, *support]} for k, fetch in flows.items()}
            q_shares = {p: shares(p) for p in [*periods, *support]}
            years = {year - 1: {"revenue": ttm_years[year - 1], "operating_income": prior_operating, "net_income": prior["net_income"],
                                "eps_diluted": prior["eps_diluted"], "diluted_shares": prior["diluted_shares"]},
                     year: annual | {"revenue": ttm_years[year]}, year + 1: nxt | {"revenue": ttm_years[year + 1]}}
            derived = derive_fiscal_q4(frames, years, spans, set(periods), q_ends, q_shares)
            for found in (derived, q4_ends):
                for p, by_cik in found.items():
                    q_ends.setdefault(p, {}).update(by_cik)
            for p, by_cik in q4_ends.items():
                derived.setdefault(p, {}).update(by_cik)
            next_fy_end = {cik: end for cik, (start, end) in spans[year + 1].items() if full_year(start, end)}
            latest = latest_quarters(frames, recent, year, fy_end, q_ends, years[year + 1], next_fy_end, derived, q_shares, aged)
            for cik in as_quarters[f"CY{year}"].keys() & latest.keys():
                latest[cik]["ttm_base_revenue"] = ttm_years[year][cik]
            (net, consolidated_net), (prior_net, prior_consolidated) = (income_inputs(f"CY{y_}")[:2] for y_ in (year, year - 1))
            # For growth only: the quarters derived above use the year before whenever it ended. A proxy may date
            # its income by the calendar year (LIVE, BLIN), so the reports' ends count for it too.
            rev, prior_rev = ({cik: {"end": end} for cik, (_, end) in spans[y_].items()} for y_ in (year, year - 1))
            prior |= {"revenue": year_earlier(prior["revenue"], ends_in(prior_rev), ends_in(rev)),
                      "net_income": year_earlier(prior["net_income"], ends_in(prior_net, prior_consolidated, prior_rev),
                                                 ends_in(net, consolidated_net, rev))}
            reported = {cik: (net.get(cik) or consolidated_net.get(cik) or {}).get("end") or f"{year}-12-31" for cik in annual["net_income"]}
            reported |= {cik: fy_end.get(cik) or f"{year}-12-31" for cik in annual["revenue"]}
            return annual, prior, latest, fy_end, crowded_quarters(q_spans, frames["revenue"]), reported, annual["revenue"].keys() | annual["cfo"].keys()

        annual, prior, latest, fy_end, crowded, reported, whole = figures(year)
        older: set[int] = set()  # the companies still on the year before
        if len(base_years) > 1:
            b_annual, b_prior, b_latest, b_fy_end, b_crowded, b_reported, b_whole = figures(year - 1)
            # A net income alone doesn't move a company on from a whole year (Spire's 2026 proxy is in SEC's
            # data, its 10-K isn't)
            older = awaiting_year({cik: end for cik, end in reported.items() if cik in whole or cik not in b_whole}, b_reported, today)

            def merged(new: dict[int, Any], old: dict[int, Any]) -> dict[int, Any]:
                return {cik: v for cik, v in new.items() if cik not in older} | {cik: old[cik] for cik in older & old.keys()}

            annual = {k: merged(v, b_annual[k]) for k, v in annual.items()}
            prior = {k: merged(v, b_prior[k]) for k, v in prior.items()}
            latest, fy_end, crowded = merged(latest, b_latest), merged(fy_end, b_fy_end), (crowded - older) | (b_crowded & older)

        progress("latest balance sheets")
        instant: dict[str, dict[int, float]] = {}
        placed: set[int] = set()  # the companies whose newest balance sheet has been reached
        for k, concept in INSTANT.items():
            newest: dict[int, float] = {}
            for p in recent:  # newest first: keep each company's latest
                for cik, f in frame(concept, "USD", f"{p}I").items():  # the quarter-end instant
                    newest.setdefault(cik, f["val"])
            instant[k] = newest
        missing_equity = self._equity_filler(frame, income_inputs, all_periods, [*recent, *aged])
        for p in recent:  # only beside the company's newest balance sheet, so that no ratio mixes quarters
            sheet = set().union(*(frame(c, "USD", f"{p}I") for c in INSTANT.values())) - placed
            placed |= sheet
            instant["equity"] |= missing_equity(p, sheet - instant["equity"].keys())
        # An aged quarter only for companies with nothing newer, and all of it from one, so that no ratio mixes
        # quarters. The row is named after it, revenue tagged or not, which marks it stale.
        current = {cik for cik, lq in latest.items() if not lq["aged"]}.union(*instant.values())
        latest = {cik: lq for cik, lq in latest.items() if not lq["aged"] or (cik not in current and lq["end"] >= overdue)}
        for p in aged:
            sheets = {k: {cik: f for cik, f in frame(concept, "USD", f"{p}I").items()
                          if cik not in current and (f.get("end") or _quarter_end(p)) >= overdue} for k, concept in INSTANT.items()}
            for k, by_cik in sheets.items():
                for cik, f in by_cik.items():
                    instant[k][cik] = f["val"]
                    if cik not in latest or _quarter_index(latest[cik]["period"]) < _quarter_index(p):
                        latest[cik] = {"period": p, "end": f.get("end") or _quarter_end(p), "aged": True,
                                       "revenue_q_max": latest.get(cik, {}).get("revenue_q_max")}
            instant["equity"] |= missing_equity(p, set().union(*sheets.values()) - sheets["equity"].keys())
            current.update(*sheets.values())

        # A few gaps leave a usable universe; SEC failing on most of them (blocking us) leaves none worth keeping.
        if len(skipped) > len(fetched) * MAX_SKIPPED_FRAMES:
            raise ProviderError(f"SEC failed on {len(skipped)} of {len(fetched)} frames, the last {skipped[-1]}")
        rows = build_rows(tickers, annual, prior, instant, latest, year, fy_end, older)
        progress("trailing twelve months the frames lack")
        if self._fill_ttm(rows, latest, crowded, today):
            rows = build_rows(tickers, annual, prior, instant, latest, year, fy_end, older)
        years_used = Counter(r["fiscal_year"] for r in rows) or Counter([year])
        universe = {"version": UNIVERSE_VERSION, "fiscal_year": years_used.most_common(1)[0][0],  # most companies' year
                    "fiscal_years": sorted(years_used), "fundamentals_at": datetime.now(UTC).isoformat(),
                    "fundamentals_ts": time.time(), "rows": rows, "skipped_frames": skipped}
        old = self.load()
        if old and "prices_ts" in old:  # the earlier prices stand until the new ones are in, and where those fail
            ciks = {r["symbol"]: r["cik"] for r in rows}
            same = [r for r in old["rows"] if ciks.get(r["symbol"]) == r.get("cik")]
            universe |= {"rows": add_prices(rows, kept_quotes(same, old.get("prices_at"))),
                         "prices_at": old.get("prices_at"), "prices_ts": 0}
        self._save(universe)
        return self.refresh_prices(progress)

    def _annual_income(self, cik: int, end: str) -> float | None:
        try:
            return self.sec.annual_income_for(cik, end)
        except ProviderError as e:
            log.warning("annual income for CIK %s: %s", cik, e)
            return None

    @staticmethod
    def _equity_filler(frame: Callable[[str, str, str], dict[int, dict]], income_inputs: Callable[[str], tuple],
                       periods: list[str], sheets: list[str]) -> Callable[[str, set[int]], dict[int, float]]:
        """(quarter, companies) -> the parent's equity at that quarter's end for the companies that don't tag
        StockholdersEquity (B-295), as on the statements (equity_less_minority). `periods` are the years and
        quarters whose income can show a minority interest, `sheets` the quarters with balance sheets."""
        earned: dict[int, set[int]] = {}  # {cik: the quarters a period showing one ended in}
        for period in periods:
            parent, whole, share, *_ = income_inputs(period)
            for cik in whole.keys() | share.keys():
                if has_minority_income(*((f.get(cik) or {}).get("val") for f in (parent, whole, share))):
                    if "Q" in period:
                        at = _quarter_index(period)
                    else:
                        y, q = _closing_quarter((whole.get(cik) or share[cik]).get("end"), int(period[2:]))
                        at = y * 4 + q - 1
                    earned.setdefault(cik, set()).add(at)

        def values(tag: str, period: str) -> dict[int, float]:
            return {cik: f["val"] for cik, f in frame(tag, "USD", f"{period}I").items() if f["val"] is not None}

        totals = {p: values(TOTAL_EQUITY, p) for p in sheets}
        minority: dict[int, dict[int, float]] = {}
        for p in sheets:
            at = _quarter_index(p)
            for tag in MINORITY_TAGS:
                for cik, v in values(tag, p).items():
                    minority.setdefault(cik, {}).setdefault(at, v)
            for cik, v in values(INSTANT["equity"], p).items():
                if totals[p].get(cik) == v:  # the same figure: no minority then
                    minority.setdefault(cik, {}).setdefault(at, 0.0)

        def fill(period: str, ciks: set[int]) -> dict[int, float]:
            at = _quarter_index(period)
            total = {cik: equity_less_minority(v, at, minority.get(cik, {}), earned.get(cik, set()), at - 4)
                     for cik, v in totals[period].items() if cik in ciks}
            partners = {cik: v for cik, v in values(PARTNERS_EQUITY, period).items() if cik in ciks}
            return {cik: v for cik, v in total.items() if v is not None} | partners

        return fill

    def _share_bases(self, eps: dict[str, dict[int, dict]], shares: dict[str, dict[int, dict]]) -> dict[int, dict]:
        """Each company's share basis (SecEdgarProvider.share_basis_for) where a split could be mixed into
        its figures (B-202): frames serve each period's latest-filed fact, so a reverse split restated
        only in the newest 10-Q leaves the 10-K's year and older quarters on the old share count (BYND's
        1-for-30: EPS TTM +32.91 for a loss-maker). Only companies whose diluted share counts across the
        periods used differ by a split's worth between filings are looked up; on a failed lookup the
        company's figures stay as filed. So do they when the basis doesn't bring those share counts
        closer together: then the frames' facts aren't on the bases share_basis found for their filings
        (ECHO's and VIP's restated comparatives read as 1000-for-1 splits beside share counts that agree)."""
        facts: dict[int, list[tuple[str, float]]] = {}
        filings: dict[int, set[str]] = {}
        for period, by_cik in shares.items():
            for cik, f in by_cik.items():
                if (f["val"] or 0) > 0 and f.get("accn"):
                    facts.setdefault(cik, []).append((f["accn"], f["val"]))
            for cik, f in eps[period].items():
                if f.get("accn"):
                    filings.setdefault(cik, set()).add(f["accn"])
        out = {}
        for cik, got in facts.items():
            counts = [v for _, v in got]
            if len({a for a, _ in got}) < 2 or max(counts) < SPLIT_MIN_RATIO * min(counts):
                continue
            try:
                basis = self.sec.share_basis_for(cik, filings.get(cik, set()))
            except ProviderError as e:
                log.warning("share basis for CIK %s: %s", cik, e)
                continue
            rebased = [v / basis["eps"].get(a, 1.0) for a, v in got if a not in basis["unknown"]]
            if len(rebased) < 2 or max(rebased) / min(rebased) < max(counts) / min(counts):
                out[cik] = basis
        return out

    def _fill_ttm(self, rows: list[dict], latest: dict[int, dict], crowded: set[int], today: date) -> int:
        """TTM figures from the company's own facts (SecEdgarProvider.filed_ttm_for) where frames can't give
        them: the 12-week filers whose quarters crowd one another out (crowded_quarters), and companies with
        a full year and a current quarter but no TTM revenue, as when one 10-Q is missing from SEC's data and
        the next one's year to date covers it. At most MAX_FACT_LOOKUPS of them, in SEC's order (roughly
        largest first). What frames did give for the same quarter stands; a newer quarter replaces it all.
        Fills `latest` in place for build_rows; returns how many companies it filled."""
        def lacks(r: dict) -> bool:
            return r["revenue"] is not None and r["revenue_ttm"] is None and r["quarter_end"] is not None \
                and not with_staleness(r, today)["quarter_stale"]

        # One with none of the recent quarters has stopped reporting
        crowded = {cik for cik in crowded & latest.keys() if not latest[cik]["aged"]}
        wanted = [r for r in rows if r["cik"] in crowded] + [r for r in rows if r["cik"] not in crowded and lacks(r)]
        if len(wanted) > MAX_FACT_LOOKUPS:
            log.warning("screener: %s companies lack a TTM, reading the facts of %s", len(wanted), MAX_FACT_LOOKUPS)
        filled = 0
        for r in wanted[:MAX_FACT_LOOKUPS]:
            try:
                got = self.sec.filed_ttm_for(r["cik"])
            except ProviderError as e:
                log.warning("screener TTM for %s: %s", r["symbol"], e)
                continue
            lq = latest[r["cik"]]
            if got is None or got["end"] < lq["end"]:
                continue
            ttm = {k: got[k] for k in QUARTERLY}
            if got["end"] == lq["end"]:
                if r["revenue_ttm"] is not None:
                    continue
                ttm |= {k: r[f"{k}_ttm"] for k in ("net_income", "eps_diluted") if r[f"{k}_ttm"] is not None}
            elif got["revenue_q"] is None:
                continue
            else:
                y, q = _closing_quarter(got["end"], 0)
                lq |= {"period": f"CY{y}Q{q}", "end": got["end"], "revenue": got["revenue_q"], "revenue_prev": got["revenue_q_prev"],
                       "revenue_q_max_ttm": got["revenue_q"], "derived": False}
            lq["ttm"] = ttm
            filled += 1
        return filled

    def refresh_prices(self, progress: Callable[[str], None] = lambda _: None) -> dict:
        u = self.load()
        if not u:
            raise RuntimeError("Build the universe first.")
        progress(f"prices for {len(u['rows'])} companies")
        quotes, failed = self.yahoo.market_caps([r["symbol"] for r in u["rows"]])
        shares = self._shares_yahoo_lacks(u["rows"], quotes, datetime.now(UTC).date())
        if failed:
            kept = kept_quotes([r for r in u["rows"] if r["symbol"] in failed], u.get("prices_at"))
            log.warning("screener: no current price for %s of %s companies, %s keep an earlier one; asking again in %s minutes",
                        len(failed), len(u["rows"]), len(kept), PRICES_RETRY_S // 60)
            quotes = kept | quotes
        u = u | {"rows": add_prices(u["rows"], quotes, shares), "prices_failed": sorted(failed), "prices_ts": time.time(),
                 "prices_at": datetime.now(UTC).isoformat() if len(failed) < len(u["rows"]) else u.get("prices_at")}
        self._save(u)
        return self.status()

    def _shares_yahoo_lacks(self, rows: list[dict], quotes: dict[str, dict], today: date) -> dict[str, float]:
        """{symbol: shares outstanding}, from the cover of the company's latest SEC report, where Yahoo quotes a
        stock without a market cap (B-297: MCY, WMK, NGL). SEC counts the common shares, so only for a symbol
        Finnhub's directory calls one, and the company's only one: a preferred share, a note, a warrant or a
        second class would get the parent's market cap, an ADR a multiple of its own. A count older than a
        quarterly report's age is left out, and so is one from before a split (or whose splits Yahoo can't
        say), until the next report."""
        lacking = [r for r in rows if (q := quotes.get(r["symbol"])) and q.get("price") and q.get("market_cap") is None
                   and q.get("quote_type") == "EQUITY"]
        if not lacking or self.directory is None:
            return {}
        try:
            directory = self.directory.symbol_directory()
            tickers: dict[int, list[str]] = {}
            for t in self.sec.company_tickers():
                tickers.setdefault(t["cik"], []).append(t["ticker"])
            now = today.year * 4 + (today.month - 1) // 3
            counts: dict[int, dict] = {}
            for p in (_period(now - i) for i in range(3)):  # a count up to STALE_QUARTER_DAYS old is in one of these
                for cik, f in self.sec.frame("EntityCommonStockSharesOutstanding", "shares", f"{p}I", "dei").items():
                    if f["val"] and f["end"] and not misdated(f, today) and (cik not in counts or f["end"] > counts[cik]["end"]):
                        counts[cik] = f
        except ProviderError as e:
            log.warning("screener: no SEC share counts for the %s stocks Yahoo gives no market cap: %s", len(lacking), e)
            return {}

        def common(symbol: str) -> bool:
            info = directory.get(symbol.replace("-", "."))  # Finnhub writes share classes with a dot
            return info is not None and info.type in COMMON_TYPES

        oldest = (today - timedelta(days=STALE_QUARTER_DAYS)).isoformat()
        wanted = [r for r in lacking if r["cik"] in counts and counts[r["cik"]]["end"] >= oldest and common(r["symbol"])
                  and not any(common(s) for s in tickers.get(r["cik"], []) if s != r["symbol"])]
        if len(wanted) > MAX_CAP_LOOKUPS:
            log.warning("screener: Yahoo gives %s stocks no market cap, filling %s", len(wanted), MAX_CAP_LOOKUPS)
        out = {}
        for r in wanted[:MAX_CAP_LOOKUPS]:
            f = counts[r["cik"]]
            try:
                bars = self.yahoo.get_history(r["symbol"], datetime.fromisoformat(f["end"]).replace(tzinfo=UTC), None)
            except ProviderError as e:
                log.info("screener market cap for %s: %s", r["symbol"], e)
                continue
            if bars and not any(b.split for b in bars):
                out[r["symbol"]] = f["val"]
        return out

    def _save(self, universe: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(universe))
        tmp.replace(self.path)
        self._mem = universe
