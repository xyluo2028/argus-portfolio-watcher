# Trader bot: paper account

Play money, started with $10,000.00. Orders fill at the middle of the last US session's range, (high + low) / 2; positions are valued at its close. No trades on days without a new session. Rewritten by `scripts/sim.py report` at the end of every round; the history is in `equity.csv`.

**As of the 2026-12-14 close**

| | |
|---|---|
| Account value | **$9,295.50** (-7.04% since the start) |
| SPY over the same sessions | -7.55% |
| Change since the previous session | −$95.53 |
| Cash | $2,719.80 |
| Invested (market value) | $6,567.66 |
| Realized P&L | −$518.19 |
| Dividends accrued, not yet recorded | $8.05 |
| Trades so far | 22 |

## Positions

| Symbol | Shares | Avg cost | Close | Value | Weight | Unrealized |
|---|---:|---:|---:|---:|---:|---:|
| SPY | 3.2025 | 737.58 | 697.43 | $2,233.52 | 24.0% | −$128.57 (-5.44%) |
| META | 1.5764 | 634.35 | 659.14 | $1,039.07 | 11.2% | +$39.08 (+3.91%) |
| LNG | 3.234 | 309.21 | 314.00 | $1,015.48 | 10.9% | +$15.49 (+1.55%) |
| TMUS | 5.2579 | 171.17 | 157.69 | $829.12 | 8.9% | −$70.88 (-7.88%) |
| INTU | 2.8563 | 280.07 | 276.06 | $788.51 | 8.5% | −$11.46 (-1.43%) |
| NXPI | 2.7519 | 254.36 | 240.55 | $661.97 | 7.1% | −$38.01 (-5.43%) |
| Cash | | | | $2,719.80 | 29.3% | |

## Trades for the 2026-12-14 session

| Side | Symbol | Shares | Mid price | Amount | Why |
|---|---|---:|---:|---:|---|
| SELL | SPY | 0.75 | 704.49 | $528.36 | Trim to ~24%: close 697.43 < 700 with weak breadth (note 44, alert 13) |
| SELL | XLV | 6.3215 | 178.99 | $1,131.49 | Exit: close below 50d (180.67) and health care out of the 1M top three (note 45) |

## Last 30 sessions

| Session | Account value | Return | SPY | Cash |
|---|---:|---:|---:|---:|
| 2026-12-14 | $9,295.50 | -7.04% | -7.55% | $2,719.80 |
| 2026-12-11 | $9,391.03 | -6.09% | -6.51% | $1,059.95 |
| 2026-12-10 | $9,391.12 | -6.09% | -6.74% | $1,759.93 |
| 2026-12-09 | $9,536.33 | -4.64% | -3.93% | $1,759.93 |
| 2026-12-08 | $9,572.97 | -4.27% | -3.98% | $1,759.93 |
| 2026-12-07 | $9,521.25 | -4.79% | -4.41% | $1,759.93 |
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
