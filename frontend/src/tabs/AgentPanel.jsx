import { useEffect, useRef } from "react";
import { Icon, Pill, plural } from "../ui.jsx";

const NAMES = { implementation: "Implementation", feedback: "Feedback", validation: "Validation", format: "Format", scorer: "Scorer", harness: "Harness" };
const LEVEL = { info: "", warn: "warn", error: "bad" };
const clock = (at) => (at || "").slice(11, 19);

/** The run's log: every call, check and decision, newest at the bottom, kept in view while the agents work. */
function Log({ events, live }) {
  const box = useRef(null);
  useEffect(() => { if (live && box.current) box.current.scrollTop = box.current.scrollHeight; }, [events.length, live]);
  return (
    <details className="ai-log" open={live || undefined}>
      <summary>Log ({events.length} {events.length === 1 ? "entry" : "entries"})</summary>
      <ol ref={box} aria-live="polite" aria-label="Agent log">
        {events.map((e, i) => (
          <li key={i} className={"lv-" + e.level}>
            <span className="code muted">{clock(e.at)}</span>
            <Pill kind={LEVEL[e.level]}>{NAMES[e.agent] || "Harness"}{e.round ? ` · round ${e.round}` : ""}</Pill>
            <span>{e.message}</span>
          </li>
        ))}
      </ol>
    </details>
  );
}
const signed = (v) => (v > 0 ? "+" : "") + v.toFixed(1);

/** Starts the three agents, shows each call as it finishes, then what was accepted and rejected and why. */
export default function AgentPanel({ run, running, hasJd, onStart, onSettings, busy }) {
  const tokens = (run?.steps || []).reduce((n, s) => n + s.input_tokens + s.output_tokens, 0);
  const accepted = (run?.suggestions || []).filter((s) => s.status === "accepted");
  const others = (run?.suggestions || []).filter((s) => s.status !== "accepted");
  const events = run?.events || [];
  return (
    <section className="ai-panel" aria-label="AI agents">
      <div className="row">
        <h3>Rephrase with AI agents</h3><span className="spacer" />
        <button type="button" className="btn sm" onClick={onSettings}>AI settings</button>
        <button type="button" className="btn primary" disabled={!hasJd || running || busy} onClick={onStart}>
          {running ? <span className="spinner" aria-hidden="true" /> : <Icon name="spark" />} {running ? "Agents working…" : run ? "Run again" : "Run agents"}
        </button>
      </div>
      <p className="muted small">{hasJd
        ? "One run, four agents: one rewrites your lines for this job, one reviews them as a recruiter, one checks the facts, and one designs the layout. Code runs the loop, checks every answer and scores each result. This sends your summary, bullets, job titles and the job description to Google Gemini; the format agent is sent no resume text."
        : "Paste a job description above and analyse again to use the agents."}</p>
      {run && run.steps.length > 0 && (
        <ol className="ai-steps" aria-live="polite">
          {run.steps.map((s, i) => <li key={i}><Pill kind="ok">Round {s.round}</Pill> {NAMES[s.agent]} <span className="muted small">{s.model}, {(s.duration_ms / 1000).toFixed(1)} s</span></li>)}
        </ol>
      )}
      {running && events.length === 0 && <p className="muted small" role="status">Starting…</p>}
      {events.length > 0 && <Log events={events} live={running} />}
      {run?.status === "error" && <div className="alert bad" role="alert"><Icon name="alert" /> <span>{run.message}</span></div>}
      {run?.status === "done" && (
        <>
          {run.message && <div className="alert warn"><Icon name="alert" /> <span>{run.message}</span></div>}
          <p><strong>{plural(accepted.length, "rewrite")} passed</strong>, {others.length} did not.
            {accepted.length > 0 && <> Applying all of them moves the overall score {signed(run.overall_after - run.overall_before)} and the JD match {signed(run.jd_after - run.jd_before)}. They are listed below, unticked, for you to confirm.</>}
            {run.lines_skipped > 0 && <> {plural(run.lines_skipped, "line")} left out by the lines-per-run limit.</>}
            <span className="muted small"> {tokens.toLocaleString()} tokens.</span></p>
          {others.length > 0 && (
            <details>
              <summary>Lines left as they are ({others.length})</summary>
              <ul className="applied">
                {others.map((s) => <li key={s.id}>{s.before_text}{s.after_text && <> → <span className="del">{s.after_text}</span></>}<div className="muted small">{s.reason}</div></li>)}
              </ul>
            </details>
          )}
        </>
      )}
    </section>
  );
}
