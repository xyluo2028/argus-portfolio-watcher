# Round 036: trader (trading day, session 2026-12-10)

## Account
From `python scripts/sim.py status` after the round (no trades, so it's the same as before):

| | |
|---|---|
| Account value | **$9,391.12**, −6.09% since 2026-11-13 (−$145.21 on the session, −1.52%) |
| SPY over the same sessions | about −6.75% (sim base implied by r035's −3.93% at 724.75; now 703.50). That puts the account about 0.66 pp **ahead** of SPY, from 0.71 pp behind |
| Argus performance card | −6.31% vs SPY −6.53% (excess +0.22%). The method differs from `sim.py` (B-168) |
| Cash | $1,759.93 (18.7%), plus $7.22 dividends accrued |
| Realized P&L | −$431.04 |
| Positions (6) | SPY 29.6%, XLV 12.1%, LNG 11.0%, META 10.9%, TMUS 9.0%, INTU 8.5% |
| Trades | 19 in total, none this session |

## What I did
**Market.** CPI came in exactly on consensus: core 0.2% m/m and 2.9% y/y, headline −0.1% and 3.7%, jobless claims 193K against 192K expected. The market still sold off hard:
- S&P −2.91%, NDX −3.25%, RUT −2.99%.
- VIX 26.2 (+26.5%). Fear & greed 4.5, partial (5 of 7). All five components read extreme fear.
- Every sector fell. XLK fell 4.1% and is below both its 50-day and 200-day averages. Only XLP is above both.
- The 10-year yield was flat at 4.93%.

Research news for SPY gives three reasons:
- the hawkish dot plot ("8 Fed officials now see 3 more rate hikes in 2027");
- AI-credit worries ("NVIDIA falls 5%… Nscale's cash crunch"; NVDA −5.5% to 125.57);
- "A Government Shutdown Could Start Friday Night".

**Holdings.**
- **SPY** closed at 703.50 (−2.93%). That's 3.5 points above my 700 trim line (alert 13) and well below the 735 re-add line (alert 15). Neither rule fires.
- **XLV** 179.64 (−2.27%). Its re-check line is 177 (alert 12).
- **LNG** 320.84 (−0.79%), 3% under its 52-week high, with S&P 500 inclusion still ahead.
- **META** 649.34 (−0.28%), above the 560 exit. A 12-10 headline says a 2-for-1 split "arrives in January" (finding 3). Ex-dividend 12-14.
- **TMUS** 161.43 (−1.05%). SpaceX accuses the carriers of "cartel-like" behavior toward Starlink Mobile. The exit is 150. Q4 results are on 1-28.
- **INTU** 279.31 (−1.80%). The exit is 262 and the add line is 300.

All six theses are intact. Having 18.7% in cash cut the day's loss to −1.52%, against −2.93% for SPY.

**Ideas.**
- **NXPI** was first in line for the cash. It fell 4.1% on export-curb fears and another 3.7% after hours (~242). Its fundamentals are fine:
  - revenue +19.3% y/y, operating margin 32.4%;
  - P/E 19.8 against a 5-year median of 21.1;
  - target mean 301.

  But semis are breaking down, so I'm waiting for a close above 12-10's (note 39).
- **PEP** fired alert 11 (134.17 < 135). My condition for buying was "estimate cuts stop", and they haven't (note 40):
  - next-quarter EPS: 10 downward revisions in the last 7 days;
  - current-quarter EPS 2.24 against 2.43 sixty days ago.

**Decision: no trades.** I keep the cash through Friday's shutdown deadline. My rules don't fire, and buying into a −3% trend day would fill at the session mid of 714.17 against a close of 703.50, so I'd show a 1.5% loss on day one. Notes 38 (SPY, account plan), 39 (NXPI), 40 (PEP) and 41 (META) are recorded.

## Last round's changes
- **B-239 ETF look-through: partly works.**
  - Analysis Sectors (Look-through) has no "Unclassified" row and the sectors add up to 99.9%.
  - `funds_without_profile` is `[]`.
  - META via SPY is $61, and LLY via SPY and XLV is $239.
  - SPY (504 holdings), XLV (65), XLK (78) and VOO (518) all come from SEC.
  - **But** INTU and TMUS via ETFs are still $0, though SPY holds both. Only the first 100 SEC holdings get a ticker (finding 1).
- **B-012 type tile: works.** It reads "Holdings by type: ETFs 51% · Stocks 49%", and the page has no horizontal overflow at 1280 or 390 px.
- **B-038 brief macro section: partly works.**
  - The Fed line is right: "Fed +25 bp to 4.25% (12-09)".
  - On CPI day the CPI print isn't in the brief at all, neither as actual against consensus nor as "next". The section only looks ahead to 12-11 and 12-14, and those days have nothing (finding 2).

## Findings

### 1. SEC fund holdings: only the first 100 rows get a ticker, so INTU and TMUS show $0 via SPY
- kind: bug
- severity: medium
- evidence:
  - `/api/holdings/SPY` (source `sec`, count 504) returns 500 rows, and only rows 0–99 have a `symbol`. All 400 others have `symbol: null, us_listed: false`. Examples:
    - "T-Mobile US Inc" 0.119%;
    - "Intuit Inc" 0.114%;
    - "Medtronic PLC", "Fortinet Inc", "CVS Health Corp", "Lockheed Martin Corp", "Automatic Data Processing Inc".
  - VOO is the same: 500 rows, exactly 100 with a symbol.
  - XLV has 6 of 65 unmapped and XLK 4 of 78.
  - Effect: `/exposure` `top_stock_exposure` gives INTU `via_etfs: 0.0, via: []` and TMUS 0.0, while SPY ($2,780.58) holds them. Expected about $3.2 and $3.3.
  - The Analysis footnote says "Indirect amounts only count each ETF's published top holdings, so they're a lower bound". With full N-PORT data, the real limit is the ticker mapping, so the footnote no longer describes the gap.
  - Related to B-041.
- suggestion:
  - Map every N-PORT row to a ticker. Use the CUSIP or the SEC company-tickers name match for all rows, not just the top 100.
  - Don't set `us_listed: false` when the match was never attempted.
  - Then update the footnote.

### 2. On CPI day the brief's macro section drops the CPI print altogether
- kind: bug
- severity: medium
- evidence: `/api/brief/bot0-sim` → `macro`:
  - `{"fed_decision": {... "text": "Fed +25 bp to 4.25% (12-09)"}, "upcoming": [], "days": ["2026-12-11","2026-12-14"], "lines": ["Fed +25 bp to 4.25% (12-09)"]}`
  - The calendar in `/api/market-context` has the actuals: Core CPI 0.2% (consensus 0.2%), 2.9% (2.9%); CPI −0.1% (−0.1%), 3.7% (3.7%); claims 193K (192K).
  - The Dashboard's Coming up and `/api/events` `macro` are the same: only the Fed line.
  - Yesterday the brief said "Next: Core CPI Thu 12-10 08:30, consensus…". Once the print is out, it disappears instead of showing the result.
- suggestion: add the last session's major releases with actual against consensus, e.g. "CPI 12-10: core 0.2% m/m (cons 0.2%), 2.9% y/y (2.9%): in line". Keep them while they're within the brief's lookback. When the next two days have nothing major, say "no major releases".

### 3. Announced stock splits aren't tracked: META "2-for-1 in January", and `sim.py` has no split handling
- kind: feature
- severity: medium
- evidence:
  - The META Research news has a 12-10 headline, "Meta's 2-for-1 Stock Split Arrives in January". Nothing else in Argus has a date or ratio:
    - `/api/events` has no split kind;
    - `split_warnings: []`;
    - nothing on the stock page.
  - `grep split scripts/sim.py` finds nothing.
  - B-140 covers a split after it happens. But `sim.py` values positions at the session close times its own qty. On the split day META ($1,024, 10.9%) would read as roughly −50% unless the qty is adjusted.
- suggestion:
  - Add announced splits (Yahoo or Finnhub calendar) to events and the brief for held and watchlist symbols, with ex-date and ratio.
  - Make `sim.py` apply a split on its ex-date: qty × ratio, avg cost ÷ ratio. Do it before January.

### 4. Economic calendar still raises a red error for a holiday-week edge day, and the last week looks thin
- kind: ux
- severity: low
- evidence:
  - The Markets red error box and `market-context.errors.events` both say "Nasdaq calendar: no rows for Thu 12-31".
  - The key view's last row is 12-23. Nothing is listed for 12-24 → 12-31, not even the weekly jobless claims.
  - Earlier rounds flagged 12-11 and 12-14 as missing. Those days now show nothing and no warning.
  - Same class as B-217; adding evidence.
- suggestion: show this as a grey "no releases listed for …" line, not an error. Check whether the holiday-week releases (claims on Wed 12-23 or Thu 12-31) really have no rows.

### 5. The screener build seems to start on first request, not at server start
- kind: perf
- severity: low
- evidence:
  - Preflight had already seen breadth "building" after the restart.
  - When I first hit `/api/market-context` at ~02:13 UTC, it said "screener universe building (share bases), started under a minute ago". At 02:16 it said "started 4 min ago".
  - So my first Markets visit, long after the restart, still faces a 10–15 minute wait.
  - Evidence for B-212.
- suggestion: start the universe build in the background at server start.

### 6. A buy on a trend day fills far from the close
- kind: feature (sim)
- severity: low
- evidence:
  - `sim.py price SPY`: high 725.58, low 702.75, so mid 714.165 against close 703.50. A buy today would show −1.5% at once.
  - NXPI: mid 253.36, close 251.26, after hours ~242.
  - The mid rule is known and accepted. But on −3% days it makes "buy the dip" decisions systematically worse than the close the user actually sees.
  - Argus has no way to show what the fill will be next to the close (B-168, B-179 family).
- suggestion: put the next fill estimate next to the close on the stock page or the brief (a "fill vs close" gap).

### 7. `/api/events` marks a sold position as `held: true`
- kind: bug
- severity: low
- evidence:
  - `/api/events` upcoming has `{"symbol":"NVDA","kind":"dividend_pay","date":"2026-12-23","held":true,"amount":1.07}`, but NVDA was sold on 12-03.
  - The amount is right: I held NVDA through the 12-02 ex-date, and Analysis shows "NVDA · sold, 2026 received $1.07".
  - But `held: true` contradicts the portfolio, and the Dashboard's Coming up (correctly) leaves it out.
- suggestion: use a separate flag (`entitled: true` or `held_on_ex_date`) and keep `held` for current positions.

### 8. Positive tone on a headline about the stock falling
- kind: bug
- severity: low
- evidence:
  - `/api/research/NXPI` news: "NXP Semiconductors (NXPI) Stock Dips While Market Gains: Key Facts" has tone positive (+1).
  - `/api/research/META`: "Meta's 2-for-1 Stock Split…" is positive (fine), but "Nvidia as a Board Issue…" appears first in META's feed (`about: false`, so it's correctly flagged).
  - Same class as B-226 and B-230; adding evidence.
- suggestion: in the lexicon, treat "dips", "falls", "slides" as negative even when the headline also says "market gains".

## Notes on tools
- **Screenshots:** `scripts/screenshot.py` needs `PLAYWRIGHT_BROWSERS_PATH=/opt/pw-browsers` and `uvx --from playwright==1.63.0` to match the installed chromium-1243. Plain `uvx --from playwright` looks for chromium_headless_shell-1259, which isn't installed. This may also help the frontend browser-test item in r035.
- **Timings:**
  - `/api/brief/bot0-sim`: 7.1 s cold.
  - `/api/holdings/XLK`: 11.9 s cold, SPY 7.0 s.
  - `/api/research/NXPI`: 2.9 s.
  - Pages render in under 0.2 s after load.
