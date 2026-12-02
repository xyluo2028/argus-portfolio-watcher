# Trader bot: paper account

Play money, started with $10,000.00. Orders fill at the middle of the last US session's range, (high + low) / 2; positions are valued at its close. No trades on days without a new session. Rewritten by `scripts/sim.py report` at the end of every round; the history is in `equity.csv`.

**As of the 2026-12-01 close**

| | |
|---|---|
| Account value | **$9,645.16** (-3.55% since the start) |
| SPY over the same sessions | -2.03% |
| Change since the previous session | +$83.51 |
| Cash | $7.68 |
| Invested (market value) | $9,631.33 |
| Realized P&L | −$219.00 |
| Dividends accrued, not yet recorded | $6.15 |
| Trades so far | 14 |

## Positions

| Symbol | Shares | Avg cost | Close | Value | Weight | Unrealized |
|---|---:|---:|---:|---:|---:|---:|
| SPY | 4.684 | 745.28 | 739.05 | $3,461.71 | 35.9% | −$29.17 (-0.84%) |
| ADBE | 4.9821 | 240.86 | 223.14 | $1,111.71 | 11.5% | −$88.28 (-7.36%) |
| LNG | 3.234 | 309.21 | 320.22 | $1,035.59 | 10.7% | +$35.61 (+3.56%) |
| META | 1.5764 | 634.35 | 647.97 | $1,021.46 | 10.6% | +$21.47 (+2.15%) |
| TMUS | 5.2579 | 171.17 | 170.31 | $895.47 | 9.3% | −$4.52 (-0.50%) |
| INTU | 2.8563 | 280.07 | 273.72 | $781.83 | 8.1% | −$18.15 (-2.27%) |
| NVDA | 4.2627 | 164.22 | 156.67 | $667.84 | 6.9% | −$32.16 (-4.59%) |
| XLV | 3.627 | 188.18 | 180.79 | $655.73 | 6.8% | −$26.79 (-3.92%) |
| Cash | | | | $7.68 | 0.1% | |

## Trades for the 2026-12-01 session

| Side | Symbol | Shares | Mid price | Amount | Why |
|---|---|---:|---:|---:|---|
| SELL | XLV | 2.75 | 182.53 | $501.97 | Trim to fund SPY re-add; health care out of the 1M top three, tilt rationale fading (note 21) |
| BUY | SPY | 0.7057 | 736.84 | $519.99 | Re-add trimmed core: SPY closed above its 200d (note 22) |

## Last 30 sessions

| Session | Account value | Return | SPY | Cash |
|---|---:|---:|---:|---:|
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
