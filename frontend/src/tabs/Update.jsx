import { motion } from "motion/react";
import { CountUp, Empty, Icon, Item, Pill, plural } from "../ui.jsx";
import ResumeViewer from "../ResumeViewer.jsx";

export const GROUPS = [
  ["ai", "AI rephrasing", "Passed the recruiter review, the fact check and the scorer. Read each one and tick it only if it is true. It replaces smaller edits to the same line."],
  ["wording", "Wording", "Weak openers, filler words and clichés."],
  ["formatting", "Formatting", "Dates, casing, bullets and headings in the form parsers expect."],
  ["cleanup", "Clean-up", "Lines that should not be on a resume."],
  ["keywords", "Keywords from the job", "These add a claim. Tick only what is true for you."],
];

function Change({ p, choices, setChoices }) {
  if (p.kind === "add_skill") {
    return <span>Add <span className="ins">{p.after}</span> to the Skills section{parseFloat(p.gain) > 0 && <span className="muted small">  +{p.gain} JD match</span>}</span>;
  }
  if (p.kind === "delete_line") return <span className="del">{p.before || p.context}</span>;
  return (
    <span>
      {p.before ? <><span className="del">{p.before}</span> → </> : "Insert "}
      {p.choices && p.choices.length ? (
        <select aria-label="Replacement" value={choices[p.id] || p.after} onChange={(e) => setChoices((c) => ({ ...c, [p.id]: e.target.value }))}>
          {p.choices.map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
      ) : <span className="ins">{p.after || "(removed)"}</span>}
    </span>
  );
}

export function EditRow({ p, i, on, toggle, choices, setChoices }) {
  return (
    <Item i={i} className={"edit" + (on ? " on" : "")}>
      <input type="checkbox" checked={on} aria-label={p.title} onChange={() => toggle(p.id)} />
      <div>
        <div className="hd">
          <strong>{p.title}</strong><span className="code muted small">{p.rule_id}</span>
          {p.needs_confirmation && <Pill kind="warn">you confirm it is true</Pill>}
          {p.source !== "deterministic" && <Pill kind="ok">{p.source}</Pill>}
        </div>
        <div className="chg"><Change p={p} choices={choices} setChoices={setChoices} /></div>
        {p.context && p.kind === "replace" && <div className="muted small">In: {p.context}</div>}
        <div className="muted small">{p.reason}</div>
      </div>
    </Item>
  );
}

/** What an update actually changed, edit by edit. */
export function AppliedList({ changes }) {
  if (!changes || !changes.length) return null;
  return (
    <details open>
      <summary>Applied changes ({changes.length})</summary>
      <ul className="applied">
        {changes.map((c) => (
          <li key={c.id}><span className="code muted small">{c.rule_id}</span> {c.title}:{" "}
            {c.kind === "add_skill" ? <>added <span className="ins">{c.after}</span> to Skills</>
              : c.kind === "delete_line" ? <span className="del">{c.before || c.context}</span>
              : <>{c.before && <span className="del">{c.before}</span>}{c.before ? " → " : ""}<span className="ins">{c.after || "(removed)"}</span></>}</li>
        ))}
      </ul>
    </details>
  );
}

function Delta({ label, a, b, i }) {
  const d = parseFloat(b.score) - parseFloat(a.score);
  return (
    <motion.div className="delta" initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.08 * i }}>
      <div className="score-name">{label}</div>
      <div className="delta-num"><CountUp value={b.score} /><small> was {a.score}</small></div>
      <div className={"delta-chg " + (d > 0 ? "t-strong" : d < 0 ? "t-weak" : "muted")}>{d > 0 ? "▲ +" : d < 0 ? "▼ " : ""}{d.toFixed(1)}</div>
    </motion.div>
  );
}

function Result({ w, onBack, onContinue, onOpenStudio }) {
  const rows = [["Overall", "overall"], ["Parseability", "parseability"], ["Quality", "quality"], ["JD match", "jd_match"]].filter(([, k]) => w.before[k] && w.after[k]);
  return (
    <>
      <div className="row">
        <h2>Updated resume</h2><span className="spacer" />
        <a className="btn primary" href={`/api/download/${w.token}/docx`}><Icon name="download" /> Download DOCX</a>
        <a className="btn" href={`/api/download/${w.token}/tex`}><Icon name="download" /> Download LaTeX</a>
        <a className="btn" href={`/api/download/${w.token}/txt`}><Icon name="download" /> Download TXT</a>
      </div>
      <div className="deltas">{rows.map(([label, k], i) => <Delta key={k} label={label} a={w.before[k]} b={w.after[k]} i={i} />)}</div>
      <p>{plural(w.applied, "change")} applied{w.view.style && <>, in the chosen layout ({w.view.style.font}, {w.view.style.body_pt} pt){w.visual && <>, which scores {w.visual.score} / 100 for its look</>}</>}. {plural(w.fixed.length, "check")} fixed, {w.remaining} still open.</p>
      {w.new_issues.length > 0 && (
        <div className="alert warn block">
          <strong>New warnings after the update: </strong>{w.new_issues.map((x) => `${x.title} (${x.rule_id})`).join("; ")}.
          This usually means a skill was added to the list but is not yet shown in a bullet, or several bullets now open with the same verb. Edit those by hand.
        </div>
      )}
      <div className="row actions">
        <button type="button" className="btn" onClick={onBack}><Icon name="back" /> Back to the changes</button>
        <button type="button" className="btn" onClick={onContinue}>Analyse the updated resume <Icon name="arrow" /></button>
      </div>
      <AppliedList changes={w.changes} />
      {w.fixed.length > 0 && (
        <details>
          <summary>Checks fixed ({w.fixed.length})</summary>
          <ul>{w.fixed.map((x) => <li key={x.rule_id}>{x.title} <span className="code muted small">{x.rule_id}</span></li>)}</ul>
        </details>
      )}
      <h3>View the updated resume</h3>
      <ResumeViewer view={w.view} name={w.filename || "Resume"} onOpenStudio={onOpenStudio && (() => onOpenStudio(w.view.latex))} />
      <details>
        <summary>Changes, line by line</summary>
      <div className="doc">
        {w.lines.map((l, i) => {
          const tip = (l.notes || []).join("; ");
          if (l.status === "deleted") return <div key={i} className="ln removed" title={tip}>{l.before}</div>;
          const cls = "ln" + (l.role === "heading" ? " heading" : "") + (l.status === "changed" ? " changed" : l.status === "inserted" ? " added" : "");
          return (
            <div key={i}>
              <div className={cls} title={tip}>{l.text}</div>
              {l.status === "changed" && <div className="was">{l.before}</div>}
            </div>
          );
        })}
      </div>
      </details>
    </>
  );
}

export default function Update({ r, picked, setPicked, choices, setChoices, rewrite, onApply, onBack, onContinue, onOpenStudio, busy, agents, layoutOnly = false }) {
  if (rewrite) return <Result w={rewrite} onBack={onBack} onContinue={onContinue} onOpenStudio={onOpenStudio} />;
  const props = r.proposals || [];
  if (!props.length) return (
    <>
      {agents}
      {layoutOnly && <div className="row actions"><button type="button" className="btn primary" disabled={busy} onClick={onApply}><Icon name="spark" /> Apply the layout</button></div>}
      <Empty>No automatic changes to suggest for this resume.</Empty>
    </>
  );
  const toggle = (id) => setPicked((s) => { const n = new Set(s); if (n.has(id)) n.delete(id); else n.add(id); return n; });
  const known = new Set(GROUPS.map((g) => g[0]));
  const sections = [...GROUPS, ["", "Other", ""]].map(([cat, title, note]) => [title, note, props.filter((p) => (cat ? p.category === cat : !known.has(p.category)))]).filter((s) => s[2].length);
  let n = 0;
  return (
    <>
      <h2>Update the resume</h2>
      {agents}
      <p className="muted">Safe ones are ticked. Anything that adds a claim about you is left unticked for you to confirm. The result is re-scored, and you can view and download it as DOCX, LaTeX or plain text.</p>
      <div className="sticky-bar">
        <motion.button type="button" className="btn primary" disabled={busy || (picked.size === 0 && !layoutOnly)} onClick={onApply} whileHover={{ scale: 1.03 }} whileTap={{ scale: 0.97 }}>
          {busy ? <span className="spinner" aria-hidden="true" /> : <Icon name="spark" />} Apply {picked.size === 0 && layoutOnly ? "the layout" : plural(picked.size, "change") + (layoutOnly ? " and the layout" : "")}
        </motion.button>
        <button type="button" className="btn sm" onClick={() => setPicked(new Set(props.map((p) => p.id)))}>Select all ({props.length})</button>
        <button type="button" className="btn sm" onClick={() => setPicked(new Set(props.filter((p) => p.selected).map((p) => p.id)))}>Select safe changes</button>
        <button type="button" className="btn sm" onClick={() => setPicked(new Set())}>Select none</button>
      </div>
      {sections.map(([title, note, items]) => {
        const all = items.every((p) => picked.has(p.id));
        const flip = () => setPicked((s) => { const n = new Set(s); items.forEach((p) => (all ? n.delete(p.id) : n.add(p.id))); return n; });
        return (
        <section key={title}>
          <div className="row group-hd"><h3>{title} ({items.length})</h3>
            <button type="button" className="link" onClick={flip}>{all ? "Clear" : "Select all"} in {title.toLowerCase()}</button></div>
          {note && <p className="muted small">{note}</p>}
          {items.map((p) => <EditRow key={p.id} p={p} i={n++} on={picked.has(p.id)} toggle={toggle} choices={choices} setChoices={setChoices} />)}
        </section>
        );
      })}
    </>
  );
}
