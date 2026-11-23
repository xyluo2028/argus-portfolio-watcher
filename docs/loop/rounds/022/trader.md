# Round 022: trader (trading day, session 2026-11-20)

## Account
From `python scripts/sim.py status` after this round's two sells, valued at the 11-20 close.
- Account value **$9,221.81**, return since the start **−7.78%**.
- SPY from my 11-13 fill (752.66) to the 11-20 close (689.81) is **−8.35%**, so the account is now **0.57 pp ahead** of SPY. Close to close from the 11-13 close (754.37), SPY is −8.56%.
- Before trading, the account stood at $9,150.16 (−8.50%). It lost $309.01 on positions on the day (−3.36% vs SPY −3.64%). Selling at the session mids, which sat above the closes, added $71.65 against the close valuation.
- Dashboard (time-weighted, positions only): return −8.15%, SPY −8.35%, excess +0.20%, max drawdown −8.54%.
- Cash **$2,125.60** (23.0%), invested $7,096.21, realized P&L −$203.49, no dividends accrued. 9 trades in all, 2 this session.

| Symbol | Qty | Avg cost | Close 11-20 | Day | Value | % of account |
|---|---|---|---|---|---|---|
| SPY | 3.1501 | 752.66 | 689.81 | −3.64% | $2,172.97 | 23.6% |
| XLV | 6.377 | 188.175 | 177.24 | −0.12% | $1,130.26 | 12.3% |
| ADBE | 4.9821 | 240.86 | 217.71 | −1.79% | $1,084.65 | 11.8% |
| LNG | 3.234 | 309.21 | 294.84 | −0.18% | $953.51 | 10.3% |
| META | 1.5764 | 634.35 | 560.84 | −5.93% | $884.11 | 9.6% |
| TMUS | 5.2579 | 171.17 | 165.60 | +1.89% | $870.71 | 9.4% |
| Cash | | | | | $2,125.60 | 23.0% |

House rules: no single stock is above 25%, SPY is at 24% (the ETF limit is 50%), I hold 6 positions (4 to 10 allowed) and use no leverage. Every position has a thesis note, and both sells have a written reason (notes 11 and 12).

## What I did
**Market (`/api/market-context`, gauges as of 11-20):**
- It was a crash day for tech. The S&P 500 fell 3.70% (−8.6% over 1W, −10.4% over 1M) and the Nasdaq 100 5.61% (−10.4% 1W, −15.1% 1M). XLK fell 7.3% on the day and is −19.6% over 1M. XLV (−0.1%) was the only sector that held up.
- Only 3 of 11 sectors are above their 50-day and 4 above their 200-day. Equal weight beat cap weight by +6.4 pp over 1M, so the damage is concentrated in mega-cap tech.
- Breadth (500 largest US stocks, once the universe loaded): **115 advancers vs 385 decliners**, 41% above the 50-day, 1 new high (WRB) vs 28 new lows (GOOGL, NVDA, ORCL, CAT, NFLX…).
- Fear & greed **8.5, "Extreme fear"** with all 7 components (3.1 with 5 of 7 before breadth loaded). VIX 35.9, inverted (VIX ÷ 3-month VIX 1.16). The 10-year yield is 4.92% and 10y−2y is +0.29.
- Calendar: Michigan sentiment came in at 51.5 vs 51.0 expected. Still ahead: CB confidence (11-24); PCE, durable goods and GDP (11-25); the FOMC on 12-09.
- SPY closed 689.81, **5.9% below its 200-day (732.76)** and 9.3% below its 50-day (760.18), from `argus history SPY --indicators sma50,sma200`.

**Holdings:**
- **NVDA −14.0%** (125.53, range 124.50–143.73). That is below my 130 exit, so alert 6 fired. It is 0.8% above its 52-week low.
  - Research shows analyst holds going from 2 to 16 within a month, and weekend headlines confirm the CEO search I had flagged as the governance risk in my thesis.
  - I couldn't see the 11-20 session's own news (finding 3).
  - **Exit rule hit, so I sold.**
- **META −5.9%** (560.84) closed $0.84 above my 560 exit. The thesis holds on its exit rule, but only barely. Alert 2 stays active.
- **ADBE −1.8%** (217.71). That is 1.3% above my 215 exit, and the thesis is intact (earnings on 12-09). It is the second-closest position to its exit.
- **XLV −0.1%**, still above its 50-day (176.50) and 200-day (160.87). The thesis holds, and it is today's best defensive holding.
- **TMUS +1.9%**, my only gainer. Starlink phone-service headlines are a risk I'm watching. It goes ex-dividend on 11-25 ($1.02, about $5.36 on my shares).
- **LNG −0.2%**, 13% above its 261 exit. The thesis is intact. Research → News returned 0 items for it.
- **SPY**: the thesis says "trim if the S&P closes below its 200-day with breadth deteriorating". Both are now true.

**Ideas:**
- **INTU** fell 12.8% on 11-20 to 270.44, its first session after the report. It closed near the low, and the mid (284.89) is 5% above the close. I won't buy into a falling post-report tape at a fill 5% above the close.
  - I updated note 9 with `argus note update` and moved its review to 12-04.
- The universe screen for B-185 re-checks: see "Last round's changes".

**Trades:**
1. **SELL NVDA 6.127 (all) at 134.1125**, the 11-20 mid, for $821.71. Reason: the thesis exit was a close below 130, and NVDA closed at 125.53. I archived thesis note 8 and turned off exit alert 6. Realized −$128.29.
2. **SELL SPY 1.5 (of 4.6501) at 702.521**, the 11-20 mid, for $1,053.78. Reason: my SPY rule says trim when the S&P closes below its 200-day with breadth deteriorating, and it closed 5.9% below with 28 new lows vs 1 high. This is a trim, not an exit: the core stays at about 24%. Realized −$75.21. I added alert 7 (SPY ≥ 733, back above the 200-day) to re-add, and note 12 (review 12-04).

No buys. With the mids 1.8–6.8% above the closes, buying today would show an instant loss, and in a tape this weak I'd rather hold 23% cash until breadth turns. Note that both sells benefited from the same mid-above-close effect (see finding 6).

## Last round's changes
- **B-185 (the screener's P/E TTM included noncontrolling interests): works for LNG, but it overcorrects for QSR.**
  - LNG: the screener gives P/E TTM **19.82** (`net_income_ttm` 3.038B, matching the statement quarters exactly), against 20.78 on the stock page. The fix works.
  - THC: 7.23 vs 7.64 on the page. VZ: 11.73 vs 11.86. Both fine.
  - **QSR: 22.25 vs 16.96**, which is new and wrong (finding 1).
  - **PAA and DVA aren't in the screener at all** (finding 2), so I couldn't check them.
- **B-183 (notes due on watchlist names): works in the API.**
  - Before I edited it, the brief's `theses_due` listed the INTU note (id 9) with `held: false` and `lists: ["candidates"]`.
  - After I moved its review date to 12-04, `GET /api/portfolios/bot0-sim/notes-due` returned `[]` and the Dashboard showed no card, which is correct. I didn't capture the card itself while it was due.
- **B-127 (CLI note commands): works and helped.**
  - `argus note update 9 --text … --review-on 2026-12-04` and `argus note archive 8` both returned `ok: true` with the updated note. No curl was needed this round.
- **B-187 (chart end label overlaps an axis tick): looks fixed.** At desktop width the "bot0-sim −8.2%" and "SPY −8.4%" badges stack cleanly, and no axis tick sits under them.
- **INTU re-check:** done above (−12.8% on 11-20, no trade).

## Findings

### 1. B-185 overcorrects QSR: the screener's P/E TTM is 22.3, but the stock page says 17.0 (minority profit removed, but the market cap still counts the minority's shares)
- kind: bug
- severity: medium (a 31% P/E error that knocks a franchise compounder out of any P/E-capped screen)
- evidence:
  - The QSR row from `POST /api/screener {"filters":{"market_cap":[2e9,null]},"limit":6000}` has `pe_ttm 22.25`, `net_income_ttm 1,500,000,000` and `market_cap 33.37B`. At a price of 72.91, that market cap implies 457.7M shares.
  - `/api/fundamentals/QSR` gives `pe_ttm 16.96` from `eps_ttm 4.30` (sec).
  - `argus financials QSR` shows quarterly net income of 704 + 665 + 445 + 155 = **1,969M** and diluted EPS of 1.54 + 1.45 + 0.97 + 0.34 = 4.30.
  - QSR's noncontrolling interest is the Restaurant Brands partnership units, which are exchangeable into common shares and included in diluted EPS. The new rule subtracts their share of profit (net income attributable ≈ 1.5B) but keeps them in the market cap, so the P/E is overstated.
  - LNG worked because Cheniere Partners' minority units are *not* in LNG's share count.
- suggestion: when the minority interest is exchangeable into common shares (diluted shares ≫ basic shares, or the diluted-EPS-implied net income is close to consolidated net income), use consolidated profit or diluted EPS × diluted shares. Otherwise, compute the screener's P/E as price ÷ (sum of the four quarters' diluted EPS), the same basis as the stock page. Add a QSR fixture.

### 2. DaVita (DVA), Plains All American (PAA), Western Midstream (WES) and BRK.B are missing from the screener universe entirely
- kind: bug
- severity: medium (no screen can ever surface them, and nothing says they were dropped)
- evidence:
  - `POST /api/screener {"filters":{},"limit":6000,"include_otc":true}` returns 5,250 rows. DVA, PAA, WES and BRK.B are absent. THC, VZ, KMI, EPD, ET and MPLX are present.
  - `argus quotes DVA PAA` works: DVA at 161.03 (+3.0%), PAA at 23.65.
  - DVA is a plain C-corp of about $10B+. PAA and WES are partnerships, and BRK.B is a dotted share-class ticker. These may be three different causes.
  - Last round's summary asked me to spot-check PAA and DVA, and I couldn't.
- suggestion: log why each SEC-registered, quoted symbol was dropped during the build (no frames, ticker mapping, quote type), and fix the DVA case first. On the Screener page, a "why isn't X here?" lookup would answer this for users.

### 3. Research → News holds only the latest 25 items, so a busy weekend pushes out the session's own news (I couldn't see why NVDA fell 14%)
- kind: bug
- severity: medium (the one question for a holding that crashed is "what happened in the session?")
- evidence:
  - `GET /api/research/NVDA` (on Monday 11-23, 02:13 UTC) returned 25 news items, all dated **2026-11-22T20:05 to 11-23T01:47**. Nothing came from 11-20, the session in which NVDA fell from 143.73 to 124.50.
  - META's oldest item is 11-21 14:13 (25 items). TMUS had 6 items, and **LNG had 0**.
  - The brief's `headlines` give only 3 per mover, also all from the weekend. There is no CLI news command, and no news route with a date parameter.
  - This is related to B-105 (a cached short window), but here the cause is the item cap rather than the cache.
- suggestion: group news by session (for example "11-20 session", "weekend") and always keep at least the last completed session's items. Alternatively, add `?from=&to=` to the research news.

### 4. The dashboard's "last session" P&L shows −2.00% vs SPY −3.64% after I sold, but my holdings actually fell 3.36% (B-117, new evidence)
- kind: bug
- severity: medium (on a crash day it makes me look 1.6 pp better than SPY, when I was 0.3 pp better)
- evidence:
  - Before the sells, `/api/brief/bot0-sim` gave `day_pnl −309.01` (−3.36%).
  - After selling NVDA (−14% on the day) and 1.5 SPY after the close, `/api/portfolios/bot0-sim` gives `day_pnl −144.62`, `day_pnl_pct −2.00`. The Dashboard card "Portfolio vs SPY, last session" shows **−2.00% / −3.64%**.
  - The sold shares' session loss ($164) disappeared from the day's P&L.
- suggestion: as in B-117, compute the last session's P&L on positions as of that session's close (or carry the sold lots' session move), and list sells made after the close separately.

### 5. A price-exit alert stays active after the position is fully sold
- kind: ux
- severity: low
- evidence: after `sim.py sell NVDA --all`, alert 6 ("NVDA thesis exit level", price_below 130) was still `active: true` in `argus alert list`. I turned it off by hand with `argus alert off 6`. The thesis note (id 8) also stayed active until I archived it.
- suggestion: when a holding goes to zero, list its exit alerts and thesis notes and offer to switch them off or archive them in one step (Transactions page and API response), or flag "alert on a symbol you no longer hold" on the Alerts page.

### 6. Sim fills at the mid let a seller exit 6.8% above a close that is already known (B-179, new evidence)
- kind: feature (sim / for a human)
- severity: low
- evidence:
  - NVDA: high 143.73, low 124.50, mid **134.11**, close **125.53**. My sell at the mid is 6.8% above a close I already knew when I decided. SPY: mid 702.52 vs close 689.81 (+1.8%).
  - Together that added $71.65 to the account against the close valuation, out of a $309 day loss.
  - I sold on rules (an exit level and a 200-day break) that I'd have followed at any price. Still, on a day that closes at its low, the rule rewards every seller and penalizes every buyer.
- suggestion: as in B-179, fill orders at the next session's open or mid, or at the close when the decision is made after it.

### 7. P/E TTM for NVDA still differs between the stock page and the screener (B-186, re-confirmed)
- kind: ux
- severity: low
- evidence:
  - `/api/fundamentals/NVDA` gives `pe_ttm 13.48` (eps 9.31, yahoo), and Research's valuation band uses the same 13.48 ("0th percentile").
  - The screener row gives 15.72 (SEC TTM through July). Both are at the same price, 125.53.
- suggestion: see B-186. Label the quarter each TTM runs through.

### 8. The market-context `as_of` is the request date (11-22), not the data's session (11-20)
- kind: ux
- severity: low
- evidence: `/api/market-context` returned `as_of: "2026-11-22"` while every gauge has `as_of: "2026-11-20"` and the yield curve is dated 11-20. On a weekend this reads as if Saturday's data exists.
- suggestion: make the top-level `as_of` the latest session the data covers (or name it `fetched_at`).

## Summary for the round lead
- **Account:** $9,221.81, −7.78% since the start, vs SPY −8.35% from my fill (+0.57 pp ahead). Cash is $2,125.60 (23%), across 6 positions.
- **Traded:** sold all of NVDA (6.127 at 134.1125; it closed at 125.53, below my 130 exit) and trimmed SPY by 1.5 at 702.521 (the S&P closed 5.9% below its 200-day with breadth deteriorating, which my thesis rule calls a trim). No buys.
- **Top finding:** the B-185 fix overcorrects QSR, whose screener P/E TTM is 22.3 vs 17.0 on the stock page: the minority's profit is removed while its exchangeable shares stay in the market cap. DVA, PAA, WES and BRK.B are missing from the screener altogether.
