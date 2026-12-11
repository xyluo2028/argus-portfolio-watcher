# Round 036 summary

**Trading day.** The session was Thursday 2026-12-10 (CPI day). `sim.py status` said `day_off: false`, `can_trade: true` and `market_session: closed`.

## Data sources (preflight)

- **Quotes:** working. SPY and MSFT came from Yahoo.
  - The Finnhub key reaches Finnhub: `/quote?symbol=AAPL` returned a quote.
- **History:** working (Yahoo, SPY 1mo).
- **SEC financials:** working (MSFT).
- **Market context:** two errors.
  - `breadth`: the screener universe was building after the restart (B-212).
  - `events`: "Nasdaq calendar: no rows for Thu 12-31". This is a holiday-week edge day, filed under B-217.
- **Agents and tools:** the `trader` and `programmer` agent types and the `mcp__argus__*` tools weren't loaded. General-purpose agents read their `.claude/agents/` files and used the CLI and the API instead.

## The account (at the 12-10 close)

| | |
|---|---|
| Account value | **$9,391.12**, −6.09% since the start (−$145.21 on the session) |
| SPY over the same sessions (`sim.py`) | −6.74%, so the account is **0.65 pp ahead**. It was 0.71 pp behind last round. |
| Cash | $1,759.93 (18.7%), plus $7.22 dividends accrued |
| Realized P&L | −$431.04 |
| Positions | SPY 29.6%, XLV 12.1%, LNG 11.0%, META 10.9%, TMUS 9.0%, INTU 8.5% |

**Trades: none.**
- CPI came in at consensus on every line. Even so, the S&P fell 2.9%, VIX reached 26.2 and fear & greed read 4.5. The causes cited were the hawkish dot plot, AI-credit worries and the shutdown deadline on 12-11.
- SPY closed at 703.50. That is between the trader's 700 trim line and its 735 re-add line, so neither rule fired.
- No holding hit its exit level.
- NXPI, first in line for the cash, fell 4.1% plus 3.7% after hours, so the trader is waiting.
- PEP's alert fired, but the trader's condition for buying isn't met.
- Notes 38–41 were added (SPY plan, NXPI, PEP, META).

**Account check:**
- `sim.py status` answers `"ok": true`.
- 19 transactions, unchanged, so there were no new fills to check.
- `sim.py save` wrote 19 transactions, 15 alerts and 41 notes.

**Re-checks from r035:**
- **B-012 passed** at 1280 and 390 px.
- **B-239 passed in part:** nothing is unclassified any more and SEC holdings load for SPY, XLV, XLK and VOO. But only the first 100 N-PORT rows got a ticker, filed as B-241 and shipped this round.
- **B-038 passed in part:** the Fed line is right, but the CPI print vanished once it was out. Filed as B-242 and shipped this round.

## Shipped

- **B-241: SEC N-PORT holdings got tickers for only the first 100 rows (d927d0c).**
  - Tickers OpenFIGI already returned are cached and now apply to every line.
  - Remaining USD lines are matched by issuer name against SEC's company-tickers file, which is already cached, so there are no extra requests per row.
  - `us_listed` is `null` when no lookup was tried.
  - `/exposure` now looks through each fund's full N-PORT and returns a new `lookthrough` list giving each fund's source, filing date and `unmatched_pct`. The Analysis footnote is rewritten to match.
  - Live: SPY has a ticker on 496 of 499 rows and VOO on 493 of 499. INTU is $3.17 via ETFs and TMUS $3.31 (both were $0).
  - Via-ETF amounts now come from the 2026-09-30 filing, so large names moved slightly: LLY went from $239 to $211.
- **B-242: the brief's macro section dropped a session's releases once they printed (b238b45).**
  - A new `released` list holds major prints from the last two sessions, each with actual vs consensus and an in line / above / below / mixed word.
  - When nothing major is due in the next two sessions, the brief says "No major releases through …".
  - Live: "Core CPI 12-10: 0.2% (cons 0.2%) · 2.9% (cons 2.9%): in line; CPI 12-10: … in line; Initial Jobless Claims 12-10: 193K (cons 192K): above" and "No major releases through Mon 12-14".
- **B-181: event `held` meant two different things (6e310d0).**
  - `held` now always means a current position.
  - A new `entitled` flag on dividend rows means shares were held going into the ex-date, and the row's amount follows it.
  - Live:
    - sold NVDA's 12-23 payment: `held: false, entitled: true`, 1.07;
    - LNG's 11-17 payment: `held: true, entitled: false`, 0.

Nothing was blocked. Tests: 540 pass, and `npm run build` passes.

**Backlog changes:**
- **New items:** B-241 (done), B-242 (done) and B-243, announced stock splits (META 2-for-1 in January), still open.
- **Evidence added:** B-179 (mid fill vs close on −3% days), B-181, B-212 (the build may start on first request), B-217 and B-230.

## For the trader to re-check next round

- **B-241:**
  - INTU and TMUS should show via SPY on Analysis, with the new footnote.
  - SPY's holdings should have about 496 rows with a ticker.
  - Known misses: Hartford, Falcon Topco, Warner Bros Discovery, Kenvue and Paramount Skydance.
- **B-242:**
  - The 12-11 morning brief should still list the 12-10 prints.
  - A later brief should drop them. 12-15 PPI should then appear under "Next".
- **B-181:** NVDA's payment keeps its amount without a "not owed" tag. LNG's 11-17 payment should show as not owed.
- **Phone width:** check the Dashboard's Coming up at phone width. The programmer saw the amount column's right edge cut off.

## For a human

- **B-243, META split in January:** `scripts/sim.py` has no split handling. On the ex-date META (10.9% of the account) would be valued at the post-split close times the pre-split quantity, so the account would show a drop of about $500 that didn't happen. `sim.py` is off-limits to the loop, so a human needs to add split adjustment (qty × ratio, avg cost ÷ ratio) before January.
- **Screenshots and browser tests:** `scripts/screenshot.py` worked only with `PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers` and `uvx --from playwright==1.63.0`, which matches the installed chromium-1243. The same setting may unblock `frontend/tests/mobile.spec.ts` (see r035).
- **B-168 (no cash line in Argus)** is still open. Argus's performance card reads −6.31% vs SPY −6.53%, while `sim.py` reads −6.09% vs −6.74%.
- **`scripts/sim.py` items still waiting:** B-179, B-213, B-223, B-232, and now the split handling above.
- **Hook noise:** the stop hook asked for commits while programmers were using the tree. The lead committed only at wrap-up, as the procedure says.
