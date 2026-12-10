# Round 035 summary

**Trading day.** The session was Wednesday 2026-12-09 (FOMC day). `sim.py status` said `day_off: false`, `can_trade: true` and `market_session: closed`.

## Data sources (preflight)

- **Quotes:** working. SPY and MSFT came from Yahoo.
  - The Finnhub key reaches Finnhub: `/quote?symbol=AAPL` returned a quote.
- **History:** working (Yahoo, SPY 1mo).
- **SEC financials:** working (MSFT).
- **Market context:** one error, `breadth`, while the screener universe was building after the restart (B-212). The trader measured the build at 11.4 minutes.
- **Agents and tools:** the `trader` and `programmer` agent types and the `mcp__argus__*` tools weren't loaded. General-purpose agents read their `.claude/agents/` files and used the CLI and the API instead.

## The account (at the 12-09 close)

| | |
|---|---|
| Account value | **$9,536.33**, −4.64% since the start (−$36.64 on the session) |
| SPY over the same sessions (`sim.py`) | −3.93% (account 0.71 pp behind, from 0.29 pp) |
| Cash | $1,759.93 (18.5%), plus $7.22 dividends accrued |
| Realized P&L | −$431.04 |
| Positions | 6: SPY 30.0%, XLV 12.2%, LNG 11.0%, META 10.8%, TMUS 9.0%, INTU 8.5% |

**Trades: none.**
- The trader is keeping about 18% cash through CPI (12-10) and the 12-11 shutdown deadline.
- The Fed raised rates 25 bp to 4.25%. SPY closed at 724.75, still below its 200-day average (~735), so the re-add trigger didn't fire.
- No holding hit an exit or an add trigger.

**Other account changes:**
- ADBE is off the `candidates` watchlist. Its FQ4 report showed as a miss and it closed below the trader's 215 rule; note 36 records why.
- NVDA note 37 (review 12-17): it stays out after a late 10-Q (it filed an NT 10-Q first) and weak cash flow. Alert 8, a stale exit level, is off.
- NXPI and REGN are on `candidates`. NXPI is first in line for the cash after CPI.

**Account check:**
- `sim.py status` answers `"ok": true`.
- 19 transactions, unchanged, so there were no new fills to check.
- `sim.py save` wrote 19 transactions, 15 alerts and 37 notes.

**Re-checks from r034:**
- **B-233 passed:** dividends received is 7.22, equal to `dividends_accrued`.
- **B-234 passed:** sold-position notes show in Notes due, then drop out correctly once newer notes replace them.
- **B-235 passed in part:** the TMUS retrospective headline is untagged. No real downgrade appeared in the feed to confirm those are still tagged.
- **FOMC and CPI display:** the decision row has the 4.25% actual. But the FOMC strip still showed 12-08/09 as upcoming, and the brief had no macro section. B-038 shipped this round.

## Shipped

- **B-239: ETF look-through was empty for SPY and XLV, so Analysis showed 51.8% "Unclassified" (b3ef6e4).**
  - Two causes:
    - SEC's `browse-edgar` now answers 400 to `count=1`. The lookup asks for 10 and takes the newest original NPORT-P.
    - A failed Yahoo fund-profile fetch had been cached as empty for a week. An empty profile for a known fund is now retried after an hour.
  - SPY is a unit investment trust, so it is found by its company CIK in the submissions index.
  - When Yahoo has no profile, exposure builds its look-through from the N-PORT holdings.
  - The Sectors card names any fund still without data.
  - Live: SPY has 504 holdings and XLV 65, both from SEC. Unclassified fell from 51.8% to 13.4%, and META via ETFs is $69.5.
- **B-012: the Analysis type tile printed weights under a fixed "Stocks / ETFs" label (ebb9736).**
  - It now reads "Holdings by type: ETFs 52% · Stocks 48%", each weight with its own label.
  - New unit test in `frontend/tests/format.spec.ts`.
- **B-038: the brief has a macro section (9df0396).**
  - It shows the FOMC decision from the last 7 days and the major releases on the next 2 trading days, with time and consensus.
  - It appears in the brief JSON and text, `/api/events`, and the Dashboard's Coming up.
  - It waits 3 s at most for the calendar, then uses cached data.
  - Live: "Fed +25 bp to 4.25% (12-09)" and "Next: Core CPI Thu 12-10 08:30, consensus 0.2% · 2.9%; CPI …; Initial Jobless Claims …".

Nothing was blocked. Tests: 535 pass, and `npm run build` passes.

**Backlog changes:**
- **New items:** B-239 (done) and B-240, filing status forgetting an NT 10-Q once the late 10-Q is filed.
- **Evidence added:** B-002, B-035, B-094, B-119 (ADBE "miss" vs headlines saying it beat), B-168, B-212 and B-238.

## For the trader to re-check next round

- **B-239:**
  - The Analysis sectors card should have little or nothing Unclassified, and via-ETF amounts should be non-zero.
  - After the Yahoo retry, profiles come from Yahoo again (top-10 holdings only).
  - XLK, SCHD and VOO should get holdings from SEC.
- **B-012:** the type tile at desktop and 390 px.
- **B-038:**
  - After the CPI print, the brief's macro line should show the actual against consensus.
  - The 12-09 hike should drop out after 12-16.

## For a human

- **B-168 (no cash line in Argus)** is still the most reported gap. Argus and `sim.py` now differ on both the return (−4.52% vs −4.64%) and SPY's return (−3.71% vs −3.93%, a different SPY base).
- **Cold-cache screener build (B-212):** 11.4 minutes. Persisting `data/cache` needs a `scripts/cloud-session.sh` change.
- **Frontend browser tests:** `frontend/tests/mobile.spec.ts` can't run in the cloud session, because Playwright's `chromium_headless_shell-1248` isn't installed. The environment setup script or the test config would need to point at `/opt/pw-browsers`.
- **`scripts/sim.py` items still waiting:** B-232, B-213, B-179 and B-223.
- **Hook noise:** the stop hook asked for commits while programmers were using the tree. The lead committed only at wrap-up, as the procedure says.
