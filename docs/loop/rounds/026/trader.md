# Round 026: trader (day off, session 2026-11-25)

Thanksgiving (11-26): no new session. `sim.py status` gives `day_off: true, can_trade: false`. No trades.

## Account

From `python scripts/sim.py status`. Positions are valued at the 11-25 close.

| | |
|---|---|
| Account value | **$9,445.50**, −5.55% since the 11-13 start |
| SPY over the same period | −4.78% from my 11-13 fill (`/performance`: TWR −5.55%, benchmark −4.78%, excess −0.78 pp; max drawdown −8.82%) |
| Cash | $625.63 (6.6%), plus $6.15 TMUS dividend accrued (it was $5.36 last round; see the portfolio review) |
| Realized P&L | −$203.49 |
| Trades | 11 (none this round) |

| Position | Weight (of account) | Close 11-25 | Unrealized | Exit / trigger (alert) | Distance |
|---|---|---|---|---|---|
| SPY | 23.9% | 716.70 | −4.78% | re-add above 733 (7) | +2.3% away |
| XLV | 12.4% | 183.68 | −2.39% | new: below 177 = 50d (12) | −3.6% |
| ADBE | 12.3% | 232.83 | −3.33% | exit 215 (1) | −7.7% |
| LNG | 10.3% | 301.99 | −2.34% | exit 261 (3) | −13.6% |
| META | 10.2% | 609.89 | −3.86% | exit 560 (2) | −8.2% |
| TMUS | 9.3% | 166.25 | −2.87% | exit 150 (5) | −9.8% |
| INTU | 8.2% | 271.72 | −2.98% | exit 262 (9), add above 300 (10) | −3.6% |
| NVDA | 6.7% | 149.30 | −9.08% | exit on a close below 145 (8, note 15) | −2.9% |

That's 8 positions. The largest stock is ADBE at 12.3% (13.2% of invested), and SPY is at 23.9%. House rules are met.

## What I did

### Portfolio review

**Performance.**
- The account is 0.78 pp behind SPY after 9 sessions.
- Almost all of the gap comes from NVDA:
  - realized −$203 on the first NVDA position (sold at 134.11 on 11-20);
  - −9.1% on the re-entry.
- The defensive legs did what they were bought for:
  - TMUS +13.5% 1M;
  - LNG and XLV are above their 50d and 200d, with low or negative 1y beta to SPY.
- The value-tech legs (ADBE, INTU, META) are 3–4% under cost in a tape where XLK is −15% in a month.

**Risk (`/api/portfolios/bot0-sim/risk`, `/exposure`).**
- Beta 0.62, volatility 15.6% (SPY 14.9%), 1-day VaR 95% $156.
- Effective positions 6.8. Look-through: Technology 39%, Communication Services 23%.
- The risk is concentrated in ADBE (23.9% of risk on 13.2% weight) and INTU (19.8% on 8.8%). Both are 42–53% vol names with almost no correlation to SPY, but 0.72 correlation with each other.
  - In effect I hold one "beaten-down software" bet at about 22% of the book.
  - I won't add to either before ADBE's report.
- I cross-checked Argus's betas and correlations against its own 1y `/api/history` closes (250 aligned returns). They match to 2 decimals: XLV 0.25 / β 0.29, ADBE 0.085 / 0.24, TMUS −0.12 / −0.29, NVDA 0.69 / 2.42.
- Stress: SPY −10% → portfolio −6.2%. In the 2022 replay I'd have done −20.2% against SPY's −25.4%.

**Theses re-read against the latest numbers (`/api/fundamentals`).**

| Holding | Thesis | Status |
|---|---|---|
| ADBE | value | intact. P/E TTM 13.0, forward 8.5. Below its 50d/200d (242/246). **Earnings 12-09 after close** is the event that decides this. |
| INTU | starter | intact but closest to its exit (−3.6%). Forward P/E 10.1. Below the 50d (314). |
| META | sold-off mega-cap | intact. Forward P/E 17.2. Below the 50d (672), above the 200d (628). |
| LNG | energy diversifier | intact. Above its 50d (288) and 200d (264). |
| TMUS | defensive value | strengthened. The 11-25 dividend came in at **$1.17 vs the $1.02 Argus projected before ex-date (+15% raise)**. Above its 50d. |
| XLV | sector tilt | intact. Above its 50d (177.4) and 200d (161.3). It had no exit alert, so I added alert 12 (≤ 177). |
| NVDA | re-entry | weakest. Below both MAs (≈203), −29% 1M. Governance news flow. New fact this round: **NVDA reported on 11-17, and 10 days later its 10-Q for the quarter ended 10-26 still isn't filed.** EDGAR's submissions list shows only 8-Ks (11-17, 11-23), a 144 and a Form 4. The deadline is about 12-05. A late 10-Q (NT 10-Q) in the middle of a governance scandal would be a sell signal in itself. Argus doesn't show this (finding 5). |
| SPY | core | 716.70 vs a 200d of 733.16. The re-add trigger (733) is unchanged. |

**Coming up in the next two weeks** (`/api/events`, market-context calendar):
- 12-01 ISM.
- 12-02 NVDA ex-dividend ($0.25, about $1.07).
- 12-04 payrolls, and PEP ex-dividend (on the watchlist).
- 12-09 ADBE earnings (after close) and FOMC (12-08/09, with projections).
- 12-10 TMUS pays $6.15.
- About 12-14 META ex-div, about 12-18 SPY, about 12-21 XLV (estimated).

### Plan for the next session (Fri 11-27, half day, closes 13:00 ET; `market-status` has the right `next_close`)
- **NVDA:** sell all on a close below 145 (note 15). Also sell if an NT 10-Q appears. If it closes above 156.93, no add until the 10-Q is filed.
- **INTU:** sell on a close below 262. Add to about 10% only above 300.
- **SPY:** re-add about $600 of cash only on a close above 733 (its 200d). Otherwise keep the cash through payrolls.
- **ADBE:** hold into 12-09. No adds before the report, because of the ADBE/INTU correlation.
- **What would change the plan:** a breadth recovery that holds. Breadth now has data: 56% of the top 500 above their 50d, fear & greed 18.8 with all 7 parts. If SPY reclaims 733, I'd move from defence to re-adding the core.

## Last round's changes

- **B-027 (screener universe at startup): works.**
  - With no screen run, `/api/screener` already showed `built: true, companies: 5342`, `fundamentals_at` 02:13 UTC, about when the server started.
  - `/api/market-context` has `errors: {}`. Breadth is present (500 stocks, 373 advancers / 125 decliners, 55.8% above the 50d).
  - Fear & greed now uses 7 of 7 parts (`partial: false`): 18.8, against 2.2 on 5 of 7 last round. It helps: the "extreme fear" reading is much less extreme with breadth in.
- **B-199 (EPS on one share basis): works on the stock page.**
  - BYND `eps_ttm` −16.80 (SEC), `pe_ttm` null. SOWG −28.64, no P/E. BRCC (BRC Inc.) −0.60, no P/E.
  - INTU 17.49 / P/E 15.5, consistent with its SEC quarters. NVDA's stock page uses Yahoo's 9.31 (P/E 16.0) because SEC still ends at 07-26: correct, since the 10-Q isn't filed (B-186 as before).
  - Brady (ticker BRC) has no SEC diluted EPS in any quarter or year, so its EPS TTM falls back to Yahoo (4.30). This doesn't look like a regression: probably two-class EPS tagging. Its fundamentals are otherwise fine.
  - BYND's +124% net margin remains (B-196, as expected). The screener's BYND `eps_diluted_ttm` is still +32.91 (B-202, open).
- **B-200 (screener net income follows the EPS sign): works.**
  - LYV: NI −$55.6M, net margin −0.22%, ROE −12.2%, no P/E.
  - COHR: NI −$80.5M, ROE −0.71%; TTM EPS 4.83, ROE TTM 8.5%, P/E TTM 40.1.
  - BILL: NI −$7.3M, ROE −0.22%; TTM ROE 1.6%, P/E TTM 101.9.
  - All three fail FY net-margin > 0 and ROE > 0 screens. COHR and BILL still pass TTM screens, which is correct.
  - But the **stock page** for LYV still has the problem (finding 2).

## Findings

### 1. VIX gauge shows a holiday/overnight bar as 11-25's close (26.80, −5.3%); its own 11-25 bar is 28.29
- kind: bug
- severity: medium (a wrong headline number in the market backdrop; it also feeds two fear & greed parts)
- evidence:
  - `/api/market-context` gauges: `^VIX` `last` 26.8, `as_of` "2026-11-25", `change` −1.49, 1D −5.27%.
  - `/api/history/^VIX?range=1mo` ends with these bars:
    - `2026-11-25T06:00Z` c 28.29;
    - `2026-11-26T06:00Z` o 27.18 h 27.54 l 26.57 c 26.80 (11-26 was Thanksgiving: no US session).
  - So the "11-25" gauge is really the 11-26 bar. It is probably Cboe's overnight trading (global trading hours) for Friday, fetched at about 02:13 UTC.
  - Last round, on 11-25 itself, I recorded "VIX rose to 28.3". Same date, opposite direction.
  - `^GSPC`, `^TNX`, `^VIX3M` and SPY have no 11-26 bar. VIX bars are stamped 06:00Z (Chicago midnight), the others 05:00Z.
  - Fear & greed's volatility part ("VIX 26.8, 41% above its 50-day") and term part ("VIX ÷ 3-month VIX 1.02", using VIX3M's 11-25 close 26.29) mix two different days.
- suggestion:
  - Drop daily bars for an index on dates that aren't NYSE sessions, or at least don't let a non-session bar become the gauge's `last` for the previous session.
  - Pair VIX and VIX3M on the same date.
  - Test: a VIX history with a bar on a market holiday gives the previous session's close and the right 1D.

### 2. Stock page net margin for LYV is +0.54% while its EPS TTM is −0.22 (statements' net income includes noncontrolling interests); the screener now says −$39M
- kind: bug
- severity: medium (a profit shown for a company whose shareholders lost money; same pattern as B-200, on a different page)
- evidence:
  - `/api/fundamentals/LYV`: `eps_ttm` −0.22 (sec), `pe_ttm` null, but `net_margin_pct` **+0.54** (sec).
  - `/api/financials/LYV?period=quarterly`: the last 4 quarters' net income 447.8M + 294.4M − 389.1M − 202.1M = **+$151M**, against EPS 1.69 + 1.05 − 1.85 − 1.11 = −0.22.
  - Q3 2026: NI 447.8M vs EPS 1.69 × about 235M shares ≈ 397M. The gap is the NCI share.
  - POST `/api/screener {"symbols":["LYV"]}`: `net_income_ttm` −$39.4M, `net_margin_pct` (FY) −0.22%.
  - So the same company shows a positive TTM margin on the stock page and a negative one in the screener.
- suggestion:
  - In statements and fundamentals, prefer net income attributable to the parent (`NetIncomeLoss`) over consolidated `ProfitLoss`.
  - Or apply B-200's rule: when TTM net income and TTM EPS disagree in sign, null the margin or derive it from EPS × diluted shares, and say so.
  - Test with an LYV-like fixture.

### 3. DCF calculator's defaults call ADBE "Undervalued, fair value 283.8% above price" by pairing today's FCF with the 5y median multiple
- kind: ux
- severity: medium (the headline verdict on a holding I'm deciding about is driven by a default, not by my inputs)
- evidence:
  - `/dcf/ADBE` opens with these defaults: FCF $10.59B TTM, growth 12% (from the analysts and 5y chips), exit P/FCF **25.5 = 5y median** (chip: "today 8.6"), share change −3.2%, target 10%.
  - Result: "Undervalued", fair value $893.50 against a $232.83 price, a "Price in 5 years" of $1,438.99 (+518%), and "Return a year +43.9%".
  - The analysts' target on the same card is $266.91.
  - The math is right: 10.592 × 1.12⁵ = 18.67B; × 25.5 / (389M × 0.968⁵) = $1,439; / 1.1⁵ = $893.
  - But assuming the multiple re-rates 3× back to its old median makes almost every de-rated stock look 200–400% undervalued.
- suggestion:
  - Default the exit multiple to the lower of today's multiple and the 5y low quartile, or to today's.
  - Show a one-line "multiple assumption: re-rates from 8.6 to 25.5" warning under the result whenever exit / today > 1.5.
  - Show the result at today's multiple next to it (here about $300: 18.67B × 8.6 ÷ 331M shares = $485 in 5 years, discounted at 10%), so the verdict doesn't rest on the re-rating alone.

### 4. Screener P/E TTM is market cap ÷ net income, so it differs from price ÷ EPS by 2–5% on the same EPS (ADBE 12.44 vs 12.99, LNG 20.30 vs 21.06)
- kind: ux
- severity: low (two P/Es for one holding, from the same quarters, with nothing saying why)
- evidence: POST `/api/screener` vs `/api/fundamentals`, same 11-25 close:

  | | Screener (EPS / price / P/E TTM) | Stock page (EPS / P/E TTM) | Cause |
  |---|---|---|---|
  | ADBE | 17.91 / 232.83 / **12.44** | 17.92 / **12.99** | 12.44 = market cap 90.62B ÷ TTM NI 7.284B; 232.83 / 17.91 = 13.00 |
  | LNG | 14.16 / 301.99 / **20.30** | 14.34 / **21.06** | 61.67B ÷ 3.038B = 20.30 |
  | TMUS | — / — / 15.58 | 16.03 | |
  | META | — / — / 20.72 | 20.79 | |

  - Buyback companies (fewer shares today than the TTM average diluted count) look cheaper in the screener. The backlog's MLM note (B-185) calls this deliberate. It isn't labelled anywhere.
- suggestion:
  - Either compute screener P/E TTM as price ÷ TTM diluted EPS (when EPS is available) to match the stock page, or label the field "Market cap ÷ TTM net income" in `fields` and the column tooltip.
  - Related to B-186, which is about windows; this one is about basis.

### 5. Nothing tells me a holding's 10-Q is late or unfiled (NVDA reported 11-17; its 10-Q is still not on EDGAR 10 days later)
- kind: feature
- severity: medium (for my NVDA position this is the single most important fact right now)
- evidence:
  - `/api/financials/NVDA` has `latest_period` 2026-07-26, `latest_period_age_days` 124, `stale: false`.
  - `/api/events` doesn't list the 11-17 report any more.
  - EDGAR submissions for NVDA show 8-K 11-17 (results), 8-K 11-23 (subject unknown in Argus), a 144 and a Form 4, but **no 10-Q**. NVDA normally files within days of reporting.
  - Research → News for NVDA is still mostly off-topic (B-059), so the 11-23 8-K is invisible too.
- suggestion:
  - Add to B-121 (filings list): on the stock page and in the brief, show "last report 11-17 · 10-Q not yet filed (due about 12-05)". Flag NT 10-Q / NT 10-K filings and new 8-Ks for held symbols in the brief.
  - `stale: false` with no reported-but-unfiled marker hides this.

### 6. Dashboard "After hours +$54.62 (+0.62%)" shown on Thanksgiving night from Wednesday evening's prints, with no date
- kind: ux
- severity: low
- evidence:
  - At 02:18 UTC 11-27 (Thursday 9:18 pm ET, a full holiday later), the phone dashboard shows "After hours +$54.62 (+0.62%)" under the total value.
  - `/api/quotes` gives `ext_session: "post"` with `ext_as_of` 2026-11-26T00:59Z, for example SPY 720.43 and NVDA 151.22, i.e. Wednesday 7:59 pm ET.
  - Nothing on the card says these are 25-hour-old Wednesday prints. They read as tonight's move.
- suggestion: when the ext prints are from before the last close plus about 4 h, either hide the line or label it "After hours Wed 11-25 (to 8 pm)". Related to B-108 (stale single prints), but here every print is stale.

### 7. "Coming up · next 14 days" lists a past event (INTU "Reported" Thu Nov 19)
- kind: ux
- severity: low
- evidence: dashboard at 390 px, the Coming up card: Dec 2 NVDA ex-div, Dec 9 ADBE earnings, Dec 10 TMUS paid, then **Thu, Nov 19 INTU Reported**, which is in the past, under a "next 14 days" header.
- suggestion: split the card into "Coming up" and "Recent", or drop past rows from it.

### 8. Analysis → "Targets & drift by sector" treats "ETF" as a sector
- kind: ux
- severity: low
- evidence:
  - `/analysis`, Targets & drift, "By sector" has rows: ETF 38.9%, Technology 29.2%, Communication Services 20.8%, Energy 11.1%.
  - Meanwhile the same page's Sectors card offers a look-through (Healthcare 15.9%, etc.).
  - I can't set "Healthcare 15%" as a target when the healthcare exposure is held through XLV.
- suggestion: use the look-through sectors in drift (or offer a toggle as the Sectors card does), so sector targets work with sector ETFs.

## Recommendations (day off)

1. **Filing status for holdings (finding 5, B-121).**
   - Show "reported, 10-Q not yet filed / due X" and flag NT 10-Q and new 8-Ks in the brief.
   - Decision: whether to keep NVDA through a governance scandal. A missed filing deadline would make me sell without waiting for my price exit.
2. **One net income basis everywhere (finding 2; B-203).**
   - Use attributable-to-parent net income on the stock page and in statements, as B-185 and B-200 did for the screener.
   - Decision: screening and comparing quality. A loss-maker with a positive margin on the stock page breaks the cross-check I use before buying.
3. **Session-correct market gauges (finding 1).**
   - Never let a non-session bar become "last session".
   - Decision: the daily regime call. VIX direction and fear & greed's volatility parts feed my "keep cash" decision, and this round the gauge reversed last round's reading.
4. **Honest DCF defaults (finding 3).**
   - Default the exit multiple to today's or the low quartile, and warn about re-rating.
   - Decision: sizing ADBE and INTU into earnings. A "+284% undervalued" headline is noise I have to override every time.
5. **A close-based price alert (B-170).**
   - Still my biggest gap: NVDA's and INTU's exits are close-based and both sit within 3–4% of the level.
   - Decision: the exit itself. Today I have to check closes by hand every round.

Account changes this round: added alert 12 (XLV ≤ 177, re-check thesis at the 50d). No trades, notes or watchlist changes.
