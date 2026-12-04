# Trader bot: paper account

Play money, started with $10,000.00. Orders fill at the middle of the last US session's range, (high + low) / 2; positions are valued at its close. No trades on days without a new session. Rewritten by `scripts/sim.py report` at the end of every round; the history is in `equity.csv`.

**As of the 2026-12-03 close**

| | |
|---|---|
| Account value | **$9,563.36** (-4.37% since the start) |
| SPY over the same sessions | -2.01% |
| Change since the previous session | −$112.07 |
| Cash | $3.78 |
| Invested (market value) | $9,552.37 |
| Realized P&L | −$282.94 |
| Dividends accrued, not yet recorded | $7.22 |
| Trades so far | 16 |

## Positions

| Symbol | Shares | Avg cost | Close | Value | Weight | Unrealized |
|---|---:|---:|---:|---:|---:|---:|
| SPY | 5.5525 | 743.96 | 739.18 | $4,104.30 | 42.9% | −$26.54 (-0.64%) |
| ADBE | 4.9821 | 240.86 | 217.81 | $1,085.15 | 11.3% | −$114.84 (-9.57%) |
| LNG | 3.234 | 309.21 | 323.51 | $1,046.23 | 10.9% | +$46.25 (+4.62%) |
| META | 1.5764 | 634.35 | 627.51 | $989.21 | 10.3% | −$10.78 (-1.08%) |
| TMUS | 5.2579 | 171.17 | 168.72 | $887.11 | 9.3% | −$12.88 (-1.43%) |
| INTU | 2.8563 | 280.07 | 272.51 | $778.37 | 8.1% | −$21.60 (-2.70%) |
| XLV | 3.627 | 188.18 | 182.52 | $662.00 | 6.9% | −$20.51 (-3.01%) |
| Cash | | | | $3.78 | 0.0% | |

## Trades for the 2026-12-03 session

| Side | Symbol | Shares | Mid price | Amount | Why |
|---|---|---:|---:|---:|---|
| SELL | NVDA | 4.2627 | 149.22 | $636.06 | Sell all 12-03: governance story escalated (Huang smuggling admission at Senate, boardroom shake-up headlines), FQ3 10-Q still unfiled on the eve of its 12-04 deadline 17 days after earnings. See note 24. Proceeds to SPY. |
| BUY | SPY | 0.8685 | 736.86 | $639.96 | Park NVDA proceeds in the benchmark core ahead of payrolls/FOMC/CPI; SPY above 200d. See SPY thesis note 25. |

## Last 30 sessions

| Session | Account value | Return | SPY | Cash |
|---|---:|---:|---:|---:|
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
