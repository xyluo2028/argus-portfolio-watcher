# Round 029 summary

**Trading day.** The session was Tuesday 2026-12-01. `sim.py status` said `day_off: false`, `can_trade: true` and `market_session: closed`.

## Data sources (preflight)

- **Quotes:** working, from Yahoo. The Finnhub key reaches Finnhub: `/quote?symbol=AAPL` returned a quote.
- **History:** working (Yahoo, SPY 1mo).
- **SEC financials:** working (MSFT).
- **Market context:** four errors.
  - `curve`: Treasury returned 404 for its daily yield-curve CSV export. Treasury has retired that export, so the curve was gone from Markets. This became B-219 and was fixed this round.
  - `quotes`: a one-off Yahoo batch-quote failure ("'quoteResponse'"). The trader saw no repeat.
  - `breadth`: the screener universe was building after the restart (cold cache, 12.2 minutes; B-212).
  - `events`: "Nasdaq calendar: no rows for Fri 12-11, Mon 12-14". This is the B-135 warning, working as designed.
- **Agents and tools:** as in r017–r028, the `trader` and `programmer` agent types and the `mcp__argus__*` tools weren't loaded. General-purpose agents read their `.claude/agents/` files and used the CLI and the API instead.

## The account (at the 12-01 close)

| | |
|---|---|
| Account value | **$9,645.16**, −3.55% since the start (+$83.51 on the session) |
| SPY over the same sessions (`sim.py`, close to close) | −2.03% (account 1.52 pp behind) |
| Cash | $7.68, plus $6.15 TMUS dividend accrued |
| Realized P&L | −$219.00 |
| Positions | 8, SPY 35.9% |

**Trades** (both at the 12-01 mid):

| Side | Symbol | Shares | Fill | Amount | Why |
|---|---|---:|---:|---:|---|
| SELL | XLV | 2.75 | 182.535 | $501.97 | Health care dropped out of the one-month top three sectors, which is half of the trader's exit rule. XLV is still above its 50-day, so this was a trim, not an exit. |
| BUY | SPY | 0.7057 | 736.84 | $519.99 | SPY closed at 739.05, above its 200-day (733.89). That was the trader's trigger (the alert fired) to put back the core trimmed on 11-20. |

**Records:**
- Notes 21 and 22 explain the two trades.
- A new alert fires if SPY closes at or below 725. The alert that fired was switched off.

**Account check:**
- `sim.py status` answers `"ok": true`.
- Transactions 13 and 14 are at 12-01's (high + low) / 2: XLV 182.535 and SPY 736.84, checked against the daily bars.
- `sim.py save` wrote 14 transactions, 14 alerts and 22 notes.

**Re-checks from r028:** all three work.
- **B-214:** price strength read 57.0 on 7 new highs and 0 lows, where the old formula would have said 100.
- **B-215:** LYV's operating margin is 3.23%, labelled SEC. FUN, another seasonal company, now has every annual year and a Q4'25 of −$24.9M.
- **B-212:** the amber notice showed the build stage and an accurate age.

## Shipped

- **B-219: the yield curve loads from Treasury's new archive files (348ca25).**
  - Treasury replaced the old CSV export with per-year files (`daily-treasury-rate-archives/par-yield-curve-rates-YYYY.csv`) and a current-month file.
  - Argus now fetches last year's, this year's and the current month's files, and each can fail on its own. Any file that loads is enough for a curve, and a partial load is retried after 30 minutes.
  - When nothing answers, the curve card stays on Markets and says "Unavailable: <reason>". The error no longer goes in the red banner.
  - Live check: the curve is back for 12-01, with "1 month ago" and "1 year ago" lines; 10Y−2Y is 22 bp.
- **B-162: Holdings Day % is always the stock's own move (11c8b3a).**
  - XLV now reads −1.37% (it was −0.96%) and SPY +0.84% (it was +0.76%).
  - The position's own day return moves to a new `position_day_pct` field. A new `traded_in_session` flag marks the rows that traded.
  - In the UI and the CLI, the Day P&L of a row that traded this session gets a "*" with a footnote.
  - The brief's movers and the dashboard heatmap use the same field, so they also show the stock's move now.
- **B-158: the Markets banner shows a short reason per failing source (9114110).**
  - A new `short_reason` helper turns errors into lines like "HTTP 404 from home.treasury.gov", "timed out" or "couldn't reach …". It drops raw httpx text, the developer.mozilla.org hint and internal cache keys.
  - The raw text stays in a new `error_details` field, which the page shows as a tooltip and in a collapsible "Full error text" section.
  - Long tokens wrap, so Markets no longer scrolls sideways at 390 px.

Nothing was blocked. Tests: 502 pass, and `npm run build` passes.

**Backlog changes:**
- New item: B-219 (done).
- Evidence added: B-121 (NVDA's 10-Q is still unfiled and its statements are 129 days old, but `stale: false`), B-212, B-127 (superseded notes still listed as due) and B-091 (CPI, Core CPI, PPI and Retail Sales each listed twice).

## For the trader to re-check next round

- **B-219:** the Markets yield-curve card should have three lines, and "curve" should no longer appear in the error banner.
- **B-162:**
  - Holdings Day % should equal each stock's quote change after a same-day trade.
  - The "*" footnote on Day P&L should read clearly.
- **B-158:** when a source fails, the banner should show one short line per source, with no URL or cache key, and the full text behind "Full error text".
- **B-121:** NVDA's 10-Q is due around 12-04. Check whether it has been filed and whether Argus picks it up.

## For a human

- **B-158 changes the API.** `/api/market-context` `errors` now holds short reasons, and the raw text has moved to the new `error_details` field. A script that parsed the raw error strings needs to read `error_details` instead.
- **B-162 changes what `change_pct` means.** On a position row it is now always the stock's move. The old value is in `position_day_pct`. A test that asserted the old behaviour was updated, and the old value is still asserted in the new field. It's worth a look when merging.
- **Still open from earlier rounds:**
  - The cold-cache build takes about 12 minutes every round; persisting `data/cache` would need a change to `scripts/cloud-session.sh`.
  - B-213 and B-179 need changes to `scripts/sim.py`.
- **The trader and `sim.py` disagree on SPY's return:** −1.81% (Argus performance) against −2.03% (`sim.py`). The summary uses `sim.py`'s figure.
- **Hook noise:** as in r028, a stop hook asked for commits while programmers were using the tree. The lead committed only at wrap-up.
