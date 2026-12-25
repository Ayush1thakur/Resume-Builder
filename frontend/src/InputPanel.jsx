import { useRef, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { Icon, cap } from "./ui.jsx";

export default function InputPanel({ inputs, setInputs, meta, busy, onAnalyse }) {
  const fileRef = useRef(null);
  const [over, setOver] = useState(false);
  const [paste, setPaste] = useState(false);
  const set = (patch) => setInputs((s) => ({ ...s, ...patch }));
  const pick = (f) => f && set({ file: f, resumeText: "" });
  const jdWords = inputs.jd.trim() ? inputs.jd.trim().split(/\s+/).length : 0;

  return (
    <motion.section className="card input-card" initial={{ opacity: 0, y: 18 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5, delay: 0.12 }}>
      <div className="grid2">
        <div>
          <div className="lbl"><span className="step">1</span> Resume</div>
          <motion.div className={"drop" + (over ? " over" : "") + (inputs.file ? " has" : "")} role="button" tabIndex={0} aria-label="Choose a resume file"
            whileHover={{ scale: 1.01 }} whileTap={{ scale: 0.99 }} animate={over ? { scale: 1.02 } : { scale: 1 }}
            onClick={() => fileRef.current?.click()}
            onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); fileRef.current?.click(); } }}
            onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
            onDrop={(e) => { e.preventDefault(); setOver(false); pick(e.dataTransfer.files[0]); }}>
            <input ref={fileRef} type="file" accept=".pdf,.docx,.tex,.txt" hidden onChange={(e) => pick(e.target.files[0])} />
            <AnimatePresence mode="wait">
              {inputs.file ? (
                <motion.div key="has" className="drop-in" initial={{ opacity: 0, scale: 0.9 }} animate={{ opacity: 1, scale: 1 }} exit={{ opacity: 0 }}>
                  <span className="drop-icon ok"><Icon name="file" size={26} /></span>
                  <strong>{inputs.file.name}</strong>
                  <span className="muted small">{Math.ceil(inputs.file.size / 1024)} KB · click to change</span>
                </motion.div>
              ) : (
                <motion.div key="empty" className="drop-in" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
                  <motion.span className="drop-icon" animate={{ y: [0, -5, 0] }} transition={{ duration: 2.4, repeat: Infinity, ease: "easeInOut" }}><Icon name="upload" size={26} /></motion.span>
                  <strong>Drop a PDF, DOCX, LaTeX or TXT file here</strong>
                  <span className="muted small">or click to choose a file</span>
                </motion.div>
              )}
            </AnimatePresence>
          </motion.div>
          <button type="button" className="link" aria-expanded={paste} onClick={() => setPaste((v) => !v)}>{paste ? "Hide pasted text" : "Or paste the resume text or LaTeX code"}</button>
          <AnimatePresence initial={false}>
            {paste && (
              <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} style={{ overflow: "hidden" }}>
                <textarea rows={7} aria-label="Resume text" placeholder="Paste resume text or LaTeX source. Layout and font checks need a PDF or DOCX."
                  value={inputs.resumeText} onChange={(e) => set({ resumeText: e.target.value, file: e.target.value.trim() ? null : inputs.file })} />
              </motion.div>
            )}
          </AnimatePresence>
        </div>
        <div>
          <label className="lbl" htmlFor="jd"><span className="step">2</span> Job description <span className="muted opt">optional · {jdWords ? jdWords + " words" : "needed for matching and keywords"}</span></label>
          <textarea id="jd" rows={9} placeholder="Paste the full job description here." value={inputs.jd} onChange={(e) => set({ jd: e.target.value })} />
        </div>
      </div>
      <div className="opts">
        <label>Region
          <select value={inputs.region} onChange={(e) => set({ region: e.target.value })}>
            {(meta?.regions || []).map((v) => <option key={v} value={v}>{cap(v)}</option>)}
          </select>
        </label>
        <label>Strictness
          <select value={inputs.strictness} onChange={(e) => set({ strictness: e.target.value })}>
            {(meta?.strictness || []).map((v) => <option key={v} value={v}>{cap(v)}</option>)}
          </select>
        </label>
        <label>Career stage
          <select value={inputs.stage} onChange={(e) => set({ stage: e.target.value })}>
            <option value="auto">Auto</option><option value="fresher">Fresher</option><option value="experienced">Experienced</option>
          </select>
        </label>
        <label>As-of date
          <input type="date" value={inputs.asOf} onChange={(e) => set({ asOf: e.target.value })} />
        </label>
        <span className="spacer" />
        <motion.button type="button" className="btn primary lg" disabled={busy} onClick={onAnalyse} whileHover={{ scale: busy ? 1 : 1.03 }} whileTap={{ scale: 0.97 }}>
          {busy ? <span className="spinner" aria-hidden="true" /> : <Icon name="spark" />}
          {busy ? "Analysing…" : "Analyse resume"}
        </motion.button>
      </div>
    </motion.section>
  );
}
