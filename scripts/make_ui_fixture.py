"""Write frontend/src/test/sample.json: real API responses for the synthetic fixtures, used by the UI test."""
import json
from pathlib import Path

import os
import tempfile

os.environ["ATS_DB"] = os.path.join(tempfile.mkdtemp(prefix="ats-fixture-"), "ats.db")      # never the real history

from fastapi.testclient import TestClient  # noqa: E402

from resume_ats.server import app  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures"

if __name__ == "__main__":
    c = TestClient(app)
    resume = (FIX / "resume_weak.txt").read_bytes()
    form = {"jd_text": (FIX / "jd_backend.txt").read_text(encoding="utf-8"), "as_of": "2026-12-25"}
    files = {"resume": ("resume_weak.txt", resume, "text/plain")}
    analyze = c.post("/api/analyze", files=files, data=form).json()
    for r in (analyze,):
        r["saved_run_id"] = 1
    picked = [p["id"] for p in analyze["proposals"] if p["selected"]]
    out = {
        "meta": c.get("/api/meta").json(),
        "analyze": analyze,
        "analyze_no_jd": c.post("/api/analyze", files=files, data={"as_of": "2026-12-25"}).json(),
        "rewrite": c.post("/api/rewrite", files=files, data={**form, "selected": json.dumps(picked)}).json(),
        "search": c.post("/api/search", data={"resume_text": resume.decode(), "query": "python AND (django OR flask)"}).json(),
    }
    out["preview"] = c.post("/api/preview", data={"resume_text": (FIX / "resume_latex.tex").read_text(encoding="utf-8")}).json()
    out["runs"] = c.get("/api/runs").json()
    out["run_detail"] = c.get(f"/api/runs/{out['runs']['runs'][0]['id']}").json()
    out["runs"]["database"] = "output/ats.db"
    out["rewrite"].pop("after_report", None)      # large, and the UI does not read it
    target = ROOT / "frontend" / "src" / "test" / "sample.json"
    target.write_text(json.dumps(out, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    print("Wrote", target, target.stat().st_size // 1024, "KB")
