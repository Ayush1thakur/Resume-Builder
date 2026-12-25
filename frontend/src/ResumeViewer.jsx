import { useEffect, useMemo, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { Icon } from "./ui.jsx";

const RX_TOKEN = /(\\(?:[a-zA-Z@]+\*?|.))|(%.*$)|([{}[\]])|(\$)/g;
const RX_DATES = /^(.*?)[\s|,(–-]+((?:[A-Za-z]{3,9}\.?\s+)?(?:19|20)\d{2}\s*[-–]+\s*(?:(?:[A-Za-z]{3,9}\.?\s+)?(?:19|20)\d{2}|present|current|till date|now))\)?$/i;

/** One line of LaTeX as coloured spans. */
function highlight(line) {
  const out = [];
  let last = 0, k = 0;
  for (const m of line.matchAll(RX_TOKEN)) {
    if (m.index > last) out.push(line.slice(last, m.index));
    out.push(<span key={k++} className={m[1] ? "tk-cmd" : m[2] ? "tk-com" : m[3] ? "tk-br" : "tk-math"}>{m[0]}</span>);
    last = m.index + m[0].length;
  }
  if (last < line.length) out.push(line.slice(last));
  return out;
}

function Code({ text, latex }) {
  const lines = useMemo(() => text.replace(/\n$/, "").split("\n"), [text]);
  return (
    <pre className="codeview" tabIndex={0}>
      <code>{lines.map((ln, i) => <span key={i} className="cl">{latex ? highlight(ln) : ln}{"\n"}</span>)}</code>
    </pre>
  );
}

/** Word-level difference: the words of `after`, each flagged if it is not in `before` (longest common subsequence). */
export function diffWords(before, after) {
  const a = before.split(/\s+/).filter(Boolean), b = after.split(/\s+/).filter(Boolean);
  const m = Array.from({ length: a.length + 1 }, () => new Uint16Array(b.length + 1));
  for (let i = a.length - 1; i >= 0; i--) for (let j = b.length - 1; j >= 0; j--) m[i][j] = a[i] === b[j] ? m[i + 1][j + 1] + 1 : Math.max(m[i + 1][j], m[i][j + 1]);
  const out = [];
  let i = 0, j = 0;
  while (j < b.length) {
    if (i < a.length && a[i] === b[j]) { out.push({ t: b[j], added: false }); i++; j++; }
    else if (i < a.length && m[i + 1][j] >= m[i][j + 1]) i++;
    else { out.push({ t: b[j], added: true }); j++; }
  }
  return out;
}

/** Text with the words an applied change added or replaced marked. On-screen only; files never carry this. */
function Marked({ it, on }) {
  if (!on || !it.status || it.status === "same") return it.text;
  if (it.status === "inserted" || !it.before) return <mark className="hl">{it.text}</mark>;
  const parts = diffWords(it.before, it.text);
  if (!parts.some((p) => p.added)) return it.text;                       // only words were removed
  return parts.map((p, k) => <span key={k}>{k ? " " : ""}{p.added ? <mark className="hl">{p.t}</mark> : p.t}</span>);
}

const tipOf = (it) => (it.status && it.status !== "same" ? [...(it.notes || []), it.before ? "Was: " + it.before : "New line"].join("\n") : undefined);
const cls = (base, it, on) => base + (on && it.status && it.status !== "same" ? " pp-changed" : "");

/** The resume laid out as a page. Rendered from the parsed lines, so it shows what the tool read. */
const SERIF = new Set(["Georgia", "Garamond", "Cambria", "Times New Roman"]);
const IN = 60 / 8.27;        // the page is 60em wide and stands for A4, so this is one inch in em

/** How a layout style (see layout.py) looks on the page preview. */
function lookOf(style) {
  if (!style) return {};
  const k = style.body_pt / 10.5;
  return {
    page: { padding: `${style.margin_in * IN}em`, fontFamily: `"${style.font}", ${SERIF.has(style.font) ? "Georgia, serif" : "Carlito, Arial, sans-serif"}` },
    body: { fontSize: `${k}em`, lineHeight: 1.22 * style.line_spacing + 0.08 },
    flags: { "data-caps": style.heading_caps ? "1" : "0", "data-rule": style.heading_rule ? "1" : "0" },
  };
}

export function Paper({ items, zoom = 100, person, marks = false, style = null }) {
  const look = lookOf(style);
  const blocks = [];
  const contact = items.filter((it) => it.role === "contact");
  const nameItem = contact.find((it) => person && it.text.trim() === person.trim()) || contact[0];   // the name is not always the first line
  let list = null;
  items.forEach((it, i) => {
    if (it.bullet && it.section !== "skills") {
      if (!list) { list = []; blocks.push(<ul key={"u" + i}>{list}</ul>); }
      list.push(<li key={i} className={cls("", it, marks)} title={marks ? tipOf(it) : undefined}><Marked it={it} on={marks} /></li>);
      return;
    }
    list = null;
    if (it.role === "contact") {
      blocks.push(<div key={i} className={cls(it === nameItem ? "pp-name" : "pp-contact", it, marks)} title={marks ? tipOf(it) : undefined}><Marked it={it} on={marks} /></div>);
    } else if (it.role === "heading") {
      blocks.push(<div key={i} className={cls("pp-h", it, marks)} title={marks ? tipOf(it) : undefined}><Marked it={it} on={marks} /></div>);
    } else if (it.role === "entry_header") {
      const m = it.text.match(RX_DATES);
      const changed = marks && it.status && it.status !== "same";      // keep a changed header whole so its marks are exact
      blocks.push(m && !changed ? <div key={i} className="pp-entry"><strong>{m[1]}</strong><span>{m[2]}</span></div>
        : <div key={i} className={cls("pp-entry", it, marks)} title={marks ? tipOf(it) : undefined}><strong><Marked it={it} on={marks} /></strong></div>);
    } else if (marks && it.status && it.status !== "same") {
      blocks.push(<p key={i} className="pp-changed" title={tipOf(it)}><Marked it={it} on /></p>);
    } else if (it.section === "skills" && it.text.includes(":") && it.text.indexOf(":") <= 40) {
      const at = it.text.indexOf(":");
      blocks.push(<p key={i}><strong>{it.text.slice(0, at + 1)}</strong>{it.text.slice(at + 1)}</p>);
    } else {
      blocks.push(<p key={i}>{it.text}</p>);
    }
  });
  return (
    <div className="paper-stage">
      <div className="paper" {...look.flags} style={{ fontSize: `calc(min(13.5px, (100cqw - 34px) / 60) * ${zoom / 100})`, ...look.page }}>
        <div style={look.body}>{blocks}</div>
      </div>
    </div>
  );
}

function download(name, text, type) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export default function ResumeViewer({ view, file, name = "Resume", onOpenStudio }) {
  const changedCount = view.items.filter((it) => it.status && it.status !== "same").length;
  const [marks, setMarks] = useState(true);
  const isPdf = !!file && /\.pdf$/i.test(file.name);
  const modes = [["preview", "Page preview"], ["latex", "LaTeX code"], ["text", "Plain text"]];
  if (view.source_latex) modes.splice(2, 0, ["source", "Your LaTeX"]);
  if (isPdf) modes.push(["pdf", "Original PDF"]);
  const [mode, setMode] = useState("preview");
  const [zoom, setZoom] = useState(100);
  const [copied, setCopied] = useState(false);
  const [pdfUrl, setPdfUrl] = useState(null);
  const active = modes.some((m) => m[0] === mode) ? mode : "preview";

  useEffect(() => {
    if (!isPdf || !URL.createObjectURL) return undefined;
    const url = URL.createObjectURL(file);
    setPdfUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file, isPdf]);

  const code = active === "latex" ? view.latex : active === "source" ? view.source_latex : active === "text" ? view.text : null;
  const ext = active === "text" ? "txt" : "tex";

  async function copy() {
    try { await navigator.clipboard.writeText(code); } catch { return; }
    setCopied(true);
    setTimeout(() => setCopied(false), 1600);
  }

  return (
    <div className="viewer">
      <div className="viewer-bar">
        <div className="seg" role="group" aria-label="View as">
          {modes.map(([id, label]) => <button key={id} type="button" aria-pressed={active === id} onClick={() => setMode(id)}>{label}</button>)}
        </div>
        <span className="spacer" />
        {active === "preview" && changedCount > 0 && (
          <label className="toggle"><input type="checkbox" checked={marks} onChange={(e) => setMarks(e.target.checked)} /> Highlight {changedCount} changed {changedCount === 1 ? "line" : "lines"}</label>
        )}
        {onOpenStudio && <button type="button" className="btn sm" onClick={onOpenStudio}><Icon name="spark" size={15} /> Open in LaTeX studio</button>}
        {active === "preview" && (
          <label className="zoom">Zoom
            <input type="range" min="70" max="140" step="5" value={zoom} aria-label="Zoom" onChange={(e) => setZoom(+e.target.value)} />
            <span className="muted small">{zoom}%</span>
          </label>
        )}
        {code !== null && (
          <>
            <button type="button" className="btn sm" onClick={copy}><Icon name={copied ? "check" : "file"} size={15} /> {copied ? "Copied" : "Copy"}</button>
            <button type="button" className="btn sm" onClick={() => download(`${name}.${ext}`, code, "text/plain")}><Icon name="download" size={15} /> Download .{ext}</button>
          </>
        )}
      </div>
      <AnimatePresence mode="wait">
        <motion.div key={active} className="viewer-body" data-mode={active} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.18 }}>
          {active === "preview" && <Paper items={view.items} zoom={zoom} person={view.name} marks={marks && changedCount > 0} style={view.style} />}
          {code !== null && <Code text={code} latex={active !== "text"} />}
          {active === "pdf" && (pdfUrl ? <iframe className="pdf-frame" title="Original PDF" src={pdfUrl} /> : <p className="muted">The PDF cannot be shown here.</p>)}
        </motion.div>
      </AnimatePresence>
      {active === "preview" && changedCount > 0 && marks && <p className="muted small viewer-note"><mark className="hl">Highlighted</mark> text is what the applied changes added or rewrote; hover a line to see what it was. The highlights are only on this screen. Downloaded files are clean.</p>}
      {active === "preview" && <p className="muted small viewer-note">This preview is drawn from the text the tool read, in a plain single-column layout. It is not a compiled copy of your file.</p>}
      {active === "latex" && <p className="muted small viewer-note">Generated in a plain single-column template. Compile it with pdfLaTeX, or paste it into Overleaf.</p>}
    </div>
  );
}
