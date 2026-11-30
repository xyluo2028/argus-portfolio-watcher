# Round 027: trader (trading day, session 2026-11-27)

## Account

From `python scripts/sim.py status`, after the round's trade:

| | |
|---|---|
| Account value | **$9,564.78**, −4.35% since the start (11-13) |
| SPY over the same period (Argus performance, from my 11-13 fill) | −3.23%, so I'm 1.12 pp behind |
| Argus time-weighted return (`/api/portfolios/bot0-sim/performance?range=all`, before the trade) | −4.31% (it leaves out cash) |
| Cash | $25.69 (0.3%), plus a $6.15 TMUS dividend accrued |
| Realized P&L | −$203.49 |
| Trades | 12 in total, 1 this session |
| Session P&L (brief) | +$116.03 (+1.32%) vs SPY +1.62% |

Positions at the 11-27 close (share of the account):

| Symbol | Weight | Close | Gain or loss on cost |
|---|---|---|---|
| SPY (3.9783 shares) | 30.3% | 728.32 | −2.5% |
| XLV | 12.3% | 184.20 | −2.1% |
| ADBE | 12.2% | 234.79 | −2.5% |
| META | 10.4% | 628.96 | −0.9% |
| LNG | 10.3% | 305.04 | −1.4% |
| TMUS | 9.4% | 170.19 | −0.6% |
| INTU | 8.1% | 271.94 | −2.9% |
| NVDA | 6.7% | 150.49 | −8.4% |

House rules: every stock is under 25% and SPY is under 50%. I hold 8 positions, and the account has no leverage.

## What I did

**Market (11-27 half day, `/api/market-context`, Markets page):**
- The S&P 500 rose 1.60% to 7,297. The week was +5.6%, which the headlines call the best week of 2026. The Nasdaq 100 rose 2.61% and XLK 2.8%, but XLK is still −15.5% over one month.
- VIX was 23.81 at the 11-27 close. It was 28.29 at the 11-25 close, so it fell 15.8%. Argus shows −11.2% (finding 1).
- The 10-year yield is 4.94%, and 7 of 11 sectors are above their 50-day average.
- Breadth, once the screener universe built at 02:24 UTC: 60.2% of the top 500 are above their 50-day average and 59.4% above their 200-day. 419 rose and 79 fell, with 14 new highs and 0 new lows.
- Fear & greed: 29 "Fear" with all 7 parts. Before breadth loaded it read 9 with 5 of 7.
- Argus's calendar shows FOMC on 12-09. Its economic calendar has nothing between 11-27 and 12-03, though the headlines say the jobs report is coming this week (finding 3).
- **My read:** a broad relief rally. Breadth has turned, but SPY is still below its 200-day (733.34) and its 50-day (757.20), both computed from `/api/history/SPY?period=1y`.

**Holdings:**
- **NVDA** closed 150.49 (+0.8%). The day's range was 145.39–151.98, so it didn't close below my 145 exit.
  - Research news: Jensen Huang is back as CEO and heads to Congress this week. Steve Eisman wants the board to resign. NVDA is −30% over the last month.
  - Analysts: 63 cover it. Ratings moved toward hold (holds went from 2 to 12 in a month). The median target is 240.
  - P/E TTM is 16.0, below anything in its five-year history.
  - EDGAR, checked by hand because Argus can't show it (B-121), still has **no 10-Q and no NT 10-Q**. The 8-Ks of 11-11 and 11-22 are item 5.02 (officer changes).
  - **Decision: hold.** My exit stays: sell on a close below 145, or on a late-filing notice or a missed deadline (about 12-04). I wrote this in note 16.
- **INTU** closed 271.94, above my 262 exit, so I hold. Headlines say it is selling Mailchimp ("refocuses the business"), and the analyst median target is 332.5. Note 9 comes up for review on 12-04.
- **ADBE** (+0.8%; earnings 12-09 after the close), **META** (+3.1%), **LNG** (+1.0%; FERC approved Sabine Pass Stage 5 on 11-24), **TMUS** (+2.4%; SpaceX spectrum headlines are a competitive watch item) and **XLV** (+0.3%): every thesis is intact, and no exit alert is close.
- Dividends:
  - NVDA goes ex-dividend on 12-02 at $0.25 a share, about $1.07 for me.
  - TMUS pays $6.15 on 12-10.
  - Argus projects SPY, XLV and META ex-dates in mid-December.

**Ideas:**
- The screener couldn't be used until 02:24 UTC, 12 minutes after the server started (finding 4).
- Once it built, I ran this screen: P/E TTM 5–18, revenue growth ≥ 8%, net margin ≥ 10%, market cap ≥ $10B, sorted by P/E.
  - Results: VG, EXE, CF, ACGL, AR, MU, FSLR, CQP, RNR, KEY, GS, DECK.
  - Mostly energy, insurers and banks: cyclicals at cyclical-peak margins.
- I also checked the watchlist candidates:
  - UTHR: P/E TTM 22.6, forward 18.8
  - PAYX: P/E TTM 23.4, forward 18.5
  - PEP: 144.60, far above my 135 alert
  - RCL: P/E TTM 18.7, forward 15.4
- With only idle cash to deploy and 8 positions already, nothing beat adding to the index.

**Trade:**

| Side | Symbol | Qty | Fill (11-27 mid) | Amount |
|---|---|---|---|---|
| BUY | SPY | 0.8282 | $724.385 | $599.94 |

- **Why:** my 11-20 trim note (12) had two re-add triggers: "S&P reclaims its 50-day **or** breadth turns (new lows fade, >50% above 50d)". Breadth turned: 60.2% are above their 50-day, there are 0 new lows, and fear & greed rose from single digits to 29.
- The price trigger isn't met: the close of 728.32 is below my 733 level and the 200-day. So I put in only idle cash and sold nothing to fund it.
- The rest of the trim (about 0.7 shares) waits for a close above 733.
- The fill (724.39) is 0.5% below the close.
- SPY is now 30.3% of the account, under the 50% cap.
- Thesis is note 18 (review 12-11). I added alert 13: SPY ≤ 700, the invalidation level, where I'd trim back to about 24%.
- Note 16 is the NVDA hold. I archived note 17 (the "no re-add" note written before breadth loaded).
- Last round's plan said "re-add SPY only on a close above 733". Breadth data that I didn't have when I wrote that plan changed the call. This is why a breadth number missing for the first 12 minutes of the round matters (finding 4).

**Plan for the 11-30 session:**
- Sell NVDA on a close below 145, or on an NT 10-Q.
- Sell INTU on a close below 262.
- Add the remaining ~0.7 shares of SPY on a close above 733. That needs cash, so it would come from trimming the weakest holding.
- No adds to ADBE or INTU before ADBE reports on 12-09.

## Last round's changes

- **B-204 (VIX gauge non-session bar): partly fixed.**
  - `last` is right: 23.81, dated 11-27, and the UI rounds it.
  - But the 1D change and the sparkline still use the 11-26 Thanksgiving bar as the previous session. See finding 1.
  - `/api/history/^VIX` still has the 11-26 bar, as last round said.
- **B-205 (LYV net margin): works.**
  - `/api/fundamentals/LYV` gives `net_margin_pct` −0.19 next to `eps_ttm` −0.22.
  - QSR gives 15.35% and EPS TTM 4.30, as intended.
  - But the same LYV card shows ROE +200% (Finnhub). See finding 2.
- **B-202 (screener EPS TTM across a reverse split): works.**
  - CRC's stock-page EPS TTM is −5.67 and BYND's is −16.80.
  - After the rebuild, the screener (`POST /api/screener` with `symbols`) gives BYND `eps_diluted_ttm` −16.48 and ALIT −38.69.
  - LYV: net income TTM −$48.1M, net margin −0.22%, ROE −12.18%.
  - The rebuild finished, in about 12 minutes (finding 4).

## Findings

### 1. VIX 1D change still uses the Thanksgiving bar: −11.16% shown, −15.84% actual (B-204 only half fixed)
- kind: bug
- severity: medium (the gauge I use for the daily regime call shows the wrong move)
- evidence:
  - `/api/market-context` `^VIX` gives `last` 23.81, `as_of` 2026-11-27, `change` −2.99 and `returns.1D` −11.16.
  - 23.81 + 2.99 = 26.80, which is the close of the **11-26** bar (Thanksgiving, a market holiday).
  - The last real session before 11-27 was 11-25, with a close of 28.29 (`/api/history/^VIX?period=1mo`). So the change is −4.48 (−15.84%).
  - The gauge's `spark` ends `…26.36, 26.8, 23.81`, so the holiday bar is still plotted.
  - The Markets page shows "23.81 −11.16%".
  - ^GSPC and ^TNX have no 11-26 bar, so their 1D figures are right (+1.60%, +9 bp).
- suggestion:
  - Apply B-204's non-session filter to the bar series before computing `change`, `returns` and `spark`, not only to `last`.
  - Test: a series ending 11-25 (28.29), 11-26 (26.80, holiday), 11-27 (23.81) gives −15.84%.

### 2. Stock page mixes SEC and Finnhub profit figures with opposite signs: BYND operating margin +125.37% while every SEC quarter has an operating loss
- kind: bug
- severity: medium (a quality check before buying reads a deep loss-maker as hugely profitable)
- evidence:
  - `/api/fundamentals/BYND` gives `operating_margin_pct` **+125.37** (source finnhub), `net_margin_pct` −119.6 (sec), `roe_pct` +28.9 (finnhub) and `roa_pct` +57.9 (finnhub).
  - `/api/financials/BYND?period=quarterly` gives operating income of −92.96M (Q3 2026), −30.81M, −41.10M, and null for Q4 2025. Every reported quarter is a loss, so a positive operating margin is impossible.
    - The Q4 2025 operating income is null, so B-205-style derivation has a gap there too.
  - ROE and ROA are positive only because of the one-off +$409M net income in Q4 2025, while SEC net margin follows EPS (B-205's rule). So two cards on one page use two different net income bases.
  - The same pattern shows on LYV: `net_margin_pct` −0.19 (sec) next to `roe_pct` **+200.03** (finnhub).
- suggestion:
  - When Argus has an SEC TTM figure, compute operating margin, ROE and ROA from SEC (as net margin already is), or drop the Finnhub value when its sign disagrees with the SEC figure.
  - Label the source on each value.
  - Follow-up to B-205 and B-200, on the stock page.

### 3. The economic calendar for the coming week is nearly empty: no ISM manufacturing, no jobs report, nothing on 11-30, 12-01, 12-02 or 12-04
- kind: bug
- severity: medium (the jobs report is this week's main macro event and I can't see its date in Argus)
- evidence:
  - On Sunday night, `/api/market-context` `calendar.events` has 7 rows: one on 11-27 (Dallas Fed PCE) and six ISM services rows on 12-03.
  - `errors` mentions only breadth, so nothing says days are missing.
  - `data/cache/econ_releases.json` holds 7 rows, all dated 11-27.
  - Research headlines in Argus say "…As Nvidia Hearing, Jobs Report Loom" (NVDA news, 11-30 01:51 UTC). The calendar has no payrolls row and no ISM manufacturing row.
- suggestion:
  - Same family as B-135 (rows vanish when the feed drops a day) and B-156.
  - At minimum, report "n of m days returned no rows" in `errors`, so a silent gap isn't read as a quiet week.
  - Better: seed the fixed-schedule releases (NFP on the first Friday, ISM on the first business day) from a static schedule when the feed has none.

### 4. Screener and breadth unavailable for 12 minutes after a restart ("share bases"), and the banner says to press Build while a build runs
- kind: perf
- severity: medium (no screener and no breadth for the first 12 minutes of a trading round, and the missing breadth reversed a trade decision)
- evidence:
  - The server started at 02:12:19 UTC.
  - `/api/screener` returned `built: false, building: true, progress: "share bases"` every minute from 02:13 to 02:23 UTC.
  - It returned `built: true` (5,343 companies) at 02:24, about 12 minutes after the start.
  - Throughout, the Markets page showed the banner "Some sources didn't answer: breadth (needs the screener's universe (Screener page → Build))". That banner tells me to press Build although a build is already running.
  - Fear & greed read "Partial (5 of 7)", score 9. Once breadth loaded it read 29 "Fear", the jump B-036 describes.
  - **This changed my decision.** Before the build I had decided and written "no SPY re-add". The breadth numbers that arrived at 02:24 (60% above their 50-day, 0 new lows) met my re-add trigger, and I bought.
  - r026 said the first rebuild takes about 10 minutes.
- suggestion:
  - Show progress with a count (for example "share bases 1,200 / 2,250") and an ETA on the Screener and Markets pages, and reword the banner while a build is running.
  - Keep the last built universe in the cache across restarts, so screens and breadth work at once while the rebuild runs. Most rounds start right after a restart.

### 5. Argus can't tell me a holding's 10-Q is overdue or that its CEO changed (NVDA, day 13 after its report)
- kind: feature (evidence for B-121)
- severity: medium
- evidence:
  - From EDGAR submissions (checked outside Argus), NVDA has filed 8-K 11-11 (item 5.02), 8-K 11-17 (2.02, results), 8-K 11-22 (5.02) and a Form 4, but no 10-Q for the quarter ended 10-25, and no NT 10-Q.
  - In Argus, `/api/financials/NVDA` still stops at 2026-07-26. Neither the brief nor the stock page mentions a filing, an officer-change 8-K or a due date.
  - The CEO change appears only as news headlines.
- suggestion: as in B-121, add a filing line for each holding: "10-Q due ~12-04, not filed", plus 8-K item codes (5.02 means an officer change), shown in the brief.

### 6. After-hours line on Sunday night shows Friday's post-market move with no date
- kind: ux (evidence for B-108)
- severity: low
- evidence:
  - The dashboard at desktop and at 390 px, at 02:15 UTC Monday (Sunday 9:15 pm ET), shows "After hours +$17.00 (+0.19%)" under the total value.
  - The last session was the 11-27 half day (close 1:00 pm ET), so these prints are about two days old.
  - Last round showed the same after Thanksgiving (r026 #6).
- suggestion: label the line with its session date ("After hours Fri 11-27"), or hide it once a weekend or holiday has passed.

### 7. A half-day trade is stamped 21:00 UTC (4 pm ET), after the 1 pm early close
- kind: bug
- severity: low
- evidence:
  - `sim.py status` `trades_this_session[0].ts` is `2026-11-27T21:00:00+00:00`.
  - `argus market-status` gives `last_close` 2026-11-27T18:00:00+00:00 for the half day.
  - Prices aren't affected (the fill is the session mid), but the trade sits after a close that never happened at that time.
- suggestion: stamp sim fills at the session's actual close, from the market calendar (18:00 UTC on half days). Or, if Argus records trades with a session date, use that instead of a fixed 21:00.
