import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ALL, api, type DueNote } from "../api";

function day(iso: string): string {
  return new Date(`${iso}T12:00:00Z`).toLocaleDateString("en-US", { timeZone: "UTC", month: "short", day: "numeric" });
}

const GROUPS: { when: DueNote["when"]; label: string }[] = [
  { when: "overdue", label: "Overdue" },
  { when: "today", label: "Due today" },
  { when: "this_week", label: "This week" },
];

/** The newest note with a review date on each of the portfolio's holdings and every watchlist
 * symbol, when that review is within a week or past (the brief's theses due), grouped overdue /
 * today / this week. Hidden when none are due. A symbol you sold all of is tagged "sold" (B-234). */
export function NotesDueCard({ portfolio }: { portfolio: string }) {
  const [notes, setNotes] = useState<DueNote[] | null>(null);

  useEffect(() => {
    let stale = false;
    setNotes(null);
    api.notesDue(portfolio).then((n) => !stale && setNotes(n), () => !stale && setNotes([]));
    return () => { stale = true; };
  }, [portfolio]);

  if (!notes || notes.length === 0) return null;
  return (
    <section className="card">
      <h2>Notes due <span className="muted small">· review within 7 days</span></h2>
      {GROUPS.map(({ when, label }) => {
        const rows = notes.filter((n) => n.when === when);
        if (!rows.length) return null;
        return (
          <div key={when} className="notes-due-group">
            <h3 className={`sub small ${when === "overdue" ? "down" : "muted"}`}>{label} · {rows.length}</h3>
            <ul className="notes-due">
              {rows.map((n) => (
                <li key={n.id}>
                  <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
                    <Link to={`/t/${n.symbol}`} className="sym">{n.symbol}</Link>
                    {!n.held && (
                      <span className="tag" title={n.lists.length ? `On ${n.lists.join(", ")}` : undefined}>
                        {n.closed_position ? "sold" : `not held${portfolio === ALL ? "" : ` in ${portfolio}`}`}
                        {n.lists.length ? ` · ${n.lists.join(", ")}` : ""}
                      </span>
                    )}
                    <span className={`small ${when === "overdue" ? "down" : "muted"}`}>
                      {when === "overdue" ? `since ${day(n.review_on!)}` : when === "today" ? "today" : day(n.review_on!)}
                    </span>
                    {n.kind === "thesis" && <span className="muted small">thesis</span>}
                    {n.older > 0 && (
                      <Link to={`/t/${n.symbol}`} className="muted small" title="Earlier open notes on this symbol">
                        +{n.older} older
                      </Link>
                    )}
                  </div>
                  <p className="small notes-due-text" title={n.text}>{n.text}</p>
                </li>
              ))}
            </ul>
          </div>
        );
      })}
    </section>
  );
}
