# Trader bot: paper account

Play money, started with $10,000.00. Orders fill at the middle of the last US session's range, (high + low) / 2; positions are valued at its close. No trades on days without a new session. Rewritten by `scripts/sim.py report` at the end of every round; the history is in `equity.csv`.

**As of the 2026-12-11 close**

| | |
|---|---|
| Account value | **$9,391.03** (-6.09% since the start) |
| SPY over the same sessions | -6.51% |
| Change since the previous session | −$0.09 |
| Cash | $1,059.95 |
| Invested (market value) | $8,323.86 |
| Realized P&L | −$431.04 |
| Dividends accrued, not yet recorded | $7.22 |
| Trades so far | 20 |

## Positions

| Symbol | Shares | Avg cost | Close | Value | Weight | Unrealized |
|---|---:|---:|---:|---:|---:|---:|
| SPY | 3.9525 | 740.44 | 705.29 | $2,787.66 | 29.7% | −$138.92 (-4.75%) |
| XLV | 6.3215 | 187.06 | 179.46 | $1,134.46 | 12.1% | −$48.05 (-4.06%) |
| META | 1.5764 | 634.35 | 687.34 | $1,083.52 | 11.5% | +$83.53 (+8.35%) |
| LNG | 3.234 | 309.21 | 309.21 | $999.99 | 10.6% | −$0.00 (-0.00%) |
| TMUS | 5.2579 | 171.17 | 158.27 | $832.17 | 8.9% | −$67.83 (-7.54%) |
| INTU | 2.8563 | 280.07 | 277.49 | $792.59 | 8.4% | −$7.38 (-0.92%) |
| NXPI | 2.7519 | 254.36 | 252.00 | $693.48 | 7.4% | −$6.50 (-0.93%) |
| Cash | | | | $1,059.95 | 11.3% | |

## Trades for the 2026-12-11 session

| Side | Symbol | Shares | Mid price | Amount | Why |
|---|---|---:|---:|---:|---|
| BUY | NXPI | 2.7519 | 254.36 | $699.98 | Starter per note 39 trigger (close 252.00 > 12-10 close 251.26, XLK up, off its low). Thesis note 42: cycle recovery, fwd P/E 13.7, target 301. Exit close < 232. |

## Last 30 sessions

| Session | Account value | Return | SPY | Cash |
|---|---:|---:|---:|---:|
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
