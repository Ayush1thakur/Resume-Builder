import { Fragment, useEffect, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { send } from "../api.js";
import { Dash, Empty, Icon, Pill, bandKey, toneFor } from "../ui.jsx";
import DbBrowser from "./DbBrowser.jsx";

const when = (iso) => { const d = new Date(iso); return isNaN(d) ? iso : d.toLocaleString(undefined, { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }); };
const num = (v) => (v === null || v === undefined ? null : Number(v).toFixed(1));

const call = (url, method = "GET") => send(url, method);

function Score({ v }) {
  if (v === null || v === undefined) return <span className="muted">–</span>;
  return <b className={"t-" + toneFor(v)}>{num(v)}</b>;
}

function Detail({ d }) {
  const missing = d.keywords.filter((k) => k.status === "missing");
  return (
    <div className="run-detail">
      <dl className="kv small">
        <dt>Region / strictness</dt><dd>{d.region} / {d.strictness}</dd>
        <dt>As-of date</dt><dd>{d.as_of}</dd>
        <dt>Resume fingerprint</dt><dd className="code">{d.resume_sha256.slice(0, 16)}…</dd>
        {d.parent_id && <><dt>Started from run</dt><dd>#{d.parent_id}</dd></>}
      </dl>
      {d.changes.length > 0 && (
        <>
          <h3>Changes applied ({d.changes.length})</h3>
          <ul className="applied">
            {d.changes.map((c, i) => (
              <li key={i}><span className="code muted small">{c.rule_id}</span> {c.title}:{" "}
                {c.before_text ? <span className="del">{c.before_text}</span> : null}{c.before_text && c.after_text ? " → " : ""}{c.after_text ? <span className="ins">{c.after_text}</span> : null}</li>
            ))}
          </ul>
        </>
      )}
      {d.keywords.length > 0 && (
        <>
          <h3>Keywords: {d.keywords.length - missing.length} found, {missing.length} missing</h3>
          <div className="chips">{d.keywords.map((k) => <span key={k.keyword} className="chip"><b>{k.keyword}</b> <Pill kind={k.status === "missing" ? "bad" : "good"}>{k.status}</Pill></span>)}</div>
        </>
      )}
    </div>
  );
}

/** Every saved run, from the local SQLite database. */
export default function History({ onError }) {
  const [data, setData] = useState(null);
  const [open, setOpen] = useState(null);
  const [detail, setDetail] = useState(null);
  const [failed, setFailed] = useState("");

  const load = () => call("/api/runs").then((d) => { setData(d); setFailed(""); }).catch((e) => { setFailed(e.message); onError(e.message); });
  useEffect(() => { load(); }, []);                   // eslint-disable-line react-hooks/exhaustive-deps

  async function toggle(id) {
    if (open === id) { setOpen(null); return; }
    setOpen(id);
    setDetail(null);
    try { setDetail(await call(`/api/runs/${id}`)); } catch (e) { onError(e.message); }
  }
  async function remove(id) {
    try { await call(`/api/runs/${id}`, "DELETE"); if (open === id) setOpen(null); load(); } catch (e) { onError(e.message); }
  }
  async function clear() {
    if (!window.confirm("Delete every saved run? This cannot be undone.")) return;
    try { await call("/api/runs", "DELETE"); setOpen(null); load(); } catch (e) { onError(e.message); }
  }

  const runs = data?.runs || [];
  return (
    <div>
      <motion.section className="hero small" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
        <h2 className="hero-title">Run <span className="grad-text">history</span></h2>
        <p className="hero-sub">Every analysis and update is saved to a database file on this computer. Click a row for its details.</p>
      </motion.section>
      <section className="card">
        <div className="row toolbar">
          <strong>{runs.length} saved {runs.length === 1 ? "run" : "runs"}</strong>
          {data && <span className="muted small code">{data.database}</span>}
          <span className="spacer" />
          <button type="button" className="btn sm" onClick={load}>Refresh</button>
          {runs.length > 0 && <button type="button" className="btn sm" onClick={clear}>Delete all</button>}
        </div>
        {!data ? <Empty>{failed || "Loading…"}</Empty> : runs.length === 0 ? <Empty>No runs yet. Analyse a resume and it will appear here.</Empty> : (
          <div className="scroll">
            <table className="runs">
              <thead><tr><th>#</th><th>When</th><th>Type</th><th>Resume</th><th>Job</th><th className="num">Overall</th><th className="num">Parse</th><th className="num">Quality</th>
                <th className="num">JD</th><th>Grade</th><th className="num">Issues</th><th className="num">Missing</th><th className="num">Changes</th><th /></tr></thead>
              <tbody>
                {runs.map((r) => (
                  <Fragment key={r.id}>
                    <tr className={"run-row" + (open === r.id ? " open" : "")} onClick={() => toggle(r.id)} tabIndex={0} onKeyDown={(e) => e.key === "Enter" && toggle(r.id)} aria-expanded={open === r.id}>
                      <td className="muted">{r.id}</td><td className="nowrap">{when(r.created_at)}</td>
                      <td><Pill kind={r.kind === "update" ? "ok" : ""}>{r.kind}</Pill></td>
                      <td>{r.candidate_name || r.resume_name}<div className="muted small">{r.resume_name}</div></td>
                      <td><Dash v={r.jd_title} /></td>
                      <td className="num"><Score v={r.overall} />{r.overall_before !== null && <div className={"small " + (r.overall >= r.overall_before ? "t-strong" : "t-weak")}>was {num(r.overall_before)}</div>}</td>
                      <td className="num"><Score v={r.parseability} /></td><td className="num"><Score v={r.quality} /></td><td className="num"><Score v={r.jd_match} /></td>
                      <td><Dash v={r.grade} /></td><td className="num">{r.issues}</td><td className="num"><Dash v={r.keywords_missing} /></td><td className="num"><Dash v={r.changes_applied} /></td>
                      <td><button type="button" className="icon-btn sm" aria-label={`Delete run ${r.id}`} onClick={(e) => { e.stopPropagation(); remove(r.id); }}><Icon name="x" size={14} /></button></td>
                    </tr>
                    <AnimatePresence>
                      {open === r.id && (
                        <tr className="run-open"><td colSpan={14}>
                          <motion.div initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: "auto" }} exit={{ opacity: 0, height: 0 }} style={{ overflow: "hidden" }}>
                            {detail && detail.id === r.id ? <Detail d={detail} /> : <span className="muted">Loading…</span>}
                          </motion.div>
                        </td></tr>
                      )}
                    </AnimatePresence>
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      {data && <DbBrowser onError={onError} />}
    </div>
  );
}
