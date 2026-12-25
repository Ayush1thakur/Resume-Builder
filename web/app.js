"use strict";
/* Resume ATS Checker UI. Talks to the local API only; all text is inserted as text nodes, never as HTML. */

const $ = (id) => document.getElementById(id);

function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.className = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "checked" || k === "disabled" || k === "hidden" || k === "value" || k === "open") el[k] = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat(Infinity)) {
    if (kid === null || kid === undefined || kid === false) continue;
    el.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  }
  return el;
}

const state = {
  file: null, report: null, tab: "overview", excluded: [], ruleFilter: "problems",
  picked: new Set(), choices: {}, rewrite: null, userQueries: [],
};

const BAND = { "strong": "strong", "competitive": "competitive", "needs work": "needs", "weak": "weak" };
const bandKey = (b) => BAND[b] || "weak";
const SEV = { critical: "bad", high: "bad", medium: "warn", low: "", info: "" };
const STATUS = { pass: "good", warn: "warn", fail: "bad", info: "", na: "", unknown: "warn", skipped: "" };
const STATUS_LABEL = { pass: "Pass", warn: "Warning", fail: "Fail", info: "Info", na: "Not applicable", unknown: "Could not tell", skipped: "Skipped" };
const cap = (s) => String(s || "").replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
const pill = (text, kind) => h("span", { class: "pill " + (kind || "") }, text);

/* ---------- input ---------- */

function setFile(f) {
  state.file = f;
  const drop = $("drop");
  drop.classList.toggle("has", !!f);
  $("drop-text").replaceChildren(
    ...(f ? [h("strong", {}, f.name), h("br"), h("span", { class: "muted" }, Math.ceil(f.size / 1024) + " KB · click to change")]
          : [h("strong", {}, "Drop a PDF, DOCX or TXT here"), h("br"), h("span", { class: "muted" }, "or click to choose a file")]));
  if (f) $("resume-text").value = "";
}

function buildForm() {
  const fd = new FormData();
  const text = $("resume-text").value.trim();
  if (state.file) fd.append("resume", state.file, state.file.name);
  else if (text) fd.append("resume_text", text);
  else throw new Error("Add a resume first: choose a file or paste the text.");
  fd.append("jd_text", $("jd").value);
  fd.append("region", $("region").value);
  fd.append("strictness", $("strictness").value);
  fd.append("stage", $("stage").value);
  fd.append("as_of", $("asof").value);
  fd.append("excluded_keywords", JSON.stringify(state.excluded));
  fd.append("queries", JSON.stringify(state.userQueries));
  return fd;
}

async function post(url, fd) {
  const r = await fetch(url, { method: "POST", body: fd });
  let body = null;
  try { body = await r.json(); } catch (e) { /* not JSON */ }
  if (!r.ok) {
    const d = body && body.detail;
    throw new Error(typeof d === "string" ? d : d ? JSON.stringify(d) : "The server returned an error (" + r.status + ").");
  }
  return body;
}

function busy(on) {
  $("busy").hidden = !on;
  $("go").disabled = on;
}

function showError(msg) {
  $("error").hidden = !msg;
  $("error").textContent = msg || "";
}

async function analyse(keepTab) {
  showError("");
  let fd;
  try { fd = buildForm(); } catch (e) { showError(e.message); return; }
  busy(true);
  try {
    const rep = await post("/api/analyze", fd);
    if (rep.fatal) {
      showError(rep.fatal.message || "This file could not be read.");
      $("results").hidden = true;
      return;
    }
    state.report = rep;
    state.rewrite = null;
    state.picked = new Set((rep.proposals || []).filter((p) => p.selected).map((p) => p.id));
    state.choices = {};
    if (!keepTab) state.tab = "overview";
    $("results").hidden = false;
    render();
    if (!keepTab) $("results").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (e) {
    showError(e.message);
  } finally {
    busy(false);
  }
}

/* ---------- rendering ---------- */

function scoreCard(name, s, extra, main) {
  if (!s) return h("div", { class: "score" }, h("div", { class: "name" }, name), h("div", { class: "num" }, "–"), h("div", { class: "small muted" }, extra || ""));
  const k = bandKey(s.band);
  return h("div", { class: "score" + (main ? " main" : "") },
    h("div", { class: "name" }, name),
    h("div", { class: "num" }, s.score, h("small", {}, " / 100")),
    h("div", { class: "meter m-" + k }, h("i", { style: "width:" + Math.max(0, Math.min(100, parseFloat(s.score))) + "%" })),
    h("div", { class: "small b-" + k }, cap(s.band)),
    extra ? h("div", { class: "small muted" }, extra) : null);
}

function renderScores() {
  const r = state.report, s = r.scores, c = r.coverage;
  const grade = c
    ? h("div", { class: "score" }, h("div", { class: "name" }, "Qualification grade"), h("div", { class: "num" }, c.grade),
        h("div", { class: "small muted" }, c.basic_met + " of " + c.basic_total + " required · " + c.preferred_met + " of " + c.preferred_total + " preferred"))
    : scoreCard("Qualification grade", null, "Needs a job description");
  const capped = (s.overall.ceilings_applied || []).map((c) => "Capped at " + c.ceiling + " by " + c.rule_id).join("; ");
  $("scores").replaceChildren(
    scoreCard("Overall", s.overall, capped || s.overall.formula, true),
    scoreCard("Parseability", s.parseability, "Can software read it?"),
    scoreCard("Quality", s.quality, "Is it well written?"),
    scoreCard("JD match", s.jd_match, s.jd_match ? "Does it fit this job?" : "Needs a job description"),
    grade);
}

function tabList() {
  const r = state.report;
  const problems = r.rule_results.filter((x) => x.status === "warn" || x.status === "fail").length;
  const missing = (r.keyword_table || []).filter((k) => k.status === "missing").length;
  return [
    ["overview", "Overview"],
    ["fixes", "What to fix", (r.fix_list || []).length],
    ["keywords", "Keywords", r.coverage ? missing : null],
    ["update", "Update resume", (r.proposals || []).length],
    ["rules", "All checks", problems],
    ["parsed", "What the parser read"],
    ["search", "Recruiter search"],
  ];
}

function render() {
  renderScores();
  $("tabs").replaceChildren(...tabList().map(([id, label, n]) =>
    h("button", { class: "tab", role: "tab", "aria-selected": String(state.tab === id), onclick: () => { state.tab = id; render(); } },
      label, n !== null && n !== undefined ? h("span", { class: "n" }, n) : null)));
  const views = { overview: vOverview, fixes: vFixes, keywords: vKeywords, update: vUpdate, rules: vRules, parsed: vParsed, search: vSearch };
  $("panel").replaceChildren(...[views[state.tab]()].flat(Infinity).filter((x) => x !== null && x !== undefined && x !== false));
}

function catTable(title, block) {
  return h("div", {}, h("h3", {}, title),
    h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Area"), h("th", { class: "num" }, "Points lost"), h("th", { class: "num" }, "Out of"))),
      h("tbody", {}, block.categories.map((c) => h("tr", {}, h("td", {}, cap(c.name)), h("td", { class: "num" }, c.points_lost), h("td", { class: "num" }, c.max_points))))),
    (block.ceilings_applied || []).map((c) => h("div", { class: "alert warn small" },
      "Score capped at " + c.ceiling + " by rule " + c.rule_id + ". Fix that rule to lift the cap.")));
}

function needJD(what) {
  return h("div", { class: "alert info" }, "Paste a job description above and analyse again to see " + what + ".");
}

function vOverview() {
  const r = state.report, s = r.scores, out = [];
  const kos = (r.knockouts || []).filter((k) => k.status === "fail" || k.status === "warn");
  if (kos.length) {
    out.push(h("div", { class: "alert bad" }, h("strong", {}, "Possible knockouts. "),
      "These are the things an application form can reject on, whatever the score.",
      h("ul", {}, kos.map((k) => h("li", {}, k.title + ": " + k.message)))));
  }
  const top = (r.fix_list || []).slice(0, 5);
  if (top.length) {
    out.push(h("h2", {}, "Start here"), top.map(fixItem),
      h("div", { class: "row" }, h("button", { class: "btn", onclick: () => { state.tab = "fixes"; render(); } }, "See all " + r.fix_list.length + " fixes"),
        h("button", { class: "btn primary", onclick: () => { state.tab = "update"; render(); } }, "Update the resume")));
  }
  const blocks = [catTable("Parseability", s.parseability), catTable("Quality", s.quality)];
  if (s.jd_match) {
    blocks.push(h("div", {}, h("h3", {}, "JD match"),
      h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Part"), h("th", { class: "num" }, "Match"), h("th", { class: "num" }, "Adds"))),
        h("tbody", {}, s.jd_match.components.filter((c) => c.applicable).map((c) =>
          h("tr", {}, h("td", {}, c.label), h("td", { class: "num" }, Math.round(parseFloat(c.sub_score) * 100) + "%"), h("td", { class: "num" }, c.contribution))))),
      s.jd_match.stuffing_multiplier !== "1.00" ? h("div", { class: "alert warn small" }, "Reduced by keyword-stuffing multiplier ×" + s.jd_match.stuffing_multiplier) : null));
  }
  out.push(h("div", { class: "grid3" }, blocks));
  if (r.jd_summary) {
    const j = r.jd_summary;
    out.push(h("h3", {}, "Job description as read"),
      h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, ""), h("th", {}, "Job asks for"), h("th", {}, "Resume shows"), h("th", { class: "num" }, "Match"))),
        h("tbody", {}, (j.rows || []).map((x) => h("tr", {}, h("td", {}, x.name), h("td", {}, x.jd || "–"), h("td", {}, x.resume || "–"),
          h("td", { class: "num" }, x.score === null || x.score === undefined ? "–" : Math.round(parseFloat(x.score) * 100) + "%"))))),
      (j.warnings || []).map((w) => h("div", { class: "alert warn small" }, w)));
  }
  if (r.coverage) {
    const c = r.coverage;
    const list = (items) => h("ul", {}, items.map((b) => h("li", {}, pill(b.met ? "met" : "not met", b.met ? "good" : "bad"), " ", b.label, h("span", { class: "muted small" }, " · " + b.evidence))));
    out.push(h("h3", {}, "Qualification grade " + c.grade), h("p", {}, c.grade_reason,
      c.inferred_split ? h("span", { class: "muted" }, " The JD did not separate required from preferred, so the split was inferred.") : null),
      h("div", { class: "grid2" }, h("div", {}, h("strong", {}, "Required"), list(c.basic)), h("div", {}, h("strong", {}, "Preferred"), c.preferred.length ? list(c.preferred) : h("p", { class: "muted" }, "None listed."))));
  }
  return out;
}

function fixItem(f) {
  return h("div", { class: "item" },
    h("div", { class: "hd" }, pill(cap(f.severity), SEV[f.severity]), h("strong", {}, f.title), h("span", { class: "muted small code" }, f.rule_id),
      h("span", { class: "spacer" }),
      parseFloat(f.overall_gain) > 0 ? pill("+" + f.overall_gain + " overall", "good") : pill(cap(f.score_affected))),
    h("div", { class: "muted small" }, f.message, f.evidence_count > 1 ? " (" + f.evidence_count + " places)" : ""),
    f.fix ? h("div", { class: "fix" }, f.fix) : null);
}

function vFixes() {
  const list = state.report.fix_list || [];
  if (!list.length) return h("p", {}, "Nothing to fix. Every check passed.");
  const groups = new Map();
  for (const f of list) { if (!groups.has(f.group)) groups.set(f.group, []); groups.get(f.group).push(f); }
  const out = [h("p", { class: "muted" }, "Ordered by how much each fix would raise the overall score. The gain is recomputed with that one rule passing.")];
  for (const [g, items] of groups) out.push(h("h3", {}, g || "Other"), items.map(fixItem));
  return out;
}

function exclude(term) {
  if (!state.excluded.includes(term)) state.excluded.push(term);
  analyse(true);
}

function sugChips(items, withVerbs) {
  return h("div", { class: "chips" }, items.map((k) => h("span", { class: "chip", title: k.note || "" }, h("b", {}, k.term),
    k.canonical && k.canonical.toLowerCase() !== k.term.toLowerCase() ? h("span", { class: "muted" }, " (" + k.canonical + ")") : null,
    parseFloat(k.gain) > 0 ? h("span", { class: "g" }, "+" + k.gain) : null,
    withVerbs && k.verbs && k.verbs.length ? h("span", { class: "muted" }, " → show it with: " + k.verbs.slice(0, 4).join(", ")) : null)));
}

function vKeywords() {
  const r = state.report, sg = r.suggestions || {}, out = [];
  if (!r.coverage) {
    out.push(needJD("matched and missing keywords"));
  } else {
    const sec = (title, items, note, verbs) => items && items.length ? [h("h3", {}, title + " (" + items.length + ")"), note ? h("p", { class: "muted small" }, note) : null, sugChips(items, verbs)] : [];
    out.push(h("h2", {}, "Suggested keywords"),
      h("p", { class: "muted" }, "Add a keyword only if it is true for you. The number is the JD-match points it would add."),
      sec("Missing, required by the job", sg.missing_required),
      sec("Missing, preferred by the job", sg.missing_preferred),
      sec("Use the job's exact wording", sg.use_exact_phrase, "You have these under another name. A recruiter's literal search may only find the job's wording."),
      sec("Listed but never shown in a job or project", sg.needs_evidence, "Mention each one in a bullet where you used it."),
      sec("Soft skills the job names", sg.soft_skills, "Do not list these; show them through a bullet.", true),
      sec("Other terms from the job", sg.other_keywords));
    if (sg.title && sg.title.jd_title) {
      out.push(h("h3", {}, "Job title"), h("p", {}, "The job is titled ", h("strong", {}, sg.title.jd_title), ". Your closest title is ",
        h("strong", {}, sg.title.closest || "none found"), ". If it is accurate, use the job's title in your headline or summary."));
    }
    if (state.excluded.length) {
      out.push(h("div", { class: "row small" }, h("span", { class: "muted" }, "Ignored: " + state.excluded.join(", ")),
        h("button", { class: "btn sm", onclick: () => { state.excluded = []; analyse(true); } }, "Restore all")));
    }
    const KS = { exact: "good", alias: "ok", stem: "ok", missing: "bad" };
    out.push(h("h3", {}, "Every keyword in the job description"), h("div", { class: "scroll" },
      h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Keyword"), h("th", {}, "Type"), h("th", {}, "Need"), h("th", {}, "Status"),
        h("th", { class: "num" }, "In JD"), h("th", { class: "num" }, "In resume"), h("th", {}, "Where"), h("th", { class: "num" }, "Gain"), h("th", {}, ""))),
        h("tbody", {}, r.keyword_table.map((k) => h("tr", {},
          h("td", {}, k.term, k.note ? h("div", { class: "muted small" }, k.note) : null), h("td", {}, k.type), h("td", {}, k.requirement),
          h("td", {}, pill(k.status, KS[k.status])), h("td", { class: "num" }, k.jd_count), h("td", { class: "num" }, k.resume_count),
          h("td", { class: "small" }, k.where_found || "–"), h("td", { class: "num" }, parseFloat(k.gain) > 0 ? "+" + k.gain : "–"),
          h("td", {}, h("button", { class: "btn sm", title: "Leave this keyword out of the match", onclick: () => exclude(k.term) }, "Ignore"))))))));
  }
  if (sg.verb_palette) {
    out.push(h("h3", {}, "Strong action verbs"), h("p", { class: "muted small" }, "Verbs to open a bullet with, by the kind of work."),
      h("dl", { class: "kv" }, Object.entries(sg.verb_palette).map(([c, v]) => [h("dt", {}, cap(c)), h("dd", {}, v.join(", "))])));
  }
  return out;
}

/* ---------- update resume ---------- */

const EDIT_GROUPS = [
  ["wording", "Wording", "Weak openers, filler words and clichés."],
  ["formatting", "Formatting", "Dates, casing, bullets and headings in the form parsers expect."],
  ["cleanup", "Clean-up", "Lines that should not be on a resume."],
  ["keywords", "Keywords from the job", "These add a claim. Tick only what is true for you."],
];

function editRow(p) {
  const on = state.picked.has(p.id);
  const cb = h("input", { type: "checkbox", checked: on, "aria-label": p.title, onchange: (e) => { e.target.checked ? state.picked.add(p.id) : state.picked.delete(p.id); updateApplyCount(); } });
  let change;
  if (p.kind === "add_skill") {
    change = h("span", {}, "Add ", h("span", { class: "ins" }, p.after), " to the Skills section",
      parseFloat(p.gain) > 0 ? h("span", { class: "muted small" }, "  +" + p.gain + " JD match") : null);
  } else if (p.kind === "delete_line") {
    change = h("span", { class: "del" }, p.before || p.context);
  } else {
    const after = p.choices && p.choices.length
      ? h("select", { "aria-label": "Replacement", onchange: (e) => { state.choices[p.id] = e.target.value; } },
          p.choices.map((c) => h("option", { value: c, selected: (state.choices[p.id] || p.after) === c }, c)))
      : h("span", { class: "ins" }, p.after || "(removed)");
    change = h("span", {}, p.before ? h("span", { class: "del" }, p.before) : null, p.before ? " → " : "Insert ", after);
  }
  return h("div", { class: "edit" }, cb, h("div", {},
    h("div", { class: "hd row" }, h("strong", {}, p.title), h("span", { class: "muted small code" }, p.rule_id),
      p.needs_confirmation ? pill("you confirm it is true", "warn") : null, p.source !== "deterministic" ? pill(p.source, "ok") : null),
    h("div", { class: "chg" }, change),
    p.context && p.kind === "replace" ? h("div", { class: "muted small" }, "In: " + p.context) : null,
    h("div", { class: "muted small" }, p.reason)));
}

function updateApplyCount() {
  const b = $("apply");
  if (b) b.textContent = "Apply " + state.picked.size + " change" + (state.picked.size === 1 ? "" : "s");
}

async function applyEdits() {
  showError("");
  let fd;
  try { fd = buildForm(); } catch (e) { showError(e.message); return; }
  fd.append("selected", JSON.stringify([...state.picked]));
  fd.append("choices", JSON.stringify(state.choices));
  busy(true);
  try {
    state.rewrite = await post("/api/rewrite", fd);
    render();
    $("panel").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (e) {
    showError(e.message);
    window.scrollTo({ top: 0, behavior: "smooth" });
  } finally {
    busy(false);
  }
}

function continueWithUpdated() {
  const w = state.rewrite;
  const name = (w.filename || "Resume") + ".txt";
  setFile(new File([w.text], name, { type: "text/plain" }));
  analyse(false);
}

function delta(label, a, b) {
  const d = (parseFloat(b.score) - parseFloat(a.score)).toFixed(1);
  const up = parseFloat(d) > 0, down = parseFloat(d) < 0;
  return h("div", { class: "score" }, h("div", { class: "name" }, label),
    h("div", { class: "num" }, b.score, h("small", {}, " was " + a.score)),
    h("div", { class: "small " + (up ? "b-strong" : down ? "b-weak" : "muted") }, (up ? "+" : "") + d));
}

function vRewriteResult() {
  const w = state.rewrite, out = [];
  out.push(h("div", { class: "row" }, h("h2", {}, "Updated resume"), h("span", { class: "spacer" }),
    h("a", { class: "btn primary", href: "/api/download/" + w.token + "/docx" }, "Download DOCX"),
    h("a", { class: "btn", href: "/api/download/" + w.token + "/txt" }, "Download TXT"),
    h("button", { class: "btn", onclick: continueWithUpdated }, "Analyse the updated resume"),
    h("button", { class: "btn", onclick: () => { state.rewrite = null; render(); } }, "Back to the changes")));
  const cards = [delta("Overall", w.before.overall, w.after.overall), delta("Parseability", w.before.parseability, w.after.parseability), delta("Quality", w.before.quality, w.after.quality)];
  if (w.before.jd_match && w.after.jd_match) cards.push(delta("JD match", w.before.jd_match, w.after.jd_match));
  out.push(h("div", { class: "scores", style: "grid-template-columns:repeat(" + cards.length + ",1fr);margin-top:12px" }, cards));
  out.push(h("p", {}, w.applied + " change" + (w.applied === 1 ? "" : "s") + " applied. " + w.fixed.length + " check" + (w.fixed.length === 1 ? "" : "s") + " fixed, " + w.remaining + " still open."));
  if (w.new_issues.length) {
    out.push(h("div", { class: "alert warn" }, h("strong", {}, "New warnings after the update: "),
      w.new_issues.map((x) => x.title + " (" + x.rule_id + ")").join("; "),
      ". This usually means a skill was added to the list but is not yet shown in a bullet, or several bullets now open with the same verb. Edit those by hand."));
  }
  if (w.fixed.length) out.push(h("details", {}, h("summary", {}, "Checks fixed (" + w.fixed.length + ")"), h("ul", {}, w.fixed.map((x) => h("li", {}, x.title, h("span", { class: "muted small code" }, " " + x.rule_id))))));
  out.push(h("h3", {}, "Changes, line by line"), h("div", { class: "doc" }, w.lines.map((l) => {
    if (l.status === "deleted") return h("div", { class: "ln removed", title: (l.notes || []).join("; ") }, l.before);
    const cls = "ln " + (l.role === "heading" ? "heading " : "") + (l.status === "changed" ? "changed" : l.status === "inserted" ? "added" : "");
    return [h("div", { class: cls, title: (l.notes || []).join("; ") }, l.text), l.status === "changed" ? h("div", { class: "was" }, l.before) : null];
  })));
  return out;
}

function vUpdate() {
  if (state.rewrite) return vRewriteResult();
  const props = state.report.proposals || [];
  if (!props.length) return h("p", {}, "No automatic changes to suggest for this resume.");
  const out = [h("h2", {}, "Update the resume"),
    h("p", { class: "muted" }, "Rule-based changes. Safe ones are ticked. Anything that adds a claim about you is left unticked for you to confirm. The result is a clean single-column DOCX, then re-scored."),
    h("div", { class: "row", style: "margin-bottom:12px" },
      h("button", { class: "btn primary", id: "apply", onclick: applyEdits }, "Apply"),
      h("button", { class: "btn sm", onclick: () => { state.picked = new Set(props.filter((p) => p.selected).map((p) => p.id)); render(); } }, "Select safe changes"),
      h("button", { class: "btn sm", onclick: () => { state.picked = new Set(); render(); } }, "Select none"))];
  const seen = new Set();
  for (const [cat, title, note] of EDIT_GROUPS) {
    const items = props.filter((p) => p.category === cat);
    items.forEach((p) => seen.add(p.id));
    if (items.length) out.push(h("h3", {}, title + " (" + items.length + ")"), h("p", { class: "muted small" }, note), items.map(editRow));
  }
  const rest = props.filter((p) => !seen.has(p.id));
  if (rest.length) out.push(h("h3", {}, "Other"), rest.map(editRow));
  queueMicrotask(updateApplyCount);
  return out;
}

/* ---------- all checks ---------- */

function vRules() {
  const r = state.report, f = state.ruleFilter;
  const keep = { problems: (x) => x.status === "warn" || x.status === "fail", pass: (x) => x.status === "pass", other: (x) => !["warn", "fail", "pass"].includes(x.status), all: () => true }[f];
  const fb = (id, label) => h("button", { class: "btn sm", "aria-pressed": String(f === id), onclick: () => { state.ruleFilter = id; render(); } }, label + " (" + r.rule_results.filter({ problems: (x) => x.status === "warn" || x.status === "fail", pass: (x) => x.status === "pass", other: (x) => !["warn", "fail", "pass"].includes(x.status), all: () => true }[id]).length + ")");
  const out = [h("div", { class: "filters" }, fb("problems", "Problems"), fb("pass", "Passed"), fb("other", "Not applicable / info"), fb("all", "All"))];
  const groups = new Map();
  for (const x of r.rule_results.filter(keep)) { if (!groups.has(x.category)) groups.set(x.category, []); groups.get(x.category).push(x); }
  if (!groups.size) out.push(h("p", { class: "muted" }, "Nothing in this view."));
  for (const [g, items] of groups) {
    out.push(h("h3", {}, cap(g)), items.map((x) => h("div", { class: "item" },
      h("div", { class: "hd" }, pill(STATUS_LABEL[x.status] || x.status, STATUS[x.status]), h("strong", {}, x.title), h("span", { class: "muted small code" }, x.rule_id),
        h("span", { class: "spacer" }), parseFloat(x.points_max) > 0 ? h("span", { class: "muted small" }, "−" + x.points_lost + " of " + x.points_max + " " + x.counts_in) : null),
      h("div", { class: "muted small" }, x.message, x.measured ? "  Measured: " + x.measured + (x.threshold ? ", target: " + x.threshold : "") : ""),
      x.fix ? h("div", { class: "fix" }, x.fix) : null,
      x.findings && x.findings.length > 1 ? h("ul", {}, x.findings.map((d) => h("li", {}, d.evidence)), x.findings_truncated ? h("li", {}, "…and " + x.findings_truncated + " more") : null) : null,
      x.source ? h("div", { class: "muted small" }, "Basis: " + x.source) : null)));
  }
  return out;
}

/* ---------- parser view ---------- */

function vParsed() {
  const p = state.report.parsed, c = p.contact, d = p.derived, L = p.layout, out = [];
  out.push(h("p", { class: "muted" }, "This is what was extracted from the file. If something here is wrong or missing, an applicant tracking system is likely to get it wrong too."));
  if ((p.hidden_text || []).length) out.push(h("div", { class: "alert bad" }, "Hidden text found: " + p.hidden_text.map((x) => typeof x === "string" ? x : x.text || JSON.stringify(x)).join(" | ")));
  const dl = (pairs) => h("dl", { class: "kv" }, pairs.filter((x) => x).map(([k, v]) => [h("dt", {}, k), h("dd", {}, v === null || v === undefined || v === "" ? h("span", { class: "muted" }, "not found") : v)]));
  out.push(h("div", { class: "grid2" },
    h("div", {}, h("h3", {}, "Contact"), dl([["Name", c.name], ["Headline", c.headline], ["Email", (c.emails || []).join(", ")], ["Phone", (c.phones || []).join(", ")],
      ["Location", c.location], ["Links", (c.links || []).map((l) => l.kind + ": " + l.url).join(", ")]])),
    h("div", {}, h("h3", {}, "Document"), dl([["Experience", d.total_experience_years + " years (" + d.total_experience_months + " months)"], ["Career stage", d.career_stage + " (" + d.career_stage_source + ")"],
      ["Words", d.word_count], ["Bullets", d.bullet_count], ["Pages", L.page_count], ["Columns", (L.columns_per_page || []).join(", ")],
      ["Fonts", (L.fonts || []).map((f) => typeof f === "string" ? f : f.family || "").filter(Boolean).slice(0, 4).join(", ")],
      ["Tables / images", L.tables + " / " + L.images], ["Fields extracted", Math.round(d.field_fill_rate * 100) + "%"]]))));
  const tbl = (heads, rows) => h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, heads.map((x) => h("th", {}, x)))), h("tbody", {}, rows.map((r) => h("tr", {}, r.map((x) => h("td", {}, x === null || x === undefined || x === "" ? h("span", { class: "muted" }, "–") : x)))))));
  out.push(h("h3", {}, "Experience"), p.experience.length ? tbl(["Title", "Company", "Location", "Start", "End", "Months", "Bullets"],
    p.experience.map((e) => [e.title, e.company, e.location, e.start, e.end, e.months, e.bullets])) : h("p", { class: "muted" }, "No jobs were found."));
  out.push(h("h3", {}, "Education"), p.education.length ? tbl(["Degree", "Field", "Institution", "End", "Grade"],
    p.education.map((e) => [e.degree, e.field, e.institution, e.end, e.grade])) : h("p", { class: "muted" }, "No education was found."));
  out.push(h("h3", {}, "Skills recognised (" + p.skills.length + ")"), h("div", { class: "chips" }, p.skills.map((s) =>
    h("span", { class: "chip", title: "Evidence: " + s.evidence_level + (s.last_used ? ", last used " + s.last_used : "") }, s.canonical, h("span", { class: "muted" }, " ×" + s.count)))));
  out.push(h("h3", {}, "Sections"), tbl(["Section", "Heading as written", "Heading", "Words"], p.sections.map((s) => [cap(s.type), s.heading, s.status, s.words])));
  out.push(h("details", {}, h("summary", {}, "Every line and how it was classified (" + p.lines.length + ")"),
    h("div", { class: "scroll" }, h("table", { class: "plines" }, h("tbody", {}, p.lines.map((l) => h("tr", {}, h("td", {}, l.section + " · " + l.role.replace(/_/g, " ")), h("td", {}, l.text))))))));
  return out;
}

/* ---------- search ---------- */

const yn = (v) => v === null || v === undefined ? h("span", { class: "muted" }, "–") : pill(v ? "found" : "not found", v ? "good" : "bad");

function queryRows(qs) {
  return h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Search"), h("th", {}, "Exact text"), h("th", {}, "Ignoring punctuation"), h("th", {}, "With related terms"))),
    h("tbody", {}, qs.map((q) => h("tr", {}, h("td", {}, h("span", { class: "code" }, q.query), q.parse_error ? h("div", { class: "small b-weak" }, q.parse_error) : null,
      (q.notes || []).map((n) => h("div", { class: "muted small" }, n))),
      h("td", {}, yn(q.result && q.result.literal)), h("td", {}, yn(q.result && q.result.punct_stripped)), h("td", {}, yn(q.result && q.result.related_terms)))))));
}

async function runUserQuery() {
  const q = $("q").value.trim();
  if (!q) return;
  showError("");
  let fd;
  try { fd = buildForm(); } catch (e) { showError(e.message); return; }
  fd.append("query", q);
  try {
    const res = await post("/api/search", fd);
    state.userResults = [res].concat(state.userResults || []);
    render();
  } catch (e) { showError(e.message); }
}

function vSearch() {
  const s = state.report.search || {}, out = [];
  out.push(h("h2", {}, "Would a recruiter's search find this resume?"),
    h("p", { class: "muted" }, "Recruiters search the database with boolean queries. Try your own: AND, OR, NOT, \"quoted phrases\", brackets and a trailing * are supported."),
    h("div", { class: "row" }, h("input", { type: "text", id: "q", placeholder: "python AND (django OR flask) NOT intern*", style: "flex:1;min-width:240px",
      onkeydown: (e) => { if (e.key === "Enter") runUserQuery(); } }), h("button", { class: "btn primary", onclick: runUserQuery }, "Search")));
  if ((state.userResults || []).length) out.push(h("h3", {}, "Your searches"), queryRows(state.userResults));
  const auto = s.queries || [];
  if (auto.length) out.push(h("h3", {}, "Searches built from the job description"), queryRows(auto));
  else out.push(needJD("searches built from the job"));
  if ((s.acronym_pairs || []).length) {
    out.push(h("h3", {}, "Short and long forms"), h("p", { class: "muted small" }, "A literal search for one form misses the other. Write both once, for example “Amazon Web Services (AWS)”."),
      h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Short"), h("th", {}, ""), h("th", {}, "Long"), h("th", {}, ""))),
        h("tbody", {}, s.acronym_pairs.map((a) => h("tr", {}, h("td", {}, a.short_form), h("td", {}, yn(a.short_present)), h("td", {}, a.long_form), h("td", {}, yn(a.long_present)))))));
  }
  return out;
}

/* ---------- start ---------- */

async function init() {
  const drop = $("drop"), file = $("file");
  drop.addEventListener("click", () => file.click());
  drop.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); file.click(); } });
  file.addEventListener("change", () => { if (file.files[0]) setFile(file.files[0]); });
  drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("over"); });
  drop.addEventListener("dragleave", () => drop.classList.remove("over"));
  drop.addEventListener("drop", (e) => { e.preventDefault(); drop.classList.remove("over"); if (e.dataTransfer.files[0]) setFile(e.dataTransfer.files[0]); });
  $("resume-text").addEventListener("input", () => { if ($("resume-text").value.trim() && state.file) { state.file = null; file.value = ""; setFile(null); } });
  $("go").addEventListener("click", () => { state.excluded = []; state.userResults = []; analyse(false); });
  const t = new Date();
  $("asof").value = t.getFullYear() + "-" + String(t.getMonth() + 1).padStart(2, "0") + "-" + String(t.getDate()).padStart(2, "0");
  try {
    const meta = await (await fetch("/api/meta")).json();
    const fill = (id, vals, def) => $(id).replaceChildren(...vals.map((v) => h("option", { value: v, selected: v === def }, cap(v))));
    fill("region", meta.regions, meta.default_region);
    fill("strictness", meta.strictness, meta.default_strictness);
    $("version").textContent = "v" + meta.tool_version + " · rules config " + meta.config_version;
    $("foot").replaceChildren(h("strong", {}, "Read this before trusting a number"), h("ul", {}, (meta.notices || []).map((n) => h("li", {}, n))));
  } catch (e) {
    showError("The local server is not answering. Start it with: python -m resume_ats serve");
  }
}

init();
