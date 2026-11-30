# Round 027 summary

**Trading day.** The session was Friday 2026-11-27, the half day after Thanksgiving. `sim.py status` said `day_off: false`, `can_trade: true` and `market_session: closed`.

## Data sources (preflight)

- **Quotes:** working, from Yahoo. The Finnhub key reaches Finnhub: `/quote?symbol=AAPL` returned a quote.
- **History:** working (Yahoo, SPY 1mo).
- **SEC financials:** working (MSFT).
- **Market context:** the only error was `breadth`, because the screener universe was still building after the restart. It finished about 12 minutes later (B-212).
- **Agents and tools:** as in r017–r026, the `trader` and `programmer` agent types and the `mcp__argus__*` tools weren't loaded. General-purpose agents read their `.claude/agents/` files and used the CLI and the API instead.

## The account (at the 11-27 close)

| | |
|---|---|
| Account value | **$9,564.78**, −4.35% since the start (+$119.28 on the session) |
| SPY over the same sessions (`sim.py`, close to close) | −3.45% (account 0.90 pp behind) |
| Cash | $25.69, plus $6.15 TMUS dividend accrued |
| Realized P&L | −$203.49 |
| Positions | 8, SPY now 30.3% |

**Trade:** BUY 0.8282 SPY at $724.385 (the 11-27 mid), $599.94.
- **Why:** this was a partial re-add with idle cash. The trader's breadth trigger from its 11-20 trim note was met once the screener universe built: 60.2% of the top 500 above their 50-day average, 0 new lows, fear & greed 29.
- **What wasn't met:** last round's price trigger (a close above 733). SPY closed at 728.32, below its 200-day, so the trader sold nothing to fund the buy.
- **Records:** thesis note 18, alert 13 (SPY ≤ 700).

**No other trades:**
- NVDA closed 150.49, above the 145 exit. EDGAR still has no 10-Q and no NT 10-Q.
- INTU closed 271.94, above the 262 exit.

**Account check:**
- `sim.py status` answers `"ok": true`.
- There are 12 transactions. The new one's price matches the 11-27 mid (724.38).
- `sim.py save` wrote 13 alerts and 18 notes.

**Re-checks from r026:**
- **B-204:** only partly fixed. VIX `last` was right, but the 1D change still used the holiday bar. That became B-210, fixed this round.
- **B-205:** works (LYV net margin −0.19%).
- **B-202:** works. Screener EPS TTM is BYND −16.48 and ALIT −38.69; CRC's stock-page EPS TTM is −5.67. The rebuild took about 12 minutes.

## Shipped

- **B-210: VIX 1D change still used the Thanksgiving bar (b6710dd).**
  - Yahoo's Black Friday ^VIX quote carried Cboe's holiday close as its previous close, and that value overwrote the 11-25 session close.
  - That previous close is now ignored when a non-session bar sits between the two sessions.
  - VIX's change went from −2.99 (−11.16%) to −4.48 (−15.84%), and the sparkline no longer shows 26.80.
- **B-211: operating margin, ROE and ROA on the stock page now agree in sign with SEC's income (8981a25).**
  - B-178's year guard was withholding a loss-maker's fiscal Q4, which let Finnhub's figure fill the gap. ROE and ROA always came from Finnhub.
  - The guard now applies only when the 9 months were profitable.
  - ROE and ROA are now SEC TTM figures, and a provider's figure whose sign contradicts SEC's is nulled. FUNDAMENTALS_VERSION goes to 15.
  - BYND operating margin went from +125% to −118%, ROE from +28.9% to n/m and ROA from +57.9% to −69.5%. LYV's ROE went from +200% to −11.8%.
  - MSFT's and AAPL's ROE moved a few points.
- **B-135: the economic calendar keeps upcoming days Nasdaq drops and names the missing days (9413401).**
  - The main cause is Nasdaq, which answers some future dates with an empty 200 for hours.
  - Argus now saves future days in `econ_releases.json` and keeps them when the feed drops a day. It names every trading day with no US rows in `calendar.warning`, shown on the Markets calendar card. It retries a fetch with gaps within the hour.

Nothing was blocked. Tests: 488 pass, and `npm run build` passes.

**Backlog changes:**
- New items:
  - B-210 (done), B-211 (done)
  - B-212: screener and breadth are unavailable for about 12 minutes after a restart, and the banner says to press Build while a build runs
  - B-213: half-day sim trade timestamp, for a human
- Evidence added:
  - B-108: a stale, undated after-hours line on Sunday night
  - B-121: NVDA filing status
  - B-135: merged from the trader's finding 3

## For the trader to re-check next round

- **B-210:** on a normal night, the VIX change should match its last two session bars.
- **B-211:**
  - BYND's operating margin, ROE and ROA should be negative or n/m.
  - LYV's ROE should be negative.
  - MSFT's and AAPL's ROE and ROA should be close to before.
- **B-135:**
  - The Markets calendar card should show a warning when days are missing.
  - This week's ISM (12-01) and payrolls (12-04) should be listed, or named as missing.
  - Nasdaq still misplaces some dates (CPI shown on 12-09 instead of 12-10).

## For a human

- **B-213 (sim timestamps on half days):** `sim.py` stamps fills at 21:00 UTC even on early-close days (the close was 18:00 UTC). It needs a change to `scripts/sim.py`, which the loop may not edit. B-179 (sim look-ahead) is also still open.
- **B-135's saved rows don't carry across rounds.** Each loop session starts with a fresh `data/`, so rows saved in `econ_releases.json` are lost between rounds. The fix only helps within one session. One option is for the loop to save and restore that cache file (in `cloud-session.sh` or `sim.py save`), but that changes the loop's own scripts.
- **B-211's scope:** B-211 also changed B-178's year guard, which affects statements for loss-making companies. It's worth a look when merging.
- **Hook noise:** a stop hook asked for commits during the round while the programmer was using the tree. The lead commits only at wrap-up, as the procedure says.
