import { useEffect, useState } from "react";
import { ApiError, api, type EarningsHistory, type EarningsReport, type FilingStatus, type Financials, type RecentFilings } from "../api";
import { big, pct, tone } from "../format";
import { RevenueColumns } from "./RevenueColumns";

const TIMING: Record<string, string> = { amc: "after close", bmo: "before open", dmh: "during market" };
const WITHHELD = "Left out: SEC's filings contradict each other for this period (the full year is smaller than a quarter)";
const shortDate = (d: string) =>
  new Date(`${d}T12:00:00Z`).toLocaleDateString("en-US", { timeZone: "UTC", month: "short", day: "numeric" });
const longDate = (d: string) =>
  new Date(`${d}T12:00:00Z`).toLocaleDateString("en-US", { timeZone: "UTC", weekday: "short", month: "short", day: "numeric" });
const eps = (v: number | null | undefined) => (v == null ? "–" : v.toFixed(2));

function Verdict({ label, result, surprise }: { label?: string; result: EarningsReport["eps_result"]; surprise: number | null }) {
  if (!result) return null;
  const text = result === "beat" ? "Beat" : result === "miss" ? "Miss" : "In line";
  return (
    <span className={`verdict ${result}`}>
      {label ? `${label} ` : ""}{label ? text.toLowerCase() : text}{result !== "in_line" && surprise != null ? ` ${pct(surprise, 1)}` : ""}
    </span>
  );
}

function Reaction({ r }: { r: EarningsReport["reaction"] }) {
  if (!r) return <>–</>;
  const title = `From the ${r.base_date} close${r.date ? ` to the ${r.date} close` : " to the latest price"}`;
  return (
    <span title={title}>
      <span className={tone(r.close_pct)}>{pct(r.close_pct, 1)}</span>
      {r.provisional
        ? <span className="ext-line">{r.label ?? "so far"}</span>
        : r.open_pct != null && <span className="ext-line">open {pct(r.open_pct, 1)}</span>}
    </span>
  );
}

/** SEC's XBRL data can lag a filing by months; say so wherever SEC figures sit beside fresher ones. */
export function SecStale({ latest, days, quarterly = true, unfiled }: {
  latest: string; days: number | null; quarterly?: boolean; unfiled?: FilingStatus["next_form"];
}) {
  return (
    <p className="warn-box small" style={{ marginTop: 0 }}>
      SEC's data ends at {quarterly ? "the quarter" : "the year"} ended {latest}{days != null ? ` (${days} days ago)` : ""}:
      {unfiled
        ? ` the next ${unfiled} isn't filed yet, so these statements lag the latest earnings release.`
        : ` a newer ${quarterly ? "10-Q" : "10-K"} is due but isn't in SEC's XBRL data yet, so SEC figures may lag other sources.`}
    </p>
  );
}

/** Where the next 10-Q/10-K stands against its SEC deadline. */
function FilingLine({ s }: { s: FilingStatus }) {
  const title = `For the period ended ${s.next_period_end}; due ${s.next_due}` +
    (s.extended_due ? `, extended to ${s.extended_due} by the NT ${s.next_form}` : "") +
    ` (${s.filer_category || "filer status unknown: large accelerated deadlines"}). Last filed: ${s.last_form} for ${s.last_period_end} on ${s.last_filed}.`;
  const text = s.overdue && s.overdue_since ? `${s.next_form} overdue since ${shortDate(s.overdue_since)}`
    : s.nt_filed ? `NT ${s.next_form} filed ${shortDate(s.nt_filed)}, due ${shortDate(s.extended_due ?? s.next_due)}`
    : `${s.next_form} due ${shortDate(s.next_due)}`;
  return <span className={s.overdue || s.nt_filed ? "down" : undefined} title={title}>{text}</span>;
}

const FILINGS_SHOWN = 6;
// 8-K items a holder would act on: control, leadership, auditor, reliability, distress.
const ALERT_ITEMS = new Set(["1.03", "2.04", "2.06", "3.01", "4.01", "4.02", "5.01", "5.02"]);

/** The latest 8-Ks, reports and ownership filings from EDGAR's index, each linking to the filing. */
function RecentFilingsList({ r }: { r: RecentFilings }) {
  const [all, setAll] = useState(false);
  if (r.filings.length === 0 && r.form4_count === 0) return null;
  const rows = all ? r.filings : r.filings.slice(0, FILINGS_SHOWN);
  const year = String(new Date().getFullYear());
  const when = (d: string) => (d.startsWith(year) ? shortDate(d) : `${shortDate(d)} '${d.slice(2, 4)}`);
  return (
    <div className="filings">
      <h3 className="sub">Recent filings</h3>
      <ul>
        {rows.map((f, i) => {
          // 9.01 (exhibits) rides along with nearly every 8-K; it says nothing on its own.
          const items = f.items.length > 1 ? f.items.filter((it) => it.item !== "9.01") : f.items;
          const late = f.form.startsWith("NT ");
          const form = /^\d+(\/A)?$/.test(f.form) ? `Form ${f.form}` : f.form;  // "3" alone reads as a number
          return (
            <li key={`${f.url ?? f.form}-${i}`}>
              <span className="muted filed" title={`Filed ${f.filed}${f.report_date ? `, report date ${f.report_date}` : ""}`}>{when(f.filed)}</span>
              <span className="what">
                {f.url ? <a href={f.url} target="_blank" rel="noreferrer"><b>{form}</b></a> : <b>{form}</b>}
                {" "}
                {items.length > 0
                  ? items.map((it) => (
                    <span key={it.item} className={`tag${ALERT_ITEMS.has(it.item) ? " down" : ""}`} title={`Item ${it.item}`}>
                      {it.item} {it.label}
                    </span>))
                  : <span className={late ? "down" : "muted"}>{f.description}</span>}
              </span>
            </li>
          );
        })}
      </ul>
      <p className="small muted" style={{ margin: "6px 0 0" }}>
        {r.form4_count > 0
          ? `${r.form4_count} insider trade report${r.form4_count === 1 ? "" : "s"} (Form 4) in the last ${r.form4_window_days} days`
          : `No insider trade reports (Form 4) in the last ${r.form4_window_days} days`}
        {r.last_form4 && r.form4_count > 0 ? `, latest ${shortDate(r.last_form4)}` : ""}
        {r.filings.length > FILINGS_SHOWN && <> · <button type="button" className="linkish" onClick={() => setAll(!all)}>
          {all ? "Show fewer" : `Show all ${r.filings.length}`}</button></>}
      </p>
    </div>
  );
}

/** SEC-reported quarters/years; quarters also show the earnings report: estimates vs actuals, beat or
 * miss, and how the stock reacted. */
export function FinancialsCard({ symbol }: { symbol: string }) {
  const [period, setPeriod] = useState<"quarterly" | "annual">("quarterly");
  const [fin, setFin] = useState<Financials | null>(null);
  const [err, setErr] = useState<ApiError | null>(null);
  const [earnings, setEarnings] = useState<EarningsHistory | null>(null);

  useEffect(() => {
    setErr(null);
    api.financials(symbol, period).then(setFin, (e) => { setFin(null); setErr(e); });
  }, [symbol, period]);

  useEffect(() => {
    setEarnings(null);
    api.earningsHistory(symbol).then(setEarnings, () => setEarnings(null));
  }, [symbol]);

  const quarterly = period === "quarterly";
  const byPeriod = new Map((earnings?.reports ?? []).map((r) => [r.period_end, r]));
  const show = quarterly && byPeriod.size > 0;
  const reportedBasis = show && [...byPeriod.values()].some((r) => r.eps_basis === "reported");
  const next = earnings?.next;

  return (
    <section className="card">
      <div className="row" style={{ justifyContent: "space-between", marginBottom: 8 }}>
        <h2 style={{ margin: 0 }}>Reported financials {fin?.company ? <span className="muted small">· {fin.company} · SEC EDGAR</span> : null}</h2>
        <div className="seg">
          {(["quarterly", "annual"] as const).map((p) => (
            <button key={p} aria-pressed={period === p} onClick={() => setPeriod(p)}>{p === "quarterly" ? "Quarterly" : "Annual"}</button>
          ))}
        </div>
      </div>
      {next && (
        <p className="small" style={{ marginTop: 0 }}>
          <span className="muted">Next report</span> {longDate(next.date)}{next.timing ? `, ${TIMING[next.timing]}` : ""}
          {next.status === "awaiting" && <span className="muted" title={next.note}> (date passed, result not in yet; date unconfirmed)</span>}
          {next.eps_estimate != null && <> · <span className="muted">EPS est.</span> {eps(next.eps_estimate)}</>}
          {next.revenue_estimate != null && <> · <span className="muted">revenue est.</span> {big(next.revenue_estimate)}</>}
        </p>
      )}
      {err ? <p className="muted">{err.message}</p> : fin ? (
        <>
          {fin.filing_status && (
            <p className="small" style={{ marginTop: 0 }}>
              <span className="muted">SEC filing</span> <FilingLine s={fin.filing_status} />
              <span className="muted"> · {fin.filing_status.next_form === "10-K" ? "year" : "quarter"} ended {fin.filing_status.next_period_end}</span>
            </p>
          )}
          {fin.stale && fin.latest_period && <SecStale latest={fin.latest_period} days={fin.latest_period_age_days} quarterly={quarterly}
            unfiled={fin.filing_status && fin.filing_status.last_period_end <= fin.latest_period ? fin.filing_status.next_form : undefined} />}
          <RevenueColumns periods={fin.periods} />
          <div className="table-wrap">
            <table>
              <thead><tr>
                <th>Period end</th><th>Revenue</th><th>Gross %</th><th>Operating %</th><th>Net income</th><th>EPS (dil.)</th>
                {show && <>
                  <th title="Consensus EPS estimate before the report">EPS est.</th>
                  <th title="EPS on the basis analysts estimate (adjusted where the source reports it)">EPS actual</th>
                  <th>Result</th>
                  <th title="Close-to-close move across the report: before the open, that day vs the prior close; after the close, the next day vs that day's close">Reaction</th>
                </>}
                <th>FCF</th>
              </tr></thead>
              <tbody>
                {fin.periods.map((p) => {
                  const e = show ? byPeriod.get(p.period_end) : undefined;
                  return (
                    <tr key={p.period_end} style={{ cursor: "default" }}>
                      <td>
                        {p.period_end}
                        {e && <span className="ext-line">reported {shortDate(e.report_date)}{e.timing ? `, ${TIMING[e.timing]}` : ""}</span>}
                      </td>
                      <td title={p.withheld?.includes("revenue") ? WITHHELD : undefined}>
                        {big(p.revenue)}
                        {e?.revenue_estimate != null && <span className="ext-line">est. {big(e.revenue_estimate)}</span>}
                      </td>
                      <td title={p.withheld?.includes("gross_profit") ? WITHHELD : undefined}>{p.gross_margin_pct == null ? "–" : p.gross_margin_pct.toFixed(1)}</td>
                      <td title={p.withheld?.includes("operating_income") ? WITHHELD : undefined}>{p.operating_margin_pct == null ? "–" : p.operating_margin_pct.toFixed(1)}</td>
                      <td className={tone(p.net_income)}>{big(p.net_income)}</td>
                      <td title={p.eps_diluted_derived ? "Not filed for the quarter: derived from the full-year EPS" : undefined}>
                        {p.eps_diluted == null ? "–" : p.eps_diluted.toFixed(2)}
                      </td>
                      {show && <>
                        <td>{eps(e?.eps_estimate)}</td>
                        <td title={e?.eps_replaced ? `Yahoo's EPS and estimate: Finnhub's actual (${eps(e.eps_replaced.actual)}) is the GAAP figure, not what analysts estimate` : undefined}>{eps(e?.eps_actual)}{e?.eps_basis === "reported" ? "†" : ""}</td>
                        <td>
                          {e ? <>
                            <Verdict result={e.eps_result} surprise={e.eps_surprise_pct} />
                            {e.revenue_result && <span className="ext-line"><Verdict label="Revenue" result={e.revenue_result} surprise={e.revenue_surprise_pct} /></span>}
                            {!e.eps_result && !e.revenue_result && "–"}
                          </> : "–"}
                        </td>
                        <td><Reaction r={e?.reaction ?? null} /></td>
                      </>}
                      <td>{big(p.free_cash_flow)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {show && (
            <p className="small muted" style={{ marginBottom: 0 }}>
              Estimates and adjusted EPS: Finnhub (recent quarters) and Yahoo
              {reportedBasis ? "; † reported EPS, which can be GAAP, so one-time items may show as a beat or a miss" : ""}.
              Revenue estimates are kept from each report on, so older quarters have none.
            </p>
          )}
          {fin.recent_filings && <RecentFilingsList r={fin.recent_filings} />}
        </>
      ) : <p className="muted">Loading…</p>}
    </section>
  );
}
