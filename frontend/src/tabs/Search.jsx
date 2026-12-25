import { useState } from "react";
import { Icon, NeedJD, Pill } from "../ui.jsx";

function YN({ v }) {
  if (v === null || v === undefined) return <span className="muted">–</span>;
  return <Pill kind={v ? "good" : "bad"}>{v ? "found" : "not found"}</Pill>;
}

function Queries({ qs }) {
  return (
    <div className="scroll">
      <table>
        <thead><tr><th>Search</th><th>Exact text</th><th>Ignoring punctuation</th><th>With related terms</th></tr></thead>
        <tbody>
          {qs.map((q, i) => (
            <tr key={(q.id || "u") + i}>
              <td><span className="code">{q.query}</span>
                {q.parse_error && <div className="small t-weak">{q.parse_error}</div>}
                {(q.notes || []).map((n) => <div key={n} className="muted small">{n}</div>)}</td>
              <td><YN v={q.result?.literal} /></td><td><YN v={q.result?.punct_stripped} /></td><td><YN v={q.result?.related_terms} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function Search({ r, userResults, onQuery }) {
  const s = r.search || {};
  const [q, setQ] = useState("");
  const go = () => q.trim() && onQuery(q.trim());
  return (
    <>
      <h2>Would a recruiter's search find this resume?</h2>
      <p className="muted">Recruiters search the database with boolean queries. Try your own: AND, OR, NOT, "quoted phrases", brackets and a trailing * are supported.</p>
      <div className="row">
        <div className="search-box grow"><Icon name="search" size={16} />
          <input type="text" aria-label="Boolean search" placeholder="python AND (django OR flask) NOT intern*" value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === "Enter" && go()} /></div>
        <button type="button" className="btn primary" onClick={go}>Search</button>
      </div>
      {userResults.length > 0 && <><h3>Your searches</h3><Queries qs={userResults} /></>}
      {(s.queries || []).length > 0 ? <><h3>Searches built from the job description</h3><Queries qs={s.queries} /></> : <NeedJD what="searches built from the job" />}
      {(s.acronym_pairs || []).length > 0 && (
        <>
          <h3>Short and long forms</h3>
          <p className="muted small">A literal search for one form misses the other. Write both once, for example “Amazon Web Services (AWS)”.</p>
          <table>
            <thead><tr><th>Short</th><th /><th>Long</th><th /></tr></thead>
            <tbody>{s.acronym_pairs.map((a) => <tr key={a.canonical}><td>{a.short_form}</td><td><YN v={a.short_present} /></td><td>{a.long_form}</td><td><YN v={a.long_present} /></td></tr>)}</tbody>
          </table>
        </>
      )}
    </>
  );
}
