import { useEffect, useRef, useState } from "react";
import { ApiError, api, type HistoryResponse, type MarketContext } from "../api";
import { pct, tone } from "../format";
import { CandleChart, type Overlay } from "./CandleChart";

type Gauge = MarketContext["gauges"][number];

const RANGES = [
  { label: "1D", period: "1d", interval: "5m" },
  { label: "5D", period: "5d", interval: "15m" },
  { label: "1M", period: "1mo", interval: "1d" },
  { label: "3M", period: "3mo", interval: "1d" },
  { label: "6M", period: "6mo", interval: "1d" },
  { label: "YTD", period: "ytd", interval: "1d" },
  { label: "1Y", period: "1y", interval: "1d" },
  { label: "5Y", period: "5y", interval: "1d" },
  { label: "Max", period: "max", interval: "1d" },
] as const;
const KEY = "argus.markets.chart";

/** The full chart behind a Markets gauge tile: candles over a chosen range, with moving averages.
 * Uses the stock page's chart and history endpoint, which take Yahoo's index, futures, FX and
 * crypto symbols (^GSPC, CL=F, JPY=X, BTC-USD) as they are. */
export function GaugeChart({ gauge, level, onClose }: { gauge: Gauge; level: (v: number) => string; onClose: () => void }) {
  const [prefs, setPrefs] = useState<{ range: string; overlays: Overlay[] }>(() => {
    try {
      const p = JSON.parse(localStorage.getItem(KEY) ?? "{}");
      return { range: RANGES.some((r) => r.label === p.range) ? p.range : "1Y",
               overlays: Array.isArray(p.overlays) ? p.overlays.filter((o: string) => o === "sma50" || o === "sma200") : ["sma50"] };
    } catch {
      return { range: "1Y", overlays: ["sma50"] };
    }
  });
  const save = (p: typeof prefs) => {
    setPrefs(p);
    try { localStorage.setItem(KEY, JSON.stringify(p)); } catch { /* ignore */ }
  };
  const range = RANGES.find((r) => r.label === prefs.range)!;
  const daily = range.interval === "1d";
  const want = `${gauge.symbol}|${range.period}|${range.interval}`;
  const [got, setGot] = useState<{ key: string; data: HistoryResponse } | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [retry, setRetry] = useState(0);
  const box = useRef<HTMLElement>(null);

  useEffect(() => { box.current?.scrollIntoView({ behavior: "smooth", block: "nearest" }); }, [gauge.symbol]);

  useEffect(() => {
    let stale = false;
    setError(null);
    api.history(gauge.symbol, range.period, range.interval, daily ? ["sma50", "sma200"] : []).then(
      (d) => { if (!stale) setGot({ key: want, data: d }); }, (e) => { if (!stale) setError(e); });
    return () => { stale = true; };
  }, [want, retry]); // eslint-disable-line react-hooks/exhaustive-deps

  // Change over the range shown: from the close before it (the 1D tile figure) or the first bar.
  const data = got?.key === want ? got.data : null;  // never the previous gauge's or range's bars
  const bars = data?.bars ?? [];
  const first = bars[0]?.c, last = bars[bars.length - 1]?.c;
  const isYield = gauge.kind === "yield";
  const change = range.label === "1D"
    ? (isYield ? (gauge.change ?? null) : gauge.returns["1D"] ?? null)
    : first && last ? (isYield ? last - first : (last / first - 1) * 100) : null;
  const changeText = change == null ? "–" : isYield ? `${change >= 0 ? "+" : "−"}${Math.abs(change * 100).toFixed(0)} bp` : pct(change, 2);

  return (
    <section className="card gauge-detail" ref={box} aria-label={`${gauge.label} chart`}>
      <div className="row" style={{ justifyContent: "space-between", alignItems: "flex-start", gap: 12 }}>
        <div>
          <div className="hero-label">{gauge.label} <span className="muted">· {gauge.symbol}</span></div>
          <div className="row" style={{ gap: 10, alignItems: "baseline" }}>
            <span className="hero-value" style={{ fontSize: 26 }}>{level(gauge.last)}</span>
            <span className={tone(change)}>{changeText}</span>
            <span className="muted small">{range.label === "1D" ? "today" : `over ${range.label === "Max" ? "all the history" : range.label}`}</span>
          </div>
        </div>
        <button className="btn ghost small" onClick={onClose} aria-label="Close chart">Close ✕</button>
      </div>
      <div className="row" style={{ justifyContent: "space-between", gap: 10, margin: "10px 0 6px" }}>
        <div className="seg ranges chart-ranges" role="group" aria-label="Chart range">
          {RANGES.map((r) => (
            <button key={r.label} aria-pressed={r.label === range.label} onClick={() => save({ ...prefs, range: r.label })}>{r.label}</button>
          ))}
        </div>
        {daily && (
          <div className="row small" style={{ gap: 10 }}>
            {(["sma50", "sma200"] as const).map((o) => (
              <label key={o}>
                <input type="checkbox" checked={prefs.overlays.includes(o)}
                       onChange={(e) => save({ ...prefs, overlays: e.target.checked ? [...prefs.overlays, o] : prefs.overlays.filter((x) => x !== o) })} />
                {" "}SMA {o.slice(3)}
              </label>
            ))}
          </div>
        )}
      </div>
      {error ? (
        <div className="error">{error.message} <button className="btn" onClick={() => setRetry((n) => n + 1)}>Retry chart</button></div>
      ) : bars.length ? (
        <CandleChart data={data!} overlays={daily ? prefs.overlays : []} panes={[]} />
      ) : (
        <div className="chart-box muted">{data ? "No price history for this range." : "Loading chart…"}</div>
      )}
      {isYield && <p className="small muted" style={{ marginBottom: 0 }}>Yahoo's ^TNX: the 10-year Treasury yield in percent.</p>}
    </section>
  );
}
