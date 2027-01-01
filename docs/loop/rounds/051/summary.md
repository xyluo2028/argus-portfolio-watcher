# Round 051 summary

**Trading day**, session Thursday 2026-12-31. **One trade: trimmed SPY.** The round started about 21:11 ET on 12-31 with the market closed.

## Data sources (preflight)

- **Quotes, history, SEC financials:** working (SPY from Yahoo, MSFT from Finnhub).
- **Finnhub key:** HTTP 200 from `/quote?symbol=AAPL`.
- **Market context:** only breadth was missing, while the screener universe was built. It had no errors at the end of the round. Treasury's 2027 curve file returns 404 so early in the year; the page handles it.
- **Agents and tools:** the `trader` and `programmer` agent types and the `mcp__argus__*` tools weren't loaded. General-purpose agents read their `.claude/agents/` files and used the CLI and the API.

## The account (at the 12-31 close)

| | |
|---|---|
| Account value | **$9,533.83**, −4.66% since the start, −$64.54 on the day |
| SPY over the same sessions (`sim.py report`) | −4.10%, so the account is **0.56 pp behind** (0.74 pp on 12-30) |
| Cash | $2,623.63 (27.5%), plus $15.53 dividends accrued |
| Realized P&L | −$544.65 |
| Positions | SPY 25.0%, META 11.6%, LNG 10.6%, TMUS 9.3%, INTU 8.2%, NXPI 7.6% |

**Trade:** sold 1.87 SPY at 723.945 ($1,353.78), from 39% to 25% of the account. Both halves of the rule written in advance were met: SPY closed below 725 (723.41), and under 50% of large stocks are above their 50-day average (41.4%, all 500 counted).

**Re-adding SPY** now needs two closes in a row above its 200-day average, with breadth above 50%. The 12-24 re-add used one close and reversed in three sessions.

**Account check:** `sim.py status` answers `"ok": true`. There are 24 transactions; the new one is at the session's mid price (high 729.1799, low 718.71). Alerts 19, 22 and 23 are off and 24 is new.

## Triage

- **New from the trader:** B-316 and B-317 (medium), B-318 and B-319 (low). B-295 raised to high: 43 of the top 500, not three companies.
- **New from the programmer:** B-320, B-322, B-323 and B-324 (medium), B-321 (low).
- **Confirmed by the trader:** B-279 and B-282 on the first build dated 2027, and B-309 on a clean build.
- **Picked:** B-295 and B-316 (wrong or missing numbers), B-317 (an error on the portfolio page).

## Shipped

- **B-295: equity for companies that don't tag `StockholdersEquity` (1ea1bbb).**
  - AVGO, V, PG, UNH, CAT and others had no P/B, ROE or debt/equity, and ROE screens dropped them. Top-500 companies without equity went from 43 to 5.
  - The trader's ROE screen goes from 132 to 143 matches, now with AVGO, V, CAT and QCOM.
  - Equity stays blank where a minority interest exists but its amount isn't given (SO, BAM).
- **B-316: growth when a fiscal year skips one of SEC's yearly frames (45337b2).**
  - STX +34%, WDC +36% and SNDK +175% revenue growth, as in their annual statements.
  - Nine companies lose a "previous year" that wasn't a year earlier; SPHR, PBFS and ETS lose a growth figure.
- **B-317: concurrent event refreshes (ea1a819).**
  - Requests arriving together no longer fail with a 500, and each symbol is fetched once.
  - Six concurrent requests against a cleared copy of the database all succeeded. The original 500 was reproduced in tests, not live.

**Blocked:** none.

## Final checks

The full suite passes (743 tests, all 33 files, run as four parallel groups), then `npm run build` succeeds.

## Re-check next round

- **B-295:** the ROE screen, and `/api/financials/CAT` and `/TEL`. SO fills in once its newer 10-Qs reach SEC's data.
- **B-316:** growth for STX, WDC, SNDK, MRCY and AVNW.
- **B-317:** open the portfolio page right after the restart; earnings, events, dividends and the brief should all load first time.
- **B-300:** whether the 12-31 market wrap still leads the brief after the long weekend.
- **Still unseen live:** B-309's retry and B-311 on a real split.

## For a human

- **META's split still needs a decision (B-243).** Headlines say 2-for-1 in January; Argus can't confirm the ratio or date. Until a SPLIT transaction is recorded, the account would show a false loss of about half its META position (about $554 at today's price). The loop's rules forbid recording it. Either allow the round lead to run the command Argus prints in `split_warnings`, before `sim.py report`, or record it yourself.
- **`main` is now exposed to the January screener problems.** Any Argus running `main` has them until this branch, or at least 97896e9, 725f647 and 940e23f, is merged.
- **The next scheduled run (Monday 01-04 in Tokyo) should be a day off:** 01-01 is a market holiday and the 12-31 session is already traded.
- **B-168 (no cash balance):** still needs a decision.
- **Loop process, still proposed:**
  - Tell a blocked programmer to restore only its own files, not `git checkout -- .`.
  - Say in `trader-guide.md` that `sim.py report` is the lead's last step (B-299).
  - Run the tests as parallel groups (about 20 seconds here), then `npm run build`.
