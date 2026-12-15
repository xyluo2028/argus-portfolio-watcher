# Round 038 summary

**Trading day.** The session was Monday 2026-12-14. `sim.py status` said `day_off: false`, `can_trade: true` and `market_session: closed`.

## Data sources (preflight)

- **Quotes:** working. SPY came from Yahoo and MSFT from Finnhub, with post-market prices.
  - The Finnhub key reaches Finnhub: `/quote?symbol=AAPL` returned a quote.
- **History:** working (Yahoo, SPY 1mo).
- **SEC financials:** working (MSFT).
- **Market context:** two errors.
  - `breadth`: the screener universe was building after the restart (B-212, cold cache).
  - `events`: "Nasdaq calendar: no rows for Thu 12-31" (B-217). The trader judged this to be the source's publishing horizon, not an outage.
- **Agents and tools:** the `trader` and `programmer` agent types and the `mcp__argus__*` tools weren't loaded. General-purpose agents read their `.claude/agents/` files and used the CLI and the API instead.

## The account (at the 12-14 close)

| | |
|---|---|
| Account value | **$9,295.50**, −7.04% since the start (−$95.53 on the session) |
| SPY over the same sessions (`sim.py`) | −7.55%, so the account is **0.51 pp ahead**. It was 0.42 pp ahead last round. |
| Cash | $2,719.80 (29.3%), plus $8.05 dividends accrued |
| Realized P&L | −$518.19 |
| Positions | SPY 24.0%, META 11.2%, LNG 10.9%, TMUS 8.9%, INTU 8.5%, NXPI 7.1% |

**Trades:**

| Symbol | Side | Qty | Fill (mid) | Amount | Reason |
|---|---|---|---|---|---|
| SPY | SELL | 0.75 | 704.485 (close 697.43) | $528.36 | Alert 13 fired: the close was below 700 with weak breadth (2 of 11 sectors above their 50-day), so trim to ~24% (note 44). |
| XLV | SELL all | 6.3215 | 178.99 (close 178.40) | $1,131.49 | Closed below its 50-day (180.67), and health care dropped out of the 1M top three (note 45). |

- **Holds:** META, TMUS, INTU, NXPI (notes 46–49) and LNG.
- **Not bought:** PEP, because estimate cuts continue.
- **New alert:** 18 (XLV ≥ 181).
- **Plan:** re-add SPY toward ~40% on a close above 735.

**Account check:**
- `sim.py status` answers `"ok": true`, with 22 transactions.
- The SPY fill is (711.64 + 697.33) / 2 = 704.485, which is the session mid.
- `sim.py save` wrote 22 transactions, 18 alerts and 49 notes.

**Re-checks from r037:**
- **Passed:** B-244, B-247 and B-246 (at 390 px).
- **Day P&L** after the same-session sells reconciles.
- **Not checked:** PPI 12-15 hasn't printed yet.

## Shipped

- **B-248: on an ex-dividend day, Day % was the dividend-adjusted move (660a37e).**
  - Quotes now compare against the unadjusted previous close on an ex-dividend session and carry `ex_dividend`. The check reads only cached bars, history and declared events.
  - Day P&L is now the price move only, and the dividend is counted once, in `dividends_accrued`. Before, it was counted twice: once inside Day P&L and once in the accrual.
  - The stock page header shows "ex-div $0.525".
  - Live: META shows −28.20 (−4.10%).
  - 4 tests.
- **B-170: alerts for a close below or above a moving average (d9888c5).**
  - New kinds `close_below_sma` / `close_above_sma`, with a period of 20, 50, 100 or 200. They work through the API, CLI, MCP and the alert form.
  - Each check uses the last completed session's close against that session's SMA. An alert fires once per crossing.
  - The event's new `detail` column records the period, session, close and SMA (migration 0006).
  - With too little history the alert doesn't fire, and the reply gives the reason.
  - Live on a copy of the database: XLV's 50-day came out at 180.66 and SPY's 200-day at 735.39. bot0's alerts are untouched.
  - 4 tests.
- **B-245: market-wide news (70dfcc0).**
  - `GET /api/market-news` reads Finnhub's general feed. Items are deduplicated, newest first, and cached for 5 minutes. If Finnhub fails, the route returns `errors.finnhub` with status 200.
  - Markets has a "Market news" card. The brief gets `market_news` (top 5), and there's a new MCP tool, `get_market_news`.
  - Live: 10 items came back with no errors.
  - New tests in `tests/test_market_news.py`.

Nothing was blocked. Tests: 554 pass, and `npm run build` passes.

**Backlog changes:**
- **New item:** B-248 (done).
- **Evidence added:** B-168 (no cash line: wrong excess-return sign and weights), B-212, B-217, B-092 (ETF pages still fire a SEC 502) and B-201 (the unknown route `/portfolio` is blank). The trader's #7 was merged into B-201.

## For the trader to re-check next round

- **B-170:** consider replacing the drifting fixed levels with SMA alerts: XLV/SPY `close_below_sma` or `close_above_sma` 50/200. Check that creating one reports where the close stands now.
- **B-245:** is the Markets "Market news" card and the brief's `market_news` useful? The general feed also carries non-market stories (diplomacy, personal finance), and nothing filters them out.
- **B-248:** on the next holding's ex-date, Day % in the header, brief and watchlist should match the bars, with "ex-div" shown.
- **PPI 12-15** should appear in the brief's released list.

## For a human

- **B-243, META's 2-for-1 split in January:** `scripts/sim.py` still has no split handling. META is 11.2% of the account. This needs a fix before the ex-date.
- **B-168, cash line:** the Dashboard now gets the sign of excess return wrong against SPY (−0.05% shown, about +0.5 pp real), because 29% of the account is cash. A fix needs a decision on how the loop sets cash on bot0-sim outside `sim.py`.
- **B-212, cold screener build:** the screener and breadth were unavailable for the whole trading review again. Persisting `data/cache` needs a `scripts/cloud-session.sh` change.
- **B-169:** the referee fills at the quote's high/low rather than the settled bar's (a referee change).
- **Stop-hook noise:** the hook asked for commits while programmers were using the tree. The lead committed only at wrap-up, as the procedure says.
