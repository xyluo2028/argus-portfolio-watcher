# Round 028: trader (trading day, session 2026-11-30)

## Account

From `python scripts/sim.py status` at the end of the round (no trades this session):

| | |
|---|---|
| Account value | **$9,561.65**, −4.38% since the start (11-13); −$3.13 on the session |
| SPY over the same period (Argus performance, from my 11-13 fill) | −2.62%, so I'm 1.76 pp behind |
| Argus time-weighted return (`/api/portfolios/bot0-sim/performance?range=all`) | −4.31% (leaves out cash) |
| Cash | $25.69, plus $6.15 TMUS dividend accrued (pays 12-10) |
| Realized P&L | −$203.49 |
| Trades | 12 in total, 0 this session |
| Session P&L (brief) | −$3.14 (−0.03%) vs SPY +0.63% |

| Symbol | Weight | Close 11-30 | Gain or loss on cost |
|---|---|---|---|
| SPY (3.9783 sh) | 30.5% | 732.92 | −1.9% |
| XLV | 12.2% | 183.30 | −2.6% |
| ADBE | 11.8% | 226.43 | −6.0% |
| LNG | 10.5% | 311.16 | +0.6% |
| META | 10.4% | 633.47 | −0.1% |
| TMUS | 9.3% | 169.10 | −1.2% |
| INTU | 8.1% | 270.54 | −3.4% |
| NVDA | 6.8% | 152.55 | −7.1% |

House rules: every stock under 25%, SPY under 50%, 8 positions, no leverage.

## What I did

**Market (11-30 session, `/api/market-context`, Markets page):**
- S&P 500 +0.65% to 7,344.73; Nasdaq 100 +1.27%; Russell 2000 flat. Headlines: tech had its worst November in 18 years. XLK is still −9.8% over one month and below its 50-day and 200-day.
- VIX 21.96 (−7.77%), 10-year 4.92%, curve 10y–2y +19 bp. 8 of 11 sectors above their 50-day.
- Breadth (once the universe built at 02:26 UTC): 60.4% of the top 500 above their 50-day, 59.0% above their 200-day, 224 up / 276 down, 12 new highs / 0 lows.
- Fear & greed: 16 "Partial (5 of 7)" before breadth loaded, 34.3 "Fear" after. The jump is mostly one component scoring 100 (finding 1).
- Calendar: ISM manufacturing and JOLTS on 12-01, ADP 12-02, ISM services 12-03, payrolls 12-04 (consensus 92K), FOMC 12-09, CPI 12-10.
- SPY: close 732.92 vs its 200-day 733.60 and 50-day 756.63 (computed from `/api/history/SPY?period=1y`; they match `fundamentals.sma200`/`sma50`). It traded up to 735.74 but closed 0.1% below the 200-day.
- **My read:** the relief rally is holding with broad participation, but the index hasn't reclaimed its 200-day on a close. Heavy macro week ahead.

**Holdings:**
- **NVDA** 152.55 (+1.4%; low 146.88), above my 145 exit. EDGAR (checked outside Argus, finding 4) still has no 10-Q and no NT 10-Q for the quarter ended 10-25; the deadline is about 12-04. Huang testifies to Congress this week. Goes ex-dividend 12-02 ($0.25, about $1.07). **Hold**, exit rule unchanged (note 16).
- **ADBE** −3.6% to 226.43 while the S&P rose. Argus has no company news explaining it beyond "Adobe to announce Q4 results on Dec. 9" and a generic "stock drops despite market gains" article. Analysts: 39, 23 hold, median target 260. Still above my 215 exit (alert 1). **Hold, no add before the 12-09 report** (note 20).
- **LNG** +2.0% to 311.16: positive FID on phase 1 of the SPL expansion, updated outlook, extended Enel contracts. FY+1 EPS consensus 23.0 (was 18.6 90 days ago). Thesis strengthened.
- **INTU** 270.54, above the 262 exit; note 9 is due 12-04. **META**, **TMUS**, **XLV**: theses intact, no exit alert near.

**Ideas:** Screener (after the build): P/E TTM 8–20, quarterly revenue growth ≥ 10%, net margin ≥ 15%, market cap ≥ $20B, sorted by P/E. It returned 25 names: MU, EOG, GS, PNC, NEM, HBAN, STT, ADBE, NTRS, MS, DVN, INTU, BNY, GOOGL, BRK-B… These are mostly banks and commodity names at peak margins, plus two I already own. Watchlist: UTHR −7.3% with no news in Argus; PEP 142.19 is still well above my 135 alert. Nothing beats what I hold by enough to justify selling something to buy it.

**Decision: no trades.**
- SPY re-add trigger (a close above the 200-day, about 733) is not met: 732.92.
- No exits hit (NVDA 145, INTU 262, ADBE 215, LNG 261, META 560, TMUS 150, XLV 177).
- Cash is $25.69, so any buy means selling a holding. I won't rotate the night before ISM/JOLTS and four days before payrolls with no trigger met.
- Notes written: 19 (SPY: no re-add, plan) and 20 (ADBE: hold into the report).

**Plan for 12-01:** on a close above ~734, trim the weakest holding by about $500 into SPY. Sell NVDA on a close below 145 or an NT 10-Q or a missed 12-04 deadline. Sell INTU below 262.

## Last round's changes

- **B-210 (VIX 1D change on a normal night): works.** `/api/market-context` ^VIX `last` 21.96, `change` −1.85, 1D −7.77%. `/api/history/^VIX` closes are 11-27 23.81 and 11-30 21.96, so −7.77% is right. The spark ends `26.36, 28.29, 23.81, 21.96`, so the Thanksgiving 26.80 bar is gone from the gauge. It still sits in `/api/history/^VIX` (11-26 bar), which is harmless now.
- **B-211 (signs of operating margin, ROE and ROA): works.**
  - BYND: operating margin −117.9% (sec), net margin −119.6%, ROA −69.5%, ROE null (n/m). Quarterly operating income now includes Q4 2025 (−133.6M).
  - LYV: ROE −11.76% (sec). That's net income −$53.7M (attributable) ÷ equity $456.8M, which checks out.
  - MSFT: ROE 30.3%, ROA 18.3%. AAPL: ROE 117.9%, ROA 32.7%. All plausible.
  - Remaining gap: LYV's operating margin still comes from Finnhub (3.23%), because SEC has no operating income for LYV in any year (finding 6).
- **B-135 (economic calendar gaps): works.** The Markets calendar card shows "Nasdaq calendar: no rows for Fri 12-11, Mon 12-14", and the API's `errors.events` matches. ISM manufacturing (12-01) and payrolls (12-04) are listed. CPI is now on 12-10 (not 12-09). This answered my "what's on this week" question without leaving Argus. One wording point is in finding 5.

## Findings

### 1. Fear & greed "Price strength" scores 100 on 12 new highs vs 0 lows (2.4% of the top 500), and lifts the headline from 16 to 34
- kind: bug
- severity: medium (a component of the regime gauge I use reads "Extreme greed" on a mixed 224-up/276-down day)
- evidence:
  - `/api/market-context` after the build: `breadth.stocks` new_highs 12, new_lows 0, pct_new_highs 2.4, advancers 224, decliners 276.
  - `fear_greed.components`: Price strength **100.0**, Price breadth 60.4. The other five are 7.7–23.6.
  - The score went from 16.0 (5 of 7) to 34.3 "Fear" (7 of 7). Price strength alone is worth about +12 points of that.
  - The formula (`market_context.py`, `h / (h + lo) * 100`) saturates whenever lows are zero, whatever the count of highs. 1 high and 0 lows would also score 100. Same pattern in r003 (26 vs 4 scored 86.7) and r013 (91 on a 76/424 day), under B-036, which is done for the partial flag but not for this scale.
- suggestion: score net highs as a share of the universe, e.g. `50 + (h − lo) / count × k`, clipped to 0–100. Or shrink toward 50 when `h + lo` is small (`(h + 1) / (h + lo + 2)`). Test: 12 highs / 0 lows out of 500 scores well below 100.

### 2. Screener and breadth again unavailable ~14 minutes into the round (B-212 evidence)
- kind: perf (evidence for B-212)
- severity: medium
- evidence:
  - `/api/screener` returned `built: false, building: true, progress: "share bases"` from my first check at 02:14 UTC to 02:24, then "latest quarters" at 02:25, then `built: true` at 02:26 (`fundamentals_at` 02:26:11).
  - The Markets banner said "breadth (needs the screener's universe (Screener page → Build))" the whole time.
  - Fear & greed read 16 "Partial" until then (see finding 1).
- suggestion: as B-212. Keep the last universe across restarts, and while a build runs say "building (share bases), about N min".

### 3. Research news repeats the same press release, with empty summaries
- kind: ux
- severity: low
- evidence:
  - `/api/research/LNG` `news` has "Cheniere Announces Positive Final Investment Decision on the First Phase of the SPL Expansion Project…" at 13:30 UTC and again at 01:28 UTC (Fintel), plus a third rewording at 14:18.
  - `/api/research/NVDA` has "Nvidia-Backed CoreWeave May Exit Nasdaq 100" and "…To Exit Nasdaq 100", both at 22:49:05.
  - Every item's `summary` is empty (B-121 notes the missing summary).
  - With the list capped at 25 items (B-190), duplicates push out real news.
- suggestion: drop items whose normalised headline matches one already in the list within 24 h, or whose timestamps are equal and headlines differ by one or two words.

### 4. NVDA's 10-Q is due ~12-04 and Argus still shows nothing: statements 128 days old, `stale: false`
- kind: feature (evidence for B-121)
- severity: medium (my NVDA exit rule depends on a filing deadline I can only check on EDGAR)
- evidence:
  - `/api/financials/NVDA?period=quarterly` has `latest_period` 2026-07-26, `latest_period_age_days` 128, `stale` false.
  - EDGAR submissions (checked outside Argus) still list no 10-Q and no NT 10-Q since the 11-17 results 8-K. The latest filings are 8-K 11-23 (5.02), Form 4 11-23 and Form 144 11-19.
  - Fundamentals for NVDA are all Yahoo/Finnhub (`sources.pe_ttm: yahoo`), because SEC hasn't got the quarter.
- suggestion: show "10-Q for the quarter ended 10-25 due 12-04 (40 days), not filed" on the stock page and in the brief, from EDGAR submissions. Flag NT 10-Q and 8-K 5.02 for holdings.

### 5. Economic calendar: a partial-feed warning looks like a failure, and the last session's results drop out of the key view
- kind: ux
- severity: low
- evidence:
  - The Markets calendar card shows "Nasdaq calendar: no rows for Fri 12-11, Mon 12-14" in the same red error box as the "Some sources didn't answer" banner. It is informational: the rest of the calendar loaded.
  - The key view jumps from Fri 11-27 (Dallas Fed PCE) to Tue 12-01. Monday's Chicago PMI (actual 57.4 vs consensus 54.2, a big beat) appears only under "all 185 US releases", although it was the session I'm trading on.
- suggestion: show the gap note as a muted line ("No data yet for Fri 12-11, Mon 12-14"). Always include the last completed session's releases that came with a consensus, or at least the regional PMIs on that day.

### 6. LYV has no SEC operating income in any year, so its operating margin still falls back to Finnhub
- kind: bug
- severity: low
- evidence:
  - `/api/financials/LYV?period=annual`: `operating_income` null for 2025 and 2024.
  - Quarterly: Q1–Q3 2026 present (−370.5M, 521.9M, 892.0M), Q4 2025 null.
  - `/api/fundamentals/LYV` `operating_margin_pct` 3.23, source finnhub, beside SEC net margin, ROE and ROA. That's the source mixing B-211 set out to remove. BYND's Q4 is now derived, so the remaining gap seems to be LYV's annual tag.
- suggestion: check which operating-income tag LYV uses in its 10-K facts (or whether the FY value is filed only in a different context), and add it to the tag list. Until then, label the value "Finnhub" on the card.

### 7. Big watchlist moves come with no reason in Argus (UTHR −7.3%, ADBE −3.6%)
- kind: feature
- severity: low
- evidence:
  - The brief's `watchlist_movers` shows UTHR −7.26% and ADBE −3.56% on an up day.
  - `/api/research/UTHR` news has nothing dated 11-30 except a list article. ADBE has only "Stock Drops Despite Market Gains".
  - No analyst action, filing or peer move is linked. For ADBE, a holding nine days from earnings, I'd want to know whether a downgrade or a peer report caused the drop before deciding to hold.
- suggestion: for a mover beyond ±3%, show that day's analyst rating changes (Finnhub upgrades/downgrades), 8-Ks filed that day, and the sector ETF's move side by side ("ADBE −3.6% vs XLK +1.1%").
