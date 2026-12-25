import { Paper } from "../ResumeViewer.jsx";
import { Icon, Pill, cap, plural, toneFor } from "../ui.jsx";

const FONTS = ["Calibri", "Arial", "Helvetica", "Verdana", "Tahoma", "Georgia", "Garamond", "Cambria", "Times New Roman"];
const SIZES = [10, 10.5, 11, 11.5, 12];
const MARGINS = [0.5, 0.6, 0.75, 0.9, 1];
const WHO = { agent: "Chosen by the format agent", rules: "Chosen by the layout rules", default: "Plain layout" };
const LABEL = { font: "Font", body_pt: "Text size", margin_in: "Margins", line_spacing: "Line spacing", heading_caps: "Headings", heading_rule: "Headings", section_order: "Section order" };
const KIND = { strong: "good", competitive: "good", needs: "warn", weak: "bad" };

function Score({ label, value }) {
  return <div className="fmt-score"><span className="muted small">{label}</span><strong>{value ?? "–"}</strong>{value != null && <Pill kind={KIND[toneFor(value)]}>/ 100</Pill>}</div>;
}

/** How the resume looks, and a layout that fixes it. The layout never changes a word: it sets fonts, sizes, spacing and section order. */
export default function FormatPanel({ visual, look, style, setStyle, running, onDesign, onClear, busy }) {
  const open = (visual?.findings || []).filter((f) => f.fixed_by_layout);
  const manual = (visual?.findings || []).filter((f) => !f.fixed_by_layout);
  const set = (k, v) => setStyle({ ...style, [k]: v });
  const pick = (k, label, options, show = (v) => v) => (
    <label className="fmt-pick">{label}
      <select value={style[k]} onChange={(e) => set(k, k === "font" ? e.target.value : Number(e.target.value))}>
        {options.map((o) => <option key={o} value={o}>{show(o)}</option>)}
      </select>
    </label>
  );
  const rejected = (look?.attempts || []).filter((a) => a.source === "agent" && a.problems.length);
  return (
    <section className="ai-panel" aria-label="Layout and look">
      <div className="row">
        <h3>Layout and look</h3><span className="spacer" />
        {look && <button type="button" className="btn sm" onClick={onClear}>Remove layout</button>}
        <button type="button" className="btn" disabled={running || busy} onClick={() => onDesign(false)}>
          {running === "rules" ? <span className="spinner" aria-hidden="true" /> : <Icon name="check" />} Fix the layout
        </button>
        <button type="button" className="btn primary" disabled={running || busy} onClick={() => onDesign(true)}>
          {running === "ai" ? <span className="spinner" aria-hidden="true" /> : <Icon name="spark" />} {running === "ai" ? "Designing…" : "Design with the format agent"}
        </button>
      </div>
      {visual && !look && (
        <>
          <p className="muted small">{visual.judged
            ? <>Your file scores <strong>{visual.score} / 100</strong> for how it looks: {visual.facts.columns > 1 ? `${visual.facts.columns} columns` : "one column"}
              {visual.facts.fonts.length > 0 && <>, {visual.facts.fonts.slice(0, 2).join(" and ")}</>}{visual.facts.body_pt && <> at {visual.facts.body_pt} pt</>}
              {visual.facts.pages && <>, {plural(visual.facts.pages, "page")}</>}.</>
            : "Pasted text and LaTeX code have no measurable layout, so only section order and length are judged here."} The layout this tool builds is one column with a standard font. “Fix the layout” picks sizes, spacing and section order by rule; the format agent proposes its own, and code checks it before it is used. Neither changes a word, and the agent is sent no text from your resume.</p>
          {open.length > 0 && <ul className="applied">{open.map((f) => <li key={f.rule_id}><Pill kind={f.status === "fail" ? "bad" : "warn"}>{f.rule_id}</Pill> {f.title}<div className="muted small">{f.message}</div></li>)}</ul>}
        </>
      )}
      {look && (
        <>
          {look.message && <div className="alert warn"><Icon name="alert" /> <span>{look.message}</span></div>}
          <div className="fmt-scores">
            <Score label="Look of your file" value={look.before.judged ? look.before.score : null} />
            <Icon name="arrow" />
            <Score label="Look of the new layout" value={look.after.visual} />
            <div className="fmt-score"><span className="muted small">Length</span><strong>{plural(look.after.pages, "page")}</strong><span className="muted small">last page about {Math.round(look.after.last_page_fill * 100)}% full (estimate)</span></div>
          </div>
          <p><Pill kind="ok">{WHO[look.source]}</Pill> It was built, read back like an upload, and checked: same words, same sections, no new layout problems, score not lower.</p>
          <div className="fmt-controls">
            {pick("font", "Font", FONTS)}
            {pick("body_pt", "Text size", SIZES, (v) => `${v} pt`)}
            {pick("margin_in", "Margins", MARGINS, (v) => `${v} in`)}
            <label className="fmt-check"><input type="checkbox" checked={style.heading_caps} onChange={(e) => set("heading_caps", e.target.checked)} /> Capital headings</label>
            <label className="fmt-check"><input type="checkbox" checked={style.heading_rule} onChange={(e) => set("heading_rule", e.target.checked)} /> Line under headings</label>
          </div>
          <p className="muted small">Section order: {style.section_order.map(cap).join(" → ")}. Changing a setting here is checked again when you apply.</p>
          {look.reasons.length > 0 && <ul className="applied">{look.reasons.map((r, i) => <li key={i}><strong>{LABEL[r.setting] || cap(r.setting)}:</strong> {r.reason}</li>)}</ul>}
          {manual.length > 0 && <p className="muted small">Not fixable by layout: {manual.map((f) => `${f.title} (${f.rule_id})`).join("; ")}. See the Fixes tab.</p>}
          {rejected.length > 0 && (
            <details>
              <summary>Plans from the agent that were refused ({rejected.length})</summary>
              <ul className="applied">{rejected.map((a, i) => <li key={i}>{a.style.font}, {a.style.body_pt} pt, {a.style.margin_in} in margins<div className="muted small">{[...a.problems, ...(a.notes || [])].join(" ")}</div></li>)}</ul>
            </details>
          )}
          <details open>
            <summary>Preview of the new layout</summary>
            <div className="fmt-preview"><Paper items={look.view.items} person={look.view.name} style={style} /></div>
          </details>
          <p className="muted small">Press “Apply” below to build the DOCX, LaTeX and text files in this layout, with or without the changes ticked.</p>
        </>
      )}
    </section>
  );
}
