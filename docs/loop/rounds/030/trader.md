# Round 030: trader (trading day, session 2026-12-02)

## Account
From `python scripts/sim.py status` at the end of the round (no trades this session):

| | |
|---|---|
| Account value | **$9,675.43**, −3.25% since the start (11-13) |
| vs SPY | Argus performance: account TWR −3.16% vs SPY −1.83% (−1.33 pp). By `sim.py`'s close-to-close SPY (−2.03% at 12-01, SPY −0.03% on 12-02) the gap is about 1.2 pp |
| Cash | $7.68, plus $7.22 dividends accrued (TMUS $6.15, NVDA $1.07 est.) |
| Invested | $9,660.54; realized P&L −$219.00; 14 trades, none this session |
| Positions (8) | SPY $3,460.82 (35.8%), ADBE $1,110.06 (11.5%), LNG $1,054.58 (10.9%), META $1,018.83 (10.5%), TMUS $912.88 (9.4%), INTU $789.85 (8.2%), XLV $666.79 (6.9%), NVDA $646.74 (6.7%) |

The account made +$30.27 (+0.31%) on the session while SPY was −0.03%.

## What I did

**Market (12-02).** The S&P was flat (−0.04%), the Nasdaq 100 −0.57% and the Russell 2000 +0.55%. Leadership was defensive: XLV +1.69%, XLU +1.39%, XLP +1.27%; XLK −0.89%. Breadth is healthy once the universe built (02:24 UTC): 63.0% of the top 500 above their 50-day, 62.2% above their 200-day, 331 advancers to 168 decliners, 20 new highs to 0 new lows (AMGN, REGN, WAT and other health-care names). Fear & greed was 42.1 "Fear" with all 7 parts in. Momentum is still the weak part: 10.9, with the S&P 2.2% below its 125-day average. VIX 18.4, 10-year 5.08%, 10Y−2Y +21 bp. Calendar: ADP 76K vs 80K on 12-02; jobless claims and ISM services 12-03; payrolls 12-04 (consensus 92K); FOMC 12-09 (Argus headlines talk of rate-hike bets); CPI 12-10.

**Holdings.** No exit rule fired. I checked each one against its thesis note and alert:
- SPY 738.86 is above its 200-day (734.17, which I computed from Argus's 1y history) and above the 725 alert. The core stays at ~36%.
- ADBE 222.81 (−0.15%) is above the 215 exit. Earnings are on 12-09 after the close; EPS estimates are flat over 90 days (FY 24.39 vs 24.33); analysts 39, median target 260. No add before the report.
- LNG 326.09 (+1.83%) is 1.4% below its 52-week high, with headlines about the Sabine Pass expansion approval. Thesis intact.
- META 646.30 (−0.26%) is below its 50-day (667) and above the 560 exit. FY+1 EPS is flat (33.8). Thesis intact.
- TMUS 173.62 (+1.94%). The dividend is paid 12-10. Thesis intact.
- INTU 276.53 (+1.03%) is between the 262 exit and the 300 add alert.
- XLV 183.84 (+1.69%) is back above its 50-day (178.5), and health care led the day. No change after last round's trim.
- NVDA 151.72 (−3.00%, AH 150.42) is 4.6% above the 145 close exit. Research news is getting worse: Chinese tech giants are reportedly rethinking Nvidia spending after new US export curbs, Huang testifies to the Senate, and futures fell on the probe. Its FQ3 10-Q still isn't in Argus (statements end 2026-07-26), and the deadline is about 12-04. I logged a hold as note 23 (review 12-04). The rule stands: sell all on a close below 145, an NT 10-Q or a missed deadline.

**Ideas.** I screened for market cap > $20B, P/E TTM 5–20, quarterly revenue growth > 10% YoY, operating margin TTM > 20% and ROE TTM > 15%, sorted by FCF yield. It returned 12 matches: EOG, ADBE, INTU, TPR, SPG, NFLX, VST, NVDA, GOOGL, MU, ORCL and VG. I cross-checked EOG against SEC statements: Q3 revenue $8.549B vs $5.847B is +46.2% YoY, and TTM net income $8.19B against an $79.5B market cap gives P/E 9.7. Both match the screener. EOG would double my energy exposure (LNG). GOOGL's 15.2 P/E is inflated by one-off gains (B-196). Nothing beat a current holding by enough to justify selling one.

**Decision: no trades.** Cash is $7.68, so any buy would mean a sale, and none is justified:
- Every thesis and exit level holds.
- The next eight sessions carry the account's biggest binary events: NVDA's 10-Q deadline and Senate testimony, payrolls 12-04, ADBE's report and the FOMC on 12-09, and CPI on 12-10.
- I'd rather act on those results than in front of them.

Records: note 23 (NVDA hold). Alerts unchanged: ADBE 215, INTU 262/300, LNG 261, META 560, NVDA 145, SPY 725/700, TMUS 150, XLV 177, PEP 135.

## Last round's changes
- **B-219 yield curve: works, helped.** `/api/market-context` `yield_curve` has three lines (today 12-02, 1 month ago 11-02, 1 year ago 2025-12-02, 11 tenors each), 10Y−2Y is 0.21. "curve" isn't in `errors`.
- **B-162 Holdings Day %: works.** Every position's `change_pct` equals its quote's `change_pct` (for example NVDA −3.0047 in both `/api/portfolios/bot0-sim` and `/api/quotes`), and `position_day_pct` is the same because nothing traded. I couldn't check the "*" footnote because nothing traded this session.
- **B-158 short error reasons: works, helped.** The Markets banner (screenshot at 1400 px) read "Breadth (and the fear & greed parts that use it) is waiting: screener universe building (share bases), started 3 min ago. A first build takes 10–15 minutes." It has no URL, cache key or horizontal overflow. `error_details` was `{}`, which is correct: the code only fills it when the raw text differs from the short one.
- **B-121 (re-check NVDA 10-Q): still open.** `/api/financials/NVDA?period=quarterly` gives `latest_period: 2026-07-26`, `latest_period_age_days: 130`, `stale: false`. The 10-Q is due about 12-04.
- **Finnhub quotes (the preflight question): working as designed.** `/api/quotes?symbols=KO` returned `"source": "finnhub"`. Lookups of 5 or more symbols go to Yahoo's batch first (`BATCH_FIRST_MIN = 5` in `services/market.py`) to save Finnhub's 60 calls a minute. The portfolio has 8 symbols, so its quotes always say "yahoo". This isn't a bug.

## Findings

### NVDA's 12-02 ex-dividend is "upcoming" in events, the brief and Coming up after the 12-02 session closed, while the Dividends page counts it as received
- kind: bug
- severity: low
- evidence:
  - At 02:15 UTC 12-03 (21:15 ET 12-02, last session 12-02), `/api/events?portfolio=bot0-sim` has `{"symbol":"NVDA","kind":"ex_dividend","date":"2026-12-02"}` under `upcoming`.
  - The brief's `dividends_upcoming` lists the same row, and the Dashboard's "Coming up · next 14 days" shows "Wed, Dec 2 · NVDA · Ex-dividend ≈ $1.07".
  - `/api/portfolios/bot0-sim/dividends` puts the same $1.065675 in December `received`, and performance puts it in `dividends_accrued`.
  - The accrual also appeared mid-round: `sim.py status` showed accrued $6.15 at the start of the round and $7.22 at the end.
  - Same family as B-208 (a past earnings date in Coming up), here for an ex-date on the last completed session.
- suggestion: Once that session has closed, treat an event dated on or before `last_session` as recent. Coming up should start at the next session.

### Dividends page: NVDA `last_ex_date` 2026-09-10 and next ex-date 2027-03-10, beside a 12-02 ex-date it counts as received
- kind: bug
- severity: low
- evidence: `/api/portfolios/bot0-sim/dividends` NVDA row: `last_ex_date: "2026-09-10"`, `next_ex_date_est: "2027-03-10"`, `frequency: quarterly`, `received_ytd: 1.065675` from `events: [{ex_date: "2026-12-02", per_share: 0.25, estimated: true}]`. Three fields disagree: the last ex-date should be 12-02, and the quarterly estimate after it should be about 2027-03, so the 09-10 + 6 months gap is unexplained. `trailing_12m` 0.52 also doesn't include the 12-02 payment.
- suggestion: Derive `last_ex_date`, `trailing_12m` and the next estimate from the same merged event list the received/projected totals use, including the Yahoo calendar ex-date.

### Calendar key view drops the session that just closed (ADP 76K vs 80K on 12-02 missing)
- kind: ux
- severity: low (adds evidence to B-217)
- evidence: In `/api/market-context` `calendar.events` (the key view), 12-01 has 4 rows and 12-02 has 0. The view goes straight from JOLTS (12-01) to jobless claims (12-03). `calendar.all_events` has 12-02 "ADP Nonfarm Employment Change" 76K vs 80K consensus, the one labour print of the day, two days before payrolls.
- suggestion: Add ADP Nonfarm Employment Change (and ISM Services, which is already there for 12-03) to the key-event list.

### Brief headlines for holdings are mostly about other companies (B-059)
- kind: bug
- severity: medium (B-059, new evidence)
- evidence: the brief's `headlines`:
  - NVDA: "Why Investors Punished Asana Stock Today" and "Snowflake Stock Surges on Soaring Sales". Its third headline, the one that mattered ("U.S. stock futures fall as Nvidia faces more scrutiny…"), came last.
  - ADBE: Descartes Systems' Q3 miss and DocuSign.
  - LNG: California Resources.
  - TMUS: Charter and Amdocs/Comcast.
  - META: two Huang/Senate stories.
  - Of the 18 headlines, about 4 are about the holding itself.
- suggestion: Rank headlines that name the company or ticker in the title first, and drop items that name another ticker and not this one.

### No filing-deadline view: a missed 10-Q is an exit rule I can't track in Argus
- kind: feature
- severity: medium
- evidence:
  - My NVDA rule is "sell on an NT 10-Q or a missed 12-04 deadline".
  - Argus shows statements ending 2026-07-26 (130 days old, `stale: false`) but has no filing list and no "10-Q due ~12-04" date.
  - Events only cover earnings and dividends, so I've had to keep the deadline in notes 16 and 23 by hand.
- suggestion (extends B-121): Add an "SEC filings" event kind: next 10-Q/10-K due date from the period end plus the filer deadline (40/45 days), and any NT 10-Q or 8-K filings in the last 7 days, shown in Coming up and the brief for held symbols.

### Screener and breadth were unavailable for 11.4 minutes after the restart (B-212)
- kind: perf
- severity: low (B-212, new evidence)
- evidence: `/api/screener` `started_at` 02:13:07, `built: true` at `fundamentals_at` 02:24:28 UTC. Until then, breadth, two of seven fear & greed parts and the screener were empty. The banner now reports the stage and age correctly, so B-212's UX part works; the wait itself remains.
- suggestion: As before, persist the built universe (share bases) across restarts and rebuild in the background.

## Summary for the round lead
- Account $9,675.43 (−3.25% since the start; about 1.2–1.3 pp behind SPY). Session +0.31% vs SPY −0.03%.
- No trades on 12-02: all exits hold, cash is $7.68, and the binary events are all ahead (NVDA 10-Q 12-04, payrolls, ADBE and FOMC 12-09, CPI). Note 23 logs the NVDA hold.
- Top finding: NVDA's 12-02 ex-dividend is still "upcoming" in events, the brief and Coming up after the session closed, while Dividends counts it as received and lists `last_ex_date` 09-10.
