import { Suspense, lazy, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { ALL, ApiError, api, type Position, type StreamUpdate, type Summary } from "../api";
import { BarList, topN } from "../components/BarList";
import { EventsCard } from "../components/EventsCard";
import { HoldingsTable } from "../components/HoldingsTable";
import { HoldingsTabs } from "../components/HoldingsTabs";
import { NotesDueCard } from "../components/NotesDueCard";
import { PortfolioHeatmap } from "../components/PortfolioHeatmap";
import { extLabel, money, pct, tone } from "../format";
import { useSharedBy } from "../portfolioAccess";

// The chart library is the biggest dependency: let the numbers render first.
const PerformanceCard = lazy(() => import("../components/PerformanceCard").then((m) => ({ default: m.PerformanceCard })));

interface Props {
  portfolio: string;
  live: StreamUpdate | null;
}

export function Dashboard({ portfolio, live }: Props) {
  const sharedBy = useSharedBy();
  const [initial, setInitial] = useState<Summary | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  useEffect(() => {
    setInitial(null);
    setError(null);
    api.portfolio(portfolio).then(setInitial, setError);
  }, [portfolio]);

  // Prefer the pushed summary (recomputed server-side on every price change).
  const summary = live?.portfolio?.portfolio.name === portfolio ? live.portfolio : initial;
  const benchmark = summary ? live?.quotes[summary.portfolio.benchmark] : undefined;

  const allocation = useMemo(() => {
    if (!summary) return null;
    const byPosition = summary.positions.map((p) => [p.symbol, p.market_value ?? p.cost_basis] as [string, number]);
    const sectors = new Map<string, number>();
    for (const p of summary.positions) {
      const k = p.sector ?? "Unclassified";
      sectors.set(k, (sectors.get(k) ?? 0) + (p.market_value ?? p.cost_basis));
    }
    const total = byPosition.reduce((s, [, v]) => s + v, 0);
    return { positions: topN(byPosition, 10), sectors: topN([...sectors.entries()], 8), total };
  }, [summary]);

  if (error) return <div className="error">{error.message}{error.hint ? ` — ${error.hint}` : ""}</div>;
  if (!summary || !allocation) return <p className="muted">Loading portfolio…</p>;

  const t = summary.totals;
  // Same window as the portfolio's day change (B-053); the bare quote only if the server sent none.
  const benchBase = t.benchmark_day_pct ?? benchmark?.change_pct;
  return (
    <div className="stack">
      <section className="card">
        <div className="row" style={{ justifyContent: "space-between" }}>
          <div className="hero-label">{summary.portfolio.name === ALL ? "All portfolios" : summary.portfolio.name} · total value</div>
          {sharedBy ? <span className="tag" title="You can view it; only its owner can change it">Shared by {sharedBy} · read-only</span>
            : summary.portfolio.name !== ALL && <Link className="btn ghost small" to="/account#sharing">Share</Link>}
        </div>
        <div className="hero-value">{money(t.market_value)}</div>
        <div className={`hero-delta ${tone(t.day_pnl)}`}>
          {money(t.day_pnl, { signed: true })} ({pct(t.day_pnl_pct)}) {["closed", "pre"].includes(summary.market.session) ? "last session" : "today"}
        </div>
        {t.ext_pnl != null && (
          <div className="ext-hero">
            <span className="muted">{extLabel(t.ext_session)}</span>{" "}
            <span className={tone(t.ext_pnl)}>{money(t.ext_pnl, { signed: true })} ({pct(t.ext_pnl_pct)})</span>
            {t.ext_coverage_pct != null && t.ext_coverage_pct < 99.5 && (
              <span className="muted small"> · positions worth {t.ext_coverage_pct.toFixed(0)}% of the portfolio traded</span>
            )}
          </div>
        )}
      </section>

      <section className="tiles" aria-label="Key figures">
        <div className="tile">
          <div className="label">Unrealized P&amp;L</div>
          <div className={`value ${tone(t.unrealized_pnl)}`}>{money(t.unrealized_pnl, { signed: true, whole: true })}</div>
          <div className={`delta ${tone(t.unrealized_pct)}`}>{pct(t.unrealized_pct)} on cost</div>
        </div>
        <div className="tile">
          <div className="label">Cost basis</div>
          <div className="value">{money(t.cost_basis, { whole: true })}</div>
          <div className="delta muted">{t.position_count} positions</div>
        </div>
        <div className="tile">
          <div className="label">Realized P&amp;L</div>
          <div className={`value ${tone(t.realized_pnl)}`}>{money(t.realized_pnl, { signed: true, whole: true })}</div>
          <div className="delta muted">FIFO, since import</div>
        </div>
        <div className="tile">
          <div className="label">Portfolio vs {summary.portfolio.benchmark}, {["closed", "pre"].includes(summary.market.session) ? "last session" : "today"}</div>
          <div className="value">
            <span className={tone(t.day_pnl_pct)}>{pct(t.day_pnl_pct)}</span>
            <span className="muted"> / </span>
            <span className={tone(benchBase)}>{pct(benchBase)}</span>
          </div>
          <div className="delta muted" title={t.bought_in_session ? `Shares bought this session add their move from the fill to the day's gain, measured on the value held at the session's start, so ${summary.portfolio.benchmark} shows its own close-to-close move. When the buys outweigh that start (a first day), they join the base and ${summary.portfolio.benchmark} counts from its own fills if bought, else from its session mid` : undefined}>
            {t.bought_in_session ? "day change; today's buys add their move from the fills" : "day change"}</div>
        </div>
      </section>

      {live?.alerts_fired && live.alerts_fired.length > 0 && (
        <section className="card alert-strip" aria-live="polite">
          <strong>Alerts this session</strong>
          <ul>{live.alerts_fired.slice(0, 5).map((a) => <li key={a.alert_id}>{a.message}{a.note ? <span className="muted"> · {a.note}</span> : null}</li>)}</ul>
          <Link to="/alerts" className="small">All alerts →</Link>
        </section>
      )}

      {summary.quote_errors && Object.keys(summary.quote_errors).length > 0 && (
        <div className="error">No quote for {Object.keys(summary.quote_errors).join(", ")}; their value is missing from totals.</div>
      )}

      {/* The pushed summary skips this check; the fetched one has it (B-140). */}
      {initial?.split_warnings && initial.split_warnings.length > 0 && (
        <div className="warn-box split-warn" role="status">
          <strong>Unrecorded stock split</strong>
          <ul>
            {initial.split_warnings.map((w) => (
              <li key={`${w.portfolio}-${w.symbol}-${w.date}`}>
                {w.message}{" "}
                {w.source === "yahoo" && <>Record it on <Link to="/transactions">Transactions</Link>: Split {w.symbol}, ratio {w.ratio}, dated <span className="nowrap">{w.date}</span>{initial.portfolio.name === ALL ? ` in ${w.portfolio}` : ""} ({w.qty_before} → {w.qty_after} shares), or <code>{w.record}</code>.</>}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Refetch once per session day (and when the session changes), not on every tick. */}
      <Suspense fallback={<section className="card"><p className="muted">Loading chart…</p></section>}>
        <PerformanceCard portfolio={portfolio} refreshKey={`${summary.market.last_session}-${summary.market.session}`} />
      </Suspense>

      <HoldingsTabs source={{ kind: "portfolio", name: portfolio }} rows={summary.positions}
                    first={{ label: "Holdings", content: (rows, sel) => <HoldingsTable positions={rows as Position[]} sel={sel} closed={summary.closed_today} /> }}
                    views={[{ label: "Heatmap", content: (rows) => <PortfolioHeatmap positions={rows as Position[]} /> }]} />

      <EventsCard portfolio={portfolio} />

      <NotesDueCard portfolio={portfolio} />

      <section className="grid-2">
        <div className="card">
          <h2>Largest positions</h2>
          <BarList items={allocation.positions} total={allocation.total} />
        </div>
        <div className="card">
          <h2>By sector</h2>
          <BarList items={allocation.sectors} total={allocation.total} />
          <p className="small muted">ETFs are grouped as “ETF”.</p>
        </div>
      </section>
    </div>
  );
}
