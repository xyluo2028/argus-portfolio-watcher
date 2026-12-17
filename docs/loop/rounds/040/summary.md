# Round 040 summary

**Trading day.** The session was Wednesday 2026-12-16. `sim.py status` said `day_off: false`, `can_trade: true` and `market_session: closed`.

## Data sources (preflight)

- **Quotes:** working. SPY and MSFT came from Yahoo, with post-market prices.
  - The Finnhub key reaches Finnhub: `/quote?symbol=AAPL` returned a quote.
- **History:** working (Yahoo, SPY 1mo).
- **SEC financials:** working (MSFT).
- **Market context:** two known errors.
  - `breadth`: the screener universe was still building after the restart (B-212). The cold build took about 10.7 minutes.
  - `events`: "Nasdaq calendar: no rows for Thu 12-31" (B-217).
- **Agents and tools:** the `trader` and `programmer` agent types and the `mcp__argus__*` tools weren't loaded. General-purpose agents read their `.claude/agents/` files and used the CLI and the API instead.

## The account (at the 12-16 close)

| | |
|---|---|
| Account value | **$9,275.52**, −7.24% since the start (+$57.76 on the session) |
| SPY over the same sessions (`sim.py`) | −7.72%, so the account is **0.48 pp ahead**. It was 0.90 pp ahead last round. |
| Cash | $2,719.80 (29.3%), plus $8.05 dividends accrued |
| Realized P&L | −$518.19 |
| Positions | SPY 24.0%, META 11.5%, LNG 10.5%, TMUS 8.7%, INTU 8.3%, NXPI 7.5% |

**Trades:** none, on a tech-led relief day (S&P +1.17%, Nasdaq 100 +2.04%).
- Fear & greed read 10.7 and only 2 of 11 sectors are above their 50-day.
- SPY is still 5.3% below its 200-day (735.48), so the re-add rule hasn't triggered. No exit was hit (TMUS 2.7% and INTU 3.0% above theirs).
- The usual screen returned the same 11 names; PEP (estimate cuts), NVDA (overhang) and PAYX (reports 12-17) stay out.
- Notes 53–55 added; alerts unchanged.

**Account check:** `sim.py status` answers `"ok": true`, with 22 transactions and none new this session. `sim.py save` wrote 22 transactions, 20 alerts and 55 notes.

**Re-checks from r039:**
- **Passed:** B-250 (distance to each alert level; two levels checked by hand), B-112 (contradictory revision counts flagged for PAYX, PEP, UTHR).
- **Partly passed:** B-249 (market news). Reopened and fixed again this round.
- **Not testable:** B-248, because no holding went ex-dividend.

## Shipped

- **B-066 (reopened): Markets 1D for indexes used a stale previous close (42455c3).**
  - Yahoo's quote `prev_close` for ^GSPC, ^RUT and ^VIX was the 12-14 close and overwrote Argus's own 12-15 bar, so the S&P gauge showed −0.15% on a +1.17% day.
  - For indexes and ETFs, a quote previous close that matches an older bar is now ignored in favour of the last session's bar; futures, FX and crypto keep the r004 quote anchoring.
  - Live: S&P +1.17%, Russell 2000 +0.82%, VIX −6.42%; sparklines include 12-15. 1 test.
- **B-249 (reopened): market news drops context-only matches; the brief ranks by relevance (8f69635).**
  - "shares", "bonds", "IPO" etc. alone no longer keep an item that has an off-topic marker (lifestyle, celebrity/ethics, non-US places).
  - The brief's top 5 is ranked by score (index moves, oil/Fed/rates/inflation terms, held names and their sectors; Cramer-style opinion pieces lower), then recency. `/api/market-news` stays newest first.
  - Live: the guilt-traps, Dr. Oz and Carlsberg items are gone; the brief now carries two oil/tanker items. Tests added.
- **B-252: Alerts page groups and wraps rules (493aac5).**
  - Active rules first (nearest level first), turned-off rules in a collapsed, dimmed group; rule text, notes and the last-close line wrap at 1400 px and 390 px; the header says moving-average alerts fire once per crossing.
  - Checked with screenshots at both widths, light and dark. A frontend unit test was added.

Blocked: none. `uv run pytest -q`: 565 passed.

## Re-check next round

- B-066: the S&P, Russell 2000 and VIX gauges match `/api/history` daily closes.
- B-249: the brief's market news; it may show two wraps of the same index move.
- B-252: the turned-off group on the Alerts page and on a stock page's Alerts card, at desktop and phone width.
- B-248 when a holding goes ex-dividend.

## For a human

- The programmer's Playwright phone-width test (`frontend/tests/mobile.spec.ts`) can't run in this environment: npm Playwright's Chromium isn't installed. A pre-installed Chromium exists at `/opt/pw-browsers/chromium`; a human could point the test config at it.
- B-168 (no cash balance in Argus) keeps being reported every round (the Dashboard showed −0.16% vs SPY while the account is ahead). It needs a human decision on how a cash/deposit concept applies to the sim account.
