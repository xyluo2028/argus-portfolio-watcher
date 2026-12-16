# Round 039 summary

**Trading day.** The session was Tuesday 2026-12-15. `sim.py status` said `day_off: false`, `can_trade: true` and `market_session: closed`.

## Data sources (preflight)

- **Quotes:** working. SPY and MSFT came from Yahoo, with post-market prices.
  - The Finnhub key reaches Finnhub: `/quote?symbol=AAPL` returned a quote.
- **History:** working (Yahoo, SPY 1mo).
- **SEC financials:** working (MSFT).
- **Market context:** two errors.
  - `breadth`: the screener universe was still building after the restart (B-212). The cold build took about 11.5 minutes.
  - `events`: "Nasdaq calendar: no rows for Thu 12-31" (B-217).
- **Agents and tools:** the `trader` and `programmer` agent types and the `mcp__argus__*` tools weren't loaded. General-purpose agents read their `.claude/agents/` files and used the CLI and the API instead.

## The account (at the 12-15 close)

| | |
|---|---|
| Account value | **$9,217.76**, −7.82% since the start (−$77.74 on the session) |
| SPY over the same sessions (`sim.py`) | −8.72%, so the account is **0.90 pp ahead**. It was 0.51 pp ahead last round. |
| Cash | $2,719.80 (29.5%), plus $8.05 dividends accrued |
| Realized P&L | −$518.19 |
| Positions | SPY 23.9%, META 11.2%, LNG 10.7%, TMUS 8.9%, INTU 8.5%, NXPI 7.2% |

**Trades:** none, on a risk-off day.
- The S&P had its lowest close since April. Only 2 of 11 sectors were above their 50-day, breadth was 96 up and 404 down, and fear & greed read 13.
- No holding reached its exit. SPY gets re-added only on a close above its 200-day (735.4).

**Alert changes:**
- Turned off alert 13 (SPY ≤ 700), which had already been acted on.
- Replaced fixed levels with moving-average alerts: 19 (SPY closes above its 200-day) and 20 (XLV closes above its 50-day).
- Added notes 50–52.

**Account check:**
- `sim.py status` answers `"ok": true`, with 22 transactions; there were none new this session.
- `sim.py save` wrote 22 transactions, 20 alerts and 52 notes.

**Re-checks from r038:**
- **Passed:** B-170 (moving-average alerts). The levels it reports match the trader's own math.
- **Partly passed:** B-245 (market news). It was half off-topic, which is now B-249 and fixed this round.
- **Passed:** PPI shows in the brief's released list.
- **Not testable:** B-248, because no holding went ex-dividend.

## Shipped

- **B-112: estimate revision counts that contradict themselves (ec00557).**
  - `/api/research` now flags each period whose 7-day count is higher than its 30-day count, with `revisions_consistent: false` and a note. The raw counts are kept.
  - The stock page's Estimates shows those counts greyed out, marked "⚠ unreliable".
  - Live: PAYX 0q and +1q are flagged.
  - 2 tests.
- **B-249: market news keeps what bears on markets, plus market wraps (0215d1e).**
  - A keyword filter drops general-interest items such as G20, Starbucks, Iraq and Seoul.
  - Market-wrap headlines ("Stock Market Today", Dow / S&P / Nasdaq moves) come from holdings' cached company news, so this adds no Finnhub calls.
  - When the filter leaves nothing, the list is empty rather than unfiltered.
  - Live: the brief's top 5 now includes "Dow Dives 786 Points…".
  - 4 tests.
- **B-250: alerts show where the last close stands (79b88fe).**
  - `/api/alerts`, the CLI and MCP give each active price or moving-average alert a `now` block: close, level, signed distance in %, side and since.
  - The Alerts page shows "Last close 155.86 · 3.9% above" under each rule, and sorts by the nearest level by default.
  - Live: TMUS is 3.91% above its exit, NXPI 4.16%, INTU 4.2% and LNG 16.54%, which matches the trader.
  - 2 tests.

Nothing was blocked. Tests: 562 pass, and `npm run build` passes.

**Backlog changes:**
- **New items:** B-249 and B-250 (both done), and B-251, B-252 and B-253 (open).
- **Evidence added:** B-112, B-168, B-212, B-036, B-002 and B-228.

## For the trader to re-check next round

- **B-249:** are Markets news and the brief's `market_news` on topic now?
  - A few borderline items still get through on "oil" or "economic".
  - Market wraps aren't capped and may crowd the list.
  - Wraps appear only after holdings' news has been fetched.
- **B-250:** is the Alerts page's distance line and nearest-first sort useful? The distance is measured from the last session's close, not the live price.
- **B-112:** PAYX, PEP and UTHR Estimates should show their inconsistent periods flagged.
- **B-248:** check on the next ex-date (SPY's is estimated for 12-18).

## For a human

- **B-243, META's 2-for-1 split in January:** `scripts/sim.py` still has no split handling. META is 11.2% of the account. This needs a fix before the ex-date.
- **B-168, cash line:** the Dashboard shows excess return of +0.03% against SPY, while the account with cash is about 0.9 pp ahead. A fix needs a decision on how the loop sets cash on bot0-sim outside `sim.py`.
- **B-212, cold screener build:** 11.5 minutes again. Persisting `data/cache` needs a `scripts/cloud-session.sh` change.
- **B-169:** the referee fills at the quote's high/low rather than the settled bar's (a referee change).
- **Stop-hook noise:** the hook asked for commits while programmers were using the tree. The lead committed only at wrap-up, as the procedure says.
