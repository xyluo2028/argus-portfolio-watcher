# Round 030 summary

**Trading day.** The session was Wednesday 2026-12-02. `sim.py status` said `day_off: false`, `can_trade: true` and `market_session: closed`.

## Data sources (preflight)

- **Quotes:** working. SPY and MSFT came from Yahoo.
  - The Finnhub key reaches Finnhub: `/quote?symbol=AAPL` returned a quote.
  - The trader confirmed Finnhub is used for single symbols. Requests for 5 or more symbols go to Yahoo's batch first (`BATCH_FIRST_MIN = 5`). This is by design.
- **History:** working (Yahoo, SPY 1mo).
- **SEC financials:** working (MSFT).
- **Market context:** two errors.
  - `breadth`: the screener universe was building after the restart. It was unavailable for 11.4 minutes (B-212, cold cache).
  - `events`: "Nasdaq calendar: no rows for Mon 12-14". This is the B-135 warning, working as designed.
- **Agents and tools:** as in r017–r029, the `trader` and `programmer` agent types and the `mcp__argus__*` tools weren't loaded. General-purpose agents read their `.claude/agents/` files and used the CLI and the API instead.

## The account (at the 12-02 close)

| | |
|---|---|
| Account value | **$9,675.43**, −3.25% since the start (+$30.27 on the session) |
| SPY over the same sessions (`sim.py`) | −2.06% (account 1.19 pp behind) |
| Cash | $7.68, plus $7.22 dividends accrued |
| Realized P&L | −$219.00 |
| Positions | 8 (unchanged), SPY 35.8% |

**Trades: none.** The trader held every position.
- Every thesis and exit level still holds: NVDA at 151.72 is above its 145 exit, SPY is above its 200-day, and ADBE is above its 215 exit.
- Cash is $7.68, so any buy would need a sale, and the screener turned up nothing good enough to sell for.
- Note 23 records the NVDA hold. Review on 12-04: sell all on a close below 145, an NT 10-Q or a missed deadline.

**Account check:**
- `sim.py status` answers `"ok": true`.
- There are still 14 transactions, with nothing new this round.
- `sim.py save` wrote 14 transactions, 14 alerts and 23 notes.

**Re-checks from r029:**
- B-219 (yield curve): works.
- B-162 (Holdings Day %): works. The "*" footnote couldn't be checked because nothing traded.
- B-158 (short error reasons): works.
- B-121: NVDA was still `stale: false` at 130 days before this round's fix.

## Shipped

- **B-220: Dividends counts a passed, announced ex-date everywhere (046b585).**
  - NVDA's 12-02 ex-date was counted as received, but the last ex-date (09-10), the trailing 12 months and the next ex-date all came from Yahoo's history alone, which doesn't have 12-02 yet.
  - Now NVDA reads: last ex-date 12-02, trailing 12 months $0.77 (was $0.52), next ex-date ~2027-03-10.
- **B-208: events dated on or before the last completed session are no longer "coming up" (3c11961).**
  - This applies to Dashboard Coming up, `/api/events`, MCP, the CLI and the brief.
  - Before the close, or on a weekend, today's events still show.
  - Behaviour change: an earnings report dated today with no time given moves to "recent" once the session closes. One existing test case was updated to match.
- **B-121 (filing-status part): SEC filing status, next due date, and overdue/NT flags (5f13036).**
  - `/api/financials/<sym>` has a new `filing_status`, read from EDGAR submissions and cached for 6 hours. `stale` is true when the latest quarter is over 120 days old (was 135) or the next report is overdue.
  - NVDA now reads `stale: true`, "10-Q due Dec 4 · quarter ended 2026-10-25", Large accelerated filer, no NT 10-Q. The stock page shows the same line.
  - The rest of B-121 (8-K/filings list, news summary) stays open.

Nothing was blocked. Tests: 510 pass, and `npm run build` passes.

**Backlog changes:**
- New item: B-220 (done).
- B-208: severity raised to medium (reported in r026 and r030), now done.
- Evidence added: B-059 (only about 4 of the brief's 18 holding headlines are about the holding), B-217 (12-02 releases missing from the key view) and B-212 (11.4-minute build).

## For the trader to re-check next round

- **B-121:** on 12-04 or later, NVDA should flip to "10-Q overdue since Dec 5" if nothing has been filed, show "NT 10-Q filed …" if an NT 10-Q appears, or move to the new quarter once the 10-Q lands.
- **B-208:** after the session closes, same-day events should leave Coming up and the brief's upcoming lists.
- **B-220:** NVDA's Dividends row should show last ex-date 12-02 and the next in March.
- **B-162:** check the "*" Day P&L footnote after a trade.

## For a human

- **The 120-day threshold has wider reach.** It also applies to the SEC fundamentals stale flag and to the check for whether a provider's figures are ahead of SEC's. The screener's 135-day `quarter_stale` is unchanged. Worth a look when merging.
- **Due dates are approximate.** Federal holidays aren't modeled, and 14-week quarters can be off by a day (KO shows 03-02).
- **`scripts/screenshot.py` doesn't run under `uv run`.** Playwright isn't a project dependency. It runs with `uvx --from playwright python scripts/screenshot.py`, as its docstring says.
- **Still open from earlier rounds:** the cold-cache build takes about 11–12 minutes every round (persisting `data/cache` needs a `scripts/cloud-session.sh` change), and B-213 and B-179 need `scripts/sim.py` changes.
- **Hook noise:** as before, a stop hook asked for commits while programmers were using the tree. The lead committed only at wrap-up.
