import { beforeEach, expect, test, vi } from "vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MotionConfig } from "motion/react";
import App from "./App.jsx";
import sample from "./test/sample.json";

const VISUAL = { judged: true, score: 77, facts: { file_type: "pdf", pages: 1, columns: 2, fonts: ["Helvetica"], body_pt: 10, margins_in: null, tables: 0, images: 0 },
  findings: [{ rule_id: "LAY-01", title: "Single-column layout", severity: "high", status: "fail", message: "Page 1 has 2 columns.", fixed_by_layout: true },
    { rule_id: "LEN-06", title: "Bullets per job", severity: "low", status: "warn", message: "One job has 2 bullets.", fixed_by_layout: false }] };
const STYLE = { font: "Calibri", body_pt: 11, margin_in: 0.9, line_spacing: 1.1, heading_caps: true, heading_rule: true, section_order: ["experience", "skills", "education"], serif: false };
const LOOK = { format_run_id: 3, source: "agent", style: STYLE, notes: [], message: null,
  reasons: [{ setting: "section_order", reason: "Experience comes first for an experienced candidate." }],
  attempts: [{ source: "default", style: STYLE, problems: [] }, { source: "rules", style: STYLE, problems: [] },
    { source: "agent", style: { ...STYLE, font: "Arial", body_pt: 12 }, problems: ["It needs 2 pages; 1 is enough."], notes: [] }, { source: "agent", style: STYLE, problems: [], notes: [] }],
  before: VISUAL, after: { visual: 98, pages: 1, last_page_fill: 0.77, overall: 82.3, parseability: 96, findings: [VISUAL.findings[1]] },
  view: { name: "Priya Sharma", style: STYLE, latex: "", text: "", source_latex: null,
    items: [{ text: "Priya Sharma", role: "contact", section: "contact", bullet: false }, { text: "EXPERIENCE", role: "heading", section: "experience", bullet: false },
      { text: "Built REST APIs", role: "bullet", section: "experience", bullet: true }] } };
const RUN = { id: 9, status: "done", message: null, steps: [], suggestions: [], overall_before: 60, overall_after: 60, jd_before: 40, jd_after: 40, lines_skipped: 0,
  events: [{ at: "2026-12-25T23:10:01", level: "info", agent: null, round: null, message: "Run started." },
    { at: "2026-12-25T23:10:02", level: "warn", agent: "harness", round: 1, message: "L10 blocked by the hard checks before any review: It adds Kafka." },
    { at: "2026-12-25T23:10:05", level: "info", agent: "format", round: 1, message: "Calling gemini-a for a layout plan." }] };
let calls;

async function open({ fail = false } = {}) {
  calls = [];
  globalThis.fetch = vi.fn(async (url, opts) => {
    calls.push({ url, body: opts?.body });
    if (url.includes("/format") && fail) return { ok: false, status: 400, json: async () => ({ detail: "Add a Gemini API key on the AI settings page first." }) };
    const body = url.includes("/proposals") ? { proposals: [], layout: LOOK } : url.includes("/ai/optimize") ? { ai_run_id: 9 } : url.includes("/ai/runs/") ? RUN
      : url.includes("/meta") ? sample.meta : url.includes("/analyze") ? { ...sample.analyze, visual: VISUAL }
      : url.includes("/rewrite") ? { ...sample.rewrite, visual: { ...VISUAL, score: 98 }, view: { ...sample.rewrite.view, style: STYLE } }
      : url.includes("/format") ? LOOK : {};
    return { ok: true, status: 200, json: async () => body };
  });
  render(<MotionConfig reducedMotion="always"><App /></MotionConfig>);
  await screen.findByText(/Read this before trusting/);
  fireEvent.click(screen.getByText("Or paste the resume text or LaTeX code"));
  fireEvent.change(await screen.findByLabelText("Resume text"), { target: { value: "Priya Sharma" } });
  fireEvent.change(document.querySelector("#jd"), { target: { value: "Backend Engineer" } });
  fireEvent.click(screen.getByRole("button", { name: /Analyse resume/ }));
  fireEvent.click(await screen.findByRole("tab", { name: /^Update resume/ }));
  return within(await screen.findByRole("region", { name: "Layout and look" }));
}

beforeEach(() => { localStorage.clear(); window.location.hash = ""; });

test("running the agents shows the log and brings the layout back in the same run", async () => {
  const panel = await open();
  panel.getByText(/77 \/ 100/);
  panel.getByText("Single-column layout");
  expect(panel.queryByText("Bullets per job")).toBeNull();                      // not something a layout can fix
  expect(panel.queryByRole("button", { name: /Design with the format agent/ })).toBeNull();      // there is one loop, started by one button
  fireEvent.click(screen.getByRole("button", { name: /Run agents/ }));
  await panel.findByText("Chosen by the format agent");
  expect(calls.some((c) => c.url.includes("/api/format"))).toBe(false);
  const log = within(screen.getByRole("list", { name: "Agent log" }));
  log.getByText("Run started.");
  log.getByText(/L10 blocked by the hard checks/);
  log.getByText("Format · round 1");
  screen.getByText("Log (3 entries)");
  panel.getByText(/Experience comes first/);
  panel.getByText(/Experience → Skills → Education/);
  panel.getByText(/Plans from the agent that were refused \(1\)/);
  panel.getByText(/It needs 2 pages/);
  const page = document.querySelector(".fmt-preview .paper");
  expect(page.style.fontFamily).toContain("Calibri");
  expect(page.dataset.caps).toBe("1");

  fireEvent.change(panel.getByLabelText("Font"), { target: { value: "Georgia" } });
  fireEvent.click(panel.getByLabelText("Line under headings"));
  expect(document.querySelector(".fmt-preview .paper").style.fontFamily).toContain("Georgia");
  expect(document.querySelector(".fmt-preview .paper").dataset.rule).toBe("0");

  fireEvent.click(screen.getByRole("button", { name: "Select none" }));
  fireEvent.click(screen.getByRole("button", { name: "Apply the layout" }));     // a layout alone can be applied
  await screen.findByText(/in the chosen layout/);
  const sent = JSON.parse(calls.find((c) => c.url.includes("/rewrite")).body.get("style"));
  expect(sent).toMatchObject({ font: "Georgia", heading_rule: false, body_pt: 11, section_order: ["experience", "skills", "education"] });
});

test("the rules button needs no AI, and removing the layout stops sending it", async () => {
  const panel = await open();
  fireEvent.click(panel.getByRole("button", { name: /Fix the layout without AI/ }));
  await panel.findByText(/Preview of the new layout/);
  expect(calls.find((c) => c.url.includes("/format")).body.get("use_ai")).toBe("0");
  fireEvent.click(panel.getByRole("button", { name: "Remove layout" }));
  await waitFor(() => expect(panel.queryByText(/Preview of the new layout/)).toBeNull());
  fireEvent.click(screen.getByRole("button", { name: /^Apply \d+ change/ }));
  await screen.findByText("Updated resume");
  expect(calls.find((c) => c.url.includes("/rewrite")).body.get("style")).toBeNull();
});

test("an error from the layout step is shown and leaves no layout behind", async () => {
  const panel = await open({ fail: true });
  fireEvent.click(panel.getByRole("button", { name: /Fix the layout/ }));
  await screen.findByText(/Add a Gemini API key/);
  expect(panel.queryByText(/Preview of the new layout/)).toBeNull();
  expect(panel.getByRole("button", { name: /Fix the layout/ }).disabled).toBe(false);
});
