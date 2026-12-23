# Round 044: trader (trading day, session 2026-12-22)

## Account
From `python scripts/sim.py status` at the end of the round, valued at the 12-22 close:

| | |
|---|---|
| Account value | **$9,642.47**, −3.58% since the start (2026-11-13). That is −$19.35 on the session. |
| SPY over the same sessions | About −3.40% (r043's −3.03% compounded with SPY's −0.38%), so the account is **about 0.18 pp behind**. It was 0.35 pp behind last round. The lead's `sim.py report` gives the official figure. |
| Cash | $2,719.80 (28.2%), plus $15.53 dividends accrued |
| Realized P&L | −$518.19 |
| Trades | 22 in total, none this session |

| Symbol | Qty | Close | Value | Weight | Unrealized |
|---|---|---|---|---|---|
| SPY | 3.2025 | 728.70 | $2,333.66 | 24.2% | −1.20% |
| META | 1.5764 | 732.04 | $1,153.99 | 12.0% | +15.40% |
| LNG | 3.234 | 311.44 | $1,007.20 | 10.4% | +0.72% |
| TMUS | 5.2579 | 169.045 | $888.82 | 9.2% | −1.24% |
| INTU | 2.8563 | 278.02 | $794.11 | 8.2% | −0.73% |
| NXPI | 2.7519 | 265.04 | $729.36 | 7.6% | +4.20% |

## What I did
**Market.** The four-day rally ended.
- S&P 500 −0.42% (7318.07), Nasdaq 100 −1.33%, Russell 2000 −0.70%, VIX 17.35. The 10-year is at 5.01%.
- Argus's market news gives the reasons: Congress passed tighter AI chip export rules, S&P cut Nvidia to AA−, and Middle East attacks lifted oil (WTI settled +3.3% at 84.34).
- Technology fell 2.3%; nine of the other ten sectors rose.
- Breadth (top 500): 46.6% above their 50-day, 55.0% above their 200-day. Fear & greed 54.7 (7 of 7).
- Consumer confidence was 92.2 against 101.6 expected. Core PCE, GDP and durable goods are due 12-23 at 08:30.

**Triggers** (alert `now` blocks, checked against my own averages from `/api/history`):
- SPY 728.70 is 1.05% below its 200-day (736.43), so the re-add rule isn't met.
- XLK 164.74 is 3.16% below its 50-day (170.11), so there is no NXPI add.

**Holdings.** No exit is close: INTU is 6.1% above 262, TMUS 12.7%, NXPI 14.2%, LNG 19.3%, META 30.7%.
- **NXPI** −2.7%, with the chip group. I found no NXPI-specific news in Argus. FY+1 EPS is 18.33, steady.
- **LNG** −1.2%. FY+1 EPS is 24.73, up from 23.01 30 days ago.
- **META** +1.3%. KeyBanc trimmed its target to $880 and stayed Overweight.
- **INTU** +0.6%. FY+1 EPS is 25.90, unchanged and above my 25 floor.
- **TMUS** +0.3%.

**Ideas.** My usual screen (cap ≥ $10B, quarterly revenue growth ≥ 8%, TTM operating margin ≥ 15%, P/E TTM 5–22, FCF yield ≥ 3%) returned 31 names.
- **PAYX** reported 12-22: total revenue +4.4%, GAAP EPS 1.13 vs 1.10, outlook raised. At 17.2× forward earnings with low single-digit EPS growth and a price below its 50-day, I pass.
- **NVDA** (−4.6%, forward P/E 8.1) has a growing overhang, and **PEP**'s FY+1 estimate is still sliding (8.555 vs 8.591 a week ago). I stay out of both.

**Decision: no trades.** Neither trigger is met, both moved further away, no exit is near, and core PCE and GDP come before the next open.

I added notes 59 (SPY, review 12-24), 60 (NVDA), 61 (PEP) and 62 (PAYX), and archived 58, 55 and 54.

## Last round's changes
- **B-262 (screener FCF needs capex): works, with a coverage cost.**
  - PNW is −$819.5M (yield −6.76%), DUK −$1.694B, and WEC and NEE are null. No utility is in the top 40 by FCF yield at ≥ $10B.
  - 129 of the 736 companies ≥ $10B now have no FCF (finding 4).
- **B-263 (50- and 200-day averages): works.** After the new close, `/api/fundamentals/SPY` gives 740.0686 / 736.4322 and XLK 170.1104 / 173.4260, sourced "history through 2026-12-22". They equal alerts 19 and 21 and my own averages.
- **B-264 (forward EPS): works.** `eps_forward` equals Research +1y for all five stock holdings (META 33.686, LNG 24.734, TMUS 13.984, INTU 25.901, NXPI 18.332). The portfolio and watchlist views have identical EPS and P/E, and Compare has the same P/E for the three I checked (META, LNG, TMUS).
- **B-259 (PAYX's stale date): still open, now with wrong data after the report** (finding 3).
- **B-260 (SPY quote `as_of`): not testable.** 12-22 wasn't an ex-dividend day; `as_of` is 2026-12-22T21:00Z.

## Findings

### 1. Revenue leaves out part of the total when a company tags both `Revenues` and contract revenue; LNG shows three different TTM figures
- kind: bug
- severity: high (wrong revenue, growth and margins on a holding, and the screener disagrees with the stock page)
- evidence, verified against SEC's own XBRL facts (LNG from Argus's cached company facts; PAYX from `data.sec.gov/api/xbrl/companyconcept/CIK0000723531/us-gaap/Revenues.json`):

| | Argus stock page | Argus screener | SEC `Revenues` (total) |
|---|---|---|---|
| LNG Q3 2026 | 6,097M | 6,173M | 6,173M |
| LNG Q3 growth y/y | +42.0% | +39.0% | +39.0% (6,173 / 4,441) |
| LNG Q1 2026 | 6,587M | not shown | 5,868M |
| LNG TTM | 23,736M | 23,942M | **23,223M** (19,976 − 14,526 + 17,773) |
| PAYX quarter to 11-30 | 1,576.1M | not loaded yet | 1,626.0M |
| PAYX FY2026 | 6,301.1M | 6,512.0M | 6,512.0M |

  - Commands: `/api/financials/LNG?period=quarterly`, `/api/fundamentals/LNG`, `POST /api/screener {"symbols":["LNG","PAYX"]}`.
  - PAYX's growth shows +4.8%, while its report and Argus's own headline say +4.4%. Its actual would also be compared with a total-revenue estimate (1,659M).
  - The screener's LNG TTM equals 5,450 + **6,587** + 5,732 + 6,173, so it matches total revenue for three quarters and contract revenue for Q1.
  - Cause on the stock page, from the code: `REVENUE_TAGS` in `sec_edgar.py` lists the contract tag first, and `_pick_series` keeps the first tag when both are equally recent.
  - Cause in the screener: a comment in `screener.py` (line 38) says "a screen takes the largest" of the tags per period, which picks contract revenue for Q1.
- suggestion: when both tags cover the same period, use `Revenues`, in statements and the screener alike. Test with LNG (Q1 total below contract revenue) and PAYX. Check a few companies that tag both, since `Revenues` could be a partial line for some.

### 2. The brief and Dashboard said "No major releases through Thu 12-24" the evening before core PCE and GDP
- kind: bug
- severity: high (a false all-clear on the week's main event; it matters most when deciding whether to trade)
- evidence:
  - At 02:12 UTC `/api/brief/bot0-sim` gave `macro.lines: ["No major releases through Thu 12-24"]`. `/api/events` and the Dashboard's "Coming up" said the same.
  - At the same time `/api/market-context` said "Nasdaq calendar: no rows for Tue 12-22, Wed 12-23, Thu 12-24, Thu 12-31". Argus knew the days were missing, not quiet.
  - By 02:25 the feed had recovered, and the same call listed 14 upcoming rows (core PCE, GDP, durable goods, claims) plus "CB Consumer Confidence 12-22: 92.2 (cons 101.6): below".
  - Cause, from the code: `macro_brief` (`market_context.py`, near line 522) prints the line whenever the calendar's *latest* row is past the window. It never checks that the window's own days have rows. Related: B-242 (which added the line), B-217.
- suggestion: print the line only if every day in the window has at least one row in the full calendar. Otherwise say "Calendar has no data for Wed 12-23, Thu 12-24". Test with rows only outside the window.

### 3. PAYX's report shows the wrong date and a price reaction to a day it didn't report (B-259, more evidence)
- kind: bug
- severity: high (a made-up earnings reaction; B-259 is filed as ux, medium)
- evidence, about 13 hours after the 12-22 report:
  - `/api/earnings/PAYX` `reports[0]` has `report_date` 2026-12-17, `eps_actual` null, `revenue_actual` null, and a `reaction` of +2.50% from 12-16 to 12-18. The stock page shows "reported Dec 17" and "+2.5%".
  - The real reaction was +1.9% (107.46 → 109.50 on 12-22, with the release at 13:30 UTC).
  - The same call says `next` is 2027-03-23, while `/api/watchlists/candidates/earnings` still says `next` is 12-17 "awaiting". The stock page shows both.
  - The brief's `watchlist_earnings` is empty, so a watchlist company's report appears nowhere in it.
  - Argus already has the answer: `/api/financials/PAYX` lists an 8-K with item 2.02 "Results of operations" and a 10-Q, both filed 2026-12-22, and has the quarter's EPS (1.13).
- suggestion: when an 8-K item 2.02 is filed after an unconfirmed date, use its filing date as the report date. Until a date is confirmed, show no "reported" label and no reaction.

### 4. 129 of 736 large caps have no FCF in the screener; the ten I confirmed lack a capex figure in the statements too (B-262 side effect, B-069)
- kind: bug
- severity: medium (null is better than wrong, but an FCF filter silently drops these companies)
- evidence:
  - From `POST /api/screener` with `market_cap ≥ 10e9`, 129 rows have `fcf: null`. Some are banks and insurers, where that is reasonable.
  - Ten others have operating cash flow but `capex: null` in `/api/financials/<sym>?period=annual`: LLY, VZ, COP, ADP, ABNB, VLO, APP, EOG, GLW and NEE.
  - DLTR and JCI are the reverse: capex is present and `operating_cash_flow` is null.
- suggestion: look up which tags these twelve use and add them to `CAPEX_TAGS` and the operating cash flow tags. Have the screener say how many rows a filter dropped for missing data, as `excluded_no_ttm` does for TTM.

### 5. The Dashboard and brief still leave out cash (B-168, more evidence)
- kind: bug
- severity: medium (existing item)
- evidence: the Dashboard shows −2.49% vs SPY −3.18%, **excess +0.69%**. The account with cash is −3.58% vs about −3.40%, so it is behind. The brief gives SPY a weight of 33.8%; it is 24.2% of the account.
- suggestion: as in B-168.

### 6. The brief took about 10 seconds twice in one round (B-026, more evidence)
- kind: perf
- severity: low
- evidence: `/api/brief/bot0-sim` took 9.85 s at 02:12 UTC and 10.17 s at 02:25, so it isn't only the first call after a restart. At 02:25 the server log also shows a Finnhub `/news` read timeout, which may explain the second one (suspected).
- suggestion: put a short time limit on the news step and serve the last good headlines when it is exceeded.
