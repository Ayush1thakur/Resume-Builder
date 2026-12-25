"""Local API server. Binds to 127.0.0.1, saves run history in SQLite (db.py).

The only outbound requests are the Gemini calls in llm.py, made when the user starts the AI agents or tests the key.

It serves the API only. The interface is the React app in frontend/, run on its own with Vite, which forwards /api here.
"""
from __future__ import annotations

import json
import secrets
import threading
from collections import OrderedDict
from datetime import date
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

import logging
import time

from . import __version__, db, layout, llm, logs
from .agents import ai_edit, design_layout, find_targets, optimise
from .config import REGIONS, STRICTNESS, load_config
from .datafiles import load_data
from .match import ResumeIndex, run_query
from .pipeline import NOTICES, Analysis, analyze
from .rewrite import _merged, apply_edits, drop_superseded, propose_edits, render_docx, render_text, suggested_filename, view_of
from .rules.base import catalogue

ROOT = Path(__file__).resolve().parents[2]
MEDIA = {"docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
         "txt": "text/plain; charset=utf-8", "tex": "application/x-tex; charset=utf-8"}
MAX_UPLOAD = 5 * 1024 * 1024
DOWNLOADS: OrderedDict[str, dict] = OrderedDict()   # in-memory only; the newest 20 exports


@lru_cache(maxsize=1)
def data_bundle():
    return load_data(ROOT / "data")


def _config(region: str, strictness: str):
    try:
        return load_config(ROOT / "config" / "scoring.yaml", region or None, strictness or None)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


async def _resume_bytes(resume: UploadFile | None, resume_text: str) -> tuple[bytes, str]:
    if resume is not None and resume.filename:
        data = await resume.read()
        if len(data) > MAX_UPLOAD:
            raise HTTPException(413, "The file is larger than 5 MB.")
        if data:
            return data, resume.filename
    if resume_text.strip():
        return resume_text.encode("utf-8"), "pasted-resume.txt"
    raise HTTPException(400, "Upload a resume file or paste the resume text.")


def _as_of(value: str) -> date:
    if not value:
        return date.today()   # the server is the one place that reads the clock; the value is stamped in the report
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise HTTPException(400, "as_of must be YYYY-MM-DD.")


def _json_list(value: str, what: str) -> list:
    if not value:
        return []
    try:
        out = json.loads(value)
    except json.JSONDecodeError:
        raise HTTPException(400, f"{what} must be a JSON array.")
    if not isinstance(out, list):
        raise HTTPException(400, f"{what} must be a JSON array.")
    return out


def _run(data: bytes, name: str, jd_text: str, region: str, strictness: str, stage: str, as_of: str,
         queries: str, excluded: str) -> Analysis:
    return analyze(data, name, data=data_bundle(), cfg=_config(region, strictness), as_of=_as_of(as_of),
                   jd_text=jd_text, stage=stage or "auto", user_queries=[q for q in queries.splitlines() if q.strip()],
                   excluded_keywords=[str(x) for x in _json_list(excluded, "excluded_keywords")])


def _summary(report: dict) -> dict:
    s = report["scores"]
    pick = lambda b: {"score": b["score"], "band": b["band"]} if b else None
    return {"parseability": pick(s["parseability"]), "quality": pick(s["quality"]), "jd_match": pick(s["jd_match"]),
            "overall": pick(s["overall"]), "grade": (report.get("coverage") or {}).get("grade"),
            "issues": sum(1 for r in report.get("rule_results", []) if r["status"] in ("warn", "fail"))}


def _save(report: dict, kind: str = "analysis", **kw) -> int | None:
    """Record the run. History is a convenience: a full disk or a locked file must not fail the analysis."""
    try:
        return db.save_run(report, kind, **kw)
    except Exception:
        return None


MODEL_ID = r"^[a-z0-9][a-z0-9.\-]{2,80}$"


class AiSettings(BaseModel):
    model_implementation: str = Field(pattern=MODEL_ID)
    model_feedback: str = Field(pattern=MODEL_ID)
    model_validation: str = Field(pattern=MODEL_ID)
    model_format: str = Field(default=db.AI_DEFAULTS["model_format"], pattern=MODEL_ID)
    max_rounds: int = Field(ge=1, le=4)
    max_lines: int = Field(ge=1, le=40)
    min_score: float = Field(ge=0, le=10)
    target_score: float = Field(default=db.AI_DEFAULTS["target_score"], ge=0, le=100)
    model_fallback: str = Field(default=db.AI_DEFAULTS["model_fallback"], pattern=r"^$|" + MODEL_ID)
    batch_size: int = Field(default=db.AI_DEFAULTS["batch_size"], ge=1, le=40)


class ApiKey(BaseModel):
    key: str = Field(min_length=20, max_length=300, pattern=r"^\s*[\x21-\x7e]+\s*$")


log = logging.getLogger("resume_ats.api")
agent_log = logging.getLogger("resume_ats.agents")
LEVELS = {"info": logging.INFO, "warn": logging.WARNING, "error": logging.ERROR}

AI_LOCK = threading.Lock()      # one agent run at a time, to stay inside free-tier rate limits
AI_ACTIVE: set[int] = set()     # runs alive in this process; a 'running' row that is not here was interrupted


def _need_client() -> llm.GeminiClient:
    key, _ = llm.get_key()
    if not key:
        raise HTTPException(400, "Add a Gemini API key on the AI settings page first.")
    return llm.GeminiClient(key)


def _plain_lines(report: dict) -> list[dict]:
    return [{"text": ln["text"], "role": ln["role"], "section": ln["section"], "status": "same"} for ln in report["parsed"]["lines"]]


def _style_from(raw: str, lines: list[dict]) -> layout.Style | None:
    """A style sent by the browser. It is validated again here, so the worst a tampered one can do is pick another allowed layout."""
    if not raw.strip():
        return None
    try:
        plan = json.loads(raw)
    except json.JSONDecodeError:
        raise HTTPException(400, "style must be a JSON object.")
    if not isinstance(plan, dict):
        raise HTTPException(400, "style must be a JSON object.")
    return layout.validate_plan(plan, [ln["section"] for ln in lines if ln.get("status") != "deleted"])[0]


def _layout_verifier(lines: list[dict], name: str | None, rescore):
    """Returns verify(style): build the resume in that style, read the file back like any upload, and say what is wrong with it."""
    before = _merged(lines)
    words = layout.words_of(before)
    sections = {it["section"] for it in before}

    def verify(style: layout.Style) -> dict:
        rep = rescore(render_docx(lines, name, style))
        est = layout.estimate_pages(layout.reorder(before, style), style)
        if rep.get("fatal"):
            return {"problems": ["The file built in this layout could not be read back."], "overall": 0.0, "parseability": 0.0, "visual": 0,
                    "findings": [], **est}
        problems = []
        if layout.words_of(rep["parsed"]["lines"]) != words:
            problems.append("The text read back from the new layout is not word for word the text of the resume.")
        lost = sections - {ln["section"] for ln in rep["parsed"]["lines"]}
        if lost:
            problems.append(f"These sections are no longer recognised: {', '.join(sorted(lost))}.")
        vis = layout.audit(rep)
        problems += [f"{f['rule_id']} {f['title']}: {f['message']}" for f in vis["findings"] if f["fixed_by_layout"] and f["status"] == "fail"]
        s = rep["scores"]
        return {"problems": problems, "overall": float(s["overall"]["score"]), "parseability": float(s["parseability"]["score"]),
                "visual": vis["score"], "findings": vis["findings"], **est}

    return verify


def _ai_edits(ai_run: dict, a: Analysis) -> dict[str, object]:
    """The accepted rewrites of a stored run as edits, by target id. Empty when the resume has other text there now."""
    targets = {t.id: t for t in find_targets(a)}
    out = {}
    for s in ai_run["suggestions"]:
        t = targets.get(s["target"])
        if s["status"] == "accepted" and t and t.text == s["before_text"]:
            gain = f" ATS score {s['ats_delta']:+.1f} on its own." if s["ats_delta"] is not None else ""
            out[t.id] = ai_edit(ai_run["id"], t, s["after_text"], f"Recruiter review {s['feedback_score']:g}/10: {s['reason']}{gain}")
    return out


def _rounds_suggestion(history: dict) -> dict:
    """How many rounds to allow. From this computer's own finished runs when there are any, otherwise a reasoned default."""
    by = history["accepted_by_round"]
    total = sum(by.values())
    if total < 5:
        return {"suggested": 2, "based_on": "default",
                "text": "Suggested: 2. Round 1 does most of the work; round 2 retries the lines the checks sent back with the reasons. "
                        "A third round rarely adds much and each round costs up to 3 model calls. After a few runs this suggestion uses your own results."}
    reached, suggested = 0, max(by)
    for rnd in sorted(by):
        reached += by[rnd]
        if reached / total >= 0.9:                     # the fewest rounds that produced nine in ten of the accepted rewrites
            suggested = rnd
            break
    share = ", ".join(f"round {r}: {by[r] / total:.0%}" for r in sorted(by))
    return {"suggested": suggested, "based_on": "history",
            "text": f"Suggested: {suggested}. In your {history['runs']} finished runs, {total} rewrites were accepted ({share}). "
                    f"{suggested} round(s) produced at least 90% of them; more rounds cost up to 3 calls each for little gain."}


def _layout_payload(result: dict, before: dict, saved: int | None) -> dict:
    """A designed layout as the API reports it (without the page preview, which needs the resume)."""
    check = result["check"]
    return {"format_run_id": saved, "source": result["source"], "style": result["style"].public(), "reasons": result["reasons"],
            "notes": result["notes"], "message": result["warning"], "attempts": result["attempts"], "before": before,
            "after": {k: check[k] for k in ("visual", "pages", "last_page_fill", "overall", "parseability", "findings")}}


def _agent_job(ai_run_id: int, a: Analysis, settings: dict, client: llm.GeminiClient, rescore) -> None:
    """One run of the whole loop: the rewriting agents, then the format agent, under one harness and one log."""
    def event(message: str, agent: str | None = None, round: int | None = None, level: str = "info") -> None:
        agent_log.log(LEVELS.get(level, logging.INFO), "run %d [%s%s] %s", ai_run_id, agent or "harness", f" r{round}" if round else "", message)
        try:
            db.add_ai_event(ai_run_id, message, agent, round, level)
        except Exception:                               # the log is a convenience; it must not stop the run
            agent_log.exception("run %d: could not store the event", ai_run_id)

    try:
        t0 = time.monotonic()
        event(f"Run started. Model calls go to {', '.join(sorted({settings[k] for k in settings if k.startswith('model_')}))}; "
              f"up to {settings['max_rounds']} rounds, target score {settings.get('target_score', 0):g}.")
        targets = {t.id: t for t in find_targets(a)}
        if hasattr(client, "on_retry"):
            client.on_retry = lambda message: event(message, "harness", level="warn")

        def score(texts: dict[str, str]) -> dict:
            edits = [ai_edit(ai_run_id, targets[k], v, "") for k, v in texts.items()]
            lines = apply_edits(a, edits, {e.id for e in edits})
            s = rescore(render_docx(lines, a.res.contact.get("name")))["scores"]
            return {"overall": float(s["overall"]["score"]), "jd_match": float(s["jd_match"]["score"])}

        with client:
            event("Step 1 of 2: rewriting the lines for the job.")
            result = optimise(a, data_bundle(), settings, client, score, lambda step: db.add_ai_step(ai_run_id, step), event)
            event("Step 2 of 2: designing the layout.")
            look = None
            try:
                lines = _plain_lines(a.report)
                designed = design_layout(a.report, _merged(lines), settings, client, _layout_verifier(lines, a.res.contact.get("name"), rescore), log=event)
                before = layout.audit(a.report)
                saved = db.save_format_run(None, a.report["inputs"]["resume_sha256"], designed, before["score"] if before["judged"] else None,
                                           settings["model_format"] if any(x["source"] == "agent" for x in designed["attempts"]) else None)
                look = _layout_payload(designed, before, saved)
            except Exception as exc:                    # the rewrites are still good without a layout
                agent_log.exception("run %d: layout step failed", ai_run_id)
                event(f"The layout step failed ({type(exc).__name__}); the rewrites are kept.", "harness", level="error")
        calls = sum(r["calls"] for r in result["rounds"]) + sum(1 for x in (look or {}).get("attempts", []) if x["source"] == "agent")
        event(f"Summary: {len(result['rounds'])} round(s), {calls} model call(s). {result['advice']}", "harness")
        event(f"Run finished in {time.monotonic() - t0:.1f} s.")          # logged before the run is marked done, so a reader sees the whole log
        db.finish_ai_run(ai_run_id, result, look)
    except llm.LLMError as exc:
        event(f"Run failed: {exc}", level="error")
        db.fail_ai_run(ai_run_id, str(exc))
    except Exception as exc:
        agent_log.exception("run %d crashed", ai_run_id)
        event(f"Run stopped on an internal error ({type(exc).__name__}).", level="error")
        db.fail_ai_run(ai_run_id, f"The agents stopped on an internal error ({type(exc).__name__}).")
        raise
    finally:
        AI_ACTIVE.discard(ai_run_id)
        AI_LOCK.release()


def create_app() -> FastAPI:
    app = FastAPI(title="Resume-Builder", version=__version__, docs_url=None, redoc_url=None, openapi_url=None)
    logs.setup()
    log.info("Server ready, version %s. Database %s, log file %s", __version__, db.db_path(), logs.log_path())

    @app.middleware("http")
    async def headers(request, call_next):
        t0 = time.monotonic()
        try:
            resp = await call_next(request)
        except Exception:
            log.exception("%s %s crashed", request.method, request.url.path)
            raise
        polling = request.method == "GET" and request.url.path.startswith("/api/ai/runs/")      # every 1.5 s while agents work
        if not polling or resp.status_code >= 400:
            log.log(logging.WARNING if resp.status_code >= 400 else logging.INFO, "%s %s -> %d in %d ms",
                    request.method, request.url.path, resp.status_code, (time.monotonic() - t0) * 1000)
        resp.headers["Cache-Control"] = "no-store"
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"     # responses are data, never pages
        return resp

    @app.get("/api/health")
    def health():
        return {"status": "ok", "tool_version": __version__}

    @app.get("/api/meta")
    def meta():
        cfg = _config("", "")
        return {"tool_version": __version__, "config_version": cfg.version, "regions": list(REGIONS),
                "strictness": list(STRICTNESS), "default_region": cfg.region, "default_strictness": cfg.strictness,
                "data_files": data_bundle().stamps, "notices": NOTICES, "today": date.today().isoformat()}

    @app.get("/api/rules")
    def rules(region: str = "", strictness: str = ""):
        return catalogue(_config(region, strictness))

    @app.post("/api/analyze")
    async def api_analyze(resume: UploadFile | None = File(None), resume_text: str = Form(""), jd_text: str = Form(""),
                          region: str = Form(""), strictness: str = Form(""), stage: str = Form("auto"),
                          as_of: str = Form(""), queries: str = Form(""), excluded_keywords: str = Form(""), save: str = Form("1")):
        data, name = await _resume_bytes(resume, resume_text)
        a = _run(data, name, jd_text, region, strictness, stage, as_of, queries, excluded_keywords)
        report = a.report
        report["proposals"] = [e.public() for e in propose_edits(a, data_bundle())] if a.res else []
        if a.res:
            report["view"] = view_of(_plain_lines(report), a.res.contact.get("name"), a.res.layout.get("source_latex"))
            report["visual"] = layout.audit(report)
            report["saved_run_id"] = _save(report) if save != "0" else None
        return JSONResponse(report)

    @app.post("/api/preview")
    async def api_preview(resume: UploadFile | None = File(None), resume_text: str = Form("")):
        """The resume as page items, LaTeX and text, plus its two JD-free scores. Nothing is saved."""
        data, name = await _resume_bytes(resume, resume_text)
        a = analyze(data, name, data=data_bundle(), cfg=_config("", ""), as_of=date.today())
        if a.res is None:
            raise HTTPException(422, a.report["fatal"]["message"])
        lines = [{"text": ln["text"], "role": ln["role"], "section": ln["section"], "status": "same"} for ln in a.report["parsed"]["lines"]]
        view = view_of(lines, a.res.contact.get("name"))
        return {"view": view, "is_latex": bool(a.res.layout.get("source_latex")), "summary": _summary(a.report),
                "words": a.report["parsed"]["derived"]["word_count"]}

    @app.post("/api/rewrite")
    async def api_rewrite(resume: UploadFile | None = File(None), resume_text: str = Form(""), jd_text: str = Form(""),
                          region: str = Form(""), strictness: str = Form(""), stage: str = Form("auto"),
                          as_of: str = Form(""), queries: str = Form(""), excluded_keywords: str = Form(""),
                          selected: str = Form("[]"), choices: str = Form("{}"), parent_run_id: str = Form(""),
                          ai_run_id: str = Form(""), style: str = Form("")):
        data, name = await _resume_bytes(resume, resume_text)
        a = _run(data, name, jd_text, region, strictness, stage, as_of, queries, excluded_keywords)
        if a.res is None:
            raise HTTPException(422, a.report["fatal"]["message"])
        edits = propose_edits(a, data_bundle())
        ai_edits = {}
        if ai_run_id.isdigit():
            ai_run = db.get_ai_run(int(ai_run_id))
            inp = a.report["inputs"]
            if ai_run is None or (ai_run["resume_sha256"], ai_run["jd_sha256"]) != (inp["resume_sha256"], inp["jd_sha256"]):
                raise HTTPException(409, "The AI suggestions belong to another resume or job description. Run the agents again.")
            ai_edits = _ai_edits(ai_run, a)
            edits += ai_edits.values()
        chosen = drop_superseded(edits, {str(x) for x in _json_list(selected, "selected")})
        try:
            picks = json.loads(choices or "{}")
        except json.JSONDecodeError:
            raise HTTPException(400, "choices must be a JSON object.")
        lines = apply_edits(a, edits, chosen, {str(k): str(v) for k, v in picks.items()} if isinstance(picks, dict) else {})
        stem = suggested_filename(a.res.contact.get("name"))
        look = _style_from(style, lines)
        docx_bytes = render_docx(lines, a.res.contact.get("name"), look)
        text = render_text(lines, look)
        after = _run(docx_bytes, stem + ".docx", jd_text, region, strictness, stage, as_of, queries, excluded_keywords)
        before_bad = {r["rule_id"] for r in a.report["rule_results"] if r["status"] in ("warn", "fail")}
        after_res = {r["rule_id"]: r for r in after.report.get("rule_results", [])}
        after_bad = {k for k, r in after_res.items() if r["status"] in ("warn", "fail")}
        titles = {r["rule_id"]: r["title"] for r in a.report["rule_results"]} | {k: r["title"] for k, r in after_res.items()}
        token = secrets.token_urlsafe(16)
        view = view_of(lines, a.res.contact.get("name"), style=look)
        DOWNLOADS[token] = {"docx": docx_bytes, "txt": text.encode("utf-8"), "tex": view["latex"].encode("utf-8"), "stem": stem}
        while len(DOWNLOADS) > 20:
            DOWNLOADS.popitem(last=False)
        after_report = after.report
        after_report["proposals"] = [e.public() for e in propose_edits(after, data_bundle())] if after.res else []
        picked = {str(k): str(v) for k, v in picks.items()} if isinstance(picks, dict) else {}
        changes = [{**e.public(), "after": picked.get(e.id, e.after)} for e in edits if e.id in chosen]
        saved = None
        if after.res:
            saved = _save(after.report, "update", parent_id=int(parent_run_id) if parent_run_id.isdigit() else None,
                          changes=changes, overall_before=a.report["scores"]["overall"]["score"])
            used = [t for t, e in ai_edits.items() if e.id in chosen]
            if saved and used:
                db.mark_ai_applied(int(ai_run_id), used, saved)
        return JSONResponse({
            "visual": layout.audit(after.report) if after.res else None,
            "applied": len(changes), "changes": changes, "saved_run_id": saved, "lines": lines, "text": text,
            "before": _summary(a.report), "after": _summary(after.report),
            "fixed": [{"rule_id": k, "title": titles[k]} for k in sorted(before_bad - after_bad)],
            "new_issues": [{"rule_id": k, "title": titles[k]} for k in sorted(after_bad - before_bad)],
            "remaining": len(after_bad), "filename": stem, "token": token, "view": view, "after_report": after_report})

    @app.get("/api/download/{token}/{fmt}")
    def download(token: str, fmt: str):
        item = DOWNLOADS.get(token)
        if not item or fmt not in MEDIA:
            raise HTTPException(404, "This export is no longer available. Apply the update again.")
        return Response(item[fmt], media_type=MEDIA[fmt],
                        headers={"Content-Disposition": f'attachment; filename="{item["stem"]}.{fmt}"'})

    @app.post("/api/search")
    async def api_search(resume: UploadFile | None = File(None), resume_text: str = Form(""), query: str = Form(...),
                         as_of: str = Form("")):
        data, name = await _resume_bytes(resume, resume_text)
        a = analyze(data, name, data=data_bundle(), cfg=_config("", ""), as_of=_as_of(as_of))
        if a.res is None:
            raise HTTPException(422, a.report["fatal"]["message"])
        return run_query(query, "user", ResumeIndex(a.res, data_bundle()), data_bundle())

    @app.get("/api/runs")
    def runs(limit: int = 200):
        return {"runs": db.list_runs(limit), "database": str(db.db_path())}

    @app.get("/api/runs/{run_id}")
    def run_detail(run_id: int):
        row = db.get_run(run_id)
        if row is None:
            raise HTTPException(404, "That run is not in the history.")
        return row

    @app.delete("/api/runs/{run_id}")
    def run_delete(run_id: int):
        if not db.delete_run(run_id):
            raise HTTPException(404, "That run is not in the history.")
        return {"deleted": run_id}

    @app.get("/api/db")
    def db_info():
        """The local SQLite file and its tables. Read-only."""
        path = db.db_path()
        found = db.tables()
        return {"path": str(path), "size_bytes": path.stat().st_size if path.exists() else 0, "tables": found}

    @app.get("/api/db/{table}")
    def db_table(table: str, limit: int = 50, offset: int = 0):
        page = db.table_rows(table, limit, offset)
        if page is None:
            raise HTTPException(404, "There is no table with that name.")
        return page

    @app.delete("/api/runs")
    def runs_clear():
        return {"deleted": db.clear_runs()}

    def ai_state() -> dict:
        _, source = llm.get_key()
        return {"settings": db.get_ai_settings(), "defaults": db.AI_DEFAULTS, "key_source": source,      # the key itself is never returned
                "rounds_advice": _rounds_suggestion(db.rounds_history())}

    @app.get("/api/ai/settings")
    def ai_settings():
        return ai_state()

    @app.put("/api/ai/settings")
    def ai_settings_save(body: AiSettings):
        db.save_ai_settings(body.model_dump())
        return ai_state()

    @app.put("/api/ai/key")
    def ai_key_save(body: ApiKey):
        try:
            llm.save_key(body.key.strip())
        except llm.LLMError as exc:
            raise HTTPException(500, str(exc))
        return ai_state()

    @app.delete("/api/ai/key")
    def ai_key_delete():
        try:
            llm.delete_key()
        except llm.LLMError as exc:
            raise HTTPException(500, str(exc))
        return ai_state()

    @app.get("/api/ai/models")
    def ai_models():
        """Lists the models the key can use, which also proves that the key works."""
        with _need_client() as client:
            try:
                return {"models": client.models()}
            except llm.LLMError as exc:
                raise HTTPException(502, str(exc))

    @app.post("/api/ai/optimize", status_code=202)
    async def ai_optimize(resume: UploadFile | None = File(None), resume_text: str = Form(""), jd_text: str = Form(""),
                          region: str = Form(""), strictness: str = Form(""), stage: str = Form("auto"), as_of: str = Form(""),
                          queries: str = Form(""), excluded_keywords: str = Form(""), parent_run_id: str = Form("")):
        """Start the agents in the background. Poll /api/ai/runs/{id} for progress and the result."""
        data, name = await _resume_bytes(resume, resume_text)
        if not jd_text.strip():
            raise HTTPException(400, "The agents need a job description to work towards.")
        client = _need_client()
        a = _run(data, name, jd_text, region, strictness, stage, as_of, queries, excluded_keywords)
        if a.res is None:
            raise HTTPException(422, a.report["fatal"]["message"])
        if not AI_LOCK.acquire(blocking=False):
            raise HTTPException(409, "The agents are already working on a resume. Wait for that run to finish.")
        try:
            settings, inp = db.get_ai_settings(), a.report["inputs"]
            run_id = db.start_ai_run(int(parent_run_id) if parent_run_id.isdigit() else None, inp["resume_sha256"], inp["jd_sha256"], settings)
            AI_ACTIVE.add(run_id)
            rescore = lambda docx: _run(docx, "resume.docx", jd_text, region, strictness, stage, as_of, queries, excluded_keywords).report
            threading.Thread(target=_agent_job, args=(run_id, a, settings, client, rescore), daemon=True).start()
        except BaseException:
            AI_LOCK.release()
            raise
        return {"ai_run_id": run_id}

    @app.post("/api/format")
    async def api_format(resume: UploadFile | None = File(None), resume_text: str = Form(""), jd_text: str = Form(""),
                         region: str = Form(""), strictness: str = Form(""), stage: str = Form("auto"), as_of: str = Form(""),
                         queries: str = Form(""), excluded_keywords: str = Form(""), parent_run_id: str = Form(""), use_ai: str = Form("0")):
        """Judge how the resume looks and design a better layout: by rules, and with the format agent when `use_ai` is 1.

        The answer's `style` goes back to /api/rewrite to build the files. No word of the resume is changed here.
        """
        data, name = await _resume_bytes(resume, resume_text)
        a = _run(data, name, jd_text, region, strictness, stage, as_of, queries, excluded_keywords)
        if a.res is None:
            raise HTTPException(422, a.report["fatal"]["message"])
        ai = use_ai == "1"
        client = _need_client() if ai else None
        if ai and not AI_LOCK.acquire(blocking=False):
            raise HTTPException(409, "The agents are already working on a resume. Wait for that run to finish.")
        try:
            settings = db.get_ai_settings()
            lines, person = _plain_lines(a.report), a.res.contact.get("name")
            rescore = lambda docx: _run(docx, "resume.docx", jd_text, region, strictness, stage, as_of, queries, excluded_keywords).report
            verify = _layout_verifier(lines, person, rescore)

            def work():
                say = lambda message, agent=None, round=None, level="info": agent_log.log(LEVELS.get(level, logging.INFO), "layout [%s] %s", agent or "harness", message)
                if client is None:
                    return design_layout(a.report, _merged(lines), settings, None, verify, log=say)
                with client:
                    # asked for by name, so the target score does not skip the agent here
                    return design_layout(a.report, _merged(lines), {**settings, "target_score": 0}, client, verify, log=say)

            result = await run_in_threadpool(work)
        finally:
            if ai:
                AI_LOCK.release()
        before = layout.audit(a.report)
        saved = None
        try:
            saved = db.save_format_run(int(parent_run_id) if parent_run_id.isdigit() else None, a.report["inputs"]["resume_sha256"], result,
                                       before["score"] if before["judged"] else None, settings["model_format"] if ai else None)
        except Exception:
            pass                                       # history is a convenience, as in _save
        return {**_layout_payload(result, before, saved), "view": view_of(lines, person, style=result["style"])}

    @app.get("/api/format/runs")
    def format_runs(limit: int = 100):
        return {"runs": db.list_format_runs(limit)}

    @app.get("/api/ai/runs/{ai_run_id}")
    def ai_run_detail(ai_run_id: int):
        alive = ai_run_id in AI_ACTIVE                 # read before the row, so a run finishing in between is not called interrupted
        row = db.get_ai_run(ai_run_id)
        if row is None:
            raise HTTPException(404, "That agent run is not in the history.")
        if row["status"] == "running" and not alive:
            db.fail_ai_run(ai_run_id, "The server was restarted while the agents were working.")
            row = db.get_ai_run(ai_run_id)
        return row

    @app.post("/api/ai/runs/{ai_run_id}/proposals")
    async def ai_proposals(ai_run_id: int, resume: UploadFile | None = File(None), resume_text: str = Form(""), jd_text: str = Form(""),
                           region: str = Form(""), strictness: str = Form(""), stage: str = Form("auto"), as_of: str = Form("")):
        """The accepted rewrites as tickable edits, positioned on the resume that is sent along."""
        row = db.get_ai_run(ai_run_id)
        if row is None:
            raise HTTPException(404, "That agent run is not in the history.")
        data, name = await _resume_bytes(resume, resume_text)
        a = _run(data, name, jd_text, region, strictness, stage, as_of, "", "")
        if a.res is None:
            return {"proposals": [], "layout": None}
        look = row.get("layout")
        if look:                                       # the stored style is validated again, then laid over the resume that was sent
            lines = _plain_lines(a.report)
            style = layout.validate_plan(look["style"], [ln["section"] for ln in lines])[0]
            look = {**look, "style": style.public(), "view": view_of(lines, a.res.contact.get("name"), style=style)}
        return {"proposals": [e.public() for e in _ai_edits(row, a).values()], "layout": look}

    @app.get("/")
    def root():
        return {"service": "resume-ats API", "tool_version": __version__, "docs": "/docs",
                "ui": "The interface is a separate React app: run `npm run dev` in frontend/."}

    return app


app = create_app()
