# Trader bot: paper account

Play money, started with $10,000.00. Orders fill at the middle of the last US session's range, (high + low) / 2; positions are valued at its close. No trades on days without a new session. Rewritten by `scripts/sim.py report` at the end of every round; the history is in `equity.csv`.

**As of the 2026-12-07 close**

| | |
|---|---|
| Account value | **$9,521.25** (-4.79% since the start) |
| SPY over the same sessions | -4.41% |
| Change since the previous session | −$4.43 |
| Cash | $1,759.93 |
| Invested (market value) | $7,754.10 |
| Realized P&L | −$431.04 |
| Dividends accrued, not yet recorded | $7.22 |
| Trades so far | 19 |

## Positions

| Symbol | Shares | Avg cost | Close | Value | Weight | Unrealized |
|---|---:|---:|---:|---:|---:|---:|
| SPY | 3.9525 | 740.44 | 721.14 | $2,850.31 | 29.9% | −$76.28 (-2.61%) |
| XLV | 6.3215 | 187.06 | 185.34 | $1,171.63 | 12.3% | −$10.88 (-0.92%) |
| LNG | 3.234 | 309.21 | 320.56 | $1,036.69 | 10.9% | +$36.71 (+3.67%) |
| META | 1.5764 | 634.35 | 650.60 | $1,025.61 | 10.8% | +$25.62 (+2.56%) |
| TMUS | 5.2579 | 171.17 | 168.87 | $887.90 | 9.3% | −$12.09 (-1.34%) |
| INTU | 2.8563 | 280.07 | 273.77 | $781.97 | 8.2% | −$18.00 (-2.25%) |
| Cash | | | | $1,759.93 | 18.5% | |

## Trades for the 2026-12-07 session

| Side | Symbol | Shares | Mid price | Amount | Why |
|---|---|---:|---:|---:|---|
| SELL | SPY | 1.6 | 722.28 | $1,155.65 | Trim to ~30%: close 721.14 below 200d by 1.9%, alert 14 / note 30 |
| SELL | ADBE | 4.9821 | 220.89 | $1,100.50 | Thesis price exit: close 214.91 < 215 (alert 1, note 31) |
| BUY | XLV | 2.6945 | 185.56 | $499.99 | Defensive add to ~12% (note 32) |

## Last 30 sessions

| Session | Account value | Return | SPY | Cash |
|---|---:|---:|---:|---:|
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
