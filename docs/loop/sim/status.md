# Trader bot: paper account

Play money, started with $10,000.00. Orders fill at the middle of the last US session's range, (high + low) / 2; positions are valued at its close. No trades on days without a new session. Rewritten by `scripts/sim.py report` at the end of every round; the history is in `equity.csv`.

**As of the 2026-12-04 close**

| | |
|---|---|
| Account value | **$9,525.68** (-4.74% since the start) |
| SPY over the same sessions | -3.49% |
| Change since the previous session | −$37.68 |
| Cash | $3.78 |
| Invested (market value) | $9,514.68 |
| Realized P&L | −$282.94 |
| Dividends accrued, not yet recorded | $7.22 |
| Trades so far | 16 |

## Positions

| Symbol | Shares | Avg cost | Close | Value | Weight | Unrealized |
|---|---:|---:|---:|---:|---:|---:|
| SPY | 5.5525 | 743.96 | 728.08 | $4,042.66 | 42.4% | −$88.17 (-2.13%) |
| ADBE | 4.9821 | 240.86 | 218.60 | $1,089.09 | 11.4% | −$110.90 (-9.24%) |
| LNG | 3.234 | 309.21 | 324.61 | $1,049.79 | 11.0% | +$49.80 (+4.98%) |
| META | 1.5764 | 634.35 | 625.70 | $986.35 | 10.4% | −$13.64 (-1.36%) |
| TMUS | 5.2579 | 171.17 | 168.17 | $884.22 | 9.3% | −$15.77 (-1.75%) |
| INTU | 2.8563 | 280.07 | 276.65 | $790.20 | 8.3% | −$9.78 (-1.22%) |
| XLV | 3.627 | 188.18 | 185.38 | $672.37 | 7.1% | −$10.14 (-1.49%) |
| Cash | | | | $3.78 | 0.0% | |

## Trades for the 2026-12-04 session

None.

## Last 30 sessions

| Session | Account value | Return | SPY | Cash |
|---|---:|---:|---:|---:|
| 2026-12-04 | $9,525.68 | -4.74% | -3.49% | $3.78 |
| 2026-12-03 | $9,563.36 | -4.37% | -2.01% | $3.78 |
| 2026-12-02 | $9,675.43 | -3.25% | -2.06% | $7.68 |
| 2026-12-01 | $9,645.16 | -3.55% | -2.03% | $7.68 |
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
