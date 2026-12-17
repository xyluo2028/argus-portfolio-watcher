# Round 040: trader (trading day, session 2026-12-16)

## Account

`python scripts/sim.py status` after the round (no trades, `trades_this_session: []`):

| | |
|---|---|
| Account value | **$9,275.52**, −7.24% since 2026-11-13 (+$57.76 on the session) |
| SPY over the same period (sim rule: 11-13 mid 754.00 → 12-16 close 696.15) | −7.67%, so the account is **~0.43 pp ahead** (0.86 pp last round: cash lagged on an up day) |
| Cash | $2,719.80 (29.3%), plus $8.05 dividends accrued |
| Realized P&L | −$518.19 |
| Positions (% of account, unrealized) | SPY 24.0% (−5.62%), META 11.5% (+6.87%), LNG 10.5% (−2.66%), TMUS 8.7% (−9.99%), INTU 8.3% (−3.64%), NXPI 7.5% (−0.67%) |

House rules: no stock above 25%, SPY under 50%, 6 positions, long only. All fine.

## What I did

**Market.** A relief day led by tech after the lowest close since April.
- Argus's own bars: S&P 500 6,893.46 → 6,974.08 (**+1.17%**), Nasdaq 100 +2.04%, Russell 2000 +0.82%, VIX 25.40 → 23.77. The Markets page shows the S&P at −0.15%, the Russell at −0.53% and the VIX at −3.41%. All three are wrong (finding 1).
- Sectors: XLK +2.99% led. 2 of 11 sector SPDRs are above their 50-day, 3 above their 200-day.
- Fear & greed: 10.7 (partial, 5 of 7 while the screener was building).
- Oil +3% (WTI $79.2) on drone attacks on tankers near Basra and Iran saying tankers were on fire in Hormuz (Argus market news, Reuters).
- Macro on 12-16: retail sales 0.0% vs 0.0%; the core reading was 0.0% vs −0.1%. Industrial production came in at −0.1% vs +0.1%.
- Coming up:
  - Housing starts and claims on 12-17, and Michigan sentiment on 12-18.
  - The SPY ex-dividend (estimated) on 12-18, and the META payment on 12-22.
  - PAYX (watchlist) reports on 12-17.
  - No holding reports in the next 7 days.

**Holdings.**

| Symbol | Close (Day) | Exit / trigger (distance, from the Alerts page) | Verdict |
|---|---|---|---|
| SPY | 696.15 (+1.10%) | Re-add on a close above the 200-day 735.48 (5.3% below) | Not met. One up day in a downtrend isn't a turn. |
| META | 677.91 (+3.07%) | 560 (21.1% above) | Strongest holding. News: Louisiana data center approval; capex is the risk. Intact. |
| NXPI | 252.66 (+4.55%) | 232 (8.9% above); add at 270 | Chip rebound. Intact. |
| LNG | 300.97 (−1.05%) | 261 (15.3% above) | Fell on a day oil rose 3% on Gulf tanker attacks. A Seeking Alpha downgrade ("fully valued without 2027 growth"). Still at its 50-day (~300). Watch for a close below it. |
| TMUS | 154.07 (−1.15%) | 150 (2.7% above) | JPM keeps Overweight with a PT cut to 225. Musk's "Starlink as a major mobile provider" is a competitive headline. Closest to its exit; holds. |
| INTU | 269.89 (−1.14%) | 262 (3.0% above) | News: "SaaS apocalypse" selling, Chime CFO hire. Thesis weakened but not broken (note 51). |

**Ideas.** I re-ran the same screen once the screener had built: cap ≥ $20B, P/E TTM 6–18, operating margin TTM ≥ 20%, FCF yield ≥ 5%, quarterly revenue growth ≥ 5%. It returned the same 11 names as last round (EOG, ADBE, CRM, THC, TMUS, CQP, INTU, TPR, STZ, ROP, TEL). Nothing new to act on.
- **PEP:** 136.10, 0.8% above alert 11. Next quarter still had 10 down revisions in 7 days, and FY+1 slipped from 8.622 to 8.586 over 30 days. My condition is that the cuts stop, and they haven't. Stay out (note 54).
- **NVDA:** 123.28. Argus news now carries an "Nvidia scandal" story, with Lutnick testimony due. The overhang is growing. Stay out (note 55).
- **PAYX:** reports 12-17. I won't buy ahead of the print.

**Decision: no trades.** My rules haven't triggered: no exit was hit, and SPY is still 5.3% below its 200-day. A +1.2% bounce at extreme fear isn't enough to commit the 29% cash. Note 53 records the decision. Alerts are unchanged; the existing ones cover every exit and trigger.

## Last round's changes

- **B-250 (alerts show where the last close stands): works, and it helped.**
  - `GET /api/alerts` gives every active rule a `now` block. I checked two by hand: TMUS 154.07 / 150 − 1 = 2.71%, and INTU 269.89 / 262 − 1 = 3.01%. Both match.
  - The Alerts page shows "Last close 154.07 · 2.7% above" and sorts nearest-first. This replaced the hand calculation from `/api/history` I did last round. The holdings table above comes straight from it.
  - Phone width cuts these lines off (finding 4).
- **B-249 (market news on topic): partly.**
  - Better than last round: the evening futures wrap and the oil and tanker items are there.
  - Off-topic items still come through, and the brief's top 5 misses the session's macro shock (finding 2).
- **B-112 (revision counts flagged): works.**
  - PAYX 0q and +1q, PEP +1q and 0y, and UTHR 0q and +1q all carry `revisions_consistent: false` with a clear note.
  - The consistent periods are unflagged.
- **B-248:** not testable. No holding went ex-dividend; SPY's ex-date is estimated for 12-18.
- **Theses due after new notes:** still works. Notes 53–55 replaced 50, 40 and 37 in the brief's `theses_due`.

## Findings

### 1. Markets gauges show the wrong 1D for the S&P 500, Russell 2000 and VIX (S&P −0.15% on a +1.17% day)
- kind: bug
- severity: high. It's the first number I read, and it shows a flat day on a strong rebound. This is a regression of B-066.
- evidence:
  - `/api/market-context` and the Markets page: S&P 500 6,974.08, −0.15% (change −10.5). Russell 2000 −0.53%. VIX −3.41%.
  - `argus quotes ^GSPC ^RUT ^VIX` gives `prev_close` 6984.58, 2620.58 and 24.61. Those are the **12-14** closes.
  - `/api/history/^GSPC`, `^RUT` and `^VIX` have the 12-15 bars at 6893.46, 2585.55 and 25.40. The correct 1D is **+1.17%**, **+0.82%** and **−6.42%**.
  - The gauge sparklines show the same thing: the 12-14 close appears twice ("6984.5801, 6984.58, 6974.08") and the 12-15 bar is missing.
  - ^NDX, SPY, QQQ and IWM have the right previous close: NDX +2.04% matches its bars.
  - B-066's fix anchors 1D on the quote's `prev_close`. Yahoo served a stale one for three of the indexes.
- suggestion: for indexes and ETFs, take the previous close from Argus's own last settled daily bar before the session date (as B-066's acceptance says). Or at least cross-check the quote's `prev_close` against that bar and prefer the bar when they differ. Add a test with a stale `prev_close`.

### 2. Market news: still about 3 of 10 off-topic, and the brief's top 5 misses the oil and Hormuz shock
- kind: ux
- severity: medium
- evidence:
  - `GET /api/market-news` returned 10 items. On topic: the evening futures wrap, two Cramer market pieces, two tanker-attack items, "Oil settles 3% higher…" and "Iran says oil tankers on fire in Hormuz".
  - Off topic:
    - "Use 5 phrases to respond to family 'guilt traps' during the holidays" (CNBC Make It)
    - "Dr. Oz missed ethics deadline…"
    - "Carlsberg's India unit… IPO anchor book"
    - "Jim Cramer calls Starbucks a buy" (one company)
  - The brief's `market_news` takes the 5 newest: futures, Cramer ×2, Dr. Oz and Salesforce. None of the oil or Hormuz items made it, though oil moved +3% and I hold LNG.
- suggestion:
  - Drop CNBC "make-it" and "investingclub" stock-pick URLs, or items with no market keyword in the headline.
  - Rank the brief's top 5 by relevance (macro, oil, rates or index words first, de-duplicated by topic), not by recency alone.

### 3. Dashboard excess return −0.16% while the account is ~0.43 pp ahead (evidence for B-168)
- kind: bug
- severity: medium (known)
- evidence:
  - `/api/portfolios/bot0-sim/performance`: TWR −7.67% vs SPY −7.51%, excess −0.16%.
  - `sim.py status`: −7.24%, against SPY −7.67% on the sim rule.
  - Argus's sign is the opposite of the account's, because 29% cash isn't in the calculation.
- suggestion: the cash line (B-168).

### 4. Alerts page at phone width cuts off the rule, the note and the new distance line
- kind: ux
- severity: low
- evidence:
  - `/alerts` at 390 px: "Closes above the 50-day moving average" is cut at the card edge, and so are "2.6% below its 50-day avera…" and every note ("PEP back to it…", "TMUS thesis…").
  - There is no horizontal overflow. The text is clipped.
  - On desktop, alert 19's note is still cut at "Replaces fixed-level alert 1" (B-252).
- suggestion: wrap the rule text and note under the symbol on narrow screens, and keep the "Last close · distance" line whole. This adds evidence to B-252 and B-002.

### 5. Screener and breadth cold build after the restart took ~10.7 minutes (evidence for B-212)
- kind: perf
- severity: medium (known)
- evidence:
  - `/api/screener` showed `started_at` 02:12:30 and `progress: "share bases"` until 02:22:44, then `built: true` at 02:23:14.
  - Until then, `market-context` had a `breadth` error and fear & greed read 10.7 with 5 of 7 parts.
- suggestion: persist the screener universe across sessions (B-212).

### 6. On the Markets page, the news card still sits between the gauges and Fear & greed, Breadth and Sectors (B-253, still open)
- kind: ux
- severity: low (known)
- evidence: `/markets` at 1400 px: under the 9 gauges, the 10-row news card fills the rest of the first screen.
- suggestion: as in B-253.
