# Trader bot: paper account

Play money, started with $10,000.00. Orders fill at the middle of the last US session's range, (high + low) / 2; positions are valued at its close. No trades on days without a new session. Rewritten by `scripts/sim.py report` at the end of every round; the history is in `equity.csv`.

**As of the 2026-11-24 close**

| | |
|---|---|
| Account value | **$9,451.25** (-5.49% since the start) |
| SPY over the same sessions | -4.72% |
| Change since the previous session | +$14.47 |
| Cash | $625.63 |
| Invested (market value) | $8,825.62 |
| Realized P&L | −$203.49 |
| Dividends accrued, not yet recorded | $0.00 |
| Trades so far | 11 |

## Positions

| Symbol | Shares | Avg cost | Close | Value | Weight | Unrealized |
|---|---:|---:|---:|---:|---:|---:|
| SPY | 3.1501 | 752.66 | 718.78 | $2,264.23 | 24.0% | −$106.73 (-4.50%) |
| XLV | 6.377 | 188.18 | 184.72 | $1,177.96 | 12.5% | −$22.03 (-1.84%) |
| ADBE | 4.9821 | 240.86 | 232.08 | $1,156.25 | 12.2% | −$43.74 (-3.65%) |
| LNG | 3.234 | 309.21 | 296.01 | $957.30 | 10.1% | −$42.69 (-4.27%) |
| META | 1.5764 | 634.35 | 589.82 | $929.79 | 9.8% | −$70.20 (-7.02%) |
| TMUS | 5.2579 | 171.17 | 167.30 | $879.65 | 9.3% | −$20.35 (-2.26%) |
| INTU | 2.8563 | 280.07 | 279.42 | $798.11 | 8.4% | −$1.87 (-0.23%) |
| NVDA | 4.2627 | 164.22 | 155.38 | $662.34 | 7.0% | −$37.66 (-5.38%) |
| Cash | | | | $625.63 | 6.6% | |

## Trades for the 2026-11-24 session

| Side | Symbol | Shares | Mid price | Amount | Why |
|---|---|---:|---:|---:|---|
| BUY | INTU | 2.8563 | 280.07 | $799.97 | Starter 8.5%: post-report base held above 270 for 3 sessions, relative strength on 11-24 (+1.4% vs NDX -2.0%), P/E TTM ~15 (0th pct), fwd ~10.4. Thesis note 14; exit close < 262. |

## Last 30 sessions

| Session | Account value | Return | SPY | Cash |
|---|---:|---:|---:|---:|
| 2026-11-24 | $9,451.25 | -5.49% | -4.72% | $625.63 |
| 2026-11-23 | $9,436.78 | -5.63% | -4.25% | $1,425.60 |
| 2026-11-20 | $9,221.81 | -7.78% | -8.56% | $2,125.60 |
| 2026-11-19 | $9,459.17 | -5.41% | -5.10% | $250.11 |
| 2026-11-18 | $9,645.73 | -3.54% | -3.20% | $250.11 |
| 2026-11-17 | $9,795.79 | -2.04% | -2.91% | $1,200.11 |
| 2026-11-16 | $9,933.04 | -0.67% | -1.91% | $1,200.11 |
| 2026-11-13 | $10,033.40 | +0.33% | +0.00% | $2,100.10 |

To look at this account in your own Argus: sign in as the bot's account there, open **Data**, and restore `docs/loop/sim/bot0.json` (it replaces only that account's records).
