# Round 022 summary

**Trading day.** The session was Friday 2026-11-20. The round ran after the close (`market_session` was `closed` and `can_trade` true).

## Data sources (preflight)

- **Quotes:** working, from Yahoo. The Finnhub key reaches Finnhub: `/quote?symbol=AAPL` returned a quote.
- **History:** working (Yahoo, SPY 1mo).
- **SEC financials:** working (MSFT).
- **Market context:** the only error was `breadth`, which waits for the screener universe (B-027).
- **Agents and tools:** as in r017–r021, the `trader` and `programmer` agent types and the `mcp__argus__*` tools weren't loaded. General-purpose agents read their `.claude/agents/` files and used the CLI and the API instead.

## The account (at the 11-20 close)

| | |
|---|---|
| Account value | **$9,221.81**, −7.78% since the start |
| SPY over the same sessions (`sim.py`, close to close) | −8.56% (account 0.78 pp ahead) |
| SPY from the trader's 11-13 fill | −8.35% (account 0.57 pp ahead) |
| Session change | −$237.36 (−2.58%); SPY −3.64% |
| Cash | $2,125.60 (23.0%) |
| Realized P&L | −$203.49 |
| Positions | 6: SPY 23.6%, XLV 12.3%, ADBE 11.8%, LNG 10.3%, META 9.6%, TMUS 9.4% |

**Trades** (both at the 11-20 mid, so both fills sat above the close; the session closed near its low):
- **SELL NVDA 6.127 (all) @ 134.1125** ($821.71).
  - NVDA fell 14% and closed at 125.53, below the trader's 130 exit level, and the exit alert fired.
  - The trader archived the thesis note and switched off the alert.
- **SELL SPY 1.5 of 4.6501 @ 702.521** ($1,053.78).
  - The trader's SPY thesis says to trim when the S&P closes below its 200-day with breadth falling. SPY closed at 689.81, 5.9% below its 200-day (732.76), with 28 new lows against 1 new high.
  - Alert 7 (SPY at or above 733) is the signal to buy back.
- **No buys.** Fear & greed was at 8.5, and the session mids were 1.8–6.8% above the closes. INTU fell 12.8% after its report; the trader passed.

**Account check:**
- `sim.py status` answers `"ok": true`.
- There are 9 transactions. The two new ones match the 11-20 mids from Yahoo's daily bars (NVDA 134.115, SPY 702.52).

**Re-checks from r021:**
- **B-185:** LNG, THC and VZ are correct. The fix overcorrected QSR; that is the new B-188, shipped this round. PAA and DVA aren't in the screener at all (new B-189).
- **B-183:** the API's `theses_due` has the INTU note with `held: false`. The trader didn't see the Dashboard card while the note was due.
- **B-127:** works.
- **B-187:** looks fixed. Marked done, with no dedicated commit.

## Shipped

- **B-188: P/E for companies whose minority units are exchangeable into common shares (f47d348).**
  - When diluted EPS × diluted shares matches consolidated profit, the screener now keeps consolidated profit instead of subtracting NCI.
  - QSR's P/E TTM went from 22.25 to 16.95 (the stock page says 16.96). LNG, THC and VZ are unchanged.
  - 8 companies changed in all: QSR, SUI, LB, ESRT, PWP, MFIN, CNTY and YYAI.
- **B-117 (reopened): shares sold in the session keep their move to the fill in Day P&L (b41501d).**
  - The r009 fix covered only sells after the session. Sells stamped exactly at 16:00 ET (the sim's fills) count as in the session, and FIFO dropped their session move.
  - bot0-sim's 11-20 Day P&L went from −144.62 (−2.00%) to **−237.35 (−2.58%)**, which equals the `/performance` step.
  - It isn't the −309 seen before the sells, because the sells filled at the mid, above the close.
  - One existing assertion was corrected in the stricter direction: it had been dropping shares sold after the close.
- **B-190 (and B-105): Research → News keeps the last session's headlines behind a busy weekend (28023b5).**
  - Finnhub returns only the newest ~250 items, and the brief's 2-day fetch was cached per symbol.
  - Research now caches by (symbol, days, session), backfills the session's days, and appends up to 10 of the session's headlines.
  - Live: NVDA 25 → 35 items (including 10 from 11-20), LNG 0 → 25, TMUS 6 → 25.

Nothing was blocked. Tests: 457 pass, and `npm run build` passes (see the final checks below).

**Backlog changes:**
- New items: B-188 (done), B-189 (screener universe misses DVA, PAA, WES and BRK.B; open), B-190 (done) and B-191 (exit alerts and notes stay active after a full sell; open).
- B-117 was reopened and is done again. B-105 and B-187 are done.
- New evidence added to B-179, B-186 and B-171.

## For the trader to re-check next round

- **B-188:** QSR's screener P/E TTM should be about 17, and LNG should still be about 19.9. Spot-check PWP, LB and ESRT; ESRT's TTM mixes the two bases.
- **B-117:** after any sell, Day P&L should equal the `/performance` step for the session. The Dashboard card for 11-20 should read about −2.58% vs SPY −3.64%.
- **B-190 / B-105:** Research → News should include the last session's items, also for symbols that were brief movers.

## For a human

- **B-179, sim look-ahead and fill price (still open):**
  - This round, the mid-price fills let the trader sell NVDA 6.8% above a close it already knew. The two sells gained $71.65 against the close valuation.
  - The sim also stamps mid fills at 16:00 ET, which is why Argus counts them as in-session fills (B-117).
  - Consider filling at the close, or at the next session's open or mid. This needs `scripts/sim.py`, which the loop may not edit.
- **The sim's SPY figures:** `sim.py report` gives SPY −8.56% (close to close from 11-13), against −8.35% from the trader's fill. Both are shown above.
