# Round 029: trader (trading day, session 2026-12-01)

## Account

From `python scripts/sim.py status` after this round's two orders:

| | |
|---|---|
| Account value | **$9,645.16**, −3.55% since the start (11-13); +$83.51 on the session |
| SPY over the same sessions (`sim.py` basis, close 754.37 on 11-13 to 739.05) | −2.03%, so I'm 1.52 pp behind (was 1.54 pp) |
| Argus performance (`/api/portfolios/bot0-sim/performance?range=all`) | TWR −3.47% vs SPY −1.81%, excess −1.66% (leaves out cash) |
| Cash | $7.68, plus $6.15 TMUS dividend accrued (pays 12-10) |
| Realized P&L | −$219.00 (was −$203.49; the XLV trim realized −$15.51) |
| Trades | 14 in total, 2 this session |

| Symbol | Weight | Close 12-01 | Gain or loss on cost |
|---|---|---|---|
| SPY (4.684 sh) | 35.9% | 739.05 | −0.8% |
| ADBE | 11.5% | 223.14 | −7.4% |
| LNG | 10.8% | 320.22 | +3.6% |
| META | 10.6% | 647.97 | +2.1% |
| TMUS | 9.3% | 170.31 | −0.5% |
| INTU | 8.1% | 273.72 | −2.3% |
| NVDA | 6.9% | 156.67 | −4.6% |
| XLV (3.627 sh) | 6.8% | 180.79 | −3.9% |

House rules: every stock under 25%, SPY 35.9% (cap 50%), 8 positions, no leverage.
Account check: 7.68 + 9,631.33 + 6.15 = 9,645.16, and −203.49 + (182.535 − 188.175) × 2.75 = −219.00. Both match.

## What I did

**Market (12-01 session, `/api/market-context`, Markets page):**
- S&P 500 +0.81% to 7,404.20, Nasdaq 100 +1.69%, Russell 2000 +0.54%. XLK +2.3% led; XLV −1.4% and XLP −0.8% lagged (rotation out of defensives).
- VIX 19.26 (−12.3%), 10-year 5.05% (+13 bp). 9 of 11 sectors above their 50-day, 6 above their 200-day.
- Macro: ISM manufacturing 55.4 vs 55.0, prices 70.2 vs 71.4, JOLTS 7.74M vs 7.44M. Ahead: ISM services 12-03, payrolls 12-04 (consensus 92K), FOMC 12-09, CPI 12-10.
- Fear & greed 29.8 "Partial (5 of 7)" until the universe built (see below). I checked momentum by hand: ^GSPC 7,404.20 vs its 125-day average 7,571.7 from `/api/history/^GSPC?period=1y` is −2.21%, as the card says.
- **The yield curve card is gone** (finding 1), so I had no 2y/3m view this round.
- SPY: close 739.05, **above its 200-day 733.89** (computed from `/api/history/SPY?period=1y`) for the first time since my 11-20 trim; still below the 50-day 755.94. Alert 7 (SPY ≥ 733) fired.

**Holdings:**
- **SPY:** the re-add trigger from notes 12 and 19 is met.
- **XLV** −1.4% to 180.79. Health care is no longer a top-three sector on 1M (XLV −2.2% vs XLC +11.0%, XLY +5.2%, XLI +1.6%), which is half of note 5's exit. It's still above its 50-day (178.24), so the other half isn't met. The reason for the tilt (defensive while tech breaks down) is fading as XLK bounces +5.4% on the week.
- **ADBE** −1.5% to 223.14, above my 215 exit; reports 12-09 after the close. News in Argus is the Adobe holiday-spending data and "worst November since 2008" pieces, nothing company-specific. Hold into the report (note 20).
- **NVDA** +2.7% to 156.67, above the 145 exit. Goes ex-dividend 12-02. The 10-Q for the quarter ended 10-25 is still not in Argus (`/api/financials/NVDA` latest 2026-07-26, 129 days old, `stale: false`, B-121). Hold; the 12-04 deadline rule stands.
- **LNG** +2.9% to 320.22, **META** +2.3%, **INTU** +1.2% (273.72, exit 262), **TMUS** +0.7%. All theses intact, no exit near.
- Risk (`/api/portfolios/bot0-sim/risk`): beta 0.69, vol 15.4%. ADBE–INTU correlation 0.71, so my two software names (19.6% together) behave like one position.

**Ideas:** after the universe built, I ran the r028 screen again (P/E TTM 8–22, quarterly revenue growth ≥ 10%, net margin ≥ 15%, market cap ≥ $20B; 28 matches, 17 excluded for no TTM). It returned the same mostly bank, energy and commodity list (EOG, MU, PNC, GS, HBAN…) plus ADBE, INTU, NVDA and LNG, which I already own. GOOGL (15.6x), NFLX (17.0x) and CRM (16.6x) are the only new-to-me quality names. With $7.68 in cash, none of them is worth selling a holding for this week. Watchlist mover: RCL +3.2%.

**Trades (both at the 12-01 mid):**

| Side | Symbol | Qty | Fill | Amount | Why |
|---|---|---|---|---|---|
| SELL | XLV | 2.75 | 182.535 | $501.97 | Fund the SPY re-add from the holding whose thesis has weakened most (note 21). The mid is above the 180.79 close. |
| BUY | SPY | 0.7057 | 736.84 | $519.99 | The price trigger is met: a close above the 200-day (note 22). It restores the core I trimmed on 11-20 (SPY → 35.9%). The mid is below the close. |

- Records: notes 21 (XLV trim) and 22 (SPY thesis, review 12-11). Alert 14 added: SPY ≤ 725 (back under the 200-day by 1%) means trim back to ~30%. Alert 7 switched off, since it has done its job.
- XLV keeps alert 12 (≤ 177, about its 50-day); a close below the 50-day means a full exit.

**Plan for 12-02:** NVDA exits on a close below 145, or an NT 10-Q or a missed 12-04 deadline. INTU exits below 262. No new buys before payrolls unless something breaks. Cash is $7.68, so any new idea has to replace a holding.

## Last round's changes

- **B-214 (fear & greed price strength scales with net highs): works.** Once the universe built (02:24:45 UTC), `/api/market-context` `breadth.stocks` had 7 new highs and 0 lows of 500. Price strength reads **57.0**, "7 new 52-week highs vs 0 new lows (net +1.4% of 500)", which is 50 + 50 × 7 / 50. Under the old formula it would have read 100. The headline 38.2 "Fear" is the plain mean of the seven components (267.6 / 7). It moved from 29.8 (partial, 5 of 7) to 38.2 when breadth loaded, which is the two breadth parts arriving, not a saturated score. Helped: the score now matches what I see (a narrow, fearful tape with a handful of highs).
- **B-215 (SEC operating income for seasonal companies): works.** LYV `operating_margin_pct` is 3.23 with source `sec`. A second seasonal name, FUN (Six Flags), has annual operating income for every year (2025 −$1,375M, 2024 $311M) and a derived Q4'25 of −$24.9M. Its operating margin is −18.8%, labelled SEC, consistent with its −31.9% net margin.
- **B-212 (building notice with stage and age): works.** Markets showed the amber notice "Breadth (and the fear & greed parts that use it) is waiting: screener universe building (share bases), started 3 min ago. A first build takes 10–15 minutes.", separate from the red banner. `/api/screener` had `started_at` and `waiting`, and the age counted correctly (1 min at 02:13:35, 6 min at 02:19:08). The build still took **12.2 minutes** (02:12:34 to 02:24:45), so breadth was unavailable for most of my round (finding 4).
- **Preflight `quotes` error ("yahoo quote batch: 'quoteResponse'"): not seen.** It wasn't in `errors` at 02:13 or 02:25, and every gauge had a 12-01 value.

## Findings

### 1. The yield curve card has vanished: Treasury's CSV endpoint returns 404 for both years, and one failing year drops the whole curve
- kind: bug
- severity: medium. I had no 2y, 3m or 10y–2y spread this round; the 10-year gauge is the only rate left.
- evidence:
  - `/api/market-context`: `yield_curve: null`. `errors.curve` is "treasury: Client error '404 Not Found' for url '…/daily-treasury-rates.csv/2025/all?type=daily_treasury_yield_curve&field_tdr_date_value=2025…'".
  - On r028 (11-30) the same card worked: 10y–2y +19 bp.
  - The 2025 URL isn't the root cause. I fetched both years by hand and **2026 returns 404 too**. Treasury appears to have moved or retired the CSV export. The XML feed (`…/pages/xml?data=daily_treasury_yield_curve&field_tdr_date_value=2026`) also returns 404, while the HTML `TextView?type=daily_treasury_yield_curve&field_tdr_date_value=2026` returns 200.
  - `backend/argus/providers/macro.py` `treasury_curve()` loops `for y in (year - 1, year)` and calls `raise_for_status()` on each. So last year's URL is always tried first and named in the error, and one bad year throws away a good one. The memo caches nothing on failure, so the card simply disappears.
  - Markets just drops the card (`{m.yield_curve && <YieldCurve …/>}`). The only trace is raw httpx text in the red banner.
- suggestion:
  - Point the fetch at a working Treasury source (the TextView page, or the current CSV/XML path), or fall back to Yahoo ^IRX / ^FVX / ^TNX / ^TYX for a 4-point curve.
  - Fetch the years independently: the current year alone is enough for today's curve.
  - Keep the last good curve with its date ("as of 11-30, Treasury unavailable") rather than hiding the card.

### 2. Markets overflows sideways on a phone because the raw error URL doesn't wrap
- kind: ux (evidence for B-158)
- severity: low
- evidence: `scripts/screenshot.py /markets --width 390` reported `horizontal_overflow: true`. In the screenshot, the red banner's Treasury URL (`…type=daily_treasury_yield_curve&field_tdr_date_value=2…`) runs off the right edge. At 1400 px there's no overflow. The banner also carries httpx's "For more information check: https://developer.mozilla.org/…" line.
- suggestion: show a short message ("Yield curve: Treasury didn't answer (404)") and keep the URL for logs. Failing that, `overflow-wrap: anywhere` on the banner.

### 3. NVDA's 10-Q is due ~12-04 and Argus still shows statements 129 days old as `stale: false`
- kind: feature (evidence for B-121)
- severity: medium. My NVDA exit rule includes "NT 10-Q or a missed 12-04 deadline", and Argus can't tell me either.
- evidence: `/api/financials/NVDA?period=quarterly` has `latest_period` 2026-07-26, `latest_period_age_days` 129, `stale` false (128 last round). The stock page and brief say nothing about a pending or late filing.
- suggestion: as B-121. Show the next 10-Q/10-K due date from the fiscal calendar, and flag "not filed" or NT 10-Q on holdings. At minimum, mark statements older than about 100 days as stale.

### 4. Breadth still unavailable for the first 12 minutes of the round (B-212 evidence)
- kind: perf (evidence for B-212)
- severity: medium
- evidence: `/api/screener` `started_at` 02:12:34, `fundamentals_at` 02:24:45, so 12.2 minutes at the "share bases" stage almost the whole time. Fear & greed read 29.8 (5 of 7) until then, against 38.2 once built. The notice itself is now good (see B-212 above).
- suggestion: as the r028 summary says, persist the screener universe or `data/cache` across restarts, so breadth comes back from the last build (marked "as of" that build) while the new one runs.

### 5. Holdings "Day %" isn't the stock's move after a same-session trade (XLV −0.96% vs −1.37%, SPY +0.76% vs +0.84%)
- kind: ux (evidence for B-162 / B-174)
- severity: low
- evidence:
  - Dashboard Holdings after my two fills: XLV Day % **−0.96%**, but the XLV header and `/api/market-context` say −1.37% (183.30 → 180.79). SPY shows **+0.76%** against its +0.84% move.
  - The Day P&L dollars are right. XLV −$11.21 = 3.627 × (−2.51) + 2.75 × (182.535 − 183.30). The brief's session P&L, +$83.51, also reconciles (sold shares counted at the fill, bought shares from the fill).
  - So the percent is a flow-weighted figure under a column that reads as the stock's change.
- suggestion: show the stock's own change in "Day %", and put the position's P&L-based return elsewhere ("position day return"), or footnote rows with a same-day trade.

### 6. Stock page first open: chart, Company and Peers still "Loading…" after 4 s (XLV)
- kind: perf
- severity: low
- evidence:
  - `screenshot.py /t/XLV --full --settle 4` during the screener build showed "Loading 1Y chart…", Company "Loading…" and Peers "Loading…" with an empty chart area.
  - A second open loaded fully. Cold timings for another ETF (IBB): `/api/peers` 4.37 s, `/api/fundamental-series` 1.14 s, `/api/profile` 0.89 s, `/api/history` 0.76 s, `/api/financials` 502 (ETF, B-092). TMUS: profile 2.28 s, peers 3.16 s.
  - The price chart shouldn't wait behind those calls.
- suggestion: render the price chart as soon as `/api/history` returns. Load peers, profile and fundamental-series lazily, and skip the financials request for ETFs (B-092).

### 7. Notes due lists seven notes, mostly superseded ones (INTU ×2, NVDA ×3, SPY ×2)
- kind: ux (evidence for B-127)
- severity: low
- evidence: the Dashboard "Notes due · review within 7 days" shows notes 14, 9, 13, 16, 15, 19 and 12. Notes 9, 15 and 12 were replaced by later notes on the same symbol (note 15, "due Dec 2", is a 11-25 hold note). It's a full screen of text before I reach the sector chart.
- suggestion: as B-127. Show only the newest note per symbol, or collapse older ones under "+2 older"; one line per note with "expand".

### 8. Economic calendar: CPI, Core CPI and PPI each appear twice with no MoM/YoY label
- kind: ux (evidence for B-091)
- severity: low
- evidence: `/api/market-context` `calendar.events` 12-10 has "Core CPI" previous 0.3% and "Core CPI" previous 2.6%, plus "CPI" 3.7% and "CPI" 0.4%. 12-15 has PPI ×2 and Core PPI ×2, and 12-16 has Retail Sales 0.2% and 6.82%. Same names, no period, so I have to guess which is which.
- suggestion: append the period from Nasdaq's event name (MoM / YoY) and order MoM first.
