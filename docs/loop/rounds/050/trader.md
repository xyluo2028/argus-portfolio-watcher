# Round 050: trader (trading day, session 2026-12-30)

## Account
From `python scripts/sim.py status`, valued at the 12-30 close:

| | |
|---|---|
| Account value | **$9,598.37**, −4.02% since the start (2026-11-13), −$94.32 on the day |
| SPY over the same sessions | −3.28% (729.61 against 754.37), so the account is **0.73 pp behind** (0.67 pp on 12-29) |
| Cash | $1,269.85 (13.2%), plus $15.53 dividends accrued |
| Realized P&L | −$518.19 |
| Trades | 23 in total, none this round |

I worked out the SPY figure from `docs/loop/sim/equity.csv` and the 12-30 close. I did not run `sim.py report` or `save`.

| Symbol | Close | Day | Value | Weight of the account | Unrealized |
|---|---|---|---|---|---|
| SPY | 729.61 | −0.90% | $3,769.31 | 39.3% | −1.12% |
| META | 705.19 | −2.34% | $1,111.66 | 11.6% | +11.17% |
| LNG | 317.86 | −0.08% | $1,027.96 | 10.7% | +2.80% |
| TMUS | 168.08 | −2.05% | $883.75 | 9.2% | −1.81% |
| INTU | 275.70 | −0.77% | $787.48 | 8.2% | −1.56% |
| NXPI | 266.30 | −1.06% | $732.83 | 7.6% | +4.69% |

House rules hold.

## What I did
**Market.** Third down day in a row: S&P 500 −0.84%, Nasdaq 100 −0.72%, Russell 2000 −1.53%, VIX 16.82 (+8.2%). Headlines blame AI worries and Fed minutes that point to more rate hikes in 2027. All 11 sectors fell; 4 are above their 50-day average.
- Breadth, after I repeated the screener build (finding 1): 83 up, 417 down. 48.6% of the top 500 are above their 50-day average (55.4% on 12-29) and 56.6% above their 200-day. Fear & greed 49.0.

**The plan, checked:**

| Rule | Now | Result |
|---|---|---|
| SPY closes below 725 **and** under 50% of stocks are above their 50-day: trim to ~25% | 729.61; 48.6% | Breadth half met, price half not (0.6% away) |
| NXPI above 270 **and** XLK above its 50-day: add to ~10% | 266.30; XLK 165.25 against 167.87 | Neither met |
| XLV above its 50-day: review a re-entry | 180.70 against 182.31 | Not met |
| INTU below 262, or next-year EPS below 25: sell | 275.70; EPS 25.88 | Not met |
| Other exits (META 560, LNG 261 or EPS 23, TMUS 150, NXPI 232) | META, LNG, TMUS and NXPI are 12% to 26% above; LNG EPS 24.73 | Not met |

**Holdings.** Next-year EPS estimates are little changed on the week, except LNG (24.73, from 25.07 seven days ago).
- META fell after its AI chief apologised for leaked remarks. Next-year EPS is 33.69, flat over 30 days.
- INTU: the new column shows three insiders cutting the traded account by 97%, 71% and 50% between 12-16 and 12-24. That weakens the "one CFO's habit" reading I held on last round. I keep the 262 exit and won't add.

**Ideas.** My usual screen gives 32 matches.
- **ALSN** (on the watchlist): forward P/E 10.7, free cash flow $831M (about 8% of its market cap), next-year EPS up from 11.26 to 11.60 in 30 days. Against it: quarterly operating margin fell from 29% to 20% in a year as revenue more than doubled, and debt is 1.9× equity.
- **TEL**: next-year EPS rose again, 15.15 to 15.35 in a week. It still reports on 01-19, so I wait.
- **GEN**: already above its median target (34.86 against 34.04).

**Trades: none.** No rule fired. I don't want a new stock while SPY is below its 200-day average, breadth is falling and the SPY trim may trigger tomorrow. I saved notes 74 (SPY) and 75 (META), and alert 23 (META at 280, see below).

**Next session (12-31).** If SPY closes below 725 with breadth still under 50%, I trim it to about 25%. Jobless claims are at 08:30.

## META's reported 2-for-1 split
**Argus can't confirm the ratio, the record date or the effective date.** This is B-243.
- **What it shows:** nothing. `/api/events?symbol=META&days_ahead=60` lists only the 01-26 earnings, `split_warnings` is empty, and the `stock_split` table has no META row. The only source was a 12-10 headline ("Meta's 2-for-1 Stock Split Arrives in January"). Research news now reaches back only to 12-30, so that has gone too.
- **Possible sources in Argus:** `/api/financials/META` → `recent_filings` lists an 8-K filed 11-23 (item 8.01, event 11-18). The SEC filing index Argus caches also has an information statement (DEF 14C) filed 11-02, which that list leaves out. Either could be about the split, but Argus shows only form types and links. I tried to open both on sec.gov and got HTTP 403, so I don't know what they say.
- **What would happen on the day.** I ran Argus's own functions in memory on my META lot, assuming 2-for-1 at half today's price:

| | Quantity | Average cost | Value |
|---|---|---|---|
| No SPLIT transaction recorded | 1.5764 | 634.35 | $555.83 (a false loss of about $556) |
| One SPLIT transaction recorded | 3.1528 | 317.18 | $1,111.66 (correct) |

- **`sim.py` may not need a code change.** It takes quantities from Argus and ignores SPLIT when working out cash, so one recorded SPLIT looks sufficient. I tested the functions, not a full `sim.py` run. The gap is permission: my rules forbid recording transactions outside `sim.py`.
- **For a human:** allow the round lead to run the command Argus prints in `split_warnings`, once it reports the split and before `sim.py report`. For 2-for-1 that is `argus txn add bot0-sim SPLIT META --qty 2 --date <date>T09:30`.
- **My alerts:** the 560 exit fires falsely after a 2-for-1 (`check('price_below', 560, …)` at 352.60 returns fired). I added alert 23 at 280 and a note not to sell on the 560 alert without checking.

## Last round's changes
- **B-297 (missing market caps): works.** MCY $4.00B, WMK $1.80B, NGL $2.11B, each marked "sec shares x price". NGL is exactly 16.89 × 124.81M units. P/E TTM is 6.2 for MCY and 17.1 for WMK; NGL has none.
- **B-302 (what insiders still hold): works, partly clear.** INTU's CFO reads −96.7%, and it changed how I see INTU.
  - "Account, full day" isn't clear at a glance: I needed the footnote. The same −70.5% repeats on ten rows for one person's day. "Account change, day" would say it better.
  - It is blank on all 15 META rows, because that insider sells from several accounts each time (finding 3).
  - I saw no 0.0% or positive value on a sale row in the companies I opened, so I can't judge those cases.
- **B-249 (market wrap): works again on a weekday.** The brief leads with "US Stocks Fall For Third Day as Tech Drops on Mounting AI Worry" (21:24 UTC). The New Year weekend case can't be checked yet.
- **B-298 (breadth right after the build): came back.** One call at 02:28:06 UTC, just after the second build, failed with "unexpected answer (no 'quoteResponse')"; the next, 7 seconds later, worked. Finding 1 looks like the same weakness with a worse result.
- **B-296 (failed Yahoo answers): the error path is now seen live.** The failure is named, but see finding 2.
- **B-303 (two wraps, one story): better today.** The two wraps differ, and Alphabet's hack is in the third item.

## Findings

### 1. After the build, the screener lost the 400 largest companies and breadth was wrong, with no warning
- kind: bug
- severity: high (wrong numbers in a figure my SPY rule uses)
- evidence:
  - The build finished at 02:25:22 UTC. `POST /api/screener` then gave `price: null` and `market_cap: null` for AAPL, MSFT, NVDA, AMZN, META and all my other stocks. The largest company in the list was IOT at $26B.
  - In `data/cache/screener_universe.json`, rows 0–399 all had no price: exactly the first four batches of 100. SEC's list starts with the largest companies.
  - Nothing said so: `last_error: null`, `prices_stale: false`, and breadth had `errors: {}` and "500 largest US-listed stocks".
  - I pressed rebuild (`POST /api/screener/rebuild`, about a minute) and compared:

| | Before | After |
|---|---|---|
| Above the 50-day average | 41.2% | 48.6% |
| Above the 200-day average | 48.4% | 56.6% |
| New highs / lows | 13 / 7 | 20 / 2 |
| Fear & greed | 46.2 | 49.0 |
| Matches in my usual screen | 20 | 32 |

  - Cause, from the code: `market_caps` in `backend/argus/providers/yahoo.py` runs four batches at once and "a failed batch just leaves its symbols out" (logged at info level only). `refresh_prices` then saves the result as fresh for 4 hours. Why the first four failed isn't logged; a race for Yahoo's sign-in crumb, which the code comments mention, would fit.
- suggestion: retry failed batches after the others finish. If any still fail, keep the previous prices, report how many companies have none, and don't mark the prices as fresh. Breadth should give an error when large companies are missing.

### 2. The stock page's figures can say there is no next-year estimate while Research has it
- kind: bug
- severity: medium (follow-up to B-296 and B-255)
- evidence:
  - At 02:12:37 UTC `/api/fundamentals/META` had `pe_forward: null`, `eps_forward: null` and "Yahoo returned no next-year EPS estimate". `/api/research/META`, called just before it, had 33.69.
  - A minute later it was still the same stored answer. `?refresh=true` fixed it: forward P/E 20.9.
  - LNG kept "yahoo: returned no data for LNG" from 02:12:38 until at least 02:28.
- suggestion: when a stored answer has a provider error, ask again after a minute or two, and use the estimate Research already holds.

### 3. The Insiders table is filled by one person's repeated small sales
- kind: ux
- severity: low (follow-up to B-302 and B-308)
- evidence: META has 330 sales by 11 insiders, but all 15 rows shown are one person's weekly sales from several accounts, and "Account, full day" is "–" on each. On INTU, ten of 15 rows are one person's sales on 12-16. At 390 px the "Left in account" column is cut off, so the new figures need sideways scrolling.
- suggestion: one row per person and day (shares, value, average price, change), which opens to show the lots. That would show several insiders at once.

### 4. No split information for a stock I hold, days before its reported split
- kind: feature
- severity: medium (B-243, more evidence)
- evidence: see the META section above. New this round: the only headline has left the feed, the 560 alert is confirmed to fire falsely, and one SPLIT transaction gives the right value.
- suggestion: the smallest useful step is to rescale price alerts, or flag them, when Argus detects a split. For dates, show information statements in `recent_filings` and look for a split in the text of 8-K item 8.01.

### 5. The brief leaves out the Fed minutes on the day they came out
- kind: ux
- severity: low (gap left by B-242)
- evidence: `/api/market-context` has "FOMC Meeting Minutes" on 12-30 at 14:00. The brief's `macro` has `released: []` and only "Next: Initial Jobless Claims". The minutes have no number, so they appear in neither list, though the brief's headlines name them as a driver of the day.
- suggestion: list a past event without a figure as "released, no figure".
