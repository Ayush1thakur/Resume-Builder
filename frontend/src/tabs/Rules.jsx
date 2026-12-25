import { useState } from "react";
import { Empty, Icon, Item, Pill, STATUS, STATUS_LABEL, cap } from "../ui.jsx";

const FILTERS = {
  problems: ["Problems", (x) => x.status === "warn" || x.status === "fail"],
  pass: ["Passed", (x) => x.status === "pass"],
  other: ["Not applicable / info", (x) => !["warn", "fail", "pass"].includes(x.status)],
  all: ["All", () => true],
};

export default function Rules({ r }) {
  const [f, setF] = useState("problems");
  const [q, setQ] = useState("");
  const needle = q.trim().toLowerCase();
  const shown = r.rule_results.filter(FILTERS[f][1]).filter((x) => !needle || (x.title + " " + x.rule_id + " " + x.message).toLowerCase().includes(needle));
  const groups = new Map();
  for (const x of shown) { if (!groups.has(x.category)) groups.set(x.category, []); groups.get(x.category).push(x); }
  let n = 0;
  return (
    <>
      <div className="row toolbar">
        <div className="seg" role="group" aria-label="Show checks">
          {Object.entries(FILTERS).map(([id, [label, test]]) => (
            <button key={id} type="button" aria-pressed={f === id} onClick={() => setF(id)}>{label} <span className="n">{r.rule_results.filter(test).length}</span></button>
          ))}
        </div>
        <div className="search-box"><Icon name="search" size={16} /><input type="text" aria-label="Search checks" placeholder="Search checks" value={q} onChange={(e) => setQ(e.target.value)} /></div>
      </div>
      {!groups.size && <Empty>Nothing in this view.</Empty>}
      {[...groups].map(([g, items]) => (
        <section key={f + g}>
          <h3>{cap(g)}</h3>
          {items.map((x) => (
            <Item key={x.rule_id} i={n++} className="item">
              <div className="hd">
                <Pill kind={STATUS[x.status]}>{STATUS_LABEL[x.status] || x.status}</Pill>
                <strong>{x.title}</strong><span className="code muted small">{x.rule_id}</span>
                <span className="spacer" />
                {parseFloat(x.points_max) > 0 && <span className="muted small">−{x.points_lost} of {x.points_max} {x.counts_in}</span>}
              </div>
              <div className="muted small">{x.message}{x.measured ? `  Measured: ${x.measured}${x.threshold ? `, target: ${x.threshold}` : ""}` : ""}</div>
              {x.fix && <div className="fix">{x.fix}</div>}
              {x.findings && x.findings.length > 1 && (
                <ul>{x.findings.map((d, i) => <li key={i}>{d.evidence}</li>)}{x.findings_truncated > 0 && <li>…and {x.findings_truncated} more</li>}</ul>
              )}
              {x.source && <div className="muted small">Basis: {x.source}</div>}
            </Item>
          ))}
        </section>
      ))}
    </>
  );
}
