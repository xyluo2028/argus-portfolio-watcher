# Backlog

Every finding from the trader bot's rounds (and, up to round 016, the three investor agents'
reviews), deduplicated. The round lead keeps this file; see `README.md` for how items are picked.

Format, one item per heading, newest IDs at the bottom of their section:

```markdown
### B-001 Short title
- kind: bug | ux | perf | feature | removal · severity: high | medium | low
- reported by: trader r017 (earlier items: macro r001, income r002 ...)
- evidence: one or two lines, or a link to the round report
- acceptance: what "done" means (written when the item is picked)
- status: open | in progress rNNN | done (rNNN, <commit>) | blocked: <reason> | won't do: <reason>
```

## Open

### B-001 Run tests and the frontend build on every push (CI)
- kind: ux · severity: medium
- reported by: seed (docs/deployment.md, "Should do" #9)
- evidence: nothing checks the loop's pushes besides the loop itself
- note: pushing a new `.github/workflows/` file can be refused for the loop's GitHub access; if so, mark it blocked and leave the workflow file for a human to add
- status: open

### B-002 Check every page at phone width
- kind: ux · severity: medium
- reported by: seed (docs/deployment.md, "Should do" #12), macro r001, income r001, multibagger r001, macro r003, income r003, multibagger r003, macro r005, multibagger r005, income r006, macro r006, macro r008, multibagger r013, income r013, macro r013, income r014, macro r015, income r015, macro r016, income r016, trader r017, trader r035, trader r039, trader r049
- evidence: pages were mostly designed and checked at desktop width. r001 at 390 px: Markets is 5,418 px tall
  with one gauge per row and clips the sector and calendar tables; Analysis tables (stress, dividends) and the
  Screener results table clip after the first columns; yield-curve end labels overlap on desktop
  (rounds/001/investor-macro.md, investor-income.md, investor-multibagger.md). r002: at 390 px duplicate calendar
  names (CPI / CPI, Core CPI / Core CPI) can't be told apart because Previous is cut off; name them MoM/YoY
  server-side (rounds/002/investor-macro.md #7)
- r003: phone-width Dashboard holdings table shows only symbol and name (macro r003 #8); Screener filter rows wrap onto two lines (multibagger r003); Dividends/Analysis tables still cut off (income r003)
- r004: Markets at 390 px shows nine full-width gauge cards before fear & greed; Markets tab off-screen in the nav (macro r004 #9)
- r005: stock page peers table and Events row cut off at phone width (multibagger r005)
- r006: Analysis at 390 px: stress scenarios show name and window but not the loss or $ change; factor table shows labels only; correlations clipped (income r006 #5); Markets 5,756 px tall (macro r006)
- r007: Analysis at 390 px still hides the dividend income column and stress losses (income r007 #8); Markets and Dashboard no horizontal overflow (macro r007)
- r007: stock-page Events table at 390 px squeezes the amount column ("≈ $22.79" only visible by scrolling) and clips long EPS text (developer r007)
- r008: Markets 5,900 px tall and Dashboard 2,606 px at 390 px; no horizontal overflow (macro r008)
- r013: Dashboard Coming up and Holdings tables cut off at 390 px with no scroll hint (multibagger #8); Analysis factor and dividend tables hide number columns (income #6); Dashboard holdings clipped (macro)
- r014: Analysis at phone width still hides income columns
- r015: Markets at 390 px overflows horizontally because the error banner prints an unbroken Nasdaq URL (macro #3); Analysis Stress scenarios at 390 px show only the name and a cut-off date column, every loss figure off-screen (income #3)
- r016: at 390 px the Stress table still hides every loss figure (income r016)
- r017: at 390 px the Dashboard Holdings table puts Price, Value and P&L behind a sideways scroll
- r035: Markets calendar at 390 px shows Date, Time and Release only; the FOMC actual 4.25% is off-screen (rounds/035/trader.md #2)
- r037: Dashboard Coming up clips the amount column at 390 px (split out as B-246)
- r039: Markets at 390 px stacks the 9 gauge cards one per row (~1,200 px) before anything else (rounds/039/trader.md #5)
- r049: `/compare` at 390 px with five symbols shows the indicator names, SPY and a sliver of the next column, so two companies can't be seen together (rounds/049/trader.md #5)
- status: open

### B-003 Header badge says "no Finnhub key" when the stream is only switched off
- kind: bug · severity: low
- reported by: cloud smoke test (2026-10-21)
- evidence: with `ARGUS_STREAM=off` and a working key (quotes come from Finnhub), the badge reads
  "polling each minute (no Finnhub key)"; `frontend/src/components/LiveBadge.tsx` shows that text
  for every `stream.state === "disabled"`, and `backend/argus/live.py` doesn't say why it's disabled
- status: open

### B-004 Markets, Screener and Watchlist are hidden until a portfolio exists
- kind: ux · severity: medium
- reported by: cloud smoke test (2026-10-21)
- evidence: on a fresh instance `/markets` shows only "No portfolios yet" (`frontend/src/App.tsx`
  routes every page except `/data` to that card); market data and the screener don't need a portfolio
- status: open

### B-009 Stock page "Revenue growth, latest quarter" (Finnhub) contradicts the SEC table on the same page
- kind: bug · severity: high
- reported by: multibagger r001, still present r002, multibagger r003, multibagger r005, multibagger r006, multibagger r007
- evidence: /t/BLLN shows −12.8% (Finnhub `revenue_growth_q_yoy_pct`) above SEC quarters giving +64.4%
- r003: still present (BLLN −12.8% vs SEC +64.4%; multibagger r003)
- r005: still present (BLLN −12.8% vs SEC +64.4%; multibagger r005)
- r006: after RMBS's Q3 print the valuation card stays a quarter behind the SEC table on the same page: TTM revenue $756M (Yahoo, through Q2) vs $796M, latest-quarter growth +20.4% (Finnhub Q2) vs +22.3% (SEC Q3), EPS TTM $2.18 vs $2.43 (multibagger r006 #1; see B-079)
- r007: two days after its print RMBS card mixes Q3 EPS (2.42) with Q2 revenue $756M, Q2 growth +20.4% and FCF margin 41.4% (39.3% on one window) (multibagger r007 #2)
- acceptance: when SEC quarters are newer than the provider figures, the stock-page valuation card takes TTM revenue, latest-quarter revenue growth, EPS TTM and FCF margin from the SEC quarters (one consistent window), with the source/period shown; the card and the SEC table agree on RMBS and BLLN; FCF margin = SEC FCF ÷ SEC revenue over the same quarters (closes B-079); tests cover a provider-lagging case
- r011: Compare and the stock page show KRYS revenue growth 22.6% the day SEC's quarter printed +30.2% (multibagger r011 #5)
- status: done (r007, ce9d74f)

### B-011 VICR Q3 2025 revenue $407.7M: a mis-dated 10-K fact beats the 10-Q's $110.4M
- kind: bug · severity: medium
- reported by: multibagger r001
- evidence: `/api/financials/VICR` 2025-09-30 revenue 407,701,000; research shows +338% y/y
- status: open

### B-012 Analysis "Stocks / ETFs" tile prints the values in weight order under a fixed label
- kind: bug · severity: medium
- reported by: income r001, still present r002, income r003, trader r035
- evidence: shows 51% / 49% while stocks are 49.4%, ETFs 50.6%; `frontend/src/pages/Analysis.tsx:23-25`
- r003: still present; subtitle now reads "ETF / Stock" (income r003)
- r004: still present (income r004)
- r011: still "50% / 50%" under "Stock / ETF" (income r011)
- r035: still "Stocks / ETFs 52% / 48%" with subtitle "ETF / Stock" while `by_type` is ETF 51.8%, Stock 48.2% (rounds/035/trader.md #8)
- acceptance: each number on the Analysis tile carries its own label from `by_type` (e.g. "ETFs 52% · Stocks 48%"), so the order can never disagree with the title; works when only stocks or only ETFs are held (100% / 0% shown with labels); live on bot0-sim reads ETFs 52% · Stocks 48%; a frontend or backend test covers the ordering
- status: done (r035, ebb9736)

### B-016 Market context figures frozen up to 15 min with no fetched-at time (XLI 1D 0.00%)
- kind: bug · severity: medium
- reported by: macro r001, macro r005, macro r006, macro r008, macro r009, macro r010, macro r012, macro r013, macro r014, trader r041
- evidence: XLI `1D: 0.0` while its quote is +0.05%; `as_of` is a date only (rounds/001/investor-macro.md)
- r003: didn't reproduce (sector 1D matched quotes; macro r003)
- r005: weekend Markets header says "as of Fri 4:00 PM ET" while oil, gold, USD/JPY and BTC show Sunday-night prices with no time tag (macro r005 #2; see B-055)
- r006: Markets reads "as of Mon, Oct 26, 4:00 PM ET" while WTI, gold, USD/JPY and BTC are 10-27 overnight prices with no tag (macro r006)
- r007: oil and gold "1D" show the overnight move under "as of 4:00 PM": oil +1.37% / gold −0.33% while on 10-27 oil fell 1.8% and gold rose 0.9%; CL=F/GC=F history has no 10-27 settle, the 10-27 bar holds the overnight price (macro r007 #1)
- r008: WTI −0.98% and gold +0.57% on the cards while the 10-28 session was oil +2.9%, gold −0.6%; history's 10-28 bar is the overnight price, the settle is missing (macro r008 #2)
- r009: WTI card "+2.29%" under "Market closed as of 4:00 PM" is the overnight move; the 10-29 session was 102.78 → 102.00 (−0.76%); CL=F/gold 10-29 history bars hold the overnight price, not the settle (macro r009 #5)
- r010: with "Market closed as of Fri 4 PM", WTI 1D reads −2.52% (the Sunday overnight move) while Friday's session was +2.08% (macro r010 #5)
- r011: on a weekday evening (Mon 11-02 21:15 ET) the Markets WTI card shows −0.20% (the overnight move) on a −7.4% oil day (104.12 → 96.46); gold −0.41% on a +1.8% day (macro r011 #3)
- r013: gold card 1D −1.02% (overnight tick) while the session was +1.0% (macro #5)
- r014: on Sunday night the gold card shows futures +1.5% while Friday was −0.9% and the header says "Market closed as of Fri"
- r041: the WTI gauge read −0.19% (overnight only) on the evening of a +3.3% settle-to-settle oil day (78.34 → 80.91), with no "overnight" label; the news card below said "Oil prices settle up 4%" (rounds/041/trader.md #4)
- acceptance: after the futures' settle (or on a day off), WTI, Brent (if shown) and gold 1D on Markets, market-context and the brief show the last session's settle-to-settle move, not only the overnight move; when an overnight/extended price is shown it is labelled as such with its time, separately from the session move; each figure carries its fetched-at/as-of time; tests cover the evening case (overnight tick after a settle) and a weekend
- r043: confirmed: WTI +1.25% settle to settle (80.66 → 81.67), gold −1.14%, overnight labelled separately
- status: done (r042, e74ebfe)

### B-017 Asset-class view: bonds, TIPS, gold, commodities and cash show as "Unclassified"; no asset-class targets or duration
- kind: feature · severity: high
- reported by: macro r001, income r001, income r002 (see B-041: SEC N-PORT data has asset classes), macro r003, income r003, macro r006, macro r008, income r008, income r009, income r010, income r012, income r013, income r014, income r015, macro r015, income r016
- evidence: look-through "Unclassified" 39.3% (loop-macro) and 35.5% (loop-income); `funds_without_profile`
  lists BND/VCIT/VGIT/SCHP; can't check a bond floor or set drift targets by asset class; no rate-shock scenario
- r003: still 39.3% (loop-macro) / 35.5% (loop-income) Unclassified (macro r003, income r003)
- r004: still present (income r004)
- r005: still open (macro r005, income r005)
- r006: /t/IEF has the N-PORT holdings (maturities, coupons) but shows no weighted maturity or duration; Peers lists TLT, EDV, ZROZ (17–27y duration) next to IEF (~7y); 39.1% Unclassified (macro r006 #3)
- r007: still no duration on bond ETF pages; UUP (long dollar futures) shows asset mix "Cash 100%" (macro r007 #9)
- r008: 39.3% Unclassified (macro); bond ETFs show no duration/YTM though N-PORT maturities and coupons are loaded: VGIT WAM 5.1 y, SCHP 6.8 y, BND 8.8 y; no rates +100 bp scenario (income r008 #4)
- r009: bond sleeve 34.7% "Unclassified"; BND/VCIT/VGIT/SCHP near 52-week lows; no ±100 bp scenario though N-PORT maturities are loaded (income r009 #3)
- r010: 10Y fell 35 bp in a month; no rate scenario or duration for the bond sleeve; bonds still "Unclassified 34.7%"; "SPY −10%" barely moves bonds (income r010 #6)
- r013: no duration/rate scenario for the bond sleeve on a day the 10y fell 5.7 bp (income #4)
- r014: income estimated durations by hand from Argus history (BND ~5.4, VCIT ~5.7, VGIT ~4.8, SCHP ~4.0; ≈ −$900 on the bond sleeve per +50 bp); macro r014: 39% of the book "Unclassified"
- r015: income re-ran the by-hand duration regression (BND 5.42, VCIT 5.74, VGIT 4.80, SCHP 4.06 → −$906 per +50 bp); it predicted −$252 for the week's +13.9 bp vs −$260 actual (income #2)
- r016: income again computed bond duration by hand (predicted −$190 for +10.5 bp, actual −$209); BND "Fwd yield" 4.37% is its distribution rate, not a yield at today's rates (income r016 #1)
- status: open

### B-018 Notes (and cost alerts) aren't tied to a portfolio
- kind: feature · severity: medium
- reported by: macro r001, income r001, multibagger r001, income r003, macro r015
- evidence: `note add` has no portfolio; theses for the same symbol mix across portfolios; no portfolio-level
  thesis; `below_cost_pct` uses cost averaged across portfolios
- r003: still present; new notes are dated with the UTC date (income r003, see B-049)
- r011: loop-growth Dashboard shows loop-income's XOM alert (multibagger r011 #6)
- r015: every note still has `portfolio: null` (macro)
- status: open

### B-019 Screener has only the last calendar year: no TTM or latest-quarter growth
- kind: feature · severity: high
- reported by: multibagger r001, multibagger r003, multibagger r005, multibagger r006, multibagger r008, multibagger r009, multibagger r010, multibagger r015, multibagger r016, trader r018
- evidence: `fiscal_year: 2025` on 2026-10-20; LOAR +23% CY vs +36–39% latest quarters
- r003: misled a screen — DUOL and ODD topped it on last year's growth but are now decelerating or shrinking (multibagger r003)
- r004: XZO +62% in the screener vs +3% latest SEC quarter; COLL and HIMS likewise (multibagger r004 #4)
- r005: ADMA FY2025 +20% vs +2.0% / −0.3% in the last two quarters; NXT, XZO (multibagger r005 #5)
- r006: fifth round: LQDT FY growth +31.2% vs +8.1/+3.7/−0.9% latest quarters; HROW op. margin +11.2% vs −15.6%/−50.0%; HIMS +4.5% vs −12.9% (3 of 8 hits; multibagger r006 #8)
- r007: DUOL tops the screen on FY growth 38.7% / P/E 15.9; latest quarter +18.3% and the P/E rests on a tax gain (multibagger r007 #5, see B-071)
- r008: PSIX ranked at FY2025 +51.8% while its latest quarter is −20.5%; KVYO +31.6% is 26.4% and slowing; asks for `revenue_growth_q_yoy_pct` from SEC (multibagger r008 #4)
- r009: XZO FY +62% vs latest quarter +3%; NUTX +82% vs −13.6%; CRMD +617% with Q2 down 20% q/q; fourth round the top growth names fail research; SEC `revenue_growth_q_yoy_pct` already exists per symbol (multibagger r009 #3)
- r010: IA shows +78.6% full-year growth but the last two quarters ran +2% and +11%; COLL +23.6% but slowed to +6% (multibagger r010 #6)
- r015: XZO in the screener at FY +62% vs latest quarters +0/+3/+6%; RDDT screener P/E 38.5 (FY2025) vs 21.6 TTM on the stock page; no year label on the columns (multibagger #5)
- r016: 11 of 19 "≥25% growth" hits grow less in their latest SEC quarter; NUTX, CRK, GPOR, JOE, XZO flat or shrinking (multibagger r016 #3)
- r018: screener passed INCY as quality (P/E 19.1, op margin 29.5%, ROE 22.8%, FY2025) while TTM is P/E 64, op margin 10.4%, ROE 7.1% and Q3 2026 lost $785M; rows carry no year label (trader r018 #3)
- acceptance: (1) screener rows carry trailing-twelve-month revenue growth (latest SEC quarter vs the same quarter a year earlier, `revenue_growth_q_yoy_pct`) and the fiscal year / period each FY figure comes from, in the API, MCP and the Screener table (column header or cell label "FY2025"); (2) a filter can use the latest-quarter growth; (3) where TTM P/E or op margin is available from SEC quarters for the universe it's used or shown beside FY; if a full TTM isn't feasible in one change, ship (1)–(2) and say what's left; (4) tests cover the label and the new field
- status: done (r018, b22ab5a)

### B-020 Rows missing gross margin silently drop out of a gross-margin filter
- kind: ux · severity: medium
- reported by: multibagger r001
- evidence: APP, KLAC, DAVE, TGTX tag CostOfRevenue, not GrossProfit; no "N excluded" note
- status: open

### B-021 Two unlabeled betas; "SPY falls 10%" scenario understates risk next to the historical replays
- kind: ux · severity: medium
- reported by: income r001, income r003, macro r003, macro r006, macro r008, macro r013, income r013, trader r017
- evidence: SCHD 0.71 (fundamentals) vs 0.22 (1y risk); scenario −1.5% vs replays −14% to −25%
- r003: three unlabeled betas (SPY tile 0.14, factor loading 0.36, stock pages use Finnhub's: XOM −0.67 vs 0.17); "SPY falls 10%" −2.5% vs replays −5.7% to −26.5% (income r003 #9, macro r003)
- r006: beta 0.25 (vs SPY, 1y) next to a factor "Market" loading 0.36, neither labeled (macro r006)
- r008: GLD 0.19 on its page vs 0.85 in Risk; DBC 0.11 vs −0.40 (macro r008 #8)
- r013: beta 0.13–0.15 and 99% VaR $609 vs a −$1,648 day (realized beta ~0.38) for loop-macro; loop-income's ratio implied ~−2.3% per −10% SPY (macro #3, income #3)
- r014: income withdrew its r013 beta evidence: down-day beta equals full beta (0.157)
- r017: ADBE beta 1.46 on the stock page vs 0.185 in risk; LNG 0.04 vs −0.47, neither labeled
- acceptance (picked r017, labeling only): every beta shown (stock page/fundamentals, Risk card, factor loading, API and MCP fields) states its source and window (e.g. "Finnhub, 5y monthly" vs "vs SPY, 1y daily"), in the UI and as fields in the API; the "SPY falls 10%" scenario says which beta it uses; the scenario-vs-replay part stays open if not addressed
- status: done (r017, cac6bf4): labeling; the scenario-vs-replay gap moved to B-173

### B-022 Targets & drift card opens on "By sector" when targets are saved by position
- kind: ux · severity: medium
- reported by: income r001, still present r002, macro r003, income r003, macro r006, macro r013, income r013, macro r014, income r014
- r003: still present (macro r003 #7, income r003)
- r004: still present (income r004)
- r005: still opens on "By sector"; "Targets sum to 0.0%" (income r005)
- r006: still opens "By sector", "Targets sum to 0.0%" (macro r006)
- r011: still opens "By sector" with "Targets sum to 0.0%" (macro r011 #6, income r011)
- status: open

### B-023 Simulate and alerts can't answer income or drift questions
- kind: feature · severity: medium
- reported by: income r001, income r003, macro r003, macro r005, macro r006, macro r008, macro r012, income r016
- evidence: simulate has no income/drift after; no dividend or drift alert kinds
- r003: simulate still shows no income or drift after, buys fractional shares from a dollar amount (income r003 #8); also no beta, volatility or VaR after the trade (macro r003 #6)
- r004: macro learned only after trading that beta went 0.240 → 0.246 (macro r004 #6)
- r005: simulate has no before/after risk; `value_after` counts net cash spent as a value gain (macro r005 #6)
- r006: simulate SELL 6 GLD / BUY 24 IEF returns no risk before/after (computed by hand: vol 6.09→5.67, beta 0.255→0.236, VaR $575→$543); `value_after` drops by the $20.04 cash released (macro r006 #5)
- r007: still no before/after risk; `value_after` drops by exactly the $47.28 the trade frees (macro r007 #8)
- r008: simulate still has no risk before/after (macro r008)
- r009: `value_after` grows by the cash spent (+$201.16); no `annual_income_after` (income r009 #8)
- r016: simulate shows no income effect; its value-after includes the net cash put in (income r016 #5)
- status: open

### B-024 No cash line: targets under 100% produce phantom sells in drift
- kind: feature · severity: medium
- reported by: macro r001, macro r003, macro r006, macro r008
- r003: 1% held as cash shows as a "targets sum to 99%" warning (macro r003 #7)
- r004: still present (macro r004)
- r005: still open (macro r005, income r005)
- r006: `/drift` warns "targets sum to 99.0%" for a 1% cash target (macro r006)
- r008: drift still warns "targets sum to 99.0%" for a 1% cash target (macro r008)
- r017: see B-168 (no cash balance at all) for the broader need
- status: open

### B-026 Risk, events and the brief take 11–15 s on first load after a trade
- kind: perf · severity: medium
- reported by: income r001, still present r002 (cold `/risk` 17.7 s), income r003, macro r003, income r005, macro r006, income r008, income r009, multibagger r009, macro r010, income r010, multibagger r010, multibagger r012, macro r013, income r013, multibagger r013, income r014, multibagger r014, macro r015, income r015, multibagger r015, macro r016, multibagger r016, income r016, trader r017, trader r018, trader r043, trader r044, trader r045, trader r046
- r003: worse — cold `/risk` 33.4 s (income), 18.6 s (macro); brief 6.1 s
- r004: cold `/risk` 24.1 s (macro), 21.5 s (income); cold portfolio fundamentals 26.8 s then all 17 "pending" (income r004 #7)
- r005: cold `/risk` 15.5 s; portfolio fundamentals now 2.2 s (was 26.8 s) (income r005 #8)
- r006: first `/risk` after start 8.26 s (warm 0.64 s) (macro r006)
- r007: first /risk of the session 15.7 s (macro r007 #7) and 24.5 s (income r007 #4); later calls 0.8–3.4 s
- r008: first `/risk` 30.8 s (24.5 s r007, 13.0 s r006), then ~1 s (income r008 #5)
- r009: first `/risk` 23.4 s (income); Analysis risk card still "Loading… (the first time downloads…)" at 7.2 s with the API warm at 1.4 s (income r009 #5); cold brief 7.5 s, cold watchlist 6.4 s (multibagger r009 #8)
- r010: first `/risk` after restart 16.97 s then 1.42 s (macro r010 #4); first risk load 61.6 s (income r010 #5); first watchlist 6.2 s, first brief 3.9 s (multibagger r010 #8)
- r011: cold watchlist 6.4 s (multibagger r011 #8)
- r013: cold risk 15.6 s (macro), 21.2 s (income); watchlist 8.8 s, LOAR earnings 6.7 s (multibagger)
- r014: first risk load 25.6 s (income); watchlist first load 9.7 s (multibagger)
- r015: first /risk 20.2 s, /performance 7.7 s, summary 3.3 s (macro #5); first risk 31.5 s (income #6); brief 4.9 s (1.35 s r014), cold watchlist 7.2 s, stock-page chart still "Loading chart…" at 2.7 s (multibagger #7)
- r016: first risk load 53.5 s (income), ~15 s (macro); performance ~12 s, brief 7.7 s, watchlist 10.2 s cold
- r017: on a 5-holding portfolio the first risk load took 3.4 s
- r018: first brief load of the round 5.65 s, later 0.08 s; risk 0.90 s (trader r018 #6)
- r043: first brief call after restart 8.3 s, cached 0.7 s (trader r043 #7)
- r044: brief 9.85 s at 02:12 UTC and 10.17 s at 02:25, so not only the first call; a Finnhub `/news` read timeout is in the log near the second (suspected cause) (rounds/044/trader.md #6)
- r045: first brief call 9.67 s at 02:12 UTC, then 0.3 to 0.5 s (rounds/045/trader.md #8)
- r046: first brief 13.8 s with three other calls running; the same data took 0.02 to 0.1 s minutes later (rounds/046/trader.md #8)
- status: open

### B-027 Screener universe isn't built until someone runs a screen (breadth unavailable meanwhile)
- kind: ux · severity: low
- reported by: multibagger r001, multibagger r002 (opening the status didn't start the build), multibagger r010
- r004: still unbuilt ~3 min after start; first screen returned 0 matches without a "building" message (multibagger r004 #6)
- r010: `GET /api/screener` returned `built:false, building:false, progress:null` ~3 min after restart during the startup build; `_warm_screener` builds outside the background job, so a screen run then starts a second build (multibagger r010 #3)
- r024: universe still unbuilt at the start of the trader's round; breadth unavailable until it ran a screen (trader r024 #5)
- r025: at 02:13 UTC `/api/screener` returned `built: false, building: false`; breadth missing and fear & greed used 5 of 7 parts until the trader's first screen (trader r025 #4)
- acceptance (r025): after server start the universe build begins by itself in the background job (no screen needed); `GET /api/screener` reports `building: true` with progress while it runs, and a screen run during that build doesn't start a second one; once built, market-context breadth has no error; regression test that startup schedules the build and a concurrent screen request reuses it
- note (r025): `warm_caches` built the universe inline as its last step, after a 60 s delay and the slow warm-up steps, outside the single-flight screener job. Now `warm_screener` loads a fresh cached universe or starts the screener job immediately at startup (and first after each close); a screen during the build reuses it. Cold start: `building:true` within 5 s, built with 5342 companies, market-context `errors:{}` with no screen
- status: done (r025, ac7276c)

### B-028 Compare: PEG mostly empty (no fallback to peg_ttm); no growth/margin defaults
- kind: ux · severity: low
- reported by: multibagger r001
- status: open

### B-029 Yield gauge API returns percent-of-yield changes while the page shows bp
- kind: ux · severity: low
- reported by: macro r001, macro r006
- r004: still present (macro r004)
- r005: still open (macro r005)
- r006: 10y 1D still `−0.04` (percent of yield) in the API; card shows "−0 bp" (macro r006 #8)
- status: open

### B-030 Look-through "top stock exposure" lists a money-market fund held by DBC
- kind: ux · severity: low
- reported by: macro r001, macro r003
- r003: AGPXX still #2 single-stock exposure (macro r003)
- status: open

### B-031 Possible quarter shift in BLLN earnings rows (unconfirmed)
- kind: bug · severity: low
- reported by: multibagger r001
- evidence: Q4 2025 EPS actual 0.34 equals SEC Q1 2026 diluted EPS; no Q1 2026 report
- status: open

### B-032 Screener net income is null (not correct) for ~90 companies whose SEC frame value is a proxy-table figure
- kind: bug · severity: medium
- reported by: developer r001 (follow-up to B-005)
- evidence: the frames API serves the latest-filed fact, often the proxy's pay-vs-performance table tagged in
  thousands/millions; after B-005 LOAR, ANET, MDT, FDX, SCHW have no screener P/E, ROE or earnings growth.
  A correct value needs company facts (10-K/10-Q form) or another tag. r002: 185 of 2,726 companies with revenue
  >$100M have null net income, incl. AVGO, ANET, SCHW, IBKR, MDT, BSX (multibagger r002)
- status: open

### B-035 Calendar shows no recent actuals or surprise vs consensus; 6 h cache leaves 08:30 actuals blank
- kind: feature · severity: medium
- reported by: macro r002, macro r008, macro r016, trader r035
- r005: still open (macro r005)
- r008: no actual or outcome for the 10-28 FOMC decision anywhere; the FOMC strip still reads "October 27-28" with no outcome (macro r008 #1)
- r009: PCE/GDP actuals from 10-29 gone from the calendar the same evening (see B-034 r009) (macro r009 #1)
- r016: the calendar goes back one day, so the 11-10 CPI result isn't shown anywhere (macro r016 #2)
- r035: on 12-09 at 21:13 ET the FOMC strip still leads with "December 8-9 · projections" as upcoming, with no outcome; the decision row has actual 4.25% (rounds/035/trader.md #2)
- status: open

### B-036 Fear & greed jumps (24.6 → 38.3) when breadth loads; no component count; new-highs scored differently
- kind: ux · severity: medium
- reported by: macro r002, macro r003, macro r005, macro r006, macro r008, macro r009, macro r010, income r010, macro r012, macro r013, macro r015, macro r016, multibagger r016, trader r019, trader r039
- evidence: 22 highs vs 2 lows reads "Extreme greed" (rounds/002/investor-macro.md #4)
- r003: 27.0 with 5 readings → 39.8 with 7 within minutes; Price strength 86.7 on 26 highs vs 4 lows (macro r003 #5)
- r004: 9.5 → 27.8 when breadth loaded (macro r004 #3)
- r005: fear & greed 7.9 → 25.3 when breadth loads (macro r005 #4)
- r006: 11.7 "Extreme fear" (5 readings) → 25.4 "Fear" (7) when breadth loads (macro r006 #7)
- r007: 16.7 "Extreme fear" with 5 readings, then 29.9 "Fear" with 7 once breadth loads (macro r007 #3)
- r008: 21.0 Extreme fear (5 readings) → 33.6 Fear (7) once breadth loads (macro r008 #5)
- r009: 18.3 "Extreme fear" (5 readings) → 35 "Fear" (7) once breadth loaded; page doesn't show the reading count (macro r009 #6)
- r010: the API gave 8.5 "Extreme fear" from 5 readings, then 27.2 "Fear" from 7 once breadth loaded, with no partial flag (macro r010 #3); "S&P 500 0.0% below its 125-day average" scores 9.3 Extreme fear (income r010 #8)
- r013: 1.2 → 22.1 once breadth loaded; 'Price strength 91, Extreme greed' on a 76-up/424-down day (macro #4)
- r015: 20.8 "Extreme fear" from 5 of 7 components, 38 "Fear" once breadth loaded; still no components count (macro #4)
- r016: 25.3 from 5 of 7 parts, then 40.9 once breadth loaded, with no partial hint
- r019: 10.9 with `errors.breadth` set → 19.8 a minute later once the universe was built, same market data (trader r019 #6)
- acceptance: `/api/market-context`'s fear & greed carries `components_used` and `components_total`, and a `partial: true` flag while any component is missing; while partial the gauge shows "partial (n of m)" on the Markets page and the brief; the score of a partial reading is computed on the same scale so the jump on completion is explained by the flag (or no headline label is given while partial); tests: one missing component → partial with counts; all present → partial false
- note: shipped for the API and Markets page; the brief has no fear & greed section to flag (would go with B-038)
- r039: 6.0 partial (5 of 7) → 13 once breadth loaded (rounds/039/trader.md #6)
- status: done (r019, ad8fa6d)

### B-037 Markets has no 10y real yield, breakeven, dollar index or credit spreads
- kind: feature · severity: medium
- reported by: macro r002
- note: only if a free source (e.g. Treasury real yield curve, FRED-free alternatives) is reachable without a key
- r011: still asked for: DXY, HYG−LQD, TIP−IEF breakeven proxy, ES/NQ and GDPNow on one strip (macro r011 #5, #8)
- status: open

### B-038 The brief has no macro events (next FOMC, major releases this week)
- kind: feature · severity: low
- reported by: macro r002, macro r006, macro r008, macro r009, macro r010, macro r013, macro r016, trader r035
- r006: still no FOMC (10-28) or this week's releases in the brief (macro r006)
- r007: no FOMC in the brief the night before the decision (macro r007 #6)
- r008: 12 theses due 10-29 "after FOMC/PCE", no macro section (macro r008 #6)
- r009: no `macro` key; no PCE/GDP actuals, tomorrow's ECI/Chicago PMI or overnight ES −1.1% / NQ −2.4% (macro r009 #7)
- r010: payrolls week and the brief still has no `macro` key (macro r010 #7)
- r016: brief lists no releases while the calendar has PPI tomorrow
- r035: FOMC night (Fed +25 bp to 4.25% on 12-09): the brief has no macro key, so no Fed result and no CPI 12-10 08:30; the Dashboard's Coming up shows earnings and dividends only (rounds/035/trader.md #2)
- acceptance: `argus brief <portfolio> --json` (and the API brief) has a `macro` section: the most recent FOMC rate decision within the last 7 days with its actual vs previous (e.g. "Fed +25 bp to 4.25% (12-09)"), and the curated major releases in the next 2 US business days with date, ET time and consensus when known; the rendered brief (markdown/Dashboard brief) shows it as one or two lines; empty or missing calendar data gives an empty section, not an error; tests cover a recent decision, no recent decision, and upcoming releases; live on bot0-sim shows the 12-09 hike and CPI 12-10
- status: done (r035, 9df0396)

### B-039 VIX and yield cards color a falling VIX/yield red and a yield rise green
- kind: ux · severity: low
- reported by: macro r002, macro r006
- r004: still present (macro r004)
- r005: still open (macro r005)
- r006: 10y card shows "−0 bp" in red for a −0.2 bp move (macro r006 #8)
- status: open

### B-041 Look-through uses Yahoo's top-10 holdings though Argus has full SEC N-PORT holdings
- kind: bug · severity: medium
- reported by: income r002, income r003
- evidence: HD via ETFs shows $0 though SCHD holds 3.36%, VIG 1.43%; N-PORT also has asset classes (B-017)
- r003: HD, O and NEE via ETFs still $0 (income r003)
- status: open

### B-042 Income calendar: next 12 months by pay date
- kind: feature · severity: medium
- reported by: income r002
- evidence: O's 12-30 ex-date counts in 2026 but pays in January; view stops at year-end
- status: open

### B-043 Two dividend yields for one stock (KO 2.74% Finnhub vs 2.27% Argus)
- kind: ux · severity: low
- reported by: income r002, income r003, macro r006, income r015, trader r049
- r003: KO 2.76% vs 2.29% (income r003); see B-063 (payout column)
- r006: IEF 4.14% (/t/IEF, Peers) vs 4.04% (Analysis → Dividends) (macro r006 #6)
- r015: KO 2.69% vs 2.17% on two pages (income #7)
- r049: the stock page's "Dividend yield (TTM)" matches neither the trailing nor the forward yield: INTU 1.88% vs 1.79% trailing and 1.99% forward, SPY 1.03% vs 1.08% and 1.27%, TMUS 2.45% vs 2.47% and 2.73% (rounds/049/trader.md #3)
- status: open

### B-044 "Where the risk comes from" card drops holdings without saying so (15 of 17)
- kind: ux · severity: low
- reported by: income r002, income r003, income r009, income r014
- r003: still 15 of 17 (income r003)
- r005: still lists 15 of 17 (income r005)
- r009: still 15 of 17 rows; SCHP and MSFT (the only beta-1 holding) missing (income r009 #6)
- status: open

### B-045 Earnings dates disagree on one stock page and drift day to day
- kind: bug · severity: low
- reported by: multibagger r002, multibagger r003, multibagger r005, income r010
- evidence: /t/TMDX Events card Nov 4 vs "Next report" Oct 29; `/api/events` (Finnhub) vs `/api/earnings` next
  (Yahoo+Finnhub) differ for KRYS, TOST, HRMY; HRMY announced Nov 4, events say Nov 3
  (rounds/002/investor-multibagger.md #1)
- r003: TMDX events 11-04 vs earnings 10-29; KRYS 11-09 vs 11-02; HRMY now agrees (multibagger r003)
- r004: KRYS 11-02 (earnings) vs 11-09 (events) so it drops out of the 14-day events list; /t/LIF Nov 10 vs Nov 9; TMDX 11-04 vs 11-05 (multibagger r004 #2)
- r005: next dates now agree between `/api/earnings` and `/api/events`; remaining: events and the dashboard show no report timing for HRMY, PODD, LOAR while `/api/earnings` says before the open (multibagger r005 #4)
- r007: /t/IA Events says next report Dec 16, Reported financials says Dec 17 before open (multibagger r007 #7)
- r010: ABBV next report Feb 3 on the stock page, Feb 2 in the portfolio (income r010 #4)
- r044: since B-259 the stock page and the lists take `next` from the same calendar; whether that date is the right one isn't checked (TMUS moved from Yahoo's 01-28 to Finnhub's 02-09)
- status: open

### B-047 Screener P/E still 1000x when the company has no revenue figure (BANR 12,784)
- kind: bug · severity: high
- reported by: multibagger r002 (follow-up to B-005), trader r024
- evidence: BANR, DX and five others; the B-005 guard needs revenue, so banks/REITs slip through. BANR statements
  also have no revenue (bank: the screener sums net interest + non-interest income, statements don't; developer r002)
- r024: the mirror case, net income 1000x too LARGE when revenue is null: RCMT net income $16.3B on a $228M market cap (ROE 30,844%, P/E 0.014), MDLN $1.16T, REAL $41.8B though loss-making; 83 rows with P/E < 1 (37 with null revenue) top the P/E and ROE sorts (rounds/024/trader.md #1)
- acceptance: when revenue is null, a net income (FY, prev or TTM) that is implausible against the company's other values (market cap, equity, EPS × shares) is scaled or nulled, both ×1000 too small and too large; RCMT, MDLN and REAL get plausible or null net income/P/E/ROE; BANR-style ÷1000 rows likewise; the count of P/E < 1 rows drops sharply; correct rows (QSR, LNG, ESRT) are unchanged; unit tests for both directions
- note (r024): new `_income_by_scale` check (EPS × shares plus a balance-sheet size test) rescales ×1000/×1e6, flips proxy-table sign errors, or drops; P/E guard for no-revenue rows whose profit exceeds market cap. RCMT $16.3B → $16.3M (P/E 14.0); MDLN → null; REAL → −$41.8M; BANR P/E 13,050 → 13.05; P/E < 1 rows 95 → 53 (non-OTC 83 → 46, null-revenue 42 → 0). Left: ~20 rows with revenue whose NI sign is opposite EPS × shares (MYSZ, UPLD, BYND, GWAV, STEM, LBRA), tracked under B-195
- status: done (r024, bfb7671)

### B-049 Evening trades are dated the next (UTC) day in positions/transactions/notes but today in performance
- kind: bug · severity: low
- reported by: multibagger r002, income r003, income r006, income r013, macro r016
- evidence: `portfolio.py:338`; same UTC-vs-New-York root as B-034
- r003: new note dated with UTC date (income r003)
- r004: after-close transaction dated 10-23 while performance puts it on 10-22 (macro r004 #5)
- r006: /t/JPM lists a 22:15 ET 10-26 buy as 2026-10-27 while performance puts it on 10-26 (income r006 #4)
- r006 (developer): B-046 (0cdd051) now books after-close trades on the next New York session in Day P&L and performance; `first_opened`, lot and transaction display dates still use the UTC date
- r007: KO bought 22:20 ET 10-27 is dated 2026-10-28 on the stock page and in its note (income r007 #5)
- r013: after an evening trade the header value and Performance's end value differ by $330.60 with no note; no 'from quotes' label on the filled point (income #7)
- r016: performance 11-12 step −$221.12 vs Day P&L −$228.12; the $7 gap is the XLE evening sale booked to 11-12 by UTC (macro r016 #3)
- status: open

### B-050 Dashboard "vs IWM last session" tile disagrees with Performance's IWM 0.00%
- kind: ux · severity: low
- reported by: multibagger r002
- status: open

### B-051 Price-target bar puts the price at "low" when it's below every target
- kind: ux · severity: low
- reported by: multibagger r002, multibagger r003, multibagger r005
- r003: RMBS price still at "low" (multibagger r003)
- r004: still present (multibagger r004)
- r005: still present (multibagger r005)
- status: open

### B-052 Screener filter on valuation percentile vs the company's own 5-year history
- kind: feature · severity: low
- reported by: multibagger r002
- status: open

### B-053 Excess return vs SPY starts the benchmark at the prior close, the portfolio at its fills
- kind: bug · severity: medium
- reported by: macro r003, macro r005, macro r006, trader r017
- evidence: loop-macro shows −0.42% excess; over the same window (from the buy fills) SPY rose +0.47%, not +0.53%, so the
  true figure is about −0.36% (rounds/003/investor-macro.md #1)
- r004: still present (macro r004)
- r005: still present (macro r005 #9)
- r006: chart starts loop-macro +0.11% vs SPY 0.00% on 10-20; from the SPY fill excess would be +0.67% not +0.62% (macro r006)
- r017: bot0-sim day one: excess +0.42% while from the SPY fill (752.66) to the close SPY did +0.23% and the account +0.33%, so about +0.10–0.19%; Dashboard SPY tile −0.36%, chart 0.00% (rounds/017/trader.md)
- acceptance: the benchmark series starts at the price the portfolio's first buy filled at (or, when the benchmark isn't held, the benchmark's price at the same point: the session's value the portfolio's first fill is measured from), not at the prior close; excess return on a portfolio's first session equals portfolio return − benchmark return measured over the same window; the Dashboard tile and Performance chart agree or are labeled with their different windows; a test covers a first-day portfolio
- status: done (r017, 6f03b10)

### B-054 VTIP's December dividend isn't projected (next ex-date blank, rest of 2026 $0)
- kind: bug · severity: medium
- reported by: macro r003, macro r006
- evidence: VTIP paid in December 2024 and 2025; the projection steps 3 months from the last ex-date (10-01) into
  January, missing ~$96–117 from 2026 (rounds/003/investor-macro.md #2; related to B-013)
- r004: still present (macro r004)
- r005: still open (macro r005)
- r006: VTIP still quarterly with no next ex-date, $0 rest of 2026 (macro r006 #6)
- status: open

### B-055 Markets shows nothing about the overnight session after hours (futures, post-market)
- kind: feature · severity: medium
- reported by: macro r003, macro r005, macro r006, macro r008, income r008, macro r010, macro r012, macro r013, macro r014
- evidence: ES=F −0.46% and SPY −0.47% post-market while Markets shows only the close (rounds/003/investor-macro.md #3)
- r005: see B-016: Sunday-night futures/FX prices shown without a time tag (macro r005 #2)
- r006: see B-016 (macro r006)
- r009: oil 1D is the overnight move shown as the session change (macro r009 #5)
- r010: Sunday night S&P and Nasdaq futures trade (+0.42%, +0.76%) but Markets has no futures card (macro r010 #5)
- r011: same as B-016 r011 line; suggests settle-to-settle 1D plus a small "since settle" line for futures/FX/crypto (macro r011 #3, #8)
- status: open

### B-057 Q4 revenue isn't derived when quarters and the full year use different revenue tags (CRMD)
- kind: bug · severity: medium
- reported by: multibagger r003
- evidence: CRMD Q4 2025 revenue null; should be $128.6M (rounds/003/investor-multibagger.md #3)
- status: open

### B-059 News tone counts articles about other companies (RMBS 6 positive, none about Rambus)
- kind: bug · severity: medium
- reported by: multibagger r003, multibagger r006, income r008, income r009, multibagger r014, trader r019, trader r023, trader r030, trader r031, trader r032
- evidence: rounds/003/investor-multibagger.md #5
- r004: still present; RMBS −7.6% day has no sector context (multibagger r004 #7)
- r006: RMBS earnings night scored 10 positive / 0 negative; "…as Shares Slip" scored positive, "Rambus falls…" neutral; five "positive" articles about other companies (multibagger r006 #6)
- r007: brief headlines for XOM are Chevron and Texas Pacific Land stories, KO gets a WPP story (income r007 #6)
- r008: JNJ headlines about Bausch + Lomb, Genmab, GSK; NEE about PG&E and Southern (income r008 #9)
- r009: HD headlines are "Dow Jones Top Movers…" and a Target story; O's include a Verizon FCF story (income r009 #7)
- r014: RDDT news mostly unrelated personal-finance stories
- r019: "Nvidia says it won't bring back Jensen Huang" scored positive; NVDA tone 11 positive / 0 negative on the day the founder-CEO's exit was confirmed (trader r019 #8)
- r020: 8 of the latest 15 `/api/research/NVDA` news items are about other companies (Alphabet, Sandisk, Natera, Coupang…) and count toward its tone (trader r020 #6)
- r023: `/api/research/META` 11 of 35 items mention Meta (Clariant/Ashland, NiobiumX, Snap, Amazon stories); NVDA 18 of 35; all count toward news_tone (rounds/023/trader.md #4)
- r025: NVDA's three brief headlines are about the Dow, Vertex and CleanSpark; ~5 of the top 15 Research news items are about Nvidia (trader r025 #5)
- r030: only ~4 of the brief's 18 holding headlines are about the holding (NVDA gets Asana/Snowflake stories, ADBE Descartes/DocuSign) (rounds/030/trader.md #4)
- r031: the brief's three NVDA headlines are a dividend-stock list, on-chain trading and an Argan story, while Research has the relevant ones (Huang testimony, smuggling, retention grants) (rounds/031/trader.md)
- r032: the r031 fix works for NVDA; a gap in the short-name matcher (T-Mobile US) is split out as B-224
- acceptance: a news item counts toward a holding's news tone and appears among its brief headlines only when it is about that company: its headline or summary names the company (ticker, legal name, or a short-name alias such as "Nvidia"/"Rambus"/"Adobe"), or the provider tags it to that symbol alone; other items stay in Research news but are excluded from tone and the brief; tone counts state how many items were considered; tests: an article mentioning only another company is excluded, a headline naming the company is kept, short-name matching handles "Inc."/"Corp" suffixes
- status: done (r031, f148d02)

### B-060 Screener rows have no sector or industry; no sector filter
- kind: feature · severity: medium
- reported by: multibagger r003, trader r021
- r021: still no sector column or filter in the screener (trader r021 #6)
- status: open

### B-061 Stock page revenue chart clips its y-axis label (190.24M shows as "90.24M"); stray value label overlaps bars
- kind: ux · severity: low
- reported by: multibagger r003, multibagger r005
- r004: still present (multibagger r004)
- r005: RMBS revenue chart top label still clipped ("|90.24M") (multibagger r005 #7)
- status: open

### B-062 Dashboard Dividends "Payout" (Finnhub) contradicts Argus's own rate ÷ EPS (KO 77.2% vs 63.7%)
- kind: bug · severity: medium
- reported by: income r003, income r008, income r010
- evidence: JNJ 60.0% vs 81.8% (rounds/003/investor-income.md #2; related to B-043)
- r004: see B-070 (FCF payout ratio)
- r005: still present (Payout O 236.4%, ABBV 189.8%; income r005)
- r008: O 236.4%, ABBV 189.8% on GAAP EPS (income r008 #8)
- r009: ABBV 189.8% (Finnhub) vs 6.92 ÷ 3.54 = 195% (income r009 #2)
- r010: after ABBV's report the card shows Yahoo EPS $5.82 (through Q3, P/E 82 → 50.7) but Finnhub payout 189.8% (6.92 ÷ 5.82 = 119%); FCF and margins still through Q2; XOM switched the same way (income r010 #3)
- status: open

### B-063 Dividends footnote "Annual rate = latest payment × payments per year" is wrong since B-010
- kind: ux · severity: low
- reported by: income r003, macro r014
- evidence: SCHP shows $1.26 (trailing 12 months), not $0.056 × 12; nothing marks which payers use the trailing year
  (rounds/003/investor-income.md #3)
- r004: still present (income r004)
- r005: still present (income r005)
- r011: footnote unchanged (income r011)
- status: open

### B-064 Dividend growth from Argus's payment history: last raise, 1-year growth, "no raise in 12+ months"
- kind: feature · severity: medium
- reported by: income r003, income r010, income r013
- r010: ABBV raised its dividend 5.2% and XOM 3.9% (in Argus's own news) but `/dividends` still projects ABBV at $1.73 and XOM's announced 11-16 ex-date at $1.03; forward income ~$9.64/yr low; nothing flags the raise (income r010 #2)
- r011: XOM's declared $1.07 (ex 11-16) still projected at $1.03 ($22.66 instead of $23.54); ABBV's raise still missing (income r011 #3)
- r013: announced ex-dates use the last amount, so November raises are missed (XOM 1.03 vs 1.07) (income #5)
- status: open

### B-065 XOM statements come from a new filer with two quarters; earlier filer's history isn't joined (unconfirmed)
- kind: bug · severity: low
- reported by: income r003 (lead)
- evidence: "ExxonMobil Holdings Corp", no annual figures, the 2026-06-30 quarter looks like a six-month total
- status: open

### B-067 Risk only uses a 1-year window; no 20/60-day correlation or beta
- kind: feature · severity: medium
- reported by: macro r004, macro r005, macro r006, macro r012, macro r013, macro r014
- evidence: SPY/IEF correlation −0.28 over 20 days vs +0.30 over 1 year (rounds/004/investor-macro.md #4)
- r005: 20-day SPY correlation −0.29 for IEF and +0.54 for GLD vs 1-year +0.30 / +0.36 shown (macro r005 #5)
- r006: book beta 0.25 (1y) vs 0.06 (20d); IEF −0.42, GLD +0.51 over 20 days; window changes the trade size (macro r006 #4)
- r007: `/risk?lookback_days=20` silently ignored; book beta 0.02 (20d), 0.19 (60d), 0.25 (1y) (macro r007 #4)
- r014: 1-year VaR99 $754 vs the −$1,648 day on 11-05 (macro)
- status: open

### B-069 PEP has no fiscal-Q4 rows (16-week quarter not derived); capex not read for HD, NEE, PEP, O
- kind: bug · severity: medium
- reported by: income r004, multibagger r005, trader r044
- evidence: PEP Q4 2025 should be revenue 29.34B, EPS 1.85; HD/NEE/PEP/O FCF still Yahoo (NEE −17.8B) (rounds/004/investor-income.md #3, #6)
- r005: FCF silently falls back to Yahoo for LOAR, TOST, ESE and HRMY because SEC capex is null (multibagger r005 #1)
- r044: after B-262, 129 of 736 companies ≥ $10B have no screener FCF (some are banks and insurers, where that's reasonable). Capex isn't read for LLY, VZ, COP, ADP, ABNB, VLO, APP, EOG, GLW, NEE; operating cash flow isn't read for DLTR, JCI, so an FCF filter silently drops them (rounds/044/trader.md #4)
- status: open

### B-070 Payout ratio on free cash flow
- kind: feature · severity: medium
- reported by: income r004, income r008, income r009, income r016
- evidence: ABBV 190% on earnings vs ~67% on SEC FCF (rounds/004/investor-income.md #5; related to B-062)
- r008: MSFT 19.8% on EPS vs ~45% of SEC FCF after capex doubled (income r008 #8)
- r009: ABBV payout 189.8% (Finnhub) / 195% on SEC EPS vs ~67% of SEC FCF TTM ($18.21B); O 236% on EPS vs ~74% of OCF (income r009 #2)
- r016: O shows a 223% payout and ABBV 117% on GAAP earnings; REITs are judged on FFO/AFFO (income r016 #8)
- status: open

### B-071 P/E, net margin and ROE include one-off tax benefits with no warning
- kind: feature · severity: medium
- reported by: multibagger r004, multibagger r008, multibagger r016
- evidence: LIF P/E 24.6 and net margin 25.7% on ~0% operating margin; TMDX shows P/E 13.1, 16.4 and 18.8 in different places (rounds/004/investor-multibagger.md #3)
- r007: DUOL low P/E from a one-off tax gain (multibagger r007 #5)
- r008: cash-flow version: INOD FCF margin 58.0% from one prepayment quarter (OCF $127.2M on $92.1M revenue); ~26% without it; see B-111 (multibagger r008 #5)
- r009: ABBV EPS depressed by charges (SEC diluted 0.10 and 0.39 in two quarters), P/E 82 (income r009 #2)
- r016: screener FY2025 TGTX P/E 21.8 and net margin 72.6% from a tax benefit vs trailing P/E 96 (multibagger r016 #5)
- status: open

### B-072 Suggested peers are irrelevant (LIF lists bitcoin miners CORZ, CIFR)
- kind: ux · severity: medium
- reported by: multibagger r004
- status: open

### B-073 Fill quarters missing from SEC companyfacts from the filing's own XBRL
- kind: feature · severity: medium
- reported by: developer r004 (follow-up to B-056), trader r045
- evidence: KO's 10-Q for 2026-07-03 (filed 07-29, inline XBRL) isn't in companyfacts; NEE and RMBS likewise; parsing each filing's XBRL instance would fill them
- r045: statements for WMB, PEG and CEG end 2026-06-30 and DUK's 2026-03-31 though DUK's 10-Q for 09-30 is filed; correctly marked stale (rounds/045/trader.md #4)
- status: open
### B-075 Bitcoin 1D covers only the hours since midnight UTC; its history skips the 10-25 bar
- kind: bug · severity: medium
- reported by: macro r005 (follow-up to B-066), macro r006, macro r008, macro r009
- evidence: BTC quote `prev_close` is the 00:00 UTC open, so 1D at 22:15 ET Sunday covers ~2 h (rounds/005/investor-macro.md #1)
- r006: wrong sign: card −0.09% / −0.14% vs about +0.6% over a real 24 h; daily history now skips the 10-26 bar; quote `session_date` 10-26 for a 10-27 02:15 price (macro r006 #1)
- r007: BTC 1D +0.14% vs real 24h +1.6%; daily history skips the 10-27 bar (macro r007 #5)
- r008: history skips 10-28 (10-27 → 10-29); prev_close = open = high, the 00:00 UTC bar (macro r008 #7)
- r009: BTC history again jumps 10-28 → 10-30 (macro r009 #5)
- status: open

### B-076 Brief "near_52w_extremes" lists every holding
- kind: ux · severity: low
- reported by: macro r005, macro r006, income r006, macro r008, macro r009, macro r010
- evidence: 11 rows for 11 positions (SGOV 0.07% from its high, SPY 2.8% from its high) (rounds/005/investor-macro.md #8)
- r006: loop-macro still lists all 11 holdings; loop-income lists 9 of 17, the two checked are right (macro r006, income r006)
- r008: 9 of 11 holdings listed (macro r008 #6)
- r009: still lists 11 of 11 holdings (macro r009 #7)
- r010: `near_52w_extremes` lists 9 of 11 holdings (macro r010 #7)
- status: open

### B-077 Asking for BTC-USD returns symbol "BTC.USD"
- kind: bug · severity: low
- reported by: macro r005, macro r006, macro r008
- evidence: rounds/005/investor-macro.md #10
- r006: still `BTC.USD` (macro r006)
- r007: still `BTC.USD` (macro r007 #5)
- r011: `DX-Y.NYB` is rewritten to `DX.Y.NYB` and errors, so the dollar index can't be quoted (macro r011 #5)
- status: open

### B-078 Alerts can't watch an index or yield (^TNX rejected as "not a US ticker")
- kind: feature · severity: medium
- reported by: income r005, income r015, income r016
- evidence: `argus alert add ^TNX price_above 5.25` → INVALID_SYMBOL while `argus quotes ^TNX` works (rounds/005/investor-income.md #2)
- r015: income set a BND ≤ 70.70 price alert as a stand-in for the 10y at ~5.1% because ^TNX is rejected (income #4)
- r016: ^TNX alert still rejected; income uses BND price alerts as a stand-in
- status: open

### B-079 FCF margin divides SEC FCF by Yahoo revenue from a later window
- kind: bug · severity: low
- reported by: income r005 (related to B-056), multibagger r006
- evidence: KO 25.06% vs 25.49% over the same SEC quarters (rounds/005/investor-income.md #4)
- r006: RMBS FCF margin 41.4% = SEC FCF through Q3 ÷ Yahoo revenue through Q2; 39.3% on one window (multibagger r006 #1)
- r007: RMBS still 41.4% vs 39.3% (multibagger r007 #2); picked together with B-009
- status: done (r007, ce9d74f)

### B-080 Stale-SEC banner says a 10-Q "is due" when it was filed months ago; NEE's fundamentals card has no banner
- kind: ux · severity: low
- reported by: income r005 (follow-up to B-056)
- evidence: KO and NEE filed their 10-Qs; NEE's Yahoo FCF also has no source label (rounds/005/investor-income.md #5)
- status: open

### B-081 Stock page says "Not held in <portfolio>" when another portfolio holds it
- kind: ux · severity: low
- reported by: income r005, multibagger r006
- evidence: /t/KO defaulted to loop-growth, "Not held in loop-growth", while showing the loop-income alert and thesis (rounds/005/investor-income.md #7)
- r006: also shows "Not held in loop-growth" while the position loads, above that position's own buys (multibagger r006 #9)
- status: open

### B-082 Statements lose gross profit / operating income on some quarters (INOD Q1–Q2 2026; KRYS, GRND, TGTX gross profit; ESE op. income; BELFA EPS)
- kind: bug · severity: medium
- reported by: multibagger r005
- evidence: rounds/005/investor-multibagger.md #2
- status: open

### B-083 Momentum periods (Finnhub) contradict the chart's returns on the same page
- kind: bug · severity: high
- reported by: multibagger r005, income r006, multibagger r006, multibagger r007
- evidence: RMBS −7.6% vs −1.8% (rounds/005/investor-multibagger.md #3)
- r006: every Finnhub momentum period disagrees with the chart: JPM 6M +5.9% vs +8.4%, 1Y +12.6% vs +11.2%; RMBS 6M −34.3% vs −43.0%, YTD at the 10-23 close (a session stale); only Argus's own 1 month agrees (income r006 #6, multibagger r006 #7)
- r007: one session stale and missed INOD's −25.3% day: 1 week +8.8% vs −18.7% on the chart, YTD +17.6% vs −12.2% (multibagger r007 #1); severity raised to high
- acceptance: the stock page momentum periods (1W, 1M, 3M, 6M, YTD, 1Y) are computed from Argus's own daily closes including the latest session (or the live price), so they match the chart's returns for the same windows; INOD and RMBS agree with the chart; tests cover period boundaries and YTD
- status: done (r007, 96f181a)

### B-084 ESE and GRND classed as Technology; no warning that healthcare is 47% of the book
- kind: ux · severity: low
- reported by: multibagger r005
- evidence: rounds/005/investor-multibagger.md #6
- status: open

### B-086 Banks: revenue growth +109% and gross margin 0.0% (Finnhub/Yahoo); SEC statements have no bank revenue
- kind: bug · severity: medium
- reported by: income r006
- evidence: /t/JPM revenue growth YoY +109.0%, latest quarter +74.0%, gross margin 0.0%; BAC, C, USB, WFC, PNC similar; JPM tags `RevenuesNetOfInterestExpense`, so statements show "–" for Revenue (rounds/006/investor-income.md #2; related to B-047)
- status: open

### B-087 Accrued dividend labeled "received"; no dividend figure on the Dashboard tiles
- kind: ux · severity: low
- reported by: income r006 (follow-up to B-074)
- evidence: `/dividends` `totals.received 33.759` for PG's unpaid dividend; Analysis legend "Received (est.)"; Dashboard tiles show Realized P&L $0 and no dividends (rounds/006/investor-income.md #7)
- status: open

### B-089 Valuation bands include pre-listing or garbage points (MNTN P/S 0.019, P/B 0.020)
- kind: bug · severity: medium
- reported by: multibagger r006
- evidence: MNTN listed 2025-05-22; `psTTM` band has 0.019, 0.032; `pb` has 19 points back to 2021; P/S percentile 80 vs ~67 without them (rounds/006/investor-multibagger.md #4)
- status: open

### B-090 No revenue guidance or segment revenue
- kind: feature · severity: medium
- reported by: multibagger r006, multibagger r015
- evidence: RMBS exit rule needs product revenue and guide vs consensus; Argus has total revenue only (rounds/006/investor-multibagger.md #5)
- r015: PAYS's affirmed FY sales guidance ($114–117M) minus three SEC quarters implies Q4 $26.9–29.9M, below Q3 — worked out by hand; no next-quarter revenue consensus on the Estimates tab (multibagger #4)
- status: open

### B-091 Economic calendar figures have no unit or period (PCE QoQ annualized read as monthly)
- kind: ux · severity: medium
- reported by: macro r006, macro r008, macro r009, macro r013, macro r014, macro r016, trader r045
- evidence: "Core PCE Prices · Previous 3.30%" on GDP day is QoQ SAAR; same-named Core CPI and Core PPI pairs; footnote says MoM/YoY (rounds/006/investor-macro.md #2; related to the B-002 r002 note)
- r009: "Core PCE Prices 2.50%" is the GDP report's QoQ annualized figure; the Fed's y/y 3.1% is hidden (see B-116) (macro r009 #2)
- r011: "Core CPI" and "CPI" each appear twice with no m/m or y/y label (income r011 #6)
- r013: CPI/PPI/PCE rows still unlabeled MoM/YoY twins
- r014: CPI rows not labelled MoM vs YoY
- r016: PPI and Retail Sales pairs still don't say which row is MoM vs YoY
- r029: CPI, Core CPI, PPI and Retail Sales appear twice each with no MoM/YoY label (trader r029 #8)
- r045: the 12-23 macro line runs 13 releases together; core PCE "0.2% · 3.4%" has no m/m or y/y label, "PCE Price index" and "PCE price index" differ only in case, and "Core PCE Prices (QoQ ann.): above" sits beside "Core PCE Price Index: in line"; suggests one release per line, core PCE/GDP/jobs first (rounds/045/trader.md #5)
- status: open

### B-092 ETF pages request SEC financials (502) and show an empty ownership card
- kind: removal · severity: low
- reported by: macro r006, macro r008, macro r013, macro r014, trader r038
- evidence: /t/IEF: `GET /api/financials/IEF` 502, "Reported financials" card says ETFs have none; Ownership & short all dashes (rounds/006/investor-macro.md #9)
- r007: SCHP page still fires a 502 SEC financials call (macro r007 #9)
- r008: no longer 502s, but GLD's page shows an SEC "Reported financials" table (net income −19.38B, gold mark-to-market) (macro r008)
- r038: /t/XLV still logs `GET /api/financials/XLV` 502 PROVIDER_ERROR "ETFs and funds have no financials", plus /api/valuation/XLV 404 and /api/fundamental-series/XLV 400 (rounds/038/trader.md #6)
- status: open

### B-093 Dividends page ignores announced ex-dates; projections stop at Dec 31
- kind: bug · severity: medium
- reported by: developer r006 (follow-up to B-013), income r005, income r006, income r007
- evidence: Dividends still shows its own estimate when an ex-date is announced: KO ~12-15 vs announced 12-01, NEE ~11-30 vs announced Fri 11-27; projections stop at year end so a window crossing Dec 31 gets no January estimates (JPM/ABBV next ex-date null in 2027); on a stock page "not owed" and the estimate amount are across all portfolios
- r007: /t/KO lists the December dividend twice: announced ex-date 12-01 and an estimated 12-15 for ≈$22.79 (merge only drops estimates within a few days of an announced date); announced ex-dates for O, KO, NEE and the PG 11-16 pay event have no amount (income r007 #1, #3)
- acceptance: an announced ex-date replaces the estimate for the same payment period (no duplicate KO December row on /t/KO, Coming up, brief or Dividends); the Dividends page uses the announced ex-date (KO 12-01, NEE 11-27); announced ex-dates and pay events carry the expected amount; projections continue past Dec 31 for windows that cross the year end; tests cover KO-like 14-day offset
- status: done (r007, 8e14633)

### B-094 Curated economic calendar drops the FOMC press conference, personal income/spending, ECI and Chicago PMI
- kind: bug · severity: medium
- reported by: macro r007, macro r008, macro r009, trader r035
- evidence: the `MAJOR` regex in `backend/argus/services/market_context.py` leaves out the 10-28 14:30 press conference, personal income and spending, ECI and Chicago PMI, yet lets in "Dallas Fed PCE" and "GDP Sales" (rounds/007/investor-macro.md #2; related to B-091)
- r008: personal income/spending (10-29), ECI and Chicago PMI (10-30) still only in `all_events` (macro r008)
- r009: ECI (10-30) can't be found even in `all_events`: the `\bIndex\b` noise filter drops it (see B-116) (macro r009 #2)
- r011: curated list keeps three ISM sub-indices but drops construction spending (−1.9% vs +0.4%) and Chicago PMI (income r011 #6)
- r035: no 14:30 press conference row on FOMC day 12-09; the FOMC Statement and Economic Projections rows are blank (rounds/035/trader.md #2)
- status: open

### B-095 P/E isn't price ÷ the EPS shown on the same card (INOD 32.7 vs 34.7, RMBS 39.6 vs 36.7)
- kind: bug · severity: medium
- reported by: multibagger r007, multibagger r008
- evidence: valuation bands use the same P/E (rounds/007/investor-multibagger.md #3; related to B-009)
- acceptance: wherever the valuation card (`/api/fundamentals/<sym>`, the stock page, the portfolio fundamentals tab) shows a P/E TTM next to an EPS TTM, P/E = current price ÷ that EPS (blank or "n/m" when EPS ≤ 0) and carries the EPS's source label; valuation bands/percentiles that compare current P/E use the same figure; BLLN, RMBS and INOD reproduce price ÷ shown EPS live; tests cover SEC-EPS and provider-EPS cases
- r008: wider since EPS moved to SEC: BLLN P/E 142.7 vs 114.00 ÷ 0.70 = 162.9; RMBS 35.7 vs 37.5; INOD 35.4 vs 36.1 (multibagger r008 #6)
- note: r008 fix leaves PEG (trailing) as Finnhub's pegTTM, so it can disagree with the new P/E; forward P/E shows negatives (RIVN −6.7) instead of n/m (developer r008)
- status: done (r008, 7795a74)

### B-096 Nothing on the dashboard or stock page says why a holding fell 25%
- kind: feature · severity: medium
- reported by: multibagger r007
- evidence: INOD −25.3% on 10-27 on layoff reports; the headline is only in the brief API and Research → News at the bottom of the page (rounds/007/investor-multibagger.md #4)
- r009: nothing explains HD +3.6%, the day's top gainer (income r009 #7)
- status: open

### B-097 Peers card takes ~6.4 s on an uncached symbol and still reads "Loading…" after 8–10 s
- kind: perf · severity: low
- reported by: multibagger r007, multibagger r009, multibagger r012, multibagger r013
- r009: Peers on /t/INOD still "Loading…" after 5 s (multibagger r009 #8)
- r011: cold Peers 6.5 s; on /t/O Peers still "Loading…" after 6 s (multibagger r011 #8, income r011 #4)
- r013: Peers still 'Loading…' after 6 s (LOAR)
- status: open

### B-098 Quote open above its high (MNTN open 9.56, high 9.521)
- kind: bug · severity: low
- reported by: multibagger r007, multibagger r013
- r013: LOAR open 69.99 below the day's low 70.21
- status: open

### B-099 Ownership "Value" priced at today's close next to the 6-30 filing date
- kind: ux · severity: low
- reported by: multibagger r007
- status: open

### B-100 Returns, volatility, drawdown and beta are price-only and not labeled as such
- kind: feature · severity: medium
- reported by: income r007, income r008
- evidence: /t/BND 1Y −5.0%, 5Y −16.6%, Max −5.2% since 2007; with Argus's own trailing dividends 1Y ≈ −1.0% (rounds/007/investor-income.md #2)
- r008: /t/BND "YTD total return −2.7%" next to "Year to date −3.9%"; momentum rows don't say "price" (income r008 #7); see B-107
- status: open

### B-101 Earnings line "EPS 0.91 vs 0.91 (beat +0.3%)" reads as a contradiction
- kind: ux · severity: low
- reported by: income r007
- evidence: the 0.9071 estimate is rounded to 0.91 (rounds/007/investor-income.md #7)
- status: open

### B-102 "Revenue growth YoY" labeled TTM shows Yahoo's latest-quarter growth when Finnhub has none (BLLN +64.4%)
- kind: bug · severity: low
- reported by: developer r007
- evidence: Yahoo's revenueGrowth is latest-quarter growth; the card labels it trailing 12 months
- r011: see B-009 r011 line (multibagger r011 #5)
- status: open

### B-103 TSM revenue in TWD shown as dollars ($4.94T); derived FCF margin suspect
- kind: bug · severity: low
- reported by: developer r007
- r008: still shows revenue 4.94T from Yahoo next to USD prices; P/E now uses Yahoo EPS 15.52 (28.3) (developer r008)
- status: open

### B-104 Valuation card still mixes windows and sources: margins a quarter stale, FCF margin = Yahoo FCF ÷ SEC revenue when SEC capex is missing
- kind: bug · severity: high
- reported by: income r008, multibagger r008
- evidence: MSFT gross/operating/net margin 67.9/46.7/40.3% (Finnhub) = the four quarters to 06-30, while revenue, EPS and FCF on the same card are "SEC, 4Q to 2026-09-30" (67.66/47.10/41.17%) (income r008 #1). HRMY `fcf_ttm` 182.8M from Yahoo ÷ SEC revenue 959.9M = 19.0% with no label; SEC 4Q OCF $355.1M with capex null → ~37%; TOST same (6.97% vs SEC OCF $635M) (multibagger r008 #2). Follow-up to B-009/B-079 (r007, ce9d74f)
- acceptance: when the card uses SEC's quarters (the B-009 rule), gross, operating and net margin are computed from the same four SEC quarters and labeled the same way (fall back to the provider only for a margin SEC lacks, labeled with its source); FCF margin is never a ratio of figures from two sources: SEC OCF − SEC capex over SEC revenue when capex is present, otherwise blank or "OCF margin" clearly labeled "capex not reported"; every FCF field carries its source; live MSFT margins match the SEC table's 4Q to 09-30, HRMY/TOST no longer show Yahoo FCF ÷ SEC revenue; tests cover both cases
- status: done (r008, 5572ff8)

### B-105 The brief's 2-day news fetch is cached by symbol and served to Research → News for an hour
- kind: bug · severity: medium
- reported by: multibagger r008, multibagger r009, multibagger r010
- evidence: `EventService.news(symbol, days, limit)` caches by symbol only; the brief calls it with days=2 for the top/bottom 3 movers, Research with days=7. After a brief load, TMDX and LOAR (movers) show 0 headlines, KRYS/TOST (not movers) 5–7 back to 10-22 (rounds/008/investor-multibagger.md #1)
- r009: Research → News for TOST holds only 5 items dated 10-29 after the brief ran; RMBS has 25 back to 10-27 (multibagger r009 #7)
- r010: on Sunday Research → News for RMBS (−7%), INOD and KRYS returned 0 items, served from the brief's Sat–Sun fetch cached per symbol (multibagger r010 #2)
- r011: see B-110 r011 line (multibagger r011 #7)
- r022: cache key now (symbol, days, session) as part of B-190 (28023b5); trader to re-check Research → News for brief movers
- status: done (r022, 28023b5)

### B-106 The brief ignores named watchlists: no watchlist movers or watchlist earnings
- kind: bug · severity: medium
- reported by: multibagger r008, multibagger r009, multibagger r010, multibagger r012, multibagger r013, multibagger r014, multibagger r016, trader r017
- evidence: `/api/brief/loop-growth` `watchlist_movers: []` while growth-candidates has DUOL −4.3%, XZO +6.1%, BCRX +3.3%; the brief reads only the default watchlist; MNTN/DUOL/XZO/PTCT earnings missing (keep B-033 fixed) (rounds/008/investor-multibagger.md #3)
- r009: `watchlist_movers: []` while VICR −4.63% / PEGA −3.56% (multibagger r009 #7)
- r010: `watchlist_movers` empty while six watchlist names moved ≥3% (VICR −7.5%, PTCT −7.0%); MNTN's 11-04 report not in the brief (multibagger r010 #7)
- r011: `watchlist_movers` empty while VICR −8.4%, NUTX −7.3%, USLM +6.6% (multibagger r011 #3)
- r013: brief's watchlist movers empty while MNTN fell −54.7%
- r014: brief watchlist movers still empty
- r016: watchlist movers still empty; the Watchlist page has the same root cause (B-163)
- r017: the brief has no watchlist earnings or movers; NVDA (watchlist `candidates`) reports 11-17 and is in `/api/events` but not in the brief
- acceptance: the brief's watchlist movers and watchlist earnings read every named watchlist of the signed-in account (not only the one named "Watchlist"), deduplicated, each row naming its list; other accounts' lists stay invisible (B-033 stays fixed); tests cover a named list
- status: done (r017, 222ba06)

### B-107 "YTD total return" on the stock page is Yahoo's undated month-end figure next to a live YTD price return
- kind: bug · severity: medium
- reported by: macro r008, income r008
- evidence: GLD (no dividend) "YTD total return −3.3%" vs "Year to date −5.8%"; implied price = 9-30 close; DBC total 44.4 below price 51.1 (rounds/008/investor-macro.md #3); BND −2.7% vs −3.9% (rounds/008/investor-income.md #7; related to B-100)
- status: open

### B-108 After-hours P&L counts stale single prints (QUAL +1.04% from 5:44 PM while QQQ −1.05%)
- kind: bug · severity: medium
- reported by: macro r008, macro r009, macro r014, macro r015, income r016
- evidence: Dashboard "After hours +$298.88" while ES=F −0.45%; QUAL +$122.96 from a 4.5 h-old print; no print time on the row; `ext_coverage_pct 100` (rounds/008/investor-macro.md #4; related to B-055)
- r009: after-hours +$112.91 while ES −1.1%: XLP +1.36% print (+$109) implausible, DBC print from 4:09 PM six hours old (−$83); `ext_coverage_pct` 100 (macro r009 #4)
- r014: one stale DBC after-hours print (−$97) drives the after-hours P&L line on Sunday night
- r015: TIP post-market −1.00% (single print) on a bond holiday while IEF +0.02%, TLT −0.06% (macro #7)
- r016: a VCIT +0.70% after-hours print supplies ~$72 of $145 after-hours P&L
- r026: on Thanksgiving night the Dashboard showed "After hours +$54.62" from Wednesday 8 pm prices with no date (trader r026 #6)
- r027: Sunday night the Dashboard after-hours line shows Friday's post-market move with no date, desktop and 390 px (trader r027 #6)
- status: open

### B-109 Simulate prices trades at the 4 pm close during extended hours and doesn't say which price it used
- kind: bug · severity: medium
- reported by: income r008, income r009, macro r012, multibagger r013, multibagger r014, multibagger r016
- evidence: simulate BUY 1 MSFT → `price 531.01` while `ext_price 546.30` (post, after its report) (rounds/008/investor-income.md #2)
- r009: post-market simulate priced MSFT at 530.14 while `ext_price` 529.05 (income r009 #8)
- r013: TMDX simulated at 68.98 close vs a 77.00 post-market quote
- r014: simulate on Sunday priced at the 4 pm close, not post-market, and still does not say which price it used
- r016: simulate priced at the close 99.55 while post-market 100.85, no price basis shown
- status: open

### B-110 The brief leaves out extended-hours moves and headlines for holdings that just reported
- kind: feature · severity: medium
- reported by: income r008, multibagger r009, multibagger r010, trader r019
- evidence: MSFT +2.9% after hours on its report (largest AH P&L) is absent from movers and headlines; revenue miss not shown next to the EPS beat (rounds/008/investor-income.md #3; related to B-055, B-096)
- r009: RMBS −4.9% and INOD −6.2% post-market, `totals.ext_pnl` −$851 not in the brief (multibagger r009 #7)
- r010: the weekend brief has headlines only for TOST; the biggest movers have none (multibagger r010 #2)
- r011: LOAR +9.3% (biggest dollar gainer) has no headline anywhere (multibagger r011 #7)
- r019: brief's `watchlist_earnings.recent` has NVDA's surprise but no after-hours move (+4.8%); only `argus quotes` shows it (trader r019 #7)
- r020: the brief's `watchlist_earnings.recent` lists NVDA's 11-17 beat with no price reaction (it fell 2.9% at the 11-18 session while AMD +5.3%, AVGO +3.6%); suggestion: `reaction_pct` and `ext_change_pct` on recent earnings (rounds/020/trader.md #5)
- r021: INTU reported 11-19 after the close, −9.8% after hours; the brief's watchlist recent earnings don't show it (trader r021 #5)
- status: open

### B-111 A one-quarter cash windfall shows as a high FCF margin with no warning (INOD 58%)
- kind: feature · severity: low
- reported by: multibagger r008, multibagger r010
- evidence: rounds/008/investor-multibagger.md #5 (related to B-071)
- r010: PAYS shows a 73% FCF margin from customer-fund float (one quarter FCF $47.5M on $22.8M revenue; net margin 15.7%) (multibagger r010 #4)
- status: open

### B-112 Estimate revision counts contradict themselves (7-day > 30-day; "18 down" with a rising consensus)
- kind: bug · severity: low
- reported by: multibagger r008, trader r039
- evidence: RMBS 0q upLast7days 5 vs upLast30days 4; KVYO down 18 while trend rose (rounds/008/investor-multibagger.md #7)
- r039: PAYX `0q` downLast7Days 18 > downLast30days 16; PEP `+1q` upLast7days 1 > upLast30days 0; UTHR `0q` down 7d 2 > 30d 1 (rounds/039/trader.md #7)
- acceptance: research/estimate-revision output never presents a 7-day count larger than its 30-day count as if valid: when a period's windows are inconsistent (7d > 30d for up or down), the API marks the period (e.g. `revisions_consistent: false` with a short note) and the stock page shows the counts flagged or hides the contradicting window instead of presenting them as fact; consistent periods are unchanged; tests cover a consistent and an inconsistent period
- status: done (r039, ec00557)

### B-113 Next report timing shows the provider's "during market" against eight after-close reports (INOD)
- kind: ux · severity: low
- reported by: multibagger r008
- evidence: rounds/008/investor-multibagger.md #8
- status: open

### B-114 BND's Peers card names its category, then says Yahoo lists none
- kind: bug · severity: low
- reported by: income r008
- evidence: `/api/peers/BND` category "Intermediate Core Bond", peers [] (no AGG); VCIT and SCHD get 9 each (rounds/008/investor-income.md #6)
- status: open

### B-118 A portfolio can't be opened by URL (`/p/<name>` opens whichever is in localStorage)
- kind: ux · severity: low
- reported by: macro r009, macro r010, income r013
- evidence: `/p/loop-macro` rendered loop-growth; portfolio comes only from `localStorage["argus.portfolio"]` (rounds/009/investor-macro.md #8)
- r010: `/?p=loop-macro` still opens loop-growth (macro r010 #8)
- r011: `/?p=loop-macro` still opens loop-growth (macro r011 #6)
- status: open

### B-119 Two EPS consensus figures for the same quarter on one stock page (INOD 0.17 vs 0.27)
- kind: bug · severity: medium
- reported by: multibagger r009, multibagger r010, multibagger r012, multibagger r013, multibagger r014, trader r035, trader r045
- evidence: Events card / "EPS est." (Finnhub `next.eps_estimate`) vs Research → Estimates "This quarter" (Yahoo `trend.0q`): INOD 0.17 vs 0.27, BLLN 0.15 vs 0.30, TOST 0.26 vs 0.37, HRMY 1.17 vs 1.47; likely GAAP vs adjusted, neither labeled (rounds/009/investor-multibagger.md #1)
- r010: PAYS 0.09 (Finnhub, Events) vs 0.13 (Yahoo, Estimates); KRYS 1.81 vs 1.92 (multibagger r010 #5)
- r011: TOST (reports 11-03) consensus 0.256 (Finnhub) vs 0.37 (Yahoo); KRYS's surprise +13.5% or +6.9% by source (multibagger r011 #2)
- r013: Finnhub 'adjusted' EPS is GAAP for INOD (0.29 = SEC 0.29; shows +68% beat vs Zacks +38%) but adjusted for LOAR (0.39 vs SEC 0.20)
- r014: GRND Yahoo EPS 0.12 footnoted "can be GAAP" while SEC GAAP is −0.04; "EPS growth, latest quarter +19.0%" in a quarter net income fell 121%
- r035: ADBE FQ4 12-09 shows EPS 6.38 vs 6.4551 "miss −1.2%" and revenue "miss" (Finnhub) while the feed's own headlines say "Q4 Earnings and Revenues Top Estimates"; Yahoo 0q was 6.77 (rounds/035/trader.md #3)
- r045: same root as B-269: LNG's Finnhub "adjusted" EPS is GAAP (rounds/045/trader.md #2)
- r045: after B-269, rows where both sources carry the GAAP actual still say "adjusted" and can compare across bases (VST, COIN, INOD) (programmer)
- status: open

### B-120 Forward P/E is unlabeled and uses next fiscal year's adjusted consensus (HRMY 5.5 vs trailing GAAP 12.5)
- kind: ux · severity: medium
- reported by: multibagger r009, multibagger r014, multibagger r015, multibagger r016
- evidence: `pe_forward` 5.51 = price ÷ `trend["+1y"]` 7.00 (FY2027); FY2026 consensus 5.22 would give 7.4 (rounds/009/investor-multibagger.md #2)
- r014: RDDT forward P/E 10.2 from Yahoo forward EPS 9.29, matching no estimate on the Estimates tab (FY26 5.48, FY27 6.86)
- r015: RDDT forward P/E 11.4 on eps_forward 9.29 vs 19.3/15.4 from FY26/FY27 consensus (multibagger #6)
- r016: forward EPS matches Estimates +1y for KRYS, LOAR, TMDX, TGTX, ANIP; RDDT is the outlier (9.29 vs 6.86, forward P/E 10.7 vs 14.5)
- status: open

### B-121 No SEC filings list on the stock page; Research → News drops the summary
- kind: feature · severity: medium
- reported by: multibagger r009, trader r030, trader r031
- evidence: TOST's FTC lawsuit reached the investor as two headlines; `research.news` has no summary field; no 8-K/10-Q list though Argus reads EDGAR (rounds/009/investor-multibagger.md #4)
- r026: the trader's top recommendation: show filing status for holdings (unfiled/late 10-Q, NT 10-Q, new 8-Ks); NVDA reported 11-17 and its 10-Q is still not on EDGAR 10 days later with nothing in Argus saying so (trader r026 #4)
- r027: NVDA day 13 after its report, still no 10-Q and no NT 10-Q on EDGAR; its 8-K item 5.02 officer changes are invisible in Argus (trader r027 #5)
- r028: NVDA's 10-Q due ~12-04 still unfiled; `/api/financials/NVDA` `latest_period_age_days` 128 with `stale: false` (trader r028 #4)
- r029: NVDA statements 129 days old, still `stale: false`; 10-Q due ~12-04 (trader r029 #3)
- r030: NVDA statements 130 days old, still `stale: false`; the trader tracks the 10-Q deadline by hand in notes; asks for a filing-deadline / NT 10-Q event (rounds/030/trader.md #5)
- acceptance (r030 scope: filing status only): `/api/financials/<sym>` marks statements `stale: true` when the latest quarter's 10-Q/10-K is past its SEC deadline (40/45 days after quarter end for 10-Q, 60/75/90 for 10-K; use the large-accelerated filer default when filer status is unknown) or older than ~120 days, and adds a `filing_status` (e.g. latest period, next filing due date, overdue flag, NT 10-Q/NT 10-K filed if present in EDGAR submissions); the stock page shows a short "10-Q due <date>" / "10-Q overdue" / "NT 10-Q filed" line next to the financials; tests with fixture submissions for on-time, overdue and NT cases
- r031: the trader sold NVDA partly on its 8-Ks (11-17 earnings, officer changes 11-12 and 11-23) and a new insider's Form 3 (12-02), none of which appear in Argus; it checked EDGAR by hand (rounds/031/trader.md #1)
- acceptance (r031 scope: filings list): `/api/financials/<sym>` (or a new `/api/filings/<sym>`) returns the recent EDGAR filings from the cached submissions (form, filing date, report date, 8-K item numbers with a plain-language label such as "5.02 Officer/director change", "2.02 Results", link to the filing index), limited to ~20 and to forms that matter (8-K, 10-Q, 10-K, NT 10-Q/K, 3/4 summary count, S-1/S-3, SC 13D/G, DEF 14A); the stock page shows a compact "Recent filings" list; nothing extra fetched beyond the existing submissions request; tests with fixture submissions (8-K items mapped, list order, form filter)
- status: done (r031, 82abd17; filing status r030, 5f13036). The news-summary part is done via B-059 (f148d02) only for relevance; a summary field in Research news remains a separate idea

### B-122 Yahoo FCF beside an SEC OCF margin that implies twice the cash flow (HRMY $183M vs ~$355M)
- kind: bug · severity: low
- reported by: multibagger r009
- evidence: /t/HRMY "Free cash flow (TTM) 182.84M, Yahoo" next to "OCF margin 37.0%, SEC" on $959.9M revenue; TOST $474M vs $635M (rounds/009/investor-multibagger.md #5; follow-up to B-104)
- status: open

### B-123 Two PEGs, neither from the P/E shown, both under 1 while consensus EPS falls (TMDX)
- kind: bug · severity: low
- reported by: multibagger r009
- evidence: TMDX `peg` 0.573 (Yahoo, compare) and `peg_ttm` 0.176 (Finnhub, stock page) with `eps_forward` 2.25 < `eps_ttm` 3.86 (rounds/009/investor-multibagger.md #6; related to B-028, B-095)
- status: open

### B-124 Valuation card mixes Finnhub gross margin with SEC operating and net margin (ABBV, O)
- kind: bug · severity: low
- reported by: income r009
- evidence: `/api/fundamentals/ABBV` gross 72.79 (finnhub) beside SEC operating 26.20 / net 9.80 (4Q to 06-30); SEC gross profit for 1 of 4 quarters; O gross and operating Finnhub, net SEC (rounds/009/investor-income.md #4; follow-up to B-104)
- status: open

### B-125 "Coming up" marks announced dividend amounts with "≈"
- kind: ux · severity: low
- reported by: income r009, trader r018
- evidence: "Fri, Oct 30 · O · Ex-dividend · ≈ $19.31" though O's $0.272 and date are announced (`estimated_date: False`) (rounds/009/investor-income.md #9)
- r011: Coming up says "Mon, Nov 16 PG Dividend paid ≈ $33.76": past tense for a future payment (income r011; B-087)
- r018: Coming up shows "Wed, Nov 25 · TMUS · Ex-dividend · ≈ $5.36" though `/api/events` has no `estimated` flag (trader r018 #5)
- status: open

### B-127 Theses stay "due" after a newer note; the CLI can't change a note's review date
- kind: ux · severity: low
- reported by: macro r010, macro r013, income r014
- evidence: the brief still lists theses 21 and 22 as due 10-29 after notes 56 and 57 on the same symbols; `argus note` has only `add` and `list`, while the API has `PATCH /api/notes/{id}` (rounds/010/investor-macro.md #6)
- r011: theses due lists 17 rows mixing overdue and next-week reviews; suggest `overdue` vs `due_this_week` (macro r011 #7)
- r013: theses-due list full of superseded notes
- r021: the trader had to archive note 7 with `curl -X PATCH /api/notes/7` because the CLI has only `add` and `list`; the brief also lists plain notes (not theses) under theses due (trader r021 #4)
- acceptance: `argus note update <id>` (at least `--review-on DATE`, `--status`/`--archive`, `--body`) and `argus note archive <id>` exist, go through the same app/API path as `PATCH /api/notes/{id}`, support `--json`, and respect the signed-in account (can't touch another account's note); `argus note list` can filter out archived notes by default with `--all` to include them; tests for update, archive, and the not-found / other-account cases
- reported by (added): trader r021
- note: `note list` already hid archived notes; `--all` added; blank text on update now rejected (CLI and API 400). The brief's "plain notes under theses due" part is not addressed
- r029: "Notes due" lists seven notes, mostly older ones superseded by newer notes on the same stock (trader r029 #7)
- r033: the superseded-notes part moved to B-229
- status: done (r021, d84884f)

### B-131 REIT earnings surprise compares AFFO with a GAAP EPS estimate (O "beat +162.2%")
- kind: bug · severity: medium
- reported by: income r011, income r013
- evidence: O 11-02 "EPS 1.12 vs 0.43 (beat +162.2%)" from Finnhub; Argus's SEC table shows GAAP EPS 0.33–0.37 a quarter, so 1.12 is AFFO-like (rounds/011/investor-income.md #2)
- r014: income saw O as "0.43 vs 0.43 (beat +0.7%)" — looks resolved by new data; confirm next round
- status: open

### B-132 Most "last report" rows have a period but no report date; HD's row mixes calendar and fiscal labels
- kind: bug · severity: low
- reported by: multibagger r011, income r011, multibagger r012, multibagger r013, income r014
- evidence: `/api/portfolios/loop-growth/earnings`: KRYS `last` has date 2026-11-02, the other ten only `period` 2026-06-30 though Yahoo `eps_report` rows have dates; HD `last` = period 2026-09-30, quarter 2, year 2027, no date (rounds/011/investor-multibagger.md #4, investor-income.md #5)
- r013: improved only via new reports: 9 of 11 holdings have a date (ESE, GRND don't)
- status: open

### B-135 Upcoming economic-calendar rows disappear when Nasdaq's feed drops a day (payrolls 11-06 gone)
- kind: bug · severity: medium
- reported by: income r012, macro r012, macro r013, income r013, macro r015, income r015, trader r027
- evidence: Fri 11-06 payrolls was listed in r011; tonight Nasdaq returns no US rows for 11-06 and Markets jumps from Thu 11-05 to Tue 11-10 with no warning. Argus keeps previously seen rows only for past days (rounds/012/investor-income.md #3, investor-macro.md #3)
- r013: payrolls 11-06 back, only because Nasdaq restored it; still no protection
- r015: see B-156: one day's 403 now empties the whole calendar, kept rows included
- r027: the calendar for the week of 11-30 has 7 rows: no ISM manufacturing, no payrolls, nothing on 11-30, 12-01, 12-02 or 12-04, and no error or warning; Argus's own headlines mention the coming jobs report (rounds/027/trader.md #3)
- acceptance: when the economic-calendar feed returns no US rows for a weekday in the displayed future window (or a fetch fails), Argus keeps rows it saw earlier for that day and the calendar response carries a visible warning naming the missing days (shown on Markets); a day that was never seen is reported as missing rather than silently skipped; live: the 11-30 week either shows ISM/payrolls or warns which days have no data; test: a feed response missing a weekday → previously stored rows kept and a warning returned
- note: mostly the feed: Nasdaq answers some dates (future ones too) with an empty 200 for hours; Argus kept rows only from the last session to today, treated empty as quiet, and backfilled only failed requests from memory. Now future days persist in `econ_releases.json` (newer rows replace a day's rows; missing days keep saved rows), every trading day without US rows is named in `calendar.warning` / `errors.events` and shown on the Markets calendar card, and a gappy fetch is retried within the hour. Live: ISM 12-01 shown with a warning naming 12-02..12-04 as never seen. Caveat: `data/` is fresh every loop session, so saved rows don't carry across rounds. Nasdaq date mix-ups (CPI on 12-09 instead of 12-10) remain
- status: done (r027, 9413401)

### B-137 Stock page's Reported financials table stops before the quarter just reported
- kind: ux · severity: medium
- reported by: multibagger r012, multibagger r013
- evidence: after TOST's 11-03 report, `/api/earnings` and the Events card have Q3, the Reported financials table ends at Q2 (SEC 10-Q not yet filed; no label says so) (rounds/012/investor-multibagger.md #5)
- r013: SEC 10-Qs arrived same day for most; GRND shows the gap (see B-143)
- status: open

### B-138 Research → Estimates "This quarter" is the quarter that just reported
- kind: ux · severity: low
- reported by: multibagger r012, multibagger r013
- evidence: rounds/012/investor-multibagger.md #7
- r013: TOST rolled to Q4, but LOAR and TMDX still show the quarter reported today
- status: open

### B-139 Fundamentals CAGR/FCF test fails from 2026-11-27 on (fixed dates)
- kind: bug · severity: low
- reported by: developer r012
- evidence: `tests/test_speed.py::test_single_symbol_fundamentals_add_price_cagr_and_fcf_margin` fails with today frozen at 2026-11-27 or later (found with the new `freeze_today` fixture); it will start failing for real then
- r014: a second date-dependent failure appeared at round start (2026-11-09): `tests/test_splits.py::test_52_week_range_comes_from_adjusted_bars_after_a_recent_split` (hi 60.62 vs expected 60.65); lead folded it into this item
- acceptance: both tests pass with today frozen at any date (at least 2026-11-27, 2027-06-30 and today), by deriving its fixture dates from the frozen today instead of fixed dates; no production behavior change unless the test exposes a real date bug, in which case fix the code
- status: done (r014, 257dc16)

### B-140 Stock splits break valuation, history and performance (QUAL 4:1)
- kind: bug · severity: high
- reported by: macro r013
- evidence: QUAL split 4:1; Argus prices loop-macro's 53 pre-split shares at the post-split 54.79 (value $2,904 vs ~$11,615), TWR −10.39%, drift says buy $7,703 QUAL, QUAL page 5D/1M −75%, "near 52w low", yield 3.45%. Cached daily bars stay unadjusted (227.02 on 11-04 vs quote 54.79) because `_ensure_daily_bars` re-fetches only the last 3 bars; recording a SPLIT txn then makes performance day one +300%. MTUM's prev close suggests it split too (rounds/013/investor-macro.md #1, #2)
- acceptance: (1) when Yahoo's history shows a split newer than (or inside) the cached range, or the cached bars disagree with a fresh fetch by a split-like ratio, Argus replaces that symbol's cached daily bars with Yahoo's split-adjusted history, so QUAL's history, returns, 52-week range and yield are on the post-split basis; (2) a held position with a split that has no matching SPLIT txn is flagged (portfolio show / Dashboard, CLI/API/MCP) with the split date and ratio and how to record it, instead of silently mispricing; (3) once a SPLIT txn is recorded, performance shows no jump on the split day (checked on a data copy with loop-macro's QUAL: TWR near −1.6%, not −10% or +300%); (4) tests cover the re-adjust, the flag and the performance continuity
- status: done (r013, b34d31c)

### B-141 Bond ETFs' second December dividend is projected on 2027-01-04; SCHD's December date is off
- kind: bug · severity: high
- reported by: income r013
- evidence: BND, VCIT, VGIT and SCHP pay twice in December (stored history shows two December ex-dates and none in January every year), but Argus projects the second one on 2027-01-04, so 2026 income shows $653.71 instead of ~$786 (−$132.57) and January 2027 gets a payment that won't happen. SCHD's December is projected 12-23 vs ~12-10 in history (rounds/013/investor-income.md #1)
- acceptance: projections for a payer with a recurring extra/early December payment follow its own history: BND/VCIT/VGIT/SCHP show two December 2026 payments (~mid/late December) and no January 2027 extra; SCHD's December estimate follows its historical December timing; loop-income's 2026 projected income rises by about the missing payments; B-115's month-end/first-day behaviour (O, 12-01 bond dates) and B-133's merged history still hold; tests pass on any date (`freeze_today`)
- status: done (r013, b19dbf0)

### B-142 Risk card ignores the quote-filled last session
- kind: bug · severity: medium
- reported by: income r013
- evidence: on 11-05 evening the risk card's history stops at 11-04 although performance fills 11-05 from quotes (B-134); the day's $1,046 loss exceeded the 99% VaR ($1,028) with no flag (rounds/013/investor-income.md #2)
- acceptance: risk (VaR, beta, volatility, correlations, the latest-day figure) uses the same quote-filled last session as performance when Yahoo's bar is late, and the response says so (`closes_from_quotes` or equivalent); once Yahoo's bar arrives, the results use it; a test covers a missing last bar
- status: done (r013, 79f5935)

### B-143 A company that reported after the close but whose numbers aren't in yet drops off Coming up and shows "Nothing scheduled"
- kind: bug · severity: medium
- reported by: multibagger r013, multibagger r014
- evidence: GRND reported 11-05 after the close; Finnhub hasn't filled Q3, so the stock page says "Nothing scheduled", Coming up omits it and "Next report" still says Nov 5 (rounds/013/investor-multibagger.md #1); related to B-137
- r014: GRND's Q3 row now shows, but dated 11-06 instead of 11-05 after close (see B-149)
- status: open

### B-144 No flag when operating cash flow reverses sharply (INOD Q3 −$84M after Q2 +$127M)
- kind: feature · severity: low
- reported by: multibagger r013
- evidence: INOD's prepayment-driven Q2 OCF reversed in Q3 and nothing on the page flags it (rounds/013/investor-multibagger.md #5); follow-up to B-111
- status: open

### B-145 VTIP's dividend yield shows 5.58% vs ~2.9% trailing
- kind: bug · severity: low
- reported by: macro r013, macro r014
- evidence: rounds/013/investor-macro.md, re-sightings
- r014: VTIP yield now shows 4.81%
- status: open

### B-146 Risk analysis crashes on a portfolio with a single holding
- kind: bug · severity: medium
- reported by: developer r013
- evidence: with one holding `np.cov` returns a 0-d array and `w @ cov @ w` in `services/risk.py` raises (found while writing the B-142 test)
- acceptance: risk analysis on a one-holding portfolio returns normal results (volatility, VaR, beta, contributions = 100% for the holding) instead of raising; API and CLI return 200/ok; a regression test covers one holding (and zero holdings returns a clear empty result, not a crash)
- status: done (r014, ff58856)

### B-147 Simulate silently treats a trade without `side` as a BUY (ignores `type`)
- kind: bug · severity: high
- reported by: macro r014, multibagger r014
- evidence: `t.get("side", "BUY")` in `app.py` simulate; a trade sent with `type: "SELL"` (the field transactions use) came back as a buy — macro's XLE sell showed $3,793 of new buying, multibagger's GRND sell doubled the position; no error
- acceptance: simulate accepts `type` as an alias for `side` (case-insensitive); a trade with neither, or with an unknown value, is rejected with a 400 naming the trade, not defaulted to BUY; CLI and MCP simulate paths behave the same; tests cover SELL via `type`, via `side`, missing and invalid
- status: done (r014, e4f2d4a)

### B-148 SCHP's projected payments don't add up to its annual income (11 payments × annual ÷ 12)
- kind: bug · severity: low
- reported by: income r014
- evidence: SCHP's calendar projects 11 payments, each priced at annual rate ÷ 12; next-12-month events sum to $209.49 vs $228.54 annual income ($3,325 vs $3,344 for loop-income)
- status: open

### B-149 Earnings report dated the day after an after-close release (GRND 11-06 vs 11-05)
- kind: bug · severity: medium
- reported by: multibagger r014, multibagger r015, multibagger r016
- evidence: GRND reported 11-05 after the close; Argus dates it 11-06 and shows an invented "after hours −1.0%" reaction instead of Friday's −0.73%; the brief disagrees with the stock page on date and EPS estimate (0.04 vs 0.15)
- r015: PAYS labeled `amc` 11-09, but Argus's own Benzinga headline is 12:09 ET and the 11-09 bar fell 14.8% on 3–4× volume; reaction shows −18.9% vs ~−31% from the pre-report close; GRND still dated 11-06 (multibagger #2)
- r016: PAYS marked "after close" and its reaction misses the −14.8% report-day move
- status: open

### B-150 Split warning missing from the first portfolio summary after a restart
- kind: bug · severity: medium
- reported by: macro r014 (cause unconfirmed)
- evidence: the first summary after the restart had no split warning; it appeared about a minute later, after a history request refreshed QUAL's bars — on a split evening this would show a phantom −$9k loss with no banner
- status: open

### B-151 Stock page hides a latest-quarter margin collapse; "Revenue growth YoY" is the prior quarter
- kind: ux · severity: medium
- reported by: multibagger r014, trader r017
- evidence: GRND shows only TTM operating margin (20.7%) while Q3 was 2.9% (39.1% a year ago); "Revenue growth YoY +32.4%" is the previous quarter's figure
- r017: META trailing operating margin 32.9% while Q3 alone was 20.1%
- status: open

### B-152 Two "last session" P&L figures (Risk +$3,978 vs Dashboard +$3,335); Day % column follows two rules
- kind: bug · severity: medium
- reported by: multibagger r014, income r014, macro r015
- evidence: Risk's Last session tile values today's holdings over Friday (only a tooltip says so), Dashboard uses actual Day P&L; Holdings Day % shows TMDX +23.0% while the stock rose +27.9%, RDDT +1.38% beside $0.00 Day P&L (bought after the close); income saw −$374 vs −$375.21
- r015: new cause: after an evening sell of 50 XLE, Risk "Last session (11-11)" went from +$542.11 to +$483.80 while Day P&L and performance stay +$542.11; the $58 gap is the sold shares' 11-11 move; `exceeds_var_99` tests a P&L the book never had (macro #2)
- acceptance: Risk's last-session P&L (`last_day.value` and the Analysis Risk tile, and its `exceeds_var_99` check) comes from the holdings the book actually had over that session — the same figure as Dashboard Day P&L / performance's last step — so a trade recorded after the close doesn't change it; a test records an evening sell and checks risk's last-session value equals `totals.day_pnl`; forward-looking VaR keeps using current holdings; the tile/tooltip says which holdings it uses
- r015 live: loop-macro last_day 542.11 = day_pnl 542.11 (basis session_holdings) after the evening XLE sell; income 66.56 = 66.56; growth 1568.16 = 1568.16. The Holdings Day % column rules are split out to B-162
- status: done (r015, 1e5ffaf)

### B-153 "2026 so far" income includes estimated payments without marking them, and changes with no trade
- kind: ux · severity: low
- reported by: income r014, income r016
- evidence: went from $185.64 to $183.50 with no trade; $130 of it is estimated bond-ETF payments with an 11-02 ex-date that Yahoo still hasn't published
- r016: 11-02 bond payouts now actual; forward income rose $63.83 with no trade: two bond funds annualize the latest payment while SCHP uses trailing 12 months, unlabeled (income r016 #4)
- status: open

### B-154 Garbled characters in Finnhub news summaries ("Thursdayâ€™s")
- kind: bug · severity: low
- reported by: macro r014
- evidence: mojibake from Finnhub shown as-is; could be repaired on ingest
- status: open

### B-155 An empty portfolio blanks the whole Analysis page (Exposure reads `top1_pct` of undefined)
- kind: bug · severity: medium
- reported by: developer r014
- evidence: `analysis.exposure()` returns only `{"total_value": 0.0}` with nothing held (`services/analysis.py` ~line 36); `frontend/src/pages/Analysis.tsx` ~line 19 reads `c.top1_pct` and throws, unmounting the page (so the Risk card's new empty state can't be seen)
- status: open

### B-156 One failed day empties the whole economic calendar, saved releases included (CPI actual invisible)
- kind: bug · severity: high
- reported by: macro r015, income r015
- evidence: `/api/market-context` gives `calendar.events: []`, `all_count: 0`, error `econ:21:2026-11-11: … 403 Forbidden`; CPI 11-10 (with actual) and PPI 11-13 gone though Nasdaq answers those days. `economic_events()` in `backend/argus/providers/macro.py` runs ~24 day queries through `pool.map`; the first `raise_for_status()` fails the whole fetch, so the answered days and `_keep_releases()` are never returned (rounds/015/investor-macro.md #1, investor-income.md #1)
- acceptance: a failed day costs only that day: the other days' rows and the kept releases are still returned; on a total failure the kept store is served; `errors.events` says plainly how many days failed (e.g. "Nasdaq calendar: 1 of 24 days unavailable (403)") instead of the raw httpx text; tests cover one failing day and all days failing
- r015 live: after the fix every one of the server's 24 Nasdaq queries got 403 (plain curl from the same machine got 200), and `econ_releases.json` was empty, so the calendar still showed 0 rows with the plain note "24 of 24 days unavailable (403); showing saved releases"
- status: done (r015, 2533339)

### B-157 Momentum returns (API, MCP, Dashboard tabs) end at a stale bar when Yahoo's latest bar is late; RMBS 1W −2.58% vs +3.0% on the stock page
- kind: bug · severity: high
- reported by: multibagger r015
- evidence: `/api/fundamentals/RMBS` 1W −2.58%, 1M −24.85%, YTD −12.11%; `/t/RMBS` Momentum card +3.0%, −20.6%, −7.1%. `price_stats` (`backend/argus/app.py`) takes `last = series[-1]` (11-10 close 80.76) but anchors the period bases on the last session (11-11), so 1W = 80.76 / 82.90 − 1; live is 85.36 / 82.90 − 1 = +2.97%. PAYS 1W −33.7% vs −38.0% (rounds/015/investor-multibagger.md #1)
- acceptance: when the last cached bar is older than the last session, `price_stats` uses the quote's session close (the B-134/B-142 fill) as the end price, so the API/MCP/Dashboard momentum periods equal the stock page's for the same windows; when bars are current nothing changes; tests cover the late-bar case and the current-bar case
- r015 live: Yahoo's 11-11 bar had arrived by the live check, so API and stock page agreed (RMBS 1W +2.97%); the late-bar case is covered by tests
- status: done (r015, 976d2c9)

### B-158 Markets error banner shows raw httpx text above the indices
- kind: ux · severity: low
- reported by: macro r015, trader r029
- evidence: banner reads "events (econ:21:2026-11-11: Client error '403 Forbidden' for url … For more information check: https://developer.mozilla.org/…)"; its unbroken URL overflows the 390 px layout (macro #3)
- r029: the Treasury 404 URL (`https://home.treasury.gov/.../daily-treasury-rates.csv/2025/all?...`) in the red banner doesn't wrap and makes Markets scroll sideways at 390 px (trader r029 #2)
- acceptance: the Markets banner shows each failing source as a short readable line (source name + a plain reason such as "HTTP 404 from home.treasury.gov", "timed out", "no rows for …"), never raw httpx text or the developer.mozilla.org hint; the full error stays available (e.g. a title/details element); long tokens wrap so Markets has no horizontal overflow at 390 px; a test covers the server-side or client-side summarizer
- status: done (r029, 9114110)

### B-159 Yield cards show a move on a bond-market holiday (10y "+2 bp" on Veterans Day)
- kind: ux · severity: low
- reported by: macro r015, income r015
- evidence: ^TNX 4.998 as_of 11-11 vs 4.98 on 11-10 while the cash Treasury market was closed; the curve on the same page is dated 11-10 (macro #6, income #5)
- status: open

### B-160 The brief's 7-day earnings window misses a holding's report 8 days out (ESE 11-19)
- kind: ux · severity: low
- reported by: multibagger r015, multibagger r016
- evidence: `/api/brief/loop-growth` `earnings_upcoming: []` on Wed 11-11 while `argus events` lists ESE 11-19 (multibagger #3)
- r016: ESE now shows only because the window moved forward a day; not fixed
- status: open

### B-161 Simulate's side/type conflict message lists the values in reverse order
- kind: ux · severity: low
- reported by: macro r015
- evidence: `{"side":"SELL","type":"BUY"}` returns "side and type disagree (BUY vs SELL)" (macro #8)
- status: open

### B-162 Holdings "Day %" column follows two rules (TMDX +23.0% while the stock rose +27.9%; RDDT +1.38% beside $0.00 Day P&L)
- kind: ux · severity: low
- reported by: multibagger r014 (split from B-152 in r015), trader r018, trader r029
- evidence: Day % mixes the stock's move with the position's own day P&L share for positions bought or added during/after the session (rounds/014/investor-multibagger.md)
- r018: TMUS bought at the 11-16 mid shows Day % −0.68% (fill to close) while the stock rose 0.04% (trader r018 #1)
- r029: after the 12-01 XLV trim and SPY add, Day % shows XLV −0.96% (stock −1.37%) and SPY +0.76% (stock +0.84%); the dollar figures are right (trader r029 #5)
- acceptance: the Holdings "Day %" column is always the stock's own move over the session (price vs previous close), the same number the quote shows, regardless of same-day trades; the position's own day P&L stays in "Day P&L" (in $), so a bought-today position may show a Day P&L that isn't qty × day change; a test covers a position with a same-day buy and one with a same-day partial sell
- status: done (r029, 11c8b3a)

### B-163 The Watchlist page only shows a list named "Watchlist"; named watchlists are invisible in the UI
- kind: bug · severity: high
- reported by: multibagger r016
- evidence: the page calls `api.watchlist(name="Watchlist")` and says "Nothing yet" while `/api/watchlists` has growth-candidates with 14 names; the Screener's "+ watch" adds to the hidden "Watchlist" list, so UI and MCP users keep two lists without knowing (rounds/016/investor-multibagger.md #1; UI side of B-106)
- acceptance: the Watchlist page lists every watchlist from `/api/watchlists` and lets the user switch between them (selection kept in the URL or localStorage, defaulting to the first non-empty list when "Watchlist" is empty); quotes/rows load for the selected list; the Screener's "+ watch" lets the user pick the target list (or adds to the list currently selected on the Watchlist page) and says which list it added to; a test covers the API side if any changed; checked at desktop and 390 px
- status: done (r016, 9c57bef)

### B-164 FOMC minutes are missing from the curated economic calendar ("FOMC Meeting Minutes" doesn't match)
- kind: bug · severity: medium
- reported by: macro r016
- evidence: the 11-18 FOMC minutes are only in `all_events`; the curated filter in `backend/argus/services/market_context.py` looks for "FOMC Minutes" but Nasdaq names the release "FOMC Meeting Minutes" (rounds/016/investor-macro.md #1; related to B-094)
- acceptance: the curated (default) calendar includes Nasdaq's "FOMC Meeting Minutes" (and still "FOMC Minutes" if named that way); a unit test with a faked Nasdaq row for each name; live, `/api/market-context` events include the 11-18 minutes; no other curated rows lost
- status: done (r016, a3f3dbd)

### B-165 Stock page "EPS growth" (Finnhub) contradicts the SEC EPS beside it (TGTX +633.7% vs SEC −76%)
- kind: bug · severity: medium
- reported by: multibagger r016
- evidence: TGTX shows "EPS growth YoY +633.7%" next to SEC TTM EPS $0.67, while Argus's own SEC quarters give a fall from 2.79 to 0.67 (−76%); latest quarter −71.5% vs −85.6% from SEC. The EPS version of B-009, which was fixed for revenue (rounds/016/investor-multibagger.md #2)
- acceptance: the stock page's EPS growth figures (TTM YoY and latest quarter YoY) are computed from Argus's SEC diluted EPS when SEC quarters are available, the same way B-009 did for revenue, with the source labeled; Finnhub is the fallback only when SEC data is missing, and labeled so; API/MCP fundamentals agree with the page; tests with faked SEC quarters; live TGTX shows the SEC-derived figures
- status: done (r016, 72f49f1)

### B-166 The "all 181 US releases" calendar checkbox shows 154 rows
- kind: ux · severity: low
- reported by: macro r016
- evidence: the label count doesn't match the rows shown after the noise filter (rounds/016/investor-macro.md)
- status: open

### B-167 Simulate reports concentration only by market value, not at cost
- kind: feature · severity: low
- reported by: multibagger r016
- evidence: the multibagger's 15% cap is at cost; simulate shows only market-value weights (rounds/016/investor-multibagger.md)
- status: open

### B-168 Argus has no cash balance: value, weights, exposure and risk leave cash out
- kind: feature · severity: high
- reported by: trader r017, trader r018, trader r035, trader r038, trader r039, trader r040, trader r041, trader r043, trader r044, trader r045, trader r046, trader r047
- evidence: bot0-sim holds $2,100 cash (21%) of a $10,033 account; the Dashboard shows total value $7,933 and SPY at 44.2% when it is 35% of the account, so the 25%/50% house-rule caps can't be checked in Argus (rounds/017/trader.md #1). Related: B-024
- note: a fix probably needs a per-portfolio starting-cash/deposit concept; setting it on bot0-sim would be a change to the trader's account outside `scripts/sim.py`, so a human should decide how the loop applies it
- r018: still open; Dashboard total $8,733 against a $9,933 account (trader r018)
- r033: after raising $2,256 in sales the Dashboard total fell to $7,754 against a $9,521 account; per-stock caps computed by hand (trader r033 #7)
- r034: Dashboard total $7,806 against a $9,573 account; SPY reads 36.7% of positions vs 29.9% of the account; the round's decision ("hold 18% cash") can't be seen in Argus (rounds/034/trader.md #5)
- r035: Dashboard −4.52% vs SPY −3.71% against `sim.py` −4.64% vs −3.93%: different SPY base (11-13 mid vs close) and no cash (rounds/035/trader.md #6)
- r038: Dashboard excess return −0.05% vs SPY while the account with cash is ~0.5 pp ahead (−7.04% vs −7.55%); SPY shows 34.0% of positions vs 24% of the account (rounds/038/trader.md #2)
- r039: Dashboard excess +0.03% vs SPY while the account with cash is ~0.86 pp ahead (−7.82% vs −8.68%) (rounds/039/trader.md #8)
- r040: Dashboard excess −0.16% vs SPY while the account with cash is ~0.43 pp ahead (rounds/040/trader.md #3)
- r041: Dashboard performance said −0.26% vs SPY (TWR −4.71% vs −4.45%) while the account is ~0.53 pp behind under the sim rule (−5.15% vs −4.62%); 29% cash isn't counted (rounds/041/trader.md #5)
- r043: Dashboard excess +0.60% vs SPY while the account with 28% cash is ~0.3 pp behind (−3.38% vs ≈−3.04%); the brief gives SPY 33.8% vs 24.2% of the account (rounds/043/trader.md #6)
- r044: Dashboard excess +0.69% vs SPY while the account with 28% cash is ~0.2 pp behind; the brief gives SPY 33.8% vs 24.2% of the account (rounds/044/trader.md #5)
- r045: Dashboard excess +0.31% vs SPY while the account with 28% cash is behind it (rounds/045/trader.md #6)
- r046: Dashboard excess +0.62% vs SPY while the account with cash is ~0.67 pp behind (rounds/046/trader.md #4)
- r047: Dashboard excess +0.62% vs SPY while the account with cash is 0.67 pp behind (rounds/047/trader.md, Recommendations)
- status: open

### B-169 SPY's quote day low (Finnhub 745.20) disagrees with Argus's own daily bar (Yahoo 747.88)
- kind: bug · severity: medium
- reported by: trader r017, trader r037
- evidence: 11-13 session; the quote's low is out of line with the S&P 500 index, VOO and IVV; `sim.py` fills at the quote's (high + low)/2, so the SPY fill was 752.66 rather than ~754.00 from the bar (rounds/017/trader.md #2)
- note: any fix changes the referee's fill input; flagged for a human
- r037: NXPI 12-11 quote low 250.575 vs bar low 250.08; fill 254.3625 vs bar mid 254.125, ~$0.65 on the order (rounds/037/trader.md #7)
- status: open

### B-170 No alert for a close below the 50-day or 200-day moving average
- kind: feature · severity: medium
- reported by: trader r017, trader r025, trader r038
- evidence: two of the trader's exit rules are MA breaks; alerts only take price/percent conditions (rounds/017/trader.md #6)
- r025: no "close below" alert at all: NVDA's intraday low 141.17 broke the 145 `price_below` level but the alert didn't fire and nothing shows whether or when it was checked; the trader's exits are close-based (rounds/025/trader.md #2)
- r038: XLV closed 178.40 below its 50-day 180.67 on 12-14; the fixed 177 alert set when the 50-day was ~177.4 didn't fire, so the exit was only caught by pulling indicators by hand; SPY's 735 re-add line has drifted from the 200-day (735.39) (rounds/038/trader.md #1)
- acceptance: alerts accept `close_below_sma` / `close_above_sma` with a period (50 or 200), via API, CLI and the alert form; they are evaluated on the last completed session's close against that session's SMA (not intraday), fire once per crossing, and record the close and SMA in the event; tests cover above→below crossing, no fire while already below, and a period with too little history
- status: done (r038, d9888c5)

### B-171 Market context's top-level date is Sunday 11-15 while its data is from Friday 11-13
- kind: ux · severity: low
- reported by: trader r017, trader r022
- evidence: `/api/market-context` on 11-16 (Mon, before the open) (rounds/017/trader.md #9)
- r022: on Sunday 11-22 `as_of` is 11-22 while every gauge and the yield curve are 11-20 (rounds/022/trader.md #8)
- status: open

### B-172 The CLI has no screener, market, watchlist or research commands
- kind: feature · severity: low
- reported by: trader r017
- evidence: the trader did those steps through the API (rounds/017/trader.md #10)
- status: open

### B-173 "SPY falls 10%" scenario understates risk next to the historical replays
- kind: bug · severity: medium
- reported by: split from B-021 in r017 (income r001, r003, macro r003, r013)
- evidence: SCHD book: scenario −1.5% vs replays −14% to −25%; loop-income r003 −2.5% vs −5.7% to −26.5%; the scenario uses each holding's 1y daily beta vs SPY (labeled since r017, cac6bf4)
- status: open

### B-136 The brief's upcoming dividends are empty while Coming up lists three
- kind: bug · severity: low
- reported by: income r012, income r013, income r014, trader r018
- evidence: rounds/012/investor-income.md #4
- r014: narrowed — the brief now lists O's 11-13 payment, but on a Sunday-evening run misses Monday's PG payment and XOM ex-date
- r015: brief lists O, PG and XOM, the same as Coming up (income confirmed fixed on a weekday run)
- r018: reopened: the brief's `dividends_upcoming` is empty while Coming up (14 days) lists TMUS's announced 11-25 ex-dividend, 9 days out; the brief's window is shorter (trader r018 #5)
- acceptance: the brief's upcoming dividends use the same window as the Dashboard's Coming up (14 days) or a shared constant, and the payload states its window (`days_ahead` or similar); with a holding whose announced ex-date is 9 days out, the brief lists it; a test covers an ex-date between 8 and 14 days out
- status: done (r018, 547a110)

### B-174 Dashboard "SPY, last session" becomes a flow-weighted blend after a same-day buy
- kind: bug · severity: high
- reported by: trader r018, trader r020, trader r023
- evidence: tile read SPY −1.91% before the TMUS buy, −1.77% after (caption "today's buys from the fills, SPY alike"); −1.77% is a money-weighted SPY shadow of the flows and matches no SPY move; the Holdings row says SPY −1.91% (rounds/018/trader.md #1)
- r020: brief `benchmark.change_pct` −0.3058% (SPY close to close) became `benchmark_day_pct` −0.2853% after the NVDA buy (trader r020 #7)
- r023: the same flow weighting moves the since-start return: after BUY NVDA 4.2627 @ 164.215 (close 165.05) bot0-sim 11-23 `twr_pct` went −5.418 → −5.622 and `excess_pct` −1.383 → −1.587; the day's return became 214.96 / (7,096.21 + 700) instead of ÷ 7,096.21; the tile shows SPY +4.30% while SPY rose 4.71% (rounds/023/trader.md #3)
- acceptance (r023): a BUY timestamped in or at the end of a session (including exactly 16:00 ET, the sim's fill time) at a known fill is an end-of-session flow for that session's return: the day's return is (gain including the buy's fill-to-close move) ÷ start-of-day value, so a buy that rose from fill to close never lowers the day's or the since-start TWR; the mirror rule holds for sells (consistent with B-117's Day P&L); the SPY shadow uses the same rule so the "SPY, last session" tile and `benchmark_day_pct` equal SPY's close-to-close move; Day P&L unchanged; regression tests for a buy at 16:00 ET that rose fill→close and for a sell; bot0-sim 11-23 TWR ≈ −5.42% not −5.62%
- note (r023): in-session buys are end-of-session flows (`day_base` guard keeps big buys vs a tiny start in the base); Dashboard Day % = /performance step; `benchmark_day_pct` = SPY close to close. Live: tile SPY +4.30% → +4.71%, Day % 2.76% → 3.03%, Day P&L unchanged; since-start TWR −5.622 → −5.662 (not −5.42: the 11-16 TMUS and 11-18 NVDA buys, also stamped 16:00 ET, fell fill→close and now count against the start-of-day value, consistently)
- status: done (r023, 983b518)

### B-175 `/api/history` and the stock-page chart end a session early after the close
- kind: bug · severity: medium
- reported by: trader r018
- evidence: ~5 h after the 11-16 close `/api/history/ADBE`, TMUS and SPY end at the 11-13 bar; `/t/ADBE` header "246.00 · close Mon, Nov 16" over a last candle "C 243.08" (11-13); performance/risk already fill the session from quotes (`closes_from_quotes`), the chart and history don't (rounds/018/trader.md #2)
- acceptance: when stored daily bars end before the quote's last completed regular session (`session_date`), `/api/history` (daily interval; CLI and MCP alike) appends a provisional bar for that session built from the quote's regular-session open/high/low/close, marked `provisional: true`, without storing it as a real bar; once Yahoo's bar arrives the real one is returned and nothing is duplicated; the stock-page chart shows that candle and its OHLC readout names the bar's date; tests: bars ending one session before `session_date` → one provisional bar appended; real bar present → unchanged; intraday or weekend → no extra bar
- status: done (r018, 9ee1853)

### B-176 Earnings date changes show no "moved from" marker
- kind: feature · severity: low
- reported by: trader r018, trader r019
- evidence: INTU earnings listed 11-19 in r017's brief and events, 11-20 amc in r018, with no note or previous date (rounds/018/trader.md #4)
- r019: INTU flipped back 11-20 → 11-19 amc (finnhub) with no marker either time; for an after-close report the date decides which session's fill precedes the numbers (rounds/019/trader.md #4)
- status: open

### B-177 Screener TTM gaps after B-019: no Q4 derivation, FY can lag, no TTM FCF or margins
- kind: feature · severity: medium
- reported by: split from B-019 in r018
- evidence: TTM is empty where SEC has no 3-month Q4 frame (AAPL, MSFT); FY columns always use last calendar year, so a June-2026 FY may still show FY2025; FCF yield, gross and net margin stay FY-only (r018 B-019 commit b22ab5a)
- r019: with B-180's staleness flag, 490 of 4,084 rows are stale; ~194 have Aug–Oct fiscal years (AAPL, V, DIS, QCOM, SBUX, MU, COST) whose fiscal Q4 is only in the 10-K as a full year; deriving Q4 = FY − 9M from annual frames would fix most (programmer r019)
- r019: balance-sheet ratios (P/B, liabilities/equity, current ratio) aren't flagged when the latest balance sheet is stale (programmer r019)
- r020: 27 of 240 companies above $50B are stale (AAPL, V, MU, COST, PANW, QCOM, DIS, INTU, TDG, BDX; also CEG, WMB) and silently drop out of every TTM screen; KLAC isn't stale but has null `ttm_through`/`pe_ttm`; no count of excluded rows on the page (trader r020 #3)
- acceptance (picked r020, Q4 derivation): when SEC has no 3-month frame for a company's fiscal Q4, the screener derives it as FY − the first three quarters of that fiscal year (revenue, net income, EPS-diluted where available, and any other additive line the TTM uses), only when all four periods are present, the FY spans 330–380 days and the result passes B-178's guards (not negative when FY and quarters are positive); the derived quarter feeds `revenue_q`, latest-quarter growth and TTM, and the row's `quarter_end` moves forward so it is no longer stale; the response counts rows still excluded for no current TTM and the Screener page shows that count under the match count; tests: a fixture with an August fiscal year and no Q4 frame gets a derived Q4 and a current TTM; a negative derivation stays null; live, AAPL/V/COST are no longer stale
- r020 shipped (5fc9385): fiscal-Q4 derivation from frames (revenue, operating and net income), TTM anchored on the newest closed fiscal year (fixed MSFT, KLAC), `quarter_derived` flag, `excluded_no_ttm` count on the Screener page; >$50B stale rows 27 → 16, no `pe_ttm` 81 → 56
- still open: COST, AZO (16-week fiscal quarter puts two quarters in one calendar frame); BDX, COR, APD wait for their 10-Ks; V, MU, DIS, QCOM have a derived current quarter and P/E TTM but `revenue_ttm` still null (investigate); TTM FCF and margins; stale balance-sheet ratios
- status: open (partly done r020, 5fc9385)

### B-178 FIX Q4 2025 revenue derived as −$4.62B (FY revenue is the Q1 figure); TTM, P/E, margins and screener wrong
- kind: bug · severity: high
- reported by: trader r019
- evidence: `argus financials FIX` quarterly 2025-12-31 revenue −4,624,288,000; screener FY2025 revenue 1,831,286,000 = Q1 2025's; `revenue_ttm` 5.27B while one quarter is 3.77B; stock page P/S 3.0, net margin 30.9%, ROE 55.2%; FIX passed a P/E TTM screen; `revenue_unreliable` False (rounds/019/trader.md #1)
- acceptance: an annual (FY) fact is accepted only when its period spans about a year (e.g. 330–380 days) and isn't smaller than any reported quarter of that fiscal year; a derived fiscal-Q4 value for an additive line (revenue, gross profit, operating income) is never published when it's negative while the FY and quarters are positive (left null and marked instead); the screener's FY and TTM figures use the same guarded facts, and `revenue_unreliable` is set when TTM revenue is less than the largest single quarter; tests with a company-facts fixture where the FY revenue tag holds a 3-month value; live FIX shows no negative quarter and a TTM revenue of at least the latest quarter's
- status: done (r019, ef97ee8)

### B-179 The sim fills at a pre-report mid while the after-hours reaction is visible (look-ahead)
- kind: feature (process) · severity: high
- reported by: trader r019, trader r022
- evidence: NVDA mid 154.26 (11-17) vs ext_price 162.94 (+4.8%) after its beat; a buy books ~+5.6% for free; the trader passed by choice (rounds/019/trader.md #2)
- note: needs `scripts/sim.py` or the schedule to change, which the loop may not edit; flagged for a human in r019's summary
- r022: NVDA sold at mid 134.11 vs a known close of 125.53 (+6.8%); the two sells gained $71.65 over the close valuation (rounds/022/trader.md #6)
- r036: on a −3% day the mid fill sits ~1.5% above the close (SPY mid 714.17 vs close 703.50), so dip buys book a loss at once; suggestion: show the fill estimate beside the close (rounds/036/trader.md #6)
- status: open (human)

### B-180 Screener "latest quarter" can be two quarters stale with no flag (D: Q1 2026 in mid-November)
- kind: bug · severity: medium
- reported by: trader r019
- evidence: `POST /api/screener` (revenue_growth_q_yoy_pct ≥ 15) returns D with `latest_quarter` and `ttm_through` "Q1 2026", latest-quarter growth 24.6%, P/E TTM 20.0; the other 53 rows are on Q3 2026 or equivalent (rounds/019/trader.md #3)
- acceptance: find why D's Q2/Q3 2026 frames are missing and fix it if it's in Argus's SEC frames handling; independently, every screener row carries `quarter_end` (date) and `quarter_stale: true` when its latest quarter ended more than ~135 days before today; stale rows are excluded from latest-quarter and TTM filters (their q/TTM fields are null or flagged so they don't pass) and are marked on the Screener page; tests: a row whose latest quarter is 7 months old is flagged and doesn't pass a latest-quarter growth filter, a current one does
- note: D's Q2/Q3 2026 10-Qs are absent from SEC's own XBRL data (company facts and frames), as for NEE, SO, DUK, AEP, ETR, SRE, EXC, PLD, DLR; not an Argus bug
- status: done (r019, 3651f0d)

### B-181 Events mark a held stock's dividend payment `held: false` when the bot bought after the ex-date
- kind: ux · severity: low
- reported by: trader r019, trader r036
- evidence: `/api/events` LNG dividend_pay 11-17, ex 11-09, `held: false`, amount 0 while 3.234 LNG is held (bought 11-13); the stock page says "not owed" correctly (rounds/019/trader.md #5)
- r036: the reverse case: `/api/events` marks sold NVDA's 12-23 dividend payment `held: true` (entitled via the 12-02 ex-date, sold 12-03); suggest a separate `entitled`/`held_on_ex_date` flag and keep `held` for current positions (rounds/036/trader.md #7)
- acceptance: `/api/events` dividend rows (and the brief/Dashboard that use them) separate "held now" from "entitled": `held` is true only for a current position; a new `entitled` flag (true when shares were held on the ex-date) carries the amount; a position bought after the ex-date shows `held: true, entitled: false, amount: 0` and a sold position entitled via the ex-date shows `held: false, entitled: true` with its amount; the Dashboard Coming up keeps its current behaviour; tests cover both cases; live on bot0-sim: NVDA 12-23 payment `held: false, entitled: true, amount 1.07`
- status: done (r036, 6e310d0)

### B-182 `argus fundamentals` (CLI) returns `pe_ttm: null` for a symbol the server hasn't quoted yet
- kind: bug · severity: medium
- reported by: trader r020
- evidence: `uv run argus fundamentals DE --json` three times: `pe_ttm: null` with `eps_ttm: 18.0`, `sources.pe_ttm: "sec"`; `/api/fundamentals/DE` 35.82; after the API call the CLI returned 35.82; same for FIX and CMI (rounds/020/trader.md #1)
- acceptance: `fundamentals()` computes `pe_ttm` from the quote it fetches itself (passed straight to the P/E step, not via a cache another process fills), so the CLI, MCP and API return the same `pe_ttm` for a symbol on a cold quote cache whenever a price and positive EPS exist; test: with an empty quote cache and a stubbed quote provider, the CLI/app path returns a non-null `pe_ttm` equal to price / EPS
- status: done (r020, 9c1c0c1)

### B-183 Notes on watchlist names never appear in the brief's notes due
- kind: ux · severity: medium
- reported by: trader r020
- evidence: note 7 (NVDA, `review_on` 2026-11-18, NVDA on the watchlist, not held); `GET /api/brief/bot0-sim` on 11-18 `theses_due: []`; the brief filters notes to held symbols (rounds/020/trader.md #2)
- r021: note 9 (INTU, watchlist, `review_on` 2026-11-20) absent from the brief's `theses_due` (trader r021 #2)
- acceptance: the brief's notes-due list includes due/overdue notes on symbols in any of the account's watchlists (and portfolio-less notes on any symbol the account tracks), each marked `held: true|false`, alongside held-symbol notes; superseded/archived notes stay excluded; the Dashboard brief card shows them; test: a due note on a watchlist-only symbol appears with `held: false`, a due note on a held symbol still appears, an archived one doesn't
- note: new `GET /api/portfolios/{ref}/notes-due` and a Dashboard "Notes due" card; in the "all" view, notes on symbols neither held nor watched no longer appear
- status: done (r021, 92177a8)

### B-184 Stale screener rows still carry `revenue_q` (and the previous quarter)
- kind: bug · severity: low
- reported by: trader r020
- evidence: PTC, INTU, ESE (`quarter_stale: true`) have growth, TTM and P/E null but `revenue_q` 600,049,000 (PTC) and 8,558,000,000 (INTU); a quarterly revenue filter still passes stale data (rounds/020/trader.md #4)
- acceptance: for rows with `quarter_stale: true`, every latest-quarter field (`revenue_q`, its previous/year-ago companions, and any other `*_q*` value) is null, so no quarterly filter passes them; FY fields stay; test: a stale row has all quarter fields null and fails a `revenue_q` filter, a current row keeps them
- note: r020 also made `revenue_q` a screen field (period "latest qtr"); balance-sheet ratios (P/B, D/E, current ratio) stay on stale rows as point-in-time values
- status: done (r020, 88bcbe0)

### B-185 Screener P/E TTM uses net income including noncontrolling interests (LNG 13.4 vs 20.8 on the stock page)
- kind: bug · severity: medium
- reported by: trader r021
- evidence: screener LNG TTM net income 4.50B and P/E TTM 13.4; the stock page's SEC quarters sum to 3.04B (EPS 14.19) and P/E 20.8; the 1.46B gap is about Cheniere's noncontrolling interest; MLM also differs (15.7 vs 13.4) (rounds/021/trader.md #1)
- acceptance: the screener's TTM (and FY) net income uses the attributable-to-parent concept (`NetIncomeLoss`) in preference to `ProfitLoss` / consolidated net income including NCI, matching the statements on the stock page; LNG's screener P/E TTM is within a few percent of the stock page's SEC-based P/E; MLM's gap is explained or fixed; test: a company with both `ProfitLoss` and `NetIncomeLoss` frames gets the `NetIncomeLoss` value, one with only `ProfitLoss` still gets a value
- note: root cause was SEC frames serving Cheniere's proxy (DEF 14A) pay-vs-performance `NetIncomeLoss` (consolidated, NCI included) for CY2024/CY2025; fix replaces such a figure with `ProfitLoss` − NCI. MLM's gap is share count (≈11M shares issued in Q3 2026), not net income; the screener's figure is the more current one
- status: done (r021, 88f039b)

### B-186 P/E TTM windows differ silently between the stock page and the screener (NVDA 15.7 vs 18.3)
- kind: ux · severity: low
- reported by: trader r021, trader r022
- evidence: after NVDA's 11-17 report the stock page's P/E TTM switched from SEC to Yahoo EPS (which includes the new quarter) while the screener stays on SEC quarters; neither says which quarter its TTM runs through (rounds/021/trader.md #3)
- r022: still differs: stock page 13.48 (Yahoo eps 9.31) vs screener 15.72 (SEC TTM through July) (rounds/022/trader.md #7)
- status: open

### B-187 Dashboard performance chart's end label covers an axis label
- kind: ux · severity: low
- reported by: trader r021, trader r023
- evidence: desktop dashboard, the "−5.7%" end label of the performance line overlaps the "−6.0%" y-axis label (rounds/021/trader.md #7)
- r022: trader saw the end label clear of the axis labels on the desktop dashboard (rounds/022/trader.md); no commit targeted it
- r023: back: "bot0-sim −5.6%" end badge covers the −6.0% tick at 1400 px; the stock page's "165.05" price tag covers 160.00. Suggest hiding ticks that collide with an end badge (rounds/023/trader.md #5)
- status: open (reopened r023)

### B-117 Selling after the close removes the sold shares' session loss from Day P&L
- kind: bug · severity: high
- reported by: macro r009, macro r012, trader r022
- evidence: loop-macro `day_pnl` 438.52 before SELL 6 GLD @ 368.57 at 22:18 ET, 468.16 after (GLD's −88.92 became −59.28 on 12 sh); `/performance` keeps +$438.52 for the 10-28 → 10-29 step; the sell-side twin of B-046 (rounds/009/investor-macro.md #3)
- acceptance: shares sold by a SELL timestamped after the regular-session close of the quote's session (next-session money, as in B-046) still count as held for that session: Day P&L and Day % (portfolio totals, per-position rows, header, brief totals) are unchanged by such a sale and equal the performance series' step for that session; after-hours P&L doesn't count the sold shares; a regression test mirroring the B-046 one (sell after close at the close price and at a post-market price)
- r010: confirmed working: Day P&L −60.62 equals the Performance step for 10-30 after netting the 10-29 evening flows (macro r010)
- r022: broken again for the sim's sells: bot0-sim brief `day_pnl −309.01` (−3.36%) before SELL NVDA 6.127 and SPY 1.5 dated 2026-11-20T21:00Z (the close itself); after them `day_pnl −144.62` / `−2.00%`, Dashboard "last session" −2.00% vs SPY −3.64% (rounds/022/trader.md #4)
- acceptance (r022): a SELL timestamped at or after the session close (including exactly 16:00 ET = the sim's fill time) leaves that session's Day P&L and Day % unchanged (portfolio, per-position, brief, Dashboard card); regression test with a sell dated exactly at the close
- note (r022): sells in the session (including the sim's 16:00 ET stamps at the mid) now count from the prior close to their fill, matching the `/performance` step; bot0-sim 11-20 Day P&L is −237.35 (−2.58%), not −309, because the mid fills were above the close
- status: done (r022, b41501d; first done r009, e883e3d)


### B-188 B-185's NCI rule overstates P/E when the minority's units are exchangeable into common (QSR 22.3 vs 17.0)
- kind: bug · severity: high
- reported by: trader r022
- evidence: screener QSR `net_income_ttm` 1.50B, `pe_ttm` 22.25, market cap 33.37B (457.7M shares); stock page `eps_ttm` 4.30 (SEC diluted, quarters sum 1,969M net income), P/E 16.96. The RBI partnership units are in diluted shares but their profit is now subtracted (rounds/022/trader.md #1)
- acceptance: QSR's screener P/E TTM is within ~5% of the stock page's SEC-based P/E; LNG stays ≈19.9 (B-185 not regressed); the NCI-subtraction only applies when the minority's units are not part of the share count used for market cap (e.g. diluted EPS × diluted shares ≈ consolidated profit means keep consolidated); test fixtures for a QSR-like and an LNG-like company
- status: done (r022, f47d348)

### B-189 DVA, PAA, WES and BRK.B are missing from the screener universe
- kind: bug · severity: medium
- reported by: trader r022
- evidence: `POST /api/screener` with no filters and `include_otc` returns 5,250 rows without them; their quotes work; THC, VZ, KMI, EPD, ET, MPLX are present (rounds/022/trader.md #2)
- r023: not a universe gap: DVA, PAA, WES are present (seen in small market-cap buckets) and Berkshire is listed as `BRK-B`; the screener caps results at 500 rows without saying so (now B-193) (rounds/023/trader.md #2)
- status: won't do: not a bug; the 500-row cap is B-193

### B-190 Research → News keeps only the latest 25 items, so weekend news pushes out the session's own
- kind: bug · severity: medium
- reported by: trader r022 (related: B-105, B-110)
- evidence: Monday 02:13 UTC `/api/research/NVDA` returned 25 items all from 11-22 20:05 to 11-23 01:47, none from the 11-20 session in which NVDA fell 14%; LNG 0 items, TMUS 6 (rounds/022/trader.md #3)
- acceptance: Research → News (API and page) always includes the last completed US session's items for the symbol (up to a sensible cap) even when more recent items exceed the limit, or groups items by session/date with the last session present; the window reaches back at least to the last completed session on a Monday; test with a fake feed of 30 weekend items plus 5 session items
- note (r022): Finnhub truncates /company-news to ~250 newest items, and the brief's 2-day fetch was cached per symbol (B-105); Research now keys the cache by (symbol, days, session), backfills the last session's days, and appends up to 10 of its headlines
- status: done (r022, 28023b5)

### B-191 Exit alerts and thesis notes stay active after a position is fully sold
- kind: ux · severity: low
- reported by: trader r022, trader r031
- evidence: after selling all NVDA, alert 6 (price_below 130) stayed active and thesis note 8 stayed open until switched off by hand (rounds/022/trader.md #5)
- r031: after selling all NVDA, Notes due still lists five NVDA notes (one "overdue") and the NVDA exit alert stays active (rounds/031/trader.md #4)
- acceptance: when a sell brings a position in a portfolio to zero, Argus marks that symbol's active price alerts for the owner as inactive (or flags them "position closed") and the Notes due list leaves out notes on symbols no longer held, or shows them separately as "closed position"; the API response of the closing sell says what was switched off; nothing is deleted; tests: full sell deactivates the alert and drops the note from due; partial sell changes nothing
- status: done (r031, 7523279)

### B-192 Screener P/E TTM 120 for ESRT, which lost money over the TTM (stock page: EPS TTM −0.01, no P/E)
- kind: bug · severity: high
- reported by: trader r023 (related: B-188, B-185)
- evidence: screener ESRT `pe_ttm 120.03`, `net_income_ttm 12,968,000`, `ttm_through Q3 2026`; SEC quarterly net income 5.895M + (−39.554M) + 2.995M + 32.172M = 1.508M; diluted EPS sum −0.01; `/api/fundamentals/ESRT` `pe_ttm null` (rounds/023/trader.md #1)
- acceptance: the screener's TTM profit for ESRT is computed on one basis for all four quarters and agrees with Argus's quarterly statements; when the TTM diluted EPS sum is ≤ 0 (or TTM profit on the chosen basis is ≤ 0) `pe_ttm` is null, so ESRT has no positive P/E; QSR stays ≈17 and LNG ≈19.9 (B-188/B-185 not regressed); an ESRT-like test fixture
- note (r023): periods whose EPS can't tell the basis take the company's majority basis; new `eps_diluted_ttm` row field; pe_ttm null when TTM diluted EPS ≤ 0. Live: ESRT 12.968M/120.03 → 1.508M/null; QSR, LNG unchanged; TTM NI moved for SUI, SLG, NIXX, CETX, FIEE; 74 more rows lose P/E TTM (mostly bad SEC units/tags; HLIT may be a false null); PWP still mixes bases
- status: done (r023, 4dd257b)

### B-193 The screener silently caps results at 500 rows (no truncation flag, no offset); BRK.B not found as BRK-B
- kind: bug · severity: medium
- reported by: trader r023 (via B-189, trader r022)
- evidence: `POST /api/screener {"filters":{},"limit":6000,"include_otc":true}` returns `matches 5249` but 500 rows (`min(limit, 500)` in `app.screen_stocks`), with no flag; this made B-189 look like missing stocks (rounds/023/trader.md #2)
- acceptance: the screener response says when rows are truncated (`truncated: true`, the applied `limit`, `offset`, total `matches`) and accepts an `offset` to page through results (API, and the CLI/MCP screener if they expose it); the Screener page says "showing N of M" when truncated; `BRK.B` (dot) finds `BRK-B` in screener symbol lookups/search; tests for truncation, offset paging and the dot alias
- note (r023): response has `matches`, `offset`, `limit` (≤500 per call, `SCREEN_MAX_ROWS`), `truncated`; `offset` pages; new `symbols` filter (BRK.B / BRK/B → BRK-B) with `symbols_not_matched`; API + MCP + Screener page ("showing 1–200 of N", Previous/Next, symbols box); no CLI screener exists (B-172). Programmer noticed odd ROE outliers (RCMT 30,844%) and P/E 0.0 rows when sorting by ROE; unverified
- status: done (r023, 87da442)

### B-194 No "what if I'd held" for a sold position; a re-entry isn't linked to the earlier exit
- kind: feature · severity: low
- reported by: trader r023
- evidence: NVDA sold 11-20 at 134.11, re-bought 11-23; the exit cost $185 against holding and nothing in Argus shows it; the old thesis (note 8) and the new one (note 13) are unlinked (rounds/023/trader.md #6)
- status: open

### B-195 Screener row mixes bases: HLIT net income positive (P/E 870) while EPS and SEC statements show a loss
- kind: bug · severity: medium
- reported by: trader r024
- evidence: HLIT screener net income +$1.2M FY, +$9.3M TTM → P/E 870, ROE positive; EPS TTM −0.30 and SEC statements show FY −$43.3M, TTM −$35.2M; looks like continuing-ops vs total net income (rounds/024/trader.md #2)
- acceptance: the screener's net income uses the same concept as the statements/EPS (prefer total `NetIncomeLoss` over a continuing-ops tag, or pick per company consistently); HLIT shows a TTM loss and no P/E TTM; ROE follows; QSR/LNG/ESRT unchanged; unit test with both tags present
- note (r024): cause was SEC frames serving the proxy statement's (DEF 14A) pay-versus-performance NetIncomeLoss, not a continuing-ops tag; a profit from a different filing than diluted EPS, where EPS × shares is a loss, is replaced by that loss; no FY P/E when FY diluted EPS ≤ 0. HLIT FY −$43.4M, TTM −$35.3M, no P/E; MYSZ, UPLD, BYND, GWAV, STEM now losses; P/E < 1 rows 53 → 41. Side effects: 43 rows lose FY P/E via the EPS rule (LYV, COHR, BILL, HPE); HLIT earnings growth −210%; BYND TTM EPS +32.91 against a TTM loss
- status: done (r024, 790154a)

### B-196 P/E TTM and its valuation-band percentile count one-off gains as earnings (GOOGL 14.6, "0th percentile")
- kind: feature · severity: medium
- reported by: trader r024
- evidence: GOOGL Q2 net income $112B on $120B revenue (non-operating gain); forward EPS below TTM EPS; P/E 14.6 shown as the cheapest in its history (rounds/024/trader.md #3)
- r025: BYND net margin 124% / net income TTM +$314M on $253M revenue from a $548.7M gain on debt restructuring (`GainsLossesOnRestructuringOfDebt`) while diluted EPS is negative (programmer r025)
- status: open

### B-197 The provisional last-session history bar has `v: null` hours after the close
- kind: ux · severity: low
- reported by: trader r024
- evidence: `argus history INTU --period 5d` last bar 2026-11-24 `provisional: true, v: null` about five hours after the close (rounds/024/trader.md #4)
- status: open

### B-198 Alerts created with an API key are recorded as `created_by: "ui"`
- kind: bug · severity: low
- reported by: trader r024
- evidence: alerts 9 and 10, created through the API with bot0's key, show `created_by: "ui"` (rounds/024/trader.md #6)
- acceptance: alerts (and other records with a source/created_by field) created through an API-key-authenticated request are recorded as `api` (or the CLI/MCP source when that client sets it), not `ui`; requests from the web UI still record `ui`; a test covers an API-key-created alert
- note (r024): `actor(request)` in the API returns `api` for a Bearer header, `ui` for the sign-in cookie; 16 write routes (alerts, notes, transactions' `source`, watchlists, portfolios, targets, peers, valuation) use it; MCP keeps `mcp`, CLI `cli`. Not done: the UI labels only `mcp` as "Agent", so `api` alerts show "You" and Transactions shows the raw word "api"; future sim.py trades will carry source `api`
- status: done (r024, bb7be82)

### B-199 BYND reverse split mixes EPS bases: EPS TTM +68.26, P/E 0.065, net margin 124% for a loss-maker
- kind: bug · severity: high
- reported by: trader r025
- evidence: SEC quarterly diluted EPS −37.96, 72.70 (derived as annual − YTD across the split), −0.06, −0.06, −4.32; implied shares 2.6M / 5.6M / 475M / 475M / 19M; `/api/fundamentals` EPS TTM 68.26, P/E TTM 0.065; stock page P/E 0.1 and net margin 124.1%; screener EPS TTM +32.91 against net income TTM −$288M (rounds/025/trader.md #1)
- acceptance: per-share figures are put on one share basis (the latest) before quarters are derived or summed, using the split ratio (from the split history or the implied share-count jump); a derived quarter isn't built by subtracting EPS from different bases; when the bases can't be reconciled, EPS TTM and P/E are null rather than wrong; BYND EPS TTM is negative with no P/E and no positive net margin; regression test with a reverse split between quarters
- note (r025): diluted EPS now goes to the newest filing's share basis before quarters are derived or summed; derived fiscal Q4 is share-weighted; `eps_split_adjusted` lists applied splits. BYND EPS TTM +68.26 → −16.80, P/E null. Net margin 124% stays: it's a real $548.7M debt-restructuring gain in Q4 2025 (one-off, see B-196). Screener EPS TTM (+32.91) not changed: B-202. SOW GOOD and BRC EPS TTM flipped to negative
- status: done (r025, 549f7f7)

### B-200 Screener rows still mix net income and EPS signs (LYV net income $496M, ROE 108.6% with FY EPS −0.24)
- kind: bug · severity: medium
- reported by: trader r025
- evidence: LYV net income +$496M, ROE 108.6%, FY diluted EPS −0.24; COHR +$49.4M with EPS −0.52; BILL +$23.8M with EPS −0.07; the rows still pass margin and ROE screens (rounds/025/trader.md #3; follows B-195, which only removed the P/E)
- acceptance: when a screener row's full-year net income and full-year diluted EPS have opposite signs, net income is taken from a source consistent with EPS (the attributable-to-common figure or EPS × diluted shares) or set to null, and margin/ROE built from it follow; LYV, COHR and BILL no longer show positive net income or pass a positive-ROE/net-margin filter; regression test
- note (r025): a FY profit against a loss per share becomes EPS × diluted shares (common shareholders' loss: NCI accretion, preferred dividends, convertible adjustments); without shares, or a loss against a profit per share, it's null; margin/ROE/ROA/growth follow; TTM follows only when the year was corrected. LYV +$496M → −$55.6M (ROE 108.6% → −12.2%), COHR +$49.4M → −$80.5M, BILL +$23.8M → −$7.3M; 77 rows changed; FY sign mismatches 63 → 0. 177 rows still have TTM net income and TTM EPS of opposite signs (TTM EPS unreliable there: KOPN, ALIT 72.96, SI 212.41): B-203
- status: done (r025, cae6c2d)

### B-201 An unknown URL renders a blank page (`/stock/BYND`)
- kind: ux · severity: low
- reported by: trader r025, trader r038
- evidence: `/stock/BYND` shows an empty body with no not-found message; the stock route is `/t/:symbol` (rounds/025/trader.md #6)
- r038: `/portfolio` signed in shows only the header and an empty body; the signed-in router has no `*` route while the signed-out one does (frontend/src/App.tsx) (rounds/038/trader.md #7)
- status: open

### B-202 Screener EPS TTM mixes share bases across a reverse split (BYND +32.91)
- kind: bug · severity: medium
- reported by: trader r025, programmer r025
- evidence: screener `eps_diluted_ttm` for BYND +32.91 is built from SEC frames that mix pre- and post-split EPS (1-for-30); the stock page is fixed by B-199 (−16.80) (rounds/025/trader.md #1)
- r026: screener still shows BYND EPS TTM +32.91 (trader r026 re-check)
- acceptance: the screener's `eps_diluted_ttm` puts every quarter on the newest share basis (reusing B-199's detection) or nulls it when the basis can't be determined; BYND's screener EPS TTM is negative and within a few percent of the stock page's −16.80; report how many of B-203's 177 sign-disagreeing rows remain after the fix; test: a reverse-split fixture gives a consistent-basis TTM EPS
- note: screener reuses B-199's `share_basis` (via per-concept SEC lookups for companies whose diluted shares differ >1.2x across frames), rescales frames, weights base-year/derived quarters by shares, nulls unplaceable filings; `share_basis` now ignores a split the next filing undoes (CRC stock-page EPS TTM 2.21 → −5.67). Live: BYND +32.91 → −16.48, ALIT 72.96 → −38.69; B-203 sign disagreements 177 → 85. First rebuild after restart ~10 min
- status: done (r026, 9fbdc5d)

### B-203 Screener TTM net income and TTM EPS disagree in sign on 177 rows; TTM EPS looks unreliable (ALIT 72.96, SI 212.41)
- kind: bug · severity: medium
- reported by: programmer r025
- evidence: after B-200, 177 screener rows have TTM net income and TTM diluted EPS of opposite signs; TTM EPS values like KOPN ≈ 0, ALIT 72.96, SI 212.41 suggest mixed bases or units (possibly related to B-202)
- r026: after B-202, 85 rows remain (78 of the original 177); SI is a de-SPAC legacy-share basis (stock page −1.62, screener 212.41) blocked by the 100x share guard; RYTM, NEXT, ONDS, USPH, BW look like net-income scale or NCI/preferred issues in the TTM net income frames (programmer r026)
- status: open

### B-204 VIX gauge shows a non-session (Thanksgiving) bar as the previous session's close (26.80 vs 28.29)
- kind: bug · severity: medium
- reported by: trader r026
- evidence: on 11-26 night `/api/market-context` `^VIX` last 26.8, `as_of` 2026-11-25, 1D −5.27%; `/api/history/^VIX` has an 11-25 bar (c 28.29) and an 11-26 bar (c 26.80) though 11-26 was a market holiday (Cboe overnight trading); fear & greed's volatility and term parts mix 11-26 VIX with 11-25 VIX3M (rounds/026/trader.md #1); related to B-159
- acceptance: index/ETF daily bars dated on a non-NYSE-session day (weekend or NYSE holiday) are not used as a gauge's `last` and do not count as a session in market context; the VIX gauge on 11-26 night reads 28.29 dated 11-25 with its 11-25-vs-11-24 change; fear & greed's VIX and VIX/VIX3M parts use the same session date; tests: a VIX series with a holiday bar → gauge uses the last real-session bar; a normal series is unchanged
- note: Yahoo stamped the ^VIX quote 11-26 (Cboe global hours) and `session_date()` filed it under 11-25; market context now drops non-NYSE-session bars and quotes for stocks/ETFs/indices (futures, FX, crypto unchanged). Live: VIX 26.8 (−5.27%) → 28.29 (+7.32%) as of 11-25; F&G 18.8 → 17.9. `/api/history/^VIX` still returns the 11-26 bar
- status: done (r026, e13bb3a)

### B-205 Stock page net margin includes noncontrolling interests: LYV +0.54% while EPS TTM is −0.22
- kind: bug · severity: medium
- reported by: trader r026
- evidence: `/api/fundamentals/LYV` `net_margin_pct` +0.54 (sec) next to `eps_ttm` −0.22; the last four quarters' statement net income sums to +$151M while EPS sums to −0.22; the screener (B-200) says −$39.4M (rounds/026/trader.md #2)
- acceptance: statements and fundamentals use net income attributable to the parent (`NetIncomeLoss`) in preference to consolidated `ProfitLoss` when both exist (falling back to `ProfitLoss` − NCI, then `ProfitLoss`); LYV's stock-page TTM net margin is negative and consistent in sign with EPS TTM and close to the screener's figure; companies without NCI are unchanged; test with an LYV-like fixture (ProfitLoss positive, NetIncomeLoss negative)
- note: LYV already used `NetIncomeLoss`; the gap is redeemable-NCI accretion (EPS is on income to common). TTM net margin now follows B-200's rule (EPS TTM × mean diluted shares ÷ revenue when signs disagree; None without shares). Statement net income order is now NetIncomeLoss from report filings, then ProfitLoss − NCI, then ProfitLoss. Live: LYV +0.54% → −0.19%; QSR NI Q3 704M → 542M (margin 20.1% → 15.3%); BYND margin +124% → −120%; LNG, MSFT, AAPL unchanged
- status: done (r026, 9db122b)

### B-206 DCF defaults pair today's FCF with the 5-year median multiple (ADBE "284% undervalued")
- kind: ux · severity: medium
- reported by: trader r026
- evidence: ADBE default exit multiple = 5y median P/FCF 25.5 against 8.6 today, fair value $893.50 vs $232.83 price; the math is right, the default misleads (rounds/026/trader.md #3)
- status: open

### B-207 Screener P/E TTM (market cap ÷ net income) differs from the stock page's price ÷ EPS and isn't labelled
- kind: ux · severity: low
- reported by: trader r026
- evidence: ADBE 12.44 vs 12.99, LNG 20.30 vs 21.06 on the same EPS (rounds/026/trader.md #5)
- status: open

### B-208 "Coming up (next 14 days)" lists an event that already happened (INTU's 11-19 report)
- kind: ux · severity: medium
- reported by: trader r026, trader r030
- evidence: Dashboard Coming up on 11-26 lists INTU earnings 11-19 (rounds/026/trader.md #7)
- r030: NVDA's 12-02 ex-dividend still listed as upcoming in events, the brief and Dashboard Coming up after the 12-02 session closed, while Dividends counts it received (rounds/030/trader.md #1)
- acceptance: events whose date is on or before the last completed session (earnings already reported, ex-dividend dates already passed) don't appear in Dashboard "Coming up", the brief's upcoming events or `/api/events` upcoming lists; an event dated today before the session closes still shows; tests cover an ex-date equal to the last session and an earnings date in the past
- status: done (r030, 3c11961)

### B-209 Sector drift treats "ETF" as a sector, so a sector target held through an ETF (XLV) can't be set
- kind: ux · severity: low
- reported by: trader r026
- evidence: the sector drift table has an "ETF" row instead of look-through sectors (rounds/026/trader.md #8)
- status: open

### B-210 VIX 1D change still uses the Thanksgiving bar (−11.16% shown, −15.84% actual)
- kind: bug · severity: medium
- reported by: trader r027
- evidence: after B-204 the VIX gauge's `last` is right (23.81, dated 11-27) but `change` −2.99 is against the 11-26 holiday bar (26.80) instead of the 11-25 session close (28.29); the sparkline still plots the 11-26 bar (rounds/027/trader.md #1)
- acceptance: market context computes every stock/ETF/index gauge's prior close, 1D change and sparkline from NYSE-session bars only (the same filter B-204 applies to `last`); on 11-27 night the VIX gauge reads 23.81 with change ≈ −4.48 (−15.8%) vs the 11-25 close 28.29, and its sparkline has no 11-26 point; fear & greed's VIX parts agree; futures/FX/crypto unchanged; test: a series with a holiday bar between two sessions → change is against the earlier session
- note: the bar filter was fine; Yahoo's Black Friday ^VIX quote carried Cboe's Thanksgiving close as `regularMarketPreviousClose` and `with_quote` overwrote the 11-25 session close with it; now ignored when a non-session bar lies between the quote's session and the prior session. Live: VIX change −2.99 (−11.16%) → −4.48 (−15.84%), sparkline 26.80 → 28.29
- status: done (r027, b6710dd)

### B-211 Stock page mixes SEC and Finnhub profit figures with opposite signs (BYND operating margin +125%, ROE +28.9% next to net margin −120%)
- kind: bug · severity: medium
- reported by: trader r027
- evidence: `/api/fundamentals/BYND` operating margin +125.37% (Finnhub), ROE +28.9%, ROA +57.9% while every SEC quarter has an operating loss and SEC net margin is −120%; LYV ROE +200% next to net margin −0.19% (rounds/027/trader.md #2)
- acceptance: on the stock page/fundamentals, operating margin, ROE and ROA come from SEC statements (TTM) when SEC data exists, consistent with the SEC net margin; when only a third-party figure exists and its sign contradicts SEC net income/operating income it is dropped (null) rather than shown; BYND's operating margin, ROE and ROA are negative or null, LYV's ROE is not positive while its net margin is negative; companies like MSFT and AAPL change little; each figure's source is still labelled; regression test with a BYND-like fixture
- note: B-178's year guard dropped a full year smaller than its 9 months, which is normal for a loss-maker, so BYND's Q4 operating income was withheld and Finnhub's +125% filled the gap; the guard now applies only when the 9 months were profitable. ROE/ROA now SEC TTM net income ÷ newest equity/total assets (null when equity ≤ 0); provider figures contradicting SEC signs are nulled. Live: BYND op margin +125.4% → −117.9%, ROE +28.9% → n/m, ROA +57.9% → −69.5%; LYV ROE +200% → −11.8%; MSFT ROE 33.2 → 30.3; AAPL 127.6 → 117.9. LYV op margin still Finnhub 3.23% (Q4 withheld by the guard; sign consistent)
- status: done (r027, 8981a25)

### B-212 Screener and breadth unavailable ~12 minutes after a restart; the banner says to press Build while a build runs
- kind: perf · severity: medium
- reported by: trader r027, trader r028, trader r030, trader r031, trader r032, trader r035, trader r036, trader r037, trader r038, trader r039, trader r041, trader r045
- evidence: `/api/screener` polled every minute 02:13–02:24 UTC; market-context breadth error says "Screener page → Build" while the startup build is already running; the trader's SPY decision flipped once breadth loaded (rounds/027/trader.md #4)
- r028: `built: false, building: true, progress: "share bases"` 02:14–02:24, `built: true` at 02:26; the Markets banner said "needs the screener's universe (Screener page → Build)" the whole time; fear & greed read 16 "Partial" (rounds/028/trader.md #2)
- acceptance: while the screener universe is building, `/api/market-context`'s breadth error (and the Markets/Screener banners) say it is building, with the current stage and minutes elapsed, and do not tell the user to press Build; "press Build" appears only when no build is running and no universe exists; tests: building state → building message with stage; idle unbuilt → Build hint. Where feasible, shorten the startup build (e.g. reuse cached share bases) without changing results
- note: the 10–15 min in cloud rounds is a cold SEC cache (data/ is fresh each session); keeping data/cache between sessions would need a loop-script change (for a human)
- r029: the fix works (amber notice with stage and accurate age); the build still took 12.2 minutes on a cold cache (trader r029 #4)
- r030: screener and breadth unavailable 11.4 minutes after the restart (02:13–02:24 UTC); banner accurate (trader r030 #6)
- r031: screener and breadth unavailable 13.0 minutes after the restart; fear & greed 31.5 → 41.4 when breadth arrived (rounds/031/trader.md #7)
- r032: 11.0-minute build (02:12–02:23 UTC); fear & greed 26.5 (5 of 7) → 38.9 (7 of 7) when breadth arrived (rounds/032/trader.md #6)
- r034: 13.2-minute build (02:12–02:25 UTC); fear & greed 19.8 → 30.8 when breadth arrived; the banner was accurate; persisting `data/cache` needs a `scripts/cloud-session.sh` change (for a human) (rounds/034/trader.md #6)
- r035: 11.4-minute cold build (02:12:14–02:23:40 UTC); fear & greed 18.7 (5 of 7) → 29.9 (7 of 7) once breadth loaded; banner wording now clear (rounds/035/trader.md #5)
- r036: breadth said "started under a minute ago" at the trader's first market-context call, well after the restart; the build may start on first request rather than at server start (rounds/036/trader.md #5)
- r037: breadth said "started 1 min ago" at 02:13 UTC; breadth and two fear & greed price components missing for the whole review (rounds/037/trader.md #8)
- r038: `progress: "share bases"` unchanged 02:12–02:19+ UTC with no count or ETA; fear & greed 5 of 7 for the whole review; suggests n-of-N progress (rounds/038/trader.md #3)
- r039: 11.5-minute cold build (02:11:50–02:23:39 UTC); fear & greed 6.0 (5 of 7) → 13 (7 of 7) once breadth loaded (rounds/039/trader.md #6)
- r040: cold build ~10.7 min (02:12:30 → 02:23:14) (rounds/040/trader.md #5)
- r041: cold build 02:12 → 02:23 (~11 min); fear & greed 25.5 on 5 of 7 parts until it finished, 30.7 on 7 of 7 after; the banner's wording was clear (rounds/041/trader.md #6)
- r045: 13.6-minute cold build (02:12:09 to 02:25:49 UTC); see B-272 for the screen that answered 0 matches at its end (rounds/045/trader.md #7)
- status: done (r028, 35b4572)

### B-213 A half-day sim trade is stamped 21:00 UTC (4 pm ET), after the 1 pm early close
- kind: bug · severity: low
- reported by: trader r027
- evidence: `trades_this_session[0].ts` 2026-11-27T21:00Z vs `market-status` `last_close` 18:00Z (rounds/027/trader.md #7); the fix is in `scripts/sim.py`, which the loop may not edit: for a human
- status: open

### B-214 Fear & greed "Price strength" saturates at 100 whenever new lows are zero (12 highs / 0 lows of 500)
- kind: bug · severity: medium
- reported by: trader r028 (same pattern noted by macro r003, r013 under B-036)
- evidence: 11-30: new highs 12, new lows 0 (2.4% of the top 500), advancers 224/decliners 276; Price strength 100.0 while the other parts are 7.7–60; headline 16 (partial) → 34.3 with ~+12 points from this part alone; formula `h / (h + lo) * 100` (rounds/028/trader.md #1)
- acceptance: the price-strength component scales with net new highs relative to the universe size (or shrinks toward 50 when h + lo is small), clipped 0–100; 12 highs / 0 lows of 500 scores well below 100 (≤ ~65); 1 high / 0 lows scores near 50; 0 highs / 50 lows scores near 0; balanced counts ≈ 50; the component's description on the Markets page states the rule; tests for those cases
- status: done (r028, 843a221)

### B-215 LYV has no SEC operating income in any year, so its operating margin falls back to Finnhub beside SEC figures
- kind: bug · severity: low
- reported by: trader r028
- evidence: `/api/financials/LYV?period=annual` `operating_income` null for 2025 and 2024; quarterly Q1–Q3 2026 present, Q4 2025 null; `/api/fundamentals/LYV` `operating_margin_pct` 3.23 source finnhub next to SEC net margin, ROE, ROA (rounds/028/trader.md #6)
- acceptance: find the operating-income concept LYV reports in its 10-K company facts (or the context it's filed in) and read it, so LYV's annual operating income is non-null for FY2024/FY2025 and the stock page's operating margin is an SEC TTM figure labelled SEC; if a company truly has no SEC operating income, the fallback figure stays labelled with its provider; existing companies (MSFT, AAPL, BYND) unchanged; regression test with a fixture using the added tag
- status: done (r028, d5b9508)

### B-216 Research news repeats the same press release (LNG ×3, CoreWeave ×2)
- kind: ux · severity: low
- reported by: trader r028
- evidence: `/api/research/LNG` lists Cheniere's SPL expansion FID three times (13:30, 14:18, 01:28 UTC); `/api/research/NVDA` two CoreWeave headlines at the same second; duplicates push real news past the 25-item cap (rounds/028/trader.md #3)
- status: open

### B-217 Calendar's "days missing" note looks like a source failure; the last session's releases drop out of the key view
- kind: ux · severity: low
- reported by: trader r028, trader r030, trader r036, trader r038, trader r044
- evidence: "Nasdaq calendar: no rows for Fri 12-11, Mon 12-14" shown in the red error box; Monday 11-30's Chicago PMI (57.4 vs 54.2) only under "all releases" while the key view jumps 11-27 → 12-01 (rounds/028/trader.md #5)
- r030: the key view has no rows for 12-02, the session that just closed; ADP (76K vs 80K) only under all releases (rounds/030/trader.md #3)
- r036: "Nasdaq calendar: no rows for Thu 12-31" still in the red error box; key view ends 12-23, nothing listed 12-24 → 12-31 (rounds/036/trader.md #4)
- r038: "no rows for Thu 12-31" again (17 days ahead); near-term calendar complete; the trader judges it the source's publishing horizon and asks to warn only within the next week (rounds/038/trader.md #8)
- r044: "no rows for Tue 12-22, Wed 12-23, Thu 12-24, Thu 12-31" at 02:12 UTC was a real, short gap in the feed (recovered by 02:25); see B-266 for what the brief made of it
- status: open

### B-218 Big watchlist moves come with no reason (analyst actions, 8-Ks, sector move)
- kind: feature · severity: low
- reported by: trader r028, trader r031, trader r037, trader r042
- evidence: brief `watchlist_movers` UTHR −7.26%, ADBE −3.56% on an up day, with no analyst action, filing or sector comparison in Argus (rounds/028/trader.md #7)
- r031: TMUS's monthly analyst trend still shows 0 sells after Wells Fargo's downgrade to Sell moved the stock; no analyst-action feed (rounds/031/trader.md #5)
- r037: LNG −3.6% with no explanation while XLE fell 4.8%; a "moved with its sector" hint would explain it; META +5.9% cause (JPMorgan top pick) only in Research news (rounds/037/trader.md #4)
- r042: TMUS +5.4% (top gainer) with no explanation: no rating change, filing, sector or peer move in its news (rounds/042/trader.md #7)
- status: open

### B-219 Yield curve missing from Markets: Treasury's CSV export returns 404, and one failed year drops the whole curve
- kind: bug · severity: medium
- reported by: trader r029
- evidence: `/api/market-context` `curve` error "treasury: Client error '404 Not Found' for url https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/2025/all?type=daily_treasury_yield_curve...". The trader fetched the 2026 URL by hand and it 404s too, so Treasury moved or retired that export. The code tries last year first and stops at the first error, so a single failing year drops the curve; the card disappears with only raw text in the banner (rounds/029/trader.md #1)
- acceptance: the yield curve loads again from a free, keyless Treasury source that works today (e.g. Treasury's XML feed `.../pages/xml?data=daily_treasury_yield_curve&field_tdr_date_value=YYYY` or the current CSV path, whichever answers); a failure for one year doesn't discard years that did load (the current year alone is enough for today's curve); when no source answers, the Markets curve card says the curve is unavailable and why instead of vanishing; tests cover parsing the new format and the partial-failure case; the curve is checked on Markets with live data
- status: done (r029, 348ca25)

### B-220 Dividends page misses NVDA's 12-02 ex-date in last/next ex-date and trailing 12 months
- kind: bug · severity: medium
- reported by: trader r030
- evidence: Dividends lists NVDA last ex-date 2026-09-10 and next 2027-03-10, yet counts a 12-02 ex-date as received; the trailing-12-month figure leaves it out (rounds/030/trader.md #2)
- acceptance: for a holding with a recorded/announced ex-date on or before the last session, Dividends shows it as the last ex-date, the next ex-date is the following one (or the projected one after it), and the trailing-12-month amount includes it, consistent with what's counted as received; a test with an ex-date equal to the last session date
- status: done (r030, 046b585)

### B-221 Day P&L header includes a fully sold position's move that no Holdings row shows
- kind: ux · severity: medium
- reported by: trader r031, trader r033
- evidence: after selling all NVDA, header Day P&L −$112.07 while the Holdings rows sum to −$101.38; the $10.69 from the sold position has no row or footnote (rounds/031/trader.md #3)
- r033: after selling all ADBE, `totals.day_pnl` −4.43 vs rows summing to −15.85; the +11.41 gap is ADBE's 4.9821 × (fill 220.89 − prev close 218.60); same in the brief (rounds/033/trader.md #1). Severity raised to medium (second report, a header that doesn't reconcile)
- acceptance: the portfolio API (`/api/portfolios/{name}`) and the brief expose the session P&L of positions fully closed in the last session (e.g. `closed_today: [{symbol, qty, price, prev_close, day_pnl}]`), so held rows + closed rows add up to `totals.day_pnl`; the Dashboard Holdings card shows a "Closed this session" line/row (symbol and $ day P&L) under the holdings when there is one; nothing changes when no position was closed; tests: a position fully sold in the session → closed row equals qty × (fill − prev close) and rows reconcile with the total; visual check of the Dashboard
- status: done (r033, 8fe5617)

### B-222 Declared dividends keep estimated dates when the declaration is in Argus's own news (META, TMUS)
- kind: bug · severity: low
- reported by: trader r031
- evidence: META's and TMUS's declared dividends show "est." dates and META has no pay date (rounds/031/trader.md #6)
- r032: trader reports both now marked announced with the right dates (META ex 12-14, TMUS 02-25); the data caught up, no code change (rounds/032/trader.md)
- status: done (r032, confirmed by trader; no change needed)

### B-223 `sim.py --dry-run` can't preview a sell-then-buy with the proceeds
- kind: feature · severity: low
- reported by: trader r031
- evidence: a switch from one position to another can't be previewed in one dry run (rounds/031/trader.md #8)
- note: needs a `scripts/sim.py` change, which the loop may not make; for a human
- status: open

### B-224 Headlines that say "T-Mobile" are tagged "other" because the short name is "T-Mobile US"
- kind: bug · severity: medium
- reported by: trader r032
- evidence: `/api/research/TMUS` news_tone considered 6 of 25; "Wells Fargo Cuts T-Mobile Stock to Underweight…", "Sell T-Mobile Stock, Says Wells Fargo" marked `about: false`; `short_names("T-Mobile US, Inc.")` → `['T-Mobile US']` only; the brief has no TMUS headlines on the day of the downgrade (rounds/032/trader.md #1)
- acceptance: `short_names` also yields the name without a trailing country/structure word ("US", "USA", "Group", "Holdings", "Holding", "Co"), so "T-Mobile US, Inc." → includes "T-Mobile"; the stripped form is only used when it stays distinctive (at least 3 letters, not a generic word); headlines naming "T-Mobile" count for TMUS in tone and the brief; existing matches (NVDA, LNG/Cheniere, ADBE, short tickers) unchanged; tests for TMUS and for a name where stripping must not happen; live check: TMUS considered count rises well above 6 of 25
- status: done (r032, 48e52a5)

### B-225 The brief's headlines skip middle holdings and, on a weekend, the last session's news
- kind: bug · severity: medium
- reported by: trader r032 (related to B-110)
- evidence: brief run Sunday 21:13 ET has headlines for SPY, META, ADBE only: `movers = by_pct[:3] + by_pct[-3:]` drops the 4th of 7 holdings (LNG, whose S&P 500 inclusion was the weekend's news), and `events.news(days=2)` counts back from now, so Friday's INTU items were already gone; SPY's slot filled with weekend roundups (rounds/032/trader.md #2)
- acceptance: every holding (up to a cap of ~12, biggest movers first) gets up to 2 headlines that are about it; the news window starts at the last completed session's open (or earlier), not "now − 2 days", so on a weekend or holiday the last session's and since-close news are included; a Sunday-evening brief with a Friday-session item for a non-mover holding includes it; tests: 7 holdings → all 7 get headlines when news exists; weekend timing keeps Friday items; live check on bot0-sim includes LNG and INTU
- r037 (note): brief META headlines were weekend opinion pieces; the 12-11 cause (JPMorgan top pick) was only in Research news; tracked under B-218 (rounds/037/trader.md #4)
- status: done (r032, f9024d1)

### B-226 A broker downgrade to Underweight scores as positive news
- kind: bug · severity: low
- reported by: trader r032 (same family as B-059's r006 "…as Shares Slip scored positive")
- evidence: "Wells Fargo Cuts T-Mobile Stock to Underweight, Calling Starlink a 'Negative Catalyst'" → tone score 0.33, positive; "underweight", "negative", "threat" aren't in the negative list (rounds/032/trader.md #4)
- acceptance: rating and risk words are in the tone lists: negative "underweight", "sell rating"/"to sell", "negative", "threat", "lowers", "cuts … to"; positive "overweight", "buy rating", "raises … to"; an analyst action headline (upgrade/downgrade, raised/cut to a rating) is scored from the action's direction; tests: the Wells Fargo headline scores negative, "Upgrades … to Overweight" positive, existing tone tests still pass
- status: done (r032, 0a3a970)

### B-227 A fired alert on a watchlist symbol shows on the Dashboard but not in the brief
- kind: bug · severity: low
- reported by: trader r032
- evidence: alert 8 (NVDA ≤ 145) fired 12-04 and shows under Dashboard "Alerts this session"; the brief's `alerts_fired` is `[]` because it keeps only held symbols, though NVDA is on the `candidates` watchlist (rounds/032/trader.md #3)
- r033: NVDA's alert 8 missing again; also ADBE's alert 1 drops out of `alerts_fired` once ADBE is sold in the same session, though it caused the sale and the Dashboard still shows it (rounds/033/trader.md #5)
- acceptance: the brief's `alerts_fired` lists every alert of the signed-in account that fired in the last session (same set as the Dashboard's "Alerts this session"), each with `held: true|false` (and the watchlist name when it's a watchlist symbol); a position sold in the session keeps its fired alert in the list; other accounts' alerts never appear; tests: watchlist-only alert, alert on a position sold the same session, held alert unchanged
- status: done (r033, 51ea3fc)

### B-228 Stock page alert rows cut off the "last fired" text at the card edge
- kind: ux · severity: low
- reported by: trader r032, trader r039
- evidence: /t/NVDA at 1400 px, Alerts card: rows with a long note end in "last fire", the rest clipped (rounds/032/trader.md #5)
- r039: same on the Alerts page: alert 19's note is cut at the card edge (rounds/039/trader.md #4); tracked with B-252
- status: open

### B-229 Brief "theses due" lists superseded notes, notes written minutes ago and next week's reviews
- kind: ux · severity: medium
- reported by: trader r033 (earlier: macro r010, r013, trader r029 under B-127)
- evidence: `argus brief bot0-sim --json` `theses_due` returned 12 rows, 8 of them SPY: notes 12 and 19 (due 12-04) superseded by later SPY notes, notes 30 and 32 written in the same round, notes 1/18/22/25 all SPY due 12-11..12-14; INTU's due note 14 (12-08) buried (rounds/033/trader.md #2)
- acceptance: the brief's `theses_due` (and the Dashboard/Notes "due" list that uses the same logic) keeps only the newest non-archived note per symbol, with a count of older open notes on that symbol (e.g. `older: 3`); a note whose symbol has a newer note is not listed on its own; notes are split into `overdue` (review date before today, or today) and `due_soon` (within the next 7 days), or each row carries a `when: overdue|today|this_week` field the UI groups by; notes created today aren't listed as due unless their review date is today or earlier; tests: two notes on one symbol → only the newer, with older=1; a note created today due next week → in due_soon, not overdue; archived notes excluded
- note: rows show the newest note per symbol; a symbol whose newest review is beyond 7 days drops off even if an older note is overdue (programmer r033)
- status: done (r033, 313e3f2)

### B-230 A multi-company headline scores positive for the company it calls out as the loser
- kind: bug · severity: low
- reported by: trader r033, trader r036 (B-059/B-226 family)
- evidence: "…See Bargains In MU And META Stocks While TMUS Faces A Starlink Reckoning" scores +1.0 for TMUS (rounds/033/trader.md #3)
- r034: "Goldman Downgrades Deutsche Telekom Over Starlink's Threat to T-Mobile…" is tagged `analyst_action: "down"` on TMUS though the downgrade is of Deutsche Telekom (programmer r034, while shipping B-235)
- r036: "NXP Semiconductors (NXPI) Stock Dips While Market Gains" scores positive (+1) for NXPI (rounds/036/trader.md #8)
- status: open

### B-231 Sector SPDR (XLV) relevance tags are inconsistent, so the brief gives the fund no headlines
- kind: bug · severity: low
- reported by: trader r033 (related to B-225)
- evidence: "Sector Update: Healthcare Stocks Decline…" tagged about XLV on 12-01, two identical-style 12-07 items not; XLV news tone considers 3 of 21 (rounds/033/trader.md #4)
- status: open

### B-232 `sim.py` cash differs by a cent between consecutive orders
- kind: bug · severity: low
- reported by: trader r033
- evidence: `cash_after` 1159.43 on one order, `cash_before` 1159.42 on the next (rounds/033/trader.md #6)
- note: needs a `scripts/sim.py` change, which the loop may not make; for a human
- status: open

### B-233 Dividends card drops a dividend earned on a position sold later ($6.15 vs $7.22 accrued)
- kind: bug · severity: medium
- reported by: trader r034
- evidence: `/api/portfolios/bot0-sim/dividends` `totals.received` 6.15 ("2026 so far … from ex-dates you held through"), December 0; NVDA (4.2627 sh held 11-23 → 12-03) went ex on 12-02 at $0.25 (`/api/events` recent: `held: true`, 1.0657). `/performance` `dividends_accrued` and `sim.py` both say 7.22 = 6.15 + 1.07. The card iterates current holdings only (rounds/034/trader.md #1)
- acceptance: "received" and `by_month` count every ex-date held through across all recorded lots, including fully closed positions (marked as sold, e.g. a row or a `closed: true` flag); for bot0-sim the received total equals `dividends_accrued` (7.22) and December shows NVDA's 1.07; projected/forward income still covers current holdings only; a unit test covers a position sold after its ex-date
- status: done (r034, fcfc02a)

### B-234 A sell note's review date (the re-entry plan) silently drops out of Notes due
- kind: ux · severity: low
- reported by: trader r034
- evidence: ADBE note 31 (the 12-07 sell note, re-buy criteria, `review_on` 12-10) and NVDA note 24 (sell, `review_on` 12-08) are missing from `/api/portfolios/bot0-sim/notes-due` and the brief though both symbols are on `candidates`; notes written before the last sell are treated as being about the closed position, and the sell is stamped 21:00 of the session while the note was written at 02:16 the next day (rounds/034/trader.md #2)
- acceptance: a note on a symbol with no open position still shows in Notes due (API, brief and Dashboard card) when its `review_on` is after the date of the closing sell, or it was written on/after the closing sell's session date; such rows carry `closed_position: true` and the UI marks them (e.g. "sold"); notes whose review date falls on or before the sell stay hidden; the newest-note-per-symbol rule (B-229) still applies; tests cover the ADBE case (sell session 12-07, note created 12-08 02:16 UTC, review 12-10) and a stale pre-sale note staying hidden
- status: done (r034, 231f0ad)

### B-235 A commentary headline about an old downgrade is tagged as a new analyst downgrade
- kind: bug · severity: low
- reported by: trader r034
- evidence: `/api/research/TMUS` scores "Musk: Second SpaceX Launchpad Operational 'Next Month.' That T-Mobile Downgrade Looks Downright Prescient" (12-08) as `analyst_action: "down"`; no broker acted on 12-08 (it refers to the 12-04 Wells Fargo cut); it is one of TMUS's two brief headlines (rounds/034/trader.md #3); B-226/B-230 family
- acceptance: `analyst_action` is set only when the headline describes an action being taken (a broker/analyst subject or an action verb form such as "downgrades", "cuts … to", "upgraded to", "initiates", "Downgrade:" prefix), not a retrospective noun use ("that downgrade", "the downgrade", "downgrade looks …"); the TMUS headline gets no analyst action (its tone may still be scored from other words); existing B-226 tests ("Wells Fargo Cuts T-Mobile Stock to Underweight", "Upgrades … to Overweight") still pass; a test covers the retrospective headline
- status: done (r034, 6a35af5)

### B-236 The brief quotes a headline's percentage move from the previous session (META "Climb 3.98%")
- kind: ux · severity: low
- reported by: trader r034
- evidence: the 12-08 brief lists "Meta Stocks Climb 3.98% as Muse AI Agent Launches Across the European Union" (published 12-08 18:37 UTC); META rose 3.98% on 12-07 and 1.54% on 12-08 (rounds/034/trader.md #4)
- status: open

### B-237 Yield curve end labels collide at 30Y when two curves are close
- kind: ux · severity: low
- reported by: trader r034 (earlier: macro r001 under B-002)
- evidence: Markets at 1400 px, the "today 5.38%" and "1 month ago 5.26%" end labels overlap at 30Y (rounds/034/trader.md #7)
- status: open

### B-238 10-year yield card shows "+0 bp" from a ^TNX bar whose open, close and previous close are identical (unconfirmed)
- kind: bug · severity: low
- reported by: trader r034, trader r035
- evidence: `argus quotes ^TNX` price 5.004, prev_close 5.004, open 5.004, high 5.012, low 4.967; the 12-07 and 12-08 history bars are both o/c 5.004 — looks carried forward (rounds/034/trader.md #8)
- r035: still prev_close 5.004 (carried forward) for ^TNX, so the card shows −6.7 bp while the Treasury curve says 10Y 4.92% for 12-09 (rounds/035/trader.md #7)
- status: open

### B-239 ETF look-through is empty for SPY and XLV: Analysis shows 51.8% "Unclassified" and $0 exposure via ETFs
- kind: bug · severity: high
- reported by: trader r035
- evidence: `/exposure` `funds_without_profile: ["SPY","XLV"]`, `by_sector_lookthrough` Unclassified 51.8%, `top_stock_exposure` META `via_etfs: 0`; `/api/holdings/SPY` and `/XLV` return `source: null, count: 0` with note "SEC filing unavailable: sec https://www.sec.gov/cgi-bin/browse-edgar: HTTP 400"; XLK and SCHD also get 400, VOO 504, though those fall back to Yahoo's top 10; SPY and XLV get no fallback. Worked in r026 (rounds/035/trader.md #1)
- acceptance: find and fix why the SEC fund-holdings lookup (`browse-edgar`) answers 400 (or replace it with a working SEC endpoint within the allowed hosts), so SPY and XLV get holdings from SEC N-PORT again; when both SEC and Yahoo give nothing, the empty answer is not cached for long (retried on a later call), and the Analysis Sectors card names the funds without holdings instead of a silent "Unclassified"; tests cover the request built for the lookup and the no-holdings path; live on bot0-sim: `/api/holdings/SPY` and `/XLV` non-empty, Unclassified well under 51.8%, META `via_etfs` > 0
- status: done (r035, b3ef6e4)

### B-240 Filing status forgets an NT 10-Q once the late 10-Q is filed
- kind: feature · severity: low
- reported by: trader r035
- evidence: `argus financials NVDA --json` `filing_status` has `nt_filed: null`, `overdue: false` after the 12-09 10-Q, though `recent_filings` lists an NT 10-Q on 12-04 (rounds/035/trader.md #4)
- status: open

### B-241 SEC N-PORT fund holdings map tickers only for the first 100 rows (SPY/VOO: 400 of 500 rows `symbol: null`)
- kind: bug · severity: medium
- reported by: trader r036 (follow-up to B-239; related B-041)
- evidence: `/api/holdings/SPY` (source `sec`, 504 holdings) returns 500 rows; only rows 0–99 have a `symbol`, the rest `symbol: null, us_listed: false` (T-Mobile 0.119%, Intuit 0.114%, Medtronic, Fortinet …). VOO the same; XLV 6 of 65 and XLK 4 of 78 unmapped. `/exposure` gives INTU and TMUS `via_etfs: 0` though SPY ($2,780) holds them (expected ≈ $3.2 / $3.3). The Analysis footnote still says amounts count only "published top holdings" (rounds/036/trader.md #1)
- acceptance: every N-PORT row with a CUSIP or an issuer name that matches SEC's company-tickers map (or the existing CUSIP/name lookups) gets its ticker, not just the first 100; a row whose match was never attempted isn't marked `us_listed: false`; live on bot0-sim: `/api/holdings/SPY` has ≥ 480 of 500 rows with a symbol, INTU and TMUS `via_etfs` > 0 in `/exposure`; the Analysis footnote describes the actual limit (holdings without a matched ticker / funds without data); no extra network calls per row beyond provider limits (SEC < 10 req/s); tests cover mapping beyond row 100 and the unattempted vs unmatched case
- status: done (r036, d927d0c)

### B-242 The brief's macro section drops the session's releases once they print (CPI day shows only the Fed line)
- kind: bug · severity: medium
- reported by: trader r036 (follow-up to B-038)
- evidence: `/api/brief/bot0-sim` `macro` on 12-10 evening: `upcoming: []`, `lines: ["Fed +25 bp to 4.25% (12-09)"]`, though `/api/market-context`'s calendar has Core CPI 0.2% (cons 0.2%), 2.9% (2.9%), CPI −0.1% (−0.1%), 3.7% (3.7%), claims 193K (192K). Dashboard Coming up and `/api/events` `macro` the same (rounds/036/trader.md #2)
- acceptance: the brief's macro section (JSON, text, `/api/events` macro and the Dashboard's Coming up) also lists major releases from the last completed session (and those within the brief's lookback, at most the last 2 sessions) with actual against consensus and an "in line / above / below" word, e.g. "CPI 12-10: core 0.2% m/m (cons 0.2%) · 2.9% y/y (2.9%): in line"; when the next two trading days have no major releases it says "No major releases through <date>"; releases without an actual yet stay in "Next"; tests: a released row → result line; unreleased → next; none upcoming → "no major releases" line; live on bot0-sim shows the 12-10 CPI result
- status: done (r036, b238b45)

### B-243 Announced stock splits aren't shown before they happen (META 2-for-1 in January)
- kind: feature · severity: medium
- reported by: trader r036, trader r047, trader r050
- evidence: META Research news 12-10: "Meta's 2-for-1 Stock Split Arrives in January"; `/api/events` has no split kind, `split_warnings: []`, nothing on the stock page. B-140 handles a split only after it shows in history. `scripts/sim.py` has no split handling, so on the ex-date META (10.9% of the account) would read ≈ −50% unless sim.py adjusts qty (sim.py is off-limits to the loop: for a human) (rounds/036/trader.md #3)
- acceptance: (to be written when picked) announced splits for held and watchlist symbols, from a free source within the allowed hosts, appear in `/api/events`, the brief and the stock page with ex-date and ratio
- r047: now time-sensitive. META is 11.9% of the account and still has no split date in Argus; after a 2-for-1 the 560 exit alert would probably fire falsely (untested) (rounds/047/trader.md #4)
- r050: still nothing in Argus, and the 12-10 headline has left the feed. The 560 exit alert is confirmed to fire falsely after a 2-for-1 (B-311). One recorded SPLIT transaction gives the right position value in an in-memory check, so `sim.py` may need no change; recording it needs a human to allow it. Possible sources: an 8-K item 8.01 filed 11-23 and a DEF 14C filed 11-02 (contents not read, HTTP 403). Nasdaq's splits calendar timed out from the loop's environment in three tries (round lead)
- status: open

### B-244 Research bundle with every Yahoo section empty is reported as success and cached (NXPI)
- kind: bug · severity: medium
- reported by: trader r037
- evidence: `GET /api/research/NXPI` returned analysts all null, `estimates` trend/revisions null, short interest null, with `errors: {}` and `partial: false`; repeats served the same cached bundle; `?refresh=true` returned 28 analysts, target mean 300.89. `_build_research` treats `{}` from `yahoo.get_info` / `get_analyst` as success (rounds/037/trader.md #1)
- acceptance: for a non-fund symbol, an empty Yahoo `info` or `analyst` result is recorded in `errors` (naming the section), sets `partial: true`, and the bundle gets the short (transient-error) cache lifetime so a later call refetches; a normal non-empty result is cached as before; funds/ETFs, which legitimately lack analyst data, are not flagged; tests cover the empty-info and normal paths
- status: done (r037, 3f05dcd)

### B-245 No market-wide news: a political or macro event that isn't about one company is invisible
- kind: feature · severity: medium
- reported by: trader r037, trader r038
- evidence: the 12-11 government shutdown deadline drove the trader's cash plan, but ~140 holding headlines across SPY, META, LNG, TMUS, NXPI had no mention of shutdown/government/funding; Argus has no general news feed (rounds/037/trader.md #2)
- suggestion: a short "Market news" list from Finnhub `/news?category=general` (already-configured key) on Markets and in the brief
- r038: the 12-14 sell-off's reason ("US Equity Indexes Drop as Hacking, Outages Hit Big Tech") appeared only as item 6 of META's research news, tagged `about: false`; nothing on Markets or in the brief (rounds/038/trader.md #5)
- acceptance: `GET /api/market-news` returns recent Finnhub general-news items (headline, source, time, url, summary), deduplicated by headline, newest first, cached briefly, with an `errors` entry (not a 500) when Finnhub is off or fails; Markets shows a "Market news" card with the latest ~10; the brief includes the top few as `market_news`; tests cover dedup, ordering, and the provider-off path
- status: done (r038, 70dfcc0)

### B-246 Dashboard "Coming up" clips the amount column at phone width
- kind: ux · severity: low
- reported by: programmer r036, trader r037
- evidence: at 390 px rows read "Mon, Dec 14 META Ex-dividend ≈ $0.8|" and "Fri, Dec 18 SPY Ex-dividend · est. ≈ $7.4|", cut at the card edge; no page-level horizontal overflow (rounds/037/trader.md #3)
- acceptance: at 390 px every Coming up row shows its full amount (e.g. "≈ $0.88", "≈ $7.40") inside the card, with the event label wrapping or truncating instead; no horizontal overflow; desktop layout unchanged; checked with a 390 px and a 1280 px screenshot
- status: done (r037, ceb8a81)

### B-247 Portfolio-scoped events drop a dividend still owed on a sold position (NVDA 12-23, $1.07)
- kind: bug · severity: low
- reported by: trader r037 (follows B-181)
- evidence: `/api/events` has `NVDA dividend_pay 2026-12-23 held: false, entitled: true, 1.07`, but `/api/events?portfolio=bot0-sim` drops it, and so do the brief's `dividends_upcoming` and Dashboard Coming up; the same filter drops `LNG dividend_pay 11-17` while keeping LNG's 11-09 ex-date (rounds/037/trader.md #5)
- acceptance: with a portfolio filter, events (and the brief and Coming up, which use them) keep dividend rows of that portfolio's transactions where `entitled` is true even when the symbol is no longer held, and keep pay rows paired with a kept ex-date row of a held symbol; rows for symbols the portfolio never held stay out; a test with a sold-after-ex-date position covers it
- status: done (r037, 9eaf875)

### B-248 On an ex-dividend day "Day %" is the dividend-adjusted move, not the price move (META −4.03% vs −4.10%)
- kind: bug · severity: low
- reported by: trader r038
- evidence: META 12-14 header, brief and watchlist show −27.68 (−4.03%); Argus's own bars 687.34 → 659.14 = −28.20 (−4.10%); the gap is the 0.525 ex-dividend (Yahoo's previous close is dividend-adjusted); the Holdings footnote says Day % is always the stock's own move (rounds/038/trader.md #4)
- acceptance: on a symbol's ex-dividend session, quotes report change/change_pct against the unadjusted previous close (the price move the bars show) and carry the dividend amount (e.g. `ex_dividend`), and the stock page header shows "ex-div $X" next to Day %; on other days nothing changes; Day P&L keeps reconciling with the dividend accrued separately; tests cover an ex-date quote and a normal day
- status: done (r038, 660a37e)

### B-250 Alerts don't show where the price stands now (distance to each exit)
- kind: feature · severity: medium
- reported by: trader r039
- evidence: the SMA alert create reply has a `now` block, but `GET /api/alerts` and the Alerts page show only the rule; the trader computed TMUS 3.9%, NXPI 4.2%, INTU 4.2%, LNG 16.5% above their exits by hand (rounds/039/trader.md #2)
- acceptance: `GET /api/alerts` (and the CLI/MCP list) returns a `now` block for each active price/SMA alert: last completed session's close, the level (threshold or SMA), signed distance in %, and which side; percent/other kinds that have no level return `now: null` with no error; the Alerts page shows e.g. "155.86 · 3.9% above" on each active rule, and active rules can be sorted by proximity; uses cached history (no per-alert network storm); tests cover a price alert, an SMA alert and a symbol with no history
- status: done (r039, 79b88fe)

### B-251 A turned-off alert stays in "Alerts this session" and the brief with its stale instruction
- kind: ux · severity: low
- reported by: trader r039
- evidence: after `argus alert off 13`, the Dashboard's "Alerts this session", the Alerts page's "Fired since the last session" and the brief's `alerts_fired` still show "SPY: price 688.57 ≤ 700.00 … → trim back to ~24%" with no "off" marker (rounds/039/trader.md #3)
- suggestion: add `active` to fired events; label or grey out events of alerts since turned off; optionally drop them from the brief
- status: open

### B-252 Alerts page: inactive rules interleaved with active; long notes cut off; header says "once per session" for SMA alerts
- kind: ux · severity: low
- reported by: trader r039, trader r040 (related: B-228, B-002)
- evidence: "Rules · 20" mixes 9 off rules among 11 active; alert 19's note cut at the card edge; header says alerts fire at most once per session while SMA alerts fire once per crossing (rounds/039/trader.md #4)
- r040: at phone width the Alerts page cuts off the rule text, the note and the "last close · distance" line (rounds/040/trader.md #4)
- acceptance: active rules listed first, inactive ones in a separate collapsed/dimmed group after them; rule text, notes and the last-close line wrap instead of being clipped, at 1400 px and 390 px; the header describes SMA alerts as firing once per crossing; screenshots at both widths
- status: done (r040, 493aac5)

### B-253 Markets: the Market news card pushes Fear & greed, Breadth and Sectors below the fold
- kind: ux · severity: low
- reported by: trader r039
- evidence: at 1400 px the 10-row news card sits between the gauges and the regime cards; full page 4,404 px (rounds/039/trader.md #5); phone-width part tracked in B-002
- suggestion: move Market news below Sectors, or collapse it to the top 3
- r040: still pushes Fear & greed, Breadth and Sectors below the fold (trader r040 #6)
- status: open

### B-066 Markets "1D" for indexes, futures, FX and crypto uses the wrong prior close
- kind: bug · severity: high
- reported by: income r004, macro r004, trader r040
- evidence: S&P 500 gauge −0.64% vs real −1.21% (7757.17 → 7663.43 per `/api/history/^GSPC`); Nasdaq 100 −1.80% vs −2.90%; XLU +2.36% vs +2.07% (income r004 #1, suspects `providers/macro.py::closes()` bulk download/`dropna`). After the close WTI +3.72% vs +1.30% quote, gold −3.55% vs −1.27%, USD/JPY −0.78% vs +0.06%, bitcoin −3.18% vs −0.04%: Yahoo's "today" daily bar already holds the overnight price and the settle is gone; bitcoin has no 10-22 bar (macro r004 #1)
- acceptance: every Markets gauge and sector 1D equals (last price − previous session close) ÷ previous session close, matching `/api/history` daily closes for indexes/ETFs and the quote's previous close for futures, FX and crypto, including after the close; no gauge silently skips a session; a unit test with a ragged multi-ticker frame (one ticker missing a day, a 24/7 ticker) covers it
- note: Yahoo daily bars randomly null past closes and hold overnight prices after 6 pm for futures/FX/crypto; 1D now anchors each series on the batch quote's previous close (developer r004)
- r040 (reopened): S&P 500 gauge −0.15% when it rose 1.17%; Russell 2000 −0.53% vs +0.82%; VIX −3.41% vs −6.42%. Yahoo's quote `prev_close` for ^GSPC, ^RUT, ^VIX is the 12-14 close (6984.58, 2620.58, 24.61) while Argus's own 12-15 bars are 6893.46, 2585.55, 25.40; sparklines repeat 12-14 and skip 12-15. NDX, SPY, QQQ, IWM correct (rounds/040/trader.md #1)
- acceptance (r040): for indexes and ETFs, 1D uses the previous close from Argus's own last settled daily bar before the current session, not the quote's `prev_close`, whenever the two disagree on the date; the sparkline includes every settled session (no repeated close, no skipped day); futures/FX/crypto keep the r004 quote anchoring; a unit test reproduces a stale quote prev_close (two sessions back) and asserts the bar-based 1D
- status: done (r040, 42455c3)


### B-254 An earnings date that passed with no result is listed as "recent" (PAYX 12-17)
- kind: bug · severity: medium
- reported by: trader r041
- evidence: `/api/events` and the brief's `watchlist_earnings.recent` list PAYX `earnings 2026-12-17` (finnhub) as reported, but `/api/earnings/PAYX` has no result for it, `next` is still 12-17 with no actual, and Argus's own PAYX news says "Reports Next Week" and "Q2 Earnings Preview" (12-17); last year's Q2 report was 12-19 (rounds/041/trader.md #2)
- acceptance: an earnings event whose date has passed but has no reported actual (no EPS actual in Finnhub/Yahoo earnings history for that period) is not listed under `recent` as reported; it shows as "date passed, result not in yet / date unconfirmed" (a flag on the event, e.g. `unconfirmed: true` or `status: "awaiting"`) in `/api/events`, the brief and the Events UI; `/api/earnings/<sym>` `next` with a date ≤ today and no actual carries the same flag; once an actual arrives it becomes a normal recent report; tests cover passed-without-actual, passed-with-actual and future dates
- status: done (r041, 7831ed4)

### B-255 Fundamentals silently miss forward P/E, forward EPS, 50/200-day and FCF (NVDA) with `errors: {}`
- kind: bug · severity: medium
- reported by: trader r041
- evidence: `/api/fundamentals/NVDA` returns `pe_forward`, `eps_forward`, `sma50`, `sma200`, `fcf_ttm`, `fcf_margin_pct` and `sec.fcf_ttm_quarters` all null with `errors: {}`, while META, INTU, NXPI and MU have them; Argus has the inputs (`/api/research/NVDA` +1y estimate 16.62; `/api/history/NVDA` gives a 50-day of 175.92 and 200-day of 199.14); `market_cap` matches the previous close (rounds/041/trader.md #3)
- acceptance: when the summary source leaves them empty, `sma50`/`sma200` are computed from Argus's own daily history and `eps_forward`/`pe_forward` from the research estimate trend (+1y, price ÷ EPS, n/m when EPS ≤ 0), each with its source noted; any field still null because a source failed or returned nothing gets an entry in `errors` naming the source; tests cover the fallback path and the errors entry
- status: done (r041, f110cb8)

### B-256 A fired alert gives no way to see whether its stated condition holds (NXPI ≥ 270 "if XLK above 50d")
- kind: feature · severity: low
- reported by: trader r041, trader r043, trader r048
- evidence: alert 17 (NXPI ≥ 270, note "add to ~10% if XLK back above 50d") fired; nothing on the brief or Alerts page showed XLK still 3.8% below its 50-day, so the trader computed it from history and created alert 21 (XLK close above SMA 50) as a workaround (rounds/041/trader.md #7)
- suggestion: let an alert reference another alert as a condition, or show a linked alert's `now` line next to the fired event
- r043: alert 17 fired a third session running (NXPI 272.35) while alert 21 says XLK −1.26% below its 50-day; nothing links them (rounds/043/trader.md #5)
- r048: alert 17 fired again (NXPI 271.95) while XLK is 0.8% below its 50-day (rounds/048/trader.md #4)
- status: open

### B-257 A SEC HTTP 429 aborts the whole screener build; the status then says "not built yet" and hides the failure
- kind: bug · severity: high
- reported by: trader r042
- evidence: cold build after restart: 940 `share basis for CIK …: sec … HTTP 429` warnings, then `ERROR background job screener failed` at `screener.py:693 build → revenue → best` with `ProviderError: sec … RevenueFromContractWithCustomerIncludingAssessedTax/USD/CY2025.json: HTTP 429`; `/api/screener` then said `built: false, building: false` "not built yet (open the Screener page to build it)" with no error; a manual rebuild failed the same way; breadth and the screener were unavailable all round, fear & greed 5/7 (rounds/042/trader.md #1)
- acceptance: SEC requests back off and retry on 429 (honouring Retry-After when present) under a shared rate limit below 10 req/s; a 429 or other provider error on one frames concept during the screener build is logged and that concept skipped (like the share-basis step), so the build still completes; when a build does fail, `/api/screener` keeps `last_error` and its time and the Screener/Markets banners and market-context breadth error show it instead of "not built yet"; tests cover a 429 retry, a concept failing without aborting the build, and the failed-build status
- r043: confirmed: cold build 02:12–02:25 UTC, 5,319 companies, `skipped_frames` empty, no 429s; breadth and 7/7 fear & greed back
- status: done (r042, 3bfd678)

### B-258 B-255's fundamentals fallbacks don't reach the portfolio, watchlist or Compare views (silent nulls)
- kind: bug · severity: medium
- reported by: trader r042
- evidence: `/api/fundamentals/META` has `pe_forward` 21.14 (estimates), `eps_forward` 33.71, `sma50` 649.7 (history), but `/api/watchlists/candidates/fundamentals`, `/api/portfolios/bot0-sim/fundamentals` and `/api/compare?symbols=META,INTU,NVDA&fields=pe_forward,sma50,pe_ttm` return null for META, INTU, TMUS, LNG, NXPI with `errors: {}` (rounds/042/trader.md #2)
- acceptance: the batch fundamentals paths (portfolio, watchlist, compare) apply the same fallbacks as the single-symbol path (sma50/sma200 from history, eps_forward/pe_forward from the estimate trend, with sources noted) and name the source in `errors` for any field still null; for a symbol the batch and single views agree on those fields; tests cover the batch path's fallback and errors entry
- r043: confirmed: forward P/E, forward EPS and SMAs identical across single, portfolio, watchlist and Compare; SPY/XLV show the "no next-year EPS estimate" reason
- status: done (r042, 415801c)

### B-259 An "awaiting" earnings date keeps the passed date for days while the company's report moved (PAYX)
- kind: bug · severity: high
- reported by: trader r042, trader r043, trader r044
- evidence: `/api/earnings/PAYX` `next` = 2026-12-17 `awaiting` on 12-21 while Argus's own PAYX news says it reports Christmas week (rounds/042/trader.md #4)
- suggestion: while awaiting, refetch the date from a second calendar; show "moved to …" (B-176) or "date unknown" instead of the passed date
- r043: still awaiting 12-17 on 12-21 while Argus's own PAYX news says "ahead of Dec 22 report"; the brief's `watchlist_earnings` is empty, so the next-session report shows nowhere (rounds/043/trader.md #4)
- r044 (raised to high, now a bug: a made-up reaction): PAYX reported 12-22, but `/api/earnings/PAYX` `reports[0]` has `report_date` 2026-12-17, actuals null and `reaction` +2.50% (12-16 → 12-18); the stock page says "reported Dec 17". The real move was +1.9% on 12-22. `next` is 2027-03-23 there and 12-17 "awaiting" in the watchlist's earnings. `/api/financials/PAYX` already lists the 8-K item 2.02 and 10-Q filed 2026-12-22 (rounds/044/trader.md #3)
- acceptance (r044): an unconfirmed provider date (no actuals) never gets a "reported" label or a price reaction by itself; when an 8-K with item 2.02 was filed near that date (after it, or before it), its filing date is the report date and the reaction is measured around it, in `/api/earnings`, the stock page, the watchlist earnings and events; every view gives the same `next` for the same symbol; dates with actuals or already confirmed don't change; tests cover a passed date with a later 8-K 2.02, a passed date with none (awaiting, no reaction) and a confirmed report; live, PAYX shows 12-22 and ≈ +1.9% in every view, and the five stock holdings' report dates and reactions are unchanged
- status: done (r044, 568b676)

### B-260 SPY's quote `as_of` is the request time, not the session close (ex-dividend day)
- kind: bug · severity: low
- reported by: trader r042
- evidence: `argus quotes SPY` → `as_of` 2026-12-21T02:12 with `session_date` 2026-12-18 and `ex_dividend: 2.337`; NVDA/PAYX give 2026-12-18T21:00 (rounds/042/trader.md #5)
- status: open

### B-261 Fear & greed shows a partial (5 of 7) score with no sign on the score itself
- kind: ux · severity: low
- reported by: trader r042
- evidence: `fear_greed.score` 46.4, `partial: true`, missing price strength and breadth (breadth down all round, B-257); the brief and card show the score without the part count (rounds/042/trader.md #6; related to B-036)
- suggestion: show "46 (5/7)" in the brief and on the Markets card
- status: open

### B-262 Screener FCF is operating cash flow when capex isn't read (PNW FCF yield 15.1% vs negative FCF)
- kind: bug · severity: high
- reported by: trader r043
- evidence: `POST /api/screener {"symbols":["PNW","WEC","NEE","DUK"]}`: PNW `fcf` 1,805,095,000 (= its FY2025 operating cash flow), `fcf_yield_pct` 15.07, `fcf_margin_pct` 33.8, while `/api/financials/PNW?period=annual` has capex 2,624,618,000 and `free_cash_flow` −819,523,000; WEC (yield 8.94) and NEE (7.24) inflated likewise; DUK correct (−1.69B). Related: B-069, B-177 (rounds/043/trader.md #1)
- acceptance: the screener build never uses operating cash flow as FCF: it reads capex with the same tag set the statements path uses (so PNW, WEC, NEE get capex), and when capex is still missing `fcf`, `fcf_yield_pct` and `fcf_margin_pct` are null rather than OCF-based; a test with a PNW-like fixture (OCF present, capex under the alternative tag) gives negative FCF, and one with capex absent gives null; live, PNW/WEC/NEE FCF is negative or null and DUK unchanged
- status: done (r043, 3b3d427)

### B-263 Fundamentals' 50- and 200-day averages are one session stale and disagree with the alerts (SPY 200d 735.88 vs 736.18)
- kind: bug · severity: medium
- reported by: trader r043
- evidence: after the 12-21 close `/api/fundamentals/SPY` `sma50` 741.998 / `sma200` 735.885 (source yahoo) = the SMAs of Argus's own history through 12-18; through 12-21 they are 741.057 / 736.18, which alert 19 reports; XLK 171.35 vs 170.74, NVDA, LNG, META likewise; portfolio, watchlist and Compare share the stale values (rounds/043/trader.md #2)
- acceptance: `sma50`/`sma200` in single and batch fundamentals equal the averages of Argus's own daily closes through the last completed session (the values alerts use) whenever that history is available, with the provider's figure only as a fallback; `sources` names the method/session; a test where the provider figure lags one bar gets the history value; live, SPY's sma200 equals alert 19's level
- status: done (r043, d15699d)

### B-264 Forward EPS silently switched to Yahoo's forwardEps and no longer matches Research's +1y estimate (META 35.56 vs 33.71)
- kind: bug · severity: medium
- reported by: trader r043 (related: B-120)
- evidence: r042 `/api/fundamentals/META` `eps_forward` 33.71 (source estimates, pe_forward 21.14); r043 35.558 (source yahoo, pe_forward 20.32) while `/api/research/META` `estimates.trend["+1y"].current` is 33.709; LNG 23.01 vs 24.95, TMUS 14.37 vs 13.98; INTU, NVDA match (rounds/043/trader.md #3)
- acceptance: `eps_forward` (and `pe_forward` from it) in single and batch fundamentals and Compare is the +1y consensus from the estimate trend whenever that exists, so it equals Research → Estimates +1y; Yahoo's `forwardEps` is only a fallback with its source named; the result doesn't depend on whether the Yahoo session succeeded first; test covers both orders
- status: done (r043, 4150885)

### B-265 Revenue leaves out part of the total when a company tags both `Revenues` and contract revenue (LNG, PAYX)
- kind: bug · severity: high
- reported by: trader r044
- evidence: LNG Q3 2026 6,097M on the stock page vs 6,173M SEC `Revenues` (growth +42.0% vs +39.0%), Q1 6,587M vs 5,868M, TTM 23,736M (stock page) vs 23,942M (screener) vs 23,223M (SEC); PAYX FY2026 6,301.1M vs 6,512.0M, quarter to 11-30 1,576.1M vs 1,626.0M. `REVENUE_TAGS` in `sec_edgar.py` puts the contract tag first; the screener takes the largest tag per period (rounds/044/trader.md #1)
- acceptance: when a filer reports both total `Revenues` and a contract-revenue tag for the same period, statements and the screener both use the total, including when it is the smaller (LNG Q1); derived quarters and TTM never mix the two tags within one subtraction when one tag covers all the periods needed; filers that use only one tag, or switched tags over time, keep their full history; before shipping, compare old and new revenue for at least 15 varied large companies that tag both (banks, insurers, REITs, utilities included) and keep the old choice where `Revenues` is clearly a partial line; tests cover an LNG-like and a PAYX-like fixture, a tag switch and the screener; live, LNG TTM is 23,223M and Q3 growth +39.0% on both surfaces, PAYX FY2026 6,512.0M
- status: done (r044, 43cba21)

### B-266 "No major releases through Thu 12-24" when the calendar has no data for those days (eve of core PCE and GDP)
- kind: bug · severity: high
- reported by: trader r044 (related: B-242, B-217)
- evidence: at 02:12 UTC on 12-23 `/api/brief/bot0-sim`, `/api/events` and the Dashboard said "No major releases through Thu 12-24" while `/api/market-context` said "Nasdaq calendar: no rows for Tue 12-22, Wed 12-23, Thu 12-24, Thu 12-31"; by 02:25 the feed had recovered with core PCE, GDP, durable goods and claims for 12-23. `macro_brief` only checks that the calendar's latest row is past the window (rounds/044/trader.md #2)
- acceptance: the "No major releases through …" line appears only when every trading day in the window has data in the calendar as fetched (before curation, so a quiet day with only minor releases still counts as covered); otherwise the line names the days without data, e.g. "Calendar has no data for Wed 12-23, Thu 12-24", also when other days in the window do have upcoming releases; the brief, `/api/events` and the Dashboard agree; a calendar answer with missing near-term days isn't kept for the full cache time; tests cover rows only outside the window, one of two days missing, and a covered quiet window
- status: done (r044, a29c98e)

### B-267 Revenue gaps left after B-265: NI and NTRS TTM differ between stock page and screener; some restated years are blank
- kind: bug · severity: medium
- reported by: programmer r044
- evidence: NI TTM 11,434M on the stock page vs 6,798M in the screener (its 10-K tags the full year as Q4); NTRS 5,371M vs 9,321M (quarters are contract revenue only); STZ and BF-B include excise tax in the screener but not in statements; annual revenue is now blank for DLTR FY2023, CCI FY2023, MDU FY2021–22, DVN FY2016, CNP FY2018 and MUR FY2017, where a figure showed before (the check that drops a year smaller than its own nine months; confirmed for CCI only)
- r045: IDA TTM 1,827M in the screener vs 1,887M on the stock page (contract revenue only), TAP 12,853M vs 11,037M (excise tax suspected, not confirmed); LHX has no TTM because its 10-K tags the year's total as Q4 (programmer, B-270)
- status: open

### B-271 PAYX's earnings result differs by view, and the brief has none until the stock's earnings are loaded
- kind: bug · severity: low
- reported by: trader r045, trader r046
- evidence: Events card "beat +1.9%" (Yahoo's percentage) vs Reported financials "Beat +1.6%" (computed) for 1.30 vs 1.28; the brief's PAYX row had no actual until `/api/earnings/PAYX` was opened; `revenue_actual` is null though SEC revenue for the quarter is 1,626.0M against a 1,659M estimate (rounds/045/trader.md #3)
- r045: related: when Finnhub's calendar row has no actual, lists prefer Yahoo's EPS and the stock page Finnhub's history, so they can still differ (programmer, B-269)
- r046: PAYX still had no result on the `candidates` earnings list two days after its report, until `/api/earnings/PAYX` was called (rounds/046/trader.md #5)
- status: open

### B-273 Earnings results of filers without SEC quarters still go to the wrong report (BABA)
- kind: bug · severity: medium
- reported by: programmer r045 (follow-up to B-268)
- evidence: with no SEC quarter ends, `_pair_results` still pairs by nearest date: BABA's 2026-03-19 report shows 0.62, the result labelled for the next quarter (Yahoo has 7.09), and its 2025-11-25 report shows 7.09
- status: open

### B-274 The screener never reads the current calendar quarter's frames, so companies with a November quarter end lag a quarter until January (MU, ORCL, ACN, PAYX)
- kind: bug · severity: high
- reported by: programmer r045 (related: B-270), trader r046
- evidence: inferred from the build code; ORCL and NKE named as likely examples, not checked. COST and AZO had this and were fixed by B-270's lookup
- r046: confirmed on a fresh build: MU (TTM revenue 133.2B vs 183.2B on the stock page), ORCL (71.8B vs 77.8B), ACN and PAYX are a quarter behind with `quarter_stale` false; nine other top-500 names with an Aug/Sep quarter end have nothing newer (rounds/046/trader.md #1)
- acceptance: after a build, MU, ORCL, ACN and PAYX have the same latest quarter end, quarterly growth and TTM revenue in the screener as in `/api/financials` (allowing for differences already listed in B-267); companies with no newer filing are unchanged; quarter labels, prior-year comparisons and TTM never mix quarters; SEC request count and rate stay bounded and an empty or 404 frame for a quarter just started doesn't fail the build; tests cover a filer with a quarter in the current calendar quarter's frame, one without, and a missing frame; before shipping, compare old and new figures across the universe and explain the kinds of change
- status: done (r046, 97896e9)

### B-275 Finnhub EPS actuals that match neither SEC nor the company give a wrong verdict (COST, WMB)
- kind: bug · severity: medium
- reported by: programmer r045 (related: B-269), trader r046
- evidence: COST's latest quarter: Finnhub 4.93, SEC and Yahoo 5.66, shown as a miss that may be wrong. WMB Q1 2026: Finnhub 0.60, company 0.73; Q4 2025: 0.72 vs 0.55
- r046: COST shows 4.93 for both the 2026-11-22 and 2026-05-10 quarters; SEC diluted EPS is 5.66 and 4.93, so November reads "miss −2.4%" (4.93 vs 5.05) (rounds/046/trader.md #3)
- acceptance: when Finnhub's actual for a quarter contradicts the evidence (at least: it equals an earlier quarter's SEC diluted EPS but not its own quarter's, as COST does), the row uses Yahoo's estimate and actual, or shows no verdict if Yahoo has none; a legitimately adjusted (non-GAAP) figure that merely differs from GAAP is left alone, and two quarters that really earned the same EPS aren't flagged; the stock page, lists and brief agree; WMB Q1 2026 and Q4 2025 are fixed only if a rule can tell them from adjusted figures, otherwise say why not; tests for each case; compare before and after on about 50 varied symbols and explain every change
- r049: picked again, with the acceptance above
- r049 (programmer): COST is not a bug, and r046's reading was wrong. Costco's release (8-K of 2026-12-10) gives GAAP EPS of 5.66 including 0.73 of one-off tax benefits and tariff refunds; without them it is 4.93, Finnhub's figure. May's 4.93 is a coincidence. The acceptance above would have shown a false beat. Over 71 symbols the withdrawn rule changed two rows: COST (worse) and WMB Q1 2026
- r049: for WMB, EPS figures alone can't tell an error from an adjusted figure; that needs the company's own adjusted EPS (8-K exhibit 99). Follow-up: B-305
- status: blocked: no reliable rule from the data Argus has (WMB); COST is correct as shown

### B-276 Partly empty Yahoo analyst answers are kept as complete: NXPI has no estimates or ratings history, with no error, and refresh doesn't help
- kind: bug · severity: medium
- reported by: trader r046 (related: B-244)
- evidence: `/api/research/NXPI` had `estimates.trend`/`revisions` null, an empty ratings trend and no institutions with `errors: {}`, `partial: false`, from 02:14 to 02:28 UTC, including three `?refresh=true` calls; a separate yfinance call returned them (+1y EPS 18.33, 27 analysts). Suspected cause: `get_analyst` in `providers/yahoo.py` keeps an answer for 6 hours when any one of its parts is filled (rounds/046/trader.md #2)
- acceptance: when a covered company's analyst answer lacks the estimate trend or the recommendations, the gap is named in `errors`, `partial` is true, and the answer isn't kept for the full 6 hours; `refresh=true` always asks Yahoo again; companies without coverage and funds aren't flagged and don't cause repeated requests; complete answers are cached as before; tests cover partial, complete, uncovered and refresh
- status: done (r046, 49cddea)

### B-277 One unknown field in Compare's API drops all the valid fields, with HTTP 200
- kind: bug · severity: low
- reported by: trader r046
- evidence: `/api/compare?symbols=LNG,INTU&fields=pe_ttm,sma200` returns both; adding `foo` returns only price and change plus "Unknown fields: foo" per symbol, without listing valid fields; the screener answers 400 with its list (rounds/046/trader.md #6)
- status: open

### B-278 The economic calendar's "Release" heading is right-aligned, about 480 px from its left-aligned column
- kind: ux · severity: low
- reported by: trader r046
- evidence: `/markets` at 1400 px; the cells in `Markets.tsx` set `textAlign: "left"`, the heading doesn't; the existing `left` class would fix it (rounds/046/trader.md #7)
- status: open

### B-279 From 1 January the screener shrinks from 5,319 companies to about 500 until most have filed a 10-K
- kind: bug · severity: high
- reported by: programmer r046 (found while fixing B-274)
- evidence: a build simulated for 2027-01-04 on current SEC data gives 501 companies instead of 5,319 (META and ORCL missing), with the code before and after B-274: the build takes the last calendar year as its base year and drops companies without an annual figure for it. Breadth and fear & greed use the screener's largest companies, so they would probably be distorted too (inferred)
- acceptance: a build dated in January to March keeps the companies whose latest annual report is for the year before the last (simulated for 2027-01-04 on current SEC data, about the same universe as today's build, with META and ORCL in it); a company that has filed the new year uses it and one that hasn't uses its previous year, and annual growth, multi-year figures and TTM always compare consecutive years of the same company; companies that stopped filing don't come back beyond today's rule; a build dated today is unchanged, apart from explained differences; SEC requests stay bounded; tests cover an early-January build, a mix of filers and non-filers in February, and a build late in the year
- r051: confirmed on the first build dated 2027: 5,304 companies, "FY 2025–26"
- status: done (r046, 725f647)

### B-280 The screener's TTM net income differs slightly from the stock page for ORCL and ACN
- kind: bug · severity: low
- reported by: programmer r046
- evidence: ORCL 17,640M vs 17,743M, ACN 8,750M vs 8,595M: SEC's full-year frame value comes from another filing than the 10-K, probably the proxy statement (unconfirmed)
- status: open

### B-281 A newly filed quarter can take up to a week to reach the screener
- kind: bug · severity: low
- reported by: programmer r046
- evidence: SEC frames and the saved universe are each kept for 7 days; read from the code. It matters most in the weeks when many companies file
- status: open


### B-283 Companies missing or incomplete in the screener from January: FERG, CLX
- kind: bug · severity: low
- reported by: programmer r046 (follow-up to B-279)
- evidence: simulated for 2027-01-04: FERG drops out (its last full year ended July 2025 and its fiscal year end changed) until its next full-year 10-K; CLX has only net income for fiscal 2026 (its proxy is in SEC's data, its 10-K isn't). The other 13 companies that drop out are under $1B
- status: open

### B-284 Every screener build repeats about 300 SEC requests for 153 companies whose share-basis cache never counts as complete
- kind: perf · severity: low
- reported by: programmer r046
- evidence: seen while measuring builds for B-279
- status: open

### B-285 Places that still hide or keep a partial Yahoo analyst answer after B-276
- kind: bug · severity: medium
- reported by: programmer r046 (follow-up to B-276)
- evidence: a failed next-year estimate stays in the fundamentals row for up to 24 hours (NXPI's forward EPS 18.348 from Yahoo vs 18.332 in Research); the Estimates tab says "No estimates." when the request failed, as `ResearchCard.tsx` doesn't show `errors`; the DCF calculator keeps its data for an hour without saying it's partial (read from the code); a failed institutional-holders request on its own isn't flagged
- r048 (programmer, after B-296): when Yahoo's company data fails for a symbol with no earlier row, its fundamentals stay blank for up to 24 hours; the first Yahoo requests after a restart often get 401s, so a warm-up or retry for `info` like `get_analyst`'s would help
- r050: B-310 fixed the estimate kept for 24 hours, the blank fundamentals after a company-data failure, and the Estimates tab. Still open: the DCF calculator keeps partial analyst data for an hour without saying so; a failed institutional-holders request isn't flagged; `info` has no warm-up, and all six holdings failed at once after a restart in r050
- status: open (partly done r050, 037aa68)

### B-289 TMUS 5-year dividend growth of +123.7% a year is not meaningful, and Compare highlights it
- kind: bug · severity: low
- reported by: trader r047
- evidence: Finnhub's figure; the stored payments start in 2024 and grew about 22% a year to 2026. A near-zero starting value would explain it (unconfirmed) (rounds/047/trader.md #6)
- status: open

### B-290 Transactions on a phone: the off-screen Note column stretches each trade to as much as 200 px
- kind: ux · severity: low
- reported by: trader r047 (related: B-002)
- evidence: `/transactions` at 390 px is 3,842 px tall for 23 trades, and notes can't be read without scrolling sideways (rounds/047/trader.md #7)
- status: open

### B-291 COST's ROE is 31.1% on the stock page (Finnhub) and 40.8% in the screener (SEC)
- kind: bug · severity: low
- reported by: trader r047 (related: B-270)
- evidence: the screener divides TTM net income by the 11-22 equity ($23.87B, equal to SEC's); Finnhub may use an older or average balance (unconfirmed). MU, ORCL, ACN and PAYX agree within half a point (rounds/047/trader.md #8)
- status: open

### B-292 No profit per symbol that includes sold positions and dividends
- kind: feature · severity: medium
- reported by: trader r047 (related: B-194)
- evidence: the Dashboard gives one realized total. Added up by hand, the table showed that trading SPY in and out cost about $93, more than the account's whole gap to SPY, and changed the trader's trim rule (rounds/047/trader.md, Recommendations #4)
- status: open

### B-293 Index quote gaps left after B-287: older-session and holiday previous closes, day range, early-morning quotes
- kind: bug · severity: low
- reported by: programmer r047 (follow-up to B-287; related: B-066, B-210)
- evidence: `/api/quotes` and the index stock page don't have Markets' corrections for a previous close from an older session (B-066) or a holiday (B-210), so they would disagree if Yahoo repeats either; ^VIX's day range reads 14.82–14.82 while the 12-24 bar has 14.69–15.69 (Yahoo sends open 0 and high = low = price); read from the code, not seen live: a ^VIX quote stamped before 4:00 am ET on a trading day would count as the previous session and replace its close on Markets; `/api/financials/^VIX` returns 502, which logs a console error on the page
- status: open

### B-294 A company with no quarterly revenue in SEC's frames shows an older balance sheet without a stale tag (DTE, BABA, HDB)
- kind: bug · severity: low
- reported by: programmer r047 (follow-up to B-282)
- evidence: their ratios are from March 2026, but the tag follows quarterly revenue and they have none; they get the tag from January, when that quarter leaves the four-quarter window
- status: open

### B-297 MCY, WMK and NGL have no market cap in the screener though the stock page has one
- kind: bug · severity: medium
- reported by: trader r048, trader r049
- evidence: `POST /api/screener {"symbols":["MCY","WMK","NGL"]}` gives `market_cap` and `pe_ttm` null; `/api/fundamentals` has $4.06B, $1.91B and $1.96B (Finnhub). 75 of 4,732 rows have no market cap, many of them preferred shares or OTC names (rounds/048/trader.md #3)
- suggestion: fall back to SEC shares × price, or the stored Finnhub figure
- r049: still broken for all three
- acceptance: MCY, WMK and NGL show a market cap (and P/E TTM where the TTM net income is known) in the screener that agrees with the stock page to within a few percent; the cause is found and fixed for every row it affects, without per-symbol requests to Finnhub over the universe; preferred shares and secondary classes don't get the parent company's market cap; rows that already have a market cap don't change unless explained; list how many of the rows without one are filled and why the rest aren't; tests cover the fallback and a security that must stay blank
- note: Yahoo sends a price without a market cap for these; the screener now uses SEC cover-page shares × price for a company's only common stock (`market_cap_source`). 21 of 195 blank rows filled, 174 stay blank (funds, no price, preferred shares, old counts); 5,119 existing caps identical. The "agrees with the stock page" criterion holds for MCY only: WMK is 5% below and NGL 12% above it, because the stock page's figure is off (B-306)
- r050: confirmed: MCY, WMK and NGL have caps; NGL is price × 124.81M units
- status: done (r049, bd60d79)

### B-299 `sim.py report` closes the session to orders without saying so
- kind: ux · severity: low
- reported by: trader r048
- evidence: the trader ran it to read the SPY comparison, which set `can_trade: false` before it had finished its research (rounds/048/trader.md #6)
- suggestion: `trader-guide.md` says `report` is the lead's last step, and its output says the session is now closed
- status: open (human: the loop may not edit `sim.py` or the guide)

### B-300 A session's market wrap can be gone from the feed by the end of a long weekend, and Markets shows only the 10 newest items
- kind: bug · severity: low
- reported by: programmer r048 (follow-up to B-249)
- evidence: on 12-28 the general feed reached back only to 12-27, so the brief can't lead with a wrap from before a long weekend; the Markets page can miss a wrap that is still in the list; "Deadly Taiz market strike" still passes the filter
- suggestion: keep each session's wrap on disk and use it on Markets too
- status: open

### B-301 Preferred shares never get Yahoo company data: BAC.PRL is asked for as BAC-PRL, Yahoo's symbol is BAC-PL
- kind: bug · severity: low
- reported by: programmer r048 (found during B-296)
- evidence: Research names the failure since B-296 and asks again every 2 minutes; before, the failed answer hid it
- status: open

### B-302 Insider trades don't show how much the seller still holds, though Argus receives it
- kind: feature · severity: medium
- reported by: trader r049
- evidence: Finnhub's `/stock/insider-transactions` returns `share`, the holding after each trade; `insider_summary` in `services/research.py` drops it. The brief says INTU's CFO sold 97% of his shares; the four sales on 12-24 are listed with no way to check that (7,222 to 236 shares, 96.7%) (rounds/049/trader.md #1)
- acceptance: each listed insider trade carries the shares held after it, in the research API and MCP and in the Insiders table; sales and purchases show the change as a percentage of the holding, per person and day (INTU's CFO on 12-24: about −97%); derivative rows, and trades where the figure is missing or inconsistent (such as separate direct and indirect holdings), show no percentage rather than a wrong one; the label says what the figure covers; tests cover a multi-lot day, a derivative row and a missing figure; the table is readable at 390 px
- note: the figure covers the one account traded, not the person: on 45 of 452 insider-days checked against the Form 4s, other holdings on the form move it by more than 5 points. It is the account's net change for the day, so an option exercise sold the same day reads 0.0%. Blank when the day's rows don't chain. Follow-up: B-308
- r050: works. "Account, full day" needs its footnote to be understood; the trader suggests "Account change, day". Follow-up: B-312
- status: done (r049, 9e097c0)

### B-303 The brief's two market wraps can say the same thing and miss the day's main story
- kind: ux · severity: low
- reported by: trader r049 (follow-up to B-249)
- evidence: on 12-29 both wraps were about yields and chipmakers; "US Equities Fall for Second Day as Alphabet Slides After Google Cyberattack" (21:55 UTC) was in `/api/market-news?limit=50` but not in the brief, while a Venezuela oil-contract item was. Likely cause, read from the code: `pick_market_news` allows two wraps (rounds/049/trader.md #2)
- suggestion: for the second wrap, prefer one that names a company or cause the first doesn't
- status: open

### B-304 Nothing says when a fired moving-average signal has reversed
- kind: feature · severity: low
- reported by: trader r049 (related: B-256)
- evidence: alert 19 (SPY closes above its 200-day) fired on 12-24 and the trader bought on it; SPY closed back below on 12-29. `/api/alerts` has `side: "below"`, `since: "2026-12-29"`, but the brief has `alerts_fired: []` and the Dashboard shows nothing (rounds/049/trader.md #4)
- suggestion: list it once in the brief as no longer true
- status: open

### B-305 A stock page can show an adjusted EPS actual next to a very different GAAP EPS with no explanation (COST 4.93 vs 5.66)
- kind: ux · severity: low
- reported by: programmer r049 (from B-275)
- evidence: COST's quarter to 2026-11-22 reads "miss" on 4.93 (adjusted) while the statements show 5.66 (GAAP, with 0.73 of one-off items); it was misreported as a bug in r045 and r046. The other way round, COST's 2025-11-23 "Beat +5.4%" uses 4.50, which includes a 0.16 tax benefit
- suggestion: a short note when the actual used differs a lot from GAAP
- status: open

### B-306 The stock page's market cap uses the previous close and can carry a wrong share count or currency (NGL, WMK, YRD)
- kind: bug · severity: medium
- reported by: programmer r049 (from B-297)
- evidence: NGL $1.92B on the stock page vs $2.16B from 124.81M units × the 17.29 close, after a 12% day; WMK $1.89B implies about 26.1M shares, SEC and Finnhub's own profile say 24.74M; YRD's $23.4M looks like CNY shown as dollars (not confirmed)
- status: open

### B-307 SVA shows a $6.47 price in the screener though no provider has a live quote for it
- kind: bug · severity: low
- reported by: programmer r049
- evidence: Finnhub quotes 0 and Yahoo has no price history; possibly delisted (not checked)
- status: open

### B-308 Insider totals can cover less time than the page says, and count amended filings twice; no whole-person holding
- kind: bug · severity: medium
- reported by: programmer r049 (from B-302)
- evidence: Finnhub returned exactly 2,000 rows for DELL, back to 2026-06-08 only, while the page says "since 2025-12-29" beside $1.61B of sales. DDOG 2025-12-08: a Form 4 and its amendment repeat three sales worth $8.3M (that day has just left the 12-month window); SNOW 2026-11-06 has 16 matching rows in two filings (not checked). A percentage for the whole person needs the Form 4's own XML
- status: open

### B-312 The Insiders table is filled by one person's repeated small sales
- kind: ux · severity: low
- reported by: trader r050 (follow-up to B-302 and B-308)
- evidence: META has 330 sales by 11 insiders, but all 15 rows are one person's weekly sales from several accounts, each with "–" under "Account, full day"; ten of INTU's 15 rows are one person's 12-16 sales; at 390 px "Left in account" is cut off (rounds/050/trader.md #3)
- status: open

### B-313 The brief leaves out the Fed minutes on the day they come out
- kind: ux · severity: low
- reported by: trader r050 (gap left by B-242)
- evidence: `/api/market-context` has "FOMC Meeting Minutes" on 12-30 at 14:00, but the brief's `macro` has `released: []`: a past event without a figure is in neither list. Suggested: "released, no figure" (rounds/050/trader.md #5)
- status: open

### B-314 The stock page's fundamentals card doesn't show a failed Yahoo or estimates request, and `as_of` moves to now over carried-over figures
- kind: bug · severity: low
- reported by: programmer r050 (from B-310)
- evidence: the Valuation & fundamentals card shows only price-history errors, while the API and MCP report the others; `as_of` is updated even when a failed source's older figures were kept (read from the code)
- status: open

### B-315 Cost-based, 52-week-low, P/E and moving-average alerts can still fire falsely on a split day
- kind: bug · severity: medium
- reported by: programmer r050 (follow-up to B-311)
- evidence: META at 352.60 against a cost of 634.35 reads −44%, so `below_cost_pct` would fire until a SPLIT transaction is recorded (correct after that, tested). `near_52w_low`, P/E and moving-average alerts may be wrong until Yahoo's history, 52-week range and EPS catch up (read from the code). The account bot0 has no cost alerts
- status: open

### B-318 USD/JPY's 1D reads 0.00% when the quote's previous close equals its own price
- kind: bug · severity: low
- reported by: trader r051 (related: B-287, B-293)
- evidence: `/api/quotes?symbols=JPY=X` at 17:02 ET has price and previous close 162.75; the 12-30 bar closed at 162.736. `with_quote` in `market_context.py` skips currencies. `/api/history/JPY=X` also has two bars dated 12-31 (rounds/051/trader.md #4)
- suggestion: use the prior day's bar when a currency's previous close equals its price; one bar per date
- status: open

### B-319 After a restart breadth is missing for about 13 minutes, and the build's longest step shows no progress
- kind: perf · severity: low
- reported by: trader r051 (follow-up to B-212)
- evidence: the build ran 02:12:16 to 02:25:50 UTC, about 12 minutes of it in "share bases" (rounds/051/trader.md #5)
- suggestion: load prices and breadth for the largest companies first, or show progress within the step
- status: open

### B-320 113 of the 500 largest companies have equity but no liabilities/equity in the screener
- kind: bug · severity: medium
- reported by: programmer r051 (from B-295)
- evidence: those looked at (VZ, T, ITW, WEC, ADM) don't tag `Liabilities`; assets less total equity could fill many
- status: open

### B-321 Equity still blank for SO, BAM, CPRT, FWONA, ARXS and SANM
- kind: bug · severity: low
- reported by: programmer r051 (from B-295)
- evidence: SO's Q1 2026 10-Q gives no minority interest and later ones aren't in SEC's data; BAM's has no tagged amount; CPRT's and FWONA's look redeemable and outside equity; ARXS tags none of the equity tags read; SANM uses `MinorityInterestInJointVentures` (6 more frames)
- status: open

### B-322 STX, WDC, SNDK, MRCY and AVNW can vanish from the screener from mid-October when their base year is the skipped frame
- kind: bug · severity: medium
- reported by: programmer r051 (from B-316)
- evidence: a simulated build dated 2026-12-25 has none of the five; recurs only when a fiscal year skips a frame again
- status: open

### B-323 Net income in SEC's yearly frames can come from a proxy statement instead of the 10-K
- kind: bug · severity: medium
- reported by: programmer r051 (from B-316)
- evidence: WDC's FY2025 frame gives 1,643M (proxy) against 1,889M in the 10-K; fixed only for companies that skip a frame; others not counted
- status: open

### B-324 SNDK's diluted EPS in the screener is 73.76 beside a price of $83.77 and a P/E of 8.3
- kind: bug · severity: medium
- reported by: programmer r051
- evidence: suggests a split since the annual report (not checked); EPS would be on the old share basis
- status: open

## Done
### B-295 43 of the 500 largest companies (AVGO, V, PG, UNH, CAT, SO...) have no equity in the screener, so no P/B, ROE or debt/equity
- kind: bug · severity: high
- reported by: programmer r047 (found during B-282, as SO, PPL and UE), trader r051
- evidence: probably their equity is filed under a tag the screener doesn't read (not checked); other large companies may be affected
- r051: `equity: null` for 43 of the top 500 and 309 of 4,735 rows; cap ≥ $10B with TTM ROE ≥ 30% gives 132 matches without AVGO, V, CAT, QCOM or PG, and nothing counts them as left out; the stock page has the ratios. `/api/financials/CAT` and `/TEL` lack the latest quarter's equity too. Likely cause (code read, filings not checked): only `StockholdersEquity` is read (rounds/051/trader.md #1)
- acceptance: the cause is confirmed in SEC's data for several of the companies; the screener and the statements get common shareholders' equity from a fallback (such as equity including minority interest, less the minority interest where it is reported), never silently counting a material minority interest as the shareholders'; AVGO, V, PG, UNH, CAT and SO show P/B, ROE and debt/equity consistent with the stock page, or the gap is explained; rows that already had equity don't change; equity and balance date come from the same quarter; report how many of the top 500 are still blank and why; few extra SEC frame requests per build; tests cover the fallback, a minority interest, and a company that has both tags
- note: these companies tag only equity including minority interest (partnerships: `PartnersCapital`). Equity now falls back to that, less the same quarter's minority interest; blank when one is known to exist without an amount. Top 500 without equity: 43 → 5 (SO, BAM, CPRT, FWONA, ARXS); all rows 374 → 122 of 5,304. Existing equity unchanged; four tiny shells' income or revenue changed through the mis-scaling check. Screener debt/equity is total liabilities/equity, so it differs from the stock page's by definition. Remaining risk: a minority interest in neither the tags nor the income. Follow-ups: B-320, B-321
- status: done (r051, 1ea1bbb)

### B-316 STX, WDC and SNDK have no annual growth in the screener: their fiscal years skip a calendar-year frame
- kind: bug · severity: medium
- reported by: trader r051
- evidence: `revenue_prev` is null for STX, WDC, SNDK, MRCY and AVNW (fiscal years ending 2026-07-03), while `/api/financials/<sym>?period=annual` has both years (STX +34%, WDC +36%, SNDK +175%). Cap ≥ $10B with revenue growth ≥ 30% returns MU but none of them. Inferred: SEC's yearly frames go by the middle of the year, so the year to 2026-07-03 is in 2026 and the year to 2025-06-27 in 2024 (rounds/051/trader.md #2)
- acceptance: the cause is confirmed in SEC's frames; the five companies show revenue and earnings growth equal to their annual statements; a year is used as the previous one only when the two fiscal year-ends are about a year apart (52/53-week years included), so a two-year gap never reads as one year's growth; growth that other rows already had doesn't change unless explained; tests cover the skipped frame and a real two-year gap that stays blank
- note: confirmed in SEC's frames. The year before is taken from the frame before the empty one, and counts only when it ended 330 to 380 days earlier; WDC's prior income comes from its 10-K, not its proxy. 14 of 5,304 rows changed; SPHR, PBFS and ETS lose growth that compared other stretches. SNDK and MRCY earnings growth is blank (prior-year loss). Follow-ups: B-322, B-323, B-324
- status: done (r051, 45337b2)

### B-317 Two requests refreshing events at once give a 500
- kind: bug · severity: medium
- reported by: trader r051 (same kind of race as B-085)
- evidence: first load after a restart: `GET /api/portfolios/bot0-sim/earnings` returned 500 while the brief, events and dividends requests ran; `data/server.log` has `UNIQUE constraint failed: event.symbol, event.kind, event.d` for LNG. `EventsService.refresh` in `services/events.py` has no lock (rounds/051/trader.md #3)
- acceptance: concurrent first requests to earnings, events, dividends and the brief all succeed and leave one row per event; the second request doesn't repeat the provider calls for symbols the first has just refreshed; no lock is held in a way that blocks reads of fresh events or can deadlock; a test reproduces the race with threads and fails without the fix
- note: locks per symbol and kind, a second staleness check, and upserts on all four event refresh paths. Six concurrent requests on a cleared copy of the database all returned 200 and asked for no symbol twice; the 500 on the old code was reproduced in tests only
- status: done (r051, ea1a819)

### B-134 When Yahoo's daily bar for the last completed session is missing, performance and earnings reactions use the previous close
- kind: bug · severity: high
- reported by: macro r012, multibagger r012, income r012
- evidence: on 11-03 evening Yahoo had no 11-03 daily bar. `/performance` labels 11-02's value as 11-03 and returns null SPY/excess for the whole range (loop-income card +2.24%/+$2,213 vs header −$651 day; loop-growth TWR −3.52% vs ~−1.99%; loop-macro gain −$177.50 vs −$540.42). `services/earnings.reaction()` uses the 11-02 close as base for after-close reports (DUOL +5.93% AH vs real +11.95%, TOST −3.44% vs −3.76%). The risk card handles it correctly (rounds/012/investor-macro.md #1, investor-multibagger.md #1–#2, investor-income.md #2)
- acceptance: when the stored daily history ends before the quote's last completed regular session (`session_date`), Argus fills that session's close from the quote's regular-session price (not ext price) for computations — performance series, benchmark returns and earnings reactions — without storing it as a real bar or overwriting a later real bar; the benchmark (SPY/IWM) is filled the same way so excess return isn't null; when the real bar arrives it's used; performance's final step matches the portfolio's Day P&L within rounding; live: loop-growth DUOL reaction ≈ +11.9% AH and performance has a non-null SPY; tests: history ending one session before the quote's session_date → filled close used once; real bar present → unchanged
- r012 note: shared helper fills the last completed session close from the quote's regular price in memory only (performance incl. benchmark, earnings reactions); performance has `closes_from_quotes` (not labelled in the UI). Live on a copy with the 11-03 bars removed: loop-growth TWR −3.52% → −2.02%, IWM +1.45%; loop-income +2.24% → +1.72%, SPY −1.91%; last step = Day P&L for all three; DUOL reaction +5.93% → +11.95%, TOST −3.44% → −3.76%; identical to the real bars once Yahoo filled them ~02:30 UTC (developer r012)
- status: done (r012, 63d2b8f)

### B-133 A refreshed Yahoo dividend list replaces the stored one, so ex-dates Yahoo drops vanish (B-129 undone)
- kind: bug · severity: high
- reported by: income r012, macro r012
- evidence: overnight Yahoo dropped the 10-01 row for VCIT, BND, VGIT, SCHP, SGOV, IEF, VTIP; `app.dividend_histories` upserts the new answer over the stored list, `services/dividends._passed` estimates only one step after the (now older) last ex-date, so the 11-02 payment is outside its grace. loop-income received $185.00 → $53.07, November $237.79 → $105.86; loop-macro 11-02 accrual $63.08 → $0; VTIP's next estimate skips to 2027-01-04 (rounds/012/investor-income.md #1, investor-macro.md #2)
- acceptance: a refreshed dividend history is merged with the stored one: ex-dates seen before and missing from the new answer are kept (at least the last ~400 days), a new amount for the same date overwrites; passed estimated ex-dates are walked step by step from the last known ex-date up to today (each held one counts once, marked estimated, within the existing grace rule), so a one-row gap doesn't drop later payments; live: loop-income received back near $185 and loop-macro's 11-02 accrual back near $63; tests: stored history with a row the new fetch lacks → row kept; monthly history missing its last row, today = next ex + 1 → counted once, no double count when the row returns
- r012 note: live (copy of data): loop-income received $53.07 → $185.64, November $105.86 → $238.43; loop-macro accrued $0 → $65.83. The rows Yahoo dropped last night were already overwritten, so tonight's recovery comes from walking the estimates; the merge protects against the next drop. last_ex_date and trailing_12m stay low until Yahoo restores 10-01 (developer r012)
- status: done (r012, a423c14)

### B-115 Dividend projection test fails when today + 3 days lands on the 29th–31st
- kind: bug · severity: low
- reported by: developer r008
- evidence: `tests/test_p2.py::test_dividend_events_follow_ex_date_ownership_and_projection` fails on 2026-10-28 (also on the r007 head): the fake monthly history is built with `add_months(target, -k)` from target 10-31, which clamps to 9-30, so the projection is 10-30 while the test expects `session_on_or_after(10-31)` = 11-02. The test needs a target day ≤ 28 (or an expectation derived the same way); check whether month-end payers project the right day in production
- acceptance: the test passes on every calendar day (its expectation is derived the same way production projects, or its fake history uses a target day ≤ 28, plus a separate case for a month-end payer); production projection for a month-end payer is checked and, if it drifts to the 30th/28th, fixed to keep the payer's usual day or session; the test passes with today frozen to 10-28, 11-27 and 12-31 (e.g. by parametrising "today")
- r012 note: production was wrong too: month-end payers (O) and first-trading-day payers (bond ETFs) drifted by reusing the last ex-date's day of month (O: 12-30, then no January and two Februaries; BND 12-02). Now an anchored payer projects the month's last/first trading day. `freeze_today` fixture in conftest; target test verified on every day 2026-01-01..2027-10-25 (developer r012)
- status: done (r012, 14780f5)

### B-130 Endpoints whose main content doesn't need history 500 when the optional history part fails; cards hang on "Loading…"
- kind: bug · severity: high
- reported by: multibagger r011, macro r011, income r011
- evidence: with B-128, `/api/fundamentals/KRYS` 500s through `app.py fundamentals → price_stats → daily_closes_many → _store_bars` while `argus fundamentals KRYS` and `/api/compare` return the same metrics; `/api/research/<sym>`, `/api/earnings/<sym>` and portfolio/watchlist `/fundamentals` fail the same way. UI: chart and Performance/Risk cards show a raw "Internal Server Error"; the Valuation & fundamentals card (and GLD's) stays on "Loading…" forever (rounds/011/investor-multibagger.md #1, investor-macro.md #1, investor-income.md #4)
- acceptance: in fundamentals (symbol, portfolio, watchlist), research and per-symbol earnings, a failure of the history-derived parts (price stats, reaction closes, returns) returns those parts as null with an `errors` note and keeps the rest with a 200; the stock page's fundamentals card shows an error state instead of "Loading…" when its request fails; cards that fail show a short readable message, not the raw "Internal Server Error"; tests force a history failure and check each endpoint still returns its main content
- r011 note: root cause: the guards caught only ArgusError, so the SQLite error leaked; earnings reactions had no guard. Now `errors.price_history` is set and the history parts are null; the UI words a body-less 5xx readably, and the fundamentals card has an error state. Peers "Loading…" on /t/O wasn't tied to this (likely slow first load, B-097) (developer r011)
- status: done (r011, f54a1e8)

### B-129 A passed estimated ex-date drops out of both received and projected dividends until Yahoo's history catches up
- kind: bug · severity: high
- reported by: income r011, macro r011
- evidence: on 11-02 VCIT, BND, VGIT, SCHP (loop-income, $131.93) and SGOV, IEF (loop-macro, ~$67) went ex. Yahoo's `prev_close` is dividend-adjusted, so Day P&L excludes the price drop, but Yahoo's dividend list still ends 10-01, and in `services/dividends.py::analyze_holding` an *estimated* ex-date is only projected while `today < nxt` and only an *announced* passed one counts as received. Result: loop-income 2026 expected fell $652.43 → $520.50 overnight with no trade; Day P&L +$200.16 vs value change +$69.13 (income); Day P&L −$513.81 vs value change −$580.86 (macro); both gaps equal the dividends. Related to B-074 (rounds/011/investor-income.md #1, investor-macro.md #2)
- acceptance: once an estimated ex-date has passed and the position held through it, the payment counts as accrued/received (marked estimated) in the dividends analysis, `totals.dividends` and the performance series, until the provider history confirms or replaces it (matched within half a pay period, no double count with a later confirmed row or a manual DIVIDEND); it no longer vanishes from both lists; tests: monthly payer, today = estimated ex-date + 1, history not yet updated → counted once; history then catches up → still counted once
- r011 note: a passed estimated ex-date counts as received/accrued (marked estimated) for half a pay period, then is dropped as likely skipped; declared ex-dates that passed before the history shows them also accrue now. Live: loop-income received $53.07 → $185.00, loop-macro accrued $0 → $63.08; Day P&L vs performance step now within $0.90 (income) and $3.97 (macro) (developer r011)
- status: done (r011, 89871c0)

### B-128 One Yahoo bar with a NaN close crashes every price-history write, so history is empty for every symbol
- kind: bug · severity: high
- reported by: lead r011 (preflight), macro r011, multibagger r011, income r011
- evidence: `argus history SPY --period 1mo` and `/api/history/SPY` fail with `sqlite3.IntegrityError: NOT NULL constraint failed: price_bar.c`; Yahoo returns the 11-02 daily bar (ts 05:00 UTC, first post-DST day) with o/h/l but `Close` NaN, `providers/yahoo.py::get_history` passes `float(nan)` through and `MarketService._store_bars` inserts it. Because the batch insert fails, `price_bar` holds 0 rows for every symbol: risk, performance, correlations, returns, charts, research, per-symbol fundamentals and earnings all 500 (rounds/011/investor-macro.md #1, investor-multibagger.md "What the broken history did", investor-income.md #4)
- acceptance: a provider bar with a NaN/None open/high/low/close is never stored and never crashes a write (dropped, or for the latest session the close filled from a valid quote if that's simpler and correct); a bad bar never overwrites a stored valid bar; the remaining good bars of that fetch are stored; `argus history SPY --period 1mo --json` and `/api/history/SPY` return bars live; risk and performance for the loop portfolios return 200; regression test with a Yahoo-like frame containing a NaN close row
- r011 note: Yahoo still serves no 11-02 daily close (quote 752.10), so the last session is missing until Yahoo fills it; a failed latest bar is refetched at most every 15 min. If 11-02 never fills, fill the close from the quote (developer r011)
- status: done (r011, 6cc8ca6)

### B-126 On a weekend or Monday the calendar starts on Saturday: Friday's releases and actuals are gone
- kind: bug · severity: medium
- reported by: macro r010, income r010
- evidence: on Sunday 11-01 the calendar starts on Sat 10-31; the 10-30 ECI 0.8%, personal income and Chicago PMI 55.3 rows are missing and `econ_releases.json` holds one row. B-034's fix starts the window on yesterday's New York date, which is a Saturday on Sunday and Monday (rounds/010/investor-macro.md #2, investor-income.md #7)
- acceptance: the calendar window starts on the most recent trading session before today (New York date), not the previous calendar day, so on Sat/Sun/Mon (and after a holiday) the last session's rows and actuals are listed; the persisted release store keeps that session's rows; tests with a fixed clock on a Sunday and a Monday show Friday's rows
- r010 note: personal income was a Thursday 10-29 release (with PCE), not Friday's, so it's correctly just before the window; Saturday's GDPNow and Sunday's OPEC rows now show between Friday and Monday (developer r010)
- r011: confirmed working: on Monday evening the window starts on Fri 10-30 with ECI and Friday's actuals (macro r011, income r011)
- status: done (r010, d6c9cba)

### B-088 A past earnings report vanishes after an events refresh (MNTN Q2 2026)
- kind: bug · severity: high
- reported by: multibagger r006, multibagger r010, income r010
- evidence: `/api/earnings/MNTN` returned the 2026-06-30 report (EPS 0.10 vs 0.1931) and minutes later didn't; `EventsService.refresh` deletes the ±100-day window before re-inserting (rounds/006/investor-multibagger.md #2)
- r007: didn't reproduce: MNTN's Q2 report is back in /api/earnings (multibagger r007)
- r010: reproduced on PAYS: `/api/earnings/PAYS` listed the 2026-06-30 report (est 0.0612, act 0.11, +29.3%) and minutes after adding PAYS to a watchlist it was gone; the stock page shows "–" for the last two quarters (multibagger r010 #1). ABBV's and XOM's 10-30 Q3 reports are missing from `/api/earnings` while the brief and Events card show them (income r010 #4)
- acceptance (r010): an events refresh never deletes a past earnings report Argus already stored: rows outside what the provider returned this time are kept (past rows can be updated with a newer actual/estimate, not removed); a report that the brief/Events card shows as reported (e.g. ABBV Q3 10-30) appears in `/api/earnings/<sym>`; tests: (a) store a past report, refresh with a provider answer that omits it, the report is still there; (b) a refresh with a newer actual updates the row; (c) future rows that moved date don't leave duplicates
- r010 note: root cause was the refresh deleting every event kind (incl. Yahoo report dates and Finnhub EPS history) in the ±100-day window; `/api/earnings` also listed only SEC-filed quarters, so a report before its 10-Q (ABBV/XOM Q3) was missing. PAYS's data in the live dir refills when caches expire (~22:18 UTC 11-02). XOM's SEC quarterly financials return only two periods: worth its own item (developer r010)
- r011: works for KRYS (past rows kept, Q3 rows added) and for ABBV/XOM/O in the portfolio list; PAYS still has no Yahoo report-date rows; `/api/earnings/<sym>` unverifiable while B-128 broke it (multibagger r011, income r011)
- status: done (r010, 04cd791)

### B-006 Economic calendar dates are one day late and times one hour late after DST ends
- kind: bug · severity: high
- reported by: macro r001, macro r010, income r010
- evidence: `/api/market-context` calendar puts NFP and Michigan on Saturdays, the Fed decision on Oct 29 (FOMC
  ends Oct 28) and Housing Starts on Oct 21 with actuals already in on Oct 20; Nasdaq's date bucket is a day
  ahead and `providers/macro.py::economic_events` stamps the query date. After Nov 1, ISM shows 11:00 and NFP
  09:30 ET (a fixed EDT offset) (rounds/001/investor-macro.md #1, #2)
- acceptance: event dates and `time_et` come from the row's GMT time converted to America/New_York for that
  date (or an equivalent shift), so NFP lands on Fri Nov 6 08:30, ISM 10:00 after DST ends, and the Fed
  decision on the FOMC end date; unit tests cover a pre-DST and a post-DST date and a no-weekend check
- r010: regressed after DST ended (11-01). `/api/market-context` puts NFP on Sat 11-07 07:30, ISM on Tue 11-03 09:00, claims on Fri 11-06 07:30. The raw Nasdaq feed now gives New York clock times (NFP "08:30") and Argus subtracts a fixed hour; `_nasdaq_days` treats Monday 11-02's lone OPEC row as its own day and every later day shifts by one (rounds/010/investor-macro.md #1, investor-income.md #1)
- acceptance (r010): after DST ends, every release lands on its real New York date and time: NFP Fri 11-06 08:30, ISM Manufacturing Mon 11-02 10:00, jobless claims Thursday 08:30; no event on a Saturday or Sunday; the time conversion uses America/New_York for the row's date (whatever offset the feed uses, determined from data or a robust rule, not a fixed −4 h); a sparse day (one row, e.g. OPEC) doesn't shift later days; tests with recorded/faked Nasdaq answers from before and after the DST change cover both
- r010 note: two weekend rows remain and are what Nasdaq lists: OPEC Meeting Sun 11-01 05:00 and a stray "Atlanta Fed GDPNow" Sat 10-31 20:00 (developer r010)
- r011: confirmed working: ISM Mon 10:00, JOLTS Tue 10:00, claims Thu 08:30, NFP Fri 11-06 08:30 (macro r011, income r011)
- status: done (r010, e0ac58c)


### B-116 The calendar's "Index" noise filter hides core PCE y/y, ECI and the GDP price index
- kind: bug · severity: high
- reported by: macro r009
- evidence: `NOISE = re.compile(r"\bIndex\b|n\.s\.a|Cleveland")` in `services/market_context.py` drops "Core PCE Price Index" (3.1% y/y), "PCE price index", "GDP Price Index" and "Employment Cost Index" from both `events` and `all_events`; what's left as "Core PCE Prices 2.50%" is the GDP report's QoQ annualized figure, so the page reports core inflation as 2.5% vs the Fed's 3.1% (rounds/009/investor-macro.md #2; related to B-091, B-094)
- acceptance: "Core PCE Price Index", "PCE Price Index", "Employment Cost Index" and "GDP Price Index" rows (any case) appear in `all_events`, and core PCE and ECI appear in the curated `events`; rows that are index levels or otherwise noise (e.g. "Cleveland…", n.s.a., level-only index rows like a house price index level) stay filtered; the GDP-report "Core PCE Prices"/"PCE Prices" rows are labeled as quarterly annualized (e.g. "(QoQ ann.)") so they can't be read as the monthly measure; tests with tonight's names
- r010: couldn't re-check (no PCE row in the window; the 10-30 ECI row hidden by B-126) (macro r010)
- status: done (r009, 79928cf)

### B-034 Economic calendar starts on the UTC date: after 8 pm ET that day's releases and actuals disappear
- kind: bug · severity: high
- reported by: macro r002, macro r003, macro r006, macro r008, macro r009, income r009
- evidence: at 22:15 ET 10-20, `calendar.all_events` starts 10-21 and the 10-20 housing prints are missing;
  `providers/macro.py::economic_events` uses `date.today()` on a UTC server (rounds/002/investor-macro.md #2)
- r003: still present at 22:13 ET 10-21 (EIA crude draw, 20y auction missing; macro r003 #4)
- r004: third round; 10-22 claims (194K vs 200K) and LEI missing at 22:12 ET; next week's claims row lost "previous" (macro r004 #2)
- r006: at 22:14 ET 10-26 the calendar starts on 10-27 (macro r006)
- acceptance: the economic calendar (`calendar.events` and `all_events` in `/api/market-context`, and the Markets page) starts on the America/New_York date, not the UTC date, so after 8 pm ET that day's releases (with any actuals) are still listed; any cache key that includes the date uses the same New York date; a test with a fixed clock at 22:15 ET (02:15 UTC next day) shows that day's events
- r008: at 22:13 ET on FOMC day (10-28) the calendar starts 10-29, so the statement, decision and press conference rows vanish; the decision appears only in ETF headlines (macro r008 #1)
- r009: reopened. The r008 fix (New York date) works in a fresh call but not in the running server: at 22:14–22:16 ET 10-29 the calendar starts 10-30 and PCE/GDP/claims with actuals are gone. Nasdaq's per-date answers shift within minutes (at 02:15 UTC `date=10-29` and `10-30` both returned the 10-29 rows; at 02:21 the PCE/GDP rows came from no query); `_nasdaq_days` infers each answer's day from its neighbours, so a flip drops or misdates a whole day, and the bad result is cached 6 h under `econ:21:<date>` (rounds/009/investor-macro.md #1, investor-income.md #1)
- acceptance (r009): rows already seen are kept: each fetched release row is stored by (release date, time, name) and new fetches merge into the store (a later actual fills in, a row missing from a later fetch is not deleted), so the calendar for today and yesterday (New York) always shows every row Argus has seen; an answer with no rows for today's New York date on a weekday is cached only briefly (≤10 min), not 6 h; tests: (a) a fetch with today's rows followed by a fetch where Nasdaq's mapping flips and today's rows are missing still returns today's rows with actuals, (b) the empty-today answer isn't held for 6 h
- status: done (r009, 5a9da29)

### B-013 Upcoming dividends disagree across Dividends, Coming up, the brief and events
- kind: bug · severity: medium
- reported by: income r001, income r003, macro r005, income r005, macro r006, income r006
- evidence: Dividends projects ex-dates in the next 14 days but Coming up and `/api/brief` show none; events
  lists an ABBV pay the position isn't entitled to; estimated ex-dates on weekends; JPM/ABBV next ex-date null
  because it falls in 2027 (rounds/001/investor-income.md #4). r002: Dividends estimates PG ex-date Sat 10-24
  while events have the announced Fri 10-23; Coming up shows a JPM pay (Sat 10-31) for a position bought after
  the ex-date (rounds/002/investor-income.md #4)
- reported by (again): income r002
- r003: KO estimated ex-date ~12-15 though the announced ex-date is 12-01 (12-15 is the pay date); PG still Sat 10-24 vs announced 10-23; Coming up still lists the unentitled JPM pay (rounds/003/investor-income.md #4). See also B-054 (VTIP December not projected)
- r004: PG "~Oct 24" (Dividends) vs "Fri Oct 23" (Coming up) on the same page; events still lists the unentitled ABBV 11-16 pay (income r004 #8)
- r005: SGOV/IEF estimated ex-dates Sun 11-01, NEE ~Nov 28 (Sat) vs Fri 11-27 on /t/NEE, KO ~Dec 15 vs Dec 1; Coming up and the brief still list the unentitled JPM 10-31 pay as held (macro r005 #3, income r005 #3)
- r006: sixth sighting. Coming up, `/api/brief` and now /t/JPM list the JPM 10-31 pay as held though every share was bought after the 10-06 ex-date; Coming up and the brief omit the Dividends page's estimated 11-01 ex-dates for BND, VCIT, VGIT, SCHP (loop-income, $131.93) and SGOV, IEF (loop-macro); 11-01 is a Sunday; NEE ~11-28 (Sat) (income r006 #3, macro r006 #6)
- acceptance: this round's slice: (1) a dividend pay event counts as held for a portfolio (Coming up, the brief's `dividends_upcoming`, the stock page's Events card) only if the portfolio held shares on that dividend's ex-date; (2) Coming up and the brief include the estimated ex-dates the Dividends projection puts inside their window, marked as estimates, from the same projection code; (3) an estimated ex-date that falls on a weekend or US market holiday moves to the next business day, the same on Dividends, Coming up and the brief; tests cover each. KO's ex-vs-pay estimate and VTIP (B-054) stay open if not fixed by this
- r011: on an ex-day (SGOV, IEF 11-02) the brief's `dividends_upcoming` is empty and nothing anywhere says the holdings went ex; suggest `dividends_recent` (macro r011 #4)
- status: done (r006, f76fbf4); remaining facets moved to B-093

### B-046 After-hours P&L counts shares bought after the close as a gain
- kind: bug · severity: high
- reported by: multibagger r002, income r006, multibagger r006
- evidence: header +$346.88 vs a real after-hours change of +$103.47
- r004: IEF bought after the close shows day P&L −$3.85 and after-hours +$3.85; brief lists it as a top gainer; 10-22 TWR moved 0.191% → 0.184% (macro r004 #5)
- r006: post-close buys at 22:15 ET: HD bought at 317.00 and marked at the 319.38 close adds +$2.38 to "last session" Day P&L and moves gain/TWR (income r006 #4); 25 RMBS bought at the close price changed the header Day % +0.92% → +0.90%, TWR −1.358% → −1.379%, and the brief's RMBS move +5.45% → +4.28% (multibagger r006 #3)
- acceptance: a transaction timestamped after the regular-session close of its New York trading day is next-session money: it doesn't change that session's Day P&L or Day % (header, dashboard, holdings, brief), nor that session's performance-series return or TWR (the flow counts at the start of the next session); its change from fill price to the last price shows only in after-hours P&L; the brief's movers report the stock's own session change for a position not bought during that session; tests cover an after-close buy at the close price and at a different post-market price
- r011: still holds: KRYS after-hours P&L −$29.70 = 33 × (−0.90) leaves out the 7 shares bought after the close (multibagger r011)
- status: done (r006, 0cdd051)

### B-085 Stock page returns 500s on first open: /api/profile and /api/holdings race to insert the same company_profile row
- kind: bug · severity: medium
- reported by: income r006
- evidence: /t/JPM first load: `GET /api/profile/JPM 500` and `GET /api/holdings/JPM 500` with `sqlite3.IntegrityError: UNIQUE constraint failed: company_profile.symbol`; both call `company_profile()` concurrently; works on reload (rounds/006/investor-income.md #1)
- acceptance: opening a stock page whose company profile is missing or stale never returns a 500: concurrent first requests to `/api/profile/<sym>` and `/api/holdings/<sym>` both succeed and leave one `company_profile` row (write it as an upsert or serialize the fetch per symbol); other cache tables written on a read path the same way get the same treatment; a test reproduces the race (two writers for a missing row) and passes
- status: done (r006, 7a9d693)

### B-074 Ex-dividend days don't reconcile: dividends are counted nowhere unless entered by hand
- kind: bug · severity: high
- reported by: income r005
- evidence: PG ex 10-23 ($1.089 × 31 = $33.76): Day P&L −$593.74 (adjusted prev close 164.501) but the performance series fell $627.50 (unadjusted 165.59); `totals.dividends` 0, TWR, drawdown and excess vs SPY treat every ex-date as a loss; only manual `DIVIDEND` transactions count (rounds/005/investor-income.md #1)
- acceptance: dividends a position held through its ex-date (from Argus's own payment history) are accrued automatically, unless a `DIVIDEND` transaction already records that payment (no double counting); they count as income in the performance series (so the ex-date day's change equals Day P&L), in TWR/gain and in `totals.dividends`, labeled as accrued/estimated where shown; tests cover accrual, a position bought after the ex-date (no accrual) and a manual DIVIDEND overriding the accrual
- r006: confirmed: loop-income's 10-26 value change equals Day P&L (income r006)
- status: done (r005, 2ad121f)

### B-068 Sharpe ratio reported from 3 sessions (18.3, 7.13); two volatility figures for one portfolio
- kind: bug · severity: medium
- reported by: macro r004, income r004, income r005, macro r005
- evidence: `/performance` Sharpe 18.3 (loop-macro) and 7.13 (loop-income) while CAGR is hidden for short histories; Dashboard volatility 17.3% vs Analysis 7.5% (rounds/004/investor-income.md #4, investor-macro.md #8)
- r005: Dashboard volatility 16.7% / Sharpe 3.17 from 4 sessions next to Analysis 7.5%; macro Sharpe 0.38 from 4 sessions, vol 1.98% vs 6.12% (income r005 #6, macro r005 #9)
- acceptance: volatility and Sharpe in `/performance` (and the Dashboard card) are null with a reason (e.g. "needs 20 sessions") when the series is shorter than 20 sessions; when shown, the label says what window they cover so they can't be mistaken for Analysis's 1-year risk figure; tests cover the short-series case
- r006: confirmed working (macro, income, multibagger r006)
- status: done (r005, 79aa805)

### B-025 Day % and Day P&L use different bases for positions bought today; brief "losers" include gainers
- kind: bug · severity: low
- reported by: multibagger r001, income r001, macro r003, macro r005, multibagger r005
- evidence: LOAR Day % +1.70% vs Day P&L +$18.27 (0.17% since buy); brief `top_losers` lists VGIT +0.11%
- r003: brief top losers include VTIP 0.00% and SGOV +0.01% (macro r003 #9)
- r004: brief losers list SGOV 0.00% (macro r004 #7)
- r005: brief top_gainers includes IEF −0.16% (macro r005 #7); also seen by multibagger r005
- acceptance: the brief's top_gainers contain only positions with change_pct > 0 and top_losers only < 0 (empty lists allowed); Day % and Day P&L for a position bought today use the same base (the fill price, not the prior close) so they agree in sign; tests cover both
- r006: mover lists confirmed (macro, income, multibagger r006); same-session Day % not checkable with the market closed
- r037 (note, not reopened): after a same-session buy the Dashboard headline reads "−$0.09 (−0.00%)" while holdings held all session made +$6.42; each figure follows its rule, but the trader suggests splitting held-all-session P&L from today's buys (rounds/037/trader.md #6)
- status: done (r005, cb40ff3)

### B-056 Statements silently stop when SEC's XBRL feed lacks the latest 10-Q (RMBS ends at Q1 2026)
- kind: bug · severity: high
- reported by: multibagger r003, income r004
- evidence: RMBS Q2 10-Q filed 07-28 isn't in company facts; no gap flag, while Finnhub's +20.4% sits next to SEC's
  +8.1% on the same page (rounds/003/investor-multibagger.md #2)
- r004: KO and NEE statements also stop at Q1 2026 although SEC has KO's Q2 10-Q (filed 07-29) and NEE's Q2/Q3; KO's "SEC" FCF TTM 12.56B is a quarter stale with no period shown (rounds/004/investor-income.md #2)
- acceptance: first find why KO/NEE/RMBS stop at Q1 2026 (missing from company facts, a tag or dedup/form filter in Argus, a stale cache); if Argus drops quarters that SEC serves, fix it so KO and NEE show their Q2 2026 (and NEE Q3) rows; whatever the cause, statements/fundamentals expose the latest period end, and when the latest quarter is more than ~135 days old the API flags it (e.g. `stale_since`/`latest_period`) and the stock page says so next to the SEC figures and FCF TTM states the quarters it covers; tests cover the fix and the flag
- note: SEC's companyfacts feed itself ends at Q1 2026 for KO/NEE/RMBS though the 10-Qs (with XBRL) are filed; Argus drops nothing. Now flagged: `latest_period`, `stale` (>135 days), FCF TTM quarters shown; filling the rows is B-073 (developer r004)
- status: done (r004, eba0140)

### B-048 Analyst consensus "None" when every analyst rates buy; headline rating contradicts the counts beside it
- kind: bug · severity: high
- reported by: multibagger r002, multibagger r003, multibagger r004
- r003: INOD still "none" with 4 buys; GRND now "buy" only because the provider sends a rating (multibagger r003)
- r004: raised to high. The headline rating/mean come from Yahoo while counts and "Ratings by month" bars come from Finnhub: KRYS "Strong Buy 1.25" with 1 strong buy of 12; /t/LIF "Strong Buy · 9 analysts" above bars of 8 buy · 2 hold (rounds/004/investor-multibagger.md #1)
- acceptance: a stock page's analyst consensus label, mean and analyst count come from one source and agree with the buy/hold/sell counts shown beside them (when counts exist, the label and count are derived from them, or the label/mean are shown with their own source and count); a name whose analysts are all buys (INOD 4 buys) shows "Buy"/"Strong buy", never "None"; unit tests cover all-buy counts and a Yahoo-vs-Finnhub mismatch
- note: both feeds were Yahoo (headline key/mean vs monthly counts); label, mean and count now come from the counts, Yahoo headline only as a labeled fallback; target count shown separately (developer r004)
- status: done (r004, 5ec782e)

### B-015 Research valuation bands come back with current: null on first open, and that result is cached
- kind: bug · severity: high
- reported by: multibagger r001, still present r002 (INOD, BCRX), multibagger r003
- evidence: first `/api/research/LOAR` with cold fundamentals → bands `current: null`; stays until `?refresh=true`
- r003: worse — 7 of 8 names researched cold had empty bands and reported growth; for BELFA and BCRX even the first `?refresh=true` returned nulls (BCRX `psTTM current: null` while `/api/fundamentals/BCRX` has `ps_ttm 2.1204`); only a second refresh filled them (rounds/003/investor-multibagger.md #1)
- acceptance: the first `/api/research/<sym>` call (cold caches) returns valuation bands with `current` filled and reported growth filled whenever fundamentals and statements are available (e.g. by awaiting/fetching the fundamentals the bands need instead of using a cold cache), and a result with missing inputs isn't cached as final; a test simulating a cold fundamentals cache covers it
- note: BLLN's empty bands are a separate cause (too few Finnhub ratio-history points; developer r003)
- status: done (r003, 18613fa)

### B-058 Fiscal-Q4 diluted EPS is null in quarterly statements
- kind: bug · severity: medium
- reported by: multibagger r003, income r003
- evidence: `eps_diluted` null for the fiscal-year-end quarter at LOAR, RMBS, GRND, TOST, PODD, KRYS, ESE, KO, JNJ, PG,
  MSFT, HD while net income is filled; `sec_edgar.py:55` marks EPS `additive=False` so Q4 isn't derived
  (rounds/003/investor-multibagger.md #4, investor-income.md #1)
- acceptance: quarterly statements derive fiscal-Q4 diluted EPS when it isn't reported (full-year EPS − the three reported quarters' EPS, or Q4 net income ÷ Q4 diluted shares when the share count is tagged) and mark it derived, so KO, MSFT, LOAR and RMBS have no null EPS in their fiscal-Q4 rows; reported values are unchanged; a unit test with a company-facts fixture covers it
- note: derived values carry `eps_diluted_derived`; can be a cent off when shares move in-year (developer r003)
- status: done (r003, 10a3bb7)

### B-040 Fundamentals `fcf_ttm` is Yahoo's levered FCF: MSFT $16.5B vs $67.0B from SEC quarters
- kind: bug · severity: high
- reported by: income r002, income r003
- evidence: KO $5.2B vs $12.6B; dividends look unfunded (rounds/002/investor-income.md #1)
- r003: still present — KO 5.22B vs 12.56B SEC; MSFT unchanged; NEE −17.77B (income r003 #5)
- acceptance: `fcf_ttm` (fundamentals, stock page "Free cash flow (TTM)" and anything that uses it) is operating cash flow − capex over the last four SEC quarters when Argus has them (falling back to the provider's figure only when SEC data is missing, labeled by source), so MSFT and KO match the sums of the SEC table on the same page; a unit test covers the SEC path and the fallback
- note: NEE still falls back to Yahoo (its capex uses custom tags, so the SEC table has no FCF; developer r003)
- status: done (r003, 8eb7b29)

### B-033 A portfolio's brief lists other portfolios' (and watchlists') earnings, dividends, alerts and theses
- kind: bug · severity: medium
- reported by: macro r002, income r002
- evidence: `argus brief loop-macro --json` (10 ETFs) has earnings for PEGA, VICR, NEE/PG/RMBS (`held: true`), KO,
  USLM and a PG ex-dividend, while `/api/events?portfolio=loop-macro` is empty; the loop-income brief marks RMBS
  (a loop-growth holding) `held: true` and lists already-reported PEGA/VICR as upcoming. `app.py::daily_brief`
  calls `upcoming_events(days_ahead=7, days_back=3)` without the portfolio; alerts and theses aren't scoped
  (rounds/002/investor-macro.md #1, investor-income.md #2)
- acceptance: the brief for portfolio P lists earnings and dividends only for P's holdings (plus, if kept, watchlist
  names marked `held: false`), `held` means held in P, and alerts/theses are limited to P's symbols; events that
  have already happened aren't listed as upcoming; a test with two portfolios covers it
- status: done (r002, 8bb750b)

### B-008 Statements miss revenue tagged RevenueFromContractWithCustomerIncludingAssessedTax (RMBS)
- kind: bug · severity: high
- reported by: multibagger r001, multibagger r002
- evidence: `/api/financials/RMBS` revenue null for all 8 quarters, so research growth and margins are null;
  the screener's REVENUE list includes the tag, `backend/argus/providers/sec_edgar.py:45` doesn't. r002: BCRX and
  BANR too (BCRX statements have no revenue while the screener shows $874.8M)
- acceptance: statements (`/api/financials`) read revenue from `RevenueFromContractWithCustomerIncludingAssessedTax`
  when the other revenue tags have no value for a period, so RMBS and BCRX quarters have revenue and research
  growth/margins are filled; the statement and screener revenue tag lists can't drift apart (shared list or a test
  that checks they match); a unit test with a company-facts fixture using only that tag covers it
- status: done (r002, 1d4ad3f)

### B-010 TIPS ETF income understated: run rate uses one lumpy monthly payment × 12
- kind: bug · severity: high
- reported by: income r001, income r002
- evidence: SCHP `rate 0.672` vs `trailing_12m 1.258`, `irregular: false`; forward income ~$115/yr too low
  (rounds/001/investor-income.md #1); unchanged r002
- acceptance: a monthly payer whose payments vary a lot over the last 12 months (like a TIPS ETF) gets a run
  rate based on the trailing 12 months (or is flagged irregular and uses trailing), so SCHP's annual rate is close
  to its `trailing_12m`; steady payers (e.g. BND, O) keep their current run rate; unit tests cover a lumpy monthly
  payer and a steady one
- status: done (r002, bd921a1)

### B-005 Screener annual figures can be 1000x too small (LOAR P/E 81,740, ESTC earnings growth +99,900%)
- kind: bug · severity: high
- reported by: multibagger r001
- evidence: `POST /api/screener` gives LOAR `net_income: 72146` (company facts: $72.1M), `pe: 81740`; ESTC
  `net_income_prev: 367766` (its FY2026 income ÷ 1000; the prior year was really a loss) → +99,900%. Screens with
  P/E or ROE bounds silently drop these names (rounds/001/investor-multibagger.md #1)
- acceptance: a frame value implausibly small for the company (scaled ~1000x vs revenue / other values) is
  rejected (null) or corrected in the screener's row build, so LOAR's P/E and ESTC's earnings growth aren't
  absurd; a unit test with a ÷1000 frame value covers it; no change to correct rows
- status: done (r001, f459917)

### B-007 Performance summary says gain 0 / net invested 0 on a portfolio's first day
- kind: bug · severity: medium
- reported by: macro r001, income r001
- evidence: `/api/portfolios/loop-macro/performance` → `net_invested: 0, gain: 0.0` with `flow_in: 98757.78`
  in the series, while the portfolio shows unrealized −$15.19; dashboard shows "Unrealized P&L −$75" over
  "Gain $0" for loop-income (rounds/001/investor-macro.md, investor-income.md #10)
- acceptance: when the range starts on (or before) the first flow, the start value is taken before that day's
  flows, so day-one `net_invested` equals the cost, `gain` equals value − net invested (matching unrealized P&L)
  and TWR is consistent; a unit test covers a one-day-old portfolio
- status: done (r001, 5ff1aad)


### B-268 Q4 2025 earnings row shows Q1 2026's result for late-February reporters (LNG, UTHR, VST, SRE, EOG, CEG)
- kind: bug · severity: high
- reported by: trader r045
- evidence: `/api/earnings/LNG` row 2025-12-31 shows EPS −16.75 vs 4.23, "miss −495.9%"; the stored Finnhub result labelled Q4 2025 is 10.68 vs 3.94, a beat. Verdict also reversed for UTHR, VST and SRE. `_pair_results` (`backend/argus/services/earnings.py`) pairs by smallest distance and allows a period end up to 45 days after the report: 03-31 is 33 days after 02-26 but 37 before 05-07 (rounds/045/trader.md #1)
- acceptance: each of the six shows its own Q4 2025 result and its Q1 2026 result on the Q1 2026 row; a period end after the report is used only when no fitting one before it exists or the labels support it; NVDA, INTU and CRM (fiscal years whose Finnhub period falls after the report) keep their correct pairs; tests cover the LNG and NVDA shapes; compare the output before and after for about 30 symbols and explain every changed row
- note: results are placed by SEC's fiscal quarter end, so a period end after the report is accepted when that supports it (needed for NVDA), not only when no earlier one fits. 7 of 50 symbols changed (the six and SE). Filers without SEC quarters still pair by distance: B-273
- status: done (r045, 70b6cd5)

### B-269 An earnings beat compares GAAP EPS with an estimate on another basis and calls it "adjusted" (LNG +31.2%, +377.3%)
- kind: bug · severity: medium
- reported by: trader r045 (related: B-119, B-131)
- evidence: `/api/earnings/LNG` Q3 2026: 5.65 vs 4.31, `eps_basis: "adjusted"`, beat; SEC diluted EPS is 5.65, and Yahoo's row for the report is 3.62 vs 4.73 (−23.3%). Q2 2026: 14.65 (SEC 14.65) vs 3.07, "Beat +377.3%"; Yahoo 3.02 vs 3.15. That the estimate excludes the GAAP items is inferred from the gaps. The trader used this beat as a reason to buy (rounds/045/trader.md #2)
- acceptance: when Finnhub's actual equals the SEC diluted EPS for the quarter and Yahoo has a materially different actual for the same report, the row uses Yahoo's actual and estimate as a pair with a truthful basis label; a company whose adjusted EPS simply equals GAAP keeps its verdict; the verdict agrees on the stock page, brief and watchlist wherever they show it; tests for LNG's shape, the unaffected shape and no Yahoo row; list which of about 30 symbols change
- note: REITs (SIC 6798) keep the GAAP pair, an addition to the acceptance. In 72 symbols, figures changed for LNG, TRGP, HPQ, TMUS, WMB, TOST and HRMY; Yahoo's numbers were checked against company releases only for HPQ and WMB (TMUS roughly)
- status: done (r045, cc77e43)

### B-270 Screener has no TTM revenue for companies whose statements are current (COST, KR), so TTM filters drop them
- kind: bug · severity: medium
- reported by: trader r045 (related: B-073, B-177, B-180, B-267)
- evidence: 59 of 500 companies at or above $10B have `revenue_ttm: null`; many are filers SEC's data lacks (B-073), but `/api/financials` has COST to 2026-11-22 and KR to 2026-11-07 (rounds/045/trader.md #4)
- acceptance: the root cause for COST and KR is found and fixed; their screener TTM revenue matches the stock page's; no company gets a TTM mixing overlapping or missing weeks (12/16/17-week and 53-week years); report how many of the 59 are filled and why the rest aren't; no other company's TTM changes unless explained; tests for the COST and KR shapes
- note: frames hold one fact per company per calendar quarter, so two fiscal quarters nearest the same one leave a hole. 8 of the 59 filled (COST, KR, AZO, URI, ED, EIX, ALNY, DOW); 24 are B-073, 19 have no quarter in the screener, 7 no usable year, 1 (FERG) changed fiscal year
- status: done (r045, 3a1b991)

### B-286 Compare's chart and table disagree for the same period (META 3M +3.0% vs −5.2%)
- kind: bug · severity: high
- reported by: trader r047
- evidence: on `/compare`, META 1M is +17.2% in the chart and +24.9% in the table, SPY 1M +1.6% vs +3.0%, META 1Y +11.1% vs +10.4%; YTD and 5Y agree. `compare_history` (`backend/argus/app.py`) counts 31/92/366 days back from today, `/api/returns` counts calendar months back from the last session (rounds/047/trader.md #1)
- acceptance: for every period Compare offers, the chart's end value equals the table's return for each symbol (to rounding), including on weekends and holidays, because both take the base date from one definition; other callers of `compare_history` still work, and a symbol listed after the base date behaves as before; tests cover a weekend and a normal weekday, with `now` faked; live check with SPY, META, LNG, TMUS and INTU
- status: done (r047, 58effad)

### B-287 VIX shows 0.00% on a session when it fell 5.5%: the quote's previous close is the same session's close
- kind: bug · severity: high
- reported by: trader r047 (related: B-066, B-210, B-238)
- evidence: `/api/market-context` and the brief give ^VIX 14.82, change 0.0; `/api/history/^VIX` has 15.68 on 12-23 and 14.82 on 12-24. The quote's `prev_close` is 14.82 and `with_quote` writes it over the 12-23 bar, so the sparkline ends 17.35, 14.82, 14.82 (rounds/047/trader.md #2)
- acceptance: ^VIX reads 14.82, about −0.86 (−5.5%), on Markets and in the brief while the 12-24 session is the latest, and its sparkline includes 15.68; a quote previous close that is really the quoted session's own close never replaces the prior session's settled bar; the B-066 and B-210 cases, a truly unchanged day, and the futures/FX/crypto anchoring keep working; fear & greed's VIX part agrees; check whether other surfaces that show ^VIX's change (quotes, stock page) have the same fault and fix them if the same rule applies, or report it; compare every gauge and sector before and after and explain each change; a test reproduces the 12-24 shape
- note: when the quoted session has closed and the quote's previous close equals its price, a differing prior bar stands, unless that bar repeats the one before it (may be carried forward). Quotes and the ^VIX stock page are fixed too, for indexes, from stored bars. Follow-up: B-293
- status: done (r047, 3af4432)

### B-282 About 70 companies lose P/B, ROE and debt/equity, and their stale tag, when their latest quarter leaves the screener's four-quarter window (NEE, PLD, SO, DUK, AEP, D, EXC on 1 January)
- kind: bug · severity: medium
- reported by: programmer r046 (follow-up to B-279; related: B-073), trader r047
- evidence: in a build simulated for 2027-01-04, companies whose latest quarter in SEC's frames is Q1 2026 have no balance-sheet ratios and no `quarter_stale`, as no quarter is left to call stale. The code before B-279 does the same, and it recurs every quarter. Best fixed before the first build of January
- r047: the trader asks for it before 1 January
- acceptance: in a build simulated for 2027-01-04 on current SEC data, companies whose latest quarter is Q1 2026 (NEE, PLD, SO, DUK, AEP, D, EXC) keep their balance-sheet ratios from their latest balance sheet and are tagged `quarter_stale`; a company with no quarter within a sensible limit gets no ratios rather than very old ones (state the limit and why); no TTM is built from stale or missing quarters; today's build changes only where explained (list the changed rows); a test covers the window rolling past a company's latest quarter; SEC requests per build stay about the same
- note: a company with nothing in the four-quarter window keeps its balance sheet from the newer of the two quarters before, up to 465 days after its date (the B-279 limit), tagged stale and without a TTM. Simulated 2027-01-04: 484 of 5,323 rows changed, 413 gained P/B, none lost a ratio. Today: 421 of 5,319 rows, mostly foreign annual reporters (PDD, NTES, C, SE) that had lost their ratios in October. 14 more SEC frames per build. SO, PPL and UE have no P/B or ROE for another reason: B-295
- r051: confirmed in 2027: NEE 3.12, PLD 2.32, DUK 1.82, tagged stale
- status: done (r047, 940e23f)

### B-296 A failed Yahoo company-data request is kept as a real answer: NVDA and PEP had no analyst data and no error
- kind: bug · severity: high
- reported by: trader r048 (follows B-276; related: B-244, B-285)
- evidence: `/api/research/NVDA` and `/PEP` had `estimates.trend` null, no analyst count, target or institutions, with `errors: {}`, `partial: false`; `?refresh=true` fixed both. Suspected cause, reproduced offline only: when the request fails yfinance returns `{'trailingPegRatio': None}`, `get_info` in `providers/yahoo.py` accepts it for up to 6 hours, and `analyst_gaps` and `_build_research` then see no gap (rounds/048/trader.md #1)
- acceptance: an `info` answer that is only a stub isn't cached and counts as a failed request everywhere `get_info` is used; research names the gap in `errors` with `partial` true and isn't cached for the full hour; the next request asks Yahoo again; genuine answers for companies, funds and uncovered symbols are cached and shown as before; tests cover the stub, recovery and a genuine sparse answer
- status: done (r048, 034218a)

### B-288 ETF P/B from Yahoo is wrong (SPY 1.72) and Compare highlights it as the best
- kind: bug · severity: medium
- reported by: trader r047
- evidence: `/api/fundamentals/SPY` `pb` 1.72, IVV 1.72, QQQ 1.90; VOO and XLK have none. The 415 companies with a positive P/B among the screener's 500 largest combine to about 5.0. Suggested: hide P/B for ETFs and leave them out of the highlight (rounds/047/trader.md #5)
- acceptance: a fund's P/B that Yahoo reports wrongly is no longer shown as fact or highlighted as best in Compare, on any surface (stock page, Compare, fundamentals API, CLI, MCP) from one definition; use a correct figure if a provider Argus already has gives one, otherwise leave it blank; companies' P/B is unchanged; tests cover a fund and a company
- r049: confirmed: SPY 4.89, QQQ 7.51, VTV 3.07
- status: done (r048, 82bf583)

### B-249 Market news is half off-topic; the session's market wrap is missing
- kind: ux · severity: medium
- reported by: trader r039, trader r040 (follows B-245), trader r041, trader r042, trader r043, trader r047, trader r048
- evidence: `/api/market-news` 10 items, only 4 about markets (S&P lowest close since April, oil 4-month low, oil and the Fed, UNH outlook); the rest were G20, Starbucks CEO, a founders' story, Iraq, a Seoul taxi, Pakistan; the brief's top 5 held one market item; "Dow Dives 786 Points… Stock Market Today" reached Argus only as a META headline (rounds/039/trader.md #1)
- acceptance: market news keeps items that bear on markets (stocks, indexes, Fed/rates, inflation/jobs data, oil/commodities, earnings, sectors, government/fiscal) and drops general-interest ones, using a keyword/source filter on headline and summary; it may also take market-wrap headlines ("Stock Market Today", "Dow", "S&P 500", "Nasdaq") from holdings' company news; the brief's `market_news` uses the filtered list; when filtering leaves nothing, the list is empty rather than unfiltered; tests cover keep/drop on sample headlines and wrap pickup
- r040 (partly fixed): ~3 of 10 items still off topic (holiday "guilt traps", Dr. Oz ethics, a Carlsberg India IPO); the brief's top 5 is picked by recency, so it showed Cramer items and Dr. Oz but none of the oil/Hormuz tanker-attack news on a day oil rose 3% with LNG held (rounds/040/trader.md #2)
- acceptance (r040): the filter also drops lifestyle/personal-finance, celebrity/politics-ethics and non-US-listing items that name no market term; the brief's top 5 is ranked by relevance (market-moving terms such as oil, Fed, rates, index moves, and names of held symbols/sectors score higher) before recency; tests cover the three r040 off-topic headlines being dropped and an oil headline outranking a newer Cramer item
- r041 (partly fixed): `/api/market-news` is on topic now, but the brief's top 5 was four copies of one oil/Iran tanker story plus the previous evening's futures wrap (12-17 00:34 UTC, no longer in `/api/market-news`); the day's +3.2% rally wrap ("stocks soared") and Micron's results were in the list but not in the brief (rounds/041/trader.md #1)
- acceptance (r041): the brief's top 5 holds at most two items on one topic (items sharing key terms such as oil/tanker/Iran count as one topic); rally/sell-off wraps ("stocks soared", "rally", "sell-off", "stocks fall") get the index-move score; the brief only takes items that are in the current `/api/market-news` list and newer than the previous session's close; tests reproduce the r041 list (4 oil items + a wrap + Micron) and assert ≤2 oil items, the wrap and Micron included
- r042: reopened. `/api/market-news` had 10 items, all weekend (12-19/12-20), none from the 12-18 session; the brief picked a Beirut rally and a Ukraine refinery strike over the tariff-refund ruling, CNBC's weekly wrap and the week-ahead preview; grouping itself was fine (rounds/042/trader.md #3)
- r043: confirmed on a weekday: all 10 `/api/market-news` items from the 12-21 session including the wraps; minor: the brief's fifth pick was a prediction-market bill over the "Stocks close higher" wrap (rounds/043/trader.md)
- r047: reopened. On a holiday weekend the brief's four items were Russian oil plants, a week-ahead preview, UAE markets and a Chilean copper mine; `/api/market-news?limit=30` also held the 12-24 wrap ("Wall Street ends higher on Christmas Eve…") and the chip export bill, neither picked nor in Markets' newest 10; "Deadly Taiz market strike" was kept (rounds/047/trader.md #3)
- r048: an ordinary Monday after the close: the brief had an "at the Opening Bell" preview, a "things to watch Monday" list and later "US Stocks Fall In Morning Trade", but never Reuters' after-close wrap ("World stocks under pressure, dollar gains…", 21:58 UTC), which `/api/market-news` held throughout (rounds/048/trader.md #2)
- acceptance (r048): once a session has closed, a wrap published after its close is in the brief's list when `/api/market-news` has one, and outranks previews and intraday items of that session ("opening bell", "to watch", "morning trade", "futures"); on a weekend or holiday the last session's wrap still qualifies (r047 case); before and during a session, previews and intraday items still show; the two-per-topic limit still holds; tests reproduce the r047 and r048 lists
- r049: confirmed on a weekday: a 12-29 wrap leads the brief, no previews or morning items. The holiday-weekend case is still to be checked. Follow-up: B-303
- r050: confirmed again on a weekday (a 12-30 wrap leads). The New Year weekend case is still open
- status: done (r048, de8df59)

### B-309 A screener build can lose the 400 largest companies' prices and still count as fresh, so breadth and screens are wrong with no warning
- kind: bug · severity: high
- reported by: trader r050 (related: B-298, B-272)
- evidence: after the 02:25 UTC build AAPL, MSFT, NVDA, AMZN and META had `price: null`; rows 0 to 399, the first four batches, had none. `last_error: null`, `prices_stale: false`, breadth `errors: {}`. Above the 50-day average read 41.2% instead of 48.6%, fear & greed 46.2 instead of 49.0, the trader's screen 20 matches instead of 32. A manual rebuild fixed it. `market_caps` in `providers/yahoo.py` drops failed batches (logged at info), and `refresh_prices` saves the result as fresh for 4 hours (rounds/050/trader.md #1)
- acceptance: failed quote batches are retried after the others finish; if some still fail, the affected companies keep their previous price where there is one, the screener says how many have no current price, and the result isn't treated as fresh for 4 hours but retried soon; breadth and fear & greed never present a figure as the 500 largest when a material share of the large companies has no price: they give an error or say so; the batch failure's reason is logged at warning; a single failed batch no longer costs breadth all five (B-298); a build with no failures gives the same rows and numbers as before; tests cover first-batches-fail-then-recover, batches that keep failing with and without previous prices, and breadth with large companies missing
- note: also covers B-298 (one failed batch) and B-272. If Yahoo refuses every batch (its crumb request is rate limited), breadth still gives an error until that clears. Lost prices are fetched again after 5 minutes; that recovery is covered by tests, not seen live
- r051: confirmed on a clean build (no price missing, breadth counts 500); the retry itself has not been seen live
- status: done (r050, 50dcdec)

### B-310 Fundamentals keep a failed Yahoo answer for up to a day, and say there is no next-year estimate while Research has it (META, LNG)
- kind: bug · severity: medium
- reported by: trader r050 (follow-up to B-296 and B-255; related: B-285)
- evidence: 02:12:37 UTC `/api/fundamentals/META` had `pe_forward` and `eps_forward` null with "Yahoo returned no next-year EPS estimate", while `/api/research/META` had 33.69 just before; still so a minute later, and `?refresh=true` fixed it (forward P/E 20.9). LNG kept "yahoo: returned no data for LNG" from 02:12:38 to at least 02:28 (rounds/050/trader.md #2)
- acceptance: a stored fundamentals row that has a provider error is asked for again after a short wait (a minute or two) instead of being kept for the normal lifetime, without a retry storm when Yahoo stays down and with provider limits respected; when the next-year estimate request fails but Argus already holds a current one from Research, that one is used and its source noted; the error disappears once the data is there; good rows keep their normal lifetime; "no estimate" is only said when the provider answered with none; tests cover failure then recovery, repeated failure, the Research fallback and a genuinely uncovered symbol
- note: a row with a failed source is asked for again on its next read after 2 minutes, then 4, 8 and so on up to 60. The fallback estimate is at most 6 hours old and its source reads `estimates`, the same as the normal one. Follow-up: B-314
- r051: no failure seen; forward P/E of all five stocks matches Research
- status: done (r050, 037aa68)

### B-311 After a stock split, price alerts set before it fire falsely (META's 560 exit alert after a 2-for-1)
- kind: bug · severity: medium
- reported by: trader r050 (split off from B-243)
- evidence: `check('price_below', 560, ...)` at 352.60, META's price halved, returns fired. Headlines say META splits 2-for-1 in January, and the trader holds it with an exit alert at 560 (rounds/050/trader.md, META section and #4)
- acceptance: when Argus knows of a split dated after a price-level alert was set, the alert is judged on the current share basis (560 becomes 280 after a 2-for-1), and the alert list, its message and the API say the level was adjusted and by what split; the stored threshold isn't silently overwritten and the adjustment is never applied twice; a split seen only in the quote (Yahoo hasn't reported it yet) doesn't fire the alert falsely: it is held and says why; alerts set after the split, percentage alerts and symbols without splits behave as before; cost-based alerts are checked and either correct or reported; reverse splits work; tests cover each case; no records of the account bot0 are changed
- note: the level is worked out on each check from the threshold as set and the splits dated after the alert; the stored threshold stays. A split seen only in the quote holds the alert until Yahoo's history reports it, so a real fall in that window doesn't fire either. An actual split day hasn't been seen: if Yahoo's previous close stays on the old basis and its history lacks the split, a false firing is still possible. Follow-up: B-315
- status: done (r050, 6b33b4d)

### B-298 Breadth fails for about a minute right after the screener build: one failed quote batch loses all five
- kind: bug · severity: low
- reported by: trader r048, trader r050
- evidence: 02:25:49 to 02:26:29 UTC every `/api/market-context` gave `breadth: "yahoo quote batch: unexpected answer (no 'quoteResponse')"`; all 500 were back by 02:26:50. `_quote_rows` tries each batch twice, 0.5 s apart (rounds/048/trader.md #5)
- r049: did not recur in nine calls right after the build
- r050: came back once, 02:28:06 UTC, and cleared within 7 seconds. Handled with B-309
- status: done (r050, 50dcdec, with B-309)

### B-272 The screener answers "0 matches" with `built: true` while prices are still loading after a restart
- kind: bug · severity: low
- reported by: trader r045 (related: B-212)
- evidence: 02:25:49 UTC, five-filter screen: `matches: 0`, `built: true`, `building: true`, `prices_at: null`; seconds later 32 matches (rounds/045/trader.md #7)
- status: done (r050, 50dcdec, with B-309)

## Won't do

### B-014 XOM earnings listed twice (Oct 23 and Oct 30)
- kind: bug · severity: medium
- reported by: income r001
- evidence: `/api/events` and Coming up show both dates; `/api/earnings/XOM` says Oct 23
- status: won't do: no longer reproduces (r002: provider data changed; events and `/api/earnings/XOM` both say 10-30)

