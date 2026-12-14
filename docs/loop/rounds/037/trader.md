# Round 037: trader (trading day, session 2026-12-11)

## Account
From `python scripts/sim.py status` after the round:

| | |
|---|---|
| Account value | **$9,391.03**, −6.09% since 2026-11-13 (before the trade: $9,397.53, −6.02%) |
| SPY over the same sessions | about −6.50% (sim base implied by r036's −6.74% at 703.50; now 705.29). The account is about **0.41 pp ahead** of SPY. It was 0.65 pp ahead last round. |
| Argus performance card | −6.31% vs SPY −6.29% (excess −0.02%). The method differs from `sim.py` (B-168) |
| Cash | $1,059.95 (11.3%), plus $7.22 dividends accrued |
| Realized P&L | −$431.04 |
| Positions (7), share of account | SPY 29.7%, XLV 12.1%, META 11.5%, LNG 10.6%, TMUS 8.9%, INTU 8.4%, NXPI 7.4% |
| Trades | 20 in total, 1 this session (NXPI buy) |

The −$6.50 between the before and after values is the NXPI fill (mid 254.36) against its close (252.00). That's expected.

## What I did
**Market (12-11).** A quiet rebound after CPI day:
- S&P +0.28% (7066), NDX +1.28%, RUT −0.26%.
- VIX 23.2 (−11.4%). Fear & greed 9.3, partial (5 of 7). All five components still read extreme fear.
- 10-year yield 4.88% (−5 bp).
- By sector:
  - Tech and communications led: XLK +1.2%, XLC +1.3%.
  - Energy (XLE −4.8%) and utilities (XLU −2.5%) fell.
  - Only 3 of 11 sectors are above their 50-day average.
- Coming up: PPI on Tue 12-15 and retail sales on Wed 12-16. The brief shows these correctly.
- I couldn't tell from Argus whether the 12-11 government shutdown happened (finding 2).

**Holdings.**
- **SPY** closed at 705.29 (+0.25%). That's still between the 700 trim line (alert 13) and the 735 re-add line (alert 15), so nothing to do.
- **META** 687.34 (+5.85%). The cause is in Research news ("Meta Soars 5% on JPMorgan's Top 2027 Pick", 12-11 19:46), but not in the brief (finding 4). It's now +8.4% on cost, well above the 560 exit. Ex-dividend 12-14. The January split (B-243) is still pending.
- **LNG** 309.21 (−3.62%), in line with XLE −4.8%. There is no company news. The one headline was Bernstein raising its target to 337. LNG is now exactly at my cost (309.21 vs 309.2101). The exit is 261, so the thesis (S&P inclusion, LNG export growth) is intact.
- **TMUS** 158.27 (−1.96%). More Starlink and carrier noise, nothing new. The exit is 150.
- **INTU** 277.49 (−0.65%). The exit is 262 and the add line is 300.
- **XLV** 179.46 (−0.10%). The re-check line is 177.

All theses are intact.

**Ideas.** My trigger for NXPI (note 39) was:
- a close above the 12-10 close of 251.26: it closed at **252.00**;
- XLK not making a new low: XLK closed +1.2% at 156.07. Its 3-month low is 148.09 (11-20);
- and the order only after the shutdown deadline, which has passed.

All three conditions are met. The NXPI case:
- Fundamentals: quarterly revenue +19.3% y/y, quarterly EPS +40% y/y, operating margin 33.0%, FCF margin 25%.
- Valuation: P/E TTM 19.8 against a 5-year median of about 21, forward P/E 13.7.
- Price: it sits on its 50-day (249.5) and 200-day (250.0) averages.
- Analysts (after a forced refresh, finding 1): 28, target mean 300.9, about +19%.
- Risks: beta 1.81 (from my own regression on Argus's 1-year history) and export-curb headlines.

PEP is still waiting. Its alert fired again (133.97), but my condition is that estimate cuts stop, and I didn't see that.

**Trade:**

| Symbol | Side | Qty | Fill | Amount | Reason |
|---|---|---|---|---|---|
| NXPI | BUY | 2.7519 | 254.3625 (mid; close 252.00) | $699.98 | Starter position per note 39's trigger. The thesis is note 42 (cycle recovery at a fair price; exit on a close < 232; add to about 10% above 270 if XLK gets back above its 50-day). |

- Alerts 16 (NXPI < 232, exit) and 17 (NXPI > 270, add) are set.
- Note 43 records the SPY and account plan.
- House rules: 7 positions, the largest single stock is META at 11.5%, and SPY is 29.7% (under its 50% cap). No leverage.

## Last round's changes
- **B-241 (N-PORT tickers): works, and it helps.**
  - `/api/holdings/SPY` has 499 rows, 496 with a ticker. The misses are Warner Bros Discovery, Kenvue and Paramount Skydance.
  - On Analysis, via ETFs: TMUS $3, INTU $3 and NXPI $3, all "via SPY". META is $68 and LLY $211.
  - The new footnote reads "Via ETFs uses every holding in the latest SEC filing of SPY, XLV (as of 2026-09-30) … 0.2% of SPY". It's clear.
  - `lookthrough` gives SPY `unmatched_pct` 0.18 and XLV 0.0.
- **B-242 (brief macro section): works as designed.**
  - On the evening of 12-13 the 12-10 CPI prints have dropped out of `released`. 12-11 had no major prints.
  - `lines` reads "Next: Core PPI Tue 12-15 08:30, consensus 0.2%; PPI Tue 12-15 08:30, consensus -0.2%; …".
  - The 12-09 Fed line has also aged out.
- **B-181 (`held` vs `entitled`): works.**
  - `/api/events?symbol=NVDA&days_back=40`: the 12-23 payment is `held: false, entitled: true`, 1.07.
  - LNG's 11-17 payment is `held: true, entitled: false`, 0.
  - But with `portfolio=bot0-sim`, the owed NVDA payment disappears (finding 5).
- **Phone width, Coming up: still broken.** At 390 px the amount column is cut at the card's right edge ("≈ $0.8…", "≈ $7.4…"). See finding 3.
- **Screenshots** work with `PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers` and `uvx --from playwright==1.63.0`. No page errors and no horizontal overflow on `/` (390 and 1400 px) or `/analysis`.

## Findings

### 1. Research for NXPI came back with every Yahoo section empty, no error and `partial: false`, and that empty result was cached
- kind: bug
- severity: medium
- evidence:
  - `GET /api/research/NXPI` (as_of 02:15:14Z) returned:
    - `analysts`: all fields null, `trend: []`;
    - `estimates`: `{"trend": null, "revisions": null}`;
    - `short_interest`: all null;
    - `errors: {}`, `partial: false`.
  - Repeating the call returned the same cached bundle (same `as_of`).
  - `GET /api/research/NXPI?refresh=true` returned `analysts.count` 28, target mean 300.89, ownership 101%. So the source was fine and only that one fetch came back empty.
  - In `app.py` `_build_research`, `yahoo.get_info` and `get_analyst` returning `{}` without raising counts as success. `partial` only looks at fundamentals, series, quarterly and price history.
  - Effect: for an hour the stock page shows a candidate with no consensus and no target, and nothing says why. I nearly bought without the target.
- suggestion:
  - Treat an empty `info` or `analyst` for a non-fund symbol as a transient error: put it in `errors`, set `partial: true` and use the 120 s retry.
  - Or skip caching a bundle whose `info` is empty.

### 2. No market-wide news: Argus can't tell me whether the government shut down
- kind: feature
- severity: medium
- evidence:
  - Last round's plan (note 38) was "keep the cash through the 12-11 shutdown deadline".
  - I searched every headline in `/api/research/{SPY,META,LNG,TMUS,NXPI}` (about 140 items) for shutdown, government, funding, Congress and stopgap: no hits.
  - Argus has no general or macro news feed (the brief's `headlines` are per holding), so a market-moving political event that isn't about one company is invisible.
- suggestion:
  - Add a small "Market news" list (Finnhub `/news?category=general`, a few headlines from the last session) to the Markets page and the brief.
  - Or let `/api/research/SPY` include general-category news for funds.

### 3. Dashboard "Coming up" still cuts off the amount column at phone width
- kind: ux
- severity: low
- evidence:
  - `scripts/screenshot.py / --width 390 --full`. The Coming up rows read "Mon, Dec 14 META Ex-dividend ≈ $0.8|" and "Fri, Dec 18 SPY Ex-dividend · est. ≈ $7.4|", clipped at the card edge.
  - `horizontal_overflow: false`, so the card clips the content rather than overflowing the page.
  - This is the programmer's r036 observation, confirmed.
- suggestion: at under 480 px, move "· est." under the event name, or let the amount column take its natural width and truncate the event label instead.

### 4. The brief's headlines skip the reason for the session's biggest move (META +5.9%) and show weekend opinion pieces
- kind: ux
- severity: low
- evidence:
  - `/api/brief/bot0-sim` `headlines.META` holds two items, both from 12-13 and 12-14: "An Open-Model Ban Would 'Crater the Stock Market'…" and "Meta Stock Is Back in Positive Territory for 2026. Here's Why I'm Not Buying."
  - The cause of the 12-11 move, "Meta Soars 5% on JPMorgan's Top 2027 Pick" (12-11 19:46), is only in Research news.
  - LNG's −3.6% has no explanation anywhere. The only LNG headline is Bernstein's raised target, and XLE fell 4.8%. A "moved with its sector" hint would have explained it.
  - Adding evidence to B-225 and B-218.
- suggestion:
  - For a holding that moved more than 2× its usual daily move, pin the last session's headline that is about the company and has the highest weight.
  - If there is none, show "moved with XLE (−4.8%)".

### 5. Portfolio-scoped events drop a dividend I'm owed on a sold position (NVDA, 12-23, $1.07)
- kind: bug
- severity: low
- evidence:
  - `/api/events` (no filter) has `NVDA dividend_pay 2026-12-23 held False ent True 1.065675`.
  - `/api/events?portfolio=bot0-sim&days_back=40` doesn't list it. Neither does the brief's `dividends_upcoming`, nor the Dashboard's Coming up, though `sim.py` already counts it in `dividends_accrued` ($7.22).
  - The same filter keeps `LNG ex_dividend 11-09` but drops `LNG dividend_pay 11-17`, which the symbol filter shows.
- suggestion: in the portfolio filter, keep the rows where `entitled` is true even if the symbol is no longer held, so the B-181 flag reaches the surfaces I use.

### 6. Buying during a session hides that session's real P&L on the Dashboard and Analysis
- kind: ux
- severity: low
- evidence:
  - Before the NXPI buy, the brief `totals.day_pnl` was +$6.42 (+0.08%). After it, the Dashboard reads "−$0.09 (−0.00%) last session", the vs-SPY tile "−0.00% / +0.25%", and Analysis Risk "Last session (12-11) −$0 · held that session".
  - Each figure follows its stated rule (the buy adds fill-to-close, −$6.50). But the headline now says my holdings were flat on a day META rose 5.9% and LNG fell 3.6%.
  - Adding evidence to B-025.
- suggestion: show "held all session +$6.42; today's buys −$6.50" as two parts, or base the headline on positions held at the prior close.

### 7. The fill uses a quote low that differs from Argus's own daily bar (NXPI 250.575 vs 250.08)
- kind: bug
- severity: low
- evidence:
  - `sim.py price NXPI`: high 258.15, low 250.575, mid 254.3625, `range_from: "quote"`.
  - `/api/history/NXPI` 12-11 bar: high 258.17, low 250.08, mid 254.125.
  - My fill was $0.24/share higher than the bar's mid, about $0.65 on the order. The other six symbols match to within a cent.
  - Adding evidence to B-169 (a human item, since it changes the fill input).
- suggestion: as in B-169, prefer the settled daily bar's high and low once it exists.

### 8. The screener build started again on my first request, hours after the restart
- kind: perf
- severity: low
- evidence:
  - `GET /api/market-context` at 02:13 UTC: `errors.breadth` "screener universe building (share bases), started 1 min ago". `breadth.stocks` was null.
  - So breadth and the fear & greed price components ("Price strength", "Price breadth") were missing for my whole market review.
  - Adding evidence to B-212.
- suggestion: start the build at server start, or keep the last good universe and serve it while the rebuild runs.

## Notes on tools
- `uv run argus alert list --json` wraps the list in `{"ok", "data"}`, while `/api/alerts` returns `{"alerts", "fired", "kinds"}`. Both are fine; it's just worth knowing.
- New alerts 16 and 17 (created through the API) are recorded as `created_by: "api"`, so B-198 looks fixed for new alerts. The old ones still say "ui".
- Timings:
  - `/api/market-context`: 0.18 s.
  - `/api/brief/bot0-sim`: 2.0 s.
  - `/api/holdings/SPY`: 7.5 s cold.
  - `/api/portfolios/bot0-sim/exposure`: 2.1 s.
  - Dashboard and Analysis render in 0.1–0.2 s.
