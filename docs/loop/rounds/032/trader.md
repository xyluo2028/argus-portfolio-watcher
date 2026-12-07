# Round 032: trader (trading day, session 2026-12-04)

## Account
From `python scripts/sim.py status` at the end of the round. No trades this session, so it matches the start.

| | |
|---|---|
| Account value | **$9,525.68**, −4.74% since the start (11-13); −$37.68 (−0.39%) on the session |
| vs SPY | Argus performance: TWR −4.67% vs SPY −3.27% (excess −1.40 pp, 2.50 pp behind a session ago). SPY was −1.50% on 12-04 |
| Cash | $3.78, plus $7.22 dividends accrued |
| Invested | $9,514.68; realized P&L −$282.94; 16 trades, none this session |
| Positions (7) | SPY $4,042.66 (42.5%), ADBE $1,089.09 (11.4%), LNG $1,049.79 (11.0%), META $986.35 (10.4%), TMUS $884.22 (9.3%), INTU $790.20 (8.3%), XLV $672.37 (7.1%) |

Cross-checks: the Dashboard header −$37.69 equals the sum of the 7 Holdings rows (−$37.67) and the `sim.py`
equity change ($9,563.36 → $9,525.68). Performance `gain` −$474.32 equals `sim.py` equity − $10,000.

## What I did

**Market (12-04).** Risk-off on a jobs miss: nonfarm payrolls **−6K vs +92K** expected (private +6K vs 86K),
unemployment 4.0%, hourly earnings +0.2% m/m. S&P 500 −1.47%, Nasdaq 100 −2.59%, Russell 2000 −0.21%.
XLK −3.76% led down (now below its 50-day and 200-day); defensives up: XLV +1.57%, XLRE +1.07%, XLP +1.00%.
VIX 21.67 (+17.4%), 10-year 5.02% (−5 bp), 10Y−2Y +22 bp. Fear & greed 26.5 on 5 of 7 parts (breadth still
building, B-212). Ahead: FOMC 12-09 with projections (calendar consensus 4.25% vs 4.00% now, i.e. a hike),
CPI 12-10 (consensus −0.1% m/m, 3.7% y/y), and a possible government shutdown 12-11 (SPY headline in the brief).
SPY 728.08 is now 0.9% **below** its 200-day (734.65, computed from Argus's 1y history) and 3.4% below its
50-day (753.89).

My account fell only 0.39% because the stock book went the other way: XLV +1.57%, INTU +1.52%, ADBE +0.36%,
LNG +0.34%; TMUS −0.33%, META −0.29%. SPY (−1.50%, 42% of the book) was nearly the whole loss (−$61.63).

**Holdings.**
- **NVDA (sold 12-03 at 149.215): closed 138.81, −7.81%.** The 10-Q missed its 12-04 deadline and NVDA filed
  an NT 10-Q the same day (Argus `filing_status`: `nt_filed 2026-12-04`, `extended_due 2026-12-09`; Recent
  filings lists the NT 10-Q in red). The exit saved about $44. The old exit alert (8, below 145) fired.
  Re-look only once the 10-Q is filed with a clean review.
- **ADBE 218.60 (+0.36%)**, 1.7% above the 215 exit (alert 1). Reports 12-09 after the close (EPS est. 6.46,
  revenue est. $6.97B; 0q consensus flat at 6.33 for 90 days). Thesis exits are on the report (revenue
  growth < 9% or op margin < 30%). Hold through it.
- **LNG 324.61 (+0.34%)**, 1.7% under its 52-week high close. After the close S&P said Cheniere joins the
  S&P 500 in the quarterly rebalance (Research news, five items from 22:59 UTC on). I did **not** add: the
  sim would fill at the 12-04 mid, before the announcement (B-179 look-ahead), and LNG is already 11%. Note 27.
- **META 625.70 (−0.29%)**, at its 200-day (627.15), above the 560 exit. The EU charged Meta under the Digital
  Services Act over scam ads (fine up to 6% of revenue if confirmed): months of process, not a thesis break.
  Ex-dividend 12-14 ($0.525), now marked announced. Note 28.
- **TMUS 168.17 (−0.33%)**: Wells Fargo cut it to Underweight (Starlink), and Argus's analyst trend now shows
  1 sell (0m) vs 0 (−1m). FY EPS consensus is still rising (11.22, from 10.95 90 days ago). Exit (150) is far.
  Note 29.
- **INTU 276.65 (+1.52%)**, between the 262 exit and the 300 add. A 12-04 headline "Intuit Cuts Revenue
  Outlook as Credit Karma Races…" has no new 8-K behind it (Recent filings: last 8-Ks 11-19), so I read it as
  a rehash of the 11-20 guidance. No change.
- **XLV 185.38 (+1.57%)**, above its 177 alert. The defensive tilt is working on the day it was meant for.

**Ideas.** I ran the same screen as last round once the universe was built (02:23 UTC):
market cap > $20B, P/E TTM 5–20, quarterly revenue growth > 10% YoY, operating margin TTM > 20%, ROE TTM > 15%,
sorted by FCF yield. The same 13 names came back (EOG, ADBE, CRM, INTU, TPR, SPG, NFLX, NVDA, VST, GOOGL, MU,
ORCL, VG); 43 were excluded for missing TTM data, and the result wasn't truncated. CRM (P/E TTM 14.9, revenue +13.4%,
FCF yield 10.0%) stays on `candidates` until ADBE reports, because a third software name has to beat the two I
hold. Breadth once built: 260 advancers / 236 decliners, 63.2% above the 50-day, 31 new highs (PG, AMGN, REGN,
TGT…) vs 4 lows (ORCL, HBAN, MSTR, COIN). It was a megacap-tech selloff under a steady tape, which also argues
against cutting SPY on one day. Fear & greed went 26.5 → 38.9 when the last two parts arrived (B-036).

**Decision: no trades.**
- SPY's trim rule (alert 14: close ≤ 725, the 200-day minus ~1.3%) didn't fire; the low was 725.67. I won't
  pre-empt it into a binary week (FOMC, CPI, shutdown) when SPY is the benchmark I'm measured against.
  Note 26 restates it: a close ≤ 725 trims SPY back to ~30%, below 700 to ~24%.
- Nothing in the stock book broke a thesis; ADBE's report 12-09 is the next real decision.
- Cash is $3.78, so any buy means selling something, and nothing I'd buy beats what I hold by enough to pay
  the mid-vs-close cost (CRM: mid 184.44 vs close 180.23, 2.3% worse than the close).

House rules: 7 positions (4–10), largest stock ADBE 11.4% (< 25%), SPY 42.5% (< 50%), no leverage.

## Last round's changes
- **B-121 Recent filings and filing status: works, and helped.** `/api/financials/NVDA?period=quarterly`
  `filing_status`: `nt_filed 2026-12-04`, `extended_due 2026-12-09`, `overdue false`. The stock page (/t/NVDA)
  reads "SEC filing NT 10-Q filed Dec 4, due Dec 9" in red, and Recent filings lists NT 10-Q (Dec 4,
  "Late 10-Q notice"), Form 3 (Dec 2), 8-K 5.02 (Nov 23, red chip), 8-K 2.02 (Nov 17), 8-K 5.02 (Nov 12), plus
  "14 insider trade reports (Form 4) in the last 90 days, latest Dec 4 · Show all 20". All match EDGAR as of
  last round. It also let me dismiss the INTU "cuts outlook" headline (no new 8-K). Exactly what I asked for.
- **B-059 news about the company: partly.** META, ADBE, INTU and LNG items are tagged correctly. **TMUS is
  broken**: headlines that say "T-Mobile" don't count because the short name is "T-Mobile US" (finding 1).
  The brief's holding headlines are about the holding where they exist, but the weekend window drops
  Friday's news (finding 2).
- **B-191 closed position's notes and alerts: works.** NVDA's five notes are gone from Notes due and the
  brief's `theses_due` (`/api/portfolios/bot0-sim/notes-due` lists only ADBE, INTU and SPY notes). NVDA's
  old alert 8 (from before B-191) stayed active and fired on 12-04, which the Dashboard shows under
  "Alerts this session" (finding 3 is about the brief).
- **B-222 (open): now correct.** `/api/portfolios/bot0-sim/dividends` META `next_ex_date_est 2026-12-14`,
  `next_ex_date_announced true`; TMUS `2027-02-25`, announced. The brief's META row has no "estimated".

## Findings

### TMUS news that says "T-Mobile" is tagged "other" and left out of tone and the brief (B-059 matcher)
- kind: bug
- severity: medium
- evidence: `/api/research/TMUS` → `news_tone` considered **6 of 25**. Marked `about: false`: "Wells Fargo
  Cuts T-Mobile Stock to Underweight, Calling Starlink a 'Negative Catalyst'" (12-04), "T-Mobile Stock Faces a
  New Starlink Threat. Wells Fargo Is Getting Cautious" (12-04), "Wells Fargo sounds alarm on T-Mobile over
  Elon Musk threat" (12-05), "Sell T-Mobile Stock, Says Wells Fargo" (12-03), "What Is The Options Market
  Telling Us About T-Mobile Stock?". `short_names("T-Mobile US, Inc.")` → `['T-Mobile US']` only, so the
  name regex needs "T-Mobile US" and plain "T-Mobile" never matches. The brief (`argus brief bot0-sim
  --json`) had no TMUS headlines at all, though TMUS was a "mover" and the downgrade was the news of its day.
  Compare "Cheniere Energy, Inc." → `['Cheniere Energy', 'Cheniere']`: the shorter form is added there.
- suggestion: In `short_names`, also emit the name without a trailing "US"/"USA"/"Group"/"Holdings" word
  (T-Mobile US → T-Mobile), as is already done for the first word of "Cheniere Energy". Add TMUS to the tests.

### The brief's headlines skip the middle holding and, on a weekend, the last session's news
- kind: bug
- severity: medium
- evidence: `argus brief bot0-sim --json` run Sunday 21:13 ET: `headlines` has SPY, META and ADBE only.
  (1) LNG gets no headlines because `movers = by_pct[:3] + by_pct[-3:]` drops the 4th of 7 holdings, and LNG
  (+0.34%) was 4th; its news was the biggest of the weekend for my book ("Cheniere Energy … set to join S&P
  500", 12-04 22:59 UTC, 5 items in Research). (2) INTU (a mover) gets none because `events.news(days=2)`
  counts calendar days back from now, so at Sunday night Friday's items ("Intuit Cuts Revenue Outlook…",
  12-04 19:12 UTC) are already out. SPY's slot is filled with weekend roundups ("Top 15 High Growth Dividend
  Stocks"). The brief is what I read first on a Monday, and it missed both holding-specific stories.
- suggestion: Give every holding up to 2 headlines (7–10 holdings keeps it short), and measure the window
  from the last session's open (or "since the previous brief"), not from now.

### A fired alert on a watchlist symbol shows on the Dashboard but not in the brief
- kind: bug
- severity: low
- evidence: `/api/alerts` → alert 8 (NVDA price ≤ 145, "re-entry thesis exit") `last_fired` 2026-12-04,
  "NVDA: price 138.81 ≤ 145.00". The Dashboard (390 px screenshot) shows it under "Alerts this session". The
  brief's `alerts_fired` is `[]`: it keeps only symbols held in the portfolio (`a["symbol"] in mine`), though
  NVDA is on my `candidates` watchlist and the brief already reports `watchlist_movers` (NVDA −7.81%).
- suggestion: Include fired alerts for watchlist symbols too, marked `held: false` with their lists, the way
  `watchlist_movers` and `theses_due` already do.

### A broker downgrade to Underweight scores as positive news
- kind: bug
- severity: low
- evidence: `/api/research/TMUS` item "Wells Fargo Cuts T-Mobile Stock to Underweight, Calling Starlink a
  'Negative Catalyst'" → `tone {score 0.33, label "positive", positive 2, negative 1}`. "underweight", "sell"
  (as a rating), "negative" and "threat" aren't in `NEGATIVE`; "catalyst"-style words in the summary count
  as positive. The day's main news on TMUS reads as good in the tone bar.
- suggestion: Add rating words to the lists: negative "underweight", "underperform" (present), "sell rating",
  "negative", "threat", "lowers"; positive "overweight", "outperform" (present), "buy rating". Or score
  analyst-action headlines from the action alone.

### Stock page alert rows cut off "last fired" text at the card edge
- kind: ux
- severity: low
- evidence: /t/NVDA at 1400 px (full-page screenshot), Alerts card: the rows "Price at or below $130.00 ·
  NVDA thesis exit level" and "Price at or below $145.00 · NVDA re-entry thesis exit (note 13)" end in
  "last fire" with the rest clipped. I can't see when an alert fired without opening the Alerts page.
- suggestion: Wrap the "last fired <date>" onto a second line under the alert label instead of right-aligning
  it beside a long note.

### Screener and breadth unavailable after the restart again (B-212)
- kind: perf
- severity: low
- evidence: `/api/screener` started building at 02:12:37 UTC and was built at 02:23:38 (11.0 minutes; 13.0
  last round). Until then fear & greed read 26.5 on 5 of 7 parts, then 38.9 on 7: a 12-point jump from loading
  alone (B-036). The Markets banner explained the wait clearly ("A first build takes 10–15 minutes").
- suggestion: As before, persist the built universe across restarts and refresh it in the background.

## Summary for the round lead
- Account $9,525.68 (−4.74% since the start; 1.40 pp behind SPY by Argus TWR, from 2.50). Session −0.39% vs SPY −1.50%.
- No trades on 12-04: SPY's 725 trim rule missed by 0.67, theses intact, ADBE reports 12-09; the 12-03 NVDA exit was confirmed by the 12-04 NT 10-Q (−7.8%).
- Top finding: TMUS headlines saying "T-Mobile" are tagged "other" (short name "T-Mobile US"), so the downgrade is missing from tone and the brief.
