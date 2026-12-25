# Round 046 summary

**Trading day.** The session was Thursday 2026-12-24, a half day. `sim.py status` said `day_off: false`, `can_trade: true` and `market_session: closed` (the round started Thursday 12-24 about 21:11 ET). The next session is Monday 12-28.

## Data sources (preflight)

- **Quotes:** working (Yahoo for SPY, Finnhub for MSFT).
- **Finnhub key:** reaches Finnhub (`/quote?symbol=AAPL` returned HTTP 200).
- **History:** working (Yahoo, SPY 1mo; the 12-24 bar was still provisional, B-197). **SEC financials:** working (MSFT).
- **Market context:** `breadth` (screener universe building, about 14 minutes) and `events` ("Nasdaq calendar: no rows for Thu 12-31"; by the end of the round 12-30 was also missing from the latest answer, and Argus showed the rows it had saved).
- **Agents and tools:** the `trader` and `programmer` agent types and the `mcp__argus__*` tools weren't loaded. General-purpose agents read their `.claude/agents/` files and used the CLI and the API.

## The account (at the 12-24 close)

| | |
|---|---|
| Account value | **$9,746.19**, −2.54% since the start (+$76.53, +0.79% on the session) |
| SPY over the same sessions (`sim.py report`) | −1.87%, so the account is **0.67 pp behind** (0.66 pp last round) |
| Cash | $1,269.85 (13.0%), plus $15.53 dividends accrued |
| Realized P&L | −$518.19 |
| Positions | SPY 39.2%, META 11.9%, LNG 10.4%, TMUS 9.3%, INTU 8.3%, NXPI 7.6% |

**Trades:** bought 1.9637 SPY at 738.375 ($1,449.95).
- The trader's standing rule triggered: SPY closed at 740.23, above its 200-day average (737.04) for the first time since 12-03. It is also above its 50-day (738.61), and 57.6% of the 500 largest stocks are above theirs (52.2% on 12-23).
- The trader plans to trim SPY to about 25% if it closes below 725 (alert 22).
- NXPI closed at 267.52, under its 270 add level. XLV is 0.30% below its re-entry level. No exit was close.
- LNG's thesis was re-read against the corrected earnings, which miss in three of the last four reports. The trader holds at about 10% and won't add.

**Account check:** `sim.py status` answers `"ok": true`, with 23 transactions. The one new fill is at the session's mid price: (740.47 + 736.28) / 2. The lead recorded the session and saved the account.

**Re-checks from r045:**
- **B-268:** works for LNG and UTHR.
- **B-269:** works for LNG on the stock page, holdings and watchlist, and for WMB Q2 and TRGP Q1 in the API.
- **B-270:** works on a cold build. COST, KR, AZO and URI pass a TTM filter, and `excluded_no_ttm` on the trader's screen went from 19 to 18.
- **B-260:** not testable; no ex-dividend day.

## Triage

- **Confirmed and raised to high:** B-274.
- **New from the trader:** B-276 (medium), B-277 and B-278 (low).
- **New from the programmer:** B-279 (high), B-282 and B-285 (medium), B-280, B-281, B-283 and B-284 (low).
- **Evidence added:** B-026, B-168, B-271, B-275.
- **Picked:** B-274, B-275 and B-276 at first. While fixing B-274 the programmer found B-279, which would have hit on 1 January, so it took B-275's place. No work was done on B-275 and it is open again.

## Shipped

- **B-274: the screener reads the current calendar quarter (97896e9).**
  - Companies with a November quarter end stayed a quarter behind until January. Ten moved on a quarter: MU, ORCL, ACN, PAYX, GIS, KMX, BB, WGO, SCHL and SMIO. COST and AZO now use their November balance sheets.
  - Live, TTM revenue and quarter ends for MU, ORCL, ACN and PAYX match the stock page.
- **B-279: the screener keeps its companies in January (725f647).**
  - A build simulated for 2027-01-04 on current SEC data gave 501 companies instead of 5,319, without META or ORCL, and distorted breadth and fear & greed. It now gives 5,323.
  - Each company stays on its previous fiscal year until its next annual report is in, for at most 465 days after that year's end.
  - Today's build is unchanged in all 5,319 rows.
- **B-276: a partly empty Yahoo analyst answer is reported as an error (49cddea).**
  - It is no longer kept for 6 hours, and `refresh=true` always asks Yahoo again.
  - Tested with faked failures; no real Yahoo failure has been seen on the new code.

Blocked: none. `uv run --with pytest-xdist pytest -q -n 4` (the full suite, run in parallel): 660 passed. `npm run build`: succeeds.

## Re-check next round

- **B-274:** MU, ORCL, ACN and PAYX in the screener against the stock page. ACN should now fail a "growth ≥ 5%" screen. COST's ROE TTM went from 27% to 41% with its November balance sheet.
- **B-276:** NXPI's Estimates tab and rating history. If a gap returns, `errors.analyst` should name it and it should clear within about 2 minutes.
- **B-279:** on the first round after 1 January, the Screener page should say "FY2025–26" with about 5,300 companies, and breadth should count 500 stocks.
- **B-260:** on the next SPY or holding ex-dividend day.

## For a human

- **B-282 has a date on it:** from 1 January about 70 companies (NEE, DUK, SO, PLD, EXC and others) lose their balance-sheet ratios in the screener, along with the tag that says their data is stale. The next rounds before then should pick it up.
- **B-279 on `main`:** any Argus running `main` still has the January problem until this branch, or at least 97896e9 and 725f647, is merged.
- **B-279 in February:** the mix of companies that have and haven't filed was tested with made-up reports, so real filings are the first true test.
- **B-168 (no cash balance):** still open and needs a decision. The Dashboard shows the account 0.62 pp ahead of SPY, but counting cash it is 0.67 pp behind.
- **Loop process:** adding `pytest-xdist` to the dev dependencies would make the parallel test run (about 25 s, against 60 s) the default. The tests and the frontend build shouldn't run at the same time: the build deletes `frontend/dist` while a test needs it.
