import { beforeEach, expect, test, vi } from "vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MotionConfig } from "motion/react";
import App from "./App.jsx";
import sample from "./test/sample.json";

const SETTINGS = { model_implementation: "gemini-a", model_feedback: "gemini-a", model_validation: "gemini-b", model_format: "gemini-a", max_rounds: 2, max_lines: 12, min_score: 7 };
const PROPOSAL = { id: "ai1", kind: "replace", category: "ai", rule_id: "AI", title: "Rephrase for this job", reason: "Clear.", line: 9, before: "Old line", after: "New line", choices: [], selected: false, needs_confirmation: true, context: "", source: "ai agents" };
const step = { round: 1, agent: "implementation", model: "gemini-a", duration_ms: 1200, input_tokens: 10, output_tokens: 5 };
const DONE = { id: 4, status: "done", message: null, steps: [step], settings: SETTINGS,
  summary: { advice: "Round 1 was the last one that got a rewrite accepted; 1 round(s) would have been enough for this resume.",
    rounds: [{ round: 1, sent: 2, blocked: 1, accepted: 1, rejected: 0, unchanged: 0, calls: 3, tokens: 1500, duration_ms: 4200, overall: 62.5, jd_match: 41, stopped: null },
      { round: 2, sent: 1, blocked: 1, accepted: 0, rejected: 0, unchanged: 0, calls: 1, tokens: 400, duration_ms: 1300, overall: 62.5, jd_match: 41, stopped: "round limit" }] }, overall_before: 60, overall_after: 62.5, jd_before: 40, jd_after: 41, lines_skipped: 0,
  suggestions: [{ id: 1, target: "L9", status: "accepted", before_text: "Old line", after_text: "New line", reason: "Clear." },
    { id: 2, target: "L10", status: "rejected", before_text: "Other", after_text: "Other with Kafka", reason: "It adds Kafka." }] };
let calls;

function mockApi() {
  calls = [];
  let polls = 0, key = null;
  globalThis.fetch = vi.fn(async (url, opts) => {
    const method = opts?.method || "GET";
    calls.push({ url, method, body: opts?.body });
    if (url.endsWith("/ai/key")) key = method === "PUT" ? "saved" : null;
    const body = url.includes("/meta") ? sample.meta : url.includes("/analyze") ? sample.analyze : url.includes("/rewrite") ? sample.rewrite
      : url.includes("/proposals") ? { proposals: [PROPOSAL] } : url.includes("/ai/optimize") ? { ai_run_id: 4 }
      : url.includes("/ai/runs/") ? (polls++ ? DONE : { ...DONE, status: "running", suggestions: [] })
      : url.includes("/ai/models") ? { models: ["gemini-a", "gemini-b"] } : { settings: SETTINGS, defaults: SETTINGS, key_source: key, rounds_advice: { suggested: 2, based_on: "default", text: "Suggested: 2. Round 1 does most of the work." } };
    return { ok: true, status: 200, json: async () => body };
  });
}

async function open() {
  mockApi();
  render(<MotionConfig reducedMotion="always"><App /></MotionConfig>);
  await screen.findByText(/Read this before trusting/);
}

beforeEach(() => { localStorage.clear(); window.location.hash = ""; });

test("saves the key, tests it, clears the field and saves the agent settings", async () => {
  await open();
  fireEvent.click(screen.getByRole("button", { name: "AI settings" }));
  const field = await screen.findByLabelText("Gemini API key");
  expect(field.type).toBe("password");
  fireEvent.change(field, { target: { value: "abc" } });
  fireEvent.click(screen.getByRole("button", { name: "Save and test" }));
  await screen.findByText(/The key works/);
  expect(JSON.parse(calls.find((c) => c.url.endsWith("/ai/key")).body)).toEqual({ key: "abc" });
  expect(field.value).toBe("");
  screen.getByText(/Suggested: 2\./);
  fireEvent.change(screen.getByLabelText(/^Rounds of the loop/), { target: { value: "3" } });
  fireEvent.click(screen.getByRole("button", { name: "Save settings" }));
  await waitFor(() => expect(JSON.parse(calls.find((c) => c.method === "PUT" && c.url.endsWith("/ai/settings")).body)).toMatchObject({ max_rounds: 3 }));
});

test("runs the agents, lists rewrites unticked and sends the run id when applying", async () => {
  await open();
  fireEvent.click(screen.getByText("Or paste the resume text or LaTeX code"));
  fireEvent.change(await screen.findByLabelText("Resume text"), { target: { value: "Priya Sharma" } });
  fireEvent.change(document.querySelector("#jd"), { target: { value: "Backend Engineer" } });
  fireEvent.click(screen.getByRole("button", { name: /Analyse resume/ }));
  fireEvent.click(await screen.findByRole("tab", { name: /^Update resume/ }));
  fireEvent.click(await screen.findByRole("button", { name: /Run agents/ }));
  await screen.findByText("1 rewrite passed", {}, { timeout: 4000 });
  expect(document.querySelector(".ai-panel").textContent).toMatch(/overall score \+2\.5 and the JD match \+1\.0/);
  expect(document.querySelector(".ai-panel").textContent).toContain("It adds Kafka.");
  const box = screen.getByRole("checkbox", { name: "Rephrase for this job" });
  expect(box.checked).toBe(false);
  fireEvent.click(box);
  fireEvent.click(screen.getByRole("button", { name: /^Apply \d+ change/ }));
  await screen.findByText("Updated resume");
  const sent = calls.find((c) => c.url.includes("/rewrite")).body;
  expect(sent.get("ai_run_id")).toBe("4");
  expect(JSON.parse(sent.get("selected"))).toContain("ai1");
  fireEvent.click(screen.getByRole("button", { name: /Back to the changes/ }));
  fireEvent.click(await screen.findByRole("button", { name: /Run again/ }));
  await screen.findByText("1 rewrite passed", {}, { timeout: 4000 });
  const table = within(screen.getByRole("table", { name: "Rounds of this run" }));
  expect(table.getAllByRole("row").length).toBe(4);                              // header, two rounds, total
  table.getByText("round limit reached");
  table.getByText("1,900");                                                      // tokens of both rounds
  screen.getByText(/1 round\(s\) would have been enough/);
  screen.getByText(/You allowed 2/);
});
