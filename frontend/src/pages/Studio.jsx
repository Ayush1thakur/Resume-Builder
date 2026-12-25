import { useEffect, useMemo, useRef, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { post } from "../api.js";
import { Icon, Pill, bandKey, cap, plural } from "../ui.jsx";
import ResumeViewer from "../ResumeViewer.jsx";
import { AppliedList, EditRow, GROUPS } from "../tabs/Update.jsx";

const SAMPLE = String.raw`\documentclass[11pt]{article}
\usepackage[margin=0.75in]{geometry}
\usepackage{enumitem}
\usepackage[hidelinks]{hyperref}
\begin{document}

\begin{center}
  {\LARGE \textbf{Asha Verma}} \\
  Software Engineer \\
  asha@ashaverma.dev $|$ +91 98000 12345 $|$ \href{https://linkedin.com/in/ashaverma}{linkedin.com/in/ashaverma} $|$ Pune, Maharashtra
\end{center}

\section*{Summary}
I am a hard-working team player seeking an opportunity to grow.

\section*{Work Experience}
\textbf{Software Engineer} $|$ Litware Technologies Pvt Ltd $|$ Pune, India \hfill Jan 2022 -- Till date
\begin{itemize}
  \item Responsible for developing REST APIs in Python and Django serving 40k users
  \item Successfully reduced API latency by 35\% by adding Redis caching
  \item Worked on the payments module using postgres and docker
\end{itemize}

\section*{Skills}
Languages: Python, javascript, SQL \\
Tools: Docker, Git, AWS

\section*{Education}
\textbf{B.Tech in Computer Science} $|$ Pune Institute of Technology \hfill 2017 -- 2021

\end{document}
`;

const norm = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, "");

function Chip({ label, s, was }) {
  if (!s) return null;
  const d = was ? parseFloat(s.score) - parseFloat(was.score) : 0;
  return (
    <motion.span className="score-chip" layout initial={{ opacity: 0, scale: 0.9 }} animate={{ opacity: 1, scale: 1 }}>
      <span className="muted">{label}</span> <b className={"t-" + bandKey(s.band)}>{s.score}</b>
      {was && d !== 0 && <span className={d > 0 ? "t-strong" : "t-weak"}> {d > 0 ? "▲ +" : "▼ "}{d.toFixed(1)}</span>}
    </motion.span>
  );
}

/** A LaTeX workspace: edit on the left, see the page on the right, find fixes and apply them back into the code. */
export default function Studio({ seed, onError }) {
  const [code, setCode] = useState("");
  const [jd, setJd] = useState("");
  const [preview, setPreview] = useState(null);
  const [previewError, setPreviewError] = useState("");
  const [report, setReport] = useState(null);
  const [picked, setPicked] = useState(() => new Set());
  const [choices, setChoices] = useState({});
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState("");
  const fileRef = useRef(null);
  const editorRef = useRef(null);

  useEffect(() => {                                   // a resume sent over from the Analyse page
    if (!seed || !seed.text) return;
    setCode(seed.text);
    setJd(seed.jd || "");
    setReport(null);
    setResult(null);
  }, [seed]);

  useEffect(() => {                                   // live preview, shortly after typing stops
    if (!code.trim()) { setPreview(null); setPreviewError(""); return undefined; }
    let stale = false;
    const t = setTimeout(async () => {
      const fd = new FormData();
      fd.append("resume_text", code);
      try {
        const p = await post("/api/preview", fd);
        if (!stale) { setPreview(p); setPreviewError(""); }
      } catch (e) {
        if (!stale) setPreviewError(e.message);
      }
    }, 450);
    return () => { stale = true; clearTimeout(t); };
  }, [code]);

  // After an update the editor holds new code; mark in the fresh preview the lines the update changed.
  const view = useMemo(() => {
    if (!preview) return null;
    if (!result) return preview.view;
    const marks = new Map(result.view.items.filter((it) => it.status !== "same").map((it) => [norm(it.text), it]));
    return { ...preview.view, items: preview.view.items.map((it) => { const m = marks.get(norm(it.text)); return m ? { ...it, status: m.status, before: m.before, notes: m.notes } : it; }) };
  }, [preview, result]);

  function edit(text) {
    setCode(text);
    setReport(null);                                  // suggestions refer to the old text
  }

  function form() {
    const fd = new FormData();
    fd.append("resume_text", code);
    fd.append("jd_text", jd);
    return fd;
  }

  async function findFixes() {
    onError("");
    setBusy("find");
    try {
      const rep = await post("/api/analyze", form());
      if (rep.fatal) { onError(rep.fatal.message); return; }
      setReport(rep);
      setResult(null);
      setPicked(new Set(rep.proposals.filter((p) => p.selected).map((p) => p.id)));
      setChoices({});
    } catch (e) { onError(e.message); } finally { setBusy(""); }
  }

  async function apply() {
    onError("");
    setBusy("apply");
    const fd = form();
    fd.append("selected", JSON.stringify([...picked]));
    fd.append("choices", JSON.stringify(choices));
    fd.append("parent_run_id", report.saved_run_id ?? "");
    try {
      const w = await post("/api/rewrite", fd);
      setResult(w);
      setCode(w.view.latex);                          // the fixed resume, as LaTeX, back into the editor
      setReport(null);
      editorRef.current?.scrollTo?.(0, 0);
    } catch (e) { onError(e.message); } finally { setBusy(""); }
  }

  async function openFile(f) {
    if (!f) return;
    edit(await f.text());
    setResult(null);
  }

  const toggle = (id) => setPicked((s) => { const n = new Set(s); if (n.has(id)) n.delete(id); else n.add(id); return n; });
  const props = report ? report.proposals : [];
  const known = new Set(GROUPS.map((g) => g[0]));
  const sections = [...GROUPS, ["", "Other", ""]].map(([cat, title, note]) => [title, note, props.filter((p) => (cat ? p.category === cat : !known.has(p.category)))]).filter((s) => s[2].length);
  const summary = report ? { overall: report.scores.overall, parseability: report.scores.parseability, quality: report.scores.quality, jd_match: report.scores.jd_match } : result ? result.after : preview?.summary;
  let n = 0;

  return (
    <div className="studio">
      <motion.section className="hero small" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
        <h2 className="hero-title">LaTeX <span className="grad-text">studio</span></h2>
        <p className="hero-sub">Paste or write a resume in LaTeX (plain text works too), watch the page update, then find fixes and apply them straight back into the code.</p>
      </motion.section>

      <div className="studio-grid">
        <section className="card pane">
          <div className="pane-bar">
            <strong>Code</strong>
            <span className="muted small">{code ? `${code.split("\n").length} lines${preview ? ` · ${preview.is_latex ? "LaTeX" : "plain text"}` : ""}` : "empty"}</span>
            <span className="spacer" />
            <input ref={fileRef} type="file" accept=".tex,.txt" hidden onChange={(e) => { openFile(e.target.files[0]); e.target.value = ""; }} />
            <button type="button" className="btn sm" onClick={() => fileRef.current?.click()}><Icon name="upload" size={15} /> Open file</button>
            <button type="button" className="btn sm" onClick={() => { edit(SAMPLE); setResult(null); }}>Load sample</button>
            {preview && !preview.is_latex && <button type="button" className="btn sm" onClick={() => edit(preview.view.latex)}><Icon name="spark" size={15} /> Convert to LaTeX</button>}
          </div>
          <textarea ref={editorRef} className="editor" spellCheck={false} aria-label="LaTeX code" placeholder={"\\documentclass{article}\n\\begin{document}\n  Paste your resume here…\n\\end{document}"}
            value={code} onChange={(e) => edit(e.target.value)} />
          <details className="jd-box" open={!!jd}>
            <summary>Job description {jd.trim() ? `(${jd.trim().split(/\s+/).length} words)` : "(optional, adds keyword fixes)"}</summary>
            <textarea rows={5} aria-label="Job description for the studio" placeholder="Paste the job description to get keyword suggestions too." value={jd} onChange={(e) => { setJd(e.target.value); setReport(null); }} />
          </details>
        </section>

        <section className="card pane">
          <div className="pane-bar">
            <strong>Page</strong>
            <span className="chips-row">
              <Chip label="Overall" s={summary?.overall} was={result && !report ? result.before.overall : null} />
              <Chip label="Parse" s={summary?.parseability} />
              <Chip label="Quality" s={summary?.quality} />
              <Chip label="JD" s={summary?.jd_match} />
            </span>
          </div>
          {previewError && <div className="alert warn small">{previewError}</div>}
          {view ? <ResumeViewer view={view} name={(view.name || "Resume").trim().replace(/\s+/g, "_") + "_Resume"} />
            : <div className="empty tall">The page preview appears here as you type.</div>}
        </section>
      </div>

      <section className="card">
        <div className="row">
          <h2>Fix it</h2><span className="spacer" />
          {result && <a className="btn" href={`/api/download/${result.token}/docx`}><Icon name="download" /> DOCX</a>}
          {result && <a className="btn" href={`/api/download/${result.token}/tex`}><Icon name="download" /> LaTeX</a>}
          <motion.button type="button" className="btn primary" disabled={!code.trim() || !!busy} onClick={findFixes} whileHover={{ scale: 1.03 }} whileTap={{ scale: 0.97 }}>
            {busy === "find" ? <span className="spinner" aria-hidden="true" /> : <Icon name="search" />} {report ? "Check again" : "Find fixes"}
          </motion.button>
        </div>
        <AnimatePresence mode="wait">
          {report ? (
            <motion.div key="fixes" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}>
              {props.length === 0 ? <div className="empty">No automatic changes to suggest. {plural(report.fix_list.length, "check")} still need your own edits; see the Analyse page for the list.</div> : (
                <>
                  <div className="sticky-bar">
                    <motion.button type="button" className="btn primary" disabled={!!busy || picked.size === 0} onClick={apply} whileHover={{ scale: 1.03 }} whileTap={{ scale: 0.97 }}>
                      {busy === "apply" ? <span className="spinner" aria-hidden="true" /> : <Icon name="spark" />} Apply {plural(picked.size, "change")} to the code
                    </motion.button>
                    <button type="button" className="btn sm" onClick={() => setPicked(new Set(props.map((p) => p.id)))}>Select all</button>
                    <button type="button" className="btn sm" onClick={() => setPicked(new Set(props.filter((p) => p.selected).map((p) => p.id)))}>Safe only</button>
                    <button type="button" className="btn sm" onClick={() => setPicked(new Set())}>None</button>
                  </div>
                  {sections.map(([title, note, items]) => (
                    <section key={title}>
                      <h3>{title} ({items.length})</h3>
                      {note && <p className="muted small">{note}</p>}
                      {items.map((p) => <EditRow key={p.id} p={p} i={n++} on={picked.has(p.id)} toggle={toggle} choices={choices} setChoices={setChoices} />)}
                    </section>
                  ))}
                </>
              )}
            </motion.div>
          ) : result ? (
            <motion.div key="done" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}>
              <p><Pill kind="good">{plural(result.applied, "change")} applied</Pill> The code above is now the updated resume, rewritten in a clean single-column LaTeX template. Changed lines are highlighted in the page preview.
                Overall went from {result.before.overall.score} to <strong>{result.after.overall.score}</strong> ({cap(result.after.overall.band)}).</p>
              <AppliedList changes={result.changes} />
            </motion.div>
          ) : (
            <motion.p key="idle" className="muted" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
              “Find fixes” checks the resume and lists the changes it can make for you. You choose which to apply.
            </motion.p>
          )}
        </AnimatePresence>
      </section>
    </div>
  );
}
