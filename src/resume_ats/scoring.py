"""Scores, the A–D grade and the overall formula, in exact arithmetic (spec §8)."""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

from .config import Config, F
from .rules.base import Result

COMPONENT_LABELS = {
    "hard_required": "Required hard skills", "hard_preferred": "Preferred hard skills", "title": "Job title",
    "experience_years": "Years of experience", "education": "Education", "soft_skills": "Soft skills",
    "other_keywords": "Other keywords", "placement_recency": "Placement and recency",
}


def q(value: Fraction, places: int = 1) -> str:
    d = Decimal(value.numerator) / Decimal(value.denominator)
    return str(d.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP))


def band(cfg: Config, score: Fraction) -> str:
    for b in cfg.get("overall.bands"):
        if score >= F(b["min"]):
            return b["label"]
    return "weak"


def score_block(results: list[Result], cfg: Config, which: str, skip: str | None = None) -> dict:
    """Parseability or Quality: per-category capped deductions, then ceilings (§8.2)."""
    caps = {k: F(v) for k, v in cfg.get(f"scores.{which}.categories").items()}
    lost = {k: Fraction(0) for k in caps}
    for r in results:
        if r.counts_in == which and r.rule_id != skip and r.category in lost:
            lost[r.category] += r.points_lost
    cats, total = [], Fraction(0)
    for name, cap in caps.items():
        l = min(cap, lost[name])
        total += l
        cats.append({"name": name, "max_points": q(cap), "points_lost": q(l, 2),
                     "sub_score": q(100 * (1 - l / cap)) if cap else "100.0"})
    raw = 100 - total
    score, applied = raw, []
    for rid, limits in (cfg.get("scores.ceilings") or {}).items():
        if which in limits and rid != skip and any(r.rule_id == rid and r.status == "fail" for r in results):
            applied.append({"rule_id": rid, "ceiling": str(limits[which])})
            score = min(score, F(limits[which]))
    return {"value": score, "score": q(score), "band": band(cfg, score), "categories": cats,
            "ceilings_applied": applied, "score_before_ceilings": q(raw)}


def jd_components(m: dict, stage: str, cfg: Config) -> dict[str, Fraction | None]:
    """Sub-scores in 0..1; None when the JD gives nothing to score for that component (§8.3)."""
    def coverage(items, weighted=True):
        items = [s for s in items if not s["excluded"]]
        if not items:
            return None
        if not weighted:
            return sum((s["credit"] for s in items), Fraction(0)) / len(items)
        tot = sum((s["weight"] for s in items), Fraction(0))
        return sum((s["weight"] * s["credit"] for s in items), Fraction(0)) / tot if tot else None

    req = [s for s in m["skills"] if s["requirement"] != "preferred"]
    pref = [s for s in m["skills"] if s["requirement"] == "preferred"]
    place = {k: F(v) for k, v in cfg.get("jd_match.placement").items()}
    hard_req = [s for s in req if s["type"] == "hard" and not s["excluded"]]
    matched = [s for s in hard_req if s["status"] in ("exact", "alias")]
    pr = None
    if hard_req:
        vals = []
        for s in matched:
            lvl = s["evidence_level"] or "skills_list_only"
            p = Fraction(1) if (lvl == "project" and stage == "fresher") else place.get(lvl, Fraction(0))
            rec = Fraction(1) if (s["is_recent"] or (lvl == "project" and stage == "fresher")) else Fraction(0)
            vals.append(p / 2 + rec / 2)
        pr = sum(vals, Fraction(0)) / len(vals) if vals else Fraction(0)
    return {
        "hard_required": coverage(req), "hard_preferred": coverage(pref),
        "title": m["title"]["score"] if m["title"]["applicable"] else None,
        "experience_years": m["years"]["score"] if m["years"]["applicable"] else None,
        "education": m["education"]["score"] if m["education"]["applicable"] else None,
        "soft_skills": coverage(m["soft_skills"], weighted=False),
        "other_keywords": coverage(m["other_keywords"]),
        "placement_recency": pr,
    }


def jd_score(m: dict, stage: str, cfg: Config, multiplier: Fraction) -> dict | None:
    subs = jd_components(m, stage, cfg)
    defaults = {k: F(v) for k, v in cfg.get("jd_match.weights").items()}
    total = sum((defaults[k] for k, v in subs.items() if v is not None), Fraction(0))
    if not total:
        return None
    comps, raw = [], Fraction(0)
    for name, default in defaults.items():
        sub = subs.get(name)
        used = default / total if sub is not None else Fraction(0)
        contrib = 100 * used * (sub or 0)
        raw += contrib
        comps.append({"name": name, "label": COMPONENT_LABELS[name], "default_weight": q(default, 0),
                      "weight_used": q(used, 4), "sub_score": q(sub, 4) if sub is not None else None,
                      "contribution": q(contrib, 2), "applicable": sub is not None})
    score = raw * multiplier
    return {"value": score, "score": q(score), "band": band(cfg, score), "components": comps,
            "stuffing_multiplier": q(multiplier, 2), "score_before_multiplier": q(raw)}


def coverage_grade(m: dict, jd, cfg: Config, results: list[Result]) -> dict:
    """Required vs preferred qualification coverage and the A–D grade (§8.4)."""
    status = {r.rule_id: r.status for r in results}
    lenient = cfg.strictness == "lenient"
    inferred = not jd.has_explicit_requirement_split
    basic, preferred = [], []

    def skill_q(s):
        met = s["status"] in ("exact", "alias") or (lenient and s["status"] == "stem")
        ev = "not found" if s["status"] == "missing" else f"{s['status']} match" + (f" ({', '.join(s['where'][:3])})" if s["where"] else "")
        return {"kind": "certification" if s["type"] == "certification" else "skill", "label": s["jd_surface"],
                "met": met, "evidence": ev, "value": s["credit"], "weight": s["weight"]}

    for s in m["skills"]:
        if s["excluded"]:
            continue
        if s["requirement"] == "required" or (inferred and s["requirement"] == "unspecified"):
            basic.append(skill_q(s))
        elif s["requirement"] == "preferred":
            preferred.append(skill_q(s))
    if jd.min_years is not None and m["years"]["overall_ratio"] is not None:
        basic.append({"kind": "years", "label": f"{jd.min_years:g}+ years of experience", "met": status.get("KO-01") == "pass",
                      "evidence": f"{float(m['years']['resume_months']):g} months in dated roles",
                      "value": m["years"]["overall_ratio"], "weight": Fraction(1)})
    if jd.degree_level:
        basic.append({"kind": "degree", "label": f"{jd.degree_level.title()} degree", "met": status.get("KO-02") in ("pass", "warn"),
                      "evidence": m["education"]["resume_level"] or "no degree recognised",
                      "value": m["education"]["level_score"], "weight": Fraction(1)})
    b_met, p_met = sum(x["met"] for x in basic), sum(x["met"] for x in preferred)
    allq = basic + preferred
    avg = sum((x["value"] for x in allq), Fraction(0)) / len(allq) if allq else Fraction(0)
    most = F(cfg.get("grade.most_fraction"))
    if not basic:
        grade, reason = None, "The JD states no basic qualifications."
    else:
        basic_all = b_met == len(basic)
        pref_most = not preferred or Fraction(p_met, len(preferred)) > most
        if basic_all and pref_most and avg >= F(cfg.get("grade.a_min_average")):
            grade, reason = "A", "Meets all basic qualifications and most preferred ones, with a high average match."
        elif basic_all:
            grade, reason = "B", "Meets all basic qualifications."
        elif Fraction(b_met, len(basic)) > most:
            grade, reason = "C", f"Meets most but not all basic qualifications ({b_met} of {len(basic)})."
        else:
            grade, reason = "D", f"Does not meet most basic qualifications ({b_met} of {len(basic)})."
    wp = sum((x["weight"] for x in preferred), Fraction(0))
    out = lambda xs: [{k: v for k, v in x.items() if k not in ("value", "weight")} for x in xs]
    return {"grade": grade, "grade_reason": reason, "inferred_split": inferred, "basic": out(basic),
            "preferred": out(preferred), "basic_met": b_met, "basic_total": len(basic), "preferred_met": p_met,
            "preferred_total": len(preferred), "average_match": q(avg, 2),
            "taleo_style": {"meets_required": bool(basic) and b_met == len(basic), "assets_met": p_met,
                            "assets_total": len(preferred),
                            "result_pct": q(100 * sum((x["weight"] for x in preferred if x["met"]), Fraction(0)) / wp, 0) if wp else None}}


def overall(cfg: Config, p: dict, qual: dict, jd: dict | None, results: list[Result]) -> dict:
    key = "weights_with_jd" if jd else "weights_without_jd"
    w = {k: F(v) for k, v in cfg.get(f"overall.{key}").items()}
    score = w["parseability"] * p["value"] + w["quality"] * qual["value"] + (w["jd_match"] * jd["value"] if jd else 0)
    applied = []
    for rid, limits in (cfg.get("scores.ceilings") or {}).items():
        if "overall" in limits and any(r.rule_id == rid and r.status == "fail" for r in results):
            applied.append({"rule_id": rid, "ceiling": str(limits["overall"])})
            score = min(score, F(limits["overall"]))
    formula = " + ".join(f"{float(v):.2f} × {k.replace('_', ' ')}" for k, v in w.items())
    return {"value": score, "score": q(score), "band": band(cfg, score), "formula": formula,
            "weights": {k: q(v, 2) for k, v in w.items()}, "ceilings_applied": applied}
