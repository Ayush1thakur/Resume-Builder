import { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { buildForm, getMeta, post, send } from "./api.js";
import { ThemePicker } from "./theme.jsx";
import { Icon } from "./ui.jsx";
import InputPanel from "./InputPanel.jsx";
import ScoreBoard from "./ScoreBoard.jsx";
import Overview from "./tabs/Overview.jsx";
import Fixes from "./tabs/Fixes.jsx";
import Keywords from "./tabs/Keywords.jsx";
import Update from "./tabs/Update.jsx";
import AgentPanel from "./tabs/AgentPanel.jsx";
import FormatPanel from "./tabs/FormatPanel.jsx";
import Rules from "./tabs/Rules.jsx";
import Parsed from "./tabs/Parsed.jsx";
import Search from "./tabs/Search.jsx";
import Viewer from "./tabs/Viewer.jsx";
import Studio from "./pages/Studio.jsx";
import History from "./pages/History.jsx";
import AiSettings from "./pages/AiSettings.jsx";

const PAGES = [["analyse", "Analyse"], ["studio", "LaTeX studio"], ["history", "History"], ["ai", "AI settings"]];
const pageFromHash = () => { const h = window.location.hash.replace(/^#\/?/, ""); return PAGES.some((p) => p[0] === h) ? h : "analyse"; };

const today = () => {
  const t = new Date();
  return `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, "0")}-${String(t.getDate()).padStart(2, "0")}`;
};

function tabList(r) {
  const problems = r.rule_results.filter((x) => x.status === "warn" || x.status === "fail").length;
  const missing = (r.keyword_table || []).filter((k) => k.status === "missing").length;
  return [
    ["overview", "Overview"],
    ["fixes", "What to fix", (r.fix_list || []).length],
    ["keywords", "Keywords", r.coverage ? missing : null],
    ["update", "Update resume", (r.proposals || []).length],
    ["viewer", "Resume viewer"],
    ["rules", "All checks", problems],
    ["parsed", "Parser view"],
    ["search", "Recruiter search"],
  ];
}

export default function App() {
  const [meta, setMeta] = useState(null);
  const [inputs, setInputs] = useState({ file: null, resumeText: "", jd: "", region: "", strictness: "", stage: "auto", asOf: today() });
  const [report, setReport] = useState(null);
  const [analysedFile, setAnalysedFile] = useState(null);
  const [tab, setTab] = useState("overview");
  const [excluded, setExcluded] = useState([]);
  const [picked, setPicked] = useState(() => new Set());
  const [choices, setChoices] = useState({});
  const [rewrite, setRewrite] = useState(null);
  const [userResults, setUserResults] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const resultsRef = useRef(null);
  const [page, setPage] = useState(pageFromHash);
  const [seed, setSeed] = useState(null);
  const [aiRun, setAiRun] = useState(null);
  const [aiRunning, setAiRunning] = useState(false);
  const [look, setLook] = useState(null);            // the designed layout: the /api/format answer
  const [lookStyle, setLookStyle] = useState(null);  // its style, which the user may adjust
  const [lookRunning, setLookRunning] = useState(""); // "", "rules" or "ai"
  const lookJob = useRef(0);
  const aiJob = useRef(0);                  // a new analysis makes an older agent run irrelevant

  useEffect(() => {
    const onHash = () => setPage(pageFromHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  function go(p) {
    setError("");
    setPage(p);
    window.location.hash = p === "analyse" ? "/" : "/" + p;
    window.scrollTo?.(0, 0);
  }

  function openInStudio(text) {
    setSeed({ text, jd: inputs.jd, at: Date.now() });
    go("studio");
  }

  useEffect(() => {
    getMeta()
      .then((m) => { setMeta(m); setInputs((s) => ({ ...s, region: m.default_region, strictness: m.default_strictness })); })
      .catch(() => setError("The API server is not answering. Start it in another terminal with: ats serve"));
  }, []);

  const scrollToResults = () => setTimeout(() => resultsRef.current?.scrollIntoView?.({ behavior: "smooth", block: "start" }), 60);

  async function analyse({ keepTab = false, withInputs = inputs, withExcluded = excluded } = {}) {
    setError("");
    let fd;
    try { fd = buildForm(withInputs, withExcluded); } catch (e) { setError(e.message); return; }
    setBusy(true);
    try {
      const rep = await post("/api/analyze", fd);
      if (rep.fatal) { setError(rep.fatal.message || "This file could not be read."); setReport(null); return; }
      aiJob.current += 1;
      setAiRun(null);
      setAiRunning(false);
      clearLook();
      setReport(rep);
      setAnalysedFile(withInputs.file);
      setRewrite(null);
      setPicked(new Set((rep.proposals || []).filter((p) => p.selected).map((p) => p.id)));
      setChoices({});
      if (!keepTab) { setTab("overview"); scrollToResults(); }
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  function startFresh() {
    setExcluded([]);
    setUserResults([]);
    analyse({ withExcluded: [] });
  }

  function changeExcluded(next) {
    setExcluded(next);
    analyse({ keepTab: true, withExcluded: next });
  }

  async function runAgents() {
    setError("");
    const job = ++aiJob.current;
    const current = () => job === aiJob.current;
    let form;
    try { form = () => buildForm(inputs, excluded); form(); } catch (e) { setError(e.message); return; }
    const old = new Set(report.proposals.filter((p) => p.category === "ai").map((p) => p.id));      // the last run's rewrites
    setPicked((s) => new Set([...s].filter((x) => !old.has(x))));
    setReport((r) => ({ ...r, proposals: r.proposals.filter((p) => !old.has(p.id)) }));
    clearLook();                                      // the run designs a layout too
    setAiRunning(true);
    setAiRun(null);
    try {
      const fd = form();
      fd.append("parent_run_id", report.saved_run_id ?? "");
      const { ai_run_id: id } = await post("/api/ai/optimize", fd);
      for (;;) {
        const run = await send(`/api/ai/runs/${id}`);
        if (!current()) return;
        if (run.status !== "running") {
          const { proposals, layout } = run.status === "done" ? await post(`/api/ai/runs/${id}/proposals`, form()) : { proposals: [] };
          if (!current()) return;
          if (layout) { setLook(layout); setLookStyle(layout.style); }
          setReport((r) => ({ ...r, proposals: [...proposals, ...r.proposals] }));
          setAiRun(run);
          return;
        }
        setAiRun(run);
        await new Promise((done) => setTimeout(done, 1500));
      }
    } catch (e) {
      if (current()) setError(e.message);
    } finally {
      if (current()) setAiRunning(false);
    }
  }

  function clearLook() {
    lookJob.current++;
    setLook(null);
    setLookStyle(null);
    setLookRunning("");
  }

  async function designLayout(useAi) {
    setError("");
    const job = ++lookJob.current;
    let fd;
    try { fd = buildForm(inputs, excluded); } catch (e) { setError(e.message); return; }
    fd.append("parent_run_id", report.saved_run_id ?? "");
    fd.append("use_ai", useAi ? "1" : "0");
    setLookRunning(useAi ? "ai" : "rules");
    try {
      const res = await post("/api/format", fd);
      if (job !== lookJob.current) return;
      setLook(res);
      setLookStyle(res.style);
    } catch (e) {
      if (job === lookJob.current) setError(e.message);
    } finally {
      if (job === lookJob.current) setLookRunning("");
    }
  }

  async function applyEdits() {
    setError("");
    let fd;
    try { fd = buildForm(inputs, excluded); } catch (e) { setError(e.message); return; }
    fd.append("selected", JSON.stringify([...picked]));
    fd.append("choices", JSON.stringify(choices));
    fd.append("parent_run_id", report.saved_run_id ?? "");
    if (aiRun?.status === "done") fd.append("ai_run_id", aiRun.id);
    if (lookStyle) fd.append("style", JSON.stringify(lookStyle));
    setBusy(true);
    try {
      setRewrite(await post("/api/rewrite", fd));
      scrollToResults();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  function continueWithUpdated() {
    const next = { ...inputs, file: new File([rewrite.text], (rewrite.filename || "Resume") + ".txt", { type: "text/plain" }), resumeText: "" };
    setInputs(next);
    analyse({ withInputs: next });
  }

  async function runQuery(q) {
    setError("");
    let fd;
    try { fd = buildForm(inputs, excluded); } catch (e) { setError(e.message); return; }
    fd.append("query", q);
    try {
      const res = await post("/api/search", fd);
      setUserResults((prev) => [res, ...prev]);
    } catch (e) {
      setError(e.message);
    }
  }

  const views = report && {
    overview: <Overview r={report} go={setTab} />,
    fixes: <Fixes r={report} />,
    keywords: <Keywords r={report} excluded={excluded} onExclude={(t) => changeExcluded(excluded.includes(t) ? excluded : [...excluded, t])} onRestore={() => changeExcluded([])} />,
    update: <Update r={report} picked={picked} setPicked={setPicked} choices={choices} setChoices={setChoices} rewrite={rewrite}
      onApply={applyEdits} onBack={() => setRewrite(null)} onContinue={continueWithUpdated} onOpenStudio={openInStudio} busy={busy}
      layoutOnly={!!lookStyle}
      agents={<>
        <AgentPanel run={aiRun} running={aiRunning} hasJd={!!report.coverage} onStart={runAgents} onSettings={() => go("ai")} busy={busy} />
        <FormatPanel visual={report.visual} look={look} style={lookStyle} setStyle={setLookStyle} running={lookRunning} onDesign={designLayout} onClear={clearLook} busy={busy} agentsRunning={aiRunning} />
      </>} />,
    viewer: <Viewer r={report} file={analysedFile} onOpenStudio={openInStudio} />,
    rules: <Rules r={report} />,
    parsed: <Parsed r={report} />,
    search: <Search r={report} userResults={userResults} onQuery={runQuery} />,
  };

  return (
    <>
      <div className="backdrop" aria-hidden="true"><i /><i /><i /></div>
      <AnimatePresence>
        {busy && <motion.div className="progress" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}><i /></motion.div>}
      </AnimatePresence>

      <header className="top">
        <div className="wrap top-in">
          <motion.div className="brand" initial={{ opacity: 0, x: -12 }} animate={{ opacity: 1, x: 0 }} transition={{ duration: 0.4 }}>
            <span className="logo"><Icon name="check" size={20} /></span>
            <div>
              <h1>Resume ATS Checker</h1>
              <p className="sub">Score it, match it to the job, fix it.</p>
            </div>
          </motion.div>
          <nav className="nav" aria-label="Pages">
            {PAGES.map(([id, label]) => (
              <button key={id} type="button" className="nav-link" aria-current={page === id ? "page" : undefined} onClick={() => go(id)}>
                {page === id && <motion.span layoutId="nav-pill" className="nav-pill" transition={{ type: "spring", stiffness: 420, damping: 34 }} />}
                <span>{label}</span>
              </button>
            ))}
          </nav>
          <ThemePicker />
        </div>
      </header>

      <main className="wrap">
        <AnimatePresence>
          {error && page !== "analyse" && (
            <motion.div className="alert bad top-gap" role="alert" initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: "auto" }} exit={{ opacity: 0, height: 0 }}>
              <Icon name="alert" /> <span>{error}</span>
              <button type="button" className="icon-btn sm" aria-label="Dismiss" onClick={() => setError("")}><Icon name="x" size={14} /></button>
            </motion.div>
          )}
        </AnimatePresence>
        {/* Studio stays mounted so its code survives a visit to another page */}
        <div hidden={page !== "studio"}><Studio seed={seed} onError={setError} /></div>
        {page === "history" && <History onError={setError} />}
        {page === "ai" && <AiSettings onError={setError} />}
        <div hidden={page !== "analyse"}>
        <motion.section className="hero" initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5, delay: 0.05 }}>
          <h2 className="hero-title">See your resume the way <span className="grad-text">hiring software</span> does</h2>
          <p className="hero-sub">Upload a resume, paste the job description, and get a score, the missing keywords and an updated resume. Scoring runs on this computer; only the optional AI agents send text to Google Gemini.</p>
        </motion.section>

        <InputPanel inputs={inputs} setInputs={setInputs} meta={meta} busy={busy} onAnalyse={startFresh} />

        <AnimatePresence>
          {error && page === "analyse" && (
            <motion.div className="alert bad" role="alert" initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: "auto" }} exit={{ opacity: 0, height: 0 }}>
              <Icon name="alert" /> <span>{error}</span>
              <button type="button" className="icon-btn sm" aria-label="Dismiss" onClick={() => setError("")}><Icon name="x" size={14} /></button>
            </motion.div>
          )}
        </AnimatePresence>

        {report && (
          <div ref={resultsRef} className="results">
            <ScoreBoard r={report} key={report.run_id} />
            <nav className="tabs" role="tablist" aria-label="Report sections">
              {tabList(report).map(([id, label, n]) => (
                <button key={id} type="button" role="tab" aria-selected={tab === id} className="tab" onClick={() => setTab(id)}>
                  {tab === id && <motion.span layoutId="tab-pill" className="tab-pill" transition={{ type: "spring", stiffness: 420, damping: 34 }} />}
                  <span className="tab-label">{label}{n !== null && n !== undefined && <span className="n">{n}</span>}</span>
                </button>
              ))}
            </nav>
            <AnimatePresence mode="wait">
              <motion.section key={tab + (tab === "update" && rewrite ? "-done" : "")} className="card panel" role="tabpanel" data-tab={tab}
                initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} transition={{ duration: 0.22 }}>
                {views[tab]}
              </motion.section>
            </AnimatePresence>
          </div>
        )}
        </div>

        {meta && (
          <footer className="foot">
            <strong>Read this before trusting a number</strong>
            <ul>{(meta.notices || []).map((n) => <li key={n}>{n}</li>)}</ul>
            <span className="muted small">v{meta.tool_version} · rules config {meta.config_version}</span>
          </footer>
        )}
      </main>
    </>
  );
}
