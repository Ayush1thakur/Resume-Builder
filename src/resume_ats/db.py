"""Local run history in SQLite. One file on this machine; nothing is sent anywhere.

Three tables:
  runs          one row per analysis or update, with its scores
  run_changes   the edits applied in an update run
  run_keywords  the job-description keywords of a run and whether the resume had them

The resume text itself is not stored, only names, hashes, scores and the applied edits.
The file is output/ats.db unless ATS_DB names another path.
"""
from __future__ import annotations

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
        return con.execute("DELETE FROM runs").rowcount
