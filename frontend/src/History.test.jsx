import { beforeEach, expect, test, vi } from "vitest";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MotionConfig } from "motion/react";
import App from "./App.jsx";
import sample from "./test/sample.json";

const DB = { path: "C:\\proj\\output\\ats.db", size_bytes: 40960, tables: [{ name: "format_runs", columns: ["id", "font"], rows: 120 }, { name: "runs", columns: ["id", "overall"], rows: 2 }] };
let calls;

function mock(answer) {
  calls = [];
  globalThis.fetch = vi.fn(async (url) => {
    calls.push(url);
    if (url.includes("/meta")) return { ok: true, status: 200, json: async () => sample.meta };
    return answer(url);
  });
  window.location.hash = "#/history";
  render(<MotionConfig reducedMotion="always"><App /></MotionConfig>);
}
const ok = (body) => ({ ok: true, status: 200, json: async () => body });

beforeEach(() => { localStorage.clear(); });

test("browses the tables of the local database page by page", async () => {
  mock((url) => ok(url.includes("/api/db/") ? { table: "format_runs", columns: ["id", "font"], total: 120, rows: [[7, "Georgia"], [6, null]] }
    : url.includes("/api/db") ? DB : sample.runs));
  const box = within(await screen.findByRole("region", { name: "Database browser" }));
  box.getByText(DB.path);
  box.getByText(/DB Browser for SQLite/);
  await box.findByText("Georgia");
  box.getByText("NULL");
  box.getByText(/Rows 1–2 of 120/);
  fireEvent.click(box.getByRole("button", { name: "Next" }));
  await waitFor(() => expect(calls.some((u) => u.includes("/api/db/format_runs?limit=50&offset=50"))).toBe(true));
  fireEvent.click(box.getByRole("tab", { name: /^runs/ }));
  await waitFor(() => expect(calls.some((u) => u.includes("/api/db/runs?limit=50&offset=0"))).toBe(true));
});

test("says so plainly when the backend is an older version", async () => {
  mock(() => ({ ok: false, status: 404, json: async () => ({ detail: "Not Found" }) }));
  expect((await screen.findAllByText(/older version of the code/)).length).toBeGreaterThan(0);
  expect(screen.queryByText("Loading…")).toBeNull();
  expect(screen.queryByText(/returned an error \(404\)/)).toBeNull();
});

test("says so plainly when the backend is not running", async () => {
  mock(() => ({ ok: false, status: 502, json: async () => { throw new Error("not json"); } }));
  expect((await screen.findAllByText(/backend is not running/)).length).toBeGreaterThan(0);
});
