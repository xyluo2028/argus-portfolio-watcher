# Round 025 summary

**Trading day.** The session was Wednesday 2026-11-25. The round ran on Thanksgiving (2026-11-26) with the market closed, so `market_session` was `closed` and `can_trade` true.

## Data sources (preflight)

- **Quotes:** working, from Yahoo. The Finnhub key reaches Finnhub: `/quote?symbol=AAPL` returned a quote.
- **History:** working (Yahoo, SPY 1mo).
- **SEC financials:** working (MSFT).
- **Market context:** the only error was `breadth`, which waited for the screener universe (B-027, shipped this round).
- **Agents and tools:** as in r017–r024, the `trader` and `programmer` agent types and the `mcp__argus__*` tools weren't loaded. General-purpose agents read their `.claude/agents/` files and used the CLI and the API instead.

## The account (at the 11-25 close)

| | |
|---|---|
| Account value | **$9,444.71**, −5.55% since the start |
| SPY over the same sessions (`sim.py`, close to close) | −4.99% (account 0.56 pp behind) |
| SPY from the trader's 11-13 fill | −4.78% (`/performance` excess −0.78 pp) |
| Session change | −$6.54 (−0.07%); SPY −0.29% |
| Cash | $625.63 (6.6%), plus $5.36 TMUS dividend accrued |
| Realized P&L | −$203.49 |
| Positions | 8: SPY 23.9%, XLV 12.4%, ADBE 12.3%, LNG 10.3%, META 10.2%, TMUS 9.3%, INTU 8.2%, NVDA 6.7% |

**No trades.**
- **NVDA:** it traded down to 141.17 intraday but closed at 149.30, above the trader's close-based exit at 145. The add condition (hold above 156.93 through PCE) failed. Note 15 now says to sell everything on a close below 145.
- **Other entry triggers:** none were met. SPY is below 733 and INTU below 300.
- **Screen candidates:** PEP, MLM and SCCO were rejected. PEP and RCL went on the `candidates` watchlist, and alert 11 is PEP ≤ 135.
- **Cash:** kept in extreme fear (fear & greed 2.2) ahead of payrolls.

**Account check:**
- `sim.py status` answers `"ok": true`.
- There are still 11 transactions and no new ones. Earlier fills were checked in earlier rounds.

**Re-checks from r024:**
- **B-047 / B-195:** work. RCMT P/E is 13.9, HLIT has no P/E, and P/E below 1 is down to 37 rows. LYV, COHR and BILL rightly lost their full-year P/E.
- **B-198:** works. Note 15 and alert 11 are `created_by: "api"`.
- **B-027:** the universe was still unbuilt (fixed this round).

## Shipped

- **B-199: BYND's reverse split mixed EPS bases (549f7f7).**
  - Diluted EPS now goes on the newest filing's share basis, detected from repeated share counts and confirmed by an EPS move, before quarters are derived or summed.
  - The derived fiscal Q4 is weighted by share counts, and a basis that can't be determined gives null.
  - BYND EPS TTM went from +68.26 to −16.80 and its P/E from 0.065 to null. The EPS TTM of SOW GOOD and BRC also turned negative.
  - The 124% net margin stays: it comes from a real $548.7M debt-restructuring gain (noted under B-196).
  - The screener's EPS TTM for BYND is not fixed yet; that is the new item B-202.
- **B-200: screener net income now follows the sign of diluted EPS (cae6c2d).**
  - A profit against a loss per share becomes EPS × diluted shares. This covers NCI accretion, preferred dividends and convertible adjustments. Margin, ROE, ROA and growth follow the corrected figure.
  - LYV went from +$496M to −$55.6M (ROE 108.6% → −12.2%), COHR from +$49.4M to −$80.5M, and BILL from +$23.8M to −$7.3M.
  - 77 rows changed, and rows whose full-year net income and EPS disagree in sign fell from 63 to 0.
  - 177 rows still have opposite signs on TTM figures; that is the new item B-203.
- **B-027: the screener universe builds at startup (ac7276c).**
  - At startup Argus now loads a fresh cached universe or starts the shared screener job right away, before the 60 s warm-up. A screen run during that build reuses it.
  - On a cold start `building:true` appeared within 5 s, and the build finished with 5342 companies. Market context then had `errors:{}` without anyone running a screen.

Nothing was blocked. Tests: 476 pass, and `npm run build` passes.

**Backlog changes:**
- New items: B-199 (done), B-200 (done), B-201 (ux: an unknown URL renders a blank page), B-202 (screener EPS TTM across a reverse split) and B-203 (screener TTM net income and EPS disagree in sign on 177 rows).
- Evidence added to B-059 (off-topic NVDA news), B-170 (no close-below alert; the trader asked again) and B-196 (BYND's one-off gain).

## For the trader to re-check next round

- **B-199:** BYND should show EPS TTM −16.80 with no P/E. Also look at the EPS of NVDA, INTU, BRC and SOW GOOD.
- **B-200:** LYV, COHR and BILL should fail net-margin > 0 and ROE > 0 screens. COHR and BILL may still pass an ROE TTM screen, which is correct because their TTM EPS is positive.
- **B-027:** right after a restart, `/api/screener` should show `building:true` or `built:true` without a screen, and breadth should have no error.

## For a human

- **B-179 (sim look-ahead and reversal days):** still open. The trader notes that on reversal days the mid sits far below the close: SPY 706.94 against a 716.70 close, META 589.39 against 609.89. The fix needs `scripts/sim.py`, which the loop may not edit.
- **The round ran on Thanksgiving.** That worked as intended: Wednesday's session was untraded. Friday 11-27 is a half day, and the next round should trade it normally.
