import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ApiError, api, type AlertKinds as Kinds, type AlertRule, type FiredAlert, type StreamUpdate } from "../api";

export function AlertForm({ kinds, symbol, onCreated }: { kinds: Kinds; symbol?: string; onCreated: () => void }) {
  const [form, setForm] = useState({ symbol: symbol ?? "", kind: "day_move_pct", threshold: "", note: "" });
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<string | null>(null);  // a moving-average alert's "where it stands now"
  const unit = kinds[form.kind]?.unit ?? "";
  const choices = kinds[form.kind]?.choices;
  const pickKind = (kind: string) => {
    // A moving-average kind takes its period from a list (start on the 50-day); leaving one clears it.
    const c = kinds[kind]?.choices;
    const threshold = c ? String(c.includes(50) ? 50 : c[0]) : choices ? "" : form.threshold;
    setForm({ ...form, kind, threshold });
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setCreated(null);
    try {
      const a = await api.createAlert({ symbol: form.symbol, kind: form.kind, threshold: Number(form.threshold), note: form.note || undefined });
      setCreated(a.now?.text ?? null);
      setForm({ ...form, threshold: choices ? form.threshold : "", note: "" });
      onCreated();
    } catch (err) {
      const e2 = err as ApiError;
      setError(`${e2.message}${e2.hint ? ` — ${e2.hint}` : ""}`);
    }
  };

  return (
    <>
      <form className="row" onSubmit={submit}>
        {!symbol && <input className="input" placeholder="Symbol" value={form.symbol} required style={{ maxWidth: 110 }}
                           onChange={(e) => setForm({ ...form, symbol: e.target.value })} aria-label="Symbol" />}
        <select value={form.kind} onChange={(e) => pickKind(e.target.value)} aria-label="Rule">
          {Object.entries(kinds).map(([k, v]) => <option key={k} value={k}>{v.label.replace("{t}", "…")}</option>)}
        </select>
        {choices ? (
          <select value={form.threshold} onChange={(e) => setForm({ ...form, threshold: e.target.value })} aria-label="Moving average">
            {choices.map((n) => <option key={n} value={n}>{n}-day</option>)}
          </select>
        ) : (
          <input className="input" type="number" step="any" min="0" required value={form.threshold} style={{ maxWidth: 110 }}
                 placeholder={unit === "$" ? "Price $" : unit === "%" ? "Percent" : unit === "x" ? "P/E" : "Days"}
                 onChange={(e) => setForm({ ...form, threshold: e.target.value })} aria-label="Threshold" />
        )}
        <input className="input" placeholder="Note (optional)" value={form.note}
               onChange={(e) => setForm({ ...form, note: e.target.value })} aria-label="Note" />
        <button className="btn primary">Add alert</button>
      </form>
      {error && <div className="error" style={{ marginTop: 10 }}>{error}</div>}
      {created && <p className="small text-2" style={{ margin: "8px 0 0" }}>{created}</p>}
    </>
  );
}

/** "155.86 · 3.9% above": where the last close stands against a price or moving-average alert's level (B-250). */
function LevelNow({ a }: { a: AlertRule }) {
  const n = a.now;
  if (!n) return null;
  if (n.reason || n.close == null || n.level == null) return <span title={n.reason}>No close to judge it by yet</span>;
  const sma = a.kind.endsWith("_sma");
  const level = sma ? `its ${n.period}-day average ${n.level.toFixed(2)}` : n.level.toFixed(2);
  const gap = n.side === "at" || n.distance_pct == null ? "at" : `${Math.abs(n.distance_pct).toFixed(1)}% ${n.side}`;
  const shown = sma ? `${gap} ${level}` : gap === "at" ? "at the level" : gap;
  return <span title={`Closed ${n.close.toFixed(2)} on ${n.session}, ${gap} ${level}`}>Last close {n.close.toFixed(2)} · {shown}</span>;
}

/** Nearest to its level first: active rules with a distance, then the rest in their own order. */
export function byProximity(alerts: AlertRule[]): AlertRule[] {
  const d = (a: AlertRule) => (a.active && a.now?.distance_pct != null ? Math.abs(a.now.distance_pct) : Infinity);
  return [...alerts].sort((x, y) => d(x) - d(y) || Number(y.active) - Number(x.active));
}

/** Active rules first, in the order given; turned-off rules after them in their own group (B-252). */
export function splitActive(alerts: AlertRule[]): { active: AlertRule[]; off: AlertRule[] } {
  return { active: alerts.filter((a) => a.active), off: alerts.filter((a) => !a.active) };
}

function AlertRow({ a, onToggle, showSymbol }: { a: AlertRule; onToggle: (a: AlertRule) => void; showSymbol: boolean }) {
  return (
    <div className={`alert-row${a.active ? "" : " off"}`}>
      {showSymbol && <Link to={`/t/${a.symbol}`} className="sym">{a.symbol}</Link>}
      <div className="alert-body">
        {a.label}{a.note ? <span className="muted"> · {a.note}</span> : null}
        {a.split && (a.active || a.split.status === "adjusted") && <div className="small text-2">{a.split.text}</div>}
        {a.active && a.now && a.split?.status !== "held" && <div className="small text-2 num"><LevelNow a={a} /></div>}
      </div>
      <div className="alert-actions">
        <span className="small text-2">{a.last_fired ? `last fired ${a.last_fired.session_date}` : "not fired yet"}</span>
        <span className={`tag ${a.created_by === "mcp" ? "agent" : ""}`}>{a.created_by === "mcp" ? "Agent" : "You"}</span>
        <button className="btn ghost" onClick={() => onToggle(a)}>{a.active ? "Turn off" : "Turn on"}</button>
      </div>
    </div>
  );
}

export function AlertList({ alerts, onToggle, showSymbol = true }: { alerts: AlertRule[]; onToggle: (a: AlertRule) => void; showSymbol?: boolean }) {
  if (!alerts.length) return <p className="muted">No alerts.</p>;
  const { active, off } = splitActive(alerts);
  return (
    <div className="alert-list">
      {active.length ? active.map((a) => <AlertRow key={a.id} a={a} onToggle={onToggle} showSymbol={showSymbol} />)
        : <p className="muted">No active alerts.</p>}
      {off.length > 0 && (
        <details className="alert-off">
          <summary className="small text-2">Turned off · {off.length}</summary>
          {off.map((a) => <AlertRow key={a.id} a={a} onToggle={onToggle} showSymbol={showSymbol} />)}
        </details>
      )}
    </div>
  );
}

const SORT_KEY = "argus.alerts.sort";

export function Alerts({ live }: { live: StreamUpdate | null }) {
  const [data, setData] = useState<{ alerts: AlertRule[]; fired: FiredAlert[]; kinds: Kinds } | null>(null);
  const load = useCallback(() => api.alerts(true).then(setData, () => undefined), []);
  useEffect(() => { load(); }, [load]);
  // Reload when the hub reports newly fired alerts.
  const firedCount = live?.alerts_fired?.length ?? 0;
  useEffect(() => { if (firedCount) load(); }, [firedCount, load]);

  // Nearest to its level first by default: an exit about to break matters more than the alphabet (B-250).
  const [nearest, setNearest] = useState(() => { try { return localStorage.getItem(SORT_KEY) !== "symbol"; } catch { return true; } });
  const sortNearest = (on: boolean) => { setNearest(on); try { localStorage.setItem(SORT_KEY, on ? "nearest" : "symbol"); } catch { /* ignore */ } };

  if (!data) return <p className="muted">Loading…</p>;
  const toggle = (a: AlertRule) => api.toggleAlert(a.id, !a.active).then(load);

  return (
    <div className="stack">
      <section className="card">
        <h2>New alert <span className="muted small">· moving-average alerts fire once per crossing, the others at most once per trading session; shown here, on the dashboard and in the daily brief</span></h2>
        <AlertForm kinds={data.kinds} onCreated={load} />
      </section>
      <section className="card">
        <h2>Fired since the last session</h2>
        {data.fired.length === 0 ? <p className="muted">None.</p> : (
          <ul style={{ margin: 0, paddingLeft: 18 }}>
            {data.fired.map((f) => <li key={`${f.alert_id}-${f.session_date}`}>{f.message}{f.note ? <span className="muted"> · {f.note}</span> : null}</li>)}
          </ul>
        )}
      </section>
      <section className="card">
        <div className="row" style={{ justifyContent: "space-between", alignItems: "baseline" }}>
          <h2>Rules <span className="muted">· {data.alerts.filter((a) => a.active).length} active</span></h2>
          <label className="small text-2">
            <input type="checkbox" checked={nearest} onChange={(e) => sortNearest(e.target.checked)} /> Nearest to its level first
          </label>
        </div>
        <AlertList alerts={nearest ? byProximity(data.alerts) : data.alerts} onToggle={toggle} />
      </section>
    </div>
  );
}
