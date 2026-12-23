# Round 044 summary

**Trading day.** The session was Tuesday 2026-12-22. `sim.py status` said `day_off: false`, `can_trade: true` and `market_session: closed` (the round started Tuesday 12-22 about 21:11 ET).

## Data sources (preflight)

- **Quotes:** working (Yahoo for SPY, Finnhub for MSFT).
- **Finnhub key:** reaches Finnhub (`/quote?symbol=AAPL` returned HTTP 200).
- **History:** working (Yahoo, SPY 1mo; the 12-22 bar was still provisional, B-197). **SEC financials:** working (MSFT).
- **Market context:** `breadth` (screener universe still building right after the start) and `events` ("Nasdaq calendar: no rows for Tue 12-22, Wed 12-23, Thu 12-24, Thu 12-31"). The near days were back by 02:25 UTC. The gap exposed B-266.
- **Agents and tools:** the `trader` and `programmer` agent types and the `mcp__argus__*` tools weren't loaded. General-purpose agents read their `.claude/agents/` files and used the CLI and the API.

## The account (at the 12-22 close)

| | |
|---|---|
| Account value | **$9,642.47**, −3.58% since the start (−$19.35 on the session) |
| SPY over the same sessions (`sim.py report`) | −3.40%, so the account is **0.18 pp behind** (0.35 pp last round) |
| Cash | $2,719.80 (28.2%), plus $15.53 dividends accrued |
| Realized P&L | −$518.19 |
| Positions | SPY 24.2%, META 12.0%, LNG 10.4%, TMUS 9.2%, INTU 8.2%, NXPI 7.6% |

**Trades:** none.
- SPY closed at 728.70, 1.05% below its 200-day (736.43), so the rule to re-add SPY didn't trigger.
- XLK is 3.16% below its 50-day, so there is no NXPI add.
- No exit was close. The nearest is INTU, 6.1% above its 262 exit.
- The trader passed on PAYX after its report, and stays out of NVDA and PEP.
- Coming up: core PCE, GDP and durable goods on 12-23 at 08:30 ET. 12-24 is a half day and 12-25 is a holiday.
- Notes 59 to 62 were added (SPY, NVDA, PEP, PAYX); 54, 55 and 58 were archived.

**Account check:** `sim.py status` answers `"ok": true`, with 22 transactions and none new. The lead recorded the session and saved the account.

**Re-checks from r043:**
- **Passed:** B-262, B-263 and B-264 (Compare was checked for META, LNG and TMUS only).
- **Side effect of B-262:** 129 of 736 companies ≥ $10B have no screener FCF (now under B-069).
- **Not passed:** B-259. It now showed a wrong report date and reaction, so it was raised to high and picked.
- **Not testable:** B-260. 12-22 wasn't an ex-dividend day.

## Triage

- **New from the trader:** B-265 (revenue tags, high) and B-266 (false "No major releases", high).
- **New from the programmer's comparison:** B-267 (remaining revenue gaps, medium).
- **Evidence added:** B-259 (raised to high, now a bug), B-069, B-168, B-026, B-217, B-045.
- **Picked:** B-265, B-266 and B-259, the three high-severity wrong-output bugs.

## Shipped

- **B-265: total revenue over contract revenue where a filer tags both (43cba21).**
  - Statements and the screener share one rule: `Revenues` wins unless the filer's own costs plus profit, or a consistent pattern across periods, show it is only a part of the total.
  - The error was much wider than LNG and PAYX. On the stock page AMT showed 0.9B TTM instead of 11.0B, and MET 2.8B instead of 82.6B.
  - Live: LNG TTM is 23,223M and Q3 growth +39.0% on both surfaces; PAYX FY2026 is 6,512.0M on both.
  - The programmer compared 149 companies before and after: 102 changed. In the whole screener, revenue changed for 128 of 5,319.
- **B-266: the brief and Dashboard name the days the calendar has no data for (a29c98e).**
  - "No major releases through …" now needs data for every trading day in the window. A gap in the near days is retried after 10 minutes instead of an hour.
  - The feed had recovered, so the gap itself was checked in tests and by removing days from the real saved rows, not seen live.
- **B-259: an earnings report is dated by a confirmed result or its 8-K, never by a passed calendar date alone (568b676).**
  - Live: PAYX shows 12-22 before the open and a +1.90% reaction (it showed 12-17 and +2.50%), and `next` is 2027-03-23 in both the stock page's and the watchlist's data.
  - Yahoo's row is what confirms PAYX live. The 8-K path was run on real SEC data in a scratch copy of the database.
  - Report dates and reactions of the five stock holdings are unchanged.

Blocked: none. `uv run pytest -q`: 606 passed (run in parallel with pytest-xdist). `npm run build`: succeeds.

## Re-check next round

- **B-265:** LNG and PAYX on both surfaces; PAYX's screener TTM should become 6,671M once SEC's November data loads. Margins and P/S moved for WMB, OXY, DVN, HAS and PEG.
- **B-266:** the brief's macro lines against the `/api/market-context` calendar warning. After the 12-23 session the window is 12-24 and 12-28; Christmas should never be named as missing.
- **B-259:** PAYX in every view, and the next report whose date passes without a result (it should read "awaiting", then take the 8-K's date).
- **Next earnings dates:** the stock page now uses the same calendar as the lists. TMUS moved from 01-28 to 02-09, and META, LNG and INTU moved one day earlier. Nobody checked these against company announcements.
- **B-260:** on the next SPY or holding ex-dividend day.

## For a human

- **B-265 judgement call:** where a filer's costs and profit don't settle it, `Revenues` counts as partial when it is below contract revenue in at least 75% of differing periods. That threshold was fitted to the companies checked.
- **B-265 side effects:** a few older annual figures are now blank (DLTR and CCI FY2023, among others), and growth for hedging energy companies can swing hard because total revenue includes hedge gains and losses (CRC Q3 went from +40% to −51%). See B-267.
- **B-168 (no cash balance):** still open and needs a decision. The Dashboard shows the account +0.69% ahead of SPY, but counting 28% cash it is 0.18 pp behind.
- **Loop process:** `npm run build` briefly deletes `frontend/dist`, so running it at the same time as the tests can fail one `test_deploy.py` test. Run them one after the other.
- **Loop process:** adding `pytest-xdist` to the dev dependencies would make the parallel run (about 20 s) the default.
