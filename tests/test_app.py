"""End-to-end tests over the synthetic fixtures: scoring, matching, the updater and the local API."""
import io
import json
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from resume_ats.config import load_config
from resume_ats.datafiles import load_data
from resume_ats.pipeline import analyze
from resume_ats.server import app

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures"
AS_OF = date(2026, 12, 25)
JD = (FIX / "jd_backend.txt").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def env():
    return load_data(ROOT / "data"), load_config(ROOT / "config" / "scoring.yaml")


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


def run(env, name, jd=JD):
    data, cfg = env
    return analyze((FIX / name).read_bytes(), name, data=data, cfg=cfg, as_of=AS_OF, jd_text=jd).report


def by_id(rep):
    return {r["rule_id"]: r for r in rep["rule_results"]}


def test_no_rule_crashes(env):
    for name in ("resume_weak.txt", "Arjun_Mehta_Resume.pdf", "two_column.pdf", "hidden_text.pdf"):
        rep = run(env, name)
        assert rep["fatal"] is None
        assert not [r["rule_id"] for r in rep["rule_results"] if r["status"] == "error"]
        for k in ("parseability", "quality", "jd_match", "overall"):
            assert 0 <= float(rep["scores"][k]["score"]) <= 100


def test_same_input_same_report(env):
    a, b = run(env, "resume_weak.txt"), run(env, "resume_weak.txt")
    a.pop("run_id", None), b.pop("run_id", None)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def test_overall_formula(env):
    s = run(env, "resume_weak.txt")["scores"]
    want = 0.30 * float(s["parseability"]["score"]) + 0.20 * float(s["quality"]["score"]) + 0.50 * float(s["jd_match"]["score"])
    assert abs(float(s["overall"]["score"]) - want) <= 0.11
    s = run(env, "resume_weak.txt", jd="")["scores"]
    assert s["jd_match"] is None
    want = 0.60 * float(s["parseability"]["score"]) + 0.40 * float(s["quality"]["score"])
    assert abs(float(s["overall"]["score"]) - want) <= 0.11


def test_strong_pdf_beats_weak_resume(env):
    strong, weak = run(env, "Arjun_Mehta_Resume.pdf"), run(env, "resume_weak.txt")
    assert float(strong["scores"]["quality"]["score"]) > float(weak["scores"]["quality"]["score"]) + 20
    assert strong["parsed"]["contact"]["name"] == "Arjun Mehta"
    assert [e["company"] for e in strong["parsed"]["experience"]] == ["Northwind Technologies Pvt Ltd", "Contoso Solutions Ltd"]
    assert strong["coverage"]["grade"] in ("A", "B")


def test_two_columns_detected(env):
    assert by_id(run(env, "two_column.pdf"))["LAY-01"]["status"] == "fail"
    assert by_id(run(env, "Arjun_Mehta_Resume.pdf"))["LAY-01"]["status"] == "pass"


def test_hidden_text_caps_the_score(env):
    rep = run(env, "hidden_text.pdf")
    assert by_id(rep)["STUFF-01"]["status"] == "fail"
    assert float(rep["scores"]["overall"]["score"]) <= 50
    assert rep["scores"]["overall"]["ceilings_applied"]


def test_keywords_and_suggestions(env):
    rep = run(env, "resume_weak.txt")
    table = {k["canonical"]: k for k in rep["keyword_table"]}
    assert table["Python"]["status"] == "exact"
    assert table["AWS"]["status"] != "missing"            # "AWS EC2" on the resume is evidence of AWS
    missing = {k["canonical"] for k in rep["suggestions"]["missing_required"]}
    assert missing and all(table[m]["status"] == "missing" for m in missing)
    assert rep["search"]["queries"]


def test_unreadable_file_is_reported(env):
    data, cfg = env
    rep = analyze(b"\x00\x01\x02 not a document", "x.bin", data=data, cfg=cfg, as_of=AS_OF).report
    assert rep["fatal"]


def test_api_analyze_rewrite_download(client):
    files = {"resume": ("resume_weak.txt", (FIX / "resume_weak.txt").read_bytes(), "text/plain")}
    form = {"jd_text": JD, "as_of": "2026-12-25"}
    rep = client.post("/api/analyze", files=files, data=form).json()
    safe = [p["id"] for p in rep["proposals"] if p["selected"]]
    assert safe
    assert all(not p["selected"] for p in rep["proposals"] if p["needs_confirmation"])   # never add a claim by default

    r = client.post("/api/rewrite", files=files, data={**form, "selected": json.dumps(safe)})
    assert r.status_code == 200
    out = r.json()
    assert float(out["after"]["overall"]["score"]) > float(out["before"]["overall"]["score"])
    assert "Responsible for" not in out["text"]
    added = {p["after"] for p in rep["proposals"] if p["kind"] == "add_skill"}
    before_text = (FIX / "resume_weak.txt").read_text(encoding="utf-8")
    assert not [s for s in added if s in out["text"] and s not in before_text]            # unticked skills are not added

    for fmt, magic in (("docx", b"PK"), ("txt", None)):
        d = client.get(f"/api/download/{out['token']}/{fmt}")
        assert d.status_code == 200 and (magic is None or d.content.startswith(magic))

    import docx                                              # the generated DOCX must read back cleanly
    doc = client.get(f"/api/download/{out['token']}/docx").content
    assert "Priya Sharma" in "\n".join(p.text for p in docx.Document(io.BytesIO(doc)).paragraphs)
    again = client.post("/api/analyze", files={"resume": ("Priya_Sharma_Resume.docx", doc)}, data=form).json()
    assert again["fatal"] is None and len(again["parsed"]["experience"]) == 2


def test_api_search_and_pages(client):
    text = (FIX / "resume_weak.txt").read_text(encoding="utf-8")
    hit = client.post("/api/search", data={"resume_text": text, "query": "python AND (django OR flask)"}).json()
    assert hit["result"]["literal"] is True
    miss = client.post("/api/search", data={"resume_text": text, "query": "python AND cobol"}).json()
    assert miss["result"]["literal"] is False
    bad = client.post("/api/search", data={"resume_text": text, "query": "python AND (django"}).json()
    assert bad["parse_error"]
    assert client.get("/").status_code == 200 and "app.js" in client.get("/").text
    assert client.get("/app.js").status_code == 200
    assert client.post("/api/analyze", data={"jd_text": JD}).status_code in (400, 422)
