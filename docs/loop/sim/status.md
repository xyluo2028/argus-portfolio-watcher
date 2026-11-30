# Trader bot: paper account

Play money, started with $10,000.00. Orders fill at the middle of the last US session's range, (high + low) / 2; positions are valued at its close. No trades on days without a new session. Rewritten by `scripts/sim.py report` at the end of every round; the history is in `equity.csv`.

**As of the 2026-11-27 close**

| | |
|---|---|
| Account value | **$9,564.78** (-4.35% since the start) |
| SPY over the same sessions | -3.45% |
| Change since the previous session | +$119.28 |
| Cash | $25.69 |
| Invested (market value) | $9,532.94 |
| Realized P&L | −$203.49 |
| Dividends accrued, not yet recorded | $6.15 |
| Trades so far | 12 |

## Positions

| Symbol | Shares | Avg cost | Close | Value | Weight | Unrealized |
|---|---:|---:|---:|---:|---:|---:|
| SPY | 3.9783 | 746.77 | 728.32 | $2,897.48 | 30.3% | −$73.41 (-2.47%) |
| XLV | 6.377 | 188.18 | 184.20 | $1,174.64 | 12.3% | −$25.35 (-2.11%) |
| ADBE | 4.9821 | 240.86 | 234.79 | $1,169.75 | 12.2% | −$30.24 (-2.52%) |
| META | 1.5764 | 634.35 | 628.96 | $991.49 | 10.4% | −$8.50 (-0.85%) |
| LNG | 3.234 | 309.21 | 305.04 | $986.50 | 10.3% | −$13.49 (-1.35%) |
| TMUS | 5.2579 | 171.17 | 170.19 | $894.84 | 9.4% | −$5.15 (-0.57%) |
| INTU | 2.8563 | 280.07 | 271.94 | $776.74 | 8.1% | −$23.23 (-2.90%) |
| NVDA | 4.2627 | 164.22 | 150.49 | $641.49 | 6.7% | −$58.51 (-8.36%) |
| Cash | | | | $25.69 | 0.3% | |

## Trades for the 2026-11-27 session

| Side | Symbol | Shares | Mid price | Amount | Why |
|---|---|---:|---:|---:|---|
| BUY | SPY | 0.8282 | 724.38 | $599.94 | Partial SPY re-add with idle cash: breadth turned (60% of top 500 above 50d, 0 new lows, F&G 29 of 7 parts); price trigger 733 not yet met so no selling to fund it (thesis note) |

## Last 30 sessions

| Session | Account value | Return | SPY | Cash |
|---|---:|---:|---:|---:|
| 2026-11-27 | $9,564.78 | -4.35% | -3.45% | $25.69 |
| 2026-11-25 | $9,445.50 | -5.55% | -4.99% | $625.63 |
| 2026-11-24 | $9,451.25 | -5.49% | -4.72% | $625.63 |
| 2026-11-23 | $9,436.78 | -5.63% | -4.25% | $1,425.60 |
| 2026-11-20 | $9,221.81 | -7.78% | -8.56% | $2,125.60 |
| 2026-11-19 | $9,459.17 | -5.41% | -5.10% | $250.11 |
| 2026-11-18 | $9,645.73 | -3.54% | -3.20% | $250.11 |
| 2026-11-17 | $9,795.79 | -2.04% | -2.91% | $1,200.11 |
| 2026-11-16 | $9,933.04 | -0.67% | -1.91% | $1,200.11 |
| 2026-11-13 | $10,033.40 | +0.33% | +0.00% | $2,100.10 |

To look at this account in your own Argus: sign in as the bot's account there, open **Data**, and restore `docs/loop/sim/bot0.json` (it replaces only that account's records).
