# Trader bot: paper account

Play money, started with $10,000.00. Orders fill at the middle of the last US session's range, (high + low) / 2; positions are valued at its close. No trades on days without a new session. Rewritten by `scripts/sim.py report` at the end of every round; the history is in `equity.csv`.

**As of the 2026-11-25 close**

| | |
|---|---|
| Account value | **$9,444.71** (-5.55% since the start) |
| SPY over the same sessions | -4.99% |
| Change since the previous session | −$6.54 |
| Cash | $625.63 |
| Invested (market value) | $8,813.71 |
| Realized P&L | −$203.49 |
| Dividends accrued, not yet recorded | $5.36 |
| Trades so far | 11 |

## Positions

| Symbol | Shares | Avg cost | Close | Value | Weight | Unrealized |
|---|---:|---:|---:|---:|---:|---:|
| SPY | 3.1501 | 752.66 | 716.70 | $2,257.68 | 23.9% | −$113.28 (-4.78%) |
| XLV | 6.377 | 188.18 | 183.68 | $1,171.33 | 12.4% | −$28.66 (-2.39%) |
| ADBE | 4.9821 | 240.86 | 232.83 | $1,159.98 | 12.3% | −$40.01 (-3.33%) |
| LNG | 3.234 | 309.21 | 301.99 | $976.64 | 10.3% | −$23.35 (-2.34%) |
| META | 1.5764 | 634.35 | 609.89 | $961.43 | 10.2% | −$38.56 (-3.86%) |
| TMUS | 5.2579 | 171.17 | 166.25 | $874.13 | 9.3% | −$25.87 (-2.87%) |
| INTU | 2.8563 | 280.07 | 271.72 | $776.11 | 8.2% | −$23.86 (-2.98%) |
| NVDA | 4.2627 | 164.22 | 149.30 | $636.42 | 6.7% | −$63.58 (-9.08%) |
| Cash | | | | $625.63 | 6.6% | |

## Trades for the 2026-11-25 session

None.

## Last 30 sessions

| Session | Account value | Return | SPY | Cash |
|---|---:|---:|---:|---:|
| 2026-11-25 | $9,444.71 | -5.55% | -4.99% | $625.63 |
| 2026-11-24 | $9,451.25 | -5.49% | -4.72% | $625.63 |
| 2026-11-23 | $9,436.78 | -5.63% | -4.25% | $1,425.60 |
| 2026-11-20 | $9,221.81 | -7.78% | -8.56% | $2,125.60 |
| 2026-11-19 | $9,459.17 | -5.41% | -5.10% | $250.11 |
| 2026-11-18 | $9,645.73 | -3.54% | -3.20% | $250.11 |
| 2026-11-17 | $9,795.79 | -2.04% | -2.91% | $1,200.11 |
| 2026-11-16 | $9,933.04 | -0.67% | -1.91% | $1,200.11 |
| 2026-11-13 | $10,033.40 | +0.33% | +0.00% | $2,100.10 |

To look at this account in your own Argus: sign in as the bot's account there, open **Data**, and restore `docs/loop/sim/bot0.json` (it replaces only that account's records).
