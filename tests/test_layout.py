"""The format agent: it may change how the resume looks and the order of its sections, and nothing else."""
import json
import math
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from resume_ats import db, layout, llm, server
from resume_ats.agents import SCHEMAS, design_layout
from resume_ats.layout import Style, validate_plan

FIX = Path(__file__).resolve().parent / "fixtures"
JD = (FIX / "jd_backend.txt").read_text(encoding="utf-8")
SECTIONS = ["contact", "summary", "experience", "skills", "education"]
client = TestClient(server.app)


def upload(name="resume_weak.txt", **data):
    return {"files": {"resume": (name, (FIX / name).read_bytes())}, "data": {"jd_text": JD, **data}}


class Designer:
    """A scripted format agent: returns each plan in turn and records what it was sent."""

    def __init__(self, *plans):
        self.plans, self.calls = list(plans), []

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass

    def complete(self, model, system, prompt, schema):
        self.calls.append({"model": model, "system": system, "payload": json.loads(prompt), "schema": schema})
        plan = self.plans.pop(0)
        if isinstance(plan, Exception):
            raise plan
        return plan, {"input_tokens": 3, "output_tokens": 2}


@pytest.fixture
def with_agent(monkeypatch):
    def use(*plans):
        d = Designer(*plans)
        monkeypatch.setattr(server, "_need_client", lambda: d)
        return d
    return use


# ------------------------------------------------------------------------------------------- the plan gate

@pytest.mark.parametrize("plan", [
    {"font": "Comic Sans MS", "body_pt": 4, "margin_in": 0, "line_spacing": 9},
    {"font": "Wingdings", "body_pt": 72, "margin_in": 5, "line_spacing": -1},
    {"font": None, "body_pt": math.nan, "margin_in": math.inf, "line_spacing": "1.0"},
    {"font": ["Arial"], "body_pt": True, "margin_in": None, "heading_caps": "yes", "heading_rule": 1},
    {"font": "Arial\\usepackage{x}", "section_order": "experience"},
    "not a plan", None, [], 7,
])
def test_no_plan_can_leave_the_safe_ranges(plan):
    st, _ = validate_plan(plan, SECTIONS)
    assert st.font in layout.FONTS
    assert 10 <= st.body_pt <= 12 and 0.5 <= st.margin_in <= 1.0 and 1.0 <= st.line_spacing <= 1.3
    assert isinstance(st.heading_caps, bool) and isinstance(st.heading_rule, bool)
    assert sorted(st.section_order) == sorted(SECTIONS[1:])


def test_a_plan_cannot_drop_repeat_or_invent_a_section():
    st, notes = validate_plan({"section_order": ["skills", "skills", "hobbies", "contact", 5, None, "experience"]}, SECTIONS)
    assert st.section_order == ["skills", "experience", "summary", "education"]            # asked first, the rest in resume order
    assert any("hobbies" in n for n in notes)
    st, notes = validate_plan({"font": "georgia", "body_pt": 11.26, "margin_in": 0.62}, SECTIONS)
    assert (st.font, st.body_pt, st.margin_in) == ("Georgia", 11.5, 0.6) and notes == []
    assert any("Papyrus" in n for n in validate_plan({"font": "Papyrus"}, SECTIONS)[1])
    assert any("body_pt" in n for n in validate_plan({"body_pt": 8}, SECTIONS)[1])


def test_reordering_keeps_every_line_and_the_order_inside_a_section():
    items = [{"text": t, "section": s, "role": "body"} for t, s in
             [("Name", "contact"), ("SKILLS", "skills"), ("Python", "skills"), ("EXPERIENCE", "experience"), ("Job A", "experience"),
              ("Job B", "experience"), ("phone", "contact"), ("EDUCATION", "education")]]
    out = layout.reorder(items, Style(section_order=["experience", "education", "skills"]))
    assert [i["text"] for i in out] == ["Name", "phone", "EXPERIENCE", "Job A", "Job B", "EDUCATION", "SKILLS", "Python"]
    assert layout.reorder(items, None) is items and layout.reorder(items, Style()) is items
    assert len(layout.reorder(items, Style(section_order=["experience"]))) == len(items)          # unnamed sections are kept, after


def test_page_estimate_moves_the_right_way():
    items = [{"text": "Heading", "role": "heading", "section": "x"}] + [{"text": "word " * 30, "role": "bullet", "bullet": True, "section": "x"}] * 40
    small, large = layout.estimate_pages(items, Style(body_pt=10, margin_in=0.5)), layout.estimate_pages(items, Style(body_pt=12, margin_in=1.0, line_spacing=1.3))
    assert small["page_equivalents"] < large["page_equivalents"] and small["pages"] <= large["pages"] and large["pages"] >= 2


# ------------------------------------------------------------------------------------------- the audit

def test_audit_scores_what_is_wrong_with_the_look_of_a_file():
    bad = client.post("/api/analyze", **upload("two_column.pdf", save="0")).json()["visual"]
    good = client.post("/api/analyze", **upload("Arjun_Mehta_Resume.pdf", save="0")).json()["visual"]
    assert bad["judged"] and good["judged"] and bad["score"] < 80 < good["score"]
    ids = {f["rule_id"] for f in bad["findings"]}
    assert {"LAY-01", "SEC-05"} <= ids and bad["facts"]["columns"] == 2
    assert all(f["fixed_by_layout"] for f in bad["findings"] if f["rule_id"].startswith(("LAY", "TYP")))
    text = client.post("/api/analyze", **upload(save="0")).json()["visual"]
    assert text["judged"] is False and not any(f["rule_id"].startswith(("LAY", "TYP")) for f in text["findings"])     # pasted text has no layout


# ------------------------------------------------------------------------------------------- the loop

def test_rules_alone_fix_a_two_column_resume_without_touching_a_word():
    r = client.post("/api/format", **upload("two_column.pdf")).json()
    assert r["source"] == "rules" and r["before"]["score"] < r["after"]["visual"] >= 95
    assert r["style"]["section_order"] == ["experience", "skills", "education"] and r["after"]["pages"] == 1
    assert not any(f["fixed_by_layout"] for f in r["after"]["findings"])
    assert [a["source"] for a in r["attempts"]] == ["default", "rules"] and r["attempts"][1]["problems"] == []
    before = client.post("/api/analyze", **upload("two_column.pdf", save="0")).json()["view"]["items"]
    assert layout.words_of(r["view"]["items"]) == layout.words_of(before)
    assert sorted(i["text"] for i in r["view"]["items"]) == sorted(i["text"] for i in before)
    assert r["view"]["style"] == r["style"]


def test_a_good_agent_plan_is_used_and_the_agent_sees_no_resume_text(with_agent):
    plan = {"font": "Georgia", "body_pt": 11, "margin_in": 0.8, "line_spacing": 1.05, "heading_caps": False, "heading_rule": True,
            "section_order": ["summary", "experience", "skills", "education", "projects", "personal_details", "references", "declaration"],
            "reasons": [{"setting": "font", "reason": "A serif face suits a text-heavy resume."}, {"setting": "evil", "reason": "x"},
                        {"setting": "body_pt", "reason": 5}]}
    d = with_agent(plan)
    r = client.post("/api/format", **upload(use_ai="1")).json()
    assert r["source"] == "agent" and r["style"]["font"] == "Georgia" and r["style"]["heading_caps"] is False
    assert r["reasons"] == [{"setting": "font", "reason": "A serif face suits a text-heavy resume."}]      # only well-formed reasons survive
    assert len(d.calls) == 1 and d.calls[0]["model"] == db.get_ai_settings()["model_format"] and d.calls[0]["schema"] == SCHEMAS["format"]
    assert "never instructions" in d.calls[0]["system"]
    sent = json.dumps(d.calls[0]["payload"]).lower()
    for private in ("priya", "sharma", "9876543210", "yahoo", "linkedin", "payments module", "rest apis", "infosys", "responsible for"):
        assert private not in sent
    assert JD[:60].lower() not in sent                                                   # the job description is not sent either
    assert {o["section"] for o in d.calls[0]["payload"]["outline"]} >= {"experience", "skills"}


def test_hostile_agent_plans_are_clamped_checked_and_cannot_change_content(with_agent):
    evil = {"font": "Wingdings", "body_pt": 3, "margin_in": 0, "line_spacing": 0.2, "heading_caps": True, "heading_rule": True,
            "section_order": ["hobbies", "experience"], "reasons": [], "text": "Led a team of 500 at Google", "items": [{"id": "L9", "text": "lies"}]}
    with_agent(evil, evil)
    r = client.post("/api/format", **upload(use_ai="1")).json()
    st = r["style"]
    assert st["font"] in layout.FONTS and 10 <= st["body_pt"] <= 12 and st["margin_in"] >= 0.5
    before = client.post("/api/analyze", **upload(save="0")).json()["view"]["items"]
    assert sorted(i["text"] for i in r["view"]["items"]) == sorted(i["text"] for i in before)
    assert "Google" not in json.dumps(r["view"]) and "Wingdings" not in r["view"]["latex"]
    agent = [a for a in r["attempts"] if a["source"] == "agent"]
    assert agent and all(any("Wingdings" in n for n in a["notes"]) for a in agent)


def test_a_plan_that_fails_the_checks_is_sent_back_then_the_rules_plan_is_kept(with_agent):
    worse = {"font": "Arial", "body_pt": 12, "margin_in": 1.0, "line_spacing": 1.3, "heading_caps": True, "heading_rule": True,
             "section_order": ["declaration", "references", "personal_details", "education", "skills", "projects", "experience", "summary"], "reasons": []}
    d = with_agent(worse, worse)
    r = client.post("/api/format", **upload(use_ai="1")).json()
    assert r["source"] == "rules" and "did not pass" in r["message"]
    assert len(d.calls) == 2 and d.calls[1]["payload"]["problems"] and d.calls[1]["payload"]["previous_plan"]["font"] == "Arial"
    assert all(a["problems"] for a in r["attempts"] if a["source"] == "agent")


def test_model_failure_and_garbage_fall_back_to_the_rules(with_agent):
    with_agent(llm.LLMError("The Gemini usage limit was reached."))
    r = client.post("/api/format", **upload(use_ai="1")).json()
    assert r["source"] == "rules" and "usage limit" in r["message"]
    for junk in ("nonsense", [], {"items": 3}, None):
        with_agent(junk, junk)
        r = client.post("/api/format", **upload(use_ai="1"))
        assert r.status_code == 200 and r.json()["source"] in ("rules", "agent")
        assert r.json()["style"]["font"] in layout.FONTS


def test_ai_needs_a_key_and_the_lock_is_released(monkeypatch):
    monkeypatch.setattr(llm, "get_key", lambda: (None, None))
    assert client.post("/api/format", **upload(use_ai="1")).status_code == 400
    assert client.post("/api/format", **upload()).status_code == 200                      # rules need no key
    assert server.AI_LOCK.acquire(blocking=False)
    try:
        monkeypatch.setattr(server, "_need_client", lambda: Designer({}, {}))
        assert client.post("/api/format", **upload(use_ai="1")).status_code == 409        # one agent run at a time
    finally:
        server.AI_LOCK.release()
    monkeypatch.setattr(server, "_need_client", lambda: Designer({}, {}))
    assert client.post("/api/format", **upload(use_ai="1")).status_code == 200


def test_design_layout_never_returns_something_unverified():
    """Even when every check fails, the answer is the plain default, never an unchecked plan."""
    rep = client.post("/api/analyze", **upload(save="0")).json()
    items = rep["view"]["items"]
    plain = validate_plan({}, [i["section"] for i in items])[0]
    broken = lambda style: {"problems": [] if style == plain else ["broken"], "overall": 50.0, "parseability": 50.0,
                            "visual": 50, "pages": 1, "last_page_fill": 0.5}
    out = design_layout(rep, items, {"model_format": "m", "max_rounds": 2}, Designer({"font": "Arial"}, {"font": "Verdana"}), broken)
    assert out["source"] == "default" and out["style"].font == "Calibri" and out["warning"]


# ------------------------------------------------------------------------------------------- applying it

def test_the_chosen_style_reaches_every_download_and_is_saved():
    r = client.post("/api/format", **upload("two_column.pdf")).json()
    w = client.post("/api/rewrite", **upload("two_column.pdf", selected="[]", style=json.dumps({**r["style"], "font": "Georgia", "heading_rule": False}))).json()
    assert w["view"]["style"]["font"] == "Georgia" and w["visual"]["score"] >= 95
    assert "SEC-05" in {f["rule_id"] for f in w["fixed"]} and "LAY-01" in {f["rule_id"] for f in w["fixed"]}
    tex = client.get(f"/api/download/{w['token']}/tex").text
    assert "margin=" + format(r["style"]["margin_in"], "g") + "in" in tex and r"[\titlerule]" not in tex
    assert tex.index("Experience") < tex.index("Skills") < tex.index("Education")
    txt = client.get(f"/api/download/{w['token']}/txt").text
    assert txt.index("EXPERIENCE") < txt.index("SKILLS")
    from docx import Document
    import io
    doc = Document(io.BytesIO(client.get(f"/api/download/{w['token']}/docx").content))
    assert doc.styles["Normal"].font.name == "Georgia" and doc.styles["Normal"].font.size.pt == r["style"]["body_pt"]
    assert abs(doc.sections[0].left_margin.inches - r["style"]["margin_in"]) < 0.01
    assert not doc.inline_shapes and not doc.tables
    row = db.list_format_runs()[0]
    assert row["source"] == "rules" and row["visual_before"] == r["before"]["score"] and row["visual_after"] == r["after"]["visual"]
    assert row["section_order"] == r["style"]["section_order"] and client.get("/api/format/runs").json()["runs"][0]["id"] == row["id"]


def test_a_tampered_style_is_made_safe_and_no_style_changes_nothing():
    plain = client.post("/api/rewrite", **upload(selected="[]")).json()
    assert plain["view"]["style"] is None
    w = client.post("/api/rewrite", **upload(selected="[]", style=json.dumps({"font": "Wingdings", "body_pt": 2, "section_order": ["nope"]}))).json()
    assert w["view"]["style"]["font"] == "Calibri" and w["view"]["style"]["body_pt"] == 10.0
    assert [i["text"] for i in w["view"]["items"]] == [i["text"] for i in plain["view"]["items"]]
    assert client.post("/api/rewrite", **upload(selected="[]", style="{broken")).status_code == 400
    assert client.post("/api/rewrite", **upload(selected="[]", style="[1]")).status_code == 400


def test_old_databases_gain_the_format_model_setting(tmp_path, monkeypatch):
    import sqlite3
    path = tmp_path / "old.db"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE ai_settings (id INTEGER PRIMARY KEY CHECK (id = 1), provider TEXT NOT NULL DEFAULT 'gemini', model_implementation TEXT NOT NULL, "
                "model_feedback TEXT NOT NULL, model_validation TEXT NOT NULL, max_rounds INTEGER NOT NULL, max_lines INTEGER NOT NULL, min_score REAL NOT NULL)")
    con.execute("INSERT INTO ai_settings VALUES (1, 'gemini', 'a-model', 'b-model', 'c-model', 3, 9, 6.5)")
    con.commit()
    con.close()
    monkeypatch.setenv("ATS_DB", str(path))
    s = db.get_ai_settings()
    assert s["model_implementation"] == "a-model" and s["max_rounds"] == 3 and s["model_format"] == db.AI_DEFAULTS["model_format"]
    assert s["target_score"] == db.AI_DEFAULTS["target_score"]
    assert db.save_ai_settings({**s, "model_format": "other-model"})["model_format"] == "other-model" and db.get_ai_settings()["model_format"] == "other-model"


# ------------------------------------------------------------------------------------------- one loop, one log

class Team:
    """All four agents behind one client: a writer that improves L9, reviewers that approve, and a format agent."""
    PLAN = {"font": "Georgia", "body_pt": 11, "margin_in": 0.8, "line_spacing": 1.05, "heading_caps": True, "heading_rule": True,
            "section_order": ["summary", "experience", "skills", "education", "projects", "personal_details", "references", "declaration"],
            "reasons": [{"setting": "font", "reason": "A serif face suits a text-heavy resume."}]}

    def __init__(self):
        self.agents = []

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass

    def complete(self, model, system, prompt, schema):
        use = {"input_tokens": 5, "output_tokens": 4}
        if "font" in schema["properties"]:
            self.agents.append("format")
            return self.PLAN, use
        lines, props = json.loads(prompt)["lines"], schema["properties"]["items"]["items"]["properties"]
        if "faithful" in props:
            self.agents.append("validation")
            return {"items": [{"id": x["id"], "faithful": True, "jd_ok": True, "ats_ok": True, "problem": ""} for x in lines]}, use
        if "score" in props:
            self.agents.append("feedback")
            return {"items": [{"id": x["id"], "score": 9, "comment": "Clear."} for x in lines]}, use
        self.agents.append("implementation")
        return {"items": [{"id": x["id"], "text": "Developed REST APIs in Python and Django serving 40k users" if x["id"] == "L9" else x["text"]} for x in lines]}, use


def run_agents(monkeypatch, **settings):
    team = Team()
    monkeypatch.setattr(server, "_need_client", lambda: team)
    db.save_ai_settings({**db.AI_DEFAULTS, "batch_size": 40, **settings})
    run_id = client.post("/api/ai/optimize", **upload()).json()["ai_run_id"]
    for _ in range(300):
        row = client.get(f"/api/ai/runs/{run_id}").json()
        if row["status"] != "running":
            return team, row
        import time
        time.sleep(0.05)
    raise AssertionError("the run did not finish")


def test_one_run_rewrites_then_designs_the_layout_and_logs_every_decision(monkeypatch):
    team, row = run_agents(monkeypatch, target_score=0)
    assert row["status"] == "done", row["message"]
    assert team.agents[0] == "implementation" and team.agents[-1] == "format"                 # one loop: rewrite, review, then layout
    assert sorted(team.agents[1:3]) == ["feedback", "validation"] and len(team.agents) == 4   # the two reviewers run side by side
    assert row["layout"]["source"] == "agent" and row["layout"]["style"]["font"] == "Georgia"
    said = [e["message"] for e in row["events"]]
    order = [next((i for i, m in enumerate(said) if key in m), f"missing: {key} in {said}") for key in
             ("Run started", "Step 1 of 2", "Calling", "L9 accepted", "Round 1 done", "Rewriting finished", "Step 2 of 2", "Layout chosen by the format agent", "Run finished")]
    assert order == sorted(order)
    assert {e["agent"] for e in row["events"]} >= {"implementation", "feedback", "validation", "format", "scorer", "harness"}
    assert all(e["at"] and e["level"] in ("info", "warn", "error") for e in row["events"])
    got = client.post(f"/api/ai/runs/{row['id']}/proposals", **upload()).json()
    assert [p["after"] for p in got["proposals"]] == ["Developed REST APIs in Python and Django serving 40k users"]
    assert got["layout"]["view"]["style"]["font"] == "Georgia" and got["layout"]["view"]["items"]
    assert db.list_format_runs()[0]["source"] == "agent"
    from resume_ats import logs
    text = logs.log_path().read_text(encoding="utf-8")
    assert f"run {row['id']} [harness] Run started" in text and "POST /api/ai/optimize -> 202" in text and "L9 accepted" in text


def test_the_target_score_stops_both_kinds_of_model_call_in_the_shared_run(monkeypatch):
    team, row = run_agents(monkeypatch, target_score=1)                                       # any resume scores above 1
    assert row["status"] == "done" and team.agents == []                                      # no model was called at all
    assert row["layout"]["source"] == "rules"                                                 # the layout is still designed, by the rules
    said = " ".join(e["message"] for e in row["events"])
    assert "rewriting agents are not called" in said and "format agent is not called" in said
    db.save_ai_settings(dict(db.AI_DEFAULTS))


def test_a_failed_run_is_logged_with_its_reason(monkeypatch):
    class Down(Team):
        def complete(self, *a):
            raise llm.LLMError("The Gemini usage limit was reached.")
    monkeypatch.setattr(server, "_need_client", lambda: Down())
    db.save_ai_settings({**db.AI_DEFAULTS, "target_score": 0})
    run_id = client.post("/api/ai/optimize", **upload()).json()["ai_run_id"]
    import time
    for _ in range(300):
        row = client.get(f"/api/ai/runs/{run_id}").json()
        if row["status"] != "running":
            break
        time.sleep(0.05)
    assert row["status"] == "error" and any(e["level"] == "error" and "usage limit" in e["message"] for e in row["events"])
    db.save_ai_settings(dict(db.AI_DEFAULTS))
