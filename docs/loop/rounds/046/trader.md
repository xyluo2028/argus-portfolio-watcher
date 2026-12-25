# Round 046: trader (trading day, session 2026-12-24, half day)

## Account
From `python scripts/sim.py status` at the end of the round, valued at the 12-24 close:

| | |
|---|---|
| Account value | **$9,746.19**, −2.54% since the start (2026-11-13). That is +$76.53 (+0.79%) on the session, $3.64 of it from today's fill being below the close. |
| SPY over the same sessions | −1.87% by my calculation (close 740.23 on the base in `equity.csv`), so the account is **0.67 pp behind** (0.66 pp last round). The lead's `sim.py report` gives the official figure. |
| Cash | $1,269.85 (13.0%), plus $15.53 dividends accrued |
| Realized P&L | −$518.19 |
| Trades | 23 in total, one this session |

| Symbol | Qty | Close | Value | Weight | Unrealized |
|---|---|---|---|---|---|
| SPY | 5.1662 | 740.23 | $3,824.18 | 39.2% | +0.32% |
| META | 1.5764 | 736.89 | $1,161.63 | 11.9% | +16.16% |
| LNG | 3.234 | 314.60 | $1,017.42 | 10.4% | +1.74% |
| TMUS | 5.2579 | 172.89 | $909.04 | 9.3% | +1.00% |
| INTU | 2.8563 | 284.41 | $812.36 | 8.3% | +1.55% |
| NXPI | 2.7519 | 267.52 | $736.19 | 7.6% | +5.17% |

House rules hold: SPY is under 50%, every stock is under 25%, and there are 6 positions.

## What I did
**Market.** A broad, quiet rise before the holiday.
- S&P 500 +0.71% (7430.93), Nasdaq 100 +0.50%, Russell 2000 +0.47%, VIX 14.82. The 10-year is at 5.03%. All 11 sector ETFs rose.
- Breadth (top 500), once the screener was built: 428 up and 70 down, 57.6% above their 50-day (52.2% on 12-23), 60.0% above their 200-day, 16 new highs and no new lows. Fear & greed 73.6 (7 of 7).
- Argus's headlines credit the U.S.-China truce. One also says the president won't veto the export-control bill, which matters for NVDA and NXPI.

**Standing rules** (alert levels; I got the same averages from `/api/history`):

| Rule | Close | Level | Result |
|---|---|---|---|
| Re-add SPY on a close above its 200-day | 740.23 | 737.04 | **Met**, first time since 12-03 |
| Add NXPI on a close above 270... | 267.52 | 270 | Not met |
| ...with XLK above its 50-day | 167.56 | 169.06 | Not met, 0.89% below |
| XLV re-entry above its 50-day | 181.48 | 182.03 | Not met, 0.30% below |
| INTU exit: close below 262, or FY+1 EPS below 25 | 284.41 / 25.88 | 262 / 25 | Not hit |

The price exits are 8.6% (INTU) to 31.6% (META) away.

**Trade: bought 1.9637 SPY at 738.375, $1,449.95** (the session's mid; close 740.23).
- The rule I set beforehand triggered. SPY is also above its 50-day (738.61), and breadth improved.
- Holding 28% in cash has been costly on up days, and nothing in my screen was a better use of it.
- Risks: half-day volume, a close only 0.43% above the 200-day, and a greedy market.
- I plan to trim back to about 25% if SPY closes below 725 (new alert 22).

**Holdings.** I found nothing in Argus that breaks a thesis.
- **LNG** +1.65%. I re-read the thesis against the corrected earnings, which miss in three of the last four reports.
  - FY+1 EPS is 24.73, up from 23.01 30 days ago. But consensus has 2027 flat: EPS +0.7%, revenue −1.0%.
  - The case is now a forward P/E of 12.7, diversification and an uptrend, not growth. I hold at about 10% and won't add (note 66).
- **META** +0.91%, **TMUS** +2.01%, **INTU** +1.94%: next-year estimates are little changed over 7 days. Citigroup cut its INTU target to 320 and kept its Buy.
- **NXPI** −0.82%. Argus couldn't show me its estimates (finding 2).
- **NVDA** (sold, watched) +0.72% to 141.83. I still stay out until the 12-30 review.

**Ideas.** My usual screen returned 32 names again. I compared trailing and forward P/E for EXPE, TPR, HAS, MLI, SEIC, EXEL, CSL and TEL, and didn't research them further. PEP's FY+1 estimate is still 8.555, down from 8.591 a week ago, so its condition isn't met.

**Notes and alerts.** Added notes 65 (SPY thesis) and 66 (LNG), and alert 22. Archived 63 and 52. Moved the META, INTU, NXPI and TMUS reviews to 2027-01-08.

## Last round's changes
- **B-268 (results on the right quarter): works.** LNG's Q4 2025 row is now 2.59 vs 3.87 (miss) and its Q1 2026 row 9.17 vs 4.69 (beat). UTHR's are 7.70 vs 7.33 (beat) and 5.82 vs 7.01 (miss).
- **B-269 (same-basis EPS): works, and changed how I see LNG.** Q3 2026 is 3.62 vs 4.73, −23.5%, on the stock page, the holdings Earnings tab and the `candidates` watchlist. WMB Q2 (0.50 vs 0.50, in line) and TRGP Q1 (2.76 vs 2.57, beat) use Yahoo's pair.
- **B-270 (TTM for 12/16-week filers): works on a cold build.**
  - COST, KR, AZO and URI all pass a filter on TTM operating margin and P/E, and their TTM revenue matches the stock page.
  - Names without TTM revenue among the 500 largest fell from 59 to 50. `excluded_no_ttm` on my screen went from 19 to 18.
- **B-260:** not testable. 12-24 wasn't an ex-dividend day for SPY or my holdings.
- **Half day:** handled correctly. Argus shows the close as 1:00 PM ET and the next open as Mon 12-28.
- **Alert 19** fired on the right session and showed on the Dashboard with my note. It drove today's trade.

## Findings

### 1. The screener is a quarter behind for MU, ORCL, ACN and PAYX, and doesn't mark them stale (confirms B-274)
- kind: bug
- severity: high (wrong growth, P/E and TTM revenue in screens; B-274 is medium and "unconfirmed")
- evidence: after a fresh build (02:26 UTC), `POST /api/screener` against `/api/fundamentals` and `/api/financials` for the same symbols:

| Symbol | Screener quarter | Stock page quarter (filed) | TTM revenue: screener / stock page | Quarterly growth | P/E TTM |
|---|---|---|---|---|---|
| MU | 09-03 | 12-03 (12-18) | 133.2B / 183.2B | 379% / 366% | 10.1 / 6.9 |
| ORCL | 08-31 | 11-30 (12-15) | 71.8B / 77.8B | 29.6% / 37.6% | 20.0 / 20.5 |
| ACN | 08-31 | 11-30 (12-17) | 74.2B / 74.9B | 6.2% / 3.7% | 15.6 / 16.0 |
| PAYX | 08-31 | 11-30 (12-22) | 6.60B / 6.67B | 5.9% / 4.4% | 22.3 / 22.2 |

  - `quarter_stale` is false for all four.
  - Of the 500 largest companies, 13 have a screener quarter ending between 08-15 and 09-12. I checked all 13: these four lag and the other nine have nothing newer on the stock page.
  - The effect is real: ACN passes a "growth ≥ 5%" screen at 6.2% when its latest quarter grew 3.7%.
  - Last round I put PAYX's lag down to SEC not having the data yet. That was wrong: Argus's own statements have it.
  - Suspected, not checked: the cause B-274 gives, that the build never reads the current calendar quarter's SEC frames.
- suggestion: include the current calendar quarter in the build, or extend B-270's per-company lookup to any company whose newest filing is later than its screener quarter. Until then, set `quarter_stale` for them.

### 2. NXPI's estimates and rating history are missing, with no error, and a refresh doesn't bring them back
- kind: bug
- severity: medium (a holding; B-244 fixed the case where everything is empty)
- evidence:
  - `/api/research/NXPI` has `estimates.trend` and `revisions` null, an empty ratings trend, no institutions and no forward estimates, with `errors: {}` and `partial: false`. The Estimates tab says "No estimates."
  - It stayed that way from 02:14 to 02:28 UTC, including three calls with `?refresh=true`.
  - Yahoo had the data. A separate yfinance call at 02:15 returned NXPI's next-year EPS (18.33, 27 analysts) and four months of ratings.
  - The other 14 symbols I checked were complete.
  - `/api/fundamentals/NXPI` does record "Yahoo returned no next-year EPS estimate", but still shows a forward P/E of 14.6.
  - Likely cause, from the code: `get_analyst` in `backend/argus/providers/yahoo.py` keeps an answer for 6 hours if any one of its seven parts is filled (`answered` uses `any`). The empty-data error in `app.py` needs all seven to be empty, and refresh doesn't clear that store. I didn't see which part was filled.
- suggestion: when the company has analyst coverage and `eps_trend` or `recommendations` is empty, report an error, don't keep the answer, and let `refresh=true` skip the store.

### 3. COST's latest "miss" uses the May quarter's EPS (B-275, more evidence)
- kind: bug
- severity: medium (existing item)
- evidence: `/api/earnings/COST` shows 4.93 for both the 2026-11-22 and 2026-05-10 quarters. SEC diluted EPS is 5.66 for November and 4.93 for May. So the November row reads 4.93 vs 5.05, "miss −2.4%", where 5.66 would be a 12% beat. That Finnhub repeated an old figure is my inference from the match.
- suggestion: when an actual equals an earlier quarter's SEC EPS and not its own quarter's, use Yahoo's pair or show no verdict.

### 4. The Dashboard says I'm ahead of SPY when the account is behind (B-168, more evidence)
- kind: bug
- severity: medium (existing item, awaiting a decision)
- evidence: `/api/portfolios/bot0-sim/performance` gives −1.03% vs SPY −1.65%, **excess +0.62%**. With cash, the account is −2.54% vs −1.87%, so 0.67 pp behind. Before today's trade the brief put SPY at 33.8% of the portfolio; it was 24.3% of the account.
- suggestion: as in B-168.

### 5. PAYX still shows no result on the watchlist two days after its report (B-271, more evidence)
- kind: bug
- severity: low
- evidence: the `candidates` Earnings tab showed PAYX "Dec 22, –, 1.30". `/api/watchlists/candidates/earnings` had no `epsActual`. After one call to `/api/earnings/PAYX`, the same list returned 1.30 vs 1.28, +1.86%.
- suggestion: have the list and the brief fetch the result for any report in the last few days that lacks one.

### 6. One unknown field in Compare's API removes every valid field
- kind: bug
- severity: low (API and agents; the web page wasn't checked)
- evidence: `/api/compare?symbols=LNG,INTU&fields=pe_ttm,sma200` returns both figures. Adding `foo` returns HTTP 200 with only price and change for each symbol, plus "Unknown fields: foo" repeated per symbol. The valid fields aren't listed. The screener handles the same mistake well: HTTP 400 and a list of its fields.
- suggestion: return the valid fields and name the unknown one, or answer 400 with the list as the screener does.

### 7. The economic calendar's "Release" heading isn't above its column
- kind: ux
- severity: low
- evidence: on `/markets` at 1400 px, "Release" is right-aligned next to "Consensus" while the release names are left-aligned about 480 px away. In `Markets.tsx` the cells set `textAlign: "left"` and the heading doesn't.
- suggestion: give that `<th>` the existing `left` class.

### 8. The first load after a restart is slow (B-026, more evidence)
- kind: perf
- severity: low
- evidence: the first `/api/brief/bot0-sim` took 13.8 s with three other calls running (9.7 s last round). The watchlist page, and the LNG page's chart and peers, still said "Loading…" after 6 seconds with three pages opening at once. Minutes later, one at a time, the same data took 0.02 to 0.1 s. The screener took 14 minutes to build.
- suggestion: as in B-026.
