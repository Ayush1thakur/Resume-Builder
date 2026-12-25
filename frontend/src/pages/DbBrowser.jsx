import { useEffect, useState } from "react";
import { send } from "../api.js";
import { Empty } from "../ui.jsx";

const PAGE = 50;
const show = (v) => (v === null ? <span className="muted">NULL</span> : String(v).length > 160 ? String(v).slice(0, 160) + "…" : String(v));

/** A read-only look at every table of the local SQLite file. */
export default function DbBrowser({ onError }) {
  const [info, setInfo] = useState(null);
  const [table, setTable] = useState("");
  const [page, setPage] = useState(null);
  const [offset, setOffset] = useState(0);

  const loadInfo = () => send("/api/db").then((d) => { setInfo(d); setTable((t) => t || d.tables?.[0]?.name || ""); }).catch((e) => onError(e.message));
  useEffect(() => { loadInfo(); }, []);               // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!table) return;
    let live = true;
    send(`/api/db/${table}?limit=${PAGE}&offset=${offset}`).then((d) => live && setPage(d)).catch((e) => onError(e.message));
    return () => { live = false; };
  }, [table, offset]);                                 // eslint-disable-line react-hooks/exhaustive-deps

  if (!info || !Array.isArray(info.tables)) return null;
  const pick = (name) => { setTable(name); setOffset(0); setPage(null); };
  return (
    <section className="card db-browser" aria-label="Database browser">
      <div className="row toolbar">
        <strong>Database</strong>
        <span className="muted small code">{info.path}</span>
        <span className="muted small">{(info.size_bytes / 1024).toFixed(0)} KB</span>
        <span className="spacer" />
        <button type="button" className="btn sm" onClick={() => { loadInfo(); setOffset(0); setPage(null); setTable((t) => t); }}>Refresh</button>
      </div>
      <p className="muted small">This is an ordinary SQLite file on this computer. You can also open it in DB Browser for SQLite (File → Open Database). Nothing in it is sent anywhere, and the Gemini key is not stored in it.</p>
      <div className="db-tabs" role="tablist" aria-label="Tables">
        {info.tables.map((t) => <button key={t.name} type="button" role="tab" aria-selected={t.name === table} className={"db-tab" + (t.name === table ? " on" : "")} onClick={() => pick(t.name)}>{t.name} <span className="muted">{t.rows}</span></button>)}
      </div>
      {!page ? <Empty>Loading…</Empty> : page.rows.length === 0 ? <Empty>The table {table} is empty.</Empty> : (
        <>
          <div className="scroll">
            <table className="runs db-table">
              <thead><tr>{page.columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
              <tbody>{page.rows.map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j} title={v === null ? "" : String(v).slice(0, 2000)}>{show(v)}</td>)}</tr>)}</tbody>
            </table>
          </div>
          <div className="row actions">
            <span className="muted small">Rows {offset + 1}–{offset + page.rows.length} of {page.total}</span><span className="spacer" />
            <button type="button" className="btn sm" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>Previous</button>
            <button type="button" className="btn sm" disabled={offset + PAGE >= page.total} onClick={() => setOffset(offset + PAGE)}>Next</button>
          </div>
        </>
      )}
    </section>
  );
}
