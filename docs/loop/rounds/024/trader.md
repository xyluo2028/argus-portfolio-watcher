# Round 024: trader (trading day, session 2026-11-24)

## Account

From `python scripts/sim.py status` after the round's trade:

| | |
|---|---|
| Account value | **$9,451.25**, −5.49% since the 11-13 start |
| SPY since start | −4.50% from my 11-13 fill (752.66 → 718.78); −4.72% close to close (754.37 → 718.78). The account is about 1.0 pp behind (`/performance` excess −0.99%). |
| Session | +$16.33 before the buy (+0.20% on invested; SPY −0.49%). After the INTU fill: +$14.47 (+0.18%). |
| Cash | $625.63 (6.6%) |
| Realized P&L | −$203.49 |
| Trades | 11 |

| Position | Weight | Value | Unrealized P&L |
|---|---|---|---|
| SPY | 24.0% | $2,264.23 | −4.50% |
| XLV | 12.5% | $1,177.96 | −1.84% |
| ADBE | 12.2% | $1,156.25 | −3.65% |
| LNG | 10.1% | $957.30 | −4.27% |
| META | 9.8% | $929.79 | −7.02% |
| TMUS | 9.3% | $879.65 | −2.26% |
| INTU (new) | 8.4% | $798.11 | −0.23% |
| NVDA | 7.0% | $662.34 | −5.38% |

That's 8 positions. The largest single stock is ADBE at 12.2%, and SPY (an index ETF) is at 24%. House rules are met.

## What I did

**Market (`/api/market-context`, 11-24):**
- The S&P 500 fell 0.50% and the Nasdaq 100 fell 1.99%. XLK fell 3.26% and is down 14.3% over a month.
- The day was defensive. XLV rose 2.95%, XLP 1.66% and XLRE 1.31%.
- Fear & greed is at 5.1 (partial, 5 of 7 parts), extreme fear. VIX is 26.4.
- Six of 11 sectors are above their 50-day average and five are above their 200-day.
- Consumer confidence was 103.3 against a 92.4 consensus.
- Core PCE, GDP and durable goods come out 11-25 at 08:30. The FOMC meets 12-09.
- From the news: the AI sell-off came back on NVDA governance questions and tariff talk.

**Holdings:**
- **NVDA** fell 5.9% to 155.38, giving back part of Monday's +31%. It's still above my 145 exit (alert 8), so I'm holding. Note 13 said to add only if it holds above 156.93 through PCE. It closed below that level, so no add.
- **ADBE** rose 3.6% and **XLV** rose 3.0%. Both theses are intact.
- **META** fell 1.3% and is the weakest holding at −7.0%. It's still above its 560 exit.
- **TMUS** goes ex-dividend 11-25 ($1.02/share, about $5.36; brief `dividends_upcoming`).
- **LNG** is flat.
- **SPY** is at 718.78, still below the 733 trigger (alert 7) for re-adding the shares I trimmed. No alerts fired and no theses are due.

**Ideas:**
- Screen (POST `/api/screener`): market cap ≥ $20B, P/E TTM 6–18, latest-quarter revenue growth ≥ 8%, TTM operating margin ≥ 15%, ROE TTM 12–200%. It returned 11 names: MU, EOG, ADBE, EXPE, GOOGL, VST, INTU, MLM, NFLX, CRM, FTI.
- **GOOGL** looked cheap at P/E TTM 14.6 (0th percentile of its range). Research shows that TTM includes a Q2 2026 net income of $112B on $120B revenue, a one-off gain. Next year's EPS consensus (14.90) is below TTM EPS (19.16). The 0y EPS estimate was cut 45 times in 30 days. Passed; this led to finding 4.
- **INTU** met the condition in my note 9. It built a base above 270 for three sessions after its report (lows 269.33 / 272.26 / 270.70). On 11-24 it rose 1.4% while the Nasdaq 100 fell 2%.

**Trade:**
- **BUY INTU 2.8563 @ 280.0732** ($799.97). The session ranged 270.70–289.45 and closed at 279.42.
- Why:
  - The post-report base held, and it showed relative strength on a down tech day.
  - P/E TTM is about 15 (0th percentile of its own history; band median 56) and forward P/E about 10.4.
  - FY27 EPS consensus is 22.95 and barely moved after the report. FQ1 revenue grew 12% YoY.
  - The median analyst target is 339.5.
- Risks I accept: software multiples are compressing, the current quarter's EPS was cut 19 times in 30 days, insiders sold, and it adds to my software exposure next to ADBE.
- The thesis is note 14 (review 12-08). Alert 9 is the exit (≤ 262) and alert 10 is the add trigger (≥ 300).

**No other trades.** I kept $626 cash ahead of PCE in an extreme-fear tape.

## Last round's changes

- **B-192 (screener P/E for a TTM loss): works.**
  - ESRT has `pe_ttm: null` with `eps_diluted_ttm` −0.01. The value prints as −0.010000000000000009, a cosmetic float artifact.
  - QSR is 17.57 and LNG is 19.90, unchanged apart from price.
  - The programmer worried HLIT might be a false null. It isn't: its TTM EPS really is −0.30 (0.13 − 0.02 + 0.07 − 0.48). But the same row's `net_income_ttm` (+$9.3M) and FY net income are on another basis (finding 2).
- **B-174 (same-day buys no longer dilute the day's return): works.**
  - After the INTU buy, `totals.benchmark_day_pct` is −0.486%, equal to SPY's close-to-close move (722.29 → 718.78). The phone Dashboard tile shows "+0.18% / −0.49%".
  - Day % (0.1806%) equals the 11-24 `/performance` step: (8825.62 − 799.97 − 8011.17) / 8011.17.
  - The 11-16 (−1.27%) and 11-18 (−1.75%) steps now include each buy's fill-to-close move. That is consistent with treating the fill as the cost, and it looks right to me. `/performance` TWR (−5.49%) matches `sim.py`'s −5.49%.
- **B-193 (screener truncation and paging): works.**
  - Responses carry `matches`, `offset`, `limit` and `truncated` (2,054 matches, `truncated: true` at limit 15).
  - `symbols: ["BRK.B", …, "FOO"]` returned BRK-B and `symbols_not_matched: ["FOO"]`.
  - The Screener page has the symbols box.
- **ROE-sorting oddity: confirmed, and it's wider than ROE.** See finding 1.

## Findings

### 1. Screener net income 1000x too large when revenue is missing: 83 stocks at P/E below 1, top of every P/E and ROE sort
- kind: bug
- severity: high
- evidence:
  - The query was POST `/api/screener` with `{"symbols":["RCMT","REAL","MDLN"]}`. For all three, `revenue` is null:
    - RCMT: `net_income` 16,334,000,000 against a $228M market cap; `roe_pct` 30,844; `pe` 0.014; `pe_ttm` 0.014. `net_income_prev` is also 13.3B.
    - MDLN (Medline): `net_income` 1,157,000,000,000 ($1.16 trillion), while `net_income_prev` is 1,163,000,000. ROE 9,804%, P/E 0.045.
    - REAL (TheRealReal): `net_income` 41.8B against a $1.4B market cap; P/E 0.034. It lost money (`eps_diluted_ttm` −0.28, negative equity).
  - `{"filters":{"pe":[0,1]},"limit":500}` returned 83 matches. 37 of them have `revenue: null`, among them MRM, ENLV, LBRA, BDTX, STLN, SNFCA, VSA and NIVF.
  - Sorting ROE descending with market cap ≥ $1B puts MDLN first. Sorting P/E ascending puts REAL and MDLN first.
- expected:
  - Net income in dollars, and either null or a correct P/E.
  - This is the mirror image of B-005 / B-047, where values were ÷1000. Here they are ×1000, and they seem to slip past the plausibility check whenever revenue is missing.
- suggestion:
  - In the row build, reject net income that is implausible against market cap or equity when revenue is null (for example |NI| > market cap, or > 5× equity), or rescale it ÷1000.
  - Apply the same rule to `net_income_prev` and the TTM figures.

### 2. Screener mixes bases in one row: HLIT net income (FY and TTM) positive while its EPS and the statements show a loss
- kind: bug
- severity: medium
- evidence:
  - POST `/api/screener` `{"symbols":["HLIT"]}` gives:
    - FY2025 `net_income` 1,216,000, `pe` 870, `earnings_growth_pct` −96.9;
    - `net_income_ttm` 9,334,000 and `roe_ttm_pct` +2.49;
    - but `eps_diluted_ttm` −0.30 and `pe_ttm` null.
  - `/api/financials/HLIT?period=annual` gives FY2025 net income −43,310,000 (EPS −0.38).
  - The four quarters through 2026-10-02 sum to −35.19M (14.64 − 2.32 + 7.31 − 54.82).
  - `/api/fundamentals/HLIT` has ROE −9.55% and net margin −7.0%.
  - The screener figure is probably income from continuing operations, while the statements use total net income.
  - The result is a row that passes "net margin > 0" and "ROE > 0" screens for a company that lost money. Its P/E is 870 on a loss year.
- suggestion:
  - Use the same net-income concept as the statements (and as the EPS in the same row).
  - Or show both with labels ("continuing ops").
  - B-192's one-basis rule should cover net income vs EPS within a row.

### 3. `/api/history` adds a provisional 11-24 bar with no volume hours after the close
- kind: ux
- severity: low
- evidence:
  - At 02:13 UTC 11-25, `/api/history/SPY?period=1mo` (and NVDA, GOOGL) ends with an 11-24 bar marked `"provisional": true, "v": null`, built from the quote. Yahoo's real bar hadn't arrived five hours after the close.
  - This is the B-134 fallback working as designed. But the bar has no volume, and any volume-based read of the session is blank.
- suggestion:
  - Fill `v` from the quote's day volume if the provider has it.
  - Otherwise label the gap in the chart's readout ("volume pending").

### 4. P/E TTM and its valuation-band percentile treat one-off gains as earnings (GOOGL "0th percentile" at 14.6)
- kind: feature
- severity: medium
- evidence:
  - The value screen above surfaces GOOGL at P/E TTM 14.6, and Research → valuation shows percentile 0.0 (band min 17.0).
  - The same Research payload shows Q2 2026 net income of $112.2B on $119.8B revenue (+298% YoY).
  - `/api/fundamentals/GOOGL`: net margin 50.0% against operating margin 33.3%; `eps_forward` 15.30 is below `eps_ttm` 19.16.
  - Without digging, a value screen or the band says "cheapest in 5 years". On operating earnings it is about 18–19x.
  - The same pattern almost made me buy on a misleading number.
- suggestion:
  - Flag a row or the band when TTM net income exceeds operating income by a wide margin (for example net margin more than 1.3× operating margin) with a hint like "TTM includes non-operating gains".
  - Optionally add a P/E on operating income after tax (EV/EBIT-style) column.
- decision it changes: whether a value screen's top names are cheap or just carrying one-off gains.

### 5. Screener universe was unbuilt again this round; market breadth unavailable until I ran a screen
- kind: ux
- severity: low (known B-027; new evidence only)
- evidence:
  - GET `/api/screener` at the start of the round returned `built: false, building: false`.
  - My first POST started the build (`progress: "SEC ticker map"`). It finished in about a minute.
  - Until then, `market-context.errors.breadth` said "needs the screener's universe".
- suggestion: B-027 as filed (build on startup in the background job).

### 6. Alerts created through the API key are labeled `created_by: "ui"`
- kind: bug
- severity: low
- evidence:
  - POST `/api/alerts` with `Authorization: Bearer <bot0 key>` returned `"created_by": "ui"` for alerts 9 and 10.
  - Earlier alerts made through the CLI say `"cli"`.
  - A user auditing what a bot did can't tell a bot-made alert from one they clicked.
- suggestion: when the request is authenticated by an API key, record `api` (or the key's name).
