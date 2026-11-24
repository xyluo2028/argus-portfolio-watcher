# Round 023: trader (trading day, session 2026-11-23)

## Account
From `python scripts/sim.py status` after this round's one buy, valued at the 11-23 close.
- Account value **$9,436.78**, return since the start **−5.63%** (before trading: $9,433.22, −5.67%).
- SPY from my 11-13 fill (752.66) to the 11-23 close (722.29) is **−4.03%**; close to close from 11-13 (754.37) it is −4.25%. The account is now **about 1.4–1.6 pp behind SPY** (it was 0.6–0.8 pp ahead after 11-20). Reason: I trimmed SPY and sold NVDA at the 11-20 low, and then the S&P had its best day since April 2025 (+4.7%) and NVDA rose 31.5%.
- Session change on positions: +$211.40 (+2.98%) vs SPY +4.71%, before my buy.
- Dashboard (time-weighted, positions only): return −5.62%, SPY −4.04%, excess −1.59%, max drawdown −8.54%.
- Cash **$1,425.60** (15.1%). Invested $8,011.17. Realized P&L −$203.49. No dividends accrued. There are 10 trades in all, 1 of them this session.

| Symbol | Qty | Avg cost | Close 11-23 | Day | Value | % of account |
|---|---|---|---|---|---|---|
| SPY | 3.1501 | 752.66 | 722.29 | +4.71% | $2,275.29 | 24.1% |
| XLV | 6.377 | 188.175 | 179.42 | +1.23% | $1,144.16 | 12.1% |
| ADBE | 4.9821 | 240.86 | 223.98 | +2.88% | $1,115.89 | 11.8% |
| LNG | 3.234 | 309.21 | 295.46 | +0.21% | $955.52 | 10.1% |
| META | 1.5764 | 634.35 | 597.60 | +6.55% | $942.06 | 10.0% |
| TMUS | 5.2579 | 171.17 | 166.36 | +0.46% | $874.70 | 9.3% |
| NVDA (new) | 4.2627 | 164.215 | 165.05 | +31.48% | $703.56 | 7.5% |
| Cash | | | | | $1,425.60 | 15.1% |

House rules are all met:
- No stock is above 25% of the account. SPY is at 24% (the ETF limit is 50%).
- 7 positions (4 to 10 allowed), no leverage.
- Every position has a thesis note. The NVDA re-entry has a new one (note 13, review 12-07).

## What I did
**Market (`/api/market-context`, as of 11-23):**
- It was a relief rally after a seven-session slide. The S&P 500 rose 4.73% and the Nasdaq 100 6.86%. XLK gained 8.97%; XLE (−1.1%) and XLP (−0.1%) were the only sectors down.
- Breadth (500 largest US stocks, once the universe loaded): **420 advancers vs 78 decliners**. 51% are above their 50-day (41% on 11-20) and 53% above their 200-day. There was 1 new high (DGX) and 2 new lows.
- Fear & greed is **15.7, "Extreme fear"** with all 7 components (5.1 with 5 of 7 before breadth loaded). VIX is 26.6, down 6.4%, and the curve is still inverted (VIX ÷ 3-month VIX 1.04). The 10-year yield is 4.92%.
- SPY closed at 722.29, still **1.4% below its 200-day (732.76)**. My re-add rule (alert 7, SPY ≥ 733) has not triggered.
- Coming up: CB confidence (11-24), and PCE, GDP, durable goods and claims all on 11-25 because of Thanksgiving. The FOMC meets 12-09, the same day as ADBE's report.

**Holdings:** every thesis is intact, and no exit alert fired.
- **META +6.6%** to 597.60, now 6.7% above its 560 exit.
- **ADBE +2.9%** to 223.98, 4.2% above its 215 exit.
- **SPY**: still below its 200-day, so the trimmed shares stay in cash for now.
- **XLV +1.2%**: above its 50-day and 200-day.
- **LNG +0.2%** while XLE fell 1.1%.
- **TMUS +0.5%**: it goes ex-dividend 11-25 ($1.02, about $5.36 on my shares).
- No holding reports earnings in the next 7 days.

**Ideas:**
- **The screen:** `POST /api/screener` with market cap > $20B, P/E TTM 5–20, latest-quarter revenue growth > 10%, TTM operating margin > 20% and TTM ROE > 15% returned 14 names: VG, EOG, MU, ADBE, GOOGL, INTU, TPR, VST, NFLX, ORCL, SPG, SCCO, LNG and NXPI.
- **GOOGL** (P/E TTM 14.7) isn't as cheap as it looks: its forward P/E is 18.4 and its net margin 50%, so the trailing EPS is inflated by one-off gains (B-071). FCF TTM is only $19.7B on a $3.5T market cap. Passed.
- **INTU** rose only 1.9% on a +4.7% tape and hasn't built the base my note 9 asks for. Passed. Note 9 stays, with review on 12-04.
- **NVDA:** Research → News for the 11-23 session shows the board reinstated Jensen Huang as CEO. The stock rose 31.5% to 165.05 (range 156.93–171.50).
  - That reverses the governance risk that broke my thesis on 11-20.
  - The fundamentals I bought for haven't changed. P/E TTM is 17.7 (0th percentile of its 5-year range in Argus). The FY+1 EPS consensus is 16.61, up from 15.91 seven days ago, which is about 9.9x. Latest-quarter revenue is +93% YoY.

**Trade:**
1. **BUY NVDA 4.2627 at 164.215**, the 11-23 mid, for $700.
   - Reason: the specific risk that triggered my exit has reversed, and the valuation is still at the bottom of its range. Thesis note 13 has the details.
   - I sized it at 7.5% rather than the original 10%. I'm buying after a +31% day, and there are new risks: the reinstatement was political, an SEC-probe headline is out, lawmakers are set to question Huang, analyst holds went from 2 to 12 in a month, and insiders made 172 sales and no buys.
   - Exit: a close below 145 (alert 8) or next-quarter revenue growth below 40%.
   - I'll add toward 10% if it holds above 156.93 through the PCE release.
   - The mid sat 0.5% below the close, so the fill shows a small gain on day one.

No other trades:
- I'm holding the SPY re-add until SPY is back above its 200-day; a single thrust day doesn't change the rule.
- Cash of 15% is a cushion through PCE and the holiday week.

Being honest about the result: last round's rule-based sells cost me about 2 pp against SPY in one session.

## Last round's changes
- **B-188 (QSR P/E with exchangeable minority units): works for QSR and LNG; ESRT is wrong (finding 1).**
  - QSR: the screener's `pe_ttm` is **17.14** (`net_income_ttm` 1.969B), and `/api/fundamentals/QSR` says 17.15. Fixed.
  - LNG: **19.86**, unchanged.
  - PWP: screener 26.4 vs 31.1 on the stock page. LB: 64.7 vs 54.0. Both look like the known window difference (B-186).
  - ESRT: the screener shows a P/E of 120 for a company that lost money over the TTM.
- **B-117 (Day P&L keeps in-session sells): consistent.**
  - The `/performance` step for 11-20 is 7,096.21 + 1,875.49 − 9,209.06 = **−237.36**, which matches the −237.35 shipped.
  - The 11-23 step before my buy (7,307.62 − 7,096.21 = +211.40) equals `day_pnl` +211.40. After the buy, `day_pnl` is +214.96, which also equals the step (8,011.17 − 700.00 − 7,096.21).
  - I couldn't see the Dashboard card for 11-20 any more, because the last session is now 11-23.
- **B-190 / B-105 (Research → News keeps the last session): works.**
  - `/api/research/<sym>`: NVDA has 35 items, 28 of them from the 11-23 session (including the reinstatement). META has 35 (33 from 11-23). LNG has 22 (4 from 11-23, plus 11-17 to 11-20). TMUS has 25 (6 from 11-23), ADBE 25 (4) and XLV 25 (9).
  - NVDA and META were brief movers (watchlist_movers).
  - This is exactly what let me make today's NVDA decision. Last round I couldn't see why NVDA fell.
  - Relevance is still poor (finding 4).
- **B-187 (chart end label covers an axis tick): it's back** (finding 3).
- **B-189 (DVA, PAA, WES, BRK.B missing from the screener): not a real gap** (finding 2).

## Findings

### 1. Screener P/E TTM is 120 (positive) for ESRT, which lost money over the TTM; the stock page has no P/E (EPS TTM −0.01)
- kind: bug
- severity: medium (a loss-maker passes any P/E filter, and its net income TTM matches no figure Argus shows)
- evidence:
  - The ESRT row from `POST /api/screener {"filters":{"market_cap":[1e9,2e9]},"limit":500}` has `pe_ttm 120.03`, `net_income_ttm 12,968,000`, `ttm_through Q3 2026` and `market_cap 1.557B`.
  - `argus financials ESRT --json` gives quarterly net income of 5.895M (Q3 2026), −39.554M (Q2), 2.995M (Q1) and 32.172M (Q4 2025). Those sum to **1.508M**, not 12.97M. Diluted EPS sums to 0.02 − 0.15 + 0.01 + 0.11 = **−0.01**.
  - `/api/fundamentals/ESRT` gives `eps_ttm −0.01` and `pe_ttm null`.
  - ESRT is a REIT with exchangeable OP units, one of the 8 names B-188 changed. My guess is that consolidated profit was used for some quarters and the parent's share for others, or that the preferred dividends were dropped.
- suggestion: in the B-188 path, compute TTM profit on one basis for all four quarters. When the diluted EPS sum is ≤ 0, set `pe_ttm` to null whatever the consolidated figure says. Add an ESRT fixture.

### 2. The screener silently caps results at 500 rows; B-189 ("DVA, PAA, WES, BRK.B missing") was this cap, not a universe gap
- kind: bug (ux)
- severity: medium (a user or bot concludes a stock isn't covered, and B-189 sits in the backlog as a false bug)
- evidence:
  - `POST /api/screener {"filters":{},"limit":6000,"include_otc":true}` returns `matches 5249` but only **500 rows**: `app.screen_stocks` applies `min(limit, 500)`, and the response doesn't flag the truncation. There's no offset parameter.
  - With market-cap buckets small enough to fit under 500, all of them are present: DVA ($10.0B, bucket 1e10–1.5e10), PAA ($16.8B) and WES ($16.7B, bucket 1.5e10–2.5e10).
  - Berkshire is there as **`BRK-B`** ($1.2T, P/E TTM 15.8). Last round searched for "BRK.B".
- suggestion:
  - Return `truncated: true` and the applied limit when `matches > len(rows)`, and accept an `offset`.
  - Accept `BRK.B` as an alias of `BRK-B` in screener lookups and search.
  - Close B-189 as not a bug.

### 3. Since-start TWR drops 0.20 pp just because I bought a stock that rose from fill to close (in-session buy treated as a start-of-day flow)
- kind: bug
- severity: medium (the headline return and the excess vs SPY move with trades that made money on the day)
- evidence:
  - `GET /api/portfolios/bot0-sim/performance` before the NVDA buy: 11-23 `twr_pct −5.418`, `excess_pct −1.383`.
  - After `sim.py buy NVDA --amount 700` (filled at 164.215, closed at 165.05, so +$3.56): `twr_pct −5.622`, `excess_pct −1.587`. The Dashboard shows "Return −5.62% · Excess −1.59%".
  - The day's return became 214.96 / (7,096.21 + 700) = 2.757% instead of 2.979%. The $700 is counted as if it was invested all session, though it was only exposed from the fill to the close.
  - The same weighting is behind B-174: the "Portfolio vs SPY, last session" tile now reads SPY **+4.30%** while SPY rose 4.71%.
- suggestion: treat a buy made in the session at a known fill as an end-of-day flow, with its fill-to-close P&L added to the day's gain, so the day's return is (gain incl. the buy's move) ÷ start value. Use the mirror rule for sells, as B-117 now does for Day P&L. Apply the same rule to the SPY shadow, which also closes B-174.

### 4. Research → News for a mega-cap is mostly about other companies (B-059, new evidence)
- kind: bug
- severity: low (existing item; the new session news made it more visible)
- evidence:
  - `/api/research/META` has 35 items, but only **11** mention Meta in the headline or summary. Others include "Clariant confirms talks regarding a potential acquisition of Ashland", "NiobiumX Mining Inc. (OTCQB: NIOXF)…", "How Risky Is Snap Stock Now?" and "Is Amazon's Profit Riskier Than It Looks?".
  - NVDA has 18 of 35, and its list starts with "Central Garden & Pet Q4 Earnings Call Highlights".
  - All of these count toward `news_tone`: META 10 positive, 13 neutral, 12 negative.
- suggestion: as in B-059, keep or rank first the items that name the company (ticker, name or key people), and compute tone only on those.

### 5. B-187 is back: the "bot0-sim −5.6%" end badge covers the −6.0% axis tick
- kind: ux
- severity: low
- evidence: `scripts/screenshot.py /` at 1400 px. The blue "bot0-sim −5.6%" badge sits on top of the "−6.0%" tick label, and the tick's bottom half shows beneath it. On 11-20 the badges happened to fall between ticks. On the NVDA stock page the red "165.05" price tag also covers the "160.00" tick.
- suggestion: hide axis tick labels that collide with an end badge (within the badge height plus a few px), rather than relying on where the values fall.

### 6. No way to see a sold position's "what if I'd held" or to link a re-entry to the earlier exit
- kind: feature
- severity: low
- evidence:
  - After re-buying NVDA, note 11 (the sell) and note 13 (the re-buy) are unrelated notes, and the archived thesis 8 is only visible with `note list --all`.
  - Nothing in Argus tells me that my 11-20 exit at 134.11 cost $185 against holding (6.127 × (165.05 − 134.11)), or what the SPY trim cost.
  - Evaluating my own exit rules is the decision I most need help with after this round.
- suggestion: on the Transactions page or the stock page, for each full sell, show the price since the sale and the P&L against holding, and let a new thesis note link to the earlier closed one.

## Note for the round lead
No other new bugs this round. Pages loaded fast (Dashboard and stock pages render in about 0.1 s, with no errors or horizontal overflow at 1400 px or 390 px). Stock-page period returns took a few seconds to fill in after the first screenshot showed "–".
