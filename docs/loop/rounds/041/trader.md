# Round 041: trader (trading day, session 2026-12-17)

## Account

`python scripts/sim.py status` after the round (no trades, `trades_this_session: []`, 22 transactions in total):

| | |
|---|---|
| Account value | **$9,484.94**, −5.15% since 2026-11-13 (+$209.42 on the session) |
| SPY over the same period (sim rule: 11-13 mid 754.00 → 12-17 close 719.14) | −4.62%, so the account is **~0.53 pp behind**. It was ~0.43 pp ahead last round: 29% cash lagged a +3.3% SPY day. |
| Cash | $2,719.80 (28.7%), plus $8.05 dividends accrued |
| Realized P&L | −$518.19 |
| Positions (% of account, unrealized) | SPY 24.3% (−2.50%), META 11.7% (+10.95%), LNG 10.4% (−1.14%), TMUS 8.7% (−8.58%), INTU 8.3% (−2.16%), NXPI 7.9% (+7.23%) |

House rules: no stock above 25%, SPY under 50%, 6 positions, long only. All fine.

## What I did

**Market.** A broad relief rally.
- From Argus's own bars:
  - S&P 500 6,974.08 → 7,196.60 (**+3.19%**)
  - Nasdaq 100 +4.39%
  - Russell 2000 +2.34%
  - VIX 23.77 → 20.38 (−14.3%)
  - 10-year yield 4.97% (+8 bp)
- Breadth:
  - All 11 sector SPDRs rose, led by XLK (+5.71%).
  - Still only 2 of 11 are above their 50-day, and 3 above their 200-day.
  - S&P 500 stocks: 420 rose and 79 fell. 38.6% are above their 50-day and 51.0% above their 200-day.
- Fear & greed: 30.7, with all 7 parts once the screener had built (25.5 with 5 of 7 before).
- News:
  - Oil settled +4% as Iran hit at least eight tankers (Reuters, in Argus market news).
  - Micron beat after the close, but MU traded −6.6% after hours. Its post-market quote was 803.00 against a close of 859.81.
  - Nasdaq futures eased after hours (NVDA research headlines).
- Macro on 12-17:
  - Housing starts 1.191M vs 1.260M expected (below).
  - Initial claims 181K vs 195K.
- Coming up:
  - Michigan sentiment on 12-18.
  - The SPY ex-dividend (estimated, $1.889) on 12-18, and the META payment on 12-22.
  - GDP and PCE on 12-23.
  - No holding reports within 7 days.

**Holdings.** The distances come from `GET /api/alerts`; I checked two by hand.

| Symbol | Close (Day) | Exit / trigger (distance) | Verdict |
|---|---|---|---|
| SPY | 719.14 (+3.30%) | Re-add on a close above the 200-day 735.65 (2.2% below) | Not met. A +3% day after extreme fear, with 61% of stocks below their 50-day, looks like a bear-market rally until it proves otherwise. |
| META | 703.80 (+3.82%) | 560 (25.7% above) | Intact. Goldman says capex ROI is the 2027 test, and Microsoft is better placed than META to pass it. That is a risk to watch, not a break. |
| NXPI | 272.76 (+7.96%) | 232 (17.6% above). Add alert 17 at 270 **fired**. | Roth initiated at Buy with a $300 PT. My add condition is "XLK back above its 50-day", and XLK 165.48 is still below 171.94, so **no add**. I set a new alert for it (below). |
| LNG | 305.67 (+1.56%) | 261 (17.1% above) | Back above its 50-day (301.1) as oil rose 4%. Intact. |
| TMUS | 156.48 (+1.56%) | 150 (4.3% above) | Further from its exit. Holds. |
| INTU | 274.02 (+1.53%) | 262 (4.6% above) | Lagged the tech rally (XLK +5.7%). Holds under note 51's rule. |

**Ideas.** The screener cold build took ~11 minutes (02:12 → 02:23 UTC; B-212). Then I ran the same screen: cap ≥ $20B, P/E TTM 6–18, operating margin TTM ≥ 20%, FCF yield ≥ 5%, quarterly revenue growth ≥ 5%.
- It returned 11 names: TEL dropped out and TROW came in. TROW is an asset manager whose earnings follow the market's level, so it's not a buy in this backdrop.
- NVDA rose +11.75% to 137.77 on a report that Anthropic is borrowing to buy Nvidia chips. It is still 22% under its 50-day and the "scandal" overhang (note 55) hasn't cleared, so I won't chase it. Its fundamentals are also incomplete in Argus (finding 3).
- PEP: 136.47, 1.1% above alert 11. No change.
- PAYX: Argus says it reported on 12-17, but it has no result for that date (finding 2). No action.

**Decision: no trades.** No exit was hit. Neither of my two "add" conditions is met: SPY isn't above its 200-day, and XLK isn't above its 50-day. I don't chase a one-day rally with the 29% cash.
- Note 56 (SPY) records the decision.
- New alert 21: XLK closes above its 50-day. It is the NXPI add condition and my risk-on signal.
- The other alerts are unchanged.

## Last round's changes

- **B-066 (index 1D from Argus's own bars): works.** I matched each gauge to `/api/history` daily closes:
  - S&P 500: 6974.08 → 7196.60 = +3.19%. The gauge shows +3.19%.
  - Russell 2000: 2606.77 → 2667.86 = +2.34%. The gauge shows +2.34%.
  - VIX: 23.77 → 20.38 = −14.26%. The gauge shows −14.26%.
  - Nasdaq 100: 26252.68 → 27406.29 = +4.39%. The gauge shows +4.39%.
  - The sparklines end with the 12-15, 12-16 and 12-17 closes, with no repeats and no gaps. It helped: the first number I read was right.
- **B-249 (brief market news ranked by relevance): partly.**
  - `/api/market-news` is now all on topic.
  - The brief's top 5 is four versions of one oil/tanker story plus a stale futures item from the night before. It misses the session's main event, a +3.2% equity rally (finding 1).
- **B-252 (Alerts page grouping and wrapping): works.**
  - At 1400 px and at 390 px, active rules come first, sorted nearest first.
  - "Turned off · 10" is collapsed at the bottom.
  - Rule text, notes and the "Last close · distance" line all wrap. Alert 19's long note is now whole.
  - The NXPI stock page's Alerts card wraps at 390 px too. No overflow and no page errors.
  - It helped: I read my exits off the phone layout without anything cut off.
- **B-248:** not testable. No holding went ex-dividend on 12-17. SPY's estimated ex-date is 12-18, so it can be re-checked next round.

## Findings

### 1. The brief's market news is four copies of the oil story and misses the session's +3.2% rally
- kind: ux
- severity: medium
- evidence:
  - `argus brief bot0-sim --json` → `market_news` (5 items):
    1. "S&P 500, Nasdaq Futures Gain Amid Uptick In Chipmaker Stocks". Timestamped 12-17 00:34 UTC, which is the previous evening's futures wrap. It isn't even in `/api/market-news`'s current 10.
    2. "Oil prices settle up 4%…" (Reuters)
    3. "Iran hits at least eight oil tankers…"
    4. "Iran says two tankers hit mines…"
    5. "Oil prices surge 3% as Iran escalates…" (CNBC)
  - Items 2–5 are one story.
  - `/api/market-news` does carry the day's wrap, "Jim Cramer says Wall Street's worst fears didn't materialize — and stocks soared" (23:15 UTC), and "Micron beats on earnings…". Both are absent from the brief, although S&P +3.19% / NDX +4.39% was the session's main event and Micron is a chip read-across for NXPI, which I hold.
- suggestion:
  - De-duplicate the brief's top 5 by topic, for example at most two items that share key terms (oil, tanker, Iran).
  - Give the index-move score to "stocks soared"/"rally"-style wraps.
  - Limit the brief to items since the previous session's close.

### 2. PAYX: Argus says it reported on 12-17, but there's no result, and its own news says "reports next week"
- kind: bug
- severity: medium
- evidence:
  - `GET /api/events` lists PAYX under `recent` as `earnings 2026-12-17` (finnhub, epsEstimate 1.2992), and the brief has it under `watchlist_earnings.recent`.
  - `GET /api/earnings/PAYX`:
    - The newest report is period 2026-08-31 (reported 09-23).
    - `next` is still `{"date":"2026-12-17","eps_estimate":1.2992}`, with no actual and no reaction.
    - Last year's Q2 report was 2025-12-19.
  - Argus's PAYX research news: "Paychex (PAYX) Reports Next Week: Wall Street Expects Earnings Growth" (12-15), and "Paychex (PAYX) Q2 Earnings Preview…" (12-17 13:15 UTC, after a supposed pre-market report).
  - PAYX moved +0.66% on the day, which doesn't look like a print.
  - Either the date is wrong or the result never arrived. Argus shows it as "recent" either way.
- suggestion:
  - Flag Finnhub dates as unconfirmed when no actual arrives by the next session, and keep them under "upcoming" with "date unconfirmed".
  - When `next.date` ≤ `as_of` with no actual, say "result not in yet" rather than leaving it under `next`.

### 3. NVDA fundamentals silently miss forward P/E, forward EPS, SMA50/200 and FCF, with `errors: {}`
- kind: bug
- severity: medium
- evidence: `GET /api/fundamentals/NVDA` (and `argus fundamentals NVDA --json`) returns:
  - `pe_forward: null`, `eps_forward: null`, `sma50: null`, `sma200: null`, `fcf_ttm: null`, `fcf_margin_pct: null` and `sec.fcf_ttm_quarters: null`, with `errors: {}`.
  - META, INTU, NXPI and MU have all of these.
  - Argus has the inputs:
    - `/api/research/NVDA` estimates `+1y` is 16.62, which would give a forward P/E of ~8.3.
    - `/api/history/NVDA` gives a 50-day of 175.92 and a 200-day of 199.14.
  - `market_cap` 2.959T matches the previous close (123.28), not 137.77.
- suggestion:
  - Report which source failed in `errors`, instead of leaving fields null.
  - Fill sma50/sma200 from Argus's own daily bars, and `pe_forward` from the research estimate trend, when Yahoo's summary is missing.

### 4. WTI gauge reads −0.19% on the evening of a +4% oil day
- kind: ux
- severity: low
- evidence:
  - `/api/market-context` and the Markets page show WTI crude oil $80.76, **−0.19%**, `as_of 2026-12-18`.
  - The spark shows the settles 78.34 (12-16) and 80.91 (12-17), so the 12-17 session was **+3.3%**. The news card right below says "Oil prices settle up 4%".
  - After the close, the futures, FX and crypto gauges show only the overnight move (B-066's r004 design), with no label. I read "oil flat" while I hold LNG.
- suggestion: when the gauge's `as_of` is after the equity session date, label it "overnight" and also show the last session's change (+3.3%), or show both lines.

### 5. Dashboard performance says −0.26% vs SPY while the account is ~0.53 pp behind (evidence for B-168)
- kind: bug
- severity: medium (known)
- evidence:
  - `/api/portfolios/bot0-sim/performance`: TWR −4.71% vs SPY −4.45%, excess −0.26%.
  - `sim.py status`: −5.15% vs SPY −4.62% under the sim rule.
  - The two disagree in size here; last round they also disagreed in sign. 29% cash isn't in Argus's figure.
- suggestion: the cash line (B-168).

### 6. The screener and breadth cold build after the restart took ~11 minutes again (evidence for B-212)
- kind: perf
- severity: medium (known)
- evidence:
  - `/api/screener`: `started_at` 02:12:03, `progress: "share bases"` at 02:14 and 02:19, then `built: true` with `fundamentals_at` 02:23:01.
  - Until then:
    - `market-context` had a `breadth` error.
    - Fear & greed read 25.5 with 5 of 7 parts, against 30.7 with 7 of 7 after the build.
  - The banner on the Markets page explains it clearly ("A first build takes 10–15 minutes").
- suggestion: persist the screener universe across restarts (B-212).

### 7. A price alert whose action has a condition fires with nothing to show the condition is unmet
- kind: feature
- severity: low
- evidence:
  - Alert 17 (NXPI ≥ 270, "add to ~10% if XLK back above 50d") fired. It appears in the brief's `alerts_fired` and on the Alerts page's "Fired since the last session".
  - Nothing says that XLK is still 3.8% below its 50-day, so I had to compute it from `/api/history/XLK`.
  - As a workaround I created alert 21 (XLK `close_above_sma 50`). Its reply's `now` block confirmed 171.94.
- suggestion:
  - Let an alert reference another alert as a condition ("fire only while alert 21's condition holds"), or a second symbol/SMA check.
  - Or, more simply, link alerts in the note and show the linked alert's `now` line next to the fired event.

## Recommendations (day off only)

n/a (trading day)
