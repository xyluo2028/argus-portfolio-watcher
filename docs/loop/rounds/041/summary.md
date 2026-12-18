# Round 041 summary

**Trading day.** The session was Thursday 2026-12-17. `sim.py status` said `day_off: false`, `can_trade: true` and `market_session: closed`.

## Data sources (preflight)

- **Quotes:** working. SPY and MSFT came from Yahoo, with post-market prices; the CLI printed a warning, "extended-hours quotes: yahoo quote batch: 'quoteResponse'".
  - The Finnhub key reaches Finnhub: `/quote?symbol=AAPL` returned a quote.
- **History:** working (Yahoo, SPY 1mo).
- **SEC financials:** working (MSFT).
- **Market context:** two known errors.
  - `breadth`: the screener universe was still building after the restart (B-212). The cold build took about 11 minutes.
  - `events`: "Nasdaq calendar: no rows for Thu 12-31" (B-217).
- **Agents and tools:** the `trader` and `programmer` agent types and the `mcp__argus__*` tools weren't loaded. General-purpose agents read their `.claude/agents/` files and used the CLI and the API instead.

## The account (at the 12-17 close)

| | |
|---|---|
| Account value | **$9,484.94**, −5.15% since the start (+$209.42 on the session) |
| SPY over the same sessions (`sim.py report`) | −4.67%, so the account is **0.48 pp behind**. It was 0.48 pp ahead last round. |
| Cash | $2,719.80 (28.7%), plus $8.05 dividends accrued |
| Realized P&L | −$518.19 |
| Positions | SPY 24.3%, META 11.7%, LNG 10.4%, TMUS 8.7%, INTU 8.3%, NXPI 7.9% |

**Trades:** none. It was a broad relief rally (S&P +3.19%, Nasdaq 100 +4.39%, VIX 20.4), and the 28.7% cash lagged it.
- No exit was hit.
- SPY closed 2.2% below its 200-day, so the re-add rule didn't trigger.
- The NXPI add alert (270) fired, but its condition is XLK back above its 50-day, and XLK closed at 165.48 against a 50-day of 171.94.
- Note 56 was added, and alert 21 (XLK closes above its 50-day).

**Account check:** `sim.py status` answers `"ok": true`, with 22 transactions and none new this session. `sim.py save` wrote 22 transactions, 21 alerts and 56 notes.

**Re-checks from r040:**
- **Passed:**
  - B-066: the index gauges match `/api/history` closes.
  - B-252: the Alerts page grouping and wrapping, at 1400 px and 390 px.
- **Partly passed:** B-249. The news list was on topic, but the brief's top 5 repeated one story. It was fixed again this round.
- **Not testable:** B-248, because no holding went ex-dividend. SPY's estimated ex-date is 12-18.

## Triage

- New items:
  - B-254: a passed earnings date with no result was listed as recent (PAYX).
  - B-255: NVDA fundamentals had silent nulls.
  - B-256: a fired alert can't show its stated condition. This is a feature, left open.
- The WTI gauge showing only the overnight move after the close was merged into B-016.
- New evidence was added to B-168 (cash isn't counted) and B-212 (the cold build).

## Shipped

- **B-254: an earnings date that passed with no result stays upcoming, flagged "awaiting" (7831ed4).**
  - This applies to `/api/events`, the brief, the Events card, `/api/earnings` `next`, the CLI and the holdings' next report.
  - It counts as reported once a Finnhub or Yahoo EPS actual arrives. Symbols that are awaiting a result refresh every 2 hours.
  - Live: PAYX 12-17 is under `upcoming` with `status: "awaiting"`.
  - One existing test (B-208's) now gives its past earnings row an actual, so it still tests what it was written for.
- **B-255: fundamentals fill the 50-day, 200-day and forward EPS/P/E from Argus's own data, report empty sources, and read NVDA's SEC capex (f110cb8).**
  - Yahoo's empty summary is now an error, not a set of silent nulls.
  - NVDA's capex tag (`PaymentsToAcquireProductiveAssets`) was added, so its FCF TTM ($148.7B, margin 41.1%) now comes from SEC.
  - Live, from the fallbacks: NVDA forward P/E 8.29, SMA50 175.92, SMA200 199.14.
- **B-249 (reopened again): the brief's market news holds at most two items per story and includes the session's wrap (fcc4838).**
  - It picks only from the current `/api/market-news` list, after the close before the last session, and drops stale futures previews.
  - Wrap headlines ("stocks soared", "rally", "sell-off") get the index-move score.
  - Live: 2 oil items, the "stocks soared" wrap, an S&P item and Micron.
  - One existing brief test was rewritten with relative timestamps and distinct topics, because its fixed dates and identical headlines conflict with the new rules.

Blocked: none. `uv run pytest -q`: 573 passed.

## Re-check next round

- **B-254:** PAYX should move to `recent` with its actual once it reports (last year's Q2 report was 12-19). No other symbol should show as "awaiting" by mistake.
- **B-255:** NVDA's fundamentals should be complete, `market_cap` should follow the current price, and `errors` should name a source whenever a field is null.
- **B-249:** check on a different day's news that the story grouping doesn't merge two unrelated stories or split one.
- **B-248:** SPY's ex-dividend (est. 12-18).

## For a human

- **B-168 (no cash balance):** still reported every round. The Dashboard showed −0.26% vs SPY while the account is about 0.5 pp behind. It needs a decision on how a cash/deposit concept applies to the sim account.
- **B-016 (futures gauges after the close):** WTI and gold showing only the overnight move after the close has been reported in more than 10 rounds. It is the next candidate for a pick.
- **Earlier tests changed:** two of this round's programmer commits changed an earlier test's fixtures to match new rules (7831ed4 in `tests/test_p2.py`, fcc4838 in the brief market-news test). The assertions' intent was kept, but a reviewer may want to look.
