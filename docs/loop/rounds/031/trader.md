# Round 031: trader (trading day, session 2026-12-03)

## Account
From `python scripts/sim.py status` at the end of the round (after this session's two trades):

| | |
|---|---|
| Account value | **$9,563.36**, −4.37% since the start (11-13); −$112.07 (−1.16%) on the session |
| vs SPY | Argus performance: TWR −4.29% vs SPY −1.79% (excess −2.50 pp). SPY was +0.04% on 12-03 |
| Cash | $3.78, plus $7.22 dividends accrued (TMUS $6.15, NVDA $1.07) |
| Invested | $9,552.37; realized P&L −$282.94 (was −$219.00; NVDA sale −$63.94); 16 trades |
| Positions (7) | SPY $4,104.30 (43.0%), ADBE $1,085.15 (11.4%), LNG $1,046.23 (11.0%), META $989.21 (10.4%), TMUS $887.11 (9.3%), INTU $778.37 (8.1%), XLV $662.00 (6.9%) |

Before the trades the account was $9,567.12 (−4.33%). The trades cost $3.76 against the close
(NVDA sold at the mid 149.215 vs the 150.57 close: −$5.78; SPY bought at 736.86 vs 739.18: +$2.02).

## What I did

**Market (12-03).** S&P +0.06%, Nasdaq 100 +0.89%, Russell 2000 −0.09%. XLK +1.84% led, XLB +1.24%,
XLI +0.83%; XLC −1.75%, XLE −1.27%, XLF −1.07%, XLV −0.72%. My stocks went the other way: every one
of them fell (META −2.91%, TMUS −2.82%, ADBE −2.24%, INTU −1.45%) while XLK rose, so the account lost
1.16% on a flat tape. Fear & greed 31.5 on 5 of 7 parts (breadth still building, B-212); momentum
11.7 (S&P 2.2% below its 125-day). VIX 18.46, 10-year 5.08% (bar for 12-03 confirmed in `/api/history/^TNX`,
coincidentally equal to 12-02's 5.076), 10Y−2Y +22 bp. Data: jobless claims 181K vs 192K, ISM services
55.8 vs 54.6 (prices 68.5, employment 48.9). Ahead: payrolls 12-04 (92K consensus), FOMC with projections
12-09, CPI 12-10. SPY 739.18 is above its 200-day (734.43, computed from Argus's 1y history), below its
50-day (754.68).

**Holdings.**
- **NVDA 150.57 (−0.76%; range 146.10–152.33).** Close stayed above my 145 exit. Research news on 12-03
  is all governance: at the Senate hearing Huang acknowledged chips are being smuggled; "Jensen Huang crisis
  may trigger a boardroom shake-up"; NVDA issued fast-vesting retention grants "after rout". Argus
  `filing_status`: 10-Q due 2026-12-04, not overdue, no NT 10-Q (correct as of 21:15 ET 12-03). Cross-check
  on EDGAR: NVDA filed its earnings 8-K (item 2.02) on 11-17 and two officer-change 8-Ks (5.02) on 11-12
  and 11-23, plus a new Form 3 insider on 12-02, but no 10-Q. None of these filings appear in Argus.
  Analyst holds 2 → 12 in two months, 182 insider sales / 0 buys in a year.
- **ADBE 217.81 (−2.24%)**, 1.3% above the 215 exit. Oppenheimer: "needs to show product adoption can drive
  revenue acceleration". Earnings 12-09 after the close (EPS est. 6.46, rev est. $6.97B). Hold to the report.
- **TMUS 168.72 (−2.82%)**: Wells Fargo downgraded to Sell on Starlink competition (Research/brief
  headline); AT&T is challenging the SpaceX spectrum deal; TMUS declared a $1.17 dividend (record 02-25,
  pay 03-11). Exit is a close < 150 or revenue growth < 5% in late January; neither is close. FY+1 EPS
  consensus 14.01 (up from 13.90 over 90 days). Hold.
- **META 627.51 (−2.91%)**, above the 560 exit; declared $0.525 dividend (record 12-14, pay 12-22). Hold.
- **LNG 323.51 (−0.79%)**, 2.2% under its 52-week high. **INTU 272.51 (−1.45%)**, between the 262 exit
  and 300 add. **XLV 182.52 (−0.72%)**, above 177. No change.

**Ideas.** See the screen below. The screener universe was rebuilding after the restart (started
02:12 UTC), so I screened after it finished.

Breadth once built (02:25 UTC): 63.6% of the top 500 above their 50-day, 62.8% above their 200-day,
261 advancers / 237 decliners, 22 new highs / 3 lows (PG, PANW, NET, MSI, TGT… vs MSTR, HBAN, LVS). Fear &
greed moved from 31.5 (5 parts) to 41.4 (7 parts) as breadth arrived (B-036).

Same screen as last round: market cap > $20B, P/E TTM 5–20, quarterly revenue growth > 10% YoY,
operating margin TTM > 20%, ROE TTM > 15%, sorted by FCF yield. 13 matches: EOG, ADBE, **CRM (new)**,
INTU, TPR, SPG, NFLX, VST, NVDA, GOOGL, MU, ORCL, VG.
- CRM: P/E TTM 15.7, revenue +13.4% (quarter to 10-31), op margin TTM 20.3%, FCF yield 9.6%. It would be a
  third software name next to ADBE and INTU (19.5% together). Added to the `candidates` watchlist; re-look
  after ADBE's 12-09 report.
- MU (P/E 10.2, revenue +379%, op margin 74.6%): I checked it against SEC quarters (Q to 09-03 $54.2B vs
  $11.3B; TTM net income $85.0B vs $863.8B market cap; TTM operating margin 99.3/133.2 = 74.6%). The screener
  is right; this is peak-cycle memory earnings, and I won't buy a cyclical at what may be the top.
- Nothing justified selling a holding for. Cash is $3.78.

**Decision: sell NVDA, put the proceeds in SPY.**
- **SELL NVDA 4.2627 sh at 149.215** (12-03 mid; $636.06; realized −$63.94 vs cost 164.215). My price exit
  didn't fire, but note 13 made holding conditional on the board/SEC story fading, and it escalated on
  12-03 (smuggling admission under oath, boardroom shake-up talk). A large accelerated filer that released
  earnings on 11-17 and still hasn't filed its 10-Q the evening before the deadline, with two officer-change
  8-Ks in between, is a risk I'd rather not carry at 6.7% of the account into payrolls/FOMC. Note 24.
- **BUY SPY 0.8685 sh at 736.8575** ($639.96). Parking the proceeds in the benchmark adds no tracking risk
  while I'm 2.5 pp behind; SPY is above its 200-day. SPY goes to 43.0% (cap 50%). Note 25 (review 12-11);
  alerts 14 (725) and 13 (700) remain the trim rules.

House rules after the trades: 7 positions (4–10), largest stock ADBE 11.4% (< 25%), SPY 43% (< 50%),
cash $3.78 (no leverage).

## Last round's changes
- **B-121 filing status: works, helped.** `/api/financials/NVDA?period=quarterly` → `stale: true`,
  `filing_status.next_due: "2026-12-04"`, `overdue: false`, `nt_filed: null`; the stock page shows "SEC filing
  10-Q due Dec 4 · quarter ended 2026-10-25". Correct at 21:15 ET on 12-03 (it is not yet overdue). Matches
  EDGAR. It was the input that made the NVDA decision possible inside Argus. The flip to "overdue" or
  "NT 10-Q" can only be checked next round. The filings list (the 8-Ks) is still missing; see findings.
- **B-208 past events leave Coming up: works.** `/api/events?portfolio=bot0-sim` puts NVDA's 12-02
  ex-dividend under `recent`; `upcoming` starts with ADBE 12-09. Dashboard Coming up and the brief's
  `dividends_upcoming` no longer list it.
- **B-220 dividends: works.** NVDA row: `last_ex_date 2026-12-02`, `trailing_12m 0.77`,
  `next_ex_date_est 2027-03-10`.
- **B-162 "*" Day P&L footnote: works, clear.** After the after-close trades the SPY row shows "+$3.52*"
  and the footnote "Traded this session: Day P&L counts shares bought from their fill and shares sold up
  to their fill…". SPY's Day % stays at +0.04% (the stock's own move); `position_day_pct` 0.086 in the API.
  The total also reconciles: header −$112.07 = `sim.py` equity 9,675.43 → 9,563.36.

## Findings

### NVDA's 8-Ks (earnings 11-17, two officer changes) and a new insider's Form 3 are invisible in Argus, and they drove an exit
- kind: feature (B-121 remainder)
- severity: medium
- evidence:
  - EDGAR submissions for NVDA (CIK 1045810) list 8-K 2026-11-12 (items 5.02, 9.01), 8-K 2026-11-17 (2.02,
    9.01, earnings), 8-K 2026-11-23 (5.02, 9.01), and Form 3 2026-12-02 (a new insider), and no 10-Q.
  - Argus shows none of them. `/api/financials/NVDA` has only `filing_status` (last 10-Q 2026-08-26, next
    due 12-04), the stock page has no filings list, and `/api/research/NVDA` has no filings section.
    Insiders (Form 4 sales) are shown, but a Form 3 (someone new becoming an officer/director) is not.
  - My sell decision rested on "earnings released 17 days ago, 10-Q still missing, two officer-change 8-Ks".
    I could only establish the first and third facts outside Argus.
- suggestion: Add a "Recent filings" list to the stock page and research (form, date, 8-K item codes decoded:
  2.02 results, 5.02 officer/director change, 4.02 non-reliance…), from the EDGAR submissions call that
  `filing_status` already makes. Flag 5.02/4.02/NT filings for held symbols in the brief.

### Day P&L header (−$112.07) doesn't match the Holdings rows (sum −$101.38) after a full sale; the sold position has no line
- kind: ux
- severity: low
- evidence: After selling all of NVDA after the close, the Dashboard reads "−$112.07 (−1.16%) last session" and
  `/api/portfolios/bot0-sim` `totals.day_pnl` −112.07. The 7 Holdings rows' Day P&L add up to −$101.38 (+3.52
  −24.91 −8.34 −29.62 −25.76 −11.48 −4.79). The $10.69 gap is NVDA sold at 149.215 vs the 151.72 prior close
  (4.2627 × −2.505). The header is right (it matches `sim.py` equity 9,675.43 → 9,563.36), but nothing on the
  page shows where the other $10.69 came from: NVDA has no row, and the "*" footnote only covers rows shown.
- suggestion: When a position was closed this session, add a "Closed this session" row (or a line under the
  table: "NVDA sold: −$10.69 Day P&L") so the rows add up to the header.

### Notes due is crowded with five notes on a stock I no longer hold, including one "overdue"; the NVDA exit alert stays live
- kind: ux (B-191, new evidence)
- severity: low
- evidence: Dashboard "Notes due · review within 7 days" after the sale shows 13 notes, 5 of them NVDA,
  each tagged "not held in bot0-sim": thesis 13 (due Dec 7), my new sell note 24 (due Dec 8), notes 23 and
  16 (due Dec 4) and note 15 "overdue since Dec 2". `/api/alerts` still has alert 8 (NVDA below 145, "NVDA
  re-entry thesis exit") `active: true`. The real holdings' theses (ADBE, INTU, SPY) are pushed down.
- suggestion: As in B-191: once a position is fully sold, offer to archive its open notes and exit alerts
  (or collapse them into one "NVDA (sold 12-03): 5 notes" line in Notes due).

### Brief headlines for NVDA are all off-topic again while Research has 20 NVDA stories (B-059)
- kind: bug (B-059, new evidence)
- severity: medium
- evidence: `argus brief bot0-sim --json` `headlines.NVDA`: "4 Monthly Dividend Stocks to Buy That Yield
  5% to 10%", "Nvidia Trading is Over 70% Cheaper On-Chain Than at Major CFD Brokers", "Argan Q3 Earnings
  Call Highlights". `/api/research/NVDA` `news` for the same evening has "NVIDIA's Jensen Huang crisis may
  trigger a boardroom shake-up", "Nvidia admits its chips reach China: What that costs shareholders" and
  "Nvidia issues fast-vesting stock grants to retain staff after rout". The one relevant brief item
  ("Holding Nvidia At $152? Some Recoveries Took Years") is filed under SPY. META's first headline is also
  the Huang testimony story. On the day I sold NVDA, the brief gave me none of the reasons.
- suggestion: Pick a holding's brief headlines by relevance (ticker or company name in the headline first),
  not by recency, and drop items that are mostly about another company.

### Analyst trend doesn't show the Wells Fargo downgrade of TMUS to Sell; no analyst-action feed
- kind: feature
- severity: low
- evidence: The brief and Research news carry "Sell T-Mobile Stock, Says Wells Fargo" (12-03 14:50 UTC,
  downgrade to Sell), and TMUS fell 2.82%. `/api/research/TMUS` `analysts.trend` 0m still reads 9 strong
  buy / 15 buy / 4 hold / **0 sell**, the same as −1m. Only the monthly snapshot is available, so a
  downgrade that moved the stock today doesn't show up as data; I found it by reading headlines.
- suggestion: Add recent upgrades/downgrades (firm, from → to, target change, date) to Research → Analysts
  and to the brief for holdings. Finnhub's upgrade-downgrade endpoint has this. Related to B-218.

### Declared dividends stay "est." with no pay date though the declaration is in Argus's own news (META, TMUS)
- kind: bug
- severity: low
- evidence: Brief headline 12-03 23:00 UTC: "Meta Announces Quarterly Cash Dividend … $0.525 … payable on
  December 22, 2026 to stockholders of record as of … December 14, 2026". `/api/portfolios/bot0-sim/dividends`
  META: `next_ex_date_est 2026-12-14`, `next_ex_date_announced: false`, event `estimated_date: true`; Coming up
  shows "Ex-dividend · est." and no pay date. TMUS declared $1.17 (record 02-25, pay 03-11) and Argus has
  `next_ex_date_est 2027-02-26`, not announced, a day off. The estimates are close, but they are labelled
  as guesses when the facts are known, and the META pay date (cash arrives 12-22) is missing.
- suggestion: When Yahoo's calendar or Finnhub's dividend endpoint has the declared dates, use them and mark
  them announced. Or, at minimum, read record/pay dates from the company's dividend press release.

### Screener and breadth unavailable for ~13 minutes after the restart (B-212)
- kind: perf (B-212, new evidence)
- severity: low
- evidence: `/api/screener` `started_at` 2026-12-04T02:12:24, `fundamentals_at` 02:25:27 (13.0 minutes,
  vs 11.4 last round). Meanwhile fear & greed read 31.5 on 5 of 7 parts, then 41.4 on 7 (a 10-point jump
  from loading alone, B-036).
- suggestion: As before, persist the built universe across restarts and refresh it in the background.

### `sim.py --dry-run` can't preview a switch (sell, then buy with the proceeds)
- kind: feature (helper)
- severity: low
- evidence: `python scripts/sim.py sell NVDA --all --dry-run` → cash_after 643.74; then `sim.py buy SPY
  --amount 640 --dry-run` → `"ok": false, "Not enough cash: … cash is 7.68"`. Each dry run starts from the
  real cash, so I can't check a two-leg rebalance before committing the first leg. Argus has no cash line
  (B-168) or what-if for sell-and-buy either.
- suggestion: Let `sim.py` take several legs in one call (`sim.py rebalance --sell NVDA:all --buy SPY:640
  --dry-run`), or let Simulate in Argus model cash from sales.

## Summary for the round lead
- Account $9,563.36 (−4.37% since the start; 2.50 pp behind SPY by Argus TWR). Session −1.16% vs SPY +0.04%.
- Traded on 12-03: sold all NVDA (4.2627 sh at 149.215, governance escalation plus 10-Q unfiled on the eve of its 12-04 deadline) and bought SPY (0.8685 sh at 736.8575) with the proceeds. Notes 24 and 25.
- Top finding: NVDA's 8-Ks (earnings 11-17, two officer changes) and a new insider's Form 3 are invisible in Argus (B-121 remainder); the new filing-status line worked and was decisive.
