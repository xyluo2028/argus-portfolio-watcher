# Round 035: trader (trading day, session 2026-12-09)

## Account
From `python scripts/sim.py status`, valued at the 12-09 close. No trades this round.

| | |
|---|---|
| Account value | **$9,536.33**, −4.64% since the start (11-13), −$36.64 on the session |
| SPY over the same sessions | −3.93% (724.75 against the 754.37 base in `equity.csv`). The account is 0.71 pp behind, from 0.29 pp |
| Argus performance (Dashboard, TWR, positions only) | −4.52% vs SPY −3.71%, excess −0.82 pp |
| Cash | $1,759.93 (18.5%), plus $7.22 dividends accrued |
| Realized P&L | −$431.04 |
| Positions | 6: SPY 3.9525 sh ($2,865, 30.0%), XLV 6.3215 ($1,162, 12.2%), LNG 3.234 ($1,046, 11.0%), META 1.5764 ($1,027, 10.8%), TMUS 5.2579 ($858, 9.0%), INTU 2.8563 ($812, 8.5%) |
| Trades | 19 in all, none this session |

Weights are of the $9,536 account, computed by hand (B-168): Argus shows SPY at 36.9% of a $7,769 "total value".

## What I did
**Market (`/api/market-context`, Markets page, brief).** FOMC day, a flat close after a round trip:
- S&P 500 +0.01% (7,258.07), Nasdaq 100 +0.60%, Russell +0.68%. VIX 20.73 (−5.0%). 10-year 4.94% (−7 bp on the card; Treasury curve 4.92%), 2s10s +14 bp.
- **Fed: hiked 25 bp to 4.25%** (calendar row: actual 4.25%, consensus 4.25%, previous 4.00%). Headlines in ADBE's research feed say stocks "erase Fed losses" into the close.
- Sectors: XLI +1.1%, XLK +0.8% led; XLV −0.7%, XLY −0.4%, XLC −0.4% lagged. XLK is below both its 50d and 200d; 9 of 11 sectors above their 50d, 7 above the 200d.
- Fear & greed 18.7, partial (5 of 7): breadth was waiting on the screener build (B-212).
- Next: **CPI 12-10 08:30** (YoY consensus 3.7%, core 2.9% vs 2.6% previous), shutdown risk 12-11, PPI 12-15, retail sales 12-16.
- SPY 724.75 is still below its 200d (~735), so the re-add trigger (alert 15) has not fired.

**Holdings** (brief, research, notes):
- **SPY +0.05%** to 724.75. Plan unchanged: re-add to ~40% on a close above 735, trim below 700.
- **XLV −0.70%** to 183.81, above its 50d (~177) and alert 12. Hold.
- **LNG −0.73%** to 323.40, 2.2% under its 52-week high ("3 Top Ranked Stocks Making New Highs"). Hold.
- **META −1.43%** to 651.17: it agreed to buy Conductor (AI coding tools). Ex-dividend 12-14. Above the 560 exit. Hold.
- **TMUS −1.32%** to 163.15: more Starlink stories ("SpaceX CFO accuses carriers of a cartel", "T-Mobile says customers barely use it"). Analysts 24 buy / 3 hold / 1 sell, the sell new this month. Above the 150 exit and its 50d (~162). Thesis (cash flow, dividend growth) intact; this is the weakest holding and the one to watch.
- **INTU +0.51%** to 284.44 (QuickBooks in Claude; Barclays conference). Between the 262 exit and the 300 add trigger. Hold.

**Candidates:**
- **ADBE: dropped.** It reported FQ4 after the close. Argus's earnings row: EPS 6.38 vs 6.46 (miss), revenue 6.866B vs 6.965B (miss), +10.8% y/y. Headlines: FY27 revenue guide disappointed. The stock fell 5.66% to 208.10 before the report, and after hours it was −3.7% more. My note 35 rule needed a hold above 215. Note 36 written and ADBE taken off `candidates`.
- **NVDA: still out.** Its FQ3 10-Q was filed 12-09, the last day of the NT 10-Q extension (NT filed 12-04), with another officer-change 8-K the same day. SEC quarters in Argus: revenue +103% y/y, but operating cash flow is 74% of net income (40% the quarter before). At P/E 14 it is cheap for a reason I can't yet check. Note 37 (review 12-17). Alert 8 (the old 145 exit) turned off: it fired every session and meant nothing any more.
- **Screener pass** (built 02:23:40 UTC, 11.4 min after its 02:12:14 start). Filter: market cap ≥ 20B, latest-quarter revenue growth ≥ 10%, TTM operating margin ≥ 20%, P/E TTM 5–25, FCF yield ≥ 3%, liabilities/equity ≤ 1.5. That left 5: INTU (held), REGN, NFLX, NXPI, NVDA. I added **NXPI** and **REGN** to `candidates`:
  - NXPI 262.06: revenue +19% y/y two quarters running, op margin 32%, P/E 20.5, above its 50d (249) and 200d (250), 21% under its 52-week high, mean target +15%. My first pick for the cash after CPI.
  - REGN 1,052: revenue +36% y/y, at a 52-week high, but 19% above its 50d and already above the mean target (−4.9%). Too extended to chase; it also overlaps XLV.
  - TEL (already on the list) 210.02 is below its 50d (214.7) and at its 200d (210.8). No.
- **Breadth once loaded:** 58% of the top 500 above their 50d, 60% above their 200d, 12 new highs vs 4 lows, advancers 249 / decliners 250. Fear & greed went from 18.7 (5 of 7) to 29.9 "Fear" (7 of 7).

**Decision: no trades.** Same plan as 12-08: keep ~18% cash through CPI (12-10) and the 12-11 shutdown deadline. A Fed that just hiked to 4.25% with core CPI expected to rise to 2.9% is not a backdrop where I want to add beta at the 12-09 mid before the print. No holding hit an exit or add trigger. Next session: if SPY closes above 735, re-add the core to ~40%; if CPI is hot and SPY breaks 700, trim to ~24%; otherwise put part of the cash into the best candidate below once breadth is readable.

## Last round's changes
- **B-233 (Dividends card counts sold positions): works.** `/api/portfolios/bot0-sim/dividends` `totals.received` 7.22 = `dividends_accrued`; `by_month` Nov 6.15, Dec 1.07; NVDA row has `closed: true`. Projected 12.35 = SPY 7.47 + XLV 4.06 + META 0.83, current holdings only. Helped: the card and `sim.py` now agree.
- **B-234 (sell notes in Notes due): works.** Before my edits, NVDA note 24 (overdue, "sold · candidates") and ADBE note 35 (this week) showed in `/notes-due`, the brief and the Dashboard. After I wrote ADBE note 36 (no review date) and removed ADBE from `candidates`, ADBE left the list; NVDA note 37 (review 12-17) is outside the 7-day window, so NVDA left too. Both are what I want. On `older`: counting pre-sale notes whose review date falls after the sale is fine with me, since "+3 older" only tells me history exists.
- **B-235 (retrospective downgrade headlines): works as far as I can see live.** The TMUS "That T-Mobile Downgrade Looks Downright Prescient" headline has no `analyst_action` (tone neutral). No new broker downgrade on my names in today's feeds, so I couldn't check that real ones are still tagged live. "Salesforce: The Sell-Off Has Gone Too Far Again (Rating Upgrade)" (a Seeking Alpha author, not a broker) carries none, which is right.
- **FOMC and CPI in Argus:** the Markets calendar has the decision with its actual (4.25%), so the outcome can be found. But see finding 2: the FOMC strip still leads with "December 8-9 · projections" as if it were ahead, there is no press conference row, the statement and projection rows are blank, and neither the brief nor the Dashboard mentions tomorrow's CPI.

## Findings
### 1. ETF look-through is empty for SPY and XLV: 52% of my portfolio is "Unclassified"
- kind: bug
- severity: high (wrong numbers on Analysis; the sector and single-stock exposure can't be read)
- evidence:
  - `/api/portfolios/bot0-sim/exposure`: `by_sector_lookthrough` is Unclassified 51.8%, Communication Services 24.3%, Energy 13.5%, Technology 10.5%. `funds_without_profile: ["SPY", "XLV"]`. `top_stock_exposure` shows META `via_etfs: 0` though SPY holds it. The Analysis page shows the same: Sectors "Unclassified 51.8%", Single-stock exposure "Via ETFs $0" on every row.
  - `/api/holdings/SPY`: `source: null, count: 0, holdings: [], notes: []`. `/api/holdings/XLV`: `source: null, count: 0`, note "SEC filing unavailable: sec https://www.sec.gov/cgi-bin/browse-edgar: HTTP 400". Same result on a second call a few minutes later.
  - The SEC N-PORT path fails for every fund I tried: XLK, SCHD (HTTP 400), VOO (HTTP 504). XLK, SCHD, VOO and QQQ still fall back to Yahoo's top 10 (`source: "yahoo", count: 10`); SPY and XLV get no fallback at all (their Yahoo fund profile is missing).
  - r026's report had a working look-through (Technology 39%, Communication Services 23%), so this is a regression or a data failure.
- expected: SPY and XLV split into sectors (XLV nearly all Health Care), with at least Yahoo's top 10 when SEC fails; a visible "holdings unavailable for SPY, XLV" note on Analysis instead of a silent "Unclassified".
- suggestion: (a) find why `browse-edgar` answers 400 (request parameters or headers); (b) when the fund profile has no top holdings, retry it rather than caching the empty answer; (c) show `funds_without_profile` on the Sectors card.

### 2. FOMC night: the decision is findable, but nothing says "the Fed hiked", and tomorrow's CPI is in neither the brief nor the Dashboard
- kind: ux / feature
- severity: medium
- evidence (21:13 ET on 12-09, after the 14:00 decision):
  - Markets calendar: the "Fed Interest Rate Decision" row is greyed, with actual 4.25% vs previous 4.00%. The "FOMC Statement" and "FOMC Economic Projections" rows are blank, and there is no 14:30 press conference row (B-094).
  - The FOMC strip still leads with "December 8-9 · projections" as if it were ahead, with no outcome (B-035).
  - At 390 px the calendar shows only Date, Time and Release; the 4.25% actual is off-screen (B-002).
  - The brief (`argus brief bot0-sim --json`) has no macro key at all: no Fed result, no CPI 08:30 tomorrow, no shutdown date (B-038). The Dashboard's "Coming up" is earnings and dividends only.
- expected: one line in the brief and on the Dashboard: "Fed +25 bp to 4.25% (12-09) · Next: CPI Thu 08:30, consensus 3.7% y/y".
- suggestion: add `macro` to the brief with the last FOMC outcome and the next 2 days' major releases; mark the FOMC strip's past meeting with its result.

### 3. ADBE's FQ4 shows "miss" on EPS and revenue while the headlines say it beat
- kind: bug
- severity: medium
- evidence: `/api/earnings/ADBE` 12-09 report: EPS 6.38 vs 6.4551 (`eps_basis: "adjusted"`, `eps_result: "miss"`, −1.2%), revenue 6.866B vs 6.965B (`revenue_result: "miss"`, −1.4%). The stock page Events row says "EPS 6.38 vs 6.46 (miss −1.2%)". In the same Argus research feed: "Adobe Systems (ADBE) Q4 Earnings and Revenues Top Estimates", "Adobe shares fall after Q4 beat as FY27 outlook disappoints", "Adobe forecast disappoints despite strong Q4 results". Yahoo's estimate trend in Research showed 6.77 for "0q". So the consensus Argus uses (Finnhub) is a different figure from the one the press compares against, and the label flips the story. This is B-119 (two consensus figures, basis unclear).
- suggestion: show the estimate's source next to the result; when two sources disagree by more than a few percent, show both or say "beat/miss depends on the estimate".

### 4. Filing status forgets the NT 10-Q once the late 10-Q is filed
- kind: feature
- severity: low
- evidence: `argus financials NVDA --json` `filing_status`: `last_filed 2026-12-09`, `nt_filed: null`, `overdue: false`. `recent_filings` in the same response lists an NT 10-Q filed 12-04 and the 10-Q on 12-09 (5 days past the 12-04 deadline, inside the extension). The status line reads as an on-time filing; I only knew it was late because of my own notes.
- suggestion: add `last_filed_late: true` and `last_nt_filed` for the last report (deadline vs filing date), and show "10-Q filed late (NT 10-Q)" on the stock page for a quarter or so.

### 5. Screener cold build: 11.4 minutes this round (B-212)
- kind: perf
- severity: medium
- evidence: `/api/screener` `started_at` 02:12:14 UTC, `built: true` at 02:23:40. Until then, `/api/market-context` `errors.breadth` was set and fear & greed read 18.7 (partial, 5 of 7); afterwards 29.9 "Fear" (7 of 7). The Markets banner now explains the wait ("started 3 min ago. A first build takes 10–15 minutes"), which is clear.
- suggestion: as before, persist `data/cache` between sessions (`scripts/cloud-session.sh`).

### 6. Argus's performance and the account disagree on both the return and SPY's return
- kind: bug (B-168 family)
- severity: low
- evidence: Dashboard "Performance vs SPY · All": account −4.52%, SPY −3.71%, excess −0.82 pp. `sim.py`/`equity.csv`: account −4.64%, SPY −3.93% (724.75 / 754.37), gap −0.71 pp. Argus's SPY base is the 11-13 mid, the account's is the 11-13 close, and Argus leaves out the cash. Both are explained in the footnote, but which number to report against SPY depends on where I look.
- suggestion: once a cash balance exists (B-168), compute the account return on value including cash and give SPY the same base.

### 7. The 10-year card's previous close is still the carried-forward 5.004 (B-238)
- kind: bug
- severity: low
- evidence: `argus quotes ^TNX`: price 4.937, `prev_close 5.004`, change −6.7 bp. The 12-07 and 12-08 history bars both have close 5.004 (r034). If 12-08's real close was not 5.004, today's "−7 bp" is wrong too. The Treasury curve on the same page says 10Y 4.92% for 12-09.
- suggestion: as in B-238, use the Treasury par curve's day-over-day change for the card, or flag identical consecutive ^TNX bars.

### 8. Analysis "Stocks / ETFs 52% / 48%" is still ETF / Stock (B-012)
- kind: bug
- severity: low
- evidence: Analysis at 1400 px: the tile is titled "Stocks / ETFs", value "52% / 48%", subtitle "ETF / Stock". `/exposure` `by_type`: ETF 51.8%, Stock 48.2%. The title and the numbers are in opposite orders.
- suggestion: label each number ("ETFs 52% · Stocks 48%").

