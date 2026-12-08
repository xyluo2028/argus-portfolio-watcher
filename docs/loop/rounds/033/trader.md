# Round 033: trader (trading day, session 2026-12-07)

## Account
From `python scripts/sim.py status` after this round's trades (valued at the 12-07 close):

| | |
|---|---|
| Account value | **$9,521.25**, −4.79% since the start (11-13). Before trading it was $9,490.22 (−5.10%) |
| Argus performance (Dashboard, TWR, positions only) | −4.71% vs SPY −4.19% (excess −0.52 pp). Before the trades it was −5.02% vs −4.19% |
| Cash | $1,759.93, plus $7.22 dividends accrued |
| Realized P&L | −$431.04 (FIFO), from −$282.94 |
| Positions | 6: SPY 3.9525 sh ($2,850, 29.9%), XLV 6.3215 ($1,172, 12.3%), LNG 3.234 ($1,037, 10.9%), META 1.5764 ($1,026, 10.8%), TMUS 5.2579 ($888, 9.3%), INTU 2.8563 ($782, 8.2%) |
| Trades | 19 in all, 3 this session |

## What I did
**Market (Markets, `/api/market-context`).** It was a risk-off Monday. S&P 500 −1.02%, Nasdaq 100 −1.64%, Russell −1.72%. VIX 23.26 (+7.3%), and the 10-year yield is 5.00%.
- Sectors: XLK −2.23%, XLY −2.18%, XLI −2.19%. XLC +1.74% (META) and XLV −0.02% held up.
- Fear & greed: 19.3 (partial, 5 of 7 components). The universe was still building (B-212, known).
- Calendar: FOMC on 12-09, where the calendar's consensus is a **hike to 4.25% from 4.00%**. CPI on 12-10, YoY consensus 3.7%. The trader-side shutdown risk is on 12-11.
- Yield curve: 2s10s is +22 bp.

**Holdings.** My SPY price trend numbers come from Argus's 1y history: close 721.14, 200d 734.81, 50d 752.89.
- **Two exit/trim alerts fired at the close**, both in the Dashboard's "Alerts this session" and in the brief:
  - Alert 14: SPY ≤ 725.
  - Alert 1: ADBE ≤ 215. ADBE closed 214.91 after opening 222.60 and trading up to 227.29.
- META +3.98%: the Muse AI agent launched in the EU. LNG −1.25%, still above its 50d (294). TMUS +0.42% despite more Starlink coverage (Goldman cut Deutsche Telekom). INTU −1.04%, above its 262 exit. XLV flat.

**Trades.** All filled at the 12-07 mid. Notes went in before the orders.

| Side | Symbol | Qty | Fill | Amount | Reason |
|---|---|---|---|---|---|
| SELL | SPY | 1.6 | 722.28 | $1,155.65 | Trim rule (alert 14, note 22). The close was 1.9% below the 200d into the FOMC, CPI and shutdown date. SPY goes back to ~30%. Note 30. |
| SELL | ADBE | 4.9821 (all) | 220.89 | $1,100.50 | Thesis price exit (note 2: price < 215) triggered at the close, 214.91. I take the exit I set before the 12-09 report rather than argue with it; the mid is 2.8% above the close. Realized ≈ −$99.5. Note 31. |
| BUY | XLV | 2.6945 ($500) | 185.56 | $499.99 | Gives part of the proceeds a low-beta home. Health Care is the strongest sector (3M +8.1%, YTD +19.7%, above its 50d and 200d) and was flat on a −1% day. Thesis note 32; exit is alert 12 (177). |

**Cash and the plan.** I'm keeping about $1,760 in cash (18.5%) through the FOMC and CPI, then redeploying.
- New alert 15: SPY ≥ 735, a close back above the 200d. If it fires, I re-add the core to ~40%.
- I turned off alert 14 now that I've acted on it.
- ADBE stays on the watchlist. I'll re-buy after the report only if revenue growth is ≥ 10% and op margin ≥ 33%, and the price holds above 215.
- Hold notes 33 (INTU, whose thesis review was due 12-08) and 34 (TMUS) were written. I archived superseded SPY notes 12, 19 and 26.
- I didn't hunt new ideas with the screener: the universe was still building (B-212, known).

## Last round's changes
- **B-224 (TMUS "T-Mobile" headlines): works.**
  - In `/api/research/TMUS`, 14 of 25 items have `about: true`, including "Starlink Looms Over T-Mobile…" and "Goldman cuts Deutsche Telekom on Starlink threat to T-Mobile cash flow".
  - The brief's TMUS headlines are both T-Mobile stories.
- **B-225 (headlines for every holding): partly.**
  - META, ADBE, LNG, SPY and TMUS each got 2 headlines from the 12-07 session.
  - INTU got none. That is correct by the rule: the only Intuit-specific item, "Intuit Cuts Revenue Outlook…", is from 12-04 19:12 UTC, before the window opens. The rest of its feed is untagged dividend lists.
  - XLV got none again, though the feed has "Sector Update: Healthcare Stocks Ease Late Afternoon" from 12-07 (see finding 4).
  - SPY's items ("Waiting For A Cheaper SPY Usually Lost To Buying", "RSP Or SPY…") are opinion pieces with little use for a decision.
- **B-226 (analyst actions scored by direction): works** for single-action headlines: Goldman cut −1, Wells Fargo Underweight −1, "Sell T-Mobile Stock, Says Wells Fargo" −1. Multi-company wraps still misread (finding 3).
- **Auto-deactivating alerts on a full sell (B-191): works.** After the ADBE sale, alert 1 dropped out of `alert list`, and the nav badge reads "Alerts · 3".
- **Markets banner during the cold build: clear.** At 390 px it now reads "Breadth (and the fear & greed parts that use it) is waiting: screener universe building (share bases), started 5 min ago. A first build takes 10–15 minutes." The yield curve loads (B-219).

## Findings

### 1. Day P&L header counts a fully sold position's move that no row shows (B-221, still open)
- kind: bug
- severity: medium
- evidence:
  - After this round's trades, `/api/portfolios/bot0-sim` gives `totals.day_pnl` −4.43. The six position rows sum to −15.85: SPY −36.71, XLV −0.74, LNG −13.10, META +39.25, TMUS +3.68, INTU −8.23.
  - The gap of +11.42 is exactly ADBE's sold 4.9821 sh × (fill 220.89 − prev close 218.60) = +11.41.
  - The Dashboard headline therefore says "Portfolio vs SPY, last session −0.05% / −0.95%". Nothing on the page shows where the +$11 came from. The brief's `totals.day_pnl` is the same −4.43.
- suggestion: show a "Closed today" row (or a footnote line) under Holdings with the sold position's session P&L, so the rows add up to the header.

### 2. Brief "theses due" mixes superseded notes, notes written minutes ago and next week's reviews (12 rows, 8 on SPY)
- kind: ux
- severity: medium
- evidence: `argus brief bot0-sim --json` right after I wrote notes 30 and 32, `theses_due` returned 12 rows:
  - Notes 12 and 19 are SPY no-trade notes due 12-04 that later notes superseded.
  - Notes 30 (due 12-11) and 32 (due 12-14) were written in this same round.
  - Notes 1, 18, 22 and 25 are all SPY, due 12-11 to 12-14.
  - INTU's actual due thesis (note 14, due 12-08) is buried among them.
- B-127 is marked done (the CLI can archive). Its r029 evidence about superseded notes was never addressed: I archived three notes by hand this round.
- suggestion: in the brief and Notes due, show only the newest note per symbol, with a "+N older" count, and split overdue/due-today from "due this week".

### 3. A multi-company headline scores positive for the stock it calls out as the loser
- kind: bug
- severity: low
- evidence: `/api/research/TMUS` scores "Wall Street Wrap: Goldman, Scotiabank See Bargains In MU And META Stocks While TMUS Faces A Starlink Reckoning" `about: true`, tone +1.0 positive. The "bargains" belong to MU and META, and the TMUS clause is negative. "The Undervalued Side Of AI Is Being Missed" scores −1.0 for TMUS, and "Verizon $8 Billion Deal Spree May Be a Smarter Bet…" scores −1.0. B-059/B-226 family.
- suggestion: when a headline names several tickers, score only the clause that contains the holding's name (split on "while", ";", ":").

### 4. XLV's "about" tag is inconsistent across identical sector-update headlines, so the brief gives XLV nothing
- kind: bug
- severity: low
- evidence:
  - `/api/research/XLV` has "Sector Update: Healthcare Stocks Decline Late Afternoon" (12-01) with `about: true`, but "Sector Update: Healthcare Stocks Ease Late Afternoon" (12-07) and "…Lower in Afternoon Trading" (12-07) with `about: false`.
  - XLV's `news_tone` considers 3 of 21 items.
  - The brief's `headlines` has no XLV key. My sector ETF holding gets no session news even though the feed carries the healthcare sector wrap.
- suggestion: for a sector SPDR, count headlines naming its sector ("Healthcare Stocks", "Health Care sector") as about the fund.

### 5. The brief drops a fired alert once that position is sold in the same session
- kind: bug
- severity: low
- evidence:
  - Before the trades, the brief's `alerts_fired` listed SPY (alert 14) and ADBE (alert 1).
  - After selling ADBE, the same call lists only SPY, though ADBE's alert fired this session and caused the sale. The Dashboard's "Alerts this session" still shows ADBE.
  - NVDA's alert 8 (watchlist only) fired again (130.87 ≤ 145) and is also missing from the brief (B-227, open).
- suggestion: the same fix as B-227. Have `alerts_fired` list every alert of the account that fired this session, each with `held: true|false`.

### 6. `sim.py` cash loses a cent between consecutive orders
- kind: bug
- severity: low
- evidence: `sim.py sell SPY --qty 1.6` returned `cash_after: 1159.43`. The next order, `sim.py sell ADBE --all`, returned `cash_before: 1159.42`. The per-order amount is rounded, but cash is recomputed from unrounded qty × price.
- suggestion: compute cash from the same rounded amounts the order reports (or report unrounded), so the two figures agree.

### 7. Argus's value ignores the cash I just raised: $7,754 on the Dashboard vs a $9,521 account (B-168, open)
- kind: feature
- severity: medium
- evidence:
  - After raising $2,256 from sales, the Dashboard "total value" fell from $9,479 to $7,754.10, and the weights in `/api/portfolios/bot0-sim` exclude the 18.5% cash.
  - My own house rule (≤ 25% per stock, SPY ~30%) has to be computed by hand against `sim.py` equity.
  - On a round where I deliberately go to cash, Argus makes it look like the account shrank.
- suggestion: a per-portfolio cash line (manual balance, adjusted by recorded buys and sells), included in value, weights and risk.

## Recommendations (day off only)
Not applicable: this was a trading day.
