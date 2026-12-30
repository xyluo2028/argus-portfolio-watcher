# Round 049 summary

**Trading day**, session Tuesday 2026-12-29. **No trades.** The round started about 21:11 ET with the market closed.

## Data sources (preflight)

- **Quotes, history, SEC financials:** working (SPY from Yahoo, MSFT from Finnhub).
- **Finnhub key:** HTTP 200 from `/quote?symbol=AAPL`.
- **Market context:** only breadth was missing, while the screener universe was built; no errors at the end of the round.
- **Agents and tools:** the `trader` and `programmer` agent types and the `mcp__argus__*` tools weren't loaded. General-purpose agents read their `.claude/agents/` files and used the CLI and the API.

## The account (at the 12-29 close)

| | |
|---|---|
| Account value | **$9,692.69**, −3.07% since the start, −$22.03 on the day |
| SPY over the same sessions (`sim.py report`) | −2.40%, so the account is **0.67 pp behind** (0.76 pp on 12-28) |
| Cash | $1,269.85 (13.1%), plus $15.53 dividends accrued |
| Realized P&L | −$518.19 |
| Positions | SPY 39.2%, META 11.7%, LNG 10.6%, TMUS 9.3%, INTU 8.2%, NXPI 7.6% |

**Why no trades:** none of the planned rules were met.
- NXPI closed at 269.14, below 270, and XLK and XLV are below their 50-day averages.
- SPY closed at 736.27, above the 725 trim level but 0.2% below its 200-day average.
- INTU's CFO sold 97% of his directly held shares on 12-24. The trader held, as he also sold most of his vested shares in January 2026.
- TEL was the best new idea, but it reports on 01-19 and fell after each of its last four earnings beats.

**Account check:** `sim.py status` answers `"ok": true`. There are 23 transactions and none are new, so there were no fills to check this round.

## Triage

- **New from the trader:** B-302 (medium), B-303 and B-304 (low).
- **New from the programmer:** B-306 and B-308 (medium), B-305 and B-307 (low).
- **Evidence added:** B-002, B-043, B-249, B-288, B-297, B-298.
- **Confirmed by the trader:** B-288, and B-249 on a weekday. B-296 showed no gap, but no Yahoo request failed, so its error path wasn't seen.
- **Picked:** B-275 and B-297 (wrong or missing numbers), B-302 (the trader's top finding).

## Shipped

- **B-297: market caps where Yahoo sends none (bd60d79).**
  - MCY, WMK, NGL and 18 other stocks now have a market cap in the screener, from the share count on their latest SEC report × the price. The 5,119 existing caps are identical.
  - 174 rows stay blank: funds, preferred shares, no price, or a share count that is too old.
  - One criterion wasn't met as written: "agrees with the stock page" holds for MCY only. WMK is 5% below the stock page and NGL 12% above it, because the stock page's figure is off (B-306).
- **B-302: insider trades show what the account still holds (9e097c0).**
  - INTU's CFO now reads −96.7% on 12-24, matching his Form 4.
  - The figure covers the one account traded, not the person. On 45 of 452 insider-days checked against the forms, other holdings move it by more than 5 points. The label and a footnote say so.

## Blocked

- **B-275 (COST, WMB earnings verdicts):** nothing shipped.
  - **COST was never a bug.** Finnhub's 4.93 is Costco's EPS without 0.73 of one-off items, per its 12-10 release. The acceptance criteria would have turned a fair "miss" into a false "beat". The programmer built that fix, checked the release, and withdrew it before any push.
  - **WMB** can't be told from a legitimately adjusted figure with the data Argus has.

## Final checks

`npm run build` succeeds. The full suite has 701 tests. **One failed in the final run** (`test_market_news_off_or_failing_is_an_error_entry_not_a_500`), which I had started at the same time as the build. Three full runs without a build passed 701 of 701. Rebuilding in a loop during the tests gave an error again: the build briefly removes `frontend/dist/assets`, and tests that create the web app need it. So the cause is running both at once, not this round's code.

## Re-check next round

- **B-297:** MCY, WMK and NGL in the screener. Judge NGL against price × 124.81M units, not the stock page.
- **B-302:** is "Account, full day" clear at a glance, especially 0.0% (options exercised and sold the same day) and positive values on sale rows?
- **B-249:** over the New Year weekend the 12-31 wrap should lead the brief; if not, see B-300.
- **After 1 January:** B-279 (the Screener page says "FY2025–26" with about 5,300 companies, and breadth counts 500 stocks) and B-282 (P/B for NEE, PLD and DUK).
- **COST:** don't read the November quarter as a beat.

## For a human

- **META's split and `sim.py` (B-243):** headlines say META splits 2-for-1 in January. `scripts/sim.py` doesn't handle splits, so the account could show a false loss of about half its META position. This needs a person before the split.
- **`main` before 1 January:** any Argus running `main` still has the January screener problems until this branch, or at least 97896e9, 725f647 and 940e23f, is merged.
- **B-168 (no cash balance):** still needs a decision.
- **Loop process:**
  - Run the tests and `npm run build` one after the other, or have the tests use their own UI folder.
  - `programmer.md` tells a blocked programmer to run `git checkout -- .`, which would also drop the lead's uncommitted backlog edits. I told the agents to restore only their own files.
  - Still proposed from round 048: say in `trader-guide.md` that `sim.py report` is the lead's last step (B-299).
