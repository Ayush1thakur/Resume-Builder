import { beforeEach, expect, test, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MotionConfig } from "motion/react";
import App from "./App.jsx";
import sample from "./test/sample.json";

const TABS = ["Overview", "What to fix", "Keywords", "Update resume", "Resume viewer", "All checks", "Parser view", "Recruiter search"];
const BROKEN = /undefined|\[object|NaN/;
let calls;

function mockApi(analyze) {
  calls = [];
  globalThis.fetch = vi.fn(async (url, opts) => {
    calls.push({ url, body: opts?.body, method: opts?.method || "GET" });
    const body = url.includes("/meta") ? sample.meta : url.includes("/analyze") ? analyze : url.includes("/rewrite") ? sample.rewrite
      : url.includes("/preview") ? sample.preview : /\/runs\/\d+/.test(url) ? sample.run_detail : url.includes("/runs") ? sample.runs : sample.search;
    return { ok: true, status: 200, json: async () => body };
  });
}

async function analyseWith(analyze, jd) {
  mockApi(analyze);
  const view = render(<MotionConfig reducedMotion="always"><App /></MotionConfig>);
  await screen.findByText(/Read this before trusting/);
  fireEvent.click(screen.getByText("Or paste the resume text or LaTeX code"));
  fireEvent.change(await screen.findByLabelText("Resume text"), { target: { value: "Priya Sharma\nSoftware Engineer" } });
  if (jd) fireEvent.change(document.querySelector("#jd"), { target: { value: jd } });
  fireEvent.click(screen.getByRole("button", { name: /Analyse resume/ }));
  await screen.findByRole("tablist");
  return view;
}

const ID = { "Overview": "overview", "What to fix": "fixes", "Keywords": "keywords", "Update resume": "update", "Resume viewer": "viewer", "All checks": "rules", "Parser view": "parsed", "Recruiter search": "search" };
const panelText = () => document.querySelector(".panel").textContent;

async function openTab(name) {
  fireEvent.click(screen.getByRole("tab", { name: new RegExp("^" + name) }));
  await waitFor(() => expect(screen.getByRole("tab", { name: new RegExp("^" + name) }).getAttribute("aria-selected")).toBe("true"));
  // the old panel animates out before the new one mounts
  await waitFor(() => expect([...document.querySelectorAll(".panel")].map((p) => p.dataset.tab)).toEqual([ID[name]]));
}

beforeEach(() => { localStorage.clear(); });

test("needs a resume before analysing", async () => {
  mockApi(sample.analyze);
  render(<App />);
  await screen.findByText(/Read this before trusting/);
  fireEvent.click(screen.getByRole("button", { name: /Analyse resume/ }));
  expect((await screen.findByRole("alert")).textContent).toMatch(/Add a resume first/);
});

test("shows scores and every tab for a resume with a job description", async () => {
  await analyseWith(sample.analyze, "Senior Backend Engineer");
  const s = sample.analyze.scores;
  const board = document.querySelector(".scoreboard").textContent;
  for (const k of ["overall", "parseability", "quality", "jd_match"]) expect(board).toContain(s[k].score);
  expect(board).toContain(sample.analyze.coverage.grade);
  expect(calls.find((c) => c.url.includes("/analyze")).body.get("jd_text")).toBe("Senior Backend Engineer");
  for (const name of TABS) {
    await openTab(name);
    expect(panelText().length).toBeGreaterThan(80);
    expect(panelText()).not.toMatch(BROKEN);
  }
});

test("every tab also renders without a job description", async () => {
  await analyseWith(sample.analyze_no_jd, "");
  expect(document.querySelector(".scoreboard").textContent).toContain("Needs a job description");
  for (const name of TABS) {
    await openTab(name);
    expect(panelText()).not.toMatch(BROKEN);
  }
});

test("applies the ticked changes and shows the result", async () => {
  await analyseWith(sample.analyze, "Senior Backend Engineer");
  await openTab("Update resume");
  const safe = sample.analyze.proposals.filter((p) => p.selected).map((p) => p.id);
  const ticked = () => [...document.querySelectorAll(".edit input[type=checkbox]")].filter((c) => c.checked).length;
  expect(ticked()).toBe(safe.length);
  fireEvent.click(screen.getByRole("button", { name: "Select none" }));
  expect(ticked()).toBe(0);
  expect(screen.getByRole("button", { name: /Apply 0 changes/ }).disabled).toBe(true);
  fireEvent.click(screen.getByRole("button", { name: `Select all (${sample.analyze.proposals.length})` }));
  expect(ticked()).toBe(sample.analyze.proposals.length);
  expect(screen.getByRole("button", { name: new RegExp(`Apply ${sample.analyze.proposals.length} changes`) }).disabled).toBe(false);
  fireEvent.click(screen.getByRole("button", { name: "Select none" }));
  fireEvent.click(screen.getByRole("button", { name: /Select all in keywords from the job/ }));
  expect(ticked()).toBe(sample.analyze.proposals.filter((p) => p.category === "keywords").length);
  fireEvent.click(screen.getByRole("button", { name: /Clear in keywords from the job/ }));
  expect(ticked()).toBe(0);
  fireEvent.click(screen.getByRole("button", { name: "Select safe changes" }));
  fireEvent.click(screen.getByRole("button", { name: new RegExp(`Apply ${safe.length} change`) }));
  await screen.findByText("Updated resume");
  const sent = JSON.parse(calls.find((c) => c.url.includes("/rewrite")).body.get("selected"));
  expect(sent.sort()).toEqual([...safe].sort());
  expect(panelText()).toContain(sample.rewrite.after.overall.score);
  expect(panelText()).not.toMatch(BROKEN);
  expect(screen.getByText(/Download DOCX/).closest("a").getAttribute("href")).toBe(`/api/download/${sample.rewrite.token}/docx`);
  expect(screen.getByText(/Download LaTeX/).closest("a").getAttribute("href")).toBe(`/api/download/${sample.rewrite.token}/tex`);
  fireEvent.click(screen.getByRole("button", { name: "LaTeX code" }));
  await waitFor(() => expect(document.querySelector(".codeview").textContent).toBe(sample.rewrite.view.latex));
});

test("runs a recruiter search and switches theme", async () => {
  await analyseWith(sample.analyze, "Senior Backend Engineer");
  await openTab("Resume viewer");
  expect(document.querySelector(".paper .pp-name").textContent).toBe("Priya Sharma");
  expect(document.querySelectorAll(".paper li").length).toBeGreaterThan(5);
  fireEvent.click(screen.getByRole("button", { name: "LaTeX code" }));
  await waitFor(() => expect(document.querySelector(".viewer-body").dataset.mode).toBe("latex"));
  expect(document.querySelector(".codeview").textContent).toBe(sample.analyze.view.latex);      // highlighting changes no text
  expect(document.querySelectorAll(".codeview .tk-cmd").length).toBeGreaterThan(20);
  fireEvent.click(screen.getByRole("button", { name: "Plain text" }));
  await waitFor(() => expect(document.querySelector(".viewer-body").dataset.mode).toBe("text"));
  expect(document.querySelector(".codeview").textContent).toBe(sample.analyze.view.text);
  expect(screen.queryByRole("button", { name: "Original PDF" })).toBeNull();                    // pasted text has no file to embed
  await openTab("Recruiter search");
  fireEvent.change(screen.getByLabelText("Boolean search"), { target: { value: "python AND (django OR flask)" } });
  fireEvent.click(screen.getByRole("button", { name: "Search" }));
  await screen.findByText("Your searches");
  expect(calls.find((c) => c.url.includes("/search")).body.get("query")).toBe("python AND (django OR flask)");

  fireEvent.click(screen.getByRole("radio", { name: "Sunset theme" }));
  await waitFor(() => expect(document.documentElement.dataset.theme).toBe("sunset"));
  const before = document.documentElement.dataset.mode;
  fireEvent.click(screen.getByRole("button", { name: /Switch to (light|dark) mode/ }));
  await waitFor(() => expect(document.documentElement.dataset.mode).not.toBe(before));
  expect(localStorage.getItem("ats-theme")).toBe("sunset");
});

test("highlights what the applied changes did, on screen only", async () => {
  await analyseWith(sample.analyze, "Senior Backend Engineer");
  await openTab("Update resume");
  fireEvent.click(screen.getByRole("button", { name: /^Apply \d+ change/ }));
  await screen.findByText("Updated resume");
  const changed = sample.rewrite.view.items.filter((it) => it.status !== "same");
  expect(changed.length).toBeGreaterThan(5);
  expect(document.querySelectorAll(".paper .pp-changed").length).toBe(changed.length);
  const line = [...document.querySelectorAll(".paper .pp-changed")].find((el) => el.textContent.startsWith("Developed REST APIs"));
  expect([...line.querySelectorAll("mark.hl")].map((m) => m.textContent)).toEqual(["Developed"]);   // only the new word is marked
  expect(line.getAttribute("title")).toContain("Was: Responsible for developing REST APIs");
  expect(document.querySelector(".applied").children.length).toBe(sample.rewrite.changes.length);
  expect(calls.find((c) => c.url.includes("/rewrite")).body.get("parent_run_id")).toBe("1");

  fireEvent.click(screen.getByLabelText(/Highlight \d+ changed lines/));
  expect(document.querySelectorAll(".paper mark.hl, .paper .pp-changed").length).toBe(0);
  expect(document.querySelector(".paper").textContent).toContain("Developed REST APIs");          // the text itself stays
  fireEvent.click(screen.getByRole("button", { name: "LaTeX code" }));
  await waitFor(() => expect(document.querySelector(".codeview").textContent).toBe(sample.rewrite.view.latex));
  expect(document.querySelectorAll(".codeview mark").length).toBe(0);                               // files carry no marks
});

test("navigates to the LaTeX studio, previews code and applies fixes back into it", async () => {
  mockApi(sample.analyze);
  render(<MotionConfig reducedMotion="always"><App /></MotionConfig>);
  await screen.findByText(/Read this before trusting/);
  fireEvent.click(screen.getByRole("button", { name: "LaTeX studio" }));
  expect(screen.getByRole("button", { name: "LaTeX studio" }).getAttribute("aria-current")).toBe("page");
  expect(window.location.hash).toBe("#/studio");
  const editor = screen.getByLabelText("LaTeX code");
  fireEvent.click(screen.getByRole("button", { name: "Load sample" }));
  expect(editor.value).toContain("\\documentclass");
  await waitFor(() => expect(document.querySelector(".studio .paper .pp-name").textContent).toBe(sample.preview.view.name), { timeout: 3000 });
  expect(calls.find((c) => c.url.includes("/preview")).body.get("resume_text")).toBe(editor.value);

  fireEvent.click(screen.getByRole("button", { name: /Find fixes/ }));
  const applyBtn = await screen.findByRole("button", { name: /Apply \d+ changes? to the code/ });
  expect(calls.find((c) => c.url.includes("/analyze")).body.get("resume_text")).toBe(editor.value);
  fireEvent.click(applyBtn);
  await waitFor(() => expect(editor.value).toBe(sample.rewrite.view.latex));                        // fixed LaTeX is now in the editor
  await screen.findByText(new RegExp(`${sample.rewrite.applied} changes applied`));
  expect(document.querySelector(".studio .applied").children.length).toBe(sample.rewrite.changes.length);
});

test("lists saved runs from the database and opens one", async () => {
  mockApi(sample.analyze);
  render(<MotionConfig reducedMotion="always"><App /></MotionConfig>);
  await screen.findByText(/Read this before trusting/);
  fireEvent.click(screen.getByRole("button", { name: "History" }));
  await waitFor(() => expect(document.querySelectorAll(".run-row").length).toBe(sample.runs.runs.length));
  const first = sample.runs.runs[0];
  const row = document.querySelector(".run-row");
  expect(row.textContent).toContain(first.overall.toFixed(1));
  expect(row.textContent).toContain(first.kind);
  fireEvent.click(row);
  await waitFor(() => expect(document.querySelector(".run-detail")).not.toBeNull());
  expect(document.querySelectorAll(".run-detail .applied li").length).toBe(sample.run_detail.changes.length);
  expect(document.querySelector(".run-detail").textContent).not.toMatch(BROKEN);
  fireEvent.click(screen.getByRole("button", { name: `Delete run ${first.id}` }));
  await waitFor(() => expect(calls.some((c) => c.method === "DELETE" && c.url.endsWith(`/api/runs/${first.id}`))).toBe(true));
  fireEvent.click(screen.getByRole("button", { name: "Analyse" }));
  expect(screen.getByRole("button", { name: /Analyse resume/ })).toBeTruthy();
});
