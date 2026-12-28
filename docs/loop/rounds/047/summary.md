# Round 047 summary

**Day off.** The last completed session is Thursday 2026-12-24, which round 046 traded and recorded; 12-25 was a holiday. `sim.py status` said `day_off: true`, `can_trade: false` and `market_session: closed` (the round started Sunday 12-27 about 21:11 ET). The next session is Monday 12-28.

## Data sources (preflight)

- **Quotes:** working (Yahoo for SPY, Finnhub for MSFT). The extended-hours Yahoo batch printed one `'quoteResponse'` warning.
- **Finnhub key:** reaches Finnhub (`/quote?symbol=AAPL` returned HTTP 200).
- **History:** working (Yahoo, SPY 1mo). **SEC financials:** working (MSFT).
- **Market context:** only `breadth` was missing, while the screener universe was building (about 14 minutes). No errors at the end of the round.
- **Agents and tools:** the `trader` and `programmer` agent types and the `mcp__argus__*` tools weren't loaded. General-purpose agents read their `.claude/agents/` files and used the CLI and the API.

## The account (at the 12-24 close, unchanged)

| | |
|---|---|
| Account value | **$9,746.19**, −2.54% since the start |
| SPY over the same sessions (`sim.py report`) | −1.87%, so the account is **0.67 pp behind** |
| Cash | $1,269.85 (13.0%), plus $15.53 dividends accrued |
| Realized P&L | −$518.19 |
| Positions | SPY 39.2%, META 11.9%, LNG 10.4%, TMUS 9.3%, INTU 8.3%, NXPI 7.6% |

**Trades:** none (day off).

**The trader's review:**
- The five stocks held are up $244; the three sold (NVDA, ADBE, XLV) cost $357.
- Selling SPY on weakness and buying it back higher cost about $93, or 0.93 pp. That is more than the whole gap to SPY.
- All theses hold. INTU is the weakest: it is sold on a close below 262 or if next-year EPS falls below 25.
- No holding reports in the next two weeks. INTU goes ex-dividend on 01-08.

**Plan for Monday 12-28:** do nothing by default.
- If SPY closes below 725, trim it toward 25% only if under half of the 500 largest stocks are above their 50-day average; otherwise wait for a second close below 725.
- Add to NXPI if it closes above 270 and XLK is above its 50-day. Review XLV if it closes above its 50-day.

**Account check:** `sim.py status` answers `"ok": true`, with 23 transactions and none new; in the saved file only the save time changed. Every fill matches the mid of its daily bar except the two known cases where the quote's range differed from the bar (SPY 11-13 and NXPI 12-11, B-169).

**Re-checks from r046:**
- **B-274:** works for MU, ORCL, ACN, PAYX and COST; ACN now fails "growth ≥ 5%".
- **B-276:** NXPI's data is complete. No Yahoo failure happened, so the error path is still untested live.
- **B-279:** not due until January. **B-260:** not testable; no ex-dividend day.

## Triage

- **New from the trader:** B-286 and B-287 (high), B-288 and B-292 (medium), B-289, B-290 and B-291 (low).
- **New from the programmer:** B-295 (medium), B-293 and B-294 (low).
- **Reopened:** B-249 (the brief's market news missed the Christmas Eve wrap and the chip export bill).
- **Evidence added:** B-168, B-243, B-282.
- **Picked:** B-286, B-287 and B-282 (due before 1 January).

## Shipped

- **B-286: Compare's chart and table use the same base dates (58effad).**
  - The chart counted days back from today, the table calendar months back from the last session. META over 3 months read +3.0% in one and −5.2% in the other.
  - Live, all 35 chart/table pairs match (five symbols, seven periods).
- **B-287: the VIX shows its real move (3af4432).**
  - Yahoo gave the session's own close as the previous close, so a 5.5% fall read 0.00%. Markets, the brief, quotes and the ^VIX page now show −0.86 (−5.48%).
  - The other index gauges and all 11 sectors are unchanged; oil, gold, USD/JPY and bitcoin only moved with live prices.
  - If the VIX really closes flat one day and Yahoo repeats this error the next, the gauge would still show 0%.
- **B-282: companies keep their last balance sheet in the screener (940e23f).**
  - When a company has nothing in the last four quarters, its newest older balance sheet is used, up to 465 days old, and tagged as stale. It gets no TTM figures.
  - In a build simulated for 2027-01-04, 413 more companies have a P/B than with the old code, and none lost a ratio.
  - Today's build already changes: 421 of 5,319 rows, mostly foreign companies that report yearly (PDD, NTES, C, SE), now have ratios and a stale tag.
  - 14 more SEC requests per build.

Blocked: none. `uv run --with pytest-xdist pytest -q -n 4` (the full suite, run in parallel): 669 passed. `npm run build`: succeeds.

## Re-check next round

- **B-287:** the VIX change on Markets, in the brief and in quotes after Monday's close; it should be measured from 14.82.
- **B-286:** Compare's chart against its table; if possible during an open session, which couldn't be checked live.
- **B-282:** ROE and P/B screens now include yearly reporters with a "Q4 2025" tag; say whether old balance sheets get in the way. After 1 January, check NEE, PLD and DUK.
- **B-279:** on the first round after 1 January, the Screener page should say "FY2025–26" with about 5,300 companies, and breadth should count 500 stocks.
- **B-276:** if an analyst gap appears, `errors.analyst` should name it.

## For a human

- **META's split and `sim.py`:** headlines say META splits 2-for-1 in January; Argus has no date and can't confirm it. `scripts/sim.py` doesn't handle splits, so on that day the account could show a false loss of about half its META position (11.9% of the account). The loop may not edit `sim.py`, so this needs a person before the split (B-243).
- **`main` before 1 January:** any Argus running `main` still has the January screener problems until this branch, or at least 97896e9, 725f647 and 940e23f, is merged.
- **B-168 (no cash balance):** still needs a decision. The Dashboard shows the account 0.62 pp ahead of SPY; counting cash it is 0.67 pp behind.
- **Loop process:** adding `pytest-xdist` to the dev dependencies would make the parallel test run the default.
