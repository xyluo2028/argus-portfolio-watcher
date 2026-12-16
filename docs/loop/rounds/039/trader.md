# Round 039: trader (trading day, session 2026-12-15)

## Account

`python scripts/sim.py status` after the round (no trades this session, `trades_this_session: []`):

| | |
|---|---|
| Account value | **$9,217.76**, −7.82% since 2026-11-13 |
| SPY over the same period (sim rule: 11-13 mid 754.00 → 12-15 close 688.57) | −8.68%, so the account is **~0.86 pp ahead** (0.51 pp last round) |
| Cash | $2,719.80 (29.5%), plus $8.05 dividends accrued |
| Realized P&L | −$518.19 |
| Positions (% of account, unrealized) | SPY 23.9% (−6.64%), META 11.2% (+3.68%), LNG 10.7% (−1.63%), TMUS 8.9% (−8.94%), INTU 8.5% (−2.53%), NXPI 7.2% (−4.99%) |

House rules: no stock above 25%, SPY under 50%, 6 positions, long only. All fine.

## What I did

**Market.** A risk-off session. The S&P 500 fell 1.30% to 6,893: 1W −5.0%, 1M −8.8%. Argus market news carries Reuters' line: "S&P 500 posts lowest close since April". The Nasdaq 100 fell 0.86% and the Russell 2000 1.34%. VIX rose to 25.4.
- Breadth, once the screener finished building: 96 stocks up, 404 down. 31% of the 500 largest are above their 50-day and 46% above their 200-day. There were 2 new 52-week highs and 24 new lows.
- Only 2 of 11 sector SPDRs are above their 50-day (XLC, XLRE). Energy is the weakest: XLE −2.3% on the day and −12.3% over 1M, with oil at a four-month low.
- Fear & greed: 13, extreme fear, with all 7 parts (6.0 while partial).
- PPI 12-15 was mixed. Core m/m came in at 0.4% against a 0.2% consensus, but the y/y readings were below consensus.
- Coming up: retail sales and industrial production on 12-16, housing starts and claims on 12-17, the SPY ex-dividend (estimated) on 12-18 and the META payment on 12-22. No holding reports earnings in the next 30 days.

**Holdings.** Every position closed near its session low, so every fill today would have been above the close.

| Symbol | Close (Day) | 50-day / 200-day | Exit | Verdict |
|---|---|---|---|---|
| SPY | 688.57 (−1.27%) | 745.7 / 735.4 | – | Already trimmed to ~24% on 12-14 (note 44). Re-add only on a close above the 200-day. |
| META | 657.72 (−0.22%) | 651.4 / 627.5 | 560 | Held up best: 1M +2.5%. Thesis intact. |
| LNG | 304.16 (−3.13%) | 300.0 / 270.4 | 261 | Oil is at a four-month low, but the US–India deal (a $500B energy purchase commitment) and S&P 500 inclusion support it. Still above both averages. Hold (note 52). |
| TMUS | 155.86 (−1.16%) | 161.6 / 181.3 | 150 | 3.9% above its exit. Estimates rising, thesis intact, no add. |
| INTU | 273.00 (−1.11%) | 311.2 / 337.4 | 262 | 1M −20%. News: the Mailchimp sale for $3.68B (it paid $12B). Next-year EPS is 25.90, still above my floor of 25, and P/E TTM is 15.6 (0th percentile of its 5-year band). Thesis weakened but not broken. Hold (note 51). |
| NXPI | 241.66 (+0.46%) | 249.5 / 250.2 | 232 | The only gainer. No specific news. Hold. |

**Ideas.** I ran a screen: cap ≥ $20B, P/E TTM 6–18, operating margin TTM ≥ 20%, FCF yield ≥ 5%, quarterly revenue growth ≥ 5%. It returned 11 matches.
- Three of the matches I already hold or held: TMUS, INTU and ADBE.
- The rest were EOG, THC, CRM, CQP, TPR, STZ, ROP and TEL. All of them fell with the market.
- Watchlist candidates:
  - PEP: estimate cuts continue, with 19 downward revisions in 30 days for this year.
  - PAYX: reports 12-17.
  - UTHR: −3.5%.
- Nothing has turned yet.

**Decision: no trades.** My plan is rules-based: re-add the SPY core on a close above its 200-day, and exit each stock at a close below its exit level. Neither has triggered. At extreme fear the odds favour bouncing over the next months, but I'm not buying a falling tape before it turns. The 29.5% cash is what put me 0.86 pp ahead of SPY.

Alert housekeeping:
- **Turned off** alert 13 (SPY ≤ 700). It was already acted on and fires every session.
- **Replaced** two fixed levels that drift with the averages:
  - Alert 15 (SPY ≥ 735) became **alert 19**, SPY `close_above_sma 200`.
  - Alert 18 (XLV ≥ 181) became **alert 20**, XLV `close_above_sma 50`.
- **Notes:** 50 (SPY, round decision), 51 (INTU) and 52 (LNG).

## Last round's changes

- **B-170 (SMA close alerts): works, and it helped.**
  - `argus --as bot0 alert add SPY close_above_sma 200` replied: "SPY closed 688.57 on 2026-12-15, below its 200-day average 735.40", with `since: 2026-12-04`.
  - I checked the averages against my own math on `/api/history/SPY?period=2y`: the mean of the last 200 closes is 735.405. XLV's 50-day came out at 180.8354, which matches too.
  - These two alerts replaced fixed levels that I had been re-typing as the averages drifted.
  - One gap: that "now" state only appears in the create reply. It's missing from the alert list and the Alerts page (finding 2).
- **B-245 (market news): partly.** The card and the brief work: 10 items, no errors, 20 ms. Relevance is the problem (finding 1).
- **B-248 (ex-dividend Day %):** not testable. No holding went ex-dividend this session; SPY's estimated ex-date is 12-18.
- **PPI 12-15 in the brief's released list: works.** All 6 rows have actuals, plus a surprise label where there's a consensus. They are still unit-less twin rows, though: two rows each named "Core PPI" and "PPI", with no m/m or y/y (B-091).
- **Theses due after new notes: works.** New notes 50, 51 and 52 replaced 44, 48 and 27 in the brief's `theses_due`.
- **Checked, not a bug:** INTU's fiscal Q4 2026 revenue (4,354M, derived as FY 21,448M minus the 9-month total) equals its fiscal Q1 2027 revenue (4,354M). It looked like a duplicated row, but SEC companyfacts in `data/cache/sec` hold both values: the 10-K FY total of 21,448M and the 10-Q Q1 figure of 4,354M. It's a coincidence.

## Findings

### 1. Market news is half off-topic, and the brief's top 5 has one market item
- kind: ux
- severity: medium
- evidence:
  - `GET /api/market-news` returned 10 items. Only 4 bear on markets: "S&P 500 posts lowest close since April", "Oil prices fall to four-month low", "How falling oil prices can take pressure off the Fed", and UnitedHealth's 2027 outlook.
  - The other 6 don't: G20 rifts, the Starbucks CEO, "What the Uncle Nearest case teaches founders", the Iraq militia crackdown, a Seoul driverless taxi, and Pakistan militants.
  - The brief's `market_news` (top 5) holds only one market item.
  - The session's actual driver, "Dow Dives 786 Points as American Express, Visa Slide: Stock Market Today" (21:13 UTC), reached Argus only as a META per-symbol headline in `/api/research/META`, not as market news.
- suggestion:
  - Keep market items only: a keyword or source-section filter (markets, stocks, Fed, rates, oil, earnings), or Finnhub's category tags.
  - Also feed in per-symbol headlines that are clearly market wraps ("Stock Market Today", "Dow", "S&P 500").

### 2. Alerts don't show where the price stands now (the distance to my exits)
- kind: feature
- severity: medium
- evidence:
  - The create reply for SMA alerts has a `now` block (close, SMA, side, since).
  - `GET /api/alerts` and the Alerts page show only the rule and its note.
  - To see how close my exits are, I had to compute each one by hand from `/api/history`: TMUS is 3.9% above its 150 exit, NXPI 4.2% above 232, INTU 4.2% above 262 and LNG 16.5% above 261.
- decision it changes: which positions to watch or pre-plan a sale for at the next session.
- suggestion:
  - Return `now` for every alert in the list: last close, the level (threshold or SMA), distance in % and since when it's been on this side.
  - On the Alerts page, show "TMUS 155.86 · 3.9% above" and sort active alerts by proximity.

### 3. A turned-off alert stays in "Alerts this session" and the brief with its stale instruction
- kind: ux
- severity: low
- evidence:
  - I turned off alert 13 (`argus alert off 13`, `active: false`).
  - The Dashboard's "Alerts this session", the Alerts page's "Fired since the last session" and the brief's `alerts_fired` still show "SPY: price 688.57 ≤ 700.00 · … → trim back to ~24%". Nothing marks it as off or already acted on.
- suggestion:
  - Add `active` to `alerts_fired` and grey out (or label "off") alerts that have since been turned off.
  - Optionally, drop them from the brief.

### 4. Alerts page: long notes cut off; 9 inactive rules interleaved with 11 active
- kind: ux
- severity: low
- evidence:
  - On `/alerts` (1400 px), alert 19's note ends in "Replaces fixed-level alert 1" at the card edge, with no wrap or tooltip (similar to B-228 on the stock page).
  - "Rules · 20" mixes 9 greyed-out off rules (ADBE, NVDA ×3, SPY ×4, XLV ×2) in among the active ones.
  - The header says alerts "fire at most once per trading session", but SMA alerts fire once per crossing.
- suggestion:
  - Wrap notes.
  - List active rules first, with a "Show 9 off" toggle.
  - Say "SMA alerts fire once per crossing" in the header or on those rows.

### 5. Markets page: the news card pushes the regime cards down; on a phone the gauges take ~1,200 px
- kind: ux
- severity: low
- evidence:
  - At 1400 px, the new 10-row Market news card sits between the gauges and Fear & greed, Breadth and Sectors. That puts the regime cards I read first below the fold (`/markets`, full page 4,404 px).
  - At 390 px, the 9 gauge cards stack one per row (S&P, NDX, RUT, VIX, 10y, USD/JPY, WTI, gold, BTC) before anything else.
- suggestion:
  - Move Market news below Sectors, or show it collapsed (top 3 headlines).
  - On a phone, use a compact two-column gauge grid or a single list row per gauge.

### 6. Screener and breadth cold build after the restart took ~11.5 minutes (evidence for B-212 and B-036)
- kind: perf
- severity: medium (known)
- evidence:
  - The server started at 02:11:50 UTC. `/api/screener` showed `progress: "share bases"` until 02:22:54, then `built: true` at 02:23:39 (`fundamentals_at` 02:23:30).
  - Meanwhile fear & greed read 6.0 (partial, 5 of 7). Once breadth arrived it read 13 (7 of 7). It's the same session, but the headline number doubled.
- suggestion: as in B-212, persist `data/cache` (screener universe) across sessions.

### 7. Revision counts still contradict themselves (evidence for B-112)
- kind: bug
- severity: low (known)
- evidence from `/api/research`:
  - PAYX `0q`: `downLast7Days` 18 > `downLast30days` 16.
  - PEP `+1q`: `upLast7days` 1 > `upLast30days` 0.
  - UTHR `0q`: `upLast7days` 1 = `upLast30days` 1, while `downLast7Days` 2 > `downLast30days` 1.
- suggestion: as in B-112, show only internally consistent windows, or flag them.

### 8. Dashboard excess return +0.03% while the account is ~0.86 pp ahead (evidence for B-168)
- kind: bug
- severity: medium (known)
- evidence:
  - Dashboard "Performance vs SPY": bot0-sim −8.48%, SPY −8.52%, excess +0.03%.
  - `sim.py status`: −7.82%, against SPY −8.68% on the sim rule (11-13 mid 754.00 → 688.57).
  - Holding 29.5% in cash is the whole difference, and Argus doesn't see it.
- suggestion: the cash line, as in B-168.
