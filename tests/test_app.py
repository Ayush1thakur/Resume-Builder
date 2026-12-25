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
    home = client.get("/")                                            # API only: no pages are served
    assert home.status_code == 200 and home.json()["service"] == "resume-ats API"
    assert client.get("/index.html").status_code == 404 and client.get("/assets/x.js").status_code == 404
    assert client.post("/api/analyze", data={"jd_text": JD}).status_code in (400, 422)


# ----------------------------------------------------------------------------------------------- LaTeX

def test_latex_resume_is_read_like_any_other(env):
    rep = run(env, "resume_latex.tex")
    p = rep["parsed"]
    assert rep["fatal"] is None
    assert p["contact"]["name"] == "Meera Nair" and p["contact"]["emails"] == ["meera@meeranair.dev"]
    assert [(e["title"], e["company"], e["start"], e["end"], e["bullets"]) for e in p["experience"]] == [
        ("Software Engineer", "Fabrikam Systems Pvt Ltd", "Jun 2021", "Present", 3),
        ("Associate Engineer", "Tailspin Software Ltd", "Jul 2019", "May 2021", 2)]
    assert p["education"][0]["institution"] == "Anna University"
    text = "\n".join(ln["text"] for ln in p["lines"])
    assert "\\" not in text and "{" not in text                      # no markup leaks into what is scored
    assert "60% by adding PostgreSQL indexes & Redis caching, saving 12 hours" in text   # escapes and wrapped lines


def test_latex_converter_handles_moderncv():
    from resume_ats.latex import latex_to_text
    src = r"""\documentclass{moderncv}
\name{Ravi}{Kumar} \title{Data Engineer}
\phone[mobile]{+91 90000 11111} \email{ravi@ravikumar.dev} \social[linkedin]{ravikumar} % a comment
\begin{document}
\makecvtitle
\section{Experience}
\cventry{2020--2023}{Data Engineer}{Adatum Ltd}{Pune}{}{Built 5 pipelines.\newline Cut cost by 30\%.}
\cvitem{Languages}{Python, SQL}
\end{document}"""
    lines = latex_to_text(src).splitlines()
    assert lines[:5] == ["Ravi Kumar", "Data Engineer", "+91 90000 11111", "ravi@ravikumar.dev", "linkedin.com/in/ravikumar"]
    assert "EXPERIENCE" in lines and "Data Engineer | Adatum Ltd | Pune | 2020-2023" in lines
    assert "Cut cost by 30%." in lines and "Languages: Python, SQL" in lines and not any("comment" in x for x in lines)


def test_generated_latex_round_trips(client):
    from resume_ats.latex import latex_to_text
    files = {"resume": ("resume_weak.txt", (FIX / "resume_weak.txt").read_bytes(), "text/plain")}
    form = {"jd_text": JD, "as_of": "2026-12-25"}
    rep = client.post("/api/analyze", files=files, data=form).json()
    assert rep["view"]["latex"].startswith("\\documentclass") and rep["view"]["source_latex"] is None
    safe = [p["id"] for p in rep["proposals"] if p["selected"]]
    out = client.post("/api/rewrite", files=files, data={**form, "selected": json.dumps(safe)}).json()
    tex = client.get(f"/api/download/{out['token']}/tex")
    assert tex.status_code == 200 and tex.text == out["view"]["latex"]
    assert tex.text.count("\\begin{itemize}") == tex.text.count("\\end{itemize}") > 0
    assert tex.text.count("{") - tex.text.count("\\{") == tex.text.count("}") - tex.text.count("\\}")   # balanced braces
    assert "priya.sharma1998@yahoo.com" in tex.text and "\\href{mailto:" in tex.text

    back = client.post("/api/analyze", files={"resume": ("Priya_Sharma_Resume.tex", tex.text.encode())}, data=form).json()
    docx = client.post("/api/analyze", files={"resume": ("Priya_Sharma_Resume.docx", client.get(f"/api/download/{out['token']}/docx").content)}, data=form).json()
    same = lambda r: [(e["title"], e["company"], e["start"], e["end"], e["bullets"]) for e in r["parsed"]["experience"]]
    assert same(back) == same(docx) and len(same(back)) == 2         # the LaTeX says what the DOCX says
    assert back["scores"]["jd_match"]["score"] == docx["scores"]["jd_match"]["score"]


def test_escaping_special_characters():
    from resume_ats.latex import latex_to_text, render_latex
    items = [{"text": "A & B_C", "bullet": False, "role": "contact", "section": "contact"},
             {"text": "SKILLS", "bullet": False, "role": "heading", "section": "skills"},
             {"text": "Tools: C#, 100% {x} ~ ^ $5 \\n", "bullet": False, "role": "paragraph", "section": "skills"}]
    tex = render_latex(items, "A & B_C")
    assert r"A \& B\_C" in tex and r"C\#, 100\% \{x\}" in tex and r"\$5 \textbackslash{}n" in tex
    assert "Tools: C#, 100% {x} ~ ^ $5 \\n" in latex_to_text(tex)


# ----------------------------------------------------------------------------------------- run history

def test_runs_are_saved_and_listed(client):
    client.delete("/api/runs")
    files = {"resume": ("resume_weak.txt", (FIX / "resume_weak.txt").read_bytes(), "text/plain")}
    form = {"jd_text": JD, "as_of": "2026-12-25"}
    rep = client.post("/api/analyze", files=files, data=form).json()
    assert client.post("/api/analyze", files=files, data={**form, "save": "0"}).json()["saved_run_id"] is None
    safe = [p["id"] for p in rep["proposals"] if p["selected"]]
    out = client.post("/api/rewrite", files=files, data={**form, "selected": json.dumps(safe), "parent_run_id": str(rep["saved_run_id"])}).json()

    runs = client.get("/api/runs").json()["runs"]
    assert [r["kind"] for r in runs] == ["update", "analysis"]                # newest first; the unsaved run is absent
    first, update = runs[1], runs[0]
    assert first["id"] == rep["saved_run_id"] and first["overall"] == float(rep["scores"]["overall"]["score"])
    assert first["candidate_name"] == "Priya Sharma" and first["jd_title"] == "Senior Backend Engineer" and first["grade"] == "C"
    assert update["parent_id"] == first["id"] and update["changes_applied"] == len(safe) == out["applied"]
    assert update["overall_before"] == first["overall"] and update["overall"] == float(out["after"]["overall"]["score"])

    detail = client.get(f"/api/runs/{update['id']}").json()
    assert len(detail["changes"]) == len(safe)
    assert {"rule_id": "WORD-01", "before_text": "Responsible for developing", "after_text": "Developed"}.items() <= \
        next(c for c in detail["changes"] if c["before_text"] == "Responsible for developing").items()
    kws = {k["keyword"]: k["status"] for k in client.get(f"/api/runs/{first['id']}").json()["keywords"]}
    assert kws == {k["term"]: k["status"] for k in rep["keyword_table"]}

    assert client.delete(f"/api/runs/{first['id']}").status_code == 200
    assert client.get(f"/api/runs/{first['id']}").status_code == 404
    assert client.get(f"/api/runs/{update['id']}").json()["parent_id"] is None   # the update survives its parent
    assert client.delete("/api/runs").json() == {"deleted": 1}
    assert client.get("/api/runs").json()["runs"] == []


def test_applied_changes_are_marked_for_display(client):
    files = {"resume": ("resume_weak.txt", (FIX / "resume_weak.txt").read_bytes(), "text/plain")}
    form = {"jd_text": JD, "as_of": "2026-12-25", "save": "0"}
    rep = client.post("/api/analyze", files=files, data=form).json()
    assert {it["status"] for it in rep["view"]["items"]} == {"same"}
    one = next(p for p in rep["proposals"] if p["before"] == "Responsible for developing")
    add = next(p for p in rep["proposals"] if p["kind"] == "add_skill")
    out = client.post("/api/rewrite", files=files, data={**form, "selected": json.dumps([one["id"], add["id"]])}).json()
    assert out["applied"] == 2 and {c["id"] for c in out["changes"]} == {one["id"], add["id"]}
    changed = [it for it in out["view"]["items"] if it["status"] != "same"]
    bullet = next(it for it in changed if it["text"].startswith("Developed REST APIs"))
    assert bullet["before"].startswith("Responsible for developing REST APIs") and bullet["notes"]
    assert any(add["after"] in it["text"] and add["after"] not in it["before"] for it in changed)
    assert len(changed) == 2                                                   # only the lines the two edits touched
    assert "Responsible for" not in out["view"]["latex"] and add["after"] in out["view"]["latex"]   # and the files carry no markers
    assert "status" not in out["view"]["latex"] and "Developed REST APIs" in out["view"]["text"]


def test_preview_converts_latex_without_saving(client):
    client.delete("/api/runs")
    r = client.post("/api/preview", data={"resume_text": (FIX / "resume_latex.tex").read_text(encoding="utf-8")}).json()
    assert r["is_latex"] and r["view"]["name"] == "Meera Nair" and r["view"]["latex"].startswith("\\documentclass")
    assert float(r["summary"]["overall"]["score"]) > 80 and r["summary"]["jd_match"] is None
    plain = client.post("/api/preview", data={"resume_text": (FIX / "resume_weak.txt").read_text(encoding="utf-8")}).json()
    assert not plain["is_latex"] and "\\section*{" in plain["view"]["latex"]     # plain text in, LaTeX out
    assert client.post("/api/preview", data={"resume_text": "  "}).status_code == 400
    assert client.get("/api/runs").json()["runs"] == []


def test_database_browser_lists_tables_and_pages_rows_read_only(client):
    client.post("/api/analyze", files={"resume": ("resume_weak.txt", (FIX / "resume_weak.txt").read_bytes())}, data={"jd_text": ""})
    info = client.get("/api/db").json()
    names = {t["name"]: t for t in info["tables"]}
    assert {"runs", "run_changes", "run_keywords", "ai_settings", "ai_runs", "format_runs"} <= set(names)
    assert names["runs"]["rows"] >= 1 and "overall" in names["runs"]["columns"] and info["size_bytes"] > 0
    page = client.get("/api/db/runs", params={"limit": 1}).json()
    assert page["columns"] == names["runs"]["columns"] and len(page["rows"]) == 1 and page["total"] == names["runs"]["rows"]
    assert client.get("/api/db/runs", params={"offset": 10 ** 6}).json()["rows"] == []
    for bad in ("nope", "sqlite_master", 'runs"; DROP TABLE runs; --', "runs WHERE 1=1"):
        assert client.get(f"/api/db/{bad}").status_code == 404
    assert client.get("/api/db").json()["tables"] == info["tables"]                    # nothing was changed
    assert client.post("/api/db/runs").status_code == 405
