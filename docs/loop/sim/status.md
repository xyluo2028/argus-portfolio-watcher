# Trader bot: paper account

Play money, started with $10,000.00. Orders fill at the middle of the last US session's range, (high + low) / 2; positions are valued at its close. No trades on days without a new session. Rewritten by `scripts/sim.py report` at the end of every round; the history is in `equity.csv`.

**As of the 2026-11-30 close**

| | |
|---|---|
| Account value | **$9,561.65** (-4.38% since the start) |
| SPY over the same sessions | -2.84% |
| Change since the previous session | −$3.13 |
| Cash | $25.69 |
| Invested (market value) | $9,529.80 |
| Realized P&L | −$203.49 |
| Dividends accrued, not yet recorded | $6.15 |
| Trades so far | 12 |

## Positions

| Symbol | Shares | Avg cost | Close | Value | Weight | Unrealized |
|---|---:|---:|---:|---:|---:|---:|
| SPY | 3.9783 | 746.77 | 732.92 | $2,915.78 | 30.5% | −$55.11 (-1.86%) |
| XLV | 6.377 | 188.18 | 183.30 | $1,168.90 | 12.2% | −$31.09 (-2.59%) |
| ADBE | 4.9821 | 240.86 | 226.43 | $1,128.10 | 11.8% | −$71.89 (-5.99%) |
| LNG | 3.234 | 309.21 | 311.16 | $1,006.29 | 10.5% | +$6.31 (+0.63%) |
| META | 1.5764 | 634.35 | 633.47 | $998.60 | 10.4% | −$1.39 (-0.14%) |
| TMUS | 5.2579 | 171.17 | 169.10 | $889.11 | 9.3% | −$10.88 (-1.21%) |
| INTU | 2.8563 | 280.07 | 270.54 | $772.74 | 8.1% | −$27.23 (-3.40%) |
| NVDA | 4.2627 | 164.22 | 152.55 | $650.27 | 6.8% | −$49.72 (-7.10%) |
| Cash | | | | $25.69 | 0.3% | |

## Trades for the 2026-11-30 session

None.

## Last 30 sessions

| Session | Account value | Return | SPY | Cash |
|---|---:|---:|---:|---:|
| 2026-11-30 | $9,561.65 | -4.38% | -2.84% | $25.69 |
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
