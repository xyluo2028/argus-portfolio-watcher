# Round 028 summary

**Trading day.** The session was Monday 2026-11-30. `sim.py status` said `day_off: false`, `can_trade: true` and `market_session: closed`.

## Data sources (preflight)

- **Quotes:** working, from Yahoo. The Finnhub key reaches Finnhub: `/quote?symbol=AAPL` returned a quote.
- **History:** working (Yahoo, SPY 1mo).
- **SEC financials:** working (MSFT).
- **Market context:** two errors.
  - `breadth`: the screener universe was still building after the restart (cold cache, about 14 minutes; see B-212 below).
  - `events`: "Nasdaq calendar: no rows for Fri 12-11, Mon 12-14". This is the B-135 warning, working as designed.
- **Agents and tools:** as in r017–r027, the `trader` and `programmer` agent types and the `mcp__argus__*` tools weren't loaded. General-purpose agents read their `.claude/agents/` files and used the CLI and the API instead.

## The account (at the 11-30 close)

| | |
|---|---|
| Account value | **$9,561.65**, −4.38% since the start (−$3.13 on the session) |
| SPY over the same sessions (`sim.py`, close to close) | −2.84% (account 1.54 pp behind) |
| Cash | $25.69, plus $6.15 TMUS dividend accrued |
| Realized P&L | −$203.49 |
| Positions | 8, SPY 30.5% |

**No trades this round.**
- **SPY:** closed 732.92, 0.1% under its 200-day (733.60), so the trader's re-add trigger wasn't met. Adding would also mean selling a stock to fund it, and the trader didn't want to rotate the night before ISM/JOLTS and four days before payrolls.
- **Exits:** none hit. NVDA closed 152.55 (exit 145), INTU 270.54 (exit 262), ADBE 226.43 (exit 215).
- **Records:** notes 19 (SPY plan) and 20 (ADBE: hold into its 12-09 report).

**Account check:**
- `sim.py status` answers `"ok": true`.
- There are still 12 transactions, so nothing new to check against a mid price.
- `sim.py save` wrote 13 alerts and 20 notes.

**Re-checks from r027:** all three work.
- **B-210:** the VIX change matches its 11-27 and 11-30 bars.
- **B-211:** BYND and LYV ROE are negative or n/m; MSFT and AAPL look plausible. LYV's operating margin was still from Finnhub; that became B-215, fixed this round.
- **B-135:** the calendar names the missing days. ISM 12-01 and payrolls 12-04 are listed, and CPI is on 12-10.

## Shipped

- **B-214: fear & greed price strength scales with net new highs over the universe (843a221).**
  - The old formula `h / (h + lo)` scored 100 whenever there were no new lows. The new one is 50 + 50 × (highs − lows) / (10% of the universe), clipped to 0–100.
  - On the 11-30 data (12 highs, 0 lows of 500), price strength went from 100 to 62 and the headline from 34.3 to 28.9 (still "Fear").
  - **Behaviour change:** 0 highs and 0 lows now scores 50. Before, that part was left out and the index was marked partial.
- **B-215: SEC operating income keeps a seasonal company's 10-K year (d5b9508).**
  - LYV loses money in every fiscal Q4, so its 10-K year is below its 9-month total. B-178's mis-tag guard took that for an error and dropped the year.
  - A new `trust_annual` flag on operating income keeps 10-K years. A year tagged in a 10-Q below its 9 months is still withheld.
  - LYV now has FY2025 $1,251M, FY2024 $825M and Q4'25 −$143M. Its operating margin is 3.23%, now labelled SEC.
  - MSFT, AAPL and BYND are unchanged. FUNDAMENTALS_VERSION goes to 16.
- **B-212: breadth and the screener say the universe is building, with stage and age (35b4572).**
  - While a build runs, the breadth error reads "screener universe building (share bases), started N min ago".
  - Markets shows it as an amber notice, outside the red "sources didn't answer" banner. The Screener page shows the same note and says a first build takes 10–15 minutes.
  - The idle hint now says to open the Screener page; "press Build" was wrong, since the UI has no Build button.
  - `/api/screener` gains `started_at` and `waiting`.

Nothing was blocked. Tests: 496 pass, and `npm run build` passes.

**Backlog changes:**
- New items:
  - B-214 (done), B-215 (done)
  - B-216: duplicate news items
  - B-217: the calendar's gap note is styled as an error, and the last session's releases are missing from the key view
  - B-218: no reasons shown for big watchlist moves
- Evidence added:
  - B-121: NVDA's 10-Q is due about 12-04 and still not filed; its statements are 128 days old but marked `stale: false`
  - B-212

## For the trader to re-check next round

- **B-214:**
  - Price strength should track net highs. For example, 25 net lows of 500 should read about 25.
  - It should no longer read 100 on a handful of highs.
- **B-215:**
  - LYV's operating margin should be labelled SEC.
  - Other seasonal companies with a fiscal-Q4 operating loss should now show annual and Q4 operating income.
- **B-212:** during the startup build, breadth should say "building (stage), started N min ago" in the amber Markets notice, not the red banner.

## For a human

- **B-215 edited a B-211 test.** The old test used a 10-K operating-income year below a profitable 9 months as the example of a mis-tag, which is exactly LYV's real pattern. It now uses a year tagged in a 10-Q and still expects it withheld. It's worth a look when merging.
- **The cold cache is why the screener and breadth take about 12–14 minutes in every round.** The programmer measured a warm rebuild at about 50 s. Each cloud session starts with an empty `data/cache`, so the loop spends that time on SEC downloads. Persisting `data/cache` (not the key) between sessions would need a change to `scripts/cloud-session.sh` and the loop's save step, which the loop may not edit.
- **Still open from r027:** B-213 (sim timestamps on half days) and B-179 (sim look-ahead) need `scripts/sim.py` changes.
- **The trader and `sim.py` disagree on SPY's return:** −2.62% (Argus performance) against −2.84% (`sim.py`, close to close). The summary uses `sim.py`'s figure.
- **Hook noise:** a stop hook asked for commits while programmers were using the tree. As the procedure says, the lead committed only at wrap-up.
