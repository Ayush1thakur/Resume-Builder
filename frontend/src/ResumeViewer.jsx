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

/** The resume laid out as a page. Rendered from the parsed lines, so it shows what the tool read. */
function Paper({ items, zoom, person }) {
  const blocks = [];
  const contact = items.filter((it) => it.role === "contact");
  const nameItem = contact.find((it) => person && it.text.trim() === person.trim()) || contact[0];   // the name is not always the first line
  let list = null;
  items.forEach((it, i) => {
    if (it.bullet && it.section !== "skills") {
      if (!list) { list = []; blocks.push(<ul key={"u" + i}>{list}</ul>); }
      list.push(<li key={i}>{it.text}</li>);
      return;
    }
    list = null;
    if (it.role === "contact") {
      blocks.push(<div key={i} className={it === nameItem ? "pp-name" : "pp-contact"}>{it.text}</div>);
    } else if (it.role === "heading") {
      blocks.push(<div key={i} className="pp-h">{it.text}</div>);
    } else if (it.role === "entry_header") {
      const m = it.text.match(RX_DATES);
      blocks.push(m ? <div key={i} className="pp-entry"><strong>{m[1]}</strong><span>{m[2]}</span></div> : <div key={i} className="pp-entry"><strong>{it.text}</strong></div>);
    } else if (it.section === "skills" && it.text.includes(":") && it.text.indexOf(":") <= 40) {
      const at = it.text.indexOf(":");
      blocks.push(<p key={i}><strong>{it.text.slice(0, at + 1)}</strong>{it.text.slice(at + 1)}</p>);
    } else {
      blocks.push(<p key={i}>{it.text}</p>);
    }
  });
  return <div className="paper-stage"><div className="paper" style={{ fontSize: (13.5 * zoom) / 100 + "px" }}>{blocks}</div></div>;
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

export default function ResumeViewer({ view, file, name = "Resume" }) {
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
          {active === "preview" && <Paper items={view.items} zoom={zoom} person={view.name} />}
          {code !== null && <Code text={code} latex={active !== "text"} />}
          {active === "pdf" && (pdfUrl ? <iframe className="pdf-frame" title="Original PDF" src={pdfUrl} /> : <p className="muted">The PDF cannot be shown here.</p>)}
        </motion.div>
      </AnimatePresence>
      {active === "preview" && <p className="muted small viewer-note">This preview is drawn from the text the tool read, in a plain single-column layout. It is not a compiled copy of your file.</p>}
      {active === "latex" && <p className="muted small viewer-note">Generated in a plain single-column template. Compile it with pdfLaTeX, or paste it into Overleaf.</p>}
    </div>
  );
}
