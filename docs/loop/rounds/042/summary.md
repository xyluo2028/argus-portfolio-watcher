# Round 042 summary

**Trading day.** The session was Friday 2026-12-18. `sim.py status` said `day_off: false`, `can_trade: true` and `market_session: closed` (the round ran Sunday 12-20 about 21:11 ET).

## Data sources (preflight)

- **Quotes:** working (Yahoo), with the known extended-hours warning "yahoo quote batch: unexpected answer (no 'quoteResponse')".
- **Finnhub key:** reaches Finnhub (`/quote?symbol=AAPL` returned HTTP 200).
- **History:** working (Yahoo, SPY 1mo). **SEC financials:** working (MSFT).
- **Market context:** `breadth` (screener universe building after the restart) and `events` ("Nasdaq calendar: no rows for Thu 12-31", B-217).
  - The screener build then **failed** on SEC HTTP 429s and stayed down for the trader's whole review (B-257, fixed this round). After the fix the rebuilt universe had 5,319 companies and breadth was available.
- **Agents and tools:** the `trader` and `programmer` agent types and the `mcp__argus__*` tools weren't loaded. General-purpose agents read their `.claude/agents/` files and used the CLI and the API.

## The account (at the 12-18 close)

| | |
|---|---|
| Account value | **$9,593.16**, −4.07% since the start (+$108.22 on the session) |
| SPY over the same sessions (`sim.py report`) | −3.58%, so the account is **0.49 pp behind** (0.48 pp last round) |
| Cash | $2,719.80 (28.4%), plus $15.53 dividends accrued (SPY's $2.337 ex-dividend on 12-18 added $7.48) |
| Realized P&L | −$518.19 |
| Positions | SPY 24.3%, META 11.7%, LNG 10.3%, TMUS 9.0%, INTU 8.3%, NXPI 7.8% |

**Trades:** none.
- SPY closed at 727.39, 1.2% below its 200-day (735.88), so the re-add rule didn't trigger.
- NXPI's 270 alert fired again, but its add condition (XLK above its 50-day) wasn't met: XLK 168.27 vs 171.35.
- No exit was close. RCL (+5.9% on Carnival's report) was passed on: high beta and debt with SPY below its 200-day. PAYX waits for its report.
- Note 57 (SPY, review 12-22) added, note 56 archived, LNG's review (note 52) moved to 12-28.

**Account check:** `sim.py status` answers `"ok": true`; 22 transactions, none new. `sim.py save` wrote 22 transactions, 21 alerts and 57 notes.
- Process note: the trader ran `sim.py report` itself during its round (the 12-18 row was already in `equity.csv` when it finished). With no trades the result is the same, and the lead's `report` at wrap-up rewrote the identical row, but recording the session is the lead's step.

**Re-checks from r041:**
- **Passed:** B-248 (SPY ex-dividend: Day % is the price move, +1.147%; the dividend is recorded).
- **Partly passed:**
  - B-254: PAYX still correctly "awaiting", but the passed date 12-17 stays while its news says it reports Christmas week (new B-259).
  - B-255: works for a single symbol, but the fallbacks didn't reach batch views (new B-258, fixed this round).
  - B-249: grouping fine, but the picks were weak and nothing from the 12-18 session made the list. Reopened.

## Triage

- New items: B-257 (SEC 429 aborts the screener build, high), B-258 (batch fundamentals miss B-255's fallbacks), B-259 (awaiting earnings date stays stale), B-260 (SPY quote `as_of` is request time on its ex-dividend day), B-261 (partial fear & greed score unlabelled).
- B-249 reopened with r042 evidence; TMUS's unexplained +5.4% day added to B-218.
- Picked: B-257, B-258, and B-016 (reported in 10+ rounds, flagged last round as the next candidate).

## Shipped

- **B-257: SEC 429s retried, a failing frame skipped, a failed build reported (3bfd678).**
  - One shared SEC pace (0.15 s, ~6.7 req/s); 429/503 back off per Retry-After or 2/5/15/30 s; after retries run out, single tries for 5 minutes.
  - A frames call that fails is skipped (`skipped_frames`), and the build continues; more than 20% failing aborts without saving.
  - `/api/screener` keeps `last_error`/`last_error_at`; the Screener page and the Markets breadth error show it. Behaviour change: after a failure, screens wait 5 minutes before auto-rebuilding (manual rebuild still immediate).
  - Live: no 429 could be reproduced this session; the cold build completed (5,319 companies). The failure display was checked on a second instance without SEC access.
- **B-258: fundamentals fallbacks reach the portfolio, watchlist and Compare views (415801c).**
  - Forward EPS from the estimate is stored with the row at refresh; forward P/E is computed at read from the latest price. SMAs come from one shared history helper. Batch views return per-symbol `sources` and `errors`. `FUNDAMENTALS_VERSION` 18 (one background refetch).
  - Also: Yahoo analyst requests run one at a time until a session succeeds (a login race had left META/NVDA without estimates after a restart).
  - Live: single, watchlist, portfolio and Compare agree for META, INTU, TMUS, LNG, NXPI, NVDA.
- **B-016: oil and gold gauges show the last settle-to-settle move, overnight price apart (e74ebfe).**
  - Settles come from Yahoo's 30-minute bars at the settle time (2:30 pm ET crude, 1:30 pm ET gold), or the quote's previous close for the last one. The quote counts in 1D only during the live session; otherwise it's an `extended` field labelled "overnight" / "after settle" with its time. Every gauge has `as_of_time`; market-context has `fetched_at`; the brief gained a `markets` section.
  - Live (Sunday night): WTI 1D −0.26% (Thu → Fri settle) with overnight $81.19 +0.62% shown apart; gold −1.46% with overnight −0.27% apart. Before the fix they showed the overnight move as 1D.
  - One existing r004-era test that expected the overnight move as 1D now expects settle to settle.

Blocked: none. `uv run pytest -q`: 584 passed. `npm run build`: succeeds.

## Re-check next round

- **B-257:** `/api/screener` `built: true` soon after the restart, `skipped_frames` empty or short, breadth populated, and any "retrying in" SEC lines in `data/server.log`.
- **B-258:** META/NVDA/INTU forward P/E and SMAs stay filled and agree across single, portfolio, watchlist and Compare; funds (SPY, XLV) show a "no next-year EPS estimate" reason.
- **B-016:** on a weekday evening, WTI and gold 1D equal the settle-to-settle move (within a few cents of the official settle) with the overnight price labelled separately.
- **B-249:** market news on a weekday covering the last session.
- **B-259:** PAYX's report date.

## For a human

- **B-016's settles are approximate:** prior settles come from the 30-minute bar at the settle time (Thursday 80.90 vs official 80.91). Only the last settle is Yahoo's official previous close.
- **B-257 behaviour change:** after a failed screener build, automatic rebuilds wait 5 minutes (the Screener page used to start one every 3 s poll).
- **B-168 (no cash balance):** still open; the Dashboard's vs-SPY figure ignores 28% cash. Needs a decision.
- **Process:** the trader ran `sim.py report` during its round. Consider making the trader guide say explicitly that `report` is the lead's step.
- **Earlier test changed:** e74ebfe rewrote the r004-era futures 1D test to expect settle-to-settle; the intent of B-016 is the change itself.
