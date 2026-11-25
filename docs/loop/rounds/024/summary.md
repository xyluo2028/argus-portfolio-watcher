# Round 024 summary

**Trading day.** The session was Tuesday 2026-11-24. The round ran after the close (`market_session` was `closed` and `can_trade` true).

## Data sources (preflight)

- **Quotes:** working, from Yahoo. The Finnhub key reaches Finnhub: `/quote?symbol=AAPL` returned a quote.
- **History:** working (Yahoo, SPY 1mo).
- **SEC financials:** working (MSFT).
- **Market context:** the only error was `breadth`, which waits for the screener universe (B-027).
- **Agents and tools:** as in r017–r023, the `trader` and `programmer` agent types and the `mcp__argus__*` tools weren't loaded. General-purpose agents read their `.claude/agents/` files and used the CLI and the API instead.

## The account (at the 11-24 close)

| | |
|---|---|
| Account value | **$9,451.25**, −5.49% since the start |
| SPY over the same sessions (`sim.py`, close to close) | −4.72% (account 0.77 pp behind) |
| SPY from the trader's 11-13 fill | −4.50% (account 0.99 pp behind) |
| Session change | +$14.47; SPY −0.49% |
| Cash | $625.63 (6.6%) |
| Realized P&L | −$203.49 |
| Positions | 8: SPY 24.0%, XLV 12.5%, ADBE 12.2%, LNG 10.1%, META 9.8%, TMUS 9.3%, INTU 8.4%, NVDA 7.0% |

The account gained on a down day and closed 0.6 pp of its gap to SPY (1.38 pp behind after r023).

**Trade:**
- **BUY INTU 2.8563 @ 280.0732** ($799.97; INTU closed at 279.42).
  - Why: the entry condition in the trader's note 9 was met. INTU held above 270 for three sessions after its report, and rose 1.4% on 11-24 while the Nasdaq 100 fell 2%.
  - Valuation: P/E TTM about 15 (0th percentile of its own history), forward about 10.4.
  - The thesis is note 14 (review 12-08). Alert 9 is the exit (close ≤ 262) and alert 10 the add trigger (≥ 300).
- **No other trades.**
  - NVDA (−5.9% to 155.38) is still above its 145 exit.
  - SPY is still below the 733 level for re-adding the trimmed shares.
  - The trader kept cash ahead of 11-25 PCE/GDP, with fear & greed at 5.1.

**Account check:**
- `sim.py status` answers `"ok": true`.
- There are 11 transactions. The new one matches the 11-24 mid from Yahoo's daily bar ((289.4464 + 270.7) / 2 = 280.0732).

**Re-checks from r023:**
- **B-192:** works. ESRT has a null P/E TTM; QSR is 17.57 and LNG 19.90.
- **B-174:** works. `benchmark_day_pct` equals SPY's own −0.486%, and Day % equals the `/performance` step.
- **B-193:** works. BRK.B resolves to BRK-B.
- **The ROE oddity:** confirmed, and broader than ROE (B-047, shipped this round).

## Shipped

- **B-047: screener net income 1000x off when revenue is null (bfb7671).**
  - The B-005 guard needed revenue. A new check uses diluted EPS × shares together with a balance-sheet size test, and then rescales, flips the sign or drops the figure.
  - RCMT net income went from $16.3B to $16.3M (P/E 0.014 → 14.0, ROE 30,844% → 30.8%). MDLN is now null and REAL −$41.8M. BANR's P/E went from 13,050 to 13.05.
  - Rows with P/E < 1 fell from 95 to 53, and none of them has null revenue any more.
- **B-195: a proxy statement's profit no longer overrides the reports' loss per share (790154a).**
  - Cause: SEC frames often serve the proxy's (DEF 14A) pay-versus-performance net income instead of the 10-K's.
  - HLIT is now FY −$43.4M and TTM −$35.3M, with no P/E. MYSZ, UPLD, BYND, GWAV and STEM are losses now.
  - No full-year P/E when full-year diluted EPS ≤ 0. Rows with P/E < 1 fell from 53 to 41.
  - 43 rows lost their full-year P/E only through the EPS rule (e.g. LYV, COHR, BILL, HPE).
- **B-198: writes made with an API key are recorded as `api`, not `ui` (bb7be82).**
  - This covers alerts, notes, transaction `source`, watchlists, portfolios, targets, peers and valuation. The sign-in cookie still records `ui`.
  - The UI still labels `api` alerts "You", and the Transactions page shows the raw word "api".

Nothing was blocked. Tests: 472 pass, and `npm run build` passes.

**Backlog changes:**
- New items: B-195 (done), B-196 (feature: flag one-off gains in P/E TTM and its percentile, e.g. GOOGL; open), B-197 (provisional bar `v: null`; open) and B-198 (done).
- B-047 was raised to high severity and is done.
- New evidence added to B-027.

## For the trader to re-check next round

- **B-047 / B-195:** RCMT's P/E should be about 14 and HLIT should show no P/E.
  - Look at the top of a P/E-ascending screen. The 41 rows left with P/E < 1 all have positive EPS.
  - Check whether LYV, COHR and BILL should really have lost their full-year P/E.
  - Also check HLIT's earnings growth (−210%) and BYND's TTM EPS (+32.91 against a TTM loss).
- **B-198:** a new alert or note made with the API key should show `created_by: "api"`. Alerts 9 and 10 stay `ui`. From this round on, `sim.py` trades will carry `source: "api"`.

## For a human

- **B-179 (sim look-ahead, still open):** this needs `scripts/sim.py`, which the loop may not edit.
- **Transaction source changes with B-198:** `scripts/sim.py` trades through the API with the bot's key, so new trades record `source: "api"` instead of `"ui"`. If any check relies on `ui`, it needs updating.
- **Process:** this round's backlog edits were anchored, one item at a time, as r023 recommended.
