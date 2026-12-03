# Trader bot: paper account

Play money, started with $10,000.00. Orders fill at the middle of the last US session's range, (high + low) / 2; positions are valued at its close. No trades on days without a new session. Rewritten by `scripts/sim.py report` at the end of every round; the history is in `equity.csv`.

**As of the 2026-12-02 close**

| | |
|---|---|
| Account value | **$9,675.43** (-3.25% since the start) |
| SPY over the same sessions | -2.06% |
| Change since the previous session | +$30.27 |
| Cash | $7.68 |
| Invested (market value) | $9,660.54 |
| Realized P&L | −$219.00 |
| Dividends accrued, not yet recorded | $7.22 |
| Trades so far | 14 |

## Positions

| Symbol | Shares | Avg cost | Close | Value | Weight | Unrealized |
|---|---:|---:|---:|---:|---:|---:|
| SPY | 4.684 | 745.28 | 738.86 | $3,460.82 | 35.8% | −$30.06 (-0.86%) |
| ADBE | 4.9821 | 240.86 | 222.81 | $1,110.06 | 11.5% | −$89.93 (-7.49%) |
| LNG | 3.234 | 309.21 | 326.09 | $1,054.58 | 10.9% | +$54.59 (+5.46%) |
| META | 1.5764 | 634.35 | 646.30 | $1,018.83 | 10.5% | +$18.84 (+1.88%) |
| TMUS | 5.2579 | 171.17 | 173.62 | $912.88 | 9.4% | +$12.88 (+1.43%) |
| INTU | 2.8563 | 280.07 | 276.53 | $789.85 | 8.2% | −$10.12 (-1.27%) |
| XLV | 3.627 | 188.18 | 183.84 | $666.79 | 6.9% | −$15.72 (-2.30%) |
| NVDA | 4.2627 | 164.22 | 151.72 | $646.74 | 6.7% | −$53.26 (-7.61%) |
| Cash | | | | $7.68 | 0.1% | |

## Trades for the 2026-12-02 session

None.

## Last 30 sessions

| Session | Account value | Return | SPY | Cash |
|---|---:|---:|---:|---:|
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
