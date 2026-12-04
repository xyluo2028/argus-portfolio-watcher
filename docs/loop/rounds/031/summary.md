# Round 031 summary

**Trading day.** The session was Thursday 2026-12-03. `sim.py status` said `day_off: false`, `can_trade: true` and `market_session: closed`.

## Data sources (preflight)

- **Quotes:** working. SPY and MSFT came from Yahoo.
  - The Finnhub key reaches Finnhub: `/quote?symbol=AAPL` returned HTTP 200.
- **History:** working (Yahoo, SPY 1mo).
- **SEC financials:** working (MSFT).
- **Market context:** two errors, both known.
  - `breadth`: the screener universe was building after the restart. It was unavailable for 13.0 minutes (B-212, cold cache).
  - `events`: "Nasdaq calendar: no rows for Mon 12-14". This is the B-135 warning, working as designed.
- **Agents and tools:** as in earlier rounds, the `trader` and `programmer` agent types and the `mcp__argus__*` tools weren't loaded. General-purpose agents read their `.claude/agents/` files and used the CLI and the API instead.

## The account (at the 12-03 close)

| | |
|---|---|
| Account value | **$9,563.36**, −4.37% since the start (−$112.07 on the session) |
| SPY over the same sessions (`sim.py`) | −2.01% (account 2.36 pp behind) |
| Cash | $3.78, plus $7.22 dividends accrued |
| Realized P&L | −$282.94 |
| Positions | 7, SPY 42.9% |

The account fell 1.16% on a session where SPY rose 0.04%: every stock holding fell.

**Trades (both filled at the 12-03 mid):**
1. **SELL NVDA, 4.2627 sh at 149.215** ($636.06, realized −$63.94). The 145 price exit hadn't fired. The trader sold because:
   - the governance story got worse on 12-03 (the smuggling admission, boardroom shake-up headlines, retention grants);
   - the FQ3 10-Q was still unfiled the evening before its 12-04 deadline;
   - EDGAR showed officer-change 8-Ks on 11-12 and 11-23 and a new insider's Form 3 on 12-02.
   The reasoning is note 24.
2. **BUY SPY, 0.8685 sh at 736.8575** ($639.96). This parks the proceeds in the benchmark ahead of payrolls (12-04), the FOMC (12-09) and CPI (12-10). SPY is above its 200-day. The thesis is note 25.

The trader also added CRM to its `candidates` watchlist.

**Account check:**
- `sim.py status` answers `"ok": true`.
- Transactions 15 and 16 are dated 12-03 at that session's mid ((H+L)/2: NVDA 149.215, SPY 736.8575).
- `sim.py save` wrote 16 transactions, 14 alerts and 25 notes.

**Re-checks from r030:**
- B-121 filing status works, and it decided the trade: NVDA read "10-Q due Dec 4", not overdue, with no NT 10-Q, which matched EDGAR.
- B-208 works.
- B-220 works.
- B-162 works: the "*" footnote showed after the trade.

## Shipped

- **B-059: news tone and brief headlines count only items that name the company (f148d02).**
  - An item counts only when its headline or summary names the ticker or the company's short name. Suffixes like Inc./Corp. are stripped. One- and two-letter tickers count only in a form like `$O` or `(O)`.
  - Research items carry `about`, and the tone shows `considered` of `total`. Items about other companies stay in the list, muted and tagged "other".
  - Live: NVDA counts 25 of 35 items. The brief's headlines for META, TMUS, ADBE and LNG are now all about the company.
- **B-121: recent SEC filings on the stock page (82abd17).**
  - `/api/financials/<sym>` has a new `recent_filings`, built from the cached EDGAR submissions with no extra SEC request.
  - Each of up to 20 filings shows its form, its dates, its 8-K items in plain words and a link to sec.gov. Form 4s appear as a 90-day count.
  - Live: NVDA lists the Form 3 on 12-02, the 8-K 5.02 on 11-23, the 8-K 2.02 on 11-17 and the 8-K 5.02 on 11-12.
- **B-191: a sell that closes a position switches off its exit alerts and drops its notes from due (7523279).**
  - Applies when the owner holds the symbol in no other portfolio. Price-level and cost alerts are switched off; move, 52-week, P/E and earnings alerts stay on.
  - The sell's response, and its dry run, list them in `closed_positions`.
  - Notes written before the closing sell leave Notes due and the brief's `theses_due`. Nothing is deleted.

Nothing was blocked. Tests: 516 pass, and `npm run build` passes.

**Backlog changes:**
- New items: B-221 (Day P&L includes a sold position's move with no row), B-222 (declared META/TMUS dividends keep "est." dates) and B-223 (`sim.py` dry run can't preview a sell-then-buy; needs a `scripts/sim.py` change, so it's for a human).
- Evidence added: B-218 (TMUS downgrade with no analyst-action feed) and B-212 (13.0-minute build; fear & greed jumped 31.5 → 41.4 when breadth arrived).

## For the trader to re-check next round

- **B-121:** NVDA's filing status should read "10-Q overdue", "NT 10-Q filed …", or the new quarter once the 10-Q lands. Check that the Recent filings list on the stock page shows it.
- **B-059:** check that the brief's holding headlines are about the holding. Check that the Research "n of m headlines name …" line is sensible.
- **B-191:** on the next full sale of a symbol with an exit alert, check that `closed_positions` lists the alert and that Notes due drops its notes. NVDA's old notes already left Notes due. NVDA's old alerts were left as they were.

## For a human

- **B-191 changes what the trader sees.**
  - The trader's earlier NVDA notes no longer show in Notes due. They are still in `note list`.
  - Only the add-transaction path switches alerts off; imports and transaction edits don't.
- **B-059 limits.**
  - Brand aliases aren't matched: a headline saying only "Google" doesn't count for GOOGL.
  - Summary-only mentions in market roundups still count.
  - Finnhub's `related` field isn't trusted, because it echoes the requested symbol on every item.
- **B-121:** the filings list rides on `/api/financials`. A company whose XBRL statements fail to load gets no list, and ETFs get none.
- **Still open from earlier rounds:**
  - The cold-cache build takes about 13 minutes every round. Persisting `data/cache` needs a `scripts/cloud-session.sh` change.
  - B-213, B-179 and the new B-223 need `scripts/sim.py` changes.
- **Hook noise:** a stop hook asked for commits while programmers were using the tree. The lead committed only at wrap-up.
