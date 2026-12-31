import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { ApiError, api, type ScreenResult, type ScreenRow, type ScreenerStatus, type WatchlistSummary } from "../api";
import { big, nyTime, price, tone } from "../format";
import { pickWatchlist, rememberWatchlist, savedWatchlist, withDefault } from "../watchlists";

type Filter = { field: string; min: string; max: string };
const BILLIONS = new Set(["market_cap", "revenue", "net_income"]);  // entered in $B
const PAGE = 200;

const PRESETS: { name: string; hint: string; sort: string; filters: Filter[] }[] = [
  { name: "Quality compounders", hint: "Growing, very profitable, modest leverage", sort: "roe_pct", filters: [
    { field: "market_cap", min: "2", max: "" }, { field: "revenue_growth_pct", min: "10", max: "" },
    { field: "net_margin_pct", min: "15", max: "" }, { field: "roe_pct", min: "15", max: "" }, { field: "debt_to_equity", min: "", max: "2" }] },
  { name: "Cash machines", hint: "High free-cash-flow yield", sort: "fcf_yield_pct", filters: [
    { field: "market_cap", min: "1", max: "" }, { field: "fcf_yield_pct", min: "6", max: "" }, { field: "fcf_margin_pct", min: "15", max: "" }] },
  { name: "Fast growers", hint: "Revenue up 30%+ with good gross margins", sort: "revenue_growth_pct", filters: [
    { field: "market_cap", min: "1", max: "" }, { field: "revenue_growth_pct", min: "30", max: "" }, { field: "gross_margin_pct", min: "40", max: "" }] },
  { name: "Value", hint: "Low P/E and P/B, still profitable", sort: "pe", filters: [
    { field: "market_cap", min: "1", max: "" }, { field: "pe", min: "", max: "12" }, { field: "pb", min: "", max: "1.5" }, { field: "net_margin_pct", min: "5", max: "" }] },
  { name: "Profitable small caps", hint: "$0.3–2B, profitable and growing, liquid balance sheet", sort: "revenue_growth_pct", filters: [
    { field: "market_cap", min: "0.3", max: "2" }, { field: "net_margin_pct", min: "10", max: "" },
    { field: "revenue_growth_pct", min: "10", max: "" }, { field: "current_ratio", min: "1.5", max: "" }] },
];

// Lower is better for these, so a click on their header sorts low → high first.
const LOW_FIRST = new Set(["pe", "ps", "pb", "debt_to_equity"]);
const COLUMNS = ["market_cap", "revenue_growth_pct", "revenue_growth_q_yoy_pct", "gross_margin_pct", "net_margin_pct", "fcf_yield_pct",
                 "pe", "pe_ttm", "ps", "roe_pct", "debt_to_equity"];

// Which period a figure covers, so a fiscal-year number is never read as current.
function periodTag(period: string | null | undefined, fy: string) {
  if (period === "fy") return `FY${fy}`;
  if (period === "quarter") return "latest qtr y/y";
  if (period === "qtr") return "latest qtr";
  return null;  // TTM is in the label; balance-sheet ratios are the latest quarter-end
}

// "2025", or "2025–26" while some companies' newest annual report is a year behind others' (January to spring)
function yearsLabel(status: ScreenerStatus | null | undefined) {
  const ys = status?.fiscal_years ?? [];
  return ys.length > 1 ? `${ys[0]}–${String(ys[ys.length - 1]).slice(2)}` : String(ys[0] ?? status?.fiscal_year ?? "");
}

// The server withholds latest-quarter and TTM figures when SEC's newest quarter for a company is stale.
function staleNote(r: ScreenRow) {
  return `SEC's XBRL data has nothing newer for this company than ${r.latest_quarter} (ended ${r.quarter_end}), so latest-quarter and TTM figures are left out`;
}

function cellTitle(period: string | null | undefined, r: ScreenRow) {
  if ((period === "quarter" || period === "qtr" || period === "ttm") && r.quarter_stale) return staleNote(r);
  if (period === "fy") return r.fiscal_year_end ? `Fiscal year ended ${r.fiscal_year_end}` : undefined;
  if (period === "quarter") return r.latest_quarter ? `${r.latest_quarter} vs the same quarter a year earlier` : undefined;
  if (period === "qtr") return r.latest_quarter ? `${r.latest_quarter}${r.quarter_end ? ` (ended ${r.quarter_end})` : ""}${r.quarter_derived ? ", a fiscal Q4: the full year less its first three quarters" : ""}` : undefined;
  if (period === "ttm") return r.ttm_through ? `Trailing twelve months through ${r.ttm_through}` : undefined;
  return undefined;
}

function show(field: string, v: unknown, unit: string | undefined) {
  if (typeof v !== "number") return "–";
  if (unit === "$") return field === "price" ? price(v) : big(v);
  if (unit === "%") return `${v.toFixed(1)}%`;
  return v.toFixed(field === "debt_to_equity" || field === "current_ratio" ? 2 : 1);
}

// Yahoo's quotes failed for some companies: say how many, and what that does to the matches (B-309).
function missingPrices(status: ScreenerStatus) {
  const failed = status.prices_not_current ?? 0, none = status.prices_missing ?? 0, kept = failed - none;
  const n = (v: number) => v.toLocaleString("en-US");
  return [`${n(failed)} ${failed === 1 ? "company has" : "companies have"} no current price: Yahoo didn't answer.`,
    kept > 0 && `${n(kept)} ${kept === 1 ? "shows" : "show"} an earlier price.`,
    none > 0 && `${n(none)} ${none === 1 ? "has" : "have"} none, so market cap and valuation filters leave ${none === 1 ? "it" : "them"} out.`,
    "Argus asks again within a few minutes."].filter(Boolean).join(" ");
}

const capitalize = (t: string) => t.charAt(0).toUpperCase() + t.slice(1);

export function Screener() {
  const [status, setStatus] = useState<ScreenerStatus | null>(null);
  const [filters, setFilters] = useState<Filter[]>(PRESETS[0].filters);
  const [sort, setSort] = useState(PRESETS[0].sort);
  const [desc, setDesc] = useState(true);
  const [otc, setOtc] = useState(false);
  const [symbolText, setSymbolText] = useState("");  // "BRK.B, KO": only these companies
  const [offset, setOffset] = useState(0);
  const [res, setRes] = useState<ScreenResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  // "+ watch" adds to the list picked here, which starts as the one open on the Watchlist page.
  const [lists, setLists] = useState<WatchlistSummary[]>(withDefault([]));
  const [target, setTarget] = useState<string | null>(null);
  const [added, setAdded] = useState<Set<string>>(new Set());  // "list\u0000symbol"
  const [notice, setNotice] = useState<string | null>(null);
  const seq = useRef(0);

  // The server sorts every match (a page of 200 comes back), so a header click re-runs the screen.
  const sortBy = (c: string) => {
    if (c === sort) setDesc((d) => !d);
    else { setSort(c); setDesc(!LOW_FIRST.has(c)); }
  };
  const symbols = useMemo(() => symbolText.split(/[\s,]+/).filter(Boolean), [symbolText]);
  // A new screen starts again at its first page.
  useEffect(() => setOffset(0), [filters, sort, desc, otc, symbols]);

  useEffect(() => { api.screenerStatus().then(setStatus, () => undefined); }, []);
  useEffect(() => {
    api.watchlists().then((ls) => { const all = withDefault(ls); setLists(all); setTarget(pickWatchlist(all, savedWatchlist())); },
                          () => setTarget(pickWatchlist(withDefault([]), null)));
  }, []);
  const fy = yearsLabel(status);
  const fields = status?.fields ?? {};

  const body = useMemo(() => ({
    filters: Object.fromEntries(filters.filter((f) => f.min !== "" || f.max !== "").map((f) => {
      const k = BILLIONS.has(f.field) ? 1e9 : 1;
      return [f.field, [f.min === "" ? null : Number(f.min) * k, f.max === "" ? null : Number(f.max) * k]];
    })),
    sort, descending: desc, include_otc: otc, limit: PAGE, offset,
    ...(symbols.length ? { symbols } : {}),
  }), [filters, sort, desc, otc, offset, symbols]);

  // Run the screen as you edit (debounced); while the universe builds, poll until it's ready.
  useEffect(() => {
    const n = ++seq.current;
    let timer: ReturnType<typeof setTimeout>;
    const run = () => api.screen(body).then((r) => {
      if (n !== seq.current) return;
      setRes(r); setStatus(r.status); setError(null);
      if (r.status.building && !r.status.built) timer = setTimeout(run, 3000);
    }, (e: ApiError) => n === seq.current && setError(`${e.message}${e.hint ? ` — ${e.hint}` : ""}`));
    timer = setTimeout(run, 350);
    return () => clearTimeout(timer);
  }, [body]);

  const set = (i: number, patch: Partial<Filter>) => setFilters((fs) => fs.map((f, j) => (j === i ? { ...f, ...patch } : f)));
  const used = new Set(filters.map((f) => f.field));
  // The usual columns, plus any field being filtered or sorted on, so every field can be seen and sorted.
  const columns = [...COLUMNS, ...[...filters.map((f) => f.field), sort].filter((k, i, a) => k !== "price" && !COLUMNS.includes(k) && a.indexOf(k) === i)];
  const isAdded = (sym: string) => target != null && added.has(`${target}\u0000${sym}`);
  const watch = async (sym: string) => {
    if (!target) return;
    try {
      const r = await api.watchAdd([sym], undefined, target);
      setAdded((s) => new Set(s).add(`${target}\u0000${sym}`));
      setLists((ls) => ls.map((l) => (l.name === target ? { ...l, count: l.count + r.added.length } : l)));
      setNotice(r.added.length ? `Added ${sym} to ${target}` : `${sym} is already on ${target}`);
      rememberWatchlist(target);
    } catch (e) { setError((e as ApiError).message); }
  };

  return (
    <div className="stack">
      <section className="card">
        <div className="row" style={{ justifyContent: "space-between" }}>
          <h2 style={{ margin: 0 }}>Screener <span className="muted small">· US-listed companies, SEC filings + live market caps</span></h2>
          {status?.built && (
            <span className="small muted">
              FY {fy} fundamentals ({status.companies?.toLocaleString("en-US")} companies) · prices {status.prices_at ? nyTime(status.prices_at) : "–"}
            </span>
          )}
        </div>
        <div className="row" style={{ gap: 6, margin: "12px 0" }}>
          {PRESETS.map((p) => (
            <button key={p.name} className="btn" title={p.hint} onClick={() => { setFilters(p.filters); setSort(p.sort); setDesc(p.sort !== "pe"); }}>{p.name}</button>
          ))}
        </div>
        <div className="stack" style={{ gap: 6 }}>
          {filters.map((f, i) => {
            const unit = fields[f.field]?.unit;
            const hint = BILLIONS.has(f.field) ? "$B" : unit === "%" ? "%" : unit === "x" ? "×" : "";
            return (
              <div className="row filter-row" key={i}>
                <select value={f.field} onChange={(e) => set(i, { field: e.target.value })} aria-label="Field">
                  {Object.entries(fields).map(([k, v]) => {
                    const tag = periodTag(v.period, fy);
                    return <option key={k} value={k} disabled={k !== f.field && used.has(k)}>{v.label}{tag ? ` (${tag})` : ""}</option>;
                  })}
                </select>
                <input className="input" inputMode="decimal" placeholder={`min ${hint}`} value={f.min} onChange={(e) => set(i, { min: e.target.value })} aria-label="Minimum" />
                <span className="muted">to</span>
                <input className="input" inputMode="decimal" placeholder={`max ${hint}`} value={f.max} onChange={(e) => set(i, { max: e.target.value })} aria-label="Maximum" />
                <button className="btn ghost" onClick={() => setFilters((fs) => fs.filter((_, j) => j !== i))} aria-label="Remove filter">×</button>
              </div>
            );
          })}
        </div>
        <div className="row" style={{ marginTop: 10, gap: 12 }}>
          <button className="btn" onClick={() => {
            const next = Object.keys(fields).find((k) => !used.has(k));
            if (next) setFilters((fs) => [...fs, { field: next, min: "", max: "" }]);
          }}>+ Filter</button>
          <input className="input" style={{ flex: "0 1 200px", minWidth: 0 }} placeholder="Symbols: BRK.B KO" title="Only these symbols (space or comma separated)" value={symbolText}
                 onChange={(e) => setSymbolText(e.target.value)} aria-label="Only these symbols" />
          <label className="small" title="Over-the-counter: stocks not listed on an exchange like NYSE or Nasdaq (pink sheets, OTCQX/QB), mostly foreign ADRs and small or thinly traded companies">
            <input type="checkbox" checked={otc} onChange={(e) => setOtc(e.target.checked)} /> include OTC
          </label>
        </div>
        {error && <div className="error" style={{ marginTop: 10 }}>{error}</div>}
      </section>

      <section className="card">
        {res && !res.status.built && !res.status.building && res.status.last_error ? (
          // A failed build says so and why, not that nothing has been built (B-257)
          <div className="error" role="alert">
            {capitalize((res.status.waiting ?? `screener universe build failed: ${res.status.last_error}`).replace(/\.? \(retried after (\d+) minutes\)$/, ". Argus tries again after $1 minutes").replace(/\.?$/, "."))}
          </div>
        ) : !res || (!res.status.built && res.status.building) ? (
          <p className="muted">
            {res?.status.building ? `${capitalize(res.status.waiting ?? "screener universe building")} from SEC filings. A first build takes 10–15 minutes; then it's refreshed weekly.` : "Screening…"}
            {res?.status.last_error && <><br /><span className="small">The last attempt failed: {res.status.last_error}</span></>}
          </p>
        ) : (
          <>
            <div className="row" style={{ justifyContent: "space-between", marginBottom: 8 }}>
              <h2 style={{ margin: 0 }}>{res.matches.toLocaleString("en-US")} matches
                {res.truncated && res.rows.length > 0 && (
                  <span className="muted small"> · showing {(res.offset ?? 0) + 1}–{(res.offset ?? 0) + res.rows.length} of {res.matches.toLocaleString("en-US")}</span>
                )}
                <span className="muted small"> · click a column header to sort</span></h2>
              <label className="small">“+ watch” adds to{" "}
                <select value={target ?? ""} onChange={(e) => { setTarget(e.target.value); setNotice(null); }} aria-label="Watchlist to add to">
                  {lists.map((l) => <option key={l.name} value={l.name}>{l.name} ({l.count})</option>)}
                </select>
              </label>
            </div>
            {res.status.last_error && !res.status.building && (
              <p className="warn-box small" role="status" style={{ margin: "0 0 8px" }}>
                The last rebuild failed ({res.status.last_error}); these figures are from the build of {res.status.fundamentals_at?.slice(0, 10)}.
              </p>
            )}
            {(res.status.prices_not_current ?? 0) > 0 && (
              <p className="warn-box small" role="status" style={{ margin: "0 0 8px" }}>{missingPrices(res.status)}</p>
            )}
            {(res.excluded_no_ttm ?? 0) > 0 && (
              <p className="small muted" style={{ margin: "0 0 8px" }}
                 title="Their latest quarter in SEC's data is over 135 days old (a newer 10-Q isn't in SEC's XBRL frames yet) or they have no trailing-twelve-month figures, so quarter and TTM filters can't test them">
                {res.excluded_no_ttm!.toLocaleString("en-US")} more {res.excluded_no_ttm === 1 ? "row" : "rows"} excluded: no current TTM or quarter figures
              </p>
            )}
            {(res.symbols_not_matched?.length ?? 0) > 0 && (
              <p className="small muted" style={{ margin: "0 0 8px" }}
                 title="Not in the screener's universe, OTC without “include OTC”, or failing a filter">
                Not matched: {res.symbols_not_matched!.join(", ")}
              </p>
            )}
            {notice && <p className="small muted" role="status" style={{ margin: "0 0 8px" }}>{notice} · <Link to={`/watchlist?list=${encodeURIComponent(target ?? "")}`}>open</Link></p>}
            <div className="table-wrap">
              <table className="metric-table">
                <thead><tr>
                  <th style={{ cursor: "default" }}>Symbol</th>
                  {["price", ...columns].map((c) => (
                    <th key={c} onClick={() => sortBy(c)} title={`Sort by ${fields[c]?.label ?? c}; click again to reverse`}
                        aria-sort={c === sort ? (desc ? "descending" : "ascending") : undefined}>
                      {fields[c]?.label ?? c}{c === sort ? (desc ? " ↓" : " ↑") : ""}
                      {periodTag(fields[c]?.period, fy) && <span className="th-period">{periodTag(fields[c]?.period, fy)}</span>}
                    </th>
                  ))}
                  <th />
                </tr></thead>
                <tbody>
                  {res.rows.map((r) => (
                    <tr key={r.symbol} style={{ cursor: "default" }}>
                      <td><Link to={`/t/${r.symbol.replace("-", ".")}`} className="sym">{r.symbol}</Link>
                        {r.quarter_stale && <span className="tag stale-qtr" title={staleNote(r)}>{r.latest_quarter}</span>}<span className="name" title={`${r.name ?? ""} · ${r.exchange ?? ""}`}>{r.name}</span></td>
                      <td title={typeof r.price_at === "string" ? `Price from ${nyTime(r.price_at)}: Yahoo didn't answer since` : undefined}>{show("price", r.price, "$")}</td>
                      {columns.map((c) => (
                        <td key={c} className={c.endsWith("growth_pct") || c === "revenue_growth_q_yoy_pct" ? tone(r[c] as number) : undefined}
                            title={cellTitle(fields[c]?.period, r)}>{show(c, r[c], fields[c]?.unit)}</td>
                      ))}
                      <td><button className="btn ghost small" disabled={!target || isAdded(r.symbol.replace("-", "."))}
                                  title={target ? `Add to ${target}` : undefined}
                                  onClick={() => watch(r.symbol.replace("-", "."))}>{isAdded(r.symbol.replace("-", ".")) ? "watching" : "+ watch"}</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {res.truncated && (
              <div className="row" style={{ gap: 8, marginTop: 8 }}>
                <button className="btn" disabled={offset === 0} onClick={() => setOffset((o) => Math.max(0, o - PAGE))}>← Previous {PAGE}</button>
                <button className="btn" disabled={offset + res.rows.length >= res.matches} onClick={() => setOffset((o) => o + PAGE)}>Next {PAGE} →</button>
              </div>
            )}
          </>
        )}
        <p className="small muted" style={{ margin: "8px 0 0" }}>
          Fundamentals: the latest full calendar year in SEC XBRL filings (with the year before for growth) and the latest quarter-end
          balance sheet; fiscal years are mapped to the calendar year they mostly cover. Latest-quarter growth compares each company's
          newest SEC quarter with the same quarter a year earlier; TTM figures are that fiscal year plus this year's quarters less the
          same quarters a year before, blank where a quarter is missing. Where SEC's newest quarter ended over 135 days ago
          (flagged with that quarter by the symbol), both are left out rather than shown as current. Hover a cell for its period. Market caps from Yahoo. Banks' revenue = net interest
          + noninterest income; companies whose profit is over twice their revenue have revenue-based figures left blank.
        </p>
      </section>
    </div>
  );
}
