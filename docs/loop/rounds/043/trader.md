# Round 043: trader (trading day, session 2026-12-21)

## Account
From `python scripts/sim.py status` at the end of the round, valued at the 12-21 close:

| | |
|---|---|
| Account value | **$9,661.82**, −3.38% since the start (2026-11-13). That is +$68.66 on the session. |
| SPY over the same sessions | About −3.04% (r042's −3.58% compounded with SPY's +0.56% on 12-21), so the account is **about 0.34 pp behind**. It was 0.49 pp behind last round. The lead's `sim.py report` gives the official figure. |
| Cash | $2,719.80 (28.1%), plus $15.53 dividends accrued |
| Realized P&L | −$518.19 |
| Trades | 22 in total, none this session |

Positions:

| Symbol | Qty | Close | Value | Weight | Unrealized |
|---|---|---|---|---|---|
| SPY | 3.2025 | 731.48 | $2,342.56 | 24.2% | −0.83% |
| META | 1.5764 | 722.49 | $1,138.93 | 11.8% | +13.89% |
| LNG | 3.234 | 315.28 | $1,019.62 | 10.6% | +1.96% |
| TMUS | 5.2579 | 168.55 | $886.22 | 9.2% | −1.53% |
| INTU | 2.8563 | 276.47 | $789.68 | 8.2% | −1.29% |
| NXPI | 2.7519 | 272.35 | $749.48 | 7.8% | +7.07% |

## What I did
**Market.** It was the fourth straight up day.
- Indexes: S&P 500 +0.66% to 7349.16, Nasdaq 100 +0.26%, Russell 2000 +0.32%. VIX 17.00 (−2.2%).
- Fear & greed: 63.6 on 5 of 7 parts while the screener built. Once breadth loaded it was **59.8 on 7 of 7**.
- Breadth (top 500): 47.8% above their 50-day and 54.6% above their 200-day; 310 advancers vs 189 decliners; 5 new highs and 2 new lows.
- Sector SPDRs: 4 of 11 above their 50-day (XLC, XLY, XLI, XLRE).
- Oil settled +1.25% (80.66 → 81.67) and gold −1.14%. The 10-year is at 5.01%.
- Market news had the session's wraps: "Stocks close higher to start the holiday week", "Wall Street and oil gain as investors eye AI, inflation risks".
- Calendar: CB confidence 12-22; GDP, core PCE, durable goods and jobless claims 12-23.

**Triggers** (alert `now` blocks, checked against my own SMA from `/api/history`):
- SPY 731.48 is still **0.64% below its 200-day (736.18)** and below its 50-day (741.06), so the re-add rule (alert 19) is not met.
- XLK 168.59 is **1.26% below its 50-day (170.74)**, so the NXPI add stays off. NXPI's alert 17 (≥ 270) fired again at 272.35.

**Holdings.** All six are far from their exits (the alert distances: INTU 5.5% above 262, TMUS 12.4%, NXPI 17.4%, LNG 20.8%, META 29.0%).
- **LNG** +2.8%, with oil up and Cheniere ringing the NYSE bell.
- **TMUS** +2.2%. AT&T, Verizon and T-Mobile picked AST SpaceMobile as the partner for their satellite joint venture. That answers the Starlink-competition worry rather than adding to it.
- **META** +1.4%. Its 12-22 dividend payment is listed under Coming up.
- **INTU** −0.5%. The FY+1 estimate is 25.90, unchanged and above my 25 floor.
- **NXPI** −0.5%.

The 12-21 reviews (notes 46, 47, 49 and 51) all end in a hold; I moved them to 12-28.

**Ideas.** The screener finished building at 02:24 UTC, about 12.6 minutes after it started. My screen was: market cap ≥ $10B, quarterly revenue growth ≥ 8%, TTM operating margin ≥ 15%, P/E TTM 5–22, FCF yield ≥ 3%. It returned 37 names.
- **CRM** looks cheap (forward P/E 9.7, FCF margin 32%) but trades at 155.35, 25% below its 50-day (206.26). It has a fresh KeyBanc "AI concerns" downgrade. I pass.
- **FICO** has its FY+1 estimate cut from 64.2 to 50.9 in 90 days and sits 12% below its 50-day. I pass.
- The utilities that ranked high on FCF yield (PNW 15.1%, WEC 8.9%) turned out to be a screener bug (finding 1).
- **PAYX** reports 12-22 according to Argus's own news. I'm waiting for the print.

**Decision: no trades.** Neither of my stated triggers is met: a SPY close above its 200-day, or an XLK close above its 50-day. No exit is close, and the screener's cheap names are falling knives. Core PCE and GDP are due 12-23. Being 0.6% under the 200-day after a four-day rally is close, but this is exactly the case the rule exists for. Cash stays at 28%.

I wrote note 58 (SPY, review 12-23) and archived note 57.

## Last round's changes
- **B-257 (SEC 429s and the screener build): works.**
  - The build started 02:12:16 UTC and was `built: true` at 02:24:54, with 5,319 companies and `skipped_frames: []`.
  - There were no 429 or "retrying" lines in `data/server.log`.
  - While it ran, the banner said "building (share bases), started N min ago. A first build takes 10–15 minutes", which is clear.
  - Breadth and the full 7/7 fear & greed came back once it finished.
- **B-258 (batch fundamentals fallbacks): works.** META, INTU, NVDA, LNG, NXPI and TMUS have identical `pe_forward`, `eps_forward`, `sma50` and `sma200` in `/api/fundamentals/<sym>`, `/api/portfolios/bot0-sim/fundamentals`, `/api/watchlists/candidates/fundamentals` and `/api/compare`.
  - SPY and XLV carry `errors: {"estimates": "Yahoo returned no next-year EPS estimate"}`, as intended.
  - Two problems came up in the same fields: the SMAs are a session stale (finding 2), and forward EPS changed source and value (finding 3).
- **B-016 (oil and gold settle-to-settle): works.**
  - On Monday evening, WTI 1D was +1.25% (80.66 → 81.67), labelled "Settle Mon 2:30 PM ET", with "Overnight $81.41 −0.32% · Mon 9:09 PM ET" shown separately. That matches Argus's own news, "Oil settles higher as Middle East attacks outweigh…".
  - Gold was −1.14%, with "Settle 1:30 PM" and the overnight move shown apart. Every gauge has `as_of_time`.
- **B-249 (market news): works on a weekday.** All 10 `/api/market-news` items are about markets and from the 12-21 session, including three "Stock Market Today" wraps and the Reuters oil/Wall Street wrap.
  - The brief's top 5 has two wraps, the oil settle, and the AI-rally item. The fifth is a prediction-market bill, picked over "Stocks close higher to start the holiday week". That is minor.
- **B-259 (PAYX's stale awaiting date): still open, and worse** (finding 4).
- **B-260 (SPY quote `as_of`):** not reproduced. Today SPY's `as_of` is 2026-12-21T21:00:00Z, but this isn't an ex-dividend day, which is when it went wrong.

## Findings

### 1. Screener FCF is operating cash flow when capex isn't read: utilities show 9–15% FCF yields while SEC says FCF is negative (PNW, WEC, NEE)
- kind: bug
- severity: high (a wrong number that ranks names at the top of an FCF-yield screen)
- evidence:
  - `POST /api/screener {"symbols":["PNW","WEC","NEE","DUK"]}` returns these rows:
    - PNW: `fcf` 1,805,095,000, `fcf_yield_pct` 15.07, `fcf_margin_pct` 33.8
    - WEC: `fcf` 3,379,400,000, yield 8.94
    - NEE: `fcf` 12,485,000,000, yield 7.24
  - PNW's 1,805,095,000 is exactly its FY2025 operating cash flow. `/api/financials/PNW?period=annual` gives OCF 1,805,095,000, capex 2,624,618,000 and `free_cash_flow` **−819,523,000**.
  - `/api/fundamentals/PNW` gives `fcf_ttm` −931.9M (sec), and `/api/fundamentals/WEC` gives `fcf_ttm` −1.97B (yahoo).
  - DUK is right (−1.69B), so the problem depends on which capex tag the company uses. Related: B-069 (capex not read for NEE on statements) and B-177.
- suggestion: In the screener build, set `fcf` to null when capex is missing instead of using OCF. Read the capex tags the statements path already uses (PNW's statements find it). Add a test with PNW.

### 2. Fundamentals' 50- and 200-day averages are one session stale and disagree with the alerts on the same symbol
- kind: bug
- severity: medium (my two trading triggers are SMA crossings; the fundamentals view and the alerts give different answers)
- evidence:
  - After the 12-21 close, `/api/fundamentals/SPY` gives `sma50` 741.9984 and `sma200` 735.8845 (source `yahoo`).
  - Those are exactly the SMAs computed from `/api/history/SPY` **through 12-18** (741.998 / 735.885). Through 12-21 they are 741.057 / 736.18.
  - `GET /api/alerts` for alert 19 says `level` 736.18, the correct value.
  - The same pattern holds for:
    - XLK: fundamentals 171.3466 vs 170.74 (alert 21 says 170.7428)
    - NVDA: sma50 174.14 vs 172.38
    - LNG: sma50 301.72 vs 302.46
    - META: sma200 628.06 vs 628.45
  - The portfolio, watchlist and Compare views carry the same stale values, since they share the field after B-258.
- suggestion: Compute `sma50`/`sma200` from Argus's own daily history whenever its last bar is newer than the provider's figure, or always. B-255's history fallback already exists. Name the "as of" session in `sources`.

### 3. Forward EPS changed source and value between rounds and no longer matches Research's +1y estimate (META 35.56 vs 33.71, LNG 23.01 vs 24.95)
- kind: bug
- severity: medium (forward P/E is one of my valuation checks; META's moved from 21.1 to 20.3 with no change in estimates)
- evidence:
  - Last round `/api/fundamentals/META` gave `eps_forward` 33.71 (source `estimates`, pe_fwd 21.14). Today it gives 35.558 (source `yahoo`, `pe_forward` 20.32).
  - `/api/research/META` `estimates.trend["+1y"].current` is 33.709 (33.73 seven days ago).
  - Other holdings, fundamentals `eps_forward` vs Research +1y:
    - LNG 23.006 vs 24.951, so forward P/E 13.70 vs 12.64 on the +1y estimate
    - TMUS 14.373 vs 13.984
    - NXPI 18.348 vs 18.332
    - INTU and NVDA match
  - Yahoo's `forwardEps` appears to be a different horizon (next 12 months or a different basis), and the B-258 Yahoo-session fix made it win over the estimate trend. Related: B-120 (forward P/E unlabelled).
- suggestion: Use one definition: the +1y consensus from the estimate trend, so it equals Research → Estimates. Or label the field ("NTM, Yahoo") and show both, and don't switch silently when a session succeeds.

### 4. PAYX reports 12-22 per Argus's own news, but Argus still shows the 12-17 "awaiting" date and nothing for tomorrow (B-259)
- kind: ux
- severity: medium (raised from low: the real report is the next session, and neither the brief nor the watchlist calendar shows it)
- evidence:
  - `/api/earnings/PAYX` `next` = `{"date": "2026-12-17", "status": "awaiting"}` on the evening of 12-21.
  - `/api/watchlists/candidates/earnings` lists PAYX 2026-12-17 awaiting.
  - The brief's `watchlist_earnings` is `{"upcoming": [], "recent": []}`.
  - `/api/research/PAYX` news, 12-21 21:20 UTC: "Weekly earnings preview: Paychex guidance in focus ahead of Dec 22 report".
- suggestion: As in B-259: while a symbol is awaiting, refetch from a second calendar (Nasdaq or Yahoo). Until a date is confirmed, show "date unknown, expected this week" in the brief's upcoming list rather than dropping it.

### 5. An alert whose stated condition isn't met fires every session (NXPI 17, third session running) (B-256)
- kind: ux
- severity: low
- evidence:
  - The Dashboard's "Alerts this session" and the brief's `alerts_fired` show "NXPI: price 272.35 ≥ 270.00 · NXPI add to ~10% if XLK back above 50d" again.
  - Alert 21 (XLK above its 50-day) says `distance_pct` −1.26 / `side: below` on the Alerts page, but not next to the fired event.
- suggestion: As B-256 says: show the linked condition's `now` line beside the fired alert, or let an alert require another alert's state.

### 6. The Dashboard and brief "vs SPY" still compare invested money only (B-168)
- kind: bug
- severity: medium (existing item; new numbers)
- evidence:
  - Dashboard "Performance vs SPY": return −2.22%, SPY −2.81%, **excess +0.60%**.
  - The whole account (with 28% cash) is −3.38%, against SPY's ≈ −3.04% over the same span, so it is about 0.3 pp behind, not ahead.
  - The brief's `weight_pct` gives SPY 33.8%. That is SPY's weight in the invested money; it is 24.2% of the account.
- suggestion: As B-168: an account cash balance, or at least a "cash" line, so that weights and excess return are on the whole account.

### 7. The first brief call after the restart took 8.3 s (cached: 0.7 s)
- kind: perf
- severity: low (related to B-026)
- evidence: `time curl /api/brief/bot0-sim` at 02:13 UTC took 8.289 s, and 0.705 s once cached.
- suggestion: Warm the brief's inputs (news, events) in the background after startup, as the quotes are.
