# Round 038: trader (trading day, session 2026-12-14)

## Account
From `python scripts/sim.py status` after the trades (session 2026-12-14):

| | |
|---|---|
| Account value | **$9,295.50**, −7.04% since the start (11-13) |
| SPY over the same span | 754.37 → 697.43 = −7.55% (Argus history closes), so the account is **≈0.5 pp ahead** |
| Cash | $2,719.80 (29.3%), plus $8.05 dividends accrued (META's 12-14 ex-dividend added $0.83) |
| Realized P&L | −$518.19 (was −$431.04) |
| Positions (6) | SPY 24.0%, META 11.2%, LNG 10.9%, TMUS 8.9%, INTU 8.5%, NXPI 7.1% |

Before the trades the value was $9,286.48 (−7.14%). Both sells filled at the session mid, above the close, which added $9.02.

## What I did
**Market.** It was a risk-off Monday.
- **Indexes:** S&P 500 6,984.58 (−1.15%, 1W −3.3%, 1M −7.6%), NDX −1.37%, Russell −0.97%.
- **Volatility and rates:** VIX 24.61 (+5.9%), 10-year 4.86%.
- **Fear & greed:** 6.2, partial (5 of 7 components), and all five are at extreme fear.
- **Sectors:** XLK −1.85%. Only 2 of 11 sector SPDRs are above their 50-day average, and the same 2 are above their 200-day.
- **Health care:** it lost its leadership. XLV is −5.5% on 1M, 7th of 11.
- **Why the market fell:** Argus's only clue was a headline inside META's research tagged `about: false`: "US Equity Indexes Drop as Hacking, Outages Hit Big Tech".
- **Calendar:** PPI on 12-15, retail sales and industrial production on 12-16, SPY's estimated ex-dividend on 12-18.

**Holdings.**
- **SPY 697.43:** closed below my 700 trim line. Alert 13 fired. SPY is below its 50-day (747.5) and its 200-day (735.4).
- **META 659.14:** −4.1%. It traded up to 692.65 and then reversed. Two headlines: the UK CMA is making Meta keep WhatsApp open to rival AI agents, and the big-tech hacking story. It is still above its 50-day and 200-day and far above the 560 exit.
- **NXPI 240.55:** −4.5%, now below its 50-day and 200-day, with no news of its own. The exit is at 232.
- **XLV 178.40:** closed below its 50-day of 180.67. Alert 12 sits at 177 and did not fire: it was set when the 50-day was about 177.4.
- **TMUS 157.69:** holding. The news is still the Starlink-competition story, and estimates are still rising.
- **INTU 276.06:** holding, but consensus keeps slipping. The +1-year estimate is 25.90, down from 27.00 90 days ago.
- **LNG 314:** +1.6%. Argus news says it is joining the S&P 500 at the December rebalance.

**Ideas.**
- The screener and breadth were unavailable for the whole round (see finding 3), so I screened nothing.
- **PEP:** +3.6% to 138.81, but analysts are still cutting estimates (17 down revisions in 30 days on the current quarter) and the board is reportedly looking for a new CEO. My condition for buying hasn't been met.
- With F&G at 6 I'm tempted to buy against the crowd. But my written plan is to re-add on strength: SPY closing above its 200-day (about 735), not catching the fall.

**Trades:**

| Symbol | Side | Qty | Fill (mid) | Close | Amount | Reason |
|---|---|---|---|---|---|---|
| SPY | SELL | 0.75 | 704.485 | 697.43 | $528.36 | Rule in notes 30/38 (alert 13): a close below 700 with weak breadth means trim to ~24%. Note 44. |
| XLV | SELL (all) | 6.3215 | 178.99 | 178.40 | $1,131.49 | Exit rule in notes 5/21/32: a close below the 50-day, and health care out of the 1M top three. Note 45. |

- **Notes:** I wrote hold notes 46 (META), 47 (TMUS), 48 (INTU) and 49 (NXPI).
- **New alert:** alert 18, XLV ≥ 181, to re-check re-entry above its 50-day.
- **Plan:** keep about 29% cash.
  - Re-add SPY to about 40% on a close above 735 (alert 15).
  - Exits are unchanged: META 560, NXPI 232, TMUS 150, INTU 262, LNG 261.
- **Fills:** Argus's 12-14 daily bars match `sim.py`'s high and low for every holding, so B-169 didn't show up this session.

## Last round's changes
- **B-244 (empty research reported as success): works.**
  - NXPI's research shows 29 analysts, target mean 301.25, `errors: {}`.
  - META, TMUS, PEP, INTU and LNG all have analysts and estimates.
  - No covered stock came back empty, so the error path wasn't exercised.
- **B-247 (a dividend still owed on a sold position): works.**
  - In `/api/events?portfolio=bot0-sim&days_back=40`, NVDA's 12-23 payment ($1.07) shows as owed, `held: false`.
  - LNG's 11-09 ex-date and 11-17 payment show `entitled: false` with an amount of 0.
  - NXPI's 12-09 ex-date shows as not owed, which is right: I bought it on 12-11.
  - After my XLV exit, XLV's 12-21 estimated ex-dividend dropped out of the brief and Coming up.
  - SPY's estimate fell to $6.05 for 3.2025 shares. Both are correct.
- **B-246 (Coming up clipped at phone width): works.**
  - At 390 px, Coming up shows SPY ≈ $6.05, META ≈ $0.83 and NVDA ≈ $1.07 in full, with no overflow.
  - There was no earnings row or not-owed row in the window, so those cases are still unchecked.
- **PPI 12-15:** not printed yet (the round ran the evening of 12-14), so it can't be checked.
- **Day P&L after the same-session sells reconciles exactly:**
  - Header −$95.53 = −$104.55 before the trades, with SPY's sold 0.75 shares counted up to the fill (−$0.60) and XLV listed as "Closed this session −$2.97".

## Findings

### 1. Alert levels for moving-average exits go stale, so the XLV exit fired no alert (B-170)
- kind: feature
- severity: medium (raise from low)
- evidence:
  - My XLV exit rule is "close below the 50-day". I set alert 12 at 177 on 12-07, when the 50-day was about 177.4.
  - On 12-14 XLV closed at 178.40, below its 50-day of 180.67 (`/api/history/XLV?indicators=sma50`).
  - Alert 12 didn't fire. I only caught the exit because I pulled the indicators by hand.
  - The same drift applies to SPY's 735 re-add line (the 200-day is now 735.39) and to NXPI's note, which relies on its 50/200-day.
  - `argus alert add` takes only fixed prices or percentages.
- suggestion: add alert kinds `close_below_sma` / `close_above_sma` with a period (50 or 200), evaluated on the session close. My two most common rules would then fire on their own.

### 2. The dashboard tells me I'm behind SPY and that SPY is 34% of the account; with cash I'm ahead and SPY is 24% (B-168)
- kind: bug
- severity: medium
- evidence:
  - **Return:** Dashboard Performance (All) shows Return −7.39%, SPY −7.34%, Excess −0.05%. Before the trades it showed −7.49% and −0.15%.
  - **Return with cash:** the account is −7.04% (`sim.py`) against SPY −7.55% (754.37 → 697.43 from Argus's own closes), about 0.5 pp ahead. The sign of "excess return" is wrong for the question I actually ask.
  - **Weight:** Holdings and Largest positions show SPY at 34.0% of invested value. I sized the trim to 24% of the account, and Argus can't show that number.
- suggestion: a cash line per portfolio (a manual balance is enough), included in value, weights and the time-weighted return.

### 3. The screener and breadth were unavailable for the whole trading review; progress stuck at "share bases" with no count (B-212)
- kind: perf
- severity: medium
- evidence:
  - `/api/screener` returned `built: false, progress: "share bases"` from 02:12 to at least 02:19 UTC (`started 7 min ago`). The progress text never changed and has no count or ETA.
  - The Markets banner said "A first build takes 10–15 minutes".
  - Fear & greed stayed partial (5 of 7), and breadth showed only proxies.
  - So on a day when a breadth condition triggered a trade, Argus couldn't give me stock breadth, and I couldn't screen.
- suggestion: persist the screener universe between sessions, or at least report progress as n of N so I know whether to wait.

### 4. On an ex-dividend day the stock's "Day %" is the dividend-adjusted move, not the price move the bars show (META −4.03% vs −4.10%)
- kind: ux
- severity: low
- evidence:
  - The META stock page header shows −27.68 (−4.03%). The brief and watchlist also show −4.03%.
  - Argus's own daily bars: 12-11 close 687.34 → 12-14 close 659.14 = −28.20 (−4.10%).
  - The gap is exactly the 0.525 ex-dividend: Yahoo's previous close is dividend-adjusted.
  - The Holdings footnote says "Day % is always the stock's own move since the previous close", which isn't true on ex-dates.
  - The dividend is also accrued separately ($0.83), which is fine for Day P&L, but the two percentages conflict with no label.
- suggestion: on an ex-date, say so next to Day %, e.g. "−4.03% incl. 0.525 dividend". Or show the price move and list the dividend separately.

### 5. No market-wide news: the reason for the sell-off only shows up inside one stock's research, tagged "not about" (B-245)
- kind: feature
- severity: medium
- evidence:
  - The only explanation for the −1.15% day, "Update: US Equity Indexes Drop as Hacking, Outages Hit Big Tech", was item 6 of `/api/research/META` news, marked `about: false`.
  - The brief's headlines and Markets have nothing on it.
  - That headline decided whether this was a one-day tech scare or a broader break, which was relevant to the SPY trim.
- suggestion: a "Market news" card on Markets and in the brief (Finnhub general news), first sorted by index and macro relevance.

### 6. ETF stock pages still request SEC financials and log a 502 (B-092)
- kind: removal
- severity: low
- evidence: `/t/XLV` page errors: "Failed to load resource: 502". `GET /api/financials/XLV?period=quarterly&limit=8` → 502 `PROVIDER_ERROR` "ETFs and funds have no financials". `/api/valuation/XLV` 404 and `/api/fundamental-series/XLV` 400 also fire.
- suggestion: skip those calls when the profile says the symbol is a fund.

### 7. An unknown route renders a blank page
- kind: ux
- severity: low
- evidence: `scripts/screenshot.py /portfolio --width 390` (a URL a user might guess) shows only the header and an empty body, with no "page not found" and no link back. The signed-in router has no `*` route, while the signed-out one does (`frontend/src/App.tsx` 267 vs 277–289).
- suggestion: add a catch-all route with "Not found", plus a link to the Dashboard.

### 8. The calendar warning for 12-31 shows every round, even though the gap is just the source's horizon (B-217)
- kind: ux
- severity: low
- evidence:
  - `/api/market-context` `errors.events` reads "Nasdaq calendar: no rows for Thu 12-31", 17 days ahead. The same text appeared in r037 and in preflight.
  - The near-term calendar (PPI, retail sales, PCE 12-23) was complete. So I judge this not a real outage: Nasdaq hasn't published rows that far ahead yet. But it appears as an error next to real failures.
- suggestion: warn only about missing days within the next week, or call far days "not published yet" rather than errors.
