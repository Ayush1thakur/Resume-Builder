"""The agent loop, the key handling and the AI endpoints, with a scripted model instead of Gemini."""
import json
import time
from datetime import date
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from resume_ats import db, llm, server
from resume_ats.agents import ai_edit, find_targets, guard
from resume_ats.pipeline import analyze
from resume_ats.rewrite import apply_edits, propose_edits, view_of

FIX = Path(__file__).resolve().parent / "fixtures"
JD = (FIX / "jd_backend.txt").read_text(encoding="utf-8")
FORM = {"jd_text": JD, "as_of": "2026-12-25"}
GOOD = "Developed REST APIs in Python and Django serving 40k users"
KEY = "test-key-that-is-not-real-000"


def files(name="resume_weak.txt"):
    return {"resume": (name, (FIX / name).read_bytes(), "text/plain")}


class FakeModel:
    """Rewrites L9 well, invents a skill on L10, overclaims on L11 in round 1 and fixes it in round 2."""

    def __init__(self, fail_round=None):
        self.calls, self.fail_round = [], fail_round

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        pass

    def complete(self, model, system, prompt, schema):
        lines = json.loads(prompt)["lines"]
        props = schema["properties"]["items"]["items"]["properties"]
        self.calls.append((model, lines))
        use = {"input_tokens": 10, "output_tokens": 5}
        if "faithful" in props:
            return {"items": [{"id": x["id"], "faithful": "Led" not in x["rewrite"], "jd_ok": True, "ats_ok": True, "problem": "Led" if "Led" in x["rewrite"] else ""} for x in lines]}, use
        if "score" in props:
            return {"items": [{"id": x["id"], "score": 8, "comment": "Clear."} for x in lines]}, use
        second = any("problems" in x for x in lines)
        if second and self.fail_round == 2:
            raise llm.LLMError("quota")
        text = {"L9": GOOD, "L10": "Reduced API latency by 35% with Redis and Kafka",
                "L11": "Built the payments module using Postgres and Docker" if second else "Led the payments module using Postgres and Docker"}
        return {"items": [{"id": x["id"], "text": text.get(x["id"], x["text"])} for x in lines]}, use


@pytest.fixture
def client(monkeypatch):
    fake = FakeModel()
    monkeypatch.setattr(server, "_need_client", lambda: fake)
    monkeypatch.setattr(db, "AI_DEFAULTS", {**db.AI_DEFAULTS, "batch_size": 40})      # one call per agent and round, as these tests count calls
    c = TestClient(server.app)
    c.fake = fake
    return c


def wait(client, run_id):
    for _ in range(200):
        row = client.get(f"/api/ai/runs/{run_id}").json()
        if row["status"] != "running":
            return row
        time.sleep(0.1)
    raise AssertionError("the agents did not finish")


def test_loop_accepts_retries_and_rejects(client):
    parent = client.post("/api/analyze", files=files(), data=FORM).json()["saved_run_id"]
    r = client.post("/api/ai/optimize", files=files(), data={**FORM, "parent_run_id": parent})
    assert r.status_code == 202
    row = wait(client, r.json()["ai_run_id"])
    assert row["status"] == "done", row["message"]
    assert row["run_id"] == parent
    got = {s["target"]: s for s in row["suggestions"]}
    assert got["L9"]["status"] == "accepted" and got["L9"]["attempts"] == 1
    assert got["L11"]["status"] == "accepted" and got["L11"]["attempts"] == 2      # rejected as overclaiming, then fixed
    assert got["L10"]["status"] == "rejected" and "Kafka" in got["L10"]["reason"]
    assert got["L17"]["status"] == "unchanged"
    assert [(s["round"], s["agent"]) for s in row["steps"]] == [(n, a) for n in (1, 2) for a in ("implementation", "feedback", "validation")]
    assert row["overall_after"] >= row["overall_before"]
    retried = [lines for _, lines in client.fake.calls if any("problems" in x for x in lines)][0]
    assert {x["id"] for x in retried} == {"L10", "L11"}                            # only the failures go back
    assert "priya" not in json.dumps([lines for _, lines in client.fake.calls]).lower()      # contact details are not sent

    props = client.post(f"/api/ai/runs/{row['id']}/proposals", files=files(), data=FORM).json()["proposals"]
    assert {p["line"] for p in props} == {9, 11}
    assert all(p["needs_confirmation"] and not p["selected"] for p in props)

    # An AI rewrite replaces the small rule-based edits of the same line, and the database links it to the update.
    rule = [p["id"] for p in client.post("/api/analyze", files=files(), data=FORM).json()["proposals"] if p["line"] == 9 and p["kind"] == "replace"]
    ai = next(p["id"] for p in props if p["line"] == 9)
    out = client.post("/api/rewrite", files=files(), data={**FORM, "selected": json.dumps([ai, *rule]), "ai_run_id": row["id"]}).json()
    assert [c["id"] for c in out["changes"]] == [ai]
    assert GOOD in out["text"]
    linked = {s["target"]: s["applied_run_id"] for s in db.get_ai_run(row["id"])["suggestions"]}
    assert linked["L9"] == out["saved_run_id"] and linked["L11"] is None

    other = client.post("/api/rewrite", files=files("resume_latex.tex"), data={**FORM, "selected": "[]", "ai_run_id": row["id"]})
    assert other.status_code == 409
    client.delete(f"/api/runs/{parent}")
    assert db.get_ai_run(row["id"]) is None                                        # goes with its analysis


def test_failure_keeps_finished_rounds(client):
    client.fake.fail_round = 2
    row = wait(client, client.post("/api/ai/optimize", files=files(), data=FORM).json()["ai_run_id"])
    assert row["status"] == "done" and "quota" in row["message"]
    assert {s["target"]: s["status"] for s in row["suggestions"]}["L9"] == "accepted"


def test_needs_jd_and_reports_interrupted_runs(client):
    assert client.post("/api/ai/optimize", files=files()).status_code == 400
    orphan = db.start_ai_run(None, "a", "b", {})
    assert client.get(f"/api/ai/runs/{orphan}").json()["status"] == "error"


def test_guard():
    data = server.data_bundle()
    before = "Helped build REST APIs in Python for 40k users"
    assert guard(before, "Supported building REST APIs in Python for 40k users", data) is None
    for bad in ("Supported building REST APIs in Python for 50k users", "Supported building REST APIs in Python", "Supported building Kafka and REST APIs in Python for 40k users",
                "Supported building SOX compliant REST APIs in Python for 40k users", "", "Built\nAPIs for 40k"):
        assert guard(before, bad, data), bad


def test_rewrite_of_a_wrapped_bullet_absorbs_its_other_lines():
    cfg, data = server._config("", ""), server.data_bundle()
    for f in ("Arjun_Mehta_Resume.pdf", "two_column.pdf"):
        a = analyze((FIX / f).read_bytes(), f, data=data, cfg=cfg, as_of=date(2026, 12, 25), jd_text=JD)
        t = next((t for t in find_targets(a) if len(t.lines) > 1), None)
        if t:
            break
    assert t, "no fixture has a wrapped line"
    e = ai_edit(1, t, "Rewritten line", "")
    lines = apply_edits(a, propose_edits(a, data) + [e], {e.id})
    item = next(i for i in view_of(lines, None)["items"] if "Rewritten line" in i["text"])
    assert item["text"] == "Rewritten line" and item["before"] == t.text


def test_key_is_never_returned_or_stored_in_the_database(monkeypatch):
    vault = {}
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(llm.keyring, "get_password", lambda s, a: vault.get((s, a)))
    monkeypatch.setattr(llm.keyring, "set_password", lambda s, a, k: vault.update({(s, a): k}))
    monkeypatch.setattr(llm.keyring, "delete_password", lambda s, a: vault.pop((s, a)))
    c = TestClient(server.app)
    assert c.get("/api/ai/settings").json()["key_source"] is None
    assert c.post("/api/ai/optimize", files=files(), data=FORM).status_code == 400
    r = c.put("/api/ai/key", json={"key": f" {KEY}\n"})
    assert r.json()["key_source"] == "saved" and KEY not in r.text
    assert list(vault.values()) == [KEY]
    new = {**db.AI_DEFAULTS, "max_rounds": 3}
    new.pop("provider")
    assert c.put("/api/ai/settings", json=new).json()["settings"]["max_rounds"] == 3
    assert c.put("/api/ai/settings", json={**new, "max_rounds": 99}).status_code == 422
    assert KEY.encode() not in db.db_path().read_bytes()
    assert c.delete("/api/ai/key").json()["key_source"] is None
    db.save_ai_settings({})


def test_gemini_client_request_and_errors():
    seen, replies = [], []

    def handler(req):
        seen.append(req)
        return replies.pop(0)

    g = llm.GeminiClient(KEY, transport=httpx.MockTransport(handler), wait=lambda s: None)
    ok = {"status": "completed", "steps": [{"type": "thought"}, {"type": "model_output", "content": [{"type": "text", "text": '{"items": []}'}]}],
          "usage": {"total_input_tokens": 7, "total_output_tokens": 2, "total_thought_tokens": 3}}
    replies += [httpx.Response(429, json={"error": {"message": "slow down"}}), httpx.Response(200, json=ok)]
    assert g.complete("m", "s", "p", {}) == ({"items": []}, {"input_tokens": 7, "output_tokens": 5})
    body = json.loads(seen[-1].content)
    assert body["store"] is False and seen[-1].headers["x-goog-api-key"] == KEY and KEY not in str(seen[-1].url)
    replies.append(httpx.Response(401, json={"error": {"code": "authentication", "message": "bad"}}))
    with pytest.raises(llm.LLMError, match="rejected the API key"):
        g.complete("m", "s", "p", {})
    replies.append(httpx.Response(400, json=[{"error": {"code": 400, "message": "API key not valid. Please pass a valid API key."}}]))
    with pytest.raises(llm.LLMError, match="rejected the API key"):
        g.complete("m", "s", "p", {})
    replies.append(httpx.Response(200, json={**ok, "status": "incomplete"}))
    with pytest.raises(llm.LLMError, match="did not finish"):
        g.complete("m", "s", "p", {})


def test_client_asks_for_low_thinking_gives_up_on_timeouts_quickly_and_reports_retries():
    seen, waits, told = [], [], []

    def slow(request):
        seen.append(json.loads(request.content))
        raise httpx.ReadTimeout("slow", request=request)
    g = llm.GeminiClient(KEY, transport=httpx.MockTransport(slow), wait=waits.append)
    g.on_retry = told.append
    with pytest.raises(llm.LLMError, match="did not answer within 90 seconds") as err:
        g.complete("m", "sys", "{}", {"type": "object"})
    assert err.value.transient and len(seen) == llm.TIMEOUT_TRIES == 2 and len(waits) == 1          # two tries, not three: about 3 minutes at worst
    assert seen[0]["generation_config"] == {"thinking_level": "low"} and "Attempt 1 failed" in told[0]
    assert KEY not in str(err.value) and KEY not in " ".join(told)

    busy = llm.GeminiClient(KEY, transport=httpx.MockTransport(lambda r: httpx.Response(503, json={"error": {"message": "high demand"}})), wait=lambda s: None)
    with pytest.raises(llm.LLMError) as err:
        busy.complete("m", "sys", "{}", {"type": "object"})
    assert err.value.transient                                                                      # so the harness may try the fallback model
    denied = llm.GeminiClient(KEY, transport=httpx.MockTransport(lambda r: httpx.Response(403, json={"error": {"message": "no"}})), wait=lambda s: None)
    with pytest.raises(llm.LLMError) as err:
        denied.complete("m", "sys", "{}", {"type": "object"})
    assert not err.value.transient

    calls = []

    def picky(request):
        body = json.loads(request.content)
        calls.append(body)
        if "generation_config" in body:
            return httpx.Response(400, json={"error": {"message": "thinking_level is not supported by this model"}})
        return httpx.Response(200, json={"status": "completed", "steps": [{"type": "model_output", "content": [{"type": "text", "text": "{\"ok\": 1}"}]}]})
    out, _ = llm.GeminiClient(KEY, transport=httpx.MockTransport(picky), wait=lambda s: None).complete("m", "sys", "{}", {"type": "object"})
    assert out == {"ok": 1} and len(calls) == 2 and "generation_config" not in calls[1]
