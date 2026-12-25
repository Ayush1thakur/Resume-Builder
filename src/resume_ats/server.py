"""Local web server. Binds to 127.0.0.1, keeps nothing on disk and makes no outbound requests."""
from __future__ import annotations

import json
import secrets
from collections import OrderedDict
from datetime import date
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from . import __version__
from .config import REGIONS, STRICTNESS, load_config
from .datafiles import load_data
from .match import ResumeIndex, run_query
from .pipeline import NOTICES, Analysis, analyze
from .rewrite import apply_edits, propose_edits, render_docx, render_text, suggested_filename, view_of
from .rules.base import catalogue

ROOT = Path(__file__).resolve().parents[2]
MEDIA = {"docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
         "txt": "text/plain; charset=utf-8", "tex": "application/x-tex; charset=utf-8"}
NOT_BUILT = ("<!doctype html><meta charset=utf-8><title>Resume ATS Checker</title><body style='font:16px system-ui;margin:48px'>"
             "<h1>The interface has not been built yet</h1><p>Run these once, then restart the server:</p>"
             "<pre>cd frontend\nnpm install\nnpm run build</pre><p>The API is running at <code>/api</code>.</p>")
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


def create_app() -> FastAPI:
    app = FastAPI(title="Resume-Builder", version=__version__, docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def headers(request, call_next):
        resp = await call_next(request)
        resp.headers["Cache-Control"] = "no-store"
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["Content-Security-Policy"] = ("default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-src 'self' blob:; "
                                                   "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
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
                          as_of: str = Form(""), queries: str = Form(""), excluded_keywords: str = Form("")):
        data, name = await _resume_bytes(resume, resume_text)
        a = _run(data, name, jd_text, region, strictness, stage, as_of, queries, excluded_keywords)
        report = a.report
        report["proposals"] = [e.public() for e in propose_edits(a, data_bundle())] if a.res else []
        if a.res:
            lines = [{"text": ln["text"], "role": ln["role"], "section": ln["section"], "status": "same"} for ln in report["parsed"]["lines"]]
            report["view"] = view_of(lines, a.res.contact.get("name"), a.res.layout.get("source_latex"))
        return JSONResponse(report)

    @app.post("/api/rewrite")
    async def api_rewrite(resume: UploadFile | None = File(None), resume_text: str = Form(""), jd_text: str = Form(""),
                          region: str = Form(""), strictness: str = Form(""), stage: str = Form("auto"),
                          as_of: str = Form(""), queries: str = Form(""), excluded_keywords: str = Form(""),
                          selected: str = Form("[]"), choices: str = Form("{}")):
        data, name = await _resume_bytes(resume, resume_text)
        a = _run(data, name, jd_text, region, strictness, stage, as_of, queries, excluded_keywords)
        if a.res is None:
            raise HTTPException(422, a.report["fatal"]["message"])
        edits = propose_edits(a, data_bundle())
        chosen = {str(x) for x in _json_list(selected, "selected")}
        try:
            picks = json.loads(choices or "{}")
        except json.JSONDecodeError:
            raise HTTPException(400, "choices must be a JSON object.")
        lines = apply_edits(a, edits, chosen, {str(k): str(v) for k, v in picks.items()} if isinstance(picks, dict) else {})
        stem = suggested_filename(a.res.contact.get("name"))
        docx_bytes = render_docx(lines, a.res.contact.get("name"))
        text = render_text(lines)
        after = _run(docx_bytes, stem + ".docx", jd_text, region, strictness, stage, as_of, queries, excluded_keywords)
        before_bad = {r["rule_id"] for r in a.report["rule_results"] if r["status"] in ("warn", "fail")}
        after_res = {r["rule_id"]: r for r in after.report.get("rule_results", [])}
        after_bad = {k for k, r in after_res.items() if r["status"] in ("warn", "fail")}
        titles = {r["rule_id"]: r["title"] for r in a.report["rule_results"]} | {k: r["title"] for k, r in after_res.items()}
        token = secrets.token_urlsafe(16)
        view = view_of(lines, a.res.contact.get("name"))
        DOWNLOADS[token] = {"docx": docx_bytes, "txt": text.encode("utf-8"), "tex": view["latex"].encode("utf-8"), "stem": stem}
        while len(DOWNLOADS) > 20:
            DOWNLOADS.popitem(last=False)
        after_report = after.report
        after_report["proposals"] = [e.public() for e in propose_edits(after, data_bundle())] if after.res else []
        return JSONResponse({
            "applied": sum(1 for e in edits if e.id in chosen), "lines": lines, "text": text,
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

    web = ROOT / "frontend" / "dist"          # the built React app; `npm run build` in frontend/ creates it

    @app.get("/")
    def index():
        if (web / "index.html").is_file():
            return FileResponse(web / "index.html")
        return Response(NOT_BUILT, media_type="text/html", status_code=503)

    if web.is_dir():
        app.mount("/", StaticFiles(directory=web), name="web")
    return app


app = create_app()
