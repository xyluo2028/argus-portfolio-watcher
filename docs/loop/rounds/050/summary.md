# Round 050 summary

**Trading day**, session Wednesday 2026-12-30. **No trades.** The round started about 21:11 ET on 12-30 with the market closed.

## Data sources (preflight)

- **Quotes, history, SEC financials:** working (SPY from Yahoo, MSFT from Finnhub).
- **Finnhub key:** HTTP 200 from `/quote?symbol=AAPL`.
- **Market context:** only breadth was missing, while the screener universe was built. It had no errors at the end of the round.
- **Agents and tools:** the `trader` and `programmer` agent types and the `mcp__argus__*` tools weren't loaded. General-purpose agents read their `.claude/agents/` files and used the CLI and the API.

## The account (at the 12-30 close)

| | |
|---|---|
| Account value | **$9,598.37**, −4.02% since the start, −$94.32 on the day |
| SPY over the same sessions (`sim.py report`) | −3.28%, so the account is **0.74 pp behind** (0.67 pp on 12-29) |
| Cash | $1,269.85 (13.2%), plus $15.53 dividends accrued |
| Realized P&L | −$518.19 |
| Positions | SPY 39.3%, META 11.6%, LNG 10.7%, TMUS 9.2%, INTU 8.2%, NXPI 7.6% |

**Why no trades:** none of the planned rules was fully met.
- **SPY trim (to about 25%):** needs a close below 725 and under 50% of stocks above their 50-day average. Breadth is at 48.6%, but SPY closed at 729.61. This could trigger at the 12-31 close.
- **NXPI add:** needs NXPI above 270 and XLK above its 50-day average. Neither holds.
- **Exits:** no holding is at its exit level.

**Account check:** `sim.py status` answers `"ok": true`. There are 23 transactions and none are new, so there were no fills to check. The trader added one alert and two notes.

## Triage

- **New from the trader:** B-309 (high), B-310 and B-311 (medium), B-312 and B-313 (low).
- **New from the programmer:** B-314 (low), B-315 (medium).
- **Evidence added:** B-243, B-249, B-285, B-297, B-298, B-302.
- **Confirmed by the trader:** B-297, B-302, and B-249 on a weekday.
- **Picked:** B-309 and B-310 (wrong or missing numbers), B-311 (META's reported split is due in January).

## Shipped

- **B-309: lost screener prices (50dcdec).** Also closes B-298 and B-272.
  - After this round's first build the 400 largest companies had no price and nothing said so. Breadth above the 50-day average read 41.2% instead of 48.6%.
  - Failed quote batches are now retried. Companies that still fail keep their earlier price, the page says how many, and prices are fetched again after 5 minutes. Breadth gives an error when large companies are missing.
  - Limit: if Yahoo refuses every batch, breadth still gives an error until that clears.
- **B-310: failed Yahoo answers in fundamentals (037aa68).**
  - A failed answer was kept for up to a day. It is now asked for again after 2 minutes, with growing waits up to an hour.
  - If only the estimate request fails, Argus uses the last estimate it received, up to 6 hours old.
  - META and LNG show forward P/Es of 20.9 and 12.9 with no errors at the end of the round.
- **B-311: price alerts after a stock split (6b33b4d).**
  - A level set before a split is judged on the new share basis: 560 becomes 280 after a 2-for-1. The alert says so, and the stored level isn't changed.
  - When only the quote suggests a split, the alert is held until Yahoo's history reports it. A real fall in that window doesn't fire either.
  - Tested with fakes, a past NFLX split and a simulated META split. No real split day has been seen yet.

**Blocked:** none.

## Final checks

The full suite passes (734 tests, run as four parallel groups), and `npm run build` succeeds. They were run one after the other.

## Re-check next round

- **Alert 23 (META at 280): turn it off.** It was made before B-311 shipped, and after a 2-for-1 it would be judged at 140. Alert 2 (560) now adjusts itself, so note 75's advice not to trust it is out of date.
- **B-309:** right after the build, `prices_not_current` is 0 and breadth counts 500 stocks. If not, the page should say so and correct itself in about 5 minutes. The reason is in `data/server.log` ("quote batches failed").
- **B-310:** forward P/E for the holdings matches Research. If one shows a Yahoo error, read it again after 2 minutes.
- **B-249:** the last session's wrap should lead the brief over the New Year weekend; if not, see B-300.
- **After 1 January:** B-279 (the Screener page says "FY2025–26" with about 5,300 companies, and breadth counts 500 stocks) and B-282 (P/B for NEE, PLD and DUK).

## For a human

- **META's split needs a decision (B-243).** Headlines say 2-for-1 in January; Argus can't confirm the ratio or date.
  - Until a SPLIT transaction is recorded, the account would show a false loss of about half its META position (about $556 at today's price).
  - `sim.py` may not need changing: in the trader's in-memory check, one SPLIT transaction gave the right value. A full `sim.py` run wasn't tested.
  - The loop's rules forbid recording it. Either allow the round lead to run the command Argus prints in `split_warnings`, before `sim.py report`, or record it yourself.
  - Nasdaq's splits calendar, a possible source for the date, timed out in three tries from here.
- **`main` before 1 January:** any Argus running `main` still has the January screener problems until this branch, or at least 97896e9, 725f647 and 940e23f, is merged.
- **B-168 (no cash balance):** still needs a decision.
- **Loop process, still proposed:**
  - Tell a blocked programmer to restore only its own files. `programmer.md` says `git checkout -- .`, which would also drop the lead's uncommitted backlog edits.
  - Say in `trader-guide.md` that `sim.py report` is the lead's last step (B-299).
  - Run the tests and `npm run build` one after the other.
