# Round 045: trader (trading day, session 2026-12-23)

## Account
From `python scripts/sim.py status` at the end of the round, valued at the 12-23 close:

| | |
|---|---|
| Account value | **$9,669.66**, −3.30% since the start (2026-11-13). That is +$27.19 (+0.28%) on the session. |
| SPY over the same sessions | About −2.64% (r044's −3.40% compounded with SPY's +0.79%), so the account is **about 0.66 pp behind**. It was 0.18 pp behind last round. The lead's `sim.py report` gives the official figure. |
| Cash | $2,719.80 (28.1%), plus $15.53 dividends accrued |
| Realized P&L | −$518.19 |
| Trades | 22 in total, none this session |

| Symbol | Qty | Close | Value | Weight | Unrealized |
|---|---|---|---|---|---|
| SPY | 3.2025 | 734.44 | $2,352.04 | 24.3% | −0.43% |
| META | 1.5764 | 730.22 | $1,151.12 | 11.9% | +15.11% |
| LNG | 3.234 | 309.48 | $1,000.86 | 10.4% | +0.09% |
| TMUS | 5.2579 | 169.48 | $891.11 | 9.2% | −0.99% |
| INTU | 2.8563 | 279.00 | $796.91 | 8.2% | −0.38% |
| NXPI | 2.7519 | 269.74 | $742.30 | 7.7% | +6.05% |

The account lagged on an up day because 28% is in cash and META and LNG fell.

## What I did
**Market.** A tech-led rise after the inflation data.
- S&P 500 +0.82% (7378.44), Nasdaq 100 +1.22%, Russell 2000 +0.45%, VIX 15.68. The 10-year is at 5.03%.
- Core PCE was in line (0.2% and 3.4%), GDP in line at 4.3%, and durable goods weak (−1.6% against −0.7% expected).
- Argus's headlines credit a rebound in Nvidia and an extended U.S.-China truce. WTI settled 3.6% lower at 81.29.
- Breadth (top 500), once the screener was built: 52.2% above their 50-day (46.6% yesterday), 56.6% above their 200-day. Fear & greed 63.5 (7 of 7).

**Standing rules** (alert `now` blocks, which match my own averages from `/api/history`):

| Rule | Close | Level | Result |
|---|---|---|---|
| Re-add SPY on a close above its 200-day | 734.44 | 736.72 | Not met, 0.31% below |
| Add NXPI on a close above 270... | 269.74 | 270 | Not met, by $0.26 |
| ...with XLK above its 50-day | 166.81 | 169.52 | Not met, 1.60% below |
| XLV re-entry above its 50-day | 179.76 | 181.88 | Not met, 1.16% below |
| INTU exit: close below 262, or FY+1 EPS below 25 | 279.00 / 25.90 | 262 / 25 | Not hit, 6.5% above |

The other exits are further away: TMUS 13.0%, NXPI 16.3%, LNG 18.6%, META 30.4%.

**Holdings.** I found no news in Argus that breaks a thesis.
- **META** −0.25%. Headlines cover a competition review of WhatsApp AI access. FY+1 EPS is 33.69, little changed.
- **LNG** −0.63%. FY+1 EPS is 24.73: up from 23.01 30 days ago, down from 25.07 a week ago. One reason I bought it, a "31% EPS beat" in Q3, doesn't hold up (finding 2). I corrected the thesis in note 64 and still hold, on estimates, revenue growth and trend.
- **TMUS** +0.25%, **INTU** +0.35%, **NXPI** +1.77%. FY+1 estimates are flat for all three.
- **NVDA** (sold, watched) rose 4.4% to 140.81. My note says to stay out until 12-30, and one rebound doesn't change that.

**Ideas.** My usual screen (cap ≥ $10B, quarterly revenue growth ≥ 8%, TTM operating margin ≥ 15%, P/E TTM 5–22, FCF yield ≥ 3%) returned 32 names. I looked further at three:
- **CRM**: P/E 13.7, but −17% in a month and far below both averages.
- **EXPE**: P/E 13.6 with flat estimates, and below both averages.
- **CSL**: above both averages, but P/E is 22.7 on the stock page and growth is 8.7%.
- None beats waiting for the SPY trigger. PEP's FY+1 estimate is still 8.555, so its condition isn't met either.

**Decision: no trades.** The SPY rule missed by 2.28 points and I won't front-run it. The next session, 12-24, is a half day. If SPY closes above its 200-day, I plan to add about $1,450 (15% of the account), which takes it to about 40%.

I added notes 63 (SPY, review 12-28) and 64 (LNG), and archived 59.

## Last round's changes
- **B-265 (total revenue): works for LNG, and for PAYX on the stock page.**
  - LNG is 23,223M TTM with Q3 growth of +39.0% on both surfaces.
  - PAYX shows 1,626.0M for the quarter and 6.67B TTM on the stock page. The screener still has 6,602.5M through August, so SEC's November data hasn't reached it. That was expected.
  - WMB and PEG can't be checked in the screener: their latest-quarter and TTM revenue are null (finding 4).
- **B-266 (missing calendar days): behaves correctly here.** The window was 12-24 and 12-28, and the brief said "No major releases through Mon 12-28". The only gap `/api/market-context` reported was Thu 12-31, outside the window. Christmas wasn't named as missing. No gap fell inside the window, so the new wording wasn't exercised.
- **B-259 (PAYX's date): fixed.** The stock page, the brief and the watchlist all show 12-22 before the open. The reaction is +1.90% and `next` is 2027-03-23. The result itself is inconsistent between views (finding 3).
- **B-260:** not testable; 12-23 wasn't an ex-dividend day for SPY or my holdings.
- **Preflight outages:** the Yahoo "quoteResponse" error appears once in the server log (02:12:41 UTC, extended-hours quotes), and after-hours prices were there at 02:13. The partial fear & greed score was flagged `partial: true` until breadth arrived. The market clock has 12-24 closing at 18:00 UTC (13:00 ET).

## Findings

### 1. The Q4 2025 earnings row shows Q1 2026's result for companies that report in late February: UTHR's beat appears as a miss
- kind: bug
- severity: high (wrong actual, estimate and beat/miss in the earnings history, including a holding)
- evidence: `/api/earnings/<sym>`, row `period_end` 2025-12-31, against the Finnhub results Argus has stored (`event` table, kind `eps_result`, labelled quarter 4, year 2025):

| Symbol | Argus shows (actual vs estimate) | Stored Q4 2025 result | Reported |
|---|---|---|---|
| LNG | −16.75 vs 4.23, miss −495.9% | 10.68 vs 3.94, beat | 02-26 |
| UTHR | 5.82 vs 7.01, miss −16.9% | 7.70 vs 7.33, beat | 02-25 |
| VST | 2.87 vs 1.35, beat +112.2% | 0.54 vs 2.37, miss | 02-27 |
| SRE | 1.51 vs 1.53, miss −1.4% | 1.28 vs 1.18, beat | 02-26 |
| EOG | 3.41 vs 3.22, beat +5.8% | 2.27 vs 2.21, beat | 02-24 |
| CEG | 2.74 vs 2.59, beat +5.7% | 2.30 vs 2.25, beat | 02-24 |

  - In all six, the figure shown is the stored result labelled quarter 1, year 2026. The verdict is reversed for LNG, UTHR, VST and SRE.
  - The LNG stock page shows it plainly: "EPS (dil.) 10.69" next to "EPS actual −16.75, Miss −495.9%".
  - The Q1 2026 row then falls back to Yahoo (LNG 9.17†), so the two sources are mixed.
  - I checked 21 symbols and these six had it. I picked some of them because I expected the bug, so that isn't a rate.
  - Cause, from the code: `_pair_results` in `backend/argus/services/earnings.py` pairs by smallest absolute distance and allows a period end up to 45 days *after* the report. For LNG, 03-31 is 33 days after the 02-26 report and 37 days before the 05-07 one, so the Q1 result goes to the February report.
- suggestion: use the result's own `quarter` and `year`, or prefer a period end before the report and allow a later one only when nothing else fits. The allowance exists for fiscal years like NVDA's (quarter ended Jul 26, filed as Sep 30), so keep NVDA, INTU and CRM as regression cases beside LNG and UTHR.

### 2. LNG's "beat +31.2%" compares GAAP EPS with an estimate on another basis; Argus's other source has a 23% miss
- kind: bug
- severity: medium (I used this beat as a reason to buy; related to B-119 and B-131)
- evidence:
  - `/api/earnings/LNG` Q3 2026: actual 5.65, estimate 4.31, `eps_basis: "adjusted"`, beat. SEC diluted EPS is also 5.65, so the "adjusted" figure is GAAP.
  - The stored Yahoo row for the same report (10-29) has 3.62 against 4.73, a 23.3% miss.
  - Q2 2026 is the same: 14.65 (SEC 14.65) against 3.07, shown as "Beat +377.3%". Yahoo has 3.02 against 3.15, a 4.3% miss.
  - That Finnhub's 4.31 estimate excludes the items in GAAP EPS is my inference from the size of the gaps.
- suggestion: when Finnhub's actual equals SEC's diluted EPS and Yahoo's actual differs materially, use Yahoo's pair, or label the row "GAAP" and show no beat or miss.

### 3. PAYX's result differs by view, and the brief has none until something else loads the stock's earnings
- kind: bug
- severity: low
- evidence:
  - The stock page's Events card says "beat +1.9%"; its Reported financials table says "Beat +1.6%". Both are for 1.30 vs 1.28. The first is Yahoo's own percentage (1.86), the second is computed from the rounded figures (1.5625).
  - At 02:12 UTC the brief's PAYX row had no actual, an estimate of 1.2986 and `date_source: sec_8k`. After I opened `/api/earnings/PAYX`, the same brief call had `epsActual` 1.30, an estimate of 1.28 and `date_source: yahoo`.
  - `/api/earnings/PAYX` has `revenue_actual: null` beside an estimate of 1,659M, while the same page shows SEC revenue of 1,626.0M for that quarter. The 2.0% shortfall is never stated.
- suggestion: use one surprise figure everywhere, and have the brief fetch the result for a report in its window. Fill `revenue_actual` from SEC when the provider has none, labelled as SEC.

### 4. 59 of the 500 largest companies in my ≥ $10B pull have no TTM revenue in the screener, so every TTM filter drops them
- kind: bug
- severity: medium (existing area: B-073, B-180, B-267)
- evidence:
  - `POST /api/screener {"filters":{"market_cap":[1e10,null]},"limit":2000}` returned 500 rows; 59 have `revenue_ttm: null`. Many are utilities (NEE, SO, DUK, CEG, AEP, D, SRE, XEL, EXC, PEG).
  - For some, the statements lag too. `/api/financials` ends at 2026-06-30 for WMB, PEG and CEG, and at 2026-03-31 for DUK, although its `filing_status` lists a 10-Q for 2026-09-30 filed in early November. They are correctly marked `stale: true`.
  - For COST and KR the statements are current (quarters to 11-22 and 11-07), yet the screener has no TTM.
  - My five-filter screen reported `excluded_no_ttm: 19`, so the gap is counted, but the names aren't given.
- suggestion: start with COST and KR, where Argus already has the data. For stale filers, read the missing quarter from the 10-Q itself (B-073).

### 5. The macro line is a wall of 13 releases, and the figures that matter aren't labelled
- kind: ux
- severity: medium (B-091, more evidence)
- evidence: the Dashboard's "Coming up" at 390 px and the brief's `macro.lines` run all 12-23 releases together in one paragraph.
  - Core PCE reads "0.2% (cons 0.2%) · 3.4% (cons 3.4%)" with no monthly or yearly label.
  - "PCE Price index 3.8%" and "PCE price index 0.1%" are separate entries that differ only in a capital letter.
  - "Core PCE Prices (QoQ ann.) 2.60%: above" sits beside "Core PCE Price Index: in line", which can read as a contradiction.
- suggestion: one release per line, core PCE, GDP and jobs first, the rest behind "more". Merge names case-insensitively and label the pair m/m and y/y.

### 6. The Dashboard says I'm ahead of SPY when the account is behind (B-168, more evidence)
- kind: bug
- severity: medium (existing item, awaiting a decision)
- evidence: the Dashboard shows −2.11% vs SPY −2.42%, **excess +0.31%**. With cash the account is −3.30% vs about −2.64%, so it is about 0.66 pp behind. The gap between the two answers is now about 1 pp.
- suggestion: as in B-168.

### 7. Right after a restart, the screener answers "0 matches" while prices load, and the build took 13.6 minutes
- kind: bug
- severity: low (short window; related to B-212)
- evidence:
  - At 02:25:49 UTC my five-filter screen returned `matches: 0`, with `built: true`, `building: true`, `progress: "prices for 5319 companies"`, `prices_at: null`. Seconds later the same call returned 32.
  - The build started at 02:12:09 and showed "share bases" for about 12 of those minutes. Breadth and two fear & greed parts were missing meanwhile.
- suggestion: treat the screener as waiting until `prices_at` is set. Keep the previous universe across restarts so a rebuild runs behind it.

### 8. The brief took 9.7 seconds on the first call (B-026, more evidence)
- kind: perf
- severity: low
- evidence: `/api/brief/bot0-sim` took 9.67 s at 02:12 UTC with other calls running in parallel, then 0.3 to 0.5 s later in the round.
- suggestion: as in B-026.
