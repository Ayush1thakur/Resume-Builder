import { useEffect, useRef } from "react";
import { Icon, Pill, plural } from "../ui.jsx";

const NAMES = { implementation: "Implementation", feedback: "Feedback", validation: "Validation", format: "Format", scorer: "Scorer", harness: "Harness" };
const LEVEL = { info: "", warn: "warn", error: "bad" };
const clock = (at) => (at || "").slice(11, 19);

const WHY = { "target reached": "target score reached", "round limit": "round limit reached", "nothing left to retry": "nothing left to retry", "model error": "model error" };

/** What each round did and cost, and whether that many rounds were needed. */
function Summary({ run }) {
  const rows = run.summary?.rounds || [];
  if (!run.summary) return null;
  const sum = (k) => rows.reduce((n, r) => n + r[k], 0);
  const look = run.layout;
  const formatCalls = (look?.attempts || []).filter((a) => a.source === "agent").length;
  return (
    <div className="ai-summary">
      <h4>Summary of this run</h4>
      {rows.length > 0 && (
        <div className="scroll">
          <table className="runs" aria-label="Rounds of this run">
            <thead><tr><th>Round</th><th className="num">Lines sent</th><th className="num">Accepted</th><th className="num">Blocked by code</th><th className="num">Rejected by review</th>
              <th className="num">Unchanged</th><th className="num">Model calls</th><th className="num">Tokens</th><th className="num">Time</th><th className="num">ATS score after</th><th>Ended because</th></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.round}><td>{r.round}</td><td className="num">{r.sent}</td><td className="num"><b>{r.accepted}</b></td><td className="num">{r.blocked}</td><td className="num">{r.rejected}</td>
                  <td className="num">{r.unchanged}</td><td className="num">{r.calls}</td><td className="num">{r.tokens.toLocaleString()}</td><td className="num">{(r.duration_ms / 1000).toFixed(1)} s</td>
                  <td className="num">{r.overall == null ? "–" : r.overall.toFixed(1)}</td><td>{WHY[r.stopped] || ""}</td></tr>
              ))}
              <tr className="total"><td>Total</td><td className="num" /><td className="num"><b>{sum("accepted")}</b></td><td className="num">{sum("blocked")}</td><td className="num">{sum("rejected")}</td>
                <td className="num">{sum("unchanged")}</td><td className="num">{sum("calls")}</td><td className="num">{sum("tokens").toLocaleString()}</td><td className="num">{(sum("duration_ms") / 1000).toFixed(1)} s</td>
                <td className="num">{run.overall_after?.toFixed(1)}</td><td /></tr>
            </tbody>
          </table>
        </div>
      )}
      <p className="small">Overall {run.overall_before?.toFixed(1)} → {run.overall_after?.toFixed(1)}, JD match {run.jd_before?.toFixed(1)} → {run.jd_after?.toFixed(1)} with every accepted rewrite applied.
        {look && <> Layout: {look.source === "agent" ? "chosen by the format agent" : look.source === "rules" ? "chosen by the rules" : "plain default"} ({look.style.font}, {look.style.body_pt} pt), look {look.after.visual} / 100, {formatCalls} format-agent {formatCalls === 1 ? "call" : "calls"}.</>}</p>
      <p className="alert ok block small"><strong>Rounds: </strong>{run.summary.advice} You allowed {run.settings?.max_rounds}; change it on AI settings.</p>
    </div>
  );
}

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
          <Summary run={run} />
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
