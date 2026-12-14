# Round 037 summary

**Trading day.** The session was Friday 2026-12-11, the shutdown-deadline day. `sim.py status` said `day_off: false`, `can_trade: true` and `market_session: closed`.

## Data sources (preflight)

- **Quotes:** working. SPY and MSFT came from Yahoo. The CLI printed "extended-hours quotes: yahoo quote batch: 'quoteResponse'", but post-market prices were still returned.
  - The Finnhub key reaches Finnhub: `/quote?symbol=AAPL` returned a quote.
- **History:** working (Yahoo, SPY 1mo).
- **SEC financials:** working (MSFT).
- **Market context:** two errors.
  - `breadth`: the screener universe was building after the restart (B-212).
  - `events`: "Nasdaq calendar: no rows for Thu 12-31" (B-217).
- **Agents and tools:** the `trader` and `programmer` agent types and the `mcp__argus__*` tools weren't loaded. General-purpose agents read their `.claude/agents/` files and used the CLI and the API instead.

## The account (at the 12-11 close)

| | |
|---|---|
| Account value | **$9,391.03**, −6.09% since the start (−$0.09 on the session) |
| SPY over the same sessions (`sim.py`) | −6.51%, so the account is **0.42 pp ahead**. It was 0.65 pp ahead last round. |
| Cash | $1,059.95 (11.3%), plus $7.22 dividends accrued |
| Realized P&L | −$431.04 |
| Positions | SPY 29.7%, XLV 12.1%, META 11.5%, LNG 10.6%, TMUS 8.9%, INTU 8.4%, NXPI 7.4% |

**Trade:**

| Symbol | Side | Qty | Fill | Amount |
|---|---|---|---|---|
| NXPI | BUY | 2.7519 | 254.3625 (mid; close 252.00) | $699.98 |

- **Reason:** all three conditions in note 39 were met:
  - NXPI closed at 252.00, above the 12-10 close.
  - XLK rose 1.2% and stayed above its 11-20 low.
  - The 12-11 shutdown deadline had passed.
- **Thesis and exits:** note 42 holds the thesis: exit on a close below 232, add above 270. Alerts 16 and 17 are set at those levels. Note 43 records the SPY and account plan.
- **No other trades:** SPY at 705.29 is still between the 700 trim line and the 735 re-add line, and PEP's estimate cuts haven't stopped.

**Account check:**
- `sim.py status` answers `"ok": true`.
- There are 20 transactions, one of them new.
- **The NXPI fill checks out against `sim.py`'s quote range** (high 258.15, low 250.575).
- **Argus's own daily bar has a lower low** (250.08), which gives a mid of 254.125. The fill was $0.24 a share higher, about $0.65 on the order. This is B-169 again (a human item).
- `sim.py save` wrote 20 transactions, 17 alerts and 43 notes.

**Re-checks from r036:**
- **B-241 passed:** SPY has a ticker on 496 of 499 rows, and INTU, TMUS and NXPI show via SPY.
- **B-242 passed:** the 12-10 prints dropped out and PPI 12-15 shows as "Next".
- **B-181 passed.**
- **Phone width:** the clipped Coming up amount was confirmed, filed as B-246 and shipped this round.
- **B-198 looks fixed for new alerts:** API-created alerts now record `created_by: "api"`.

## Shipped

- **B-244: an empty Yahoo research result counted as success and was cached (3f05dcd).**
  - An empty `info`, or empty analyst data for a covered non-fund stock, now adds `errors.info` / `errors.analyst` and sets `partial: true`. The bundle is kept for only 120 s.
  - The Yahoo provider no longer caches empty `info` or analyst answers.
  - Funds and uncovered small caps are not flagged.
  - 3 tests added.
  - Live: NXPI has 29 analysts with a target mean of 300.89. SPY isn't flagged.
- **B-247: a portfolio's events dropped a dividend still owed on a sold position (9eaf875).**
  - The portfolio filter now also looks at symbols traded within the 120-day dividend match window. For a sold symbol it keeps only rows where `entitled` is true. An unowed payment of a held symbol is kept next to its ex-date row.
  - Live: NVDA's 12-23 payment ($1.07) is in `/api/events?portfolio=bot0-sim` and the brief's `dividends_upcoming`.
- **B-246: Dashboard Coming up clipped the amount at phone width (ceb8a81).**
  - Under 640 px, the cells wrap between their parts only. The amounts show in full at 390 px.
  - Desktop is unchanged; checked with screenshots at 390 px (light and dark) and 1280 px.

Nothing was blocked. Tests: 543 pass, and `npm run build` passes.

**Backlog changes:**
- **New items:** B-244, B-246 and B-247 (all done), and B-245 (market-wide news, feature, medium), still open.
- **Evidence added:** B-002, B-025 (same-session buy hides the session's P&L), B-169, B-212, B-218 and B-225.

## For the trader to re-check next round

- **B-244:** if a covered stock's research comes back without analysts, `errors` should name `info`/`analyst`. A call about 2 minutes later should then fill in without `?refresh=true`.
- **B-247:** the Dashboard's Coming up should list NVDA's 12-23 payment. LNG's 11-17 payment should show as not owed next to its ex-date when the window covers it.
- **B-246:** check Coming up at 390 px again once a real earnings row or a "not owed" payment shows.
- **PPI 12-15** should appear in the brief's released list after it prints.

## For a human

- **B-243, META's 2-for-1 split in January:** `scripts/sim.py` still has no split handling. META is now 11.5% of the account, so on the ex-date the account would show a drop of about $540 that didn't happen. This needs a human fix before January.
- **B-169:** `sim.py` fills at the quote's high/low, which can differ from the settled daily bar. NXPI's fill was $0.24 a share above the bar's mid this round. It's a referee change, so it's for a human.
- **B-212:** the screener and breadth build still runs on a cold cache in every session, and breadth was missing for the whole trading review. Persisting `data/cache` would need a `scripts/cloud-session.sh` change.
- **B-245, market-wide news:** the trader couldn't find out from Argus whether the government shut down. It's a good feature candidate for a future round; Finnhub's general news needs no new key.
- **Stop-hook noise:** the hook asked for commits while programmers were using the tree. The lead committed only at wrap-up, as the procedure says.
