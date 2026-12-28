# Round 047: trader (day off, last session 2026-12-24)

## Account
From `python scripts/sim.py status` (`day_off: true`, `can_trade: false`), valued at the 12-24 close:

| | |
|---|---|
| Account value | **$9,746.19**, −2.54% since the start (2026-11-13) |
| SPY over the same 29 sessions (`sim.py report`) | −1.87%, so the account is **0.67 pp behind** |
| Cash | $1,269.85 (13.0%), plus $15.53 dividends accrued |
| Realized P&L | −$518.19 |
| Trades | 23 in total, none this round |

| Symbol | Value | Weight of the account | Unrealized |
|---|---|---|---|
| SPY | $3,824.18 | 39.2% | +0.32% |
| META | $1,161.63 | 11.9% | +16.16% |
| LNG | $1,017.42 | 10.4% | +1.74% |
| TMUS | $909.04 | 9.3% | +1.00% |
| INTU | $812.36 | 8.3% | +1.55% |
| NXPI | $736.19 | 7.6% | +5.17% |

House rules hold: SPY is under 50%, every stock is under 25%, and there are 6 positions.

## What I did: the portfolio review

**What worked and what didn't.** This is profit per symbol since the start, including closed trades and accrued dividends. I added it up from the trade log, because Argus doesn't show it. It totals −$253.81, which matches the account.

| META | NXPI | LNG | TMUS | INTU | XLV (sold) | ADBE (sold) | SPY | NVDA (sold) |
|---|---|---|---|---|---|---|---|---|
| +$162 | +$36 | +$17 | +$15 | +$12 | −$67 | −$99 | −$140 | −$191 |

- The five stocks I hold are up $244. The three names I sold cost $357.
- **Trading SPY in and out cost about $93, or 0.93 pp. That is more than the whole gap to SPY.** I sold 3.85 shares at an average of 711.1 (11-20, 12-07, 12-14), then bought 4.37 at an average of 735.2. The $93 is 3.85 shares times that difference.
- Lesson: trimming the index core on weakness and buying it back above the 200-day average has lost money each time. A tight trim rule invites a repeat.

**Theses**, against today's figures in Argus:

| Holding | Latest evidence | Verdict |
|---|---|---|
| META | Next-year EPS 33.69 (33.71 a week ago), forward P/E 21.9, 13.6% above its 50-day. Next report 01-26. | Intact |
| LNG | Next-year EPS 24.73: down from 25.07 a week ago, still above 23.01 a month ago. My exit is 23 or lower. | Holds, no add |
| TMUS | Next-year EPS 13.98 (14.01 a week ago). Back above its 50-day (162.4), still below its 200-day (179.4). | Intact |
| INTU | Next-year EPS 25.88, against my floor of 25. Still 7.6% below its 50-day. | Weakest; hold |
| NXPI | Next-year EPS 18.33, flat. Price 267.52, above both averages. | Intact |

**Risk** (Argus, which leaves cash out):
- Beta 0.78 and volatility 15.8%, the same as SPY's. Counting cash, beta is about 0.68.
- "SPY falls 10%" costs an estimated $660, about 6.8% of the account.
- META and NXPI are 22% of the invested money and 41% of its risk.
- Including what SPY holds, technology is 34.5% and communication services 28.6% of the invested money.

**Coming up:**
- 12-30: FOMC minutes. 12-31: jobless claims. 01-05: ISM manufacturing and JOLTS.
- 01-08: payrolls, and INTU goes ex-dividend ($1.38 a share, $3.94 for me).
- No holding reports in the next two weeks. The first is META on 01-26.
- META's 2-for-1 split is reported for January, but Argus has no date (finding 4).

**Plan for Monday's session (12-28).** Doing nothing is the default.

| If | Then |
|---|---|
| SPY closes below 725 (alert 22) | Trim toward 25% only if breadth is also weak: under 50% of the top 500 above their 50-day (57.4% now). Otherwise wait for a second close below 725. This is looser than note 65, because of the $93 above. |
| NXPI closes above 270 **and** XLK above its 50-day (169.06; now 167.56) | Add to about 10% |
| XLV closes above its 50-day (182.03; now 181.48) | Review a re-entry |
| INTU closes below 262, or its next-year EPS falls below 25 | Sell |
| Any other exit (META 560, LNG 261, TMUS 150, NXPI 232) | Sell; they are 15% to 32% away |

The chip export bill is Monday's main risk for NXPI. An NVDA headline on 12-27 says the president won't sign it. NVDA (12-30 review) and PEP (next-year EPS still 8.55, down from 8.59 a week ago) stay out.

**Ideas.** My usual screen gives 39 matches, up from 32. I researched none of the new ones, since I can't trade today.

## Last round's changes
- **B-274 (current quarter in the screener): works.** After a fresh build:
  - MU, ORCL, ACN and PAYX have the same quarterly growth as the stock page, and TTM revenue that matches (ORCL differs by 0.001%).
  - ACN now fails "growth ≥ 5%" (3.7%). COST's TTM ROE is 40.8%, on its 11-22 balance sheet.
  - P/E still differs for ACN (15.2 vs 16.0) and ORCL (21.4 vs 20.5). That fits B-207 and B-280.
- **B-276 (partial analyst answers): no gap seen.** NXPI's estimates and four months of ratings are complete. The other seven stocks I loaded have next-year estimates and no errors. No Yahoo failure happened, so the error path is still untested live.
- **B-279 (January):** not due yet. Today's build has 5,319 companies and breadth counts 500.
- **B-260:** not testable; no ex-dividend day.

## Findings

### 1. Compare's chart and table disagree for the same period, even on direction (META 3 months: +3.0% vs −5.2%)
- kind: bug
- severity: high (a wrong-looking number on the page used to choose between stocks)
- evidence: `/compare` in the browser with SPY, META, LNG, TMUS and INTU:

| Period | Symbol | Chart | Table | Chart starts | Table starts (`/api/returns`) |
|---|---|---|---|---|---|
| 1M | META | +17.2% | +24.9% | 11-27 | 11-24 |
| 1M | SPY | +1.6% | +3.0% | 11-27 | 11-24 |
| 3M | META | **+3.0%** | **−5.2%** | 09-28 | 09-24 |
| 1Y | META | +11.1% | +10.4% | 2025-12-26 | 2025-12-24 |

  - YTD and 5Y agree. The stock page agrees with the table.
  - Cause, from the code: `compare_history` in `backend/argus/app.py` counts 31, 92 or 366 days back from today's date. The table counts calendar months back from the last session. A long weekend widens the gap, but different day counts mean it can also differ on a normal day.
- suggestion: start the chart at the same base dates as `/api/returns`.

### 2. VIX shows 0.00% for a session when it fell 5.5%
- kind: bug
- severity: high (wrong number on Markets and in the brief)
- evidence:
  - `/api/market-context` and the brief give ^VIX last 14.82, change 0.0. `/api/history/^VIX` has 15.68 on 12-23 and 14.82 on 12-24, a fall of 5.5%.
  - The sparkline ends 17.35, 14.82, 14.82, so 12-23's close has been overwritten.
  - Cause: `argus quotes ^VIX` returns `prev_close` 14.82, the same session's own close. `with_quote` writes it over the correct 12-23 bar. The `_stale` check added for B-066 only catches a previous close from an *older* session.
  - The other indices are right. ^TNX also has `prev_close` equal to its price (5.028), but its 12-23 bar says 5.028 too, so I can't call that one wrong (B-238).
- suggestion: when the quote's previous close equals its own price and the prior session's bar differs, keep the bar. Related: B-066, B-210 and B-238; this is a new case.

### 3. The brief's market news leaves out the session wrap and the chip bill, and picks a Chilean mine
- kind: bug
- severity: medium (B-249 again; it is marked done)
- evidence:
  - The brief's four `market_news` items are Russian oil plants, CNBC's week ahead, UAE markets and a Chilean copper mine.
  - `/api/market-news?limit=30` also had "Wall Street ends higher on Christmas Eve on trade optimism, megacap gains" (12-24 21:39 UTC) and "Stocks hesitant as US bill to curb China's chip access casts shadow" (12-28 01:09). Neither was picked.
  - Markets shows the newest 10, all from 12-25 or later, so the wrap isn't there either. "Deadly Taiz market strike" is there, probably because of the word "market".
  - "Trump won't sign chip export control bill" (12-27) appears only under NVDA's news.
- suggestion: always include the last session's wrap in the brief and on Markets until the next session closes, and rank US index and policy stories above foreign ones.

### 4. META's January split is days away and Argus still has no date for it
- kind: feature
- severity: medium (B-243, now time-sensitive)
- evidence:
  - META is 11.9% of the account. Argus's only source was a 12-10 headline, "Meta's 2-for-1 Stock Split Arrives in January". `/api/events` and `split_warnings` show nothing, and I can't confirm the date or ratio.
  - After a 2-for-1 split, META would trade near 368, under my exit alert at 560. I expect that alert to fire falsely, but haven't tested it.
  - B-243 also notes that `sim.py` doesn't handle splits, so the account could show a false 50% loss on META. That part is for a human.
- suggestion: show announced splits in events and the brief. On the split date, adjust price alerts or mark them for review.

### 5. SPY's P/B of 1.7 is wrong, and Compare highlights it as the best in the row
- kind: bug
- severity: medium
- evidence:
  - `/api/fundamentals/SPY` gives `pb` 1.72 from Yahoo. IVV shows 1.72 and QQQ 1.90; VOO and XLK have none.
  - From Argus's screener, the 415 companies with a positive P/B among the 500 largest have a combined P/B of 5.0. That group isn't exactly the S&P 500, but it is nowhere near 1.7.
  - Compare highlights SPY's 1.7 as the most favorable, against META 6.9 and TMUS 3.3.
- suggestion: hide P/B for ETFs, and leave ETFs out of the P/B highlight.

### 6. TMUS shows a 5-year dividend growth of +123.7% a year, highlighted as the best
- kind: bug
- severity: low
- evidence: Compare and `/api/fundamentals/TMUS` (source Finnhub). At that rate the dividend would have grown 56-fold in five years. Argus's stored payments, which begin in 2024, total $2.83 for 2024 and $4.23 for 2026, about 22% a year. Why Finnhub's figure is so high is unconfirmed; a near-zero starting value would explain it.
- suggestion: compute it from full years of stored dividends, and show "–" when there aren't five.

### 7. The Transactions page is hard to read on a phone: each trade takes up to 200 px
- kind: ux
- severity: low
- evidence: `/transactions` at 390 px. The Note column is off-screen to the right but wraps narrowly, so it stretches every row. Three trades fill most of a screen and the whole page is 3,842 px tall for 23 trades. The notes can't be read without scrolling sideways.
- suggestion: on phones, put the note under the trade on its own line, cut to two lines.

### 8. Stock page and screener disagree on COST's ROE (31.1% vs 40.8%)
- kind: bug
- severity: low
- evidence: the stock page uses Finnhub's 31.1%. The screener divides TTM net income of $9.74B by the 11-22 equity of $23.87B. The equity matches Argus's SEC statements; I didn't check the TTM net income separately. Equity fell from $33.5B in May, so Finnhub's figure may use an older or average balance; that is unconfirmed. The stock page has SEC-based ROE for MU, ORCL, ACN and PAYX, where the two views agree within half a point.
- suggestion: use the SEC figure for COST too. B-270 already found its quarters for the screener.

## Pages checked
I viewed Dashboard, Analysis, Markets, Watchlist, Transactions, Alerts and Screener at desktop and phone width. Compare, DCF, Data, Account and META's stock page I viewed at desktop width, and the sign-in page at phone width.
- No page errors on the signed-in pages, and none of them overflows sideways.
- DCF's META result adds up by hand ($410.47).
- A dry-run restore of my own backup lists the right counts: 23 trades, 22 alerts, 66 notes.
- I didn't test sharing or password changes, as those need a second account or a password.
- The first brief after the restart took 13.3 s, and the screener took about 14 minutes to build (B-026, B-212).

## Recommendations (day off only)
1. **Fix the two wrong numbers, Compare's chart (1) and VIX (2).** They decide which stock looks stronger and whether fear is falling.
2. **Do B-282 before 1 January.** About 70 companies, including NEE, DUK and SO, are due to lose P/B, ROE and debt/equity in the screener. Without it I could wrongly rule out utilities as a defensive buy.
3. **Show announced splits and protect price alerts (B-243).** It stops a false exit signal on my biggest stock in January.
4. **Show profit per symbol, sold positions and dividends included (new; near B-194).** The Dashboard gives one realized total. This table is how I found that trading SPY in and out cost more than my whole gap to the index, and it changed my trim rule.
5. **Add a cash balance (B-168).** The Dashboard says I'm 0.62 pp ahead of SPY; with cash I'm 0.67 pp behind. Weights and risk are off for the same reason, which affects every sizing decision.
