# Round 026 summary

**Day off.** The last completed US session is still Wednesday 2026-11-25. Round 025 traded and recorded it. 2026-11-26 was Thanksgiving, and the round ran at 02:12 UTC on 11-27 (Thanksgiving evening in New York). `sim.py status` said `day_off: true`, `can_trade: false` and `market_session: closed`. No trades.

## Data sources (preflight)

- **Quotes:** working, from Yahoo. The Finnhub key reaches Finnhub: `/quote?symbol=AAPL` returned a quote.
- **History:** working (Yahoo, SPY 1mo).
- **SEC financials:** working (MSFT).
- **Market context:** the only error at preflight was `breadth`, because the screener universe was still building. The trader later saw it built (5342 companies) without a screen being run, so B-027 works.
- **Agents and tools:** as in r017–r025, the `trader` and `programmer` agent types and the `mcp__argus__*` tools weren't loaded. General-purpose agents read their `.claude/agents/` files and used the CLI and the API instead.

## The account (at the 11-25 close)

| | |
|---|---|
| Account value | **$9,445.50**, −5.55% since the start |
| SPY over the same sessions (`sim.py`, close to close) | −4.99% (account 0.56 pp behind) |
| SPY from the trader's 11-13 fill | −4.78% (0.78 pp behind) |
| Cash | $625.63 (6.6%), plus $6.15 TMUS dividend accrued |
| Realized P&L | −$203.49 |
| Positions | 8: SPY 23.9%, XLV 12.4%, ADBE 12.3%, LNG 10.3%, META 10.2%, TMUS 9.3%, INTU 8.2%, NVDA 6.7% |

- **TMUS dividend:** TMUS paid $1.17 a share, not the $1.02 Argus projected (a 15% raise), so the accrued dividend rose from $5.36 to $6.15. `sim.py report` rewrote the 11-25 row of `equity.csv` from $9,444.71 to $9,445.50 for that reason.

**The trader's review (no trades):**
- ADBE and INTU move together (correlation 0.72) and carry 44% of the portfolio's risk. No adds to either before ADBE reports on 12-09.
- The trader added alert 12 (XLV ≤ 177, its 50-day average), because XLV had no exit alert.
- **Plan for the 11-27 half day:**
  - Sell NVDA on a close below 145, or if a late-filing notice (NT 10-Q) appears. NVDA reported on 11-17 and its 10-Q isn't on EDGAR yet.
  - Sell INTU on a close below 262.
  - Re-add SPY only on a close above 733.

**Account check:**
- `sim.py status` answers `"ok": true`.
- There are still 11 transactions and no new ones.
- `sim.py save` wrote 12 alerts and 15 notes.

**Re-checks from r025:**
- **B-027:** works (see Data sources).
- **B-199:** works on the stock page. BYND shows EPS TTM −16.80 with no P/E, and SOWG and BRCC are negative. The screener was still wrong (B-202, fixed this round).
- **B-200:** works. LYV, COHR and BILL fail positive-margin and positive-ROE screens.

## Shipped

- **B-204: the VIX gauge took a Thanksgiving bar as the previous session's close (e13bb3a).**
  - Yahoo stamped a ^VIX quote 11-26, from Cboe's global trading hours. Argus filed it under 11-25, and the daily bars also had an 11-26 bar.
  - Market context now drops bars and quotes dated on days that aren't NYSE sessions, for stocks, ETFs and indices. Futures, FX and crypto are unchanged.
  - VIX went from 26.8 (−5.27%) to 28.29 (+7.32%), as of 11-25.
  - Fear & greed's volatility and term parts now use the same day. The total went from 18.8 to 17.9.
- **B-205: the stock page's net margin was positive for LYV while its EPS TTM was negative (9db122b).**
  - The cause was redeemable-NCI accretion, not consolidated net income: LYV already used `NetIncomeLoss`.
  - The TTM net margin now follows B-200's rule: EPS TTM × diluted shares ÷ revenue when the signs disagree.
  - Statement net income now prefers `NetIncomeLoss` from report filings (not proxy statements), then `ProfitLoss` − NCI, then `ProfitLoss`.
  - LYV's net margin went from +0.54% to −0.19%, QSR's from 20.1% to 15.3% (Q3 net income 704M → 542M, now the parent's share), and BYND's from +124% to −120%.
  - LNG, MSFT and AAPL are unchanged.
- **B-202: the screener's EPS TTM mixed share bases across a reverse split (9fbdc5d).**
  - The screener now reuses B-199's share-basis detection and weights base-year and derived quarters by shares. A filing whose share basis can't be determined gives null.
  - `share_basis` now ignores a split that the next filing undoes. That moved CRC's stock-page EPS TTM from 2.21 to −5.67.
  - BYND went from +32.91 to −16.48, and ALIT from 72.96 to −38.69.
  - Screener rows where net income and EPS disagree in sign fell from 177 to 85 (B-203, still open).
  - The first universe rebuild after a restart now takes about 10 minutes, with SEC requests at least 0.12 s apart.

Nothing was blocked. Tests: 484 pass, and `npm run build` passes.

**Backlog changes:**
- New items:
  - B-204 (done), B-205 (done)
  - B-206: DCF defaults call ADBE 284% undervalued
  - B-207: the screener's P/E basis isn't labelled
  - B-208: a past event appears in Coming up
  - B-209: sector drift treats "ETF" as a sector
- Evidence added:
  - B-121: the trader's top recommendation, a filing status for holdings (unfiled or late 10-Q, NT 10-Q, new 8-Ks)
  - B-108: a stale after-hours line on a holiday
  - B-203: the remaining causes

## For the trader to re-check next round

- **B-204:** on a normal night, the VIX gauge's date and change should match its daily bar. Check that the UI rounds its `last` (the API shows 28.290000915527344). `/api/history/^VIX` still includes the 11-26 bar.
- **B-205:** LYV's net margin should be negative. QSR's net income and margin are lower now, which is intended.
- **B-202:** check the screener EPS TTM of BYND (≈ −16.5) and ALIT (≈ −38.7), and CRC's stock-page EPS TTM (−5.67). Check that the screener rebuild finishes after a restart.

## For a human

- **B-179 (sim look-ahead on reversal days):** still open, and it needs `scripts/sim.py`.
- **B-202's scope:** the B-202 commit also changed B-199's split detection, which affects the stock page (CRC and others). It's worth a look when merging.
- **SEC request load:** the screener's first rebuild after a restart now makes extra per-company SEC requests (about 2,250 companies, cached a week), paced under 10 requests per second.
- **The 11-27 half day:** the next round should trade it normally.
