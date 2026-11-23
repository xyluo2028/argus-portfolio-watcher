# Trader bot: paper account

Play money, started with $10,000.00. Orders fill at the middle of the last US session's range, (high + low) / 2; positions are valued at its close. No trades on days without a new session. Rewritten by `scripts/sim.py report` at the end of every round; the history is in `equity.csv`.

**As of the 2026-11-20 close**

| | |
|---|---|
| Account value | **$9,221.81** (-7.78% since the start) |
| SPY over the same sessions | -8.56% |
| Change since the previous session | −$237.36 |
| Cash | $2,125.60 |
| Invested (market value) | $7,096.21 |
| Realized P&L | −$203.49 |
| Dividends accrued, not yet recorded | $0.00 |
| Trades so far | 9 |

## Positions

| Symbol | Shares | Avg cost | Close | Value | Weight | Unrealized |
|---|---:|---:|---:|---:|---:|---:|
| SPY | 3.1501 | 752.66 | 689.81 | $2,172.97 | 23.6% | −$197.98 (-8.35%) |
| XLV | 6.377 | 188.18 | 177.24 | $1,130.26 | 12.3% | −$69.73 (-5.81%) |
| ADBE | 4.9821 | 240.86 | 217.71 | $1,084.65 | 11.8% | −$115.34 (-9.61%) |
| LNG | 3.234 | 309.21 | 294.84 | $953.51 | 10.3% | −$46.47 (-4.65%) |
| META | 1.5764 | 634.35 | 560.84 | $884.11 | 9.6% | −$115.88 (-11.59%) |
| TMUS | 5.2579 | 171.17 | 165.60 | $870.71 | 9.4% | −$29.29 (-3.25%) |
| Cash | | | | $2,125.60 | 23.0% | |

## Trades for the 2026-11-20 session

| Side | Symbol | Shares | Mid price | Amount | Why |
|---|---|---:|---:|---:|---|
| SELL | NVDA | 6.127 | 134.11 | $821.71 | Thesis exit: close 125.53 < 130 exit level (alert 6); see note 11 |
| SELL | SPY | 1.5 | 702.52 | $1,053.78 | Trim core: S&P closed 5.9% below its 200d with breadth deteriorating (thesis rule); see note 12 |

## Last 30 sessions

| Session | Account value | Return | SPY | Cash |
|---|---:|---:|---:|---:|
| 2026-11-20 | $9,221.81 | -7.78% | -8.56% | $2,125.60 |
| 2026-11-19 | $9,459.17 | -5.41% | -5.10% | $250.11 |
| 2026-11-18 | $9,645.73 | -3.54% | -3.20% | $250.11 |
| 2026-11-17 | $9,795.79 | -2.04% | -2.91% | $1,200.11 |
| 2026-11-16 | $9,933.04 | -0.67% | -1.91% | $1,200.11 |
| 2026-11-13 | $10,033.40 | +0.33% | +0.00% | $2,100.10 |

To look at this account in your own Argus: sign in as the bot's account there, open **Data**, and restore `docs/loop/sim/bot0.json` (it replaces only that account's records).
