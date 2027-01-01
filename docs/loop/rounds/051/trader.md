# Round 051: trader (trading day, session 2026-12-31)

## Account
From `python scripts/sim.py status` after the trade, valued at the 12-31 close:

| | |
|---|---|
| Account value | **$9,533.83**, −4.66% since the start (2026-11-13), −$64.54 on the day |
| SPY over the same sessions | −4.10% (723.41 against 754.37), so the account is **0.56 pp behind** (0.74 pp on 12-30) |
| Cash | $2,623.63 (27.5%), plus $15.53 dividends accrued |
| Realized P&L | −$544.65 (−$518.19 before this trade) |
| Trades | 24 in total, one this round |

I worked out the SPY figure by hand. I did not run `sim.py report` or `save`.

| Symbol | Close | Day | Value | Weight of the account | Unrealized |
|---|---|---|---|---|---|
| SPY | 723.41 | −0.85% | $2,384.50 | 25.0% | −1.94% |
| META | 703.13 | −0.29% | $1,108.41 | 11.6% | +10.84% |
| LNG | 311.78 | −1.91% | $1,008.30 | 10.6% | +0.83% |
| TMUS | 168.82 | +0.44% | $887.61 | 9.3% | −1.38% |
| INTU | 274.99 | −0.26% | $785.45 | 8.2% | −1.81% |
| NXPI | 261.78 | −1.70% | $720.39 | 7.6% | +2.92% |

House rules hold.

## What I did
**Market.** Fourth down day in a row: S&P 500 −0.90%, Nasdaq 100 −1.06%, Russell 2000 −0.90%, VIX 17.69 (+5.2%). The 10-year yield rose 14 bp to 5.20% and oil 5.8% on Iran headlines. Only energy rose; 1 of 11 sectors is above its 50-day average.
- Breadth, read after the screener build finished at 02:25:50 UTC: 60 up, 439 down. **41.4%** of the top 500 are above their 50-day average (48.6% on 12-30) and 52.6% above their 200-day. Fear & greed 45.9.
- The breadth figure is complete: 500 of 500 counted, `prices_not_current: 0`, `prices_missing: 0`, and no top-500 company lacks a price.

**The plan, checked:**

| Rule | Now | Result |
|---|---|---|
| SPY closes below 725 **and** under 50% of stocks are above their 50-day: trim to ~25% | 723.41; 41.4% | **Met** |
| NXPI above 270 **and** XLK above its 50-day: add | 261.78; XLK 162.99 against 167.42 | Not met |
| XLV above its 50-day: review a re-entry | 179.66 against 182.31 | Not met |
| INTU below 262, or next-year EPS below 25: sell | 274.99; EPS 25.88 | Not met |
| Other exits (META 560, LNG 261 or EPS 23, TMUS 150, NXPI 232) | All 12% to 26% above; LNG EPS 24.73 | Not met |

**Trade: sold 1.87 SPY at 723.945, $1,353.78.** SPY goes from 39.2% to 25.0% of the account.
- Why: both halves of the rule I wrote in advance are met. SPY is 2.0% under its 200-day average and breadth has fallen for three sessions.
- Against it: VIX is only 17.7 and just over half of large stocks are still above their 200-day, so this may be a dip. It also gives back about 2% on the shares re-added on 12-24.
- Lesson: that re-add came from a single close above the 200-day, which reversed in three sessions. I now need two closes in a row above it, with breadth above 50%.

**Holdings.** All five stock theses hold. Next-year EPS is about flat on the week, except LNG (24.73, from 25.07).

**Ideas.** My usual screen gives 34 matches. TEL (211.10) fell below its 50-day average and reports on 01-19, so I wait. ALSN's next-year EPS rose again, 11.49 to 11.60 in a week, but the objections from last round stand. I don't want a new stock in a market this weak, so the cash stays as cash.

**Housekeeping.** Saved notes 76 (SPY thesis) and 77 (META). Turned off alerts 23 (META 280), 22 (SPY 725, done) and 19 (the single-close re-add). Added alert 24 (SPY above its 200-day, with the two-close rule in the note).

**Next session (01-04).** No trade planned unless an exit is hit. ISM manufacturing and JOLTS are on 01-05, payrolls on 01-08, and INTU goes ex-dividend on 01-08 (about $3.94).

## Last round's changes
- **B-309 (lost screener prices): works on this build.** No price was missing, and breadth loaded at the first request after the build. No quote batch failed, so I haven't seen the retry working.
- **B-310 (failed Yahoo answers): no failure seen.** Forward P/E for all five stocks is price ÷ Research's next-year EPS (META 20.9, LNG 12.6, TMUS 12.1, INTU 10.6, NXPI 14.3), with no errors.
- **B-311 (alerts after a split): not tested**, as META hasn't split. I turned off alert 23 as asked.
- **B-279 (January screener): works.** First build dated 2027: 5,304 companies, `fiscal_years: [2025, 2026]`, META present, and the page says "FY 2025–26 fundamentals (5,304 companies)".
- **B-282 (ratios for stale quarters): works.** P/B is 3.12 for NEE, 2.32 for PLD, 1.82 for DUK, 2.12 for AEP, 1.98 for D and 1.52 for EXC, each tagged stale. SO is still blank (finding 1).
- **B-249 (market wrap): works tonight.** The brief leads with "Dow Slides 441 Points in Final Session of 2026". Whether it lasts the weekend (B-300) can't be checked yet.
- **Year change on Markets:** YTD for stocks and sectors still covers 2026, which is right until the first 2027 session. Bitcoin already shows 2027 (−0.3%), also right.
- **Treasury's 404 for 2027: handled well.** The curve shows 12-31 against 11-30 with every maturity and no error on the page. Only the log mentions it.

## Findings

### 1. 43 of the 500 largest companies have no equity in the screener, so P/B, ROE and debt/equity are blank and ROE screens silently drop them
- kind: bug
- severity: high (B-295 is much wider than SO, PPL and UE)
- evidence:
  - `POST /api/screener` returns `equity: null` for AVGO, V, PG, UNH, CAT, VZ, QCOM, T, SYK, CSX, ITW, TEL, CARR, HSY and others: 43 of the top 500 and 309 of all 4,735 rows returned. Another 28 of the top 500 have equity but no P/B. Those I opened (ABBV, LOW) have negative equity, which is a fair reason.
  - The stock page's fundamentals have the ratios: P/B 16.7 for AVGO, 7.3 for PG, 12.2 for CAT, 3.0 for UNH.
  - Filtering on market cap ≥ $10B and TTM ROE ≥ 30% gives 132 matches without AVGO, V, CAT, QCOM or PG. CAT's ROE is 58.5% and AVGO's 47.9% on their stock pages. The answer's only count of dropped rows is `excluded_no_ttm: 65`.
  - `/api/financials/CAT` and `/TEL` also have `equity: null` in the latest quarter.
  - Likely cause: `INSTANT` in `backend/argus/services/screener.py` reads only the `StockholdersEquity` tag. These companies probably file `StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest`. I read the code but didn't check their filings.
- suggestion: fall back to that tag, less the minority interest when it is reported, in the screener and the statements. Raise B-295's severity.

### 2. STX, WDC and SNDK have no annual growth in the screener, so growth screens miss them
- kind: bug
- severity: medium (wrongly missing rows)
- evidence:
  - All three have `revenue_prev: null` and no revenue or earnings growth. So do MRCY and AVNW. All five have a fiscal year ending 2026-07-03.
  - `/api/financials/<symbol>?period=annual` has both years: STX $12.20B against $9.10B (+34%), WDC $12.92B against $9.52B (+36%), SNDK $20.25B against $7.36B (+175%).
  - Filtering on market cap ≥ $10B and revenue growth ≥ 30% returns MU but none of the three, and `excluded_no_ttm` is 0.
  - Likely cause (inferred): SEC's yearly frames go by the middle of the fiscal year. The year to 2026-07-03 falls in 2026 and the year to 2025-06-27 in 2024, so no 2025 figure exists and the "year before" lookup finds nothing.
- suggestion: when the previous year's frame has no figure, look one frame further back and use it if the two fiscal years end about 350 to 380 days apart.

### 3. Two requests refreshing events at the same time give a 500
- kind: bug
- severity: medium
- evidence:
  - At 02:13 UTC, on the first load after the restart, `GET /api/portfolios/bot0-sim/earnings` returned 500 while the brief, events and dividends requests ran alongside it. Repeated a minute later it returned 200.
  - `data/server.log`: `UNIQUE constraint failed: event.symbol, event.kind, event.d` while inserting LNG's 2027-02-24 earnings row.
  - From the code, `EventsService.refresh` in `backend/argus/services/events.py` has no lock: both requests find the symbol stale and both insert. It is the same kind of race as B-085.
- suggestion: one lock around the refresh that checks again what is stale, or an upsert. Test with two threads on an empty table.

### 4. USD/JPY's 1D reads 0.00% because the quote's previous close equals its own price
- kind: bug
- severity: low (today's error is about 0.01 pp)
- evidence:
  - `/api/quotes?symbols=JPY=X` at 17:02 ET has `price: 162.75` and `prev_close: 162.75`. Argus's own 12-30 bar closed at 162.736. Markets and the brief both show 0.00%.
  - `with_quote` in `market_context.py` checks for this (B-287) but skips currencies. On a day with a real move the card would show 0.00%.
  - `/api/history/JPY=X` also has two bars dated 12-31: 162.427 at 00:00 UTC and a provisional 162.75 at 05:00 UTC.
- suggestion: when a currency's previous close equals its price, use the prior day's bar. Keep one bar per date in the history.

### 5. After a restart, breadth is missing for 13 and a half minutes, and my trade rule needs it
- kind: perf
- severity: low (follow-up to B-212)
- evidence: the build ran from 02:12:16 to 02:25:50 UTC. The "share bases" step took most of it, from about 02:12:50 at the latest to 02:24:45, and the page shows the same words throughout. The banner does say a first build takes 10–15 minutes.
- suggestion: load prices and breadth for the largest companies first, as breadth needs no SEC figures, or show progress within that step ("share bases, 40 of 120").
