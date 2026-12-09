# Round 034: trader (trading day, session 2026-12-08)

## Account
From `python scripts/sim.py status`, valued at the 12-08 close. No trades this round.

| | |
|---|---|
| Account value | **$9,572.97**, −4.27% since the start (11-13), +$51.72 on the session |
| SPY over the same sessions | about −3.98% (724.36 against the 754.41 base in `equity.csv`). The account is about 0.29 pp behind, from 0.38 pp |
| Argus performance (Dashboard, TWR, positions only) | −4.07% vs SPY −3.76%, excess −0.31 pp |
| Cash | $1,759.93 (18.4%), plus $7.22 dividends accrued |
| Realized P&L | −$431.04 |
| Positions | 6: SPY 3.9525 sh ($2,863, 29.9%), XLV 6.3215 ($1,170, 12.2%), LNG 3.234 ($1,054, 11.0%), META 1.5764 ($1,041, 10.9%), TMUS 5.2579 ($869, 9.1%), INTU 2.8563 ($808, 8.4%) |
| Trades | 19 in all, none this session |

## What I did
**Market (`/api/market-context`, Markets page).** It was a mixed rebound day: S&P 500 +0.48%, Nasdaq 100 +0.90%, Russell −0.32%.
- VIX 21.83 (−6.1%). The 10-year yield is 5.00% and 2s10s is +18 bp.
- Sectors: XLC +1.7% and XLK +1.5% led. XLB −1.1% and XLU −1.0% lagged. XLV −0.1%.
- Breadth arrived at 02:25 UTC: 59% of the top 500 are above their 50d and 60% above their 200d, 13 new highs vs 6 new lows. Fear & greed went from 19.8 (5 of 7 parts) to 30.8 (7 of 7) once breadth loaded.
- Calendar: the **FOMC decision is on 12-09**, and the calendar's consensus is a hike to 4.25% from 4.00%. CPI is on 12-10 (YoY consensus 3.7%, core 2.9%), then PPI 12-15 and retail sales 12-16.
- SPY closed at 724.36. My numbers from Argus's 1y history: still 1.4% below its 200d (735.02) and 3.7% below its 50d (752.06).

**Holdings** (brief, research, 1y history):
- **INTU +3.37%** to 283.00: Intuit and Anthropic launched QuickBooks and Accountant tools in Claude. Research tone on Intuit items is 9 positive / 2 negative. It is above the 262 exit and below the 300 add trigger (alert 10), and still 9% below its 50d. No change.
- **TMUS −2.09%** to 165.34: more Starlink coverage ("That T-Mobile Downgrade Looks Downright Prescient"). The 15% dividend raise is the offsetting point. It is still above its 50d (161.98) and the 150 exit (alert 5). Thesis intact, hold.
- **LNG +1.63%** to 325.79, 1.5% under its 52-week high and well above its 50d of 295.6. **META +1.54%** to 660.62, back above its 50d (658.5); ex-dividend 12-14.
- **XLV −0.13%**, above its 50d of 179.7. **SPY +0.45%**.
- Fired alerts: only NVDA alert 8 (watchlist, not held, 129.86 ≤ 145). Neither SPY alert fired: 15 is ≥ 735 and 13 is ≤ 700.

**Ideas.** I ran a screener pass once the universe finished building: market cap > $20B, quarterly revenue growth > 8%, TTM operating margin > 20%, P/E TTM 5–20, FCF yield > 4%.
- It returned CRM, SPG, ADBE, EOG, INTU, TEL and TPR.
- CRM and ADBE are already on `candidates`. I added **TEL** (P/E 19.1, revenue +15%, op margin 20%, beta 1.1).
- ADBE reports on 12-09 after the close. I wrote re-entry plan note 35 (review 12-10): re-buy ~$800 only if revenue growth is ≥ 10%, op margin ≥ 33%, and the price holds above 215.

**Decision: no trades.** My plan from 12-07 (note 30) was to hold ~18% cash through the FOMC and CPI and redeploy afterwards.
- Nothing has changed that plan. SPY is still below its 200d, and the re-add trigger (735) didn't fire.
- A hike is the consensus for tomorrow, and breadth is decent but not strong enough to front-run the decision.
- No holding hit an exit, and no holding hit an add trigger.

At the 12-09 or 12-10 session I'll redeploy into SPY if it closes above 735. I'll re-buy ADBE if the report clears note 35's bar. Otherwise I'll look at CRM or TEL for one new position.

## Last round's changes
- **B-221 (closed-in-session line): works.**
  - On the 12-08 session, `closed_today` is `[]` in both `/api/portfolios/bot0-sim` and the brief, and the Dashboard has no "Closed this session" line.
  - The six rows sum to `totals.day_pnl` exactly: 12.73 − 1.52 + 16.91 + 15.80 − 18.56 + 26.36 = 51.72.
- **B-229 (newest note per symbol): works, and helped.**
  - `theses_due` has 5 rows (SPY 30 +4 older, META 28, TMUS 34, XLV 32, INTU 33), all `this_week`. That is down from 12.
  - INTU's note 33 (due 12-15) is now in the window, as expected. LNG's 12-18 review is outside it.
  - On the open question I think the behavior is right: a newer note supersedes the review date of older ones. But see finding 2: a sell note's review date (with a re-entry plan) disappears entirely.
  - My new ADBE note 35 appeared at once with `held: false, older: 0`.
- **B-227 (alerts_fired): works.** The brief's `alerts_fired` lists NVDA alert 8 with `held: false, lists: ["candidates"]`. It matches the Dashboard's "Alerts this session" card (NVDA only) and `/api/alerts` `fired`.

## Findings

### 1. Dividends card drops income from a position sold after its ex-date ($6.15 vs $7.22 on the Dashboard)
- kind: bug
- severity: medium
- evidence:
  - The Analysis → Dividends card and `/api/portfolios/bot0-sim/dividends` show `totals.received` 6.15, labelled "2026 so far (est.) from ex-dates you held through". `by_month` has November 6.15 and December received 0.
  - But I held NVDA 4.2627 sh from 11-23 to 12-03 through its 12-02 ex-date at $0.25 a share: `/api/events` `recent` lists it, `held: true, amount 1.0657`.
  - The Dashboard performance footnote and `/api/portfolios/bot0-sim/performance` `dividends_accrued` both give **7.22**, which is 6.15 + 1.07. `sim.py` also counts 7.22.
  - The Dividends card only iterates current holdings, so a dividend earned before a full sale vanishes. On 12-02 (B-220) the same NVDA dividend was counted while NVDA was still held.
- suggestion: build "received" and `by_month` from ex-dates held through across all recorded lots, including closed positions (e.g. a "sold" row or a footnote line), so the total matches `dividends_accrued`.

### 2. A sell note's review date (with its re-entry plan) silently drops out of Notes due
- kind: ux
- severity: low
- evidence:
  - ADBE note 31 is the 12-07 sell note. It holds my re-buy criteria for after the 12-09 report, with `review_on` 2026-12-10. NVDA note 24 (sell, `review_on` 12-08) is the same case.
  - Neither appears in `/api/portfolios/bot0-sim/notes-due` or the brief, though both symbols are on `candidates`.
  - `notes_due` treats notes written before the last sell as being "about the closed position". The sell is stamped 21:00 on the session and the note was created at 02:16 the next day, after it, so the cut must use the recording time.
  - I had to write a new note (35) to get the reminder back.
- suggestion: keep a closed symbol's note when its review date is after the sell date, or when the note was written in the same round as the sell. Alternatively, show it as `closed_position: true` rather than hiding it.

### 3. A commentary headline about an old downgrade is tagged as a new analyst downgrade
- kind: bug
- severity: low
- evidence:
  - `/api/research/TMUS` scores "Musk: Second SpaceX Launchpad Operational 'Next Month.' That T-Mobile Downgrade Looks Downright Prescient" (12-08 18:30) as `analyst_action: "down"`, tone −1.
  - No broker acted on 12-08. It refers back to the 12-04 Wells Fargo cut. It is one of TMUS's two brief headlines, so it reads like a second downgrade.
  - B-226/B-230 family.
- suggestion: only set `analyst_action` when the headline names a broker plus an action verb ("cuts", "downgrades to", "initiates"). Leave out "that downgrade" and "the downgrade" retrospectives.

### 4. The brief's META headline describes the previous session's move
- kind: ux
- severity: low
- evidence:
  - The brief for the 12-08 session lists "Meta Stocks Climb 3.98% as Muse AI Agent Launches Across the European Union" (published 12-08 18:37 UTC).
  - META rose 3.98% on **12-07** (625.70 → 650.60 in `/api/history/META`) and +1.54% on 12-08.
  - Read as session news, it misstates today's move by 2.4 pp.
- suggestion: when a headline quotes a percentage move that doesn't match the session's change (±0.5 pp) but matches the previous session's, drop it or tag it "(prior session)".

### 5. Argus's value still excludes the 18% cash (B-168)
- kind: feature
- severity: medium
- evidence:
  - The Dashboard "total value" is $7,805.82 against an account of $9,572.97.
  - The Analysis "Largest position" shows SPY at 36.7%, where it is 29.9% of the account. The Risk VaR (−$111) is on positions only.
  - To check the house rules (≤ 25% per stock, SPY ~30%), I recompute every weight from `sim.py`. This round's whole decision was "hold the cash", and Argus can't show it.
- suggestion: a per-portfolio cash line included in value, weights and risk (see B-168, for a human).

### 6. Screener cold build took 13.2 minutes; fear & greed moved 11 points when breadth arrived (B-212)
- kind: perf
- severity: low (known; evidence only)
- evidence:
  - `/api/screener` showed `started_at` 02:12:11 UTC, `built: true` at 02:25:22, and prices at 02:25:24.
  - The Markets banner was accurate throughout ("building (share bases), started N min ago").
  - Fear & greed was 19.8 (5 of 7) before breadth and 30.8 (7 of 7) after.
- suggestion: persist `data/cache` between cloud sessions (for a human), as noted on B-212.

### 7. Yield curve end labels collide at the 30Y point
- kind: ux
- severity: low
- evidence: Markets (1400 px), Treasury yield curve chart: the right-edge labels "today 5.38%" and "1 month ago 5.26%" sit on top of each other with no gap, because the two 30Y values are 12 bp apart.
- suggestion: nudge colliding end labels apart vertically, or drop them since the table below has the values.

### 8. 10-year yield card shows "+0 bp" from a bar whose open and close equal the prior close (unconfirmed)
- kind: bug
- severity: low
- evidence:
  - `argus quotes ^TNX` returns price 5.004, prev_close 5.004, open 5.004, high 5.012, low 4.967.
  - `/api/history/^TNX` has the 12-07 bar at o 5.004 / c 5.004 and the 12-08 bar at o 5.004 / c 5.004. Three identical prints to the thousandth on a day that ranged 4.5 bp looks like a carried-forward value.
  - Treasury's par curve gives the 10Y at 5.01 for 12-08 but has no 12-07 point on the page to compare.
- suggestion: cross-check ^TNX's 1D change against the Treasury curve's previous-day 10Y, and flag "unchanged" when the open, close and prior close are identical.

## Recommendations (day off only)
Not applicable: this was a trading day.
