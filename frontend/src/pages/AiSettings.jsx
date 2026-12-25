import { useEffect, useState } from "react";
import { motion } from "motion/react";
import { send } from "../api.js";
import { Empty, Icon, Pill } from "../ui.jsx";

const AGENTS = [
  ["model_implementation", "Implementation agent", "Rewrites each line for the job."],
  ["model_feedback", "Feedback agent", "Reviews the rewrites as a recruiter would."],
  ["model_validation", "Validation agent", "Checks that no fact was added or changed. A different model from the first agent is less likely to share its mistakes."],
  ["model_format", "Format agent", "Designs the layout: font, sizes, spacing and section order. It is sent no text from the resume."],
];

/** Gemini key, a model per agent, and the limits of the loop. The key goes to the server once and never comes back. */
export default function AiSettings({ onError }) {
  const [state, setState] = useState(null);
  const [form, setForm] = useState(null);
  const [key, setKey] = useState("");
  const [models, setModels] = useState([]);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [perAgent, setPerAgent] = useState(null);     // null until the saved settings say whether the agents already differ

  const take = (s) => { setState(s); setForm((f) => f || s.settings); };
  useEffect(() => { send("/api/ai/settings").then(take).catch((e) => onError(e.message)); }, []);     // eslint-disable-line react-hooks/exhaustive-deps

  async function run(work) {
    onError("");
    setNote("");
    setBusy(true);
    try { setNote(await work()); } catch (e) { onError(e.message); } finally { setBusy(false); }
  }
  async function test() {
    const found = (await send("/api/ai/models")).models;
    setModels(found);
    return `The key works. It can use ${found.length} text models.`;
  }
  const saveKey = () => run(async () => { take(await send("/api/ai/key", "PUT", { key })); setKey(""); return test(); });
  const removeKey = () => run(async () => { take(await send("/api/ai/key", "DELETE")); setModels([]); return "The saved key was removed."; });
  const save = () => run(async () => {
    const s = await send("/api/ai/settings", "PUT", form);
    setState(s);
    setForm(s.settings);
    return "Settings saved.";
  });

  if (!form) return <Empty>Loading…</Empty>;
  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));
  const differ = new Set(AGENTS.map(([k]) => form[k])).size > 1;
  const split = perAgent ?? differ;
  const setAll = (v) => setForm((f) => ({ ...f, ...Object.fromEntries(AGENTS.map(([k]) => [k, v])) }));
  const merge = (on) => { setPerAgent(on); if (!on) setAll(form.model_implementation); };
  const number = (k, label, min, max, step, help) => (
    <label className="ai-field">{label}
      <input type="number" min={min} max={max} step={step} value={form[k] ?? state.defaults[k] ?? ""} onChange={(e) => set(k, e.target.value === "" ? "" : Number(e.target.value))} />
      <span className="muted small">{help}</span>
    </label>
  );

  return (
    <div>
      <motion.section className="hero small" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
        <h2 className="hero-title">AI <span className="grad-text">settings</span></h2>
        <p className="hero-sub">Three agents rephrase your resume lines for a job and a fourth designs the layout. They run on Google Gemini with your own key.</p>
      </motion.section>
      {note && <p className="alert ok" role="status"><Icon name="check" /> {note}</p>}

      <section className="card">
        <div className="row"><h2>Gemini API key</h2>{state.key_source ? <Pill kind="good">{state.key_source === "saved" ? "Key saved" : "Using GEMINI_API_KEY"}</Pill> : <Pill kind="warn">No key yet</Pill>}</div>
        <p className="muted">Create one at <a href="https://aistudio.google.com/apikey" target="_blank" rel="noreferrer">aistudio.google.com/apikey</a> with the Google account you use for Antigravity. An Antigravity login itself cannot be used here: Google's terms do not allow it as a model backend for other apps.</p>
        <form className="row" onSubmit={(e) => { e.preventDefault(); saveKey(); }}>
          <input type="password" className="ai-key" aria-label="Gemini API key" autoComplete="off" placeholder="Paste the key" value={key} onChange={(e) => setKey(e.target.value)} />
          <button type="submit" className="btn primary" disabled={busy || !key.trim()}>Save and test</button>
          {state.key_source && <button type="button" className="btn" disabled={busy} onClick={() => run(test)}>Test key</button>}
          {state.key_source === "saved" && <button type="button" className="btn" disabled={busy} onClick={removeKey}>Remove key</button>}
        </form>
        <p className="muted small">The key is kept in this computer's credential store, not in the database or the project folder.</p>
        <p className="alert warn block small">On the free tier, Google may use what you send to improve its products, and human reviewers may read it. With billing turned on, Google does not use it to improve its products. The agents send your summary, bullet points, job titles and the job description, but not your contact section.</p>
      </section>

      <form className="card ai-gap" onSubmit={(e) => { e.preventDefault(); save(); }}>
        <h2>Agents</h2>
        <datalist id="ai-models">{models.map((m) => <option key={m} value={m} />)}</datalist>
        <p className="muted">Every agent uses the one key above. By default they all use the same model too.</p>
        <label className="fmt-check"><input type="checkbox" checked={split} onChange={(e) => merge(e.target.checked)} /> Use a different model for each agent</label>
        <div className="ai-grid">
          {!split && (
            <label className="ai-field">Model for all agents
              <input type="text" list="ai-models" required value={form.model_implementation} onChange={(e) => setAll(e.target.value.trim())} />
              <span className="muted small">Used by the implementation, feedback, validation and format agents.</span>
            </label>
          )}
          {split && AGENTS.map(([k, label, help]) => (
            <label key={k} className="ai-field">{label}
              <input type="text" list="ai-models" required value={form[k] ?? state.defaults[k] ?? ""} onChange={(e) => set(k, e.target.value.trim())} />
              <span className="muted small">{help}</span>
            </label>
          ))}
          {number("max_rounds", "Rounds", 1, 4, 1, "How often a rejected line may be tried. Each round makes up to 3 calls.")}
          {number("max_lines", "Lines per run", 1, 40, 1, "Lines are taken from the top of the resume.")}
          {number("min_score", "Passing review score", 0, 10, 0.5, "Lowest recruiter review score, out of 10, that is accepted.")}
          {number("target_score", "Target ATS score", 0, 100, 1, "The scorer checks the resume before and after each round. At this overall score the agents stop calling the model. 0 turns this off.")}
        </div>
        <div className="row actions">
          <button type="submit" className="btn primary" disabled={busy}>Save settings</button>
          <button type="button" className="btn" disabled={busy} onClick={() => { setForm(state.defaults); setPerAgent(null); }}>Use defaults</button>
        </div>
      </form>
    </div>
  );
}
