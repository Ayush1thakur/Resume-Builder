"""Local run history in SQLite, in one file on this machine.

Tables:
  runs          one row per analysis or update, with its scores
  run_changes   the edits applied in an update run
  run_keywords  the job-description keywords of a run and whether the resume had them
  ai_settings     one row: the model of each agent and the loop limits (the API key is NOT here, see llm.py)
  ai_runs         one row per run of the three agents, with scores before and after and token counts
  ai_steps        every agent call of a run, with what the agent answered
  ai_suggestions  the final verdict on each line, and the update run in which the user applied it

The full resume is not stored, only names, hashes, scores, applied edits and the lines the agents worked on.
The file is output/ats.db unless ATS_DB names another path.
"""
from __future__ import annotations

import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at       TEXT    NOT NULL,                 -- local time, ISO 8601
    kind             TEXT    NOT NULL CHECK (kind IN ('analysis', 'update')),
    parent_id        INTEGER REFERENCES runs(id) ON DELETE SET NULL,   -- update: the analysis it started from
    resume_name      TEXT    NOT NULL,
    candidate_name   TEXT,
    file_type        TEXT,
    resume_sha256    TEXT    NOT NULL,
    jd_title         TEXT,
    jd_sha256        TEXT,
    region           TEXT,
    strictness       TEXT,
    as_of            TEXT,
    overall          REAL    NOT NULL,
    overall_band     TEXT    NOT NULL,
    parseability     REAL    NOT NULL,
    quality          REAL    NOT NULL,
    jd_match         REAL,                             -- NULL when no job description was given
    grade            TEXT,
    issues           INTEGER NOT NULL,                 -- checks with a warning or a failure
    keywords_missing INTEGER,
    changes_applied  INTEGER,                          -- update runs only
    overall_before   REAL                              -- update runs only
);
CREATE TABLE IF NOT EXISTS run_changes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id      INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    rule_id     TEXT    NOT NULL,
    category    TEXT    NOT NULL,
    kind        TEXT    NOT NULL,
    title       TEXT    NOT NULL,
    before_text TEXT,
    after_text  TEXT
);
CREATE TABLE IF NOT EXISTS run_keywords (
    run_id      INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    keyword     TEXT    NOT NULL,
    requirement TEXT,
    status      TEXT    NOT NULL,                      -- exact, alias, stem or missing
    PRIMARY KEY (run_id, keyword)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS ai_settings (
    id                   INTEGER PRIMARY KEY CHECK (id = 1),
    provider             TEXT    NOT NULL DEFAULT 'gemini',
    model_implementation TEXT    NOT NULL,
    model_feedback       TEXT    NOT NULL,
    model_validation     TEXT    NOT NULL,
    model_format         TEXT    NOT NULL DEFAULT 'gemini-3.8-flash',
    max_rounds           INTEGER NOT NULL,
    max_lines            INTEGER NOT NULL,
    min_score            REAL    NOT NULL,             -- lowest feedback score (0-10) that passes
    target_score         REAL    NOT NULL DEFAULT 80,  -- overall ATS score at which the agents stop calling the model; 0 = never stop early
    model_fallback       TEXT    NOT NULL DEFAULT 'gemini-3.5-flash-lite',     -- used when an agent's model is overloaded or too slow; '' = none
    batch_size           INTEGER NOT NULL DEFAULT 6    -- lines per model call; small calls answer faster and fail smaller
);
CREATE TABLE IF NOT EXISTS ai_runs (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id         INTEGER REFERENCES runs(id) ON DELETE CASCADE,      -- the analysis it started from
    created_at     TEXT    NOT NULL,
    finished_at    TEXT,
    status         TEXT    NOT NULL CHECK (status IN ('running', 'done', 'error')),
    message        TEXT,                               -- the error, or a warning on a finished run
    resume_sha256  TEXT    NOT NULL,
    jd_sha256      TEXT    NOT NULL,
    settings_json  TEXT    NOT NULL,                   -- the settings used, for comparing runs later
    overall_before REAL, overall_after REAL,
    jd_before      REAL, jd_after      REAL,
    lines_skipped  INTEGER,
    layout_json    TEXT,                               -- the layout designed in the same run: style, reasons, checks
    summary_json   TEXT                                -- one row per round (lines sent, accepted, calls, tokens, score) and the advice on rounds
);
CREATE TABLE IF NOT EXISTS ai_steps (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    ai_run_id     INTEGER NOT NULL REFERENCES ai_runs(id) ON DELETE CASCADE,
    round         INTEGER NOT NULL,
    agent         TEXT    NOT NULL CHECK (agent IN ('implementation', 'feedback', 'validation')),
    model         TEXT    NOT NULL,
    duration_ms   INTEGER NOT NULL,
    input_tokens  INTEGER NOT NULL,
    output_tokens INTEGER NOT NULL,
    output_json   TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS ai_suggestions (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    ai_run_id      INTEGER NOT NULL REFERENCES ai_runs(id) ON DELETE CASCADE,
    target         TEXT    NOT NULL,                   -- L<line number> in the parsed resume
    before_text    TEXT    NOT NULL,
    after_text     TEXT,
    status         TEXT    NOT NULL CHECK (status IN ('accepted', 'rejected', 'unchanged')),
    reason         TEXT,
    feedback_score REAL,
    ats_delta      REAL,                               -- change in the overall score from this rewrite alone
    jd_delta       REAL,
    attempts       INTEGER NOT NULL,
    applied_run_id INTEGER REFERENCES runs(id) ON DELETE SET NULL,
    UNIQUE (ai_run_id, target)
);
CREATE TABLE IF NOT EXISTS format_runs (               -- one row each time a layout was designed for a resume
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id         INTEGER REFERENCES runs(id) ON DELETE SET NULL,     -- the analysis it started from
    created_at     TEXT    NOT NULL,
    resume_sha256  TEXT    NOT NULL,
    source         TEXT    NOT NULL CHECK (source IN ('agent', 'rules', 'default')),      -- who chose the layout that was kept
    model          TEXT,                               -- the format agent's model, when it was asked
    visual_before  INTEGER,                            -- 0-100 for the uploaded file; NULL when it has no layout of its own
    visual_after   INTEGER NOT NULL,
    pages          INTEGER NOT NULL,
    font           TEXT    NOT NULL,
    body_pt        REAL    NOT NULL,
    margin_in      REAL    NOT NULL,
    line_spacing   REAL    NOT NULL,
    heading_caps   INTEGER NOT NULL,
    heading_rule   INTEGER NOT NULL,
    section_order  TEXT    NOT NULL,                   -- JSON list
    attempts_json  TEXT    NOT NULL,                   -- every plan that was tried, with the checks it failed
    message        TEXT
);
CREATE TABLE IF NOT EXISTS ai_events (                 -- the log of an agent run: everything the harness did and decided, in order
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    ai_run_id  INTEGER NOT NULL REFERENCES ai_runs(id) ON DELETE CASCADE,
    at         TEXT    NOT NULL,
    level      TEXT    NOT NULL CHECK (level IN ('info', 'warn', 'error')),
    agent      TEXT,                                   -- implementation, feedback, validation, format, scorer or harness
    round      INTEGER,
    message    TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_ai_events_run ON ai_events(ai_run_id);
CREATE INDEX IF NOT EXISTS idx_ai_runs_run ON ai_runs(run_id);
CREATE INDEX IF NOT EXISTS idx_ai_steps_run ON ai_steps(ai_run_id);
CREATE INDEX IF NOT EXISTS idx_runs_created ON runs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_runs_resume ON runs(resume_sha256);
CREATE INDEX IF NOT EXISTS idx_changes_run ON run_changes(run_id);
"""


def db_path() -> Path:
    return Path(os.environ.get("ATS_DB") or ROOT / "output" / "ats.db")


def connect() -> sqlite3.Connection:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(SCHEMA)
    runs_have = {r["name"] for r in con.execute("PRAGMA table_info(ai_runs)")}
    for col in ("layout_json", "summary_json"):                             # columns added after the table was first made
        if col not in runs_have:
            con.execute(f"ALTER TABLE ai_runs ADD COLUMN {col} TEXT")
    have = {r["name"] for r in con.execute("PRAGMA table_info(ai_settings)")}
    for col, kind in (("model_format", "TEXT"), ("target_score", "REAL"), ("model_fallback", "TEXT"), ("batch_size", "INTEGER")):       # settings added after the table was first made
        if col not in have:
            con.execute(f"ALTER TABLE ai_settings ADD COLUMN {col} {kind} NOT NULL DEFAULT {AI_DEFAULTS[col]!r}")
    return con


def save_run(report: dict, kind: str = "analysis", *, parent_id: int | None = None, changes: list[dict] | None = None,
             overall_before: str | None = None, now: datetime | None = None) -> int:
    s, inp = report["scores"], report["inputs"]
    table = report.get("keyword_table") or []
    jd = report.get("jd_summary") or {}
    row = {
        "created_at": (now or datetime.now()).isoformat(timespec="seconds"), "kind": kind, "parent_id": parent_id,
        "resume_name": inp["resume_filename"], "candidate_name": report["parsed"]["contact"].get("name"),
        "file_type": inp.get("file_type"), "resume_sha256": inp["resume_sha256"],
        "jd_title": jd.get("title"), "jd_sha256": inp.get("jd_sha256"), "region": inp.get("region"),
        "strictness": inp.get("strictness"), "as_of": inp.get("as_of"),
        "overall": float(s["overall"]["score"]), "overall_band": s["overall"]["band"],
        "parseability": float(s["parseability"]["score"]), "quality": float(s["quality"]["score"]),
        "jd_match": float(s["jd_match"]["score"]) if s.get("jd_match") else None,
        "grade": (report.get("coverage") or {}).get("grade"),
        "issues": sum(1 for r in report["rule_results"] if r["status"] in ("warn", "fail")),
        "keywords_missing": sum(1 for k in table if k["status"] == "missing") if report.get("coverage") else None,
        "changes_applied": len(changes) if changes is not None else None,
        "overall_before": float(overall_before) if overall_before is not None else None,
    }
    with closing(connect()) as con, con:
        cur = con.execute(f"INSERT INTO runs ({', '.join(row)}) VALUES ({', '.join(':' + k for k in row)})", row)
        run_id = cur.lastrowid
        con.executemany("INSERT INTO run_changes (run_id, rule_id, category, kind, title, before_text, after_text) VALUES (?, ?, ?, ?, ?, ?, ?)",
                        [(run_id, c["rule_id"], c["category"], c["kind"], c["title"], c.get("before"), c.get("after")) for c in changes or []])
        con.executemany("INSERT OR IGNORE INTO run_keywords (run_id, keyword, requirement, status) VALUES (?, ?, ?, ?)",
                        [(run_id, k["term"], k.get("requirement"), k["status"]) for k in table])
    return run_id


def list_runs(limit: int = 200) -> list[dict]:
    with closing(connect()) as con:
        return [dict(r) for r in con.execute("SELECT * FROM runs ORDER BY id DESC LIMIT ?", (max(1, min(limit, 1000)),))]


def get_run(run_id: int) -> dict | None:
    with closing(connect()) as con:
        row = con.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if row is None:
            return None
        out = dict(row)
        out["changes"] = [dict(r) for r in con.execute(
            "SELECT rule_id, category, kind, title, before_text, after_text FROM run_changes WHERE run_id = ? ORDER BY id", (run_id,))]
        out["keywords"] = [dict(r) for r in con.execute(
            "SELECT keyword, requirement, status FROM run_keywords WHERE run_id = ? ORDER BY status = 'missing' DESC, keyword", (run_id,))]
        return out


def delete_run(run_id: int) -> bool:
    with closing(connect()) as con, con:
        return con.execute("DELETE FROM runs WHERE id = ?", (run_id,)).rowcount > 0


def clear_runs() -> int:
    with closing(connect()) as con, con:
        con.execute("DELETE FROM ai_runs")             # including any whose analysis was never saved
        return con.execute("DELETE FROM runs").rowcount


# ------------------------------------------------------------------------------------------- AI agents

AI_DEFAULTS = {"provider": "gemini", "model_implementation": "gemini-3.8-flash", "model_feedback": "gemini-3.8-flash",
               "model_validation": "gemini-3.8-flash", "model_format": "gemini-3.8-flash", "max_rounds": 2, "max_lines": 12, "min_score": 7.0,
               "target_score": 80.0, "model_fallback": "gemini-3.5-flash-lite", "batch_size": 6}


def get_ai_settings() -> dict:
    with closing(connect()) as con:
        row = con.execute("SELECT * FROM ai_settings WHERE id = 1").fetchone()
    return {k: row[k] for k in AI_DEFAULTS} if row else dict(AI_DEFAULTS)


def save_ai_settings(values: dict) -> dict:
    row = {**AI_DEFAULTS, **values}
    with closing(connect()) as con, con:
        con.execute(f"INSERT OR REPLACE INTO ai_settings (id, {', '.join(row)}) VALUES (1, {', '.join(':' + k for k in row)})", row)
    return row


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def start_ai_run(run_id: int | None, resume_sha256: str, jd_sha256: str, settings: dict) -> int:
    with closing(connect()) as con, con:
        if run_id is not None and not con.execute("SELECT 1 FROM runs WHERE id = ?", (run_id,)).fetchone():
            run_id = None                              # the analysis was deleted from the history meanwhile
        return con.execute("INSERT INTO ai_runs (run_id, created_at, status, resume_sha256, jd_sha256, settings_json) VALUES (?, ?, 'running', ?, ?, ?)",
                           (run_id, _now(), resume_sha256, jd_sha256, json.dumps(settings))).lastrowid


def add_ai_step(ai_run_id: int, step: dict) -> None:
    with closing(connect()) as con, con:
        con.execute("INSERT INTO ai_steps (ai_run_id, round, agent, model, duration_ms, input_tokens, output_tokens, output_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (ai_run_id, step["round"], step["agent"], step["model"], step["duration_ms"], step["input_tokens"],
                     step["output_tokens"], json.dumps(step["output"], ensure_ascii=False)))


def add_ai_event(ai_run_id: int, message: str, agent: str | None = None, round: int | None = None, level: str = "info") -> None:
    with closing(connect()) as con, con:
        con.execute("INSERT INTO ai_events (ai_run_id, at, level, agent, round, message) VALUES (?, ?, ?, ?, ?, ?)",
                    (ai_run_id, _now(), level if level in ("info", "warn", "error") else "info", agent, round, message[:1000]))


def finish_ai_run(ai_run_id: int, result: dict, layout: dict | None = None) -> None:
    b, a = result["before"], result["after"]
    with closing(connect()) as con, con:
        con.executemany("INSERT INTO ai_suggestions (ai_run_id, target, before_text, after_text, status, reason, feedback_score, ats_delta, jd_delta, attempts) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        [(ai_run_id, s["target"].id, s["target"].text, s["after"], s["status"], s["reason"], s["feedback_score"],
                          s["ats_delta"], s["jd_delta"], s["attempts"]) for s in result["items"]])
        con.execute("UPDATE ai_runs SET status = 'done', finished_at = ?, message = ?, overall_before = ?, overall_after = ?, jd_before = ?, jd_after = ?, "
                    "lines_skipped = ?, layout_json = ?, summary_json = ? WHERE id = ?",
                    (_now(), result["warning"], b["overall"], a["overall"], b["jd_match"], a["jd_match"], result["skipped"],
                     json.dumps(layout, ensure_ascii=False) if layout else None,
                     json.dumps({"rounds": result.get("rounds", []), "advice": result.get("advice", "")}, ensure_ascii=False), ai_run_id))


def fail_ai_run(ai_run_id: int, message: str) -> None:
    with closing(connect()) as con, con:
        con.execute("UPDATE ai_runs SET status = 'error', finished_at = ?, message = ? WHERE id = ?", (_now(), message, ai_run_id))


def get_ai_run(ai_run_id: int) -> dict | None:
    with closing(connect()) as con:
        row = con.execute("SELECT * FROM ai_runs WHERE id = ?", (ai_run_id,)).fetchone()
        if row is None:
            return None
        out = dict(row)
        out["settings"] = json.loads(out.pop("settings_json"))
        raw = out.pop("layout_json", None)
        out["layout"] = json.loads(raw) if raw else None
        raw = out.pop("summary_json", None)
        out["summary"] = json.loads(raw) if raw else None
        out["events"] = [dict(r) for r in con.execute("SELECT at, level, agent, round, message FROM ai_events WHERE ai_run_id = ? ORDER BY id", (ai_run_id,))]
        out["steps"] = [dict(r) for r in con.execute(
            "SELECT round, agent, model, duration_ms, input_tokens, output_tokens FROM ai_steps WHERE ai_run_id = ? ORDER BY id", (ai_run_id,))]
        out["suggestions"] = [dict(r) for r in con.execute("SELECT * FROM ai_suggestions WHERE ai_run_id = ? ORDER BY id", (ai_run_id,))]
        return out


def mark_ai_applied(ai_run_id: int, targets: list[str], run_id: int) -> None:
    with closing(connect()) as con, con:
        con.executemany("UPDATE ai_suggestions SET applied_run_id = ? WHERE ai_run_id = ? AND target = ?",
                        [(run_id, ai_run_id, t) for t in targets])


def save_format_run(run_id: int | None, resume_sha256: str, result: dict, visual_before: int | None, model: str | None) -> int:
    st, check = result["style"], result["check"]
    with closing(connect()) as con, con:
        if run_id is not None and not con.execute("SELECT 1 FROM runs WHERE id = ?", (run_id,)).fetchone():
            run_id = None
        return con.execute(
            "INSERT INTO format_runs (run_id, created_at, resume_sha256, source, model, visual_before, visual_after, pages, font, body_pt, margin_in, "
            "line_spacing, heading_caps, heading_rule, section_order, attempts_json, message) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (run_id, _now(), resume_sha256, result["source"], model, visual_before, check["visual"], check["pages"], st.font, st.body_pt, st.margin_in,
             st.line_spacing, int(st.heading_caps), int(st.heading_rule), json.dumps(st.section_order),
             json.dumps(result["attempts"], ensure_ascii=False), result["warning"])).lastrowid


def list_format_runs(limit: int = 100) -> list[dict]:
    with closing(connect()) as con:
        rows = [dict(r) for r in con.execute("SELECT * FROM format_runs ORDER BY id DESC LIMIT ?", (max(1, min(limit, 500)),))]
    for r in rows:
        r["section_order"], r["attempts"] = json.loads(r["section_order"]), json.loads(r.pop("attempts_json"))
    return rows


# ------------------------------------------------------------------------------------------- browsing

def tables() -> list[dict]:
    """Every table with its columns and row count, for the database browser."""
    with closing(connect()) as con:
        names = [r["name"] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        return [{"name": n, "columns": [c["name"] for c in con.execute(f'PRAGMA table_info("{n}")')],
                 "rows": con.execute(f'SELECT COUNT(*) FROM "{n}"').fetchone()[0]} for n in names]


def table_rows(name: str, limit: int = 50, offset: int = 0) -> dict | None:
    """One page of a table, newest first. The name is checked against the real tables, so it is never free text in the query."""
    known = {t["name"]: t for t in tables()}
    if name not in known:
        return None
    with closing(connect()) as con:
        rows = con.execute(f'SELECT * FROM "{name}" ORDER BY rowid DESC LIMIT ? OFFSET ?', (max(1, min(limit, 500)), max(0, offset))).fetchall()
    return {"table": name, "columns": known[name]["columns"], "total": known[name]["rows"], "rows": [list(r) for r in rows]}


def rounds_history() -> dict:
    """In which round rewrites were accepted, over every finished agent run: the basis for suggesting how many rounds to allow."""
    with closing(connect()) as con:
        rows = con.execute("SELECT s.attempts AS round, COUNT(*) AS n FROM ai_suggestions s JOIN ai_runs r ON r.id = s.ai_run_id "
                           "WHERE r.status = 'done' AND s.status = 'accepted' AND s.attempts > 0 GROUP BY s.attempts ORDER BY s.attempts").fetchall()
        runs = con.execute("SELECT COUNT(*) FROM ai_runs WHERE status = 'done'").fetchone()[0]
    return {"runs": runs, "accepted_by_round": {int(r["round"]): r["n"] for r in rows}}
