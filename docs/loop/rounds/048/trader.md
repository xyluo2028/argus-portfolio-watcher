# Round 048: trader (trading day, session 2026-12-28)

## Account
From `python scripts/sim.py status`, valued at the 12-28 close:

| | |
|---|---|
| Account value | **$9,714.72**, −2.85% since the start (2026-11-13), −$31.47 on the day |
| SPY over the same 30 sessions (`sim.py report`) | −2.09%, so the account is **0.76 pp behind** (0.67 pp on 12-24) |
| Cash | $1,269.85 (13.1%), plus $15.53 dividends accrued |
| Realized P&L | −$518.19 |
| Trades | 23 in total, none this round |

| Symbol | Close | Day | Value | Weight of the account | Unrealized |
|---|---|---|---|---|---|
| SPY | 738.58 | −0.22% | $3,815.65 | 39.3% | +0.09% |
| META | 729.11 | −1.06% | $1,149.37 | 11.8% | +14.94% |
| LNG | 314.16 | −0.14% | $1,015.99 | 10.5% | +1.60% |
| TMUS | 171.25 | −0.95% | $900.42 | 9.3% | +0.05% |
| INTU | 279.92 | −1.58% | $799.54 | 8.2% | −0.05% |
| NXPI | 271.95 | +1.66% | $748.38 | 7.7% | +6.91% |

House rules hold.

## My mistake: I ran `sim.py report` too early
I ran `python scripts/sim.py report` at about 21:14 ET, early in the round, only to read the SPY comparison. It is the round lead's wrap-up step. It had two effects:
- **It wrote two tracked files outside my remit:** `docs/loop/sim/status.md` and `docs/loop/sim/equity.csv` (a 12-28 row). The figures are the correct close values.
- **It closed the session to orders.** `status` now says `day_off: true`, `can_trade: false`. Before that it said `can_trade: true`.

I did not revert the files, because that would have reopened trading by undoing the guard. That is the round lead's call.

The lock came before I had seen breadth or the screener. None of my planned triggers fired, so I don't believe it changed the result. But "no trade" was no longer a free choice for new ideas.

## What I did
**Market.** The S&P 500 fell 0.16%, the Nasdaq 100 0.28% and the Russell 2000 0.34% after a US strike on Cuba. VIX rose 4.1% to 15.43. The 10-year yield is 5.04% and oil settled at $79.89 (−0.8%).
- Breadth: 235 up and 264 down; 56.0% of the top 500 are above their 50-day and 60.2% above their 200-day; 9 new highs, no new lows.
- Fear & greed is 62.8 (7 of 7 parts). 5 of 11 sectors are above their 50-day.

**The plan from round 047, checked:**

| Rule | Now | Result |
|---|---|---|
| SPY closes below 725: trim if breadth is weak | 738.58, 0.2% above its 200-day (737.40) | Not met |
| NXPI above 270 **and** XLK above its 50-day: add to ~10% | NXPI 271.95, but XLK 167.34 against 168.63 | Half met, no add |
| XLV above its 50-day: review a re-entry | 181.35 against 182.11 | Not met |
| INTU below 262, or next-year EPS below 25: sell | 279.92; EPS 25.88 | Not met |
| Other exits (META 560, LNG 261, TMUS 150, NXPI 232) | 14% to 30% away | Not met |

**Holdings.** Next-year EPS estimates barely moved in a week, except LNG's:
- META 33.69 (33.71), TMUS 13.98 (14.01), INTU 25.88 (25.90), NXPI 18.33 (18.35).
- LNG 24.73 (25.07), still above its 30-day-ago 23.01 and my exit of 23.
- The chip export bill is the main news for NXPI: the president said he would let it become law. NXPI rose anyway.

**Ideas, looked at after the lock.** My usual screen gives 33 matches (39 on 12-24). I looked at four; none made me want to trade:
- EXPE: forward P/E 9.4, but below both averages and −11.7% in 3 months.
- MLI: forward P/E 11.4, but below both averages and only 2 analysts.
- TRU: next-year EPS cut from 5.57 to 5.29 in 90 days.
- GEN: forward P/E 9.8, but up 56% in 3 months and 4% below its median target.

NVDA (bill overhang) and PEP (next-year EPS 8.55, still being cut) stay out.

**Trades: none.** I saved review notes 67 to 70 on NXPI, SPY, NVDA and PEP, due 01-08. The alerts are unchanged.

**Next session.** The same rules apply. FOMC minutes are due 12-30, jobless claims 12-31, payrolls 01-08; INTU goes ex-dividend 01-08.

## Last round's changes
- **B-287 (VIX): works.** Markets, the brief and quotes all show 15.43, +0.61 (+4.12%), measured from 14.82.
- **B-286 (Compare): works after a Monday close.** In the API, the chart's start date and price match `/api/returns` in all 36 pairs I checked (six symbols, six periods). I didn't compare the 3Y period, and couldn't test an open session.
- **B-282 (older balance sheets): works, and doesn't get in the way.**
  - NTES, PDD, C and SE show a P/B with `quarter_end` 2025-12-31 and `quarter_stale: true`.
  - A screen for cap ≥ $10B, ROE ≥ 15% and P/B ≤ 3 gives 42 rows. Four are stale: PDD, AER, TCOM and FUTU.
  - NEE, PLD and DUK have a P/B today, from Q1 2026. The real test is after 1 January.
- **B-276 (partial analyst answers): partly.** A live failure happened and was not named; see finding 1.
- **B-279:** not due until after 1 January.
- **B-249 (reopened, not yet fixed):** seen again; see finding 2.

## Findings

### 1. NVDA and PEP lost all analyst data with no error (B-276 has a gap)
- kind: bug
- severity: high (I decide on next-year EPS, and the page looks complete)
- evidence:
  - The first `/api/research/NVDA` and `/api/research/PEP` after the restart (02:13 UTC) had `estimates.trend: null`, no analyst count, no target and no institutions, with `errors: {}` and `partial: false`.
  - Repeat calls minutes later gave the same. `?refresh=true` fixed both at once: NVDA 65 analysts and EPS 16.64, PEP 26 analysts and EPS 8.55. The other 15 companies I loaded around then were complete.
  - Likely cause, reproduced offline but not captured live: with Yahoo's company-data requests stubbed to fail, yfinance returns `{'trailingPegRatio': None}` instead of nothing. `get_info` in `providers/yahoo.py` only rejects an empty answer, so it keeps this stub, for up to 6 hours. `analyst_gaps` then sees no analyst count and reports no gap, and `_build_research` skips its "no analyst data" error because `info` isn't empty.
  - With no error, the bundle is also cached for an hour.
- suggestion: treat `info` without `quoteType` as a failed answer: don't cache it, and name it in `errors`. Related: B-244, B-276, B-285.

### 2. The brief's market news still has no result for the session, and dropped the wrap
- kind: bug
- severity: medium (B-249, more evidence on an ordinary weekday)
- evidence:
  - At 21:13 ET the brief's five items were oil settling lower, "…in Focus at the Opening Bell", a 2027 outlook, the housing market, and "top 10 things to watch… Monday". Two of the five were previews of the open.
  - At about 21:30 ET it had four: oil, "US Stocks Fall In Morning Trade", housing, and a Jim Cramer stock pick.
  - `/api/market-news` held Reuters' after-close "World stocks under pressure, dollar gains after US strike on Cuba" (21:58 UTC) both times. The brief never picked it.
  - The chip bill news, which matters for NXPI, was only in the summary of a morning item. It never appeared under NXPI's headlines.
- suggestion: once the session has closed, prefer items published after the close, and drop "opening bell", "to watch" and "morning trade" previews.

### 3. Three NYSE stocks have no market cap in the screener, though the stock page has one
- kind: bug
- severity: medium (they drop out of every screen with a size filter)
- evidence: `POST /api/screener {"symbols":["MCY","WMK","NGL"]}` gives prices but `market_cap: null` and `pe_ttm: null`. `/api/fundamentals` has $4.06B, $1.91B and $1.96B (Finnhub). In all, 75 of 4,732 rows have no market cap; many are preferred shares or OTC names, where that is less surprising. I didn't look for the cause.
- suggestion: when Yahoo gives no market cap, use SEC shares × price, or the stored Finnhub figure.

### 4. A fired alert still doesn't say whether its condition holds
- kind: feature
- severity: low (B-256, more evidence)
- evidence: alert 17 (NXPI ≥ 270, "if XLK back above 50d") fired again. The Dashboard and the brief show it like an instruction to buy. That XLK is 0.8% below its 50-day is only on the Alerts page, under another rule.
- suggestion: let an alert name a second alert as its condition, and show that one's state beside it.

### 5. Breadth failed for about a minute right after the screener build finished
- kind: bug
- severity: low
- evidence: the build finished at 02:25:49 UTC. From then to 02:26:29 every `/api/market-context` call gave `breadth: "yahoo quote batch: unexpected answer (no 'quoteResponse')"`. By 02:26:50 it had all 500 stocks. `_quote_rows` tries each batch of 100 twice, 0.5 s apart, and one failed batch loses all five.
- suggestion: wait longer before the second try, or keep the batches that answered and show the count.

### 6. `sim.py report` closes the session to orders without saying so
- kind: ux
- severity: low (process; for a human, since the loop may not edit `sim.py`)
- evidence: my mistake above. The name reads like a read-only command, and its answer lists the files written but not that `can_trade` is now false. The README explains it; the trader's guide doesn't mention the command.
- suggestion: say in `trader-guide.md` that `report` is the round lead's last step, and have its output say that the session is now closed.

## The calendar message
"Nasdaq calendar: no rows for Tue 01-05, Mon 01-11, Fri 01-15" is correct, not a bug. On 12-27 Argus listed ISM manufacturing and JOLTS for 01-05, and the feed no longer returns that day. The warning is what tells me something is missing. The days in the brief's window (12-29, 12-30) are covered.
