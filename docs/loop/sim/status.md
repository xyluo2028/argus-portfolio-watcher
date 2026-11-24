# Trader bot: paper account

Play money, started with $10,000.00. Orders fill at the middle of the last US session's range, (high + low) / 2; positions are valued at its close. No trades on days without a new session. Rewritten by `scripts/sim.py report` at the end of every round; the history is in `equity.csv`.

**As of the 2026-11-23 close**

| | |
|---|---|
| Account value | **$9,436.78** (-5.63% since the start) |
| SPY over the same sessions | -4.25% |
| Change since the previous session | +$214.97 |
| Cash | $1,425.60 |
| Invested (market value) | $8,011.17 |
| Realized P&L | −$203.49 |
| Dividends accrued, not yet recorded | $0.00 |
| Trades so far | 10 |

## Positions

| Symbol | Shares | Avg cost | Close | Value | Weight | Unrealized |
|---|---:|---:|---:|---:|---:|---:|
| SPY | 3.1501 | 752.66 | 722.29 | $2,275.29 | 24.1% | −$95.67 (-4.04%) |
| XLV | 6.377 | 188.18 | 179.42 | $1,144.16 | 12.1% | −$55.83 (-4.65%) |
| ADBE | 4.9821 | 240.86 | 223.98 | $1,115.89 | 11.8% | −$84.10 (-7.01%) |
| LNG | 3.234 | 309.21 | 295.46 | $955.52 | 10.1% | −$44.47 (-4.45%) |
| META | 1.5764 | 634.35 | 597.60 | $942.06 | 10.0% | −$57.93 (-5.79%) |
| TMUS | 5.2579 | 171.17 | 166.36 | $874.70 | 9.3% | −$25.29 (-2.81%) |
| NVDA | 4.2627 | 164.22 | 165.05 | $703.56 | 7.5% | +$3.56 (+0.51%) |
| Cash | | | | $1,425.60 | 15.1% | |

## Trades for the 2026-11-23 session

| Side | Symbol | Shares | Mid price | Amount | Why |
|---|---|---:|---:|---:|---|
| BUY | NVDA | 4.2627 | 164.22 | $700.00 | Re-entry after the CEO reinstatement reversed the governance risk that broke my thesis; fundamentals unchanged (P/E TTM 17.7, ~9.9x FY+1). See thesis note 13. |

## Last 30 sessions

| Session | Account value | Return | SPY | Cash |
|---|---:|---:|---:|---:|
| 2026-11-23 | $9,436.78 | -5.63% | -4.25% | $1,425.60 |
| 2026-11-20 | $9,221.81 | -7.78% | -8.56% | $2,125.60 |
| 2026-11-19 | $9,459.17 | -5.41% | -5.10% | $250.11 |
| 2026-11-18 | $9,645.73 | -3.54% | -3.20% | $250.11 |
| 2026-11-17 | $9,795.79 | -2.04% | -2.91% | $1,200.11 |
| 2026-11-16 | $9,933.04 | -0.67% | -1.91% | $1,200.11 |
| 2026-11-13 | $10,033.40 | +0.33% | +0.00% | $2,100.10 |

To look at this account in your own Argus: sign in as the bot's account there, open **Data**, and restore `docs/loop/sim/bot0.json` (it replaces only that account's records).
