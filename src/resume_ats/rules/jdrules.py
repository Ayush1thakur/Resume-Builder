"""JD-match findings, knockout flags and search-simulation rules (spec §7.15–§7.17)."""
from __future__ import annotations

import re

from ..datafiles import LEVEL_RANK
from .base import Ctx, Result, rule

TRUE = " Only add it if it is true."

# ------------------------------------------------------------------------------------- JD match findings


@rule("JDM-01", "Required hard skill missing", "jd_match", "high", 0, "Jobscan, SkillSyncer, Workday", needs_jd=True)
def jdm_01(c: Ctx, r: Result):
    for s in c.match["skills"]:
        if s["type"] == "hard" and s["requirement"] != "preferred" and s["status"] == "missing" and not s["excluded"]:
            r.note(f"'{s['jd_surface']}' ({s['jd_count']}× in the JD, {s['segment']})",
                   f"The JD asks for '{s['jd_surface']}'. It is not on your resume. Add it to a bullet under the job where you used it, and to your Skills list." + TRUE,
                   term=s["canonical"])


@rule("JDM-02", "Preferred hard skill missing", "jd_match", "medium", 0, "Workday, Taleo", needs_jd=True)
def jdm_02(c, r):
    for s in c.match["skills"]:
        if s["type"] == "hard" and s["requirement"] == "preferred" and s["status"] == "missing" and not s["excluded"]:
            r.note(f"'{s['jd_surface']}' (preferred)", f"The JD lists '{s['jd_surface']}' as preferred. Add it if you have it." + TRUE, term=s["canonical"])


@rule("JDM-03", "Only a word variation is present", "jd_match", "medium", 0, "Jobscan (Oct 2023), The Muse", needs_jd=True)
def jdm_03(c, r):
    for s in c.match["skills"] + c.match["soft_skills"]:
        if s["status"] == "stem" and not s["excluded"]:
            r.note(f"'{s['jd_surface']}' is matched only by a word variation",
                   f"The JD says '{s['jd_surface']}'. Your resume has only a variation. Use the JD's exact phrase once; some ATS searches are literal.", term=s["canonical"])
    for k in c.match["other_keywords"]:
        if k["status"] == "stem" and not k["excluded"]:
            r.note(f"'{k['term']}' is matched only by a word variation", f"Use the JD's exact phrase '{k['term']}' once where it fits.", term=k["term"])


@rule("JDM-04", "Only an alias is present", "jd_match", "low", 0, "UC Berkeley, The Muse", needs_jd=True)
def jdm_04(c, r):
    for s in c.match["skills"]:
        if s["status"] == "alias" and not s["excluded"]:
            r.note(f"JD: '{s['jd_surface']}' — resume: '{s['resume_surfaces'][0]}'",
                   f"The JD writes '{s['jd_surface']}'; your resume writes '{s['resume_surfaces'][0]}'. Add the JD's spelling as well. A literal search does not know they are the same.",
                   term=s["canonical"])


@rule("JDM-05", "Matched skill is only in the Skills list", "jd_match", "medium", 0, "Textkernel", needs_jd=True)
def jdm_05(c, r):
    for s in c.match["skills"]:
        if s["type"] == "hard" and s["status"] in ("exact", "alias") and s["evidence_level"] == "skills_list_only" and not s["excluded"]:
            r.note(f"'{s['canonical']}' appears only in your Skills list",
                   f"Mention '{s['canonical']}' in a bullet under a dated job, so a parser can attach experience to it.", term=s["canonical"], placement=True)


@rule("JDM-06", "Matched skill is not recent", "jd_match", "low", 0, "Textkernel, RChilli; window PD", needs_jd=True)
def jdm_06(c, r):
    for s in c.match["skills"]:
        if s["requirement"] != "preferred" and s["evidence_level"] == "dated_role" and s["is_recent"] is False and not s["excluded"]:
            r.note(f"'{s['canonical']}' was last used in {s['last_used']}", "If you have used it since, say so in a recent role.", term=s["canonical"])


@rule("JDM-07", "Job title alignment", "jd_match", "medium", 0, "Jobscan, Greenhouse, Textkernel; threshold PD", needs_jd=True)
def jdm_07(c, r):
    t = c.match["title"]
    if not t["applicable"]:
        return r.na("No job title was found in the JD.")
    r.measured = f"{float(t['score']):.2f}"
    if t["score"] < 1:
        fix = f"The JD title is '{t['jd_title']}'. Your closest title is '{t['best_resume_title'] or 'none found'}'. If it describes you accurately, use the JD's title in your headline or summary."
        if float(t["score"]) < 0.5:
            r.warn("Your job titles do not align with the JD title.", fix)
            r.note(f"JD title '{t['jd_title']}' vs '{t['best_resume_title'] or 'none'}'", fix, term="__title__")
        else:
            r.info("Your closest title partly matches the JD title.", fix)


@rule("JDM-08", "Total experience below the JD minimum", "jd_match", "medium", 0, "Textkernel, Taleo", needs_jd=True)
def jdm_08(c, r):
    y = c.match["years"]
    if y["overall_ratio"] is None:
        return r.na("The JD states no overall years of experience.")
    if y["overall_ratio"] < 1:
        r.warn(f"The JD asks for {y['required_min']:g}+ years; your dated roles total {c.res.derived['total_experience_years']}.",
               "Check that every role has month-and-year dates; year-only dates lose months.")
        r.note(f"{y['required_min']:g}+ years asked; {c.res.derived['total_experience_years']} found", r.fix, term="__years__")


@rule("JDM-09", "Per-skill years below the JD figure", "jd_match", "low", 0, "Textkernel, Taleo", needs_jd=True)
def jdm_09(c, r):
    for p in c.match["years"]["per_skill"]:
        if p["ratio"] < 1:
            r.note(f"The JD asks for {p['required_years']:g} years of '{p['skill']}'; your dated roles that mention it total {p['have_months']} months",
                   f"Mention '{p['skill']}' in each role where you used it.", term=p["skill"])


@rule("JDM-10", "Soft skill from the JD missing", "jd_match", "low", 0, "Jobscan", needs_jd=True)
def jdm_10(c, r):
    for s in c.match["soft_skills"]:
        if s["status"] == "missing" and not s["excluded"]:
            r.note(f"'{s['jd_surface']}'", f"The JD mentions '{s['jd_surface']}'. Show it in a bullet with a result rather than listing it.", term=s["canonical"])


@rule("JDM-11", "Possible misspelling of a JD skill", "jd_match", "medium", 0, "threshold PD", needs_jd=True)
def jdm_11(c, r):
    for s in c.match["skills"]:
        if s["possible_misspelling"]:
            r.note(f"JD: '{s['canonical']}' — resume: '{s['possible_misspelling']}'",
                   f"The JD asks for '{s['canonical']}'. Your resume has '{s['possible_misspelling']}', which may be a misspelling.", term=s["canonical"])


@rule("JDM-12", "Other JD keyword missing", "jd_match", "low", 0, "Jobscan", needs_jd=True)
def jdm_12(c, r):
    miss = [k for k in c.match["other_keywords"] if k["status"] == "missing" and not k["excluded"]]
    for k in miss[:10]:
        r.note(f"'{k['term']}' ({k['count']}× in the JD)", f"The JD repeats '{k['term']}'. Consider using the term where it fits your experience.", term=k["term"])


@rule("JDM-13", "JD parsing notes", "jd_match", "info", 0, "resume-job-alignment test", needs_jd=True)
def jdm_13(c, r):
    for w in c.jd.warnings:
        r.note(w)


@rule("JDM-14", "Field of study differs", "jd_match", "low", 0, "project default", needs_jd=True)
def jdm_14(c, r):
    e = c.match["education"]
    if e["applicable"] and e["fields"] and not e["field_match"]:
        r.warn(f"The JD asks for a degree in {', '.join(e['fields'])}; yours is in '{e['resume_field'] or 'an unstated field'}'.",
               "If your field is equivalent, state it in the JD's words.")


@rule("JDM-15", "Preferred certification missing", "jd_match", "medium", 0, "Textkernel", needs_jd=True)
def jdm_15(c, r):
    for s in c.match["skills"]:
        if s["type"] == "certification" and s["requirement"] == "preferred" and s["status"] == "missing" and not s["excluded"]:
            r.note(f"'{s['canonical']}'", f"The JD prefers the certification '{s['canonical']}'." + TRUE, term=s["canonical"])

# ---------------------------------------------------------------------------------------------- knockouts

NEED = "Answer needed: the application form will ask this."


def _cues(c: Ctx, kind: str) -> list[dict]:
    return [k for k in (c.jd.knockout_cues if c.jd else []) if k["kind"] == kind]


@rule("KO-01", "Minimum years of experience", "knockout", "critical", 0, "Taleo, Textkernel; tolerance PD", needs_jd=True)
def ko_01(c, r):
    y = c.match["years"]
    if c.jd.min_years is None:
        return r.na("The JD states no minimum years.")
    need = c.jd.min_years * 12 - float(c.cfg.get("experience.years_tolerance_months", 0))
    have = float(y["resume_months"])
    r.measured, r.threshold = f"{have:g} months", f"{need:g} months"
    if c.jd.min_years > 0 and not any(e.valid for e in c.res.experience):
        return r.unknown(f"The JD asks for {c.jd.min_years:g}+ years, but no job on the resume has dates that could be read.")
    if have < need:
        intern = f"; internships ({c.res.derived['internship_months']} months) are not counted under the strict profile" if c.res.derived["internship_months"] and c.cfg.strictness == "strict" else ""
        r.fail(f"The JD asks for {c.jd.min_years:g}+ years. Your dated roles total {c.res.derived['total_experience_years']} years ({have:g} months{intern}). Short by {need - have:g} months.",
               "Check that every role has month-and-year dates. If you are short, apply anyway only where the JD treats years as flexible.")


@rule("KO-02", "Minimum degree", "knockout", "critical", 0, "Taleo", needs_jd=True)
def ko_02(c, r):
    need = c.jd.degree_level
    if not need:
        return r.na("The JD states no degree.")
    have = c.res.derived["highest_level"]
    r.measured, r.threshold = have or "none recognised", need
    if not have:
        return r.unknown(f"The JD requires a {need} degree. No degree was recognised on your resume.")
    if LEVEL_RANK[have] < LEVEL_RANK[need]:
        msg = f"The JD requires a {need} degree. Your highest recognised degree is {have}."
        r.warn(msg + " The JD accepts equivalent experience.") if c.jd.degree_is_softened else r.fail(msg)


@rule("KO-03", "Required certification", "knockout", "critical", 0, "recruiter interviews (Enhancv)", needs_jd=True)
def ko_03(c, r):
    certs = [s for s in c.match["skills"] if s["type"] == "certification" and s["requirement"] == "required"]
    if not certs:
        return r.na("The JD requires no certification.")
    missing = [s["canonical"] for s in certs if s["status"] == "missing"]
    if missing:
        r.fail(f"The JD requires the certification '{missing[0]}'. It was not found on your resume.", "Add it if you hold it." )


def _cue_rule(rule_id, title, kind, severity):
    @rule(rule_id, title, "knockout", severity, 0, "Taleo, recruiter interviews; method PD", needs_jd=True)
    def fn(c, r, kind=kind):
        cues = _cues(c, kind)
        if not cues:
            return r.na("The JD does not mention this.")
        line = cues[0]["text"]
        if kind == "language":
            lang = re.search(r"(?i)(english|hindi|german|french|japanese|spanish|mandarin|arabic|kannada|tamil|telugu|marathi|bengali)", cues[0]["match"]).group(1)
            if lang.lower() == "english" or re.search(r"(?i)\b" + lang + r"\b", c.res.text):
                return
            return r.unknown(f"The JD asks for {lang}. It is not stated on your resume.")
        if kind == "location" and c.res.contact.get("location"):
            city = c.res.contact["location"].split(",")[0].strip()
            if city and re.search(r"(?i)\b" + re.escape(city) + r"\b", line):
                return
        r.unknown(f"The JD says: '{line[:160]}'. {NEED}")
    return fn


_cue_rule("KO-04", "Work authorisation or sponsorship", "work_auth", "critical")
_cue_rule("KO-05", "Location, relocation and work mode", "location", "high")
_cue_rule("KO-06", "Notice period", "notice", "high")


@rule("KO-07", "Employment gap longer than six months", "knockout", "high", 0, "Harvard Business School (2021)")
def ko_07(c, r):
    lim = int(c.cfg.get("experience.gap_months", 6))
    gaps = [g for g in c.res.derived["gaps"] if g["months"] > lim]
    if gaps:
        g = gaps[0]
        r.warn(f"There is a {g['months']}-month gap between '{g['before']}' and '{g['after']}'. A 2021 Harvard Business School study reported that about half of US companies filter out applicants on gaps over six months.",
               "Add what you did in that period if it is relevant.")


@rule("KO-08", "Currently out of work for over six months", "knockout", "high", 0, "Harvard Business School, Textkernel")
def ko_08(c, r):
    n = c.res.derived["months_since_last_role"]
    if n is not None and n > int(c.cfg.get("experience.gap_months", 6)):
        r.warn(f"Your last role ended {n} months before {c.as_of.isoformat()} and nothing is marked 'Present'.",
               "If you are still in that role, end its date range with 'Present'. Otherwise be ready to explain the gap.")


_cue_rule("KO-09", "Language requirement", "language", "medium")


@rule("KO-10", "Academic cut-off and batch", "knockout", "critical", 0, "India campus guides; patterns PD", needs_jd=True)
def ko_10(c, r):
    cues = _cues(c, "academic") + _cues(c, "batch")
    if not cues:
        return r.na("The JD sets no academic cut-off.")
    line = cues[0]["text"]
    m = re.search(r"(?i)(\d(?:\.\d{1,2})?)\s*(?:cgpa|gpa)|(?:cgpa|gpa)\D{0,12}(\d(?:\.\d{1,2})?)", line)
    grade = next((e.grade for e in c.res.education if e.level == "bachelor" and e.grade and e.grade["kind"] == "cgpa"), None)
    if m and grade:
        need = float(m.group(1) or m.group(2))
        r.measured, r.threshold = f"CGPA {grade['value']}", f"CGPA {need}"
        if grade["value"] < need:
            r.fail(f"The JD sets a cut-off: '{line[:120]}'. Your resume shows CGPA {grade['value']}.")
        return
    r.unknown(f"The JD sets a cut-off: '{line[:160]}'. {NEED}")


_cue_rule("KO-11", "Travel or shift requirement", "travel", "medium")

# ------------------------------------------------------------------------------------------------- search


@rule("LANG-05", "Acronym and spelled-out form both present", "search", "medium", 0, "Santa Clara, UC Berkeley, Taleo, Greenhouse")
def lang_05(c, r):
    if not c.search:
        return r.na()
    for p in c.search["acronym_pairs"]:
        if p["short_present"] != p["long_present"]:
            present, absent = (p["short_form"], p["long_form"]) if p["short_present"] else (p["long_form"], p["short_form"])
            r.note(f"'{present}' is present but '{absent}' is not",
                   f"Write both once: '{p['long_form'].title()} ({p['short_form']})'. No ATS documents automatic acronym expansion in search.",
                   term=p["canonical"])
    if c.jd is None and r.findings:
        r.severity = "info"


def _auto(c, ids):
    return [q for q in (c.search["queries"] if c.search else []) if q["origin"] == "auto" and q["id"].split(".")[0] in ids and q["result"]]


@rule("SRCH-01", "The JD title is findable as a phrase", "search", "medium", 0, "Taleo, Greenhouse, Jobscan", needs_jd=True)
def srch_01(c, r):
    q = _auto(c, {"A1"})
    if not q:
        return r.na("No JD title.")
    if not q[0]["result"]["literal"]:
        r.warn(f"A recruiter searching for {q[0]['query']} as an exact phrase would not find your resume.",
               "If the title describes your work accurately, use those exact words in your headline or summary.")


@rule("SRCH-02", "Automatic skill queries succeed", "search", "medium", 0, "Taleo, Greenhouse, Naukri", needs_jd=True)
def srch_02(c, r):
    for q in _auto(c, {"A2", "A3", "A5"}):
        if not q["result"]["literal"]:
            miss = [l["term"] for l in q["leaves"] if not l["literal"]]
            r.note(f"The search {q['query']} would miss your resume", f"Missing terms: {', '.join(miss)}." + TRUE)


@rule("SRCH-03", "Symbol-bearing terms have a plain variant", "search", "info", 0, "Taleo (punctuation not indexed); mitigation PD", needs_jd=True)
def srch_03(c, r):
    for s in c.match["skills"]:
        if s["status"] != "missing" and re.search(r"[+#./]", s["canonical"]):
            plain = [a for a in c.data.skills[s["canonical"]].aliases if re.fullmatch(r"[a-z0-9 ]+", a)]
            if plain and not any(re.fullmatch(r"[A-Za-z0-9 ]+", x) for x in s["resume_surfaces"]):
                r.note(f"'{s['canonical']}' contains punctuation that some search indexes drop",
                       f"Adding a plain variant ('{plain[0]}') once is a cheap precaution. This is an inference from Taleo's indexing rules, not a documented requirement.")


@rule("SRCH-04", "Single-letter skill names", "search", "info", 0, "Taleo; mitigation PD")
def srch_04(c, r):
    for canon in sorted(c.res.skills):
        if len(canon) == 1:
            r.note(f"'{canon}' is a single-letter skill name", f"Taleo ignores single letters in unquoted keyword searches. Write '{canon} programming' or '{canon} language' at least once.")


@rule("SRCH-05", "User queries succeed", "search", "medium", 0, "Taleo, Greenhouse")
def srch_05(c, r):
    qs = [q for q in (c.search["queries"] if c.search else []) if q["origin"] == "user"]
    if not qs:
        return r.na("No user query.")
    for q in qs:
        if q["parse_error"]:
            r.note(f"Query {q['query']} could not be parsed: {q['parse_error']}")
        elif not q["result"]["literal"]:
            r.note(f"Your query {q['query']} does not match", "Missing terms: " + ", ".join(l["term"] for l in q["leaves"] if not l["literal"]) + ".")


@rule("SRCH-06", "Matches that depend on a relaxed mode", "search", "info", 0, "Taleo")
def srch_06(c, r):
    if not c.search:
        return r.na()
    for l in c.search["term_table"]:
        if not l["literal"] and (l["punct_stripped"] or l["related_terms"]):
            mode = "punctuation-stripped" if l["punct_stripped"] else "related-terms"
            r.note(f"'{l['term']}' matches only under {mode} search", "A strict search would miss it. Use the exact term once.")
