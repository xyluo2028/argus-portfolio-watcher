import { useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import type { ClosedPosition, Position } from "../api";
import { PickCell, type Selection } from "./HoldingsTabs";
import { extLabel, money, pct, price, tone } from "../format";

type Key = "symbol" | "qty" | "avg_cost" | "price" | "change_pct" | "day_pnl" | "market_value" | "weight_pct" |
  "unrealized_pnl" | "unrealized_pct";

const COLS: { key: Key; label: string }[] = [
  { key: "symbol", label: "Symbol" },
  { key: "qty", label: "Qty" },
  { key: "avg_cost", label: "Avg cost" },
  { key: "price", label: "Price" },
  { key: "change_pct", label: "Day %" },
  { key: "day_pnl", label: "Day P&L" },
  { key: "market_value", label: "Value" },
  { key: "weight_pct", label: "Weight" },
  { key: "unrealized_pnl", label: "P&L" },
  { key: "unrealized_pct", label: "P&L %" },
];

export function HoldingsTable({ positions, sel, closed }: { positions: Position[]; sel?: Selection; closed?: ClosedPosition[] }) {
  const [sort, setSort] = useState<{ key: Key; dir: 1 | -1 }>({ key: "market_value", dir: -1 });
  const navigate = useNavigate();

  // Remember the last price per symbol so a change can flash the row once.
  const lastPrice = useRef<Record<string, number>>({});
  const flashes: Record<string, string> = {};
  for (const p of positions) {
    const prev = lastPrice.current[p.symbol];
    if (prev != null && p.price != null && p.price !== prev) flashes[p.symbol] = p.price > prev ? "flash-up" : "flash-down";
    if (p.price != null) lastPrice.current[p.symbol] = p.price;
  }

  const rows = useMemo(() => {
    const val = (p: Position) => (p[sort.key] ?? (sort.key === "symbol" ? "" : -Infinity)) as number | string;
    return [...positions].sort((a, b) => {
      const x = val(a), y = val(b);
      return (x < y ? -1 : x > y ? 1 : 0) * sort.dir;
    });
  }, [positions, sort]);

  const onSort = (key: Key) =>
    setSort((s) => (s.key === key ? { key, dir: (s.dir * -1) as 1 | -1 } : { key, dir: key === "symbol" ? 1 : -1 }));

  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            {sel && <th className="pick" aria-label="Select to compare" />}
            <th className="rank" title="Rank in the current sort order">#</th>
            {COLS.map((c) => (
              <th key={c.key} onClick={() => onSort(c.key)} className={c.key === "symbol" ? "left symbol-col" : undefined}
                  aria-sort={sort.key === c.key ? (sort.dir === 1 ? "ascending" : "descending") : undefined}>
                {c.label}{sort.key === c.key ? (sort.dir === 1 ? " ↑" : " ↓") : ""}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((p, i) => (
            // Keyed by symbol+price so the flash animation restarts on each change.
            <tr key={`${p.symbol}-${p.price}`} className={flashes[p.symbol]} tabIndex={0}
                onClick={() => navigate(`/t/${p.symbol}`)}
                onKeyDown={(e) => e.key === "Enter" && navigate(`/t/${p.symbol}`)}>
              {sel && <PickCell symbol={p.symbol} sel={sel} />}
              <td className="rank">{i + 1}</td>
              <td className="left symbol-col"><span className="sym">{p.symbol}</span><span className="name">{p.name ?? ""}</span></td>
              <td>{p.qty.toLocaleString("en-US", { maximumFractionDigits: 4 })}</td>
              <td>{price(p.avg_cost)}</td>
              <td>{price(p.price)}</td>
              <td className={tone(p.change_pct)}>
                {pct(p.change_pct)}
                {p.ext_price != null && (
                  <span className="ext-line" title={`${extLabel(p.ext_session)} ${price(p.ext_price)}`}>
                    {extLabel(p.ext_session, true)} <span className={tone(p.ext_change_pct)}>{pct(p.ext_change_pct)}</span>
                  </span>
                )}
              </td>
              <td className={tone(p.day_pnl)}
                  title={p.traded_in_session ? `Traded this session: position's own day ${pct(p.position_day_pct)}` : undefined}>
                {money(p.day_pnl, { signed: true })}{p.traded_in_session && <sup className="muted">*</sup>}
              </td>
              <td>{money(p.market_value)}</td>
              <td>{p.weight_pct == null ? "–" : `${p.weight_pct.toFixed(1)}%`}</td>
              <td className={tone(p.unrealized_pnl)}>{money(p.unrealized_pnl, { signed: true })}</td>
              <td className={tone(p.unrealized_pct)}>{pct(p.unrealized_pct, 1)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {closed && closed.length > 0 && (
        // Sold out this session: no row above, but its Day P&L is in the header's (B-221).
        <p className="small table-foot closed-today">
          <span className="muted">Closed this session:</span>{" "}
          {closed.map((c, i) => (
            <span key={c.symbol} className="nowrap"
                  title={`Sold ${c.qty.toLocaleString("en-US", { maximumFractionDigits: 4 })} sh at ${price(c.price)} (prev close ${price(c.prev_close)}); in the Day P&L above`}>
              {i > 0 && " · "}<span className="sym">{c.symbol}</span> <span className={tone(c.day_pnl)}>{money(c.day_pnl, { signed: true })}</span>
            </span>
          ))}
        </p>
      )}
            {positions.some((p) => p.traded_in_session) && (
        <p className="muted small table-foot">
          * Traded this session: Day P&amp;L counts shares bought from their fill and shares sold up to their fill,
          so it isn't qty × Day %. Day % is always the stock's own move since the previous close.
        </p>
      )}
    </div>
  );
}
