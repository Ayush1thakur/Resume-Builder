import { motion } from "motion/react";
import { Dash, cap } from "../ui.jsx";

function KV({ pairs }) {
  return (
    <dl className="kv">
      {pairs.map(([k, v]) => [<dt key={k}>{k}</dt>, <dd key={k + "v"}>{v === null || v === undefined || v === "" ? <span className="muted">not found</span> : v}</dd>])}
    </dl>
  );
}

function Table({ heads, rows }) {
  return (
    <div className="scroll">
      <table>
        <thead><tr>{heads.map((x) => <th key={x}>{x}</th>)}</tr></thead>
        <tbody>{rows.map((row, i) => <tr key={i}>{row.map((x, k) => <td key={k}><Dash v={x} /></td>)}</tr>)}</tbody>
      </table>
    </div>
  );
}

export default function Parsed({ r }) {
  const p = r.parsed, c = p.contact, d = p.derived, L = p.layout;
  return (
    <>
      <p className="muted">This is what was extracted from the file. If something here is wrong or missing, an applicant tracking system is likely to get it wrong too.</p>
      {(p.hidden_text || []).length > 0 && <div className="alert bad block">Hidden text found: {p.hidden_text.map((x) => (typeof x === "string" ? x : x.text)).join(" | ")}</div>}
      <div className="grid2">
        <div className="sub-card">
          <h3>Contact</h3>
          <KV pairs={[["Name", c.name], ["Headline", c.headline], ["Email", (c.emails || []).join(", ")], ["Phone", (c.phones || []).join(", ")],
            ["Location", c.location], ["Links", (c.links || []).map((l) => `${l.kind}: ${l.url}`).join(", ")]]} />
        </div>
        <div className="sub-card">
          <h3>Document</h3>
          <KV pairs={[["Experience", `${d.total_experience_years} years (${d.total_experience_months} months)`], ["Career stage", `${d.career_stage} (${d.career_stage_source})`],
            ["Words", d.word_count], ["Bullets", d.bullet_count], ["Pages", L.page_count], ["Columns", (L.columns_per_page || []).join(", ")],
            ["Fonts", (L.fonts || []).map((f) => (typeof f === "string" ? f : f.family || "")).filter(Boolean).slice(0, 4).join(", ")],
            ["Tables / images", `${L.tables} / ${L.images}`], ["Fields extracted", Math.round(d.field_fill_rate * 100) + "%"]]} />
        </div>
      </div>
      <h3>Experience</h3>
      {p.experience.length ? <Table heads={["Title", "Company", "Location", "Start", "End", "Months", "Bullets"]}
        rows={p.experience.map((e) => [e.title, e.company, e.location, e.start, e.end, e.months, e.bullets])} /> : <p className="muted">No jobs were found.</p>}
      <h3>Education</h3>
      {p.education.length ? <Table heads={["Degree", "Field", "Institution", "End", "Grade"]}
        rows={p.education.map((e) => [e.degree, e.field, e.institution, e.end, e.grade])} /> : <p className="muted">No education was found.</p>}
      <h3>Skills recognised ({p.skills.length})</h3>
      <div className="chips">
        {p.skills.map((s, i) => (
          <motion.span key={s.canonical} className="chip" title={`Evidence: ${s.evidence_level}${s.last_used ? `, last used ${s.last_used}` : ""}`}
            initial={{ opacity: 0, scale: 0.85 }} animate={{ opacity: 1, scale: 1 }} transition={{ delay: Math.min(i, 20) * 0.02 }}>
            {s.canonical}<span className="muted"> ×{s.count}</span>
          </motion.span>
        ))}
      </div>
      <h3>Sections</h3>
      <Table heads={["Section", "Heading as written", "Heading", "Words"]} rows={p.sections.map((s) => [cap(s.type), s.heading, s.status, s.words])} />
      <details>
        <summary>Every line and how it was classified ({p.lines.length})</summary>
        <div className="scroll">
          <table className="plines"><tbody>{p.lines.map((l) => <tr key={l.i}><td>{l.section} · {l.role.replace(/_/g, " ")}</td><td>{l.text}</td></tr>)}</tbody></table>
        </div>
      </details>
    </>
  );
}
