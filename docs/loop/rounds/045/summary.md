# Round 045 summary

**Trading day.** The session was Wednesday 2026-12-23. `sim.py status` said `day_off: false`, `can_trade: true` and `market_session: closed` (the round started Wednesday 12-23 about 21:11 ET).

## Data sources (preflight)

- **Quotes:** working (Yahoo for SPY, Finnhub for MSFT). One Yahoo batch error ("no 'quoteResponse'") at 02:12 UTC cleared within a minute.
- **Finnhub key:** reaches Finnhub (`/quote?symbol=AAPL` returned HTTP 200).
- **History:** working (Yahoo, SPY 1mo; the 12-23 bar was still provisional, B-197). **SEC financials:** working (MSFT).
- **Market context:** `breadth` (screener universe building for the first 13.6 minutes) and `events` ("Nasdaq calendar: no rows for Thu 12-31").
- **Agents and tools:** the `trader` and `programmer` agent types and the `mcp__argus__*` tools weren't loaded. General-purpose agents read their `.claude/agents/` files and used the CLI and the API.

## The account (at the 12-23 close)

| | |
|---|---|
| Account value | **$9,669.66**, −3.30% since the start (+$27.19, +0.28% on the session) |
| SPY over the same sessions (`sim.py report`) | −2.64%, so the account is **0.66 pp behind** (0.18 pp last round) |
| Cash | $2,719.80 (28.1%), plus $15.53 dividends accrued |
| Realized P&L | −$518.19 |
| Positions | SPY 24.3%, META 11.9%, LNG 10.4%, TMUS 9.2%, INTU 8.2%, NXPI 7.7% |

**Trades:** none.
- SPY closed at 734.44, 0.31% below its 200-day (736.72), so the rule to re-add SPY didn't trigger. If it closes above, the trader plans to add about $1,450.
- NXPI closed at 269.74, under its 270 add level, and XLK is 1.6% below its 50-day.
- No exit was close. The nearest is INTU, 6.5% above its 262 exit.
- The account lagged because 28% is in cash and META and LNG fell.
- 12-24 is a half day and 12-25 is a holiday.
- Notes 63 (SPY) and 64 (a correction to the LNG thesis) were added; 59 was archived.

**Account check:** `sim.py status` answers `"ok": true`, with 22 transactions and none new. The lead recorded the session and saved the account.

**Re-checks from r044:**
- **B-265:** works for LNG on both surfaces and PAYX on the stock page. PAYX's screener TTM is still 6,602.5M (SEC's November data hasn't reached it). WMB and PEG have no TTM in the screener, so they couldn't be checked there.
- **B-266:** correct, but no gap fell inside the window, so the new wording wasn't seen live.
- **B-259:** passed for PAYX.
- **B-260:** not testable; no ex-dividend day.

## Triage

- **New from the trader:** B-268 (high), B-269 and B-270 (medium), B-271 and B-272 (low).
- **New from the programmer:** B-273, B-274 (unconfirmed) and B-275, all medium.
- **Evidence added:** B-026, B-073, B-091, B-119, B-168, B-212, B-267.
- **Picked:** B-268, B-269 and B-270, the three most serious wrong or missing numbers.

## Shipped

- **B-268: earnings results go to the right quarter's report (70b6cd5).**
  - Each Finnhub result is placed by SEC's fiscal quarter end instead of by nearest date.
  - Seven of 50 symbols compared changed: LNG, UTHR, VST, SRE, EOG, CEG and SE. NVDA, INTU and CRM are unchanged.
- **B-269: EPS is compared with an estimate on the same basis (cc77e43).**
  - When Finnhub's actual is the GAAP figure and Yahoo's is materially different, the row shows Yahoo's estimate and actual, with Finnhub's pair in a tooltip. REITs keep the GAAP pair.
  - Live on the restarted server, LNG's last four reports read miss, miss, beat, miss. Q3 2026 is 3.62 vs 4.73; it showed a 31% beat.
  - Among 72 symbols compared, figures also changed for TRGP, HPQ, TMUS, WMB, TOST and HRMY.
- **B-270: the screener has TTM figures for 12/16-week filers (3a1b991).**
  - SEC's frames keep one fact per calendar quarter, so one of two fiscal quarters could be dropped. TTM now comes from the company's own filed periods in those cases.
  - 33 of 5,319 companies changed; 31 had no TTM revenue before. COST, KR and AZO match the stock page, and all three passed a TTM filter on the restarted server.
  - 8 of the trader's 59 are filled. Of the rest, 24 lack recent filings in SEC's data (B-073); the others are listed in the backlog item.

Blocked: none. `uv run pytest -q`: 640 passed. `npm run build`: succeeds.

## Re-check next round

- **LNG:** the beat that helped justify buying it is now a 23.5% miss, and three of its last four reports are misses. Re-read the thesis with that in mind.
- **B-268:** LNG and UTHR, the Q4 2025 and Q1 2026 rows on the stock page.
- **B-269:** LNG on the stock page, holdings and the `candidates` watchlist; WMB Q2 and TRGP Q1. The brief and the calendar were checked in tests only.
- **B-270:** COST, KR, AZO and URI pass a TTM filter, and `excluded_no_ttm` drops. A fully cold build with this change hasn't been run; the next session's will be the first.
- **B-260:** on the next SPY or holding ex-dividend day.

## For a human

- **B-269 judgement calls:** Yahoo's figures were confirmed against company releases only for HPQ and WMB (TMUS roughly), not for LNG, TRGP, HRMY or TOST. Leaving REITs on GAAP was the programmer's addition. The first list load of the day also makes one more Yahoo request per symbol with a Finnhub result; that wasn't timed.
- **B-268 acceptance:** the lead's wording would have broken NVDA, so the fix follows SEC's quarter ends instead; the backlog item says how.
- **B-168 (no cash balance):** still open and needs a decision. The Dashboard shows the account 0.31% ahead of SPY, but counting cash it is 0.66 pp behind.
- **Loop process:** adding `pytest-xdist` to the dev dependencies would make the parallel test run (about 20 s, against 60 s) the default.
