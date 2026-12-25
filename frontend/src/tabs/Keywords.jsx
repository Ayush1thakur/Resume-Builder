import { useState } from "react";
import { motion } from "motion/react";
import { Dash, Icon, NeedJD, Pill, cap } from "../ui.jsx";

const KS = { exact: "good", alias: "ok", stem: "ok", missing: "bad" };

function Chips({ title, items, note, verbs, tone }) {
  if (!items || !items.length) return null;
  return (
    <section>
      <h3>{title} ({items.length})</h3>
      {note && <p className="muted small">{note}</p>}
      <div className="chips">
        {items.map((k, i) => (
          <motion.span key={k.term} className={"chip " + (tone || "")} title={k.note || ""} initial={{ opacity: 0, scale: 0.85 }} animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: Math.min(i, 14) * 0.03, type: "spring", stiffness: 400, damping: 24 }} whileHover={{ y: -2 }}>
            <b>{k.term}</b>
            {k.canonical && k.canonical.toLowerCase() !== k.term.toLowerCase() && <span className="muted"> ({k.canonical})</span>}
            {parseFloat(k.gain) > 0 && <span className="g">+{k.gain}</span>}
            {verbs && k.verbs && k.verbs.length > 0 && <span className="muted"> → show it with: {k.verbs.slice(0, 4).join(", ")}</span>}
          </motion.span>
        ))}
      </div>
    </section>
  );
}

export default function Keywords({ r, excluded, onExclude, onRestore }) {
  const sg = r.suggestions || {};
  const [q, setQ] = useState("");
  const [only, setOnly] = useState("all");
  const rows = (r.keyword_table || []).filter((k) => (only === "all" || (only === "missing" ? k.status === "missing" : k.status !== "missing")) &&
    (!q.trim() || (k.term + " " + k.canonical).toLowerCase().includes(q.trim().toLowerCase())));
  return (
    <>
      {!r.coverage ? <NeedJD what="matched and missing keywords" /> : (
        <>
          <h2>Suggested keywords</h2>
          <p className="muted">Add a keyword only if it is true for you. The number is the JD-match points it would add.</p>
          <Chips title="Missing, required by the job" items={sg.missing_required} tone="need" />
          <Chips title="Missing, preferred by the job" items={sg.missing_preferred} />
          <Chips title="Use the job's exact wording" items={sg.use_exact_phrase} note="You have these under another name. A recruiter's literal search may only find the job's wording." />
          <Chips title="Listed but never shown in a job or project" items={sg.needs_evidence} note="Mention each one in a bullet where you used it." />
          <Chips title="Soft skills the job names" items={sg.soft_skills} note="Do not list these; show them through a bullet." verbs />
          <Chips title="Other terms from the job" items={sg.other_keywords} />
          {sg.title && sg.title.jd_title && (
            <>
              <h3>Job title</h3>
              <p>The job is titled <strong>{sg.title.jd_title}</strong>. Your closest title is <strong>{sg.title.closest || "none found"}</strong>. If it is accurate, use the job's title in your headline or summary.</p>
            </>
          )}
          <h3>Every keyword in the job description</h3>
          <div className="row toolbar">
            <div className="search-box"><Icon name="search" size={16} /><input type="text" aria-label="Filter keywords" placeholder="Filter keywords" value={q} onChange={(e) => setQ(e.target.value)} /></div>
            <div className="seg" role="group" aria-label="Show">
              {[["all", "All"], ["missing", "Missing"], ["found", "Found"]].map(([id, label]) => (
                <button key={id} type="button" aria-pressed={only === id} onClick={() => setOnly(id)}>{label}</button>
              ))}
            </div>
            {excluded.length > 0 && (
              <span className="row small"><span className="muted">Ignored: {excluded.join(", ")}</span>
                <button type="button" className="btn sm" onClick={onRestore}>Restore all</button></span>
            )}
          </div>
          <div className="scroll">
            <table>
              <thead><tr><th>Keyword</th><th>Type</th><th>Need</th><th>Status</th><th className="num">In JD</th><th className="num">In resume</th><th>Where</th><th className="num">Gain</th><th /></tr></thead>
              <tbody>
                {rows.map((k) => (
                  <tr key={k.term}>
                    <td>{k.term}{k.note && <div className="muted small">{k.note}</div>}</td>
                    <td>{k.type}</td><td>{k.requirement}</td><td><Pill kind={KS[k.status]}>{k.status}</Pill></td>
                    <td className="num">{k.jd_count}</td><td className="num">{k.resume_count}</td>
                    <td className="small"><Dash v={k.where_found} /></td>
                    <td className="num">{parseFloat(k.gain) > 0 ? "+" + k.gain : "–"}</td>
                    <td><button type="button" className="btn sm" title="Leave this keyword out of the match" onClick={() => onExclude(k.term)}>Ignore</button></td>
                  </tr>
                ))}
                {!rows.length && <tr><td colSpan={9} className="muted">No keywords match this filter.</td></tr>}
              </tbody>
            </table>
          </div>
        </>
      )}
      {sg.verb_palette && (
        <>
          <h3>Strong action verbs</h3>
          <p className="muted small">Verbs to open a bullet with, by the kind of work.</p>
          <dl className="kv">
            {Object.entries(sg.verb_palette).map(([c, v]) => [<dt key={c}>{cap(c)}</dt>, <dd key={c + "v"}>{v.join(", ")}</dd>])}
          </dl>
        </>
      )}
    </>
  );
}
