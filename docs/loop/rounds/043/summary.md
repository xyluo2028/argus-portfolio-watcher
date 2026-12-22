# Round 043 summary

**Trading day.** The session was Monday 2026-12-21. `sim.py status` said `day_off: false`, `can_trade: true` and `market_session: closed` (the round ran Monday 12-21 about 21:11 ET).

## Data sources (preflight)

- **Quotes:** working (Yahoo for SPY, Finnhub for MSFT).
- **Finnhub key:** reaches Finnhub (`/quote?symbol=AAPL` returned HTTP 200).
- **History:** working (Yahoo, SPY 1mo). **SEC financials:** working (MSFT).
- **Market context:** `breadth` (screener universe still building right after the restart; it finished at 02:25 UTC, about 13 minutes later, with no 429s) and `events` ("Nasdaq calendar: no rows for Thu 12-31", B-217).
- **Agents and tools:** the `trader` and `programmer` agent types and the `mcp__argus__*` tools weren't loaded. General-purpose agents read their `.claude/agents/` files and used the CLI and the API.

## The account (at the 12-21 close)

| | |
|---|---|
| Account value | **$9,661.82**, −3.38% since the start (+$68.66 on the session) |
| SPY over the same sessions (`sim.py report`) | −3.03%, so the account is **0.35 pp behind** (0.49 pp last round) |
| Cash | $2,719.80 (28.1%), plus $15.53 dividends accrued |
| Realized P&L | −$518.19 |
| Positions | SPY 24.2%, META 11.8%, LNG 10.6%, TMUS 9.2%, INTU 8.2%, NXPI 7.8% |

**Trades:** none.
- SPY closed at 731.48, 0.64% below its 200-day (736.18), so the rule to re-add SPY (on a close above the 200-day) didn't trigger.
- NXPI's alert 17 fired again at 272.35. Its add condition (XLK above its 50-day) wasn't met: XLK was 168.59, 1.26% below 170.74.
- No exit was close. The nearest is INTU, 5.5% above its 262 exit.
- The trader passed on two screener ideas: CRM (fresh downgrade) and FICO (its next-year estimate was cut).
- Coming up: PAYX reports 12-22, and core PCE and GDP are due 12-23.
- Notes: note 58 (SPY, review 12-23) added and note 57 archived.

**Account check:** `sim.py status` answers `"ok": true`, with 22 transactions and none new. The trader did not run `report` this time; the lead recorded the session. `sim.py save` wrote 22 transactions, 21 alerts and 58 notes.

**Re-checks from r042:**
- **Passed:**
  - B-257: cold screener build, 5,319 companies, no skipped frames, no 429s.
  - B-258: forward fields and SMAs agree across views.
  - B-016: WTI +1.25% settle to settle, with the overnight move labelled separately.
  - B-249: all of a weekday's market news is from the session. It is now marked done.
- **Not passed:** B-259. PAYX still shows the 12-17 "awaiting" date while it reports 12-22. Severity raised to medium.
- **Not testable:** B-260. 12-21 wasn't an ex-dividend day.

## Triage

- **New items:**
  - B-262: screener FCF falls back to operating cash flow when capex is missing (high).
  - B-263: the fundamentals 50- and 200-day averages are one session stale against the alerts.
  - B-264: forward EPS silently switched to Yahoo's `forwardEps`.
- **Evidence added:** B-259 (raised to medium), B-256, B-168, B-026.
- **Picked:** all three new wrong-number bugs, ahead of B-259 (ux).

## Shipped

- **B-262: screener FCF needs capex, read under the statements' tags (3b3d427).**
  - Capex is now also read under `PaymentsToAcquireProductiveAssets`.
  - If capex is missing, `fcf`, `fcf_yield_pct` and `fcf_margin_pct` are null rather than the operating cash flow.
  - Live: PNW FCF −$819.5M (yield −6.84%), matching its statements; DUK unchanged (−$1.694B). WEC and NEE are now null, since SEC has no FY2025 capex fact for them under these tags (B-069).
- **B-263: the fundamentals 50- and 200-day averages come from Argus's own closes through the last session (d15699d).**
  - They are computed with the same function the SMA alerts use. The provider's figure is only a fallback.
  - `sources` reads "history through YYYY-MM-DD".
  - Live: SPY sma200 736.18 matches alert 19, and XLK sma50 170.7428 matches alert 21. The single, portfolio, watchlist and Compare views agree.
- **B-264: forward EPS is the +1y consensus; Yahoo's `forwardEps` is only the fallback (4150885).**
  - `pe_forward` is computed on read from the latest price.
  - If the estimate request fails, the stored estimate is kept.
  - `FUNDAMENTALS_VERSION` is now 19, which triggers one background refetch.
  - Live: META 33.709 (P/E 21.43), LNG 24.951 (12.64) and TMUS 13.984 (12.05) equal Research +1y in every view.

Blocked: none. `uv run pytest -q`: 588 passed. `npm run build`: succeeds.

## Re-check next round

- **B-262:** an FCF-yield screen no longer ranks utilities at the top. PNW is negative. How many large caps lost FCF (null) because capex isn't read?
- **B-263:** after the next close, the fundamentals `sma50`/`sma200` equal the SMA alerts' `now.level`, with source "history through <that session>".
- **B-264:** the Valuation card, portfolio, watchlist and Compare show the same forward EPS and P/E as Research → Estimates +1y, with source "estimates".
- **B-259:** PAYX after its 12-22 report.
- **B-260:** on the next SPY or holding ex-dividend day.

## For a human

- **B-262 side effect:** companies whose capex SEC doesn't tag under either PP&E tag (WEC and NEE among them) now show no FCF in the screener rather than an inflated one.
- **B-264 cost:** each fundamentals refresh now makes one more Yahoo analyst request per symbol.
- **`scripts/cloud-session.sh`** exits early unless `CLAUDE_CODE_REMOTE=true` is set. A programmer's mid-round restart first came up empty. Consider documenting this in the programmer's restart step.
- **B-168 (no cash balance):** still open. The Dashboard shows the account +0.60% ahead of SPY, but counting 28% cash it is 0.35 pp behind. This needs a decision.
