import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, type CalEvent, type MacroBrief } from "../api";
import { big, money, pct } from "../format";

const KIND = { earnings: "Earnings", ex_dividend: "Ex-dividend", dividend_pay: "Dividend paid" } as const;
const HOUR: Record<string, string> = { bmo: "before open", amc: "after close", dmh: "during hours" };

function day(iso: string): string {
  return new Date(`${iso}T12:00:00Z`).toLocaleDateString("en-US", { timeZone: "UTC", weekday: "short", month: "short", day: "numeric" });
}

/** "Mon, Dec 14" that can break after the comma on a phone, never inside "Dec 14". */
function dayCell(iso: string) {
  const [wd, ...rest] = day(iso).split(", ");
  return rest.length ? <><span>{wd},</span> <span>{rest.join(", ")}</span></> : day(iso);
}

/** Upcoming earnings and dividends, and results reported in the last week: for one symbol, one
 * portfolio's holdings, or (no portfolio, or the All view) every holding plus the watchlist. */
export function EventsCard({ symbol, portfolio }: { symbol?: string; portfolio?: string }) {
  const [data, setData] = useState<{ upcoming: CalEvent[]; recent: CalEvent[]; macro?: MacroBrief } | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    setData(null);
    setFailed(false);
    let stale = false;
    api.events(symbol ? 60 : 14, 7, symbol ? { symbol } : { portfolio })
      .then((d) => !stale && setData(d), () => !stale && setFailed(true));
    return () => { stale = true; };
  }, [symbol, portfolio]);

  if (failed) return null;
  const upcoming = data?.upcoming ?? [];
  const recent = (data?.recent ?? []).filter((e) => e.kind === "earnings" && (e.epsActual != null || e.confirmed));
  const macro = data?.macro?.lines ?? [];

  return (
    <section className="card">
      <h2>{symbol ? "Events" : "Coming up"} <span className="muted small">· earnings &amp; dividends{symbol ? "" : ", next 14 days"}</span></h2>
      {macro.length > 0 && (
        <div className="small text-2" style={{ marginBottom: 8, overflowWrap: "anywhere" }}>
          {macro.map((l) => <div key={l}>{l}</div>)}
        </div>
      )}
      {!data ? <p className="muted">Loading…</p> : upcoming.length === 0 && recent.length === 0 ? (
        <p className="muted">Nothing scheduled.</p>
      ) : (
        <div className="table-wrap">
          <table className="events-table">
            <tbody>
              {upcoming.map((e) => (
                <tr key={`${e.symbol}-${e.kind}-${e.date}`} style={{ cursor: "default" }}>
                  <td className="text-2 wrap">{dayCell(e.date)}</td>
                  <td style={{ textAlign: "left" }}>{symbol ? "" : <Link to={`/t/${e.symbol}`} className="sym">{e.symbol}</Link>}</td>
                  <td className="wrap" style={{ textAlign: "left" }}>
                    <span>{KIND[e.kind]}</span>{e.hour && HOUR[e.hour] ? <> <span className="muted">· {HOUR[e.hour]}</span></> : null}
                    {e.estimated ? <> <span className="muted" title="Estimated from the payment rhythm">· est.</span></> : null}
                    {e.status === "awaiting" ? <> <span className="muted" title={e.note}>· result not in yet, date unconfirmed</span></> : null}
                    {e.kind === "dividend_pay" && e.entitled === false && e.ex_date ? (
                      <> <span className="muted" title={`No shares held going into the ${day(e.ex_date)} ex-date`}>· not owed</span></>
                    ) : null}
                  </td>
                  <td className="small text-2 wrap">
                    {e.kind !== "earnings" && e.amount ? <span>≈ {money(e.amount)}</span> : null}
                    {e.kind === "earnings" && e.epsEstimate != null ? <span>EPS est. {e.epsEstimate.toFixed(2)}</span> : null}
                    {e.kind === "earnings" && e.revenueEstimate ? <> <span>· rev est. {big(e.revenueEstimate)}</span></> : null}
                  </td>
                </tr>
              ))}
              {recent.map((e) => (
                <tr key={`r-${e.symbol}-${e.date}`} style={{ cursor: "default" }}>
                  <td className="muted wrap">{dayCell(e.date)}</td>
                  <td style={{ textAlign: "left" }}>{symbol ? "" : <Link to={`/t/${e.symbol}`} className="sym">{e.symbol}</Link>}</td>
                  <td style={{ textAlign: "left" }}>Reported</td>
                  <td className="small wrap">
                    {e.epsActual != null ? <span>EPS {e.epsActual.toFixed(2)} vs {e.epsEstimate?.toFixed(2) ?? "–"}</span>
                      : <span className="muted">result not in yet</span>}
                    {e.epsSurprisePct != null && (
                      <> <span className={e.epsSurprisePct >= 0 ? "up" : "down"}>({e.epsSurprisePct >= 0 ? "beat" : "miss"} {pct(e.epsSurprisePct, 1)})</span></>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
