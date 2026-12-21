# Round 042: trader (trading day, session 2026-12-18)

## Account
From `python scripts/sim.py status` at the end of the round (valued at the 12-18 close):

| | |
|---|---|
| Account value | **$9,593.16**, −4.07% since the start (2026-11-13). That is +$108.22 on the session, $7.48 of it SPY's dividend. |
| SPY over the same sessions (`sim.py report`) | −3.58%, so the account is **0.49 pp behind**. It was 0.48 pp behind last round. |
| Cash | $2,719.80 (28.4%), plus $15.53 dividends accrued. SPY's 12-18 ex-dividend added $7.48. |
| Realized P&L | −$518.19 |
| Trades | 22 in total, none this session |

Positions:

| Symbol | Qty | Close | Value | Weight | Unrealized |
|---|---|---|---|---|---|
| SPY | 3.2025 | 727.39 | $2,329.47 | 24.3% | −1.38% |
| META | 1.5764 | 712.46 | $1,123.12 | 11.7% | +12.31% |
| LNG | 3.234 | 306.63 | $991.64 | 10.3% | −0.83% |
| TMUS | 5.2579 | 164.96 | $867.34 | 9.0% | −3.63% |
| INTU | 2.8563 | 277.76 | $793.37 | 8.3% | −0.83% |
| NXPI | 2.7519 | 273.59 | $752.89 | 7.8% | +7.56% |

## What I did
**Market.** It was the third straight up day:
- S&P 500 +1.46% to 7301.33, Nasdaq 100 +1.53%, Russell 2000 +0.72%.
- VIX 17.39 (−14.7%).
- Fear & greed 46.4, but only 5 of 7 parts. Breadth is missing because the screener build failed (finding 1).
- Sector SPDRs: 3 of 11 above their 50-day and 6 of 11 above their 200-day.
- Yield curve: the 10-year is at 4.98%, the 10y−2y spread +17 bp.
- Michigan sentiment came in at 56.4 against 55.7 expected.
- The holiday week ahead: CB confidence 12-22; GDP, core PCE and durable goods 12-23. The market-context calendar has all of these.

Even after the rally, SPY's 727.39 is 1.2% below its 200-day (735.88) and below a falling 50-day (742.0). XLK's 168.27 is below its 50-day (171.35).

**Holdings.** All six rose (Dashboard: +$100.73, +1.49%, against SPY's +1.15% price move).
- **TMUS** +5.42%, back above its 50-day (161.0). Argus gives no reason for the move; the headlines are generic. The exit is at 150.
- **META** 712.46, far above its 560 exit. The FY+1 consensus is flat at 33.71.
- **LNG** 306.63, above its 50-day (301.7) and 200-day (271.3). I moved its thesis review (note 52) to 12-28.
- **INTU** 277.76. The FY+1 estimate is 25.90, unchanged over 7 days and above my 25 floor; the exit is at 262. The thesis is weakened but intact, so note 51's review today ends in a hold.
- **NXPI** +0.30% to 273.59. It fired alert 17 (≥ 270) again. That add is conditional on XLK closing above its 50-day, which hasn't happened.
- **SPY** went ex-dividend $2.337 on 12-18. Argus recorded it: $7.48 accrued, and Day % is the price move.

**Ideas.** The screener and breadth weren't available all round, so I had no universe to hunt in (finding 1). I worked from the `candidates` watchlist and Research instead:
- **RCL** +5.9% on Carnival's strong Q4 and bookings commentary (Argus research news explained it well). It is above its 50-day and 200-day, at a forward P/E of 15.9 with an analyst target mean of 358. I passed: beta 1.9, debt-to-equity 1.9 and a 7.9% FCF margin are too much cyclical risk for a market still below its 200-day.
- **PAYX** (4.2% yield, forward P/E 17.2): Argus's own news says it reports Christmas week, so I'm waiting for the print.

**Decision: no trades.** Neither of my stated triggers was met: a SPY close above its 200-day (re-add the core) or an XLK close above its 50-day (add NXPI). No exit was close either. A three-day rally from extreme fear, with PCE and GDP due 12-23, isn't a reason to change the plan. Cash stays at 28.4%.

I wrote note 57 (SPY, review 12-22) and archived the superseded note 56. Alerts 19 (SPY above 200-day) and 21 (XLK above 50-day) remain the triggers.

## Last round's changes
- **B-254 (an earnings date that passed with no result stays upcoming as "awaiting"): partly.** PAYX 12-17 still shows under `upcoming` with `status: "awaiting"` and the "date may be unconfirmed" note, in `/api/events`, the brief and `/api/earnings/PAYX` `next`. It hasn't been moved to `recent` by mistake, and no other symbol is wrongly awaiting. However, four days later Argus still shows 12-17 as the date, while its own PAYX news says it reports next week (finding 4).
- **B-255 (NVDA fundamentals): works for a single symbol, broken in batch views.** `/api/fundamentals/NVDA` is complete:
  - P/E 15.17 = 141.22 / 9.31. Market cap $3.39T follows the price.
  - Forward P/E 8.50, SMA50 174.1, SMA200 198.9.
  - FCF TTM $148.7B from SEC, margin 41.1%.

  The new fallbacks never reach the portfolio, watchlist or Compare views (finding 2). `ocf_margin_pct` and `peg` are null with `errors: {}`.
- **B-249 (brief market news): partly.** Grouping is fine; no story was merged or split wrongly. But the picks are weak: Hezbollah's Beirut rally and a Ukraine refinery strike were chosen over "Judge orders Trump tariff refunds" and CNBC's weekly wrap and week-ahead preview. The 10-item list has nothing from the 12-18 session itself (finding 3).
- **B-248 (ex-dividend Day %): works.** On SPY's ex-date (12-18) the quote shows `change_pct` 1.147 = 727.39 / 719.14 − 1, which is the price move, with `ex_dividend: 2.337`. The brief benchmark and Dashboard use the same 1.15%. Dividends shows `last_ex_date` 2026-12-18 at $2.337 × 3.2025 = $7.48, and `sim.py` `dividends_accrued` went from 8.05 to 15.53.

## Findings

### 1. A SEC 429 aborts the whole screener build; the status then says "not built yet" and hides the failure (breadth unavailable all round)
- kind: bug
- severity: high (blocks the screener and breadth, so the ideas step can't be done)
- evidence:
  - The build started on restart at 02:12:36 UTC. `/api/screener` showed `building: true, progress: "share bases"` for about 9 minutes.
  - Then it showed `{"built": false, "building": false, "waiting": "needs the screener's universe, not built yet (open the Screener page to build it)"}`, with no error field.
  - `data/server.log` has 940 `WARNING share basis for CIK …: sec … HTTP 429` lines (companyconcept `EarningsPerShareDiluted` / `…SharesOutstanding`). It ends with `ERROR background job screener failed` at `screener.py:693 build → revenue → best`, `ProviderError: sec … RevenueFromContractWithCustomerIncludingAssessedTax/USD/CY2025.json: HTTP 429`.
  - I pressed Build once (`POST /api/screener/rebuild` at 02:25:43). It failed the same way at about 02:28 (log line 3964), and the status went back to the same "open the Screener page to build it" text.
  - `market-context` `errors.breadth` says the same. Fear & greed is partial (5/7).
- suggestion:
  - Back off and retry on SEC 429s with a global request budget (SEC asks for at most 10 requests/s). The per-CIK share-basis calls appear to burn it.
  - A 429 on one frames concept shouldn't abort the build. Skip that concept, as the share-basis step does.
  - Keep `last_error` and its time in the status, and show it on the banner instead of "not built yet".

### 2. B-255's fallbacks (forward P/E, forward EPS, 50/200-day) only apply to single-symbol fundamentals; portfolio, watchlist and Compare still return silent nulls
- kind: bug
- severity: medium (wrong or missing numbers in the comparison views I screen candidates with)
- evidence:
  - `/api/fundamentals/META` gives `pe_forward` 21.14 (source `estimates`), `eps_forward` 33.71 and `sma50` 649.7 (source `history`).
  - `/api/watchlists/candidates/fundamentals` → `metrics.META`: `pe_forward`, `eps_forward`, `sma50` and `sma200` are all null, with `errors: {}`.
  - The same happens for INTU (single view: 10.72), TMUS (11.80), LNG and NXPI. `/api/portfolios/bot0-sim/fundamentals` and `/api/compare?symbols=META,INTU,NVDA&fields=pe_forward,sma50,pe_ttm` are the same: META and INTU null, NVDA filled because Yahoo has it.
- suggestion: Run the same fallback step in the batch fundamentals path (portfolio, watchlist, compare), or name the source in `errors` when a field stays null.

### 3. Market news: 10 items, none from the last session; the brief picks geopolitics over market news
- kind: bug
- severity: medium
- evidence:
  - `/api/market-news` (Sunday night) has exactly 10 items, 12-19 07:12 to 12-20 20:11. Nothing is from the 12-18 session, although Research → RCL shows ChartMill "S&P 500 Top Movers in Today's US Session" and the Carnival-driven cruise rally that day.
  - The brief's `market_news` is "S&P 500 43 points from ending a 3-month losing streak", the Basra tankers, the Ukraine refinery strike, Bessent/Nvidia, and "One killed after Hezbollah stages largest anti-government rally yet in Beirut".
  - On the same list but not picked: "Judge orders Trump tariff refunds in class action", CNBC "From market rout to rally: How we navigated Wall Street's wild week" and "3 big things we're watching in the holiday-shortened trading week ahead".
- suggestion:
  - Keep the last session's items when weekend news fills the list (cap by session, not count, as in B-190).
  - Score non-market geopolitics below tariff, Fed and earnings items.
  - Let the weekly wrap and the week-ahead preview count as wraps.

### 4. An "awaiting" earnings date keeps the stale date for days while Argus's own news names the new week (PAYX)
- kind: ux
- severity: low
- evidence:
  - `/api/earnings/PAYX` `next` = `{"date": "2026-12-17", "status": "awaiting", "note": "Date passed with no result yet; the date may be unconfirmed."}` on 12-21.
  - Research → PAYX news for 12-18 includes "Will Christmas Week Deliver Cheery Earnings From HR Outsourcer Paychex…" and "PAYX Gears Up to Report Q2 Earnings".
  - Last year's report was 12-19 (Friday).
  - The brief still shows it as a 12-17 report under watchlist earnings.
- suggestion: While a symbol is awaiting, refetch the date from a second source (Nasdaq or Yahoo calendar). Once a newer future date appears, show "moved to …" (B-176), or say "date unknown" rather than keep the passed date.

### 5. SPY's quote `as_of` is the request time, not the session close
- kind: bug
- severity: low
- evidence:
  - `uv run argus quotes SPY --json` → `"as_of": "2026-12-21T02:12:39"` (Monday night UTC) with `session_date` 2026-12-18.
  - NVDA and PAYX in the same kind of call give `"as_of": "2026-12-18T21:00:0x"`.
  - SPY is the one with `ex_dividend: 2.337`, so the dividend enrichment may be rewriting the timestamp.
- suggestion: Keep the provider's quote time, or the session close, when enriching the quote.

### 6. Fear & greed is scored on 5 of 7 parts with no warning on the score itself
- kind: ux
- severity: low
- evidence: `market-context` → `fear_greed.score` 46.4 with `rating: null`, `partial: true`, missing "Price strength" and "Price breadth". The rest of the round's figures are known items (B-036, B-212). With breadth down all round (finding 1), 46.4 "neutral-ish" compares with last round's full 30.7, but only part of the move comes from the market.
- suggestion: Show the score as "46 (5/7)" in the brief and the Markets card, or blank it while it is partial.

### 7. Nothing explains a holding's +5.4% day (TMUS)
- kind: feature (more evidence for B-218 / B-096)
- severity: low
- evidence:
  - The brief's top gainer is TMUS +5.42% ($44.59, the biggest dollar move).
  - Its headlines are "Is The Market Underpricing T-Mobile Stock?" and a winter-readiness PR. Research → TMUS news has no rating change, filing or sector item.
  - Peers VZ and T are only in weekend opinion pieces.
- suggestion: In the brief, put next to a big mover its sector ETF's move and peers' moves (VZ, T), plus any analyst rating change or 8-K that day.

## Recommendations (day off only)
n/a (trading day)
