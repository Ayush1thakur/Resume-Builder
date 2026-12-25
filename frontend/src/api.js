// Thin client for the local Python API.

export const post = (url, formData) => request(url, { method: "POST", body: formData });

/** GET, or a JSON body with another method. */
export const send = (url, method = "GET", json) =>
  request(url, json === undefined ? { method } : { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(json) });

async function request(url, options) {
  const r = await fetch(url, options);
  let body = null;
  try { body = await r.json(); } catch { /* not JSON */ }
  if (!r.ok) {
    const d = body && body.detail;
    throw new Error(typeof d === "string" ? d : Array.isArray(d) ? d.map((x) => `${(x.loc || []).at(-1)}: ${x.msg}`).join("; ") : d ? JSON.stringify(d) : `The server returned an error (${r.status}).`);
  }
  return body;
}

export async function getMeta() {
  const r = await fetch("/api/meta");
  if (!r.ok) throw new Error("meta");
  return r.json();
}

export function buildForm(inputs, excluded = []) {
  const fd = new FormData();
  const text = (inputs.resumeText || "").trim();
  if (inputs.file) fd.append("resume", inputs.file, inputs.file.name);
  else if (text) fd.append("resume_text", text);
  else throw new Error("Add a resume first: choose a file or paste the text.");
  fd.append("jd_text", inputs.jd || "");
  fd.append("region", inputs.region || "");
  fd.append("strictness", inputs.strictness || "");
  fd.append("stage", inputs.stage || "auto");
  fd.append("as_of", inputs.asOf || "");
  fd.append("excluded_keywords", JSON.stringify(excluded));
  fd.append("queries", "[]");
  return fd;
}
