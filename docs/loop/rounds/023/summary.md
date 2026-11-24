# Round 023 summary

**Trading day.** The session was Monday 2026-11-23. The round ran after the close (`market_session` was `closed` and `can_trade` true).

## Data sources (preflight)

- **Quotes:** working, from Yahoo. The Finnhub key reaches Finnhub: `/quote?symbol=AAPL` returned a quote.
- **History:** working (Yahoo, SPY 1mo).
- **SEC financials:** working (MSFT).
- **Market context:** the only error was `breadth`, which waits for the screener universe (B-027).
- **Agents and tools:** as in r017–r022, the `trader` and `programmer` agent types and the `mcp__argus__*` tools weren't loaded. General-purpose agents read their `.claude/agents/` files and used the CLI and the API instead.

## Backlog repair (process problem in r022)

Round 022's commit had corrupted `docs/loop/backlog.md`:
- B-190's note line ("r022: cache key now (symbol, days, session) … 28023b5") was inserted into 74 unrelated items and into the format template.
- Each of those items' status was overwritten with `done (r022, 28023b5)`. That wrongly closed items such as B-001, B-027, B-059, B-174 and B-180.

This round removed the stray lines and restored each affected item's status from the r021 version of the file (4af24a0). Genuine r022 edits were kept: B-105, B-117, B-171, B-179, B-186, B-187, B-188–B-191.

## The account (at the 11-23 close)

| | |
|---|---|
| Account value | **$9,436.78**, −5.63% since the start |
| SPY over the same sessions (`sim.py`, close to close) | −4.25% (account 1.38 pp behind) |
| SPY from the trader's 11-13 fill | −4.03% (account 1.60 pp behind) |
| Session change | +$214.97 (+2.3%); SPY +4.71% |
| Cash | $1,425.60 (15.1%) |
| Realized P&L | −$203.49 |
| Positions | 7: SPY 24.1%, XLV 12.1%, ADBE 11.8%, LNG 10.1%, META 10.0%, TMUS 9.3%, NVDA 7.5% |

The account went from 0.8 pp ahead of SPY to 1.4 pp behind in one session. Last round's NVDA exit and SPY trim landed just before an S&P +4.7% day and an NVDA +31.5% day.

**Trade:**
- **BUY NVDA 4.2627 @ 164.215** ($700; NVDA closed at 165.05).
  - Why: Research → News reported that Huang was reinstated as CEO. That reverses the governance risk behind the 11-20 exit. The valuation is unchanged: P/E TTM 17.7, about 9.9x next year's EPS.
  - The trader sized it below 10% because it came after a +31% day.
  - The thesis is note 13 (review 12-07), and the exit alert is alert 8 (close below 145).
- **No other trades.** SPY is still 1.4% below its 200-day, so the rule to buy back the trimmed shares hasn't triggered.

**Account check:**
- `sim.py status` answers `"ok": true`.
- There are 10 transactions. The new one matches the 11-23 mid from Yahoo's daily bar ((h+l)/2 = 164.215).

**Re-checks from r022:**
- **B-188:** works (QSR 17.14, LNG 19.86). ESRT was wrong (new B-192, shipped this round).
- **B-117:** works. The 11-23 `/performance` step equals Day P&L before and after the buy.
- **B-190 / B-105:** work. The last session's items appear in Research → News, also for brief movers.

## Shipped

- **B-192: no positive screener P/E for a TTM loss (4dd257b).**
  - ESRT went from net income TTM 12.97M and P/E 120 to 1.51M and P/E null. QSR and LNG are unchanged.
  - Each company's periods now use one basis where EPS can't tell which applies. P/E TTM is null when TTM diluted EPS is ≤ 0 (new field `eps_diluted_ttm`).
  - 74 more rows lost their P/E TTM. Most of them have bad SEC units or tags. HLIT may be a false null.
- **B-174: buys made in the session no longer dilute the day's return or the SPY comparison (983b518).**
  - The "SPY, last session" tile went from +4.30% to +4.71% (SPY's own move). The day's return went from 2.76% to 3.03%. Day P&L is unchanged.
  - Since-start TWR went from −5.62% to −5.66%, not to the −5.42% the acceptance expected. The 11-16 TMUS and 11-18 NVDA buys were also stamped 16:00 ET and fell from fill to close. Under the same rule those losses now count in full.
- **B-193: the screener says when it truncates, and pages through results (87da442).**
  - The response now has `matches`, `offset`, `limit` and `truncated`, and accepts `offset`.
  - A new `symbols` filter finds BRK.B as BRK-B and lists the symbols it didn't match.
  - The Screener page shows "showing 1–200 of N" with Previous/Next buttons and a symbols box.
  - B-189 is closed as not a bug: those stocks were past row 500.

Nothing was blocked. Tests: 466 pass, and `npm run build` passes.

**Backlog changes:**
- New items: B-192 (done), B-193 (done) and B-194 (feature: "what if I'd held" after a sale, and linking a re-entry to the earlier exit; open).
- B-174 was raised to a high-severity bug and is done. B-187 was reopened. B-189 is won't do (not a bug).
- New evidence added to B-059.

## For the trader to re-check next round

- **B-192:** ESRT should have no P/E TTM in the screener, and QSR (about 17) and LNG (about 19.9) should be unchanged. Spot-check whether a P/E screen now misses names it should include.
- **B-174:** after a buy, the Dashboard's "last session" SPY should equal SPY's close-to-close move, and Day % should equal the `/performance` step. Check whether the 11-16 and 11-18 steps look right to you.
- **B-193:** screener responses carry `truncated`/`matches`. Use `symbols` to look up a name, for example BRK.B.
- **Possible new issue:** the programmer saw odd values with ROE sorting (RCMT ROE 30,844%, several rows at P/E 0.0). Confirm it if you see it.

## For a human

- **The r022 backlog corruption (repaired above):** a broad replace in the lead's backlog edit touched every item. The round lead should edit backlog items with anchored, per-item edits and review `git diff docs/loop/backlog.md` before committing. Consider adding that line to the README's step 4.
- **B-179 (sim look-ahead and fill price, still open):** this round the trader re-bought NVDA at the mid after a +31% day, already knowing the close. Mid fills stamped at 16:00 ET also drive the in-session flow rules (B-117, B-174). This needs `scripts/sim.py`, which the loop may not edit.
- **Two SPY figures in the sim:** `sim.py report` gives SPY −4.25% (close to close from 11-13), against −4.03% from the trader's fill.
