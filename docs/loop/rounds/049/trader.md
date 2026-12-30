# Round 049: trader (trading day, session 2026-12-29)

## Account
From `python scripts/sim.py status`, valued at the 12-29 close:

| | |
|---|---|
| Account value | **$9,692.69**, −3.07% since the start (2026-11-13), −$22.03 on the day |
| SPY over the same sessions | −2.40% (736.27 against 754.37), so the account is **0.67 pp behind** (0.76 pp on 12-28) |
| Cash | $1,269.85 (13.1%), plus $15.53 dividends accrued |
| Realized P&L | −$518.19 |
| Trades | 23 in total, none this round |

I worked out the SPY figure from `docs/loop/sim/equity.csv` and the 12-29 close. I did not run `sim.py report` or `save`.

| Symbol | Close | Day | Value | Weight of the account | Unrealized |
|---|---|---|---|---|---|
| SPY | 736.27 | −0.31% | $3,803.72 | 39.2% | −0.22% |
| META | 722.07 | −0.97% | $1,138.27 | 11.7% | +13.83% |
| LNG | 318.12 | +1.26% | $1,028.80 | 10.6% | +2.88% |
| TMUS | 171.60 | +0.20% | $902.26 | 9.3% | +0.25% |
| INTU | 277.85 | −0.74% | $793.62 | 8.2% | −0.79% |
| NXPI | 269.14 | −1.03% | $740.65 | 7.6% | +5.81% |

House rules hold.

## What I did
**Market.** The S&P 500 fell 0.34%, the Nasdaq 100 0.60% and the Russell 2000 0.22%. Headlines blame thin trading, higher Treasury yields and Alphabet's fall after a cyberattack on Google's Gemini.
- VIX 15.55 (+0.78%), 10-year yield 5.06% (+3 bp), oil settled at $78.93 (−1.2%).
- Breadth: 205 up, 293 down. 55.4% of the top 500 are above their 50-day average and 59.2% above their 200-day; 12 new highs, 1 new low.
- Fear & greed 63.5 (7 of 7 parts). 5 of 11 sectors are above their 50-day.

**The plan, checked:**

| Rule | Now | Result |
|---|---|---|
| SPY closes below 725: trim if breadth is weak | 736.27; breadth 55.4% | Not met |
| NXPI above 270 **and** XLK above its 50-day: add to ~10% | 269.14; XLK 166.30 against 168.28 | Neither half met |
| XLV above its 50-day: review a re-entry | 181.71 against 182.21 | Not met |
| INTU below 262, or next-year EPS below 25: sell | 277.85; EPS 25.88 | Not met |
| Other exits (META 560, LNG 261 or EPS 23, TMUS 150, NXPI 232) | 14% to 29% above; LNG EPS 24.73 | Not met |

SPY is back below its 200-day average (737.77), three sessions after the 12-24 cross that made me re-add. The break is 0.2%, and selling SPY on small breaks has cost me about $93 so far, so I held.

**Holdings.** The next-year EPS estimates match Monday's. The news that mattered was INTU's: its CFO sold 97% of his directly held shares on 12-24. I held, because he also sold most of his vested shares in January 2026 (finding 1).

**Ideas.** My usual screen gives 32 matches. I looked at these:
- **TEL** is the best candidate: forward P/E 14.3, next-year EPS 15.35 (14.43 90 days ago), above both averages. Not now: it reports on 01-19, it fell after each of its last four earnings beats (−1.0% to −9.1%), and technology is weak.
- **ALSN**: forward P/E 10.8, next-year EPS up from 11.26 to 11.60 in 30 days. Its +121% revenue growth looks like an acquisition, so I want to check its debt first. Added to the watchlist.
- **NFLX, FICO, RDDT, EXE**: next-year EPS cut over 90 days in all four. FICO's went from 64.22 to 50.03.
- **REGN**: rising estimates, but up 40% in 3 months and 2% below its median target.

**Trades: none.** No rule fired, and no idea was good enough to buy with SPY and XLK both below their averages. I saved review notes 71 (INTU), 72 (SPY) and 73 (TEL).

**Next session (12-30).** Same rules. Chicago PMI is at 09:45 and the FOMC minutes at 14:00; jobless claims are on 12-31.

## Last round's changes
- **B-249 (market wrap): works.** The brief leads with "Stocks Drop as Treasury Yields Rise: Stock Market Today" (21:10 UTC). The opening-bell preview and "top 10 things to watch… Tuesday" are in `/api/market-news` but not in the brief. What remains is finding 2. The New Year weekend case is still to come.
- **B-296 (failed Yahoo answers): no gap seen.** About 40 seconds after the screener build started, NVDA, PEP, META and NXPI had full analyst data. Of the 23 companies I loaded, none had an empty answer. No request failed, so I didn't see the error path live.
- **B-288 (fund P/B): fixed.** VTV now shows 3.07, SPY 4.89 and QQQ 7.51.
- **B-298 (breadth right after the build): not seen this time.** The build finished at 02:25:57 UTC, and all nine calls from 02:26:11 to 02:27:25 had all 500 stocks. One clean run doesn't show it is fixed.
- **B-297 (MCY, WMK, NGL): still broken.** `POST /api/screener` still gives `market_cap: null` and `pe_ttm: null` for all three.

## Findings

### 1. Insider trades don't show how much the seller still holds, though Argus receives it
- kind: feature
- severity: medium (it is what decides whether an insider sale matters)
- evidence:
  - The brief's INTU headline says "CFO Sells 97% of Shares". Research → Insiders lists his four sales on 12-24 (494, 3,023, 2,222 and 1,247 shares), with no way to check the 97%.
  - Finnhub's `/stock/insider-transactions` returns `share`, the holding after each trade. For those sales it falls from 5,974 to 236. He sold 6,986 of 7,222 shares, or 96.7%.
  - The same field shows he went from 1,871 to 536 shares in January 2026, so this is a habit. That is why I held.
  - `insider_summary` in `backend/argus/services/research.py` drops the field.
- suggestion: keep `share` as "held after" in the API, MCP and the Insiders table, and show the percentage sold per person and day. Leave out derivative rows, which count awards rather than shares held.

### 2. The brief never names the day's main story: Alphabet's fall after a cyberattack
- kind: ux
- severity: low (left over from B-249)
- evidence:
  - The brief's five items at 02:27 UTC: two wraps about yields and chipmakers, evening futures, oil, and "Canada's New Stratus Energy secures majority stakes in two Venezuela oil contracts".
  - `/api/market-news?limit=50` also had "US Equities Fall for Second Day as Alphabet Slides After Google Cyberattack" (21:55 UTC) and "S&P 500, Nasdaq Drop Most In A Week After Cyberattack Targets Google's Gemini" (22:53 UTC).
  - Likely cause, from the code: `pick_market_news` allows two wraps, and both slots were taken. The Venezuela item then fills a place on the word "oil".
- suggestion: for the second wrap, prefer one that names a company or cause the first one doesn't.

### 3. "Dividend yield (TTM)" matches neither the trailing nor the forward yield
- kind: bug
- severity: low (B-043, more evidence)
- evidence: `/api/fundamentals` against `/api/portfolios/bot0-sim/dividends`, at the same prices:

| Symbol | Stock page "TTM" | Last 12 months ÷ price | Analysis (forward) |
|---|---|---|---|
| INTU | 1.88% | 1.79% | 1.99% |
| SPY | 1.03% | 1.08% | 1.27% |
| TMUS | 2.45% | 2.47% | 2.73% |

- suggestion: work out both yields from Argus's own dividend history and today's price, and label each one.

### 4. Nothing says when a fired moving-average signal has reversed
- kind: feature
- severity: low (related to B-256)
- evidence: alert 19 (SPY closes above its 200-day) fired on 12-24, and I bought on it. On 12-29 SPY closed back below. `/api/alerts` has it (`side: "below"`, `since: "2026-12-29"`), but the brief has `alerts_fired: []` and the Dashboard says nothing. I only saw it on the Alerts page.
- suggestion: when a fired moving-average alert's condition stops being true, list it once in the brief as "no longer true". Today's workaround is a second, opposite alert.

### 5. Compare on a phone shows one company at a time
- kind: ux
- severity: low
- evidence: at 390 px wide, `/compare` with five symbols shows the indicator names, the SPY column and a sliver of META. Comparing two companies means scrolling sideways and remembering the numbers.
- suggestion: narrow the columns on phones and show only the ticker in the header, so two or three fit.
