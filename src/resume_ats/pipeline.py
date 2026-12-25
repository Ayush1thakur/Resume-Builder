"""Run the whole analysis and assemble the report (spec §2.3, §9)."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date
from fractions import Fraction

from . import SPEC_VERSION, __version__
from .config import Config, F
from .datafiles import SKILL_GROUP_LABELS, DataBundle
from .extract import extract
from .match import match_resume, search_simulation
from .models import Resume
from .parse_jd import JD, parse_jd, weight_str
from .parse_resume import parse_resume
from .rules import Ctx, Result, run_rules
from .rules.base import SEV_ORDER
from .rules.quality import SOFT_EVIDENCE
from .scoring import coverage_grade, jd_score, overall, q, score_block

NOTICES = [
    "These scores are this tool's own measures. Real applicant tracking systems do not publish a scoring formula, and most do not give resumes a single score.",
    "The weights and thresholds are project defaults from config/scoring.yaml unless the rule shows a source. No vendor publishes its weights.",
    "A low score does not mean automatic rejection. Documented automatic rejection is based on application-form answers (knockout questions), which are listed separately.",
    "Scores from different tools are not comparable with each other. Compare your own runs made with the same configuration.",
]
GRADE_NOTICE = ("The A–D grade follows Workday's published grade definitions. Workday says C and D candidates "
                "'might still be a great fit'. The grade is a model, not Workday's algorithm.")
FATAL_FIX = {
    "unsupported": "Save the resume as a text-based PDF or a .docx file. Other file types are refused or mis-read by many ATS and cannot be read by this tool.",
    "encrypted": "The file is password-protected or restricted. Remove the protection; a parser cannot open it.",
    "no_text": "The file has no selectable text. Most parsers do not run OCR and will see nothing. Export the file from a word processor instead of scanning it or saving it as an image.",
    "unreadable": "The file could not be opened. Re-export it from your word processor as a PDF or .docx.",
}


@dataclass
class Analysis:
    report: dict
    res: Resume | None = None
    jd: JD | None = None
    match: dict | None = None
    results: list[Result] | None = None
    cfg: Config | None = None
    as_of: date | None = None


def _result_json(r: Result) -> dict:
    return {"rule_id": r.rule_id, "title": r.title, "category": r.category, "counts_in": r.counts_in,
            "severity": r.severity, "status": r.status, "points_max": q(r.points_max, 2), "points_lost": q(r.points_lost, 2),
            "measured": r.measured, "threshold": r.threshold, "message": r.message, "fix": r.fix,
            "findings": [{"evidence": f["evidence"], "fix": f["fix"], "line": f["line"], "detail": f["detail"]} for f in r.findings],
            "findings_truncated": r.findings_truncated, "source": r.source}


def _with_credit(m: dict, term: str, cfg: Config) -> dict:
    """A copy of the match in which one term is brought to full credit and full placement."""
    def fix(items, key):
        out = []
        for s in items:
            if s[key] == term:
                s = dict(s, status="exact", credit=Fraction(1))
                if "evidence_level" in s:
                    s.update(evidence_level="dated_role", is_recent=True)
            out.append(s)
        return out
    m2 = dict(m)
    m2["skills"], m2["soft_skills"] = fix(m["skills"], "canonical"), fix(m["soft_skills"], "canonical")
    m2["other_keywords"] = fix(m["other_keywords"], "term")
    if term == "__title__":
        m2["title"] = dict(m["title"], score=Fraction(1))
    if term == "__years__":
        m2["years"] = dict(m["years"], score=Fraction(1))
    return m2


def analyze(data_bytes: bytes, filename: str, *, data: DataBundle, cfg: Config, as_of: date, jd_text: str = "",
            stage: str = "auto", user_queries: list[str] | None = None, excluded_keywords: list[str] | None = None,
            label: str | None = None) -> Analysis:
    user_queries = [x for x in (user_queries or []) if x.strip()]
    excluded = sorted({k.strip() for k in (excluded_keywords or []) if k.strip()}, key=str.casefold)
    raw = extract(data_bytes, filename)
    jd_text = (jd_text or "").strip()
    stamps = {"tool_version": __version__, "spec_version": SPEC_VERSION, "config_version": cfg.version,
              "config_sha256": cfg.sha256, "data_files": data.stamps}
    inputs = {"resume_filename": raw.filename, "resume_sha256": raw.sha256, "file_type": raw.kind,
              "size_bytes": raw.size_bytes, "as_of": as_of.isoformat(), "region": cfg.region,
              "strictness": cfg.strictness, "stage": stage, "excluded_keywords": excluded,
              "user_queries": user_queries, "label": label, "jd_sha256": None}
    run_id = hashlib.sha256(json.dumps([raw.sha256, hashlib.sha256(jd_text.encode()).hexdigest(), cfg.sha256,
                                        [s["sha256"] for s in data.stamps], as_of.isoformat(), stage, excluded,
                                        user_queries, __version__]).encode()).hexdigest()[:12]
    base = {"schema_version": "1.0", "kind": "match" if jd_text else "check", "run_id": run_id, "stamps": stamps,
            "inputs": inputs, "notices": NOTICES + ([GRADE_NOTICE] if jd_text else []), "fatal": None}
    if raw.fatal:
        base["fatal"] = {"code": raw.fatal, "message": raw.fatal_detail, "fix": FATAL_FIX[raw.fatal]}
        base["scores"] = {"parseability": {"score": "0.0", "band": "weak", "categories": [], "ceilings_applied": [],
                                           "score_before_ceilings": "0.0"},
                          "quality": None, "jd_match": None,
                          "overall": {"score": "0.0", "band": "weak", "formula": "", "weights": {}, "ceilings_applied": []}}
        return Analysis(report=base, cfg=cfg, as_of=as_of)

    res = parse_resume(raw, data, as_of, stage, int(cfg.get("stage.fresher_max_months", 36)))
    jd = parse_jd(jd_text, data, cfg) if jd_text else None
    m = match_resume(res, jd, data, cfg, as_of, excluded) if jd else None
    search = search_simulation(res, jd, m, data, user_queries, m["index"] if m else None)
    ctx = Ctx(res=res, data=data, cfg=cfg, as_of=as_of, jd=jd, match=m, search=search, user_queries=user_queries)
    results = run_rules(ctx)

    p = score_block(results, cfg, "parseability")
    ql = score_block(results, cfg, "quality")
    stuffed = any(r.rule_id in ("STUFF-02", "STUFF-06") and r.status == "fail" for r in results)
    mult = F(cfg.get("jd_match.stuffing_multiplier")) if stuffed else Fraction(1)
    js = jd_score(m, res.derived["career_stage"], cfg, mult) if m else None
    ov = overall(cfg, p, ql, js, results)
    w = {k: F(v) for k, v in ov["weights"].items()}

    # ---- keyword table and per-term gains (§9.3)
    keyword_table, gain_of = [], {}
    if m and js:
        def gain(term):
            g = jd_score(_with_credit(m, term, cfg), res.derived["career_stage"], cfg, mult)["value"] - js["value"]
            gain_of[term] = g
            return g
        for s in m["skills"] + m["soft_skills"]:
            g = Fraction(0) if s["excluded"] else gain(s["canonical"])
            where = ", ".join(s["where"]) if s["where"] else ""
            if s["evidence_level"] == "skills_list_only":
                where = "skills only"
            note = None
            if s["status"] == "alias":
                note = f"Resume says '{s['resume_surfaces'][0]}'; the JD says '{s['jd_surface']}'."
            elif s["status"] == "stem":
                note = "Only a word variation is present."
            elif s["possible_misspelling"]:
                note = f"Possible misspelling on the resume: '{s['possible_misspelling']}'."
            elif s["evidence_level"] == "skills_list_only":
                note = "Listed in Skills only; add it to a bullet under a dated job."
            note = s["alt_note"] or note
            keyword_table.append({
                "term": s["jd_surface"], "canonical": s["canonical"], "type": s["type"], "requirement": s["requirement"],
                "jd_count": s["jd_count"], "resume_count": s["resume_count"],
                "status": "excluded" if s["excluded"] else s["status"], "where_found": where,
                "last_used": s["last_used"], "weight": weight_str(s["weight"]), "gain": q(g, 2), "_gain": g, "note": note,
                "group": SKILL_GROUP_LABELS.get(s["category"], "Skills") if s["type"] != "soft" else "Soft skills"})
        for k in m["other_keywords"]:
            g = Fraction(0) if k["excluded"] else gain(k["term"])
            keyword_table.append({
                "term": k["term"], "canonical": k["term"], "type": "other", "requirement": "unspecified",
                "jd_count": k["count"], "resume_count": 1 if k["status"] != "missing" else 0,
                "status": "excluded" if k["excluded"] else k["status"], "where_found": "", "last_used": None,
                "weight": weight_str(k["weight"]), "gain": q(g, 2), "_gain": g,
                "note": "Only a word variation is present." if k["status"] == "stem" else None, "group": "Other keywords"})
        rank = {"missing": 0, "alias": 1, "stem": 1, "exact": 2, "excluded": 3}
        keyword_table.sort(key=lambda k: (rank[k["status"]] if k["where_found"] != "skills only" or k["status"] == "missing" else 1,
                                          -k["_gain"], k["term"].casefold()))
        for term in ("__title__", "__years__"):
            gain(term)

    # ---- prioritised fix list (§9.4)
    ko_rank = {"fail": 0, "unknown": 1, "warn": 2}
    ceiling_rules = set((cfg.get("scores.ceilings") or {}).keys())
    fixes = []
    for r in results:
        if r.counts_in == "knockout" and r.status in ko_rank:
            fixes.append({"pin": (0, ko_rank[r.status]), "rule_id": r.rule_id, "severity": r.severity, "title": r.title,
                          "fix": r.fix or r.message, "message": r.message, "gain": Fraction(0), "score_affected": "knockout",
                          "evidence_count": 1, "first_evidence": None, "group": "Knockouts"})
        elif r.counts_in in ("parseability", "quality") and r.status in ("warn", "fail"):
            block = p if r.counts_in == "parseability" else ql
            sg = score_block(results, cfg, r.counts_in, skip=r.rule_id)["value"] - block["value"]
            fixes.append({"pin": (1, 0) if (r.rule_id in ceiling_rules and r.status == "fail") else (2, 0),
                          "rule_id": r.rule_id, "severity": r.severity, "title": r.title, "fix": r.fix, "message": r.message,
                          "gain": sg * w[r.counts_in], "score_affected": r.counts_in,
                          "evidence_count": len(r.findings), "first_evidence": r.findings[0]["evidence"] if r.findings else None,
                          "group": "Fixes"})
        elif r.counts_in == "jd_match" and r.status in ("warn",) and js:
            for f in r.findings:
                term = f.get("term")
                g = gain_of.get(term, Fraction(0)) if term else Fraction(0)
                if f.get("placement"):
                    g = gain_of.get(term, Fraction(0))
                fixes.append({"pin": (2, 0), "rule_id": r.rule_id, "severity": r.severity, "title": r.title,
                              "fix": f["fix"], "message": f["evidence"], "gain": g * w.get("jd_match", Fraction(0)),
                              "score_affected": "jd_match", "evidence_count": 1, "first_evidence": f["evidence"],
                              "group": "Fixes"})
        elif r.counts_in == "search" and r.status == "warn":
            fixes.append({"pin": (2, 0), "rule_id": r.rule_id, "severity": r.severity, "title": r.title,
                          "fix": r.fix, "message": r.message, "gain": Fraction(0), "score_affected": "search",
                          "evidence_count": len(r.findings), "first_evidence": r.findings[0]["evidence"] if r.findings else None,
                          "group": "Fixes"})
    fixes.sort(key=lambda f: (f["pin"], -f["gain"], SEV_ORDER[f["severity"]], f["rule_id"]))
    fix_list = [{"rank": i + 1, **{k: v for k, v in f.items() if k not in ("pin", "gain")}, "overall_gain": q(f["gain"], 2)}
                for i, f in enumerate(fixes)]

    rr = [_result_json(r) for r in results]
    counts = {}
    for r in results:
        counts[r.status] = counts.get(r.status, 0) + 1
    strip = lambda b: {k: v for k, v in b.items() if k != "value"} if b else None
    report = {**base,
              "scores": {"parseability": strip(p), "quality": strip(ql), "jd_match": strip(js), "overall": strip(ov)},
              "coverage": coverage_grade(m, jd, cfg, results) if (m and jd) else None,
              "knockouts": [x for x in rr if x["counts_in"] == "knockout" and x["status"] != "na"],
              "search": search, "rule_results": rr, "status_counts": counts, "fix_list": fix_list,
              "keyword_table": [{k: v for k, v in row.items() if k != "_gain"} for row in keyword_table] if m else None,
              "suggestions": _suggestions(res, jd, m, keyword_table, data),
              "jd_summary": _jd_summary(jd, m) if jd else None,
              "parsed": _parser_view(res)}
    report["inputs"]["jd_sha256"] = jd.sha256 if jd else None
    report["inputs"]["stage_used"] = res.derived["career_stage"]
    report["inputs"]["stage_source"] = res.derived["career_stage_source"]
    return Analysis(report=report, res=res, jd=jd, match=m, results=results, cfg=cfg, as_of=as_of)


def _jd_summary(jd: JD, m: dict) -> dict:
    count = lambda req: sum(1 for s in jd.skills if s["requirement"] == req)
    t, y, e = m["title"], m["years"], m["education"]
    return {"title": jd.title_raw, "title_normalised": jd.title_normalised, "title_source": jd.title_source,
            "min_years": jd.min_years, "years_source_text": jd.years_source_text, "degree_level": jd.degree_level,
            "degree_fields": jd.degree_fields, "degree_is_softened": jd.degree_is_softened,
            "required_skills": count("required"), "preferred_skills": count("preferred"),
            "unspecified_skills": count("unspecified"), "soft_skills": len(jd.soft_skills),
            "certifications": len(jd.certifications), "other_keywords": len(jd.other_keywords),
            "excluded_lines": jd.excluded_lines, "warnings": jd.warnings, "not_needed": jd.not_needed,
            "has_explicit_requirement_split": jd.has_explicit_requirement_split,
            "rows": [
                {"name": "Job title", "jd": jd.title_raw or "not found", "resume": t["best_resume_title"] or "none found",
                 "score": q(t["score"], 2) if t["applicable"] else None},
                {"name": "Experience", "jd": f"{jd.min_years:g}+ years" if jd.min_years is not None else "not stated",
                 "resume": f"{float(y['resume_months']):g} months", "score": q(y["score"], 2) if y["applicable"] and y["score"] is not None else None},
                {"name": "Education", "jd": (jd.degree_level or "not stated") + (f" in {', '.join(jd.degree_fields)}" if jd.degree_fields else ""),
                 "resume": (e["resume_level"] or "none recognised") + (f" in {e['resume_field']}" if e["resume_field"] else ""),
                 "score": q(e["score"], 2) if e["applicable"] else None}]}


def _suggestions(res: Resume, jd, m, table: list[dict], data: DataBundle) -> dict:
    """Keyword suggestions: what to add, where, and how much each is worth."""
    used = {b.canonical_verb for b in res.bullets if b.canonical_verb}
    palette = {cat: [v.capitalize() for v in verbs if v not in used and " " not in v and "-" not in v][:10]
               for cat, verbs in data.category_verbs.items()}
    out = {"verb_palette": palette, "missing_required": [], "missing_preferred": [], "use_exact_phrase": [],
           "needs_evidence": [], "soft_skills": [], "other_keywords": [], "title": None}
    if not m:
        return out
    for k in table:
        item = {"term": k["term"], "canonical": k["canonical"], "gain": k["gain"], "jd_count": k["jd_count"],
                "group": k["group"], "note": k["note"]}
        if k["status"] == "missing" and k["type"] in ("hard", "certification"):
            out["missing_preferred" if k["requirement"] == "preferred" else "missing_required"].append(item)
        elif k["status"] in ("alias", "stem") and k["type"] != "other":
            out["use_exact_phrase"].append(item)
        elif k["where_found"] == "skills only" and k["type"] == "hard":
            out["needs_evidence"].append(item)
        if k["type"] == "soft" and k["status"] == "missing":
            item["verbs"] = [v.capitalize() for v in SOFT_EVIDENCE.get(k["canonical"].lower(), [])]
            out["soft_skills"].append(item)
        if k["type"] == "other" and k["status"] != "exact" and k["status"] != "excluded":
            out["other_keywords"].append(item)
    t = m["title"]
    if t["applicable"] and t["score"] < 1:
        out["title"] = {"jd_title": jd.title_raw, "normalised": jd.title_normalised, "closest": t["best_resume_title"]}
    return out


def _ym(x):
    return x.label() if x else None


def _parser_view(res: Resume) -> dict:
    d = res.derived
    c = res.contact
    unassigned = set(d["unassigned_lines"])
    return {
        "contact": {"name": c["name"], "headline": c["headline"], "emails": c["emails"],
                    "phones": [p["raw"] for p in c["phones"]], "location": c["location"],
                    "links": [{"kind": l["kind"], "url": l["url"], "hidden": l["from_annotation_only"]} for l in c["links"]]},
        "sections": [{"type": s["type"], "heading": s["heading_text"] or "(top of page)", "status": s["heading_status"],
                      "inline": s["heading_inline"], "words": s["word_count"]} for s in res.sections],
        "experience": [{"id": e.id, "title": e.title, "company": e.company, "location": e.location, "start": _ym(e.start),
                        "end": _ym(e.end), "months": e.months, "type": e.employment_type, "bullets": len(e.bullets),
                        "header": e.header_text} for e in res.experience],
        "education": [{"id": e.id, "degree": e.degree_canonical or e.degree_raw, "level": e.level, "field": e.field_of_study,
                       "institution": e.institution, "end": _ym(e.end), "grade": e.grade["raw"] if e.grade else None,
                       "header": e.header_text} for e in res.education],
        "projects": [{"id": e.id, "name": e.name, "bullets": len(e.bullets)} for e in res.projects],
        "skills": [{"canonical": ev.canonical, "type": ev.type, "count": ev.count, "evidence_level": ev.evidence_level,
                    "months": ev.months_experience, "last_used": _ym(ev.last_used)}
                   for ev in sorted(res.skills.values(), key=lambda e: e.canonical.casefold())],
        "summary": res.summary["text"] if res.summary else None,
        "derived": {k: d[k] for k in ("total_experience_months", "total_experience_years", "internship_months",
                                      "career_stage", "career_stage_source", "gaps", "months_since_last_role",
                                      "word_count", "bullet_count", "experience_bullet_count", "field_fill_rate",
                                      "line_assignment_rate", "highest_level")},
        "layout": {k: res.layout.get(k) for k in ("page_count", "page_count_source", "columns_per_page", "body_font_size",
                                                  "margins_in", "fonts", "text_box_count")} | {
            "tables": len(res.layout["tables"]), "images": len(res.layout["images"])},
        "hidden_text": res.layout["hidden_text"][:30],
        "lines": [{"i": l.index, "text": l.text, "section": l.section, "role": l.role, "entry": l.entry_id,
                   "unassigned": l.index in unassigned, "page": l.page} for l in res.lines],
    }
