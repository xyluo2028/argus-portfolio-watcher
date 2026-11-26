# Round 025: trader (trading day, session 2026-11-25)

## Account

From `python scripts/sim.py status` at the end of the round. I made no trades, so the figures are the same as at the start.

| | |
|---|---|
| Account value | **$9,444.71**, −5.55% since the 11-13 start |
| SPY since start | −4.78% from my 11-13 fill (752.66 → 716.70); −5.00% close to close (754.37 → 716.70). `/performance`: TWR −5.56%, benchmark −4.78%, excess −0.78 pp. |
| Session | −$6.54 (−0.07%; invested-only day P&L −$5.75, −0.07%) vs SPY −0.29%. That narrows the gap by about 0.2 pp. |
| Cash | $625.63 (6.6%), plus $5.36 TMUS dividend accrued (ex 11-25) |
| Realized P&L | −$203.49 |
| Trades | 11 (none this session) |

| Position | Weight | Value | Unrealized |
|---|---|---|---|
| SPY | 23.9% | $2,257.68 | −4.78% |
| XLV | 12.4% | $1,171.33 | −2.39% |
| ADBE | 12.3% | $1,159.98 | −3.33% |
| LNG | 10.3% | $976.64 | −2.34% |
| META | 10.2% | $961.43 | −3.86% |
| TMUS | 9.3% | $874.13 | −2.87% |
| INTU | 8.2% | $776.11 | −2.98% |
| NVDA | 6.7% | $636.42 | −9.08% |

That's 8 positions. The largest single stock is ADBE at 12.3%, and SPY is at 23.9%. House rules are met.

## What I did

**Market (`/api/market-context`, as_of 11-25):**
- The session was a reversal day. The S&P 500 fell 0.25% to 7,182.78, but SPY's range was 695.45–718.43 and it closed near the high at 716.70. The Nasdaq 100 fell 0.64% (−10.1% over a month). The Russell 2000 rose 0.71%.
- Money rotated out of AI. XLK fell 0.83% (−15.0% over a month, below its 50d and 200d). XLB rose 2.07%, and XLRE, XLC, XLI, XLE and XLF each rose 0.7–0.9%.
- 7 of 11 sectors are above their 50-day average and 7 above their 200-day (6 and 5 last round).
- VIX rose to 28.3 (inverted versus the 3-month VIX). Fear & greed is 2.2, extreme fear (partial: 5 of 7 parts; breadth missing, B-027).
- The 10-year yield fell to 4.85%.
- Macro data on 11-25:
  - GDP 4.3% against a 3.4% consensus.
  - Core PCE 0.3% m/m, in line. Core PCE y/y 3.3% against 3.2%.
  - Jobless claims 189K against 201K.
  - Durable goods 0.2% against 0.7%.
- Next up: ISM on 12-01, payrolls on 12-04, and the FOMC on 12-09.

**Holdings (brief, `sim.py price`, Research → News, notes, alerts):**
- **NVDA** fell 3.9% to 149.30.
  - It traded at 141.17 intraday, below my 145 exit, but closed above it. My exit rule is close-based (note 13), so I'm holding.
  - Note 13's add condition (hold above 156.93 through PCE) failed, so no add.
  - The news got worse:
    - "S&P considers Nvidia credit downgrade over governance and 'key man' risks";
    - "The Nvidia Scandal Set Off a Chip Crackdown in Congress".
  - The mid (145.77) is 2.4% below the close, so selling now would have meant selling at the low end of a reversal day.
  - I wrote note 15 (review 12-02): sell all on a close below 145.
- **INTU** fell 2.8% to 271.72. It's still above its 262 exit (alert 9), and the thesis (note 14) is intact.
- **META** rose 3.4%, **LNG** 2.0% and **ADBE** 0.3%. **TMUS** is flat and went ex-dividend; $5.36 accrued.
- **XLV** fell 0.6%, a give-back in the rotation.
- **SPY** at 716.70 is still below my 733 re-add trigger (alert 7).
- No alerts fired and no theses are due.

**Ideas (screener POST, after the universe built):**
- Filters: market cap ≥ $20B, P/E TTM 6–20, latest-quarter revenue growth ≥ 5%, TTM operating margin ≥ 15%, ROE TTM 12–200%.
- It returned 25 names. Ones I don't already hold: SPG, NXPI, SCCO, ROP, RCL, PEP, FTI, ORCL, ACN, CRM, MLM, NFLX, VST, GOOGL, EXPE, STZ, TROW, EOG, MU, THC, EXE.
- **PEP** is a defensive candidate:
  - P/E TTM 18.1 (5th percentile of its band), forward 16.75, yield 4.0%, beta 0.28. It's above its 50-day (134.5) and at its 200-day (144.9).
  - Against it: the 0y EPS estimate was cut 19 times in 30 days, and the median target (140.5) is below the price.
  - Passed. I set alert 11 at ≤ 135.
- **MLM**: EPS TTM 37.79 against forward 17.80, so its TTM P/E of 14.2 is a one-off (B-196 pattern). Passed.
- **SCCO** is down 27% in a month and below both averages. Passed.
- **RCL** is above its 50d and 200d with a forward P/E of 15.3. Added to the watchlist.
- Added PEP and RCL to the `candidates` watchlist.

**Decision: no trades.**
- No exit rule triggered on a close, and no entry condition was met (SPY < 733, INTU < 300, NVDA add failed).
- The candidates I found have falling estimates or one-off earnings.
- I'm keeping $626 in cash as dry powder for the SPY re-add, in an extreme-fear tape ahead of payrolls.

## Last round's changes

- **B-047 / B-195 (screener net income scale and proxy figures): works.**
  - POST `/api/screener {"symbols":[…]}` gives:
    - RCMT: P/E 13.91, P/E TTM 12.93, net income $16.3M;
    - HLIT: P/E null, P/E TTM null, NI FY −$43.4M;
    - REAL: NI −$81.6M;
    - MDLN: null;
    - BANR: P/E 13.09.
  - P/E between 0 and 1 now has 37 matches (41 last round). Those I sampled have positive EPS. Several look like real one-offs (CYH) or foreign filers, for example HAO with `eps_diluted` 3385.53.
  - **LYV, COHR and BILL losing their full-year P/E is right on the EPS basis.** Their FY diluted EPS is −0.24, −0.52 and −0.07. But each row still carries positive `net_income` (LYV $496M, `roe_pct` 108.6%; COHR $49.4M; BILL $23.8M), so the rows still mix bases (see finding 3).
  - **BYND's EPS TTM is still +32.91, and it's worse on the stock page** (finding 1).
- **B-198 (API-key writes recorded as `api`): works.**
  - New note 15: `created_by: "api"`. New alert 11: `created_by: "api"`. Older items keep `ui` / `cli`.
  - My INTU trade (txn 11) shows `source: "ui"`. It was placed before B-198 shipped, so that's expected.
- **B-027 (screener universe): still unbuilt at the round's start** (`built: false, building: false`), and `market-context.errors.breadth` was set. My first POST started the build ("SEC ticker map"), and it was ready about a minute later.

## Findings

### 1. BYND reverse split mixes EPS bases: stock page P/E TTM 0.1, EPS TTM $68.26, net margin 124% for a loss-maker
- kind: bug
- severity: high (wrong numbers in the headline valuation of a stock page and the screener)
- evidence:
  - `/api/financials/BYND?period=quarterly`, diluted EPS by quarter:
    - 2025-09-27: −37.96 (NI −$97.0M);
    - 2025-12-31: **72.70** (`eps_diluted_derived: "annual_less_ytd"`, NI +$409.0M);
    - 2026-03-28: −0.06 (NI −$28.5M);
    - 2026-06-27: −0.06 (NI +$16.4M);
    - 2026-09-26: −4.32 (NI −$82.8M).
  - Implied shares are 2.6M, 5.6M, 475M, 475M and 19M, so the series mixes pre- and post-reverse-split figures:
    - the 10-Qs for Q1–Q2 2026 are unadjusted;
    - the Q3 2026 10-Q and the restated 2025 figures are adjusted;
    - Q4 2025 is "adjusted annual minus unadjusted YTD".
  - `/api/fundamentals/BYND`: `eps_ttm` 68.26 (= 72.70 − 0.06 − 0.06 − 4.32), `pe_ttm` 0.065. Also `net_margin_pct` 124.1 and `operating_margin_pct` 115.1 (the latter from Finnhub).
  - The stock page (/t/BYND) shows "EPS (TTM) $68.26 · SEC, 4Q to 2026-09-26", "P/E (TTM) 0.1" and "Net margin 124.1%".
  - The page's own earnings table shows the problem side by side: Q1–Q2 2026 "EPS (dil.) −0.06" next to "EPS est. −3.21 / −2.45" and "EPS actual −3.00 / −2.70" (post-split).
  - The screener row has `eps_diluted_ttm` 32.91 against `net_income_ttm` −$288M.
- suggestion:
  - When a quarter's implied share count (NI ÷ EPS) jumps by more than about 3× against its neighbours, treat it as a split boundary. Rescale the earlier EPS by the ratio (the later filing's restated values give it), or drop EPS TTM and P/E and show "split: EPS bases differ".
  - Never derive Q4 EPS by annual − YTD across a split.
  - Related to B-140, but this case is SEC EPS, not price history.

### 2. Reversal days: sim mid far below the close, and the price alert can't express "close below"
- kind: feature
- severity: medium
- evidence:
  - `sim.py price` for 11-25:
    - SPY: mid 706.94, close 716.70 (−1.4%);
    - META: mid 589.39, close 609.89 (−3.4%);
    - NVDA: mid 145.77, close 149.30.
  - NVDA traded at 141.17, below my alert 8 (`price_below` 145, "Price at or below $145.00", kind source "quote"). It didn't fire (`alerts_fired: []`), presumably because nothing evaluated during the dip.
  - My exit rules are written as "close below X", and Argus has no alert kind for that. The label doesn't say whether it means intraday or last price, so I can't tell whether a non-fire means "never touched" or "nobody looked".
- suggestion:
  - Add a `close_below` / `close_above` alert kind evaluated once on the settled close.
  - Label `price_below` as "last price (checked while quotes update)".
  - The second half of the evidence (fills at the mid while the close is visible) is B-179's ground, for a human.

### 3. Screener rows still mix the net income basis with EPS (LYV ROE 108%, COHR/BILL positive NI with negative EPS)
- kind: bug
- severity: medium
- evidence:
  - POST `/api/screener {"symbols":["LYV","COHR","BILL"]}` gives:
    - LYV: `net_income` $495.97M, `roe_pct` 108.6, but `eps_diluted` −0.24 and `eps_diluted_ttm` −0.17. Its `net_income_ttm` (+$151M) is also positive against a negative TTM EPS.
    - COHR: `net_income` $49.4M, `eps_diluted` −0.52.
    - BILL: `net_income` $23.8M, `eps_diluted` −0.07.
  - B-195 correctly dropped their P/E. But "net margin > 0" and "ROE > 15%" screens still pass them, and LYV ranks near the top of an ROE sort.
  - Likely causes: NCI (LYV), preferred dividends (COHR) and other basis gaps.
- suggestion:
  - Compute net margin, ROE and ROA from net income attributable to common, consistent with the EPS in the same row (as B-185/B-192 did for P/E).
  - Or null them when the NI sign disagrees with the EPS sign.

### 4. Screener universe again unbuilt at round start, so no breadth and fear & greed partial
- kind: ux
- severity: low (known B-027; new evidence only)
- evidence:
  - GET `/api/screener` at 02:13 UTC returned `built: false, building: false`.
  - `market-context.errors.breadth` said "needs the screener's universe".
  - Fear & greed is computed from 5 of 7 parts (missing "Price strength" and "Price breadth").
  - The build started only with my first POST, and it was built about a minute later.
- suggestion: as filed (start the build at server startup).

### 5. NVDA headlines in the brief and Research → News are mostly about other companies
- kind: ux
- severity: low (sibling of B-059, which is about the tone counts)
- evidence:
  - The brief's `headlines.NVDA` has 3 items: "Dow Jones Futures Rise…", "Vertex Pharmaceuticals Has Turned $10,000 Into $61,660…" and "Why CleanSpark Stock Was a Winner on Wednesday".
  - `/api/research/NVDA` news: of the top 15, about 5 are about Nvidia. The rest include Coca-Cola dividends, an Applied Digital lease and a SpaceX/Tesla merger.
  - On a day the S&P credit-downgrade headline mattered, I had to scroll past the noise to find it.
- suggestion:
  - Rank or filter a symbol's news by whether the headline or summary mentions the ticker or company name.
  - Show those first in the brief's 3 headlines.

### 6. An unknown URL renders an empty page
- kind: ux
- severity: low
- evidence:
  - `scripts/screenshot.py /stock/BYND` rendered the header and nav with a completely blank body. There was no "page not found" and no link to /t/BYND.
  - The correct route is `/t/:symbol`.
- suggestion:
  - Add a not-found view.
  - Map a URL like `/stock/X` or `/X` to `/t/X`.
