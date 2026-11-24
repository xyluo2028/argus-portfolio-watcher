import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { api } from "../api";
import { pct } from "../format";

/** A series' look: one of the 8 categorical hues, dashed from the 9th on (never a made-up hue). */
export interface SeriesStyle { color: string; dash?: string }

const PERIODS: [string, string][] = [["1mo", "1M"], ["3mo", "3M"], ["6mo", "6M"], ["ytd", "YTD"], ["1y", "1Y"], ["3y", "3Y"], ["5y", "5Y"]];
type Metric = "price" | "pe_ttm" | "ps_ttm" | "pb";
const METRICS: { key: Metric; label: string; title: string; note: string }[] = [
  { key: "price", label: "Price", title: "Price performance", note: "price return since the start of the range, no dividends" },
  { key: "pe_ttm", label: "P/E", title: "P/E (TTM)", note: "price ÷ diluted EPS over the last four quarters; blank while earnings are negative" },
  { key: "ps_ttm", label: "P/S", title: "P/S (TTM)", note: "price ÷ sales per share over the last four quarters" },
  { key: "pb", label: "P/B", title: "P/B", note: "price ÷ book value per share" },
];
const H = 300;
const PAD = { l: 8, r: 52, t: 10, b: 24 };
const KEY = "argus.compare.period";
const METRIC_KEY = "argus.compare.metric";
const DAY = 86_400_000;

type Pt = { d: string; v: number | null };

const ratio = (v: number | null | undefined, digits = 1) => (v == null ? "–" : `${v.toFixed(digits)}×`);

/** One chart for a few symbols over a range: price return since the range began, or a valuation ratio
 * (P/E, P/S, P/B) day by day. Ratios are Finnhub's quarterly figures moved with each daily close, the same
 * series the stock page's chart panes draw (/api/fundamental-series). */
export function CompareChart({ symbols, styleOf }: { symbols: string[]; styleOf: (s: string) => SeriesStyle }) {
  const [period, setPeriod] = useState(() => {
    try { return localStorage.getItem(KEY) ?? "1y"; } catch { return "1y"; }
  });
  const [metric, setMetric] = useState<Metric>(() => {
    try {
      const m = localStorage.getItem(METRIC_KEY);
      return METRICS.some((x) => x.key === m) ? (m as Metric) : "price";
    } catch { return "price"; }
  });
  const [raw, setRaw] = useState<Record<string, Pt[]> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [width, setWidth] = useState(0);
  const [hover, setHover] = useState<number | null>(null);
  const box = useRef<HTMLDivElement>(null);
  const key = symbols.join(",");
  const m = METRICS.find((x) => x.key === metric)!;
  const isPrice = metric === "price";

  useEffect(() => {
    if (!symbols.length) return;
    let stale = false;
    setError(null);
    setLoading(true);
    const done = (d: Record<string, Pt[]>) => { if (!stale) { setRaw(d); setLoading(false); setHover(null); } };
    const fail = (e: Error) => { if (!stale) { setError(e.message); setLoading(false); } };
    if (isPrice) {
      api.compareHistory(symbols, period).then((h) => done(Object.fromEntries(Object.entries(h.series).map(
        ([s, pts]) => [s, pts.length ? pts.map(([d, c]) => ({ d, v: (c / pts[0][1] - 1) * 100 })) : []]))), fail);
    } else {
      // Ratio series take the market-data periods: 3Y isn't one, so fetch five years and keep the last three.
      const cutoff = period === "3y" ? new Date(Date.now() - 3 * 365.25 * DAY).toISOString().slice(0, 10) : "";
      Promise.all(symbols.map((s) => api.fundamentalSeries(s, period === "3y" ? "5y" : period).then(
        (f) => [s, (f.ratios[metric] ?? []).filter(([d]) => d >= cutoff).map(([d, v]) => ({ d, v }))] as const,
        () => [s, [] as Pt[]] as const))).then((rows) => done(Object.fromEntries(rows)), fail);
    }
    return () => { stale = true; };
  }, [key, period, metric]); // eslint-disable-line react-hooks/exhaustive-deps

  useLayoutEffect(() => {
    const el = box.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setWidth(el.clientWidth));
    ro.observe(el);
    setWidth(el.clientWidth);
    return () => ro.disconnect();
  }, [error]);

  const pick = (p: string) => {
    setPeriod(p);
    try { localStorage.setItem(KEY, p); } catch { /* ignore */ }
  };
  const pickMetric = (k: Metric) => {
    setMetric(k);
    try { localStorage.setItem(METRIC_KEY, k); } catch { /* ignore */ }
  };

  // Symbols with at least one value in the range are drawn; the rest are named under the chart.
  const series: Record<string, Pt[]> = {};
  for (const s of symbols) if (raw?.[s]?.some((p) => p.v != null)) series[s] = raw[s];
  const missing = raw ? symbols.filter((s) => !series[s]) : [];
  const dates = [...new Set(Object.values(series).flatMap((pts) => pts.map((p) => p.d)))].sort();
  const all = Object.values(series).flat().map((p) => p.v).filter((v): v is number => v != null);

  // Price returns share a 0% line. A ratio near breakeven (a P/E of 400) would flatten every other line,
  // so the ratio axis stops at a robust high (twice the 95th percentile, at least the median of each
  // symbol's latest value) and anything above is clipped, with a note saying so.
  let lo = all.length ? Math.min(...all) : 0, hi = all.length ? Math.max(...all) : 1, capped = false;
  if (isPrice) { lo = Math.min(0, lo); hi = Math.max(0, hi); }
  else if (all.length) {
    const sorted = [...all].sort((a, b) => a - b);
    const cap = sorted[Math.floor(sorted.length * 0.95)] * 2;
    if (hi > cap) { hi = cap; capped = true; }
    lo = Math.max(0, Math.min(lo, hi) * 0.9);
  }
  const pad = (hi - lo) * 0.06 || 1;
  const yMin = isPrice ? lo - pad : Math.max(0, lo - pad), yMax = hi + pad;
  const plotW = Math.max(width - PAD.l - PAD.r, 10), plotH = H - PAD.t - PAD.b;
  const xi = new Map(dates.map((d, i) => [d, i]));
  const x = (d: string) => PAD.l + ((xi.get(d) ?? 0) / Math.max(dates.length - 1, 1)) * plotW;
  const y = (v: number) => PAD.t + (1 - (v - yMin) / (yMax - yMin)) * plotH;
  const ticks = niceTicks(yMin, yMax, 5);
  const xLabels = dates.length ? [0, Math.floor(dates.length / 3), Math.floor((2 * dates.length) / 3), dates.length - 1] : [];
  const fmtDate = (d: string) => new Date(`${d}T12:00:00Z`).toLocaleDateString("en-US", {
    timeZone: "UTC", month: "short", ...(period === "3y" || period === "5y" ? { year: "2-digit" } : { day: "numeric" }) });
  const fmt = (v: number | null) => (isPrice ? pct(v, 1) : ratio(v));
  const fmtTick = (t: number) => (isPrice ? pct(t, 0) : ratio(t, t < 10 ? 1 : 0));

  const lastPt = (s: string) => [...(series[s] ?? [])].reverse().find((p) => p.v != null) ?? null;
  const last = (s: string) => lastPt(s)?.v ?? null;
  const at = (s: string, d: string) => {
    const pts = series[s];
    if (!pts) return null;
    let found: number | null = null;
    for (const p of pts) { if (p.d <= d) found = p.v; else break; }
    return found;
  };
  const hoverDate = hover != null ? dates[hover] : null;
  const ranked = [...symbols].filter((s) => series[s]).sort((a, b) => (last(b) ?? -Infinity) - (last(a) ?? -Infinity));
  const direct = ranked.length <= 4; // few lines: label them at their ends too
  // A line breaks where the ratio is blank (a P/E while earnings are negative), rather than bridging the gap.
  const path = (pts: Pt[]) => {
    let d = "", pen = false;
    for (const p of pts) {
      if (p.v == null) { pen = false; continue; }
      d += `${pen ? "L" : "M"}${x(p.d).toFixed(1)},${y(p.v).toFixed(1)}`;
      pen = true;
    }
    return d;
  };

  const onMove = (e: React.PointerEvent<SVGSVGElement>) => {
    if (!dates.length) return;
    const r = e.currentTarget.getBoundingClientRect();
    const f = (e.clientX - r.left - PAD.l) / plotW;
    setHover(Math.max(0, Math.min(dates.length - 1, Math.round(f * (dates.length - 1)))));
  };

  return (
    <section className="card">
      <div className="row" style={{ justifyContent: "space-between", marginBottom: 8 }}>
        <h2 style={{ margin: 0 }}>{m.title} <span className="muted small">· {m.note}</span></h2>
        <div className="row" style={{ gap: 8 }}>
          <div className="seg" role="group" aria-label="What to compare">
            {METRICS.map((x) => <button key={x.key} aria-pressed={metric === x.key} onClick={() => pickMetric(x.key)}>{x.label}</button>)}
          </div>
          <div className="seg chart-ranges" role="group" aria-label="Comparison range">
            {PERIODS.map(([p, label]) => <button key={p} aria-pressed={period === p} onClick={() => pick(p)}>{label}</button>)}
          </div>
        </div>
      </div>
      <div className="chart-status small muted" role="status">{loading ? `Loading ${m.title}…` : ""}</div>
      {error ? <div className="error">{error}</div> : (
        <>
          <div className="row small" style={{ gap: 14, flexWrap: "wrap", marginBottom: 6 }} aria-label="Legend">
            {ranked.map((s) => {
              const st = styleOf(s);
              const v = hoverDate ? at(s, hoverDate) : last(s);
              return (
                <span key={s} className="row" style={{ gap: 6 }}>
                  <svg width="18" height="6" aria-hidden><line x1="0" y1="3" x2="18" y2="3" stroke={st.color} strokeWidth="2.5" strokeDasharray={st.dash} /></svg>
                  <strong>{s}</strong><span className="num">{fmt(v)}</span>
                </span>
              );
            })}
            {hoverDate && <span className="muted">· {fmtDate(hoverDate)}</span>}
          </div>
          <div ref={box} className="compare-chart" style={{ height: H, opacity: raw ? 1 : 0.4 }}>
            {width > 0 && dates.length > 1 && (
              <svg width={width} height={H} onPointerDown={onMove} onPointerMove={onMove}
                   onPointerLeave={() => setHover(null)} onPointerCancel={() => setHover(null)} role="img"
                   aria-label={`${m.title} over ${period}: ${ranked.map((s) => `${s} ${fmt(last(s))}`).join(", ")}`}>
                <defs><clipPath id="compare-plot"><rect x={PAD.l} y={PAD.t} width={plotW} height={plotH} /></clipPath></defs>
                {ticks.map((t) => (
                  <g key={t}>
                    <line x1={PAD.l} x2={PAD.l + plotW} y1={y(t)} y2={y(t)} stroke={isPrice && t === 0 ? "var(--axis)" : "var(--grid)"} strokeWidth={1} />
                    <text x={PAD.l + plotW + 6} y={y(t) + 4} fontSize="11" fill="var(--muted)">{fmtTick(t)}</text>
                  </g>
                ))}
                {xLabels.map((i) => (
                  <text key={i} x={x(dates[i])} y={H - 6} fontSize="11" fill="var(--muted)"
                        textAnchor={i === 0 ? "start" : i === dates.length - 1 ? "end" : "middle"}>{fmtDate(dates[i])}</text>
                ))}
                <g clipPath="url(#compare-plot)">
                  {ranked.map((s) => {
                    const st = styleOf(s);
                    return <path key={s} d={path(series[s])} fill="none" stroke={st.color} strokeWidth={2} strokeDasharray={st.dash}
                                 strokeLinejoin="round" strokeLinecap="round" />;
                  })}
                </g>
                {direct && endLabels(ranked.map((s) => ({ s, y: y(Math.min(last(s)!, yMax)) - 6 })), 13).map(({ s, y: ly }) => (
                  <text key={s} x={PAD.l + plotW - 2} y={Math.max(ly, PAD.t + 10)} fontSize="11" fontWeight="600" fill="var(--text-2)" textAnchor="end">{s}</text>
                ))}
                {hoverDate && (
                  <g>
                    <line x1={x(hoverDate)} x2={x(hoverDate)} y1={PAD.t} y2={PAD.t + plotH} stroke="var(--axis)" />
                    {ranked.map((s) => {
                      const v = at(s, hoverDate);
                      return v == null || v > yMax ? null : <circle key={s} cx={x(hoverDate)} cy={y(v)} r={4} fill={styleOf(s).color} stroke="var(--surface)" strokeWidth={2} />;
                    })}
                  </g>
                )}
              </svg>
            )}
            {raw && dates.length <= 1 && <p className="muted">No {isPrice ? "price" : m.label} history for this range.</p>}
          </div>
          {(capped || missing.length > 0) && (
            <p className="small muted" style={{ margin: "6px 0 0" }}>
              {capped && <>Axis stops at {ratio(yMax, 0)}: higher values run off the top (hover for the figure). </>}
              {missing.length > 0 && <>No {isPrice ? "price" : m.label} history for {missing.join(", ")}{isPrice ? "" : " (funds have none)"}.</>}
            </p>
          )}
        </>
      )}
    </section>
  );
}

/** End-of-line labels pushed apart so lines ending close together stay readable. */
function endLabels(items: { s: string; y: number }[], gap: number) {
  const out = [...items].sort((a, b) => a.y - b.y);
  for (let i = 1; i < out.length; i++) if (out[i].y - out[i - 1].y < gap) out[i] = { ...out[i], y: out[i - 1].y + gap };
  return out;
}

function niceTicks(lo: number, hi: number, n: number): number[] {
  const raw = (hi - lo) / n;
  const mag = 10 ** Math.floor(Math.log10(raw || 1));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? raw;
  const out: number[] = [];
  for (let t = Math.ceil(lo / step) * step; t <= hi; t += step) out.push(Math.round(t * 1e6) / 1e6);
  return out;
}
