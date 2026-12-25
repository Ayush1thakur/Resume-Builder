"""How the resume looks: an audit of the uploaded file's layout, and the style the tool lays a resume out in.

`audit` turns the measured layout facts and the layout and typography rules into a visual score with findings.
`Style` is everything the renderers may vary. A style changes how the resume looks and in which order its
sections come; it can never change a word. `validate_plan` is the gate every proposed style passes through,
whether it came from the rules below or from the format agent in agents.py.
"""
from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass, field

FONTS = ["Calibri", "Arial", "Helvetica", "Georgia", "Garamond", "Cambria", "Times New Roman", "Verdana", "Tahoma"]
SERIF = {"Georgia", "Garamond", "Cambria", "Times New Roman"}
RANGES = {"body_pt": (10.0, 12.0, 0.5), "margin_in": (0.5, 1.0, 0.05), "line_spacing": (1.0, 1.3, 0.05)}      # low, high, step
PAGE_IN = (8.27, 11.69)                                                    # A4
# Sections that close a resume. The order of the others comes from the section-order rule (SEC-05), so the two cannot disagree.
LAST = ["languages", "interests", "personal_details", "references", "declaration"]
VISUAL_CATEGORIES = ("layout", "typography")
ALSO_VISUAL = {"SEC-05", "LEN-01", "LEN-04", "LEN-06", "LEN-08"}           # section order, page count, bullets per job, bullet length
WEIGHT = {"critical": 20, "high": 12, "medium": 7, "low": 3, "info": 0}


@dataclass
class Style:
    font: str = "Calibri"
    body_pt: float = 10.5
    margin_in: float = 0.75
    line_spacing: float = 1.0
    heading_caps: bool = True
    heading_rule: bool = True
    section_order: list[str] = field(default_factory=list)                 # empty: keep the order of the resume

    def public(self) -> dict:
        return asdict(self) | {"serif": self.font in SERIF}


def _snap(value, low: float, high: float, step: float, default: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return default
    return round(min(high, max(low, round(value / step) * step)), 2)


def validate_plan(plan: object, sections: list[str]) -> tuple[Style, list[str]]:
    """Turn whatever was proposed into a style that is safe to render. Returns the style and what had to be corrected.

    Nothing outside the allowed fonts and ranges survives, and the section order always ends up as exactly the
    sections the resume has, each once: a plan cannot drop a section, repeat one or invent one.
    """
    d, notes, p = Style(), [], plan if isinstance(plan, dict) else {}
    font = next((f for f in FONTS if isinstance(p.get("font"), str) and f.lower() == p["font"].strip().lower()), None)
    if font is None and p.get("font") is not None:
        notes.append(f"The font {str(p.get('font'))[:40]!r} is not on the list of fonts resume parsers read reliably; {d.font} is used.")
    num = {}
    for key, (low, high, step) in RANGES.items():
        num[key] = _snap(p.get(key), low, high, step, getattr(d, key))
        if isinstance(p.get(key), (int, float)) and not isinstance(p.get(key), bool) and math.isfinite(p[key]) and not low <= p[key] <= high:
            notes.append(f"{key} {p[key]:g} is outside {low:g}-{high:g}; {num[key]:g} is used.")
    present = [s for s in dict.fromkeys(sections) if s != "contact"]
    asked = [s for s in dict.fromkeys(x for x in (p.get("section_order") or []) if isinstance(x, str)) if s in present] \
        if isinstance(p.get("section_order"), list) else []
    unknown = [str(x)[:30] for x in (p.get("section_order") or []) if x not in present and x != "contact"] if isinstance(p.get("section_order"), list) else []
    if unknown:
        notes.append(f"Sections the resume does not have were ignored: {', '.join(unknown[:5])}.")
    order = asked + [s for s in present if s not in asked]
    flag = lambda k: p[k] if isinstance(p.get(k), bool) else getattr(d, k)
    return Style(font or d.font, num["body_pt"], num["margin_in"], num["line_spacing"], flag("heading_caps"), flag("heading_rule"), order), notes


def reorder(items: list[dict], style: Style | None) -> list[dict]:
    """The items with their sections in the style's order. Every item is kept; order inside a section is untouched."""
    if not style or not style.section_order:
        return items
    rank = {s: i for i, s in enumerate(style.section_order)}
    seen = [s for s in dict.fromkeys(it["section"] for it in items)]
    pos = {s: (0 if s == "contact" else 1 + rank.get(s, len(rank) + seen.index(s))) for s in seen}
    return sorted(items, key=lambda it: pos[it["section"]])            # sorted() is stable


def estimate_pages(items: list[dict], style: Style) -> dict:
    """Roughly how many pages the items fill in this style. An estimate from character counts, not a real typesetting."""
    usable_w = PAGE_IN[0] - 2 * style.margin_in
    usable_h = (PAGE_IN[1] - 2 * style.margin_in) * 72
    per_line = max(20, int(usable_w * 72 / (style.body_pt * (0.5 if style.font in SERIF or style.font == "Calibri" else 0.54))))
    line_h = style.body_pt * 1.22 * style.line_spacing
    used = 0.0
    for it in items:
        text = it["text"]
        if it["role"] == "heading":
            used += line_h * 1.15 + 13
        elif it["role"] == "contact" and used == 0:
            used += 18 * 1.3 + 2
        else:
            width = per_line - (4 if it.get("bullet") else 0)
            used += max(1, math.ceil(len(text) / width)) * line_h + (5 if it["role"] == "entry_header" else 1 if it.get("bullet") else 0)
    pages = max(1, math.ceil(used / usable_h - 0.02))
    last_fill = (used - (pages - 1) * usable_h) / usable_h
    return {"pages": pages, "last_page_fill": round(max(0.0, min(1.0, last_fill)), 2), "page_equivalents": round(used / usable_h, 2)}


def audit(report: dict) -> dict:
    """How the uploaded file looks, from its measured layout. `judged` is False for files with no layout of their own."""
    lay, kind = report["parsed"]["layout"], report["inputs"].get("file_type")
    judged = kind in ("pdf", "docx")
    findings = []
    for r in report["rule_results"]:
        if r["status"] in ("warn", "fail") and (r["category"] in VISUAL_CATEGORIES or r["rule_id"] in ALSO_VISUAL):
            needs_layout = r["category"] in VISUAL_CATEGORIES or r["rule_id"] == "LEN-01"
            if needs_layout and not judged:
                continue
            findings.append({"rule_id": r["rule_id"], "title": r["title"], "severity": r["severity"], "status": r["status"], "message": r["message"],
                             # the rebuild fixes what is about fonts, sizes, columns, margins and order; it cannot shorten or split a bullet
                             "fixed_by_layout": r["category"] in VISUAL_CATEGORIES or r["rule_id"] == "SEC-05"})
    score = max(0, 100 - sum(WEIGHT.get(f["severity"], 3) * (1 if f["status"] == "fail" else 0.5) for f in findings))
    facts = {"file_type": kind, "pages": lay.get("page_count"), "columns": max(lay.get("columns_per_page") or [1]) if judged else None,
             "fonts": [f["family"] if isinstance(f, dict) else f for f in (lay.get("fonts") or [])][:6], "body_pt": lay.get("body_font_size"),
             "margins_in": lay.get("margins_in"), "tables": lay.get("tables"), "images": lay.get("images")}
    return {"judged": judged, "score": round(score), "findings": findings, "facts": facts}


def outline(report: dict) -> list[dict]:
    """The shape of the resume without any of its words: what the format agent is given to design for."""
    lines = report["parsed"]["lines"]
    out = []
    for s in report["parsed"]["sections"]:
        own = [ln for ln in lines if ln["section"] == s["type"]]
        bullets = [ln for ln in own if ln["role"] == "bullet"]
        out.append({"section": s["type"], "lines": len(own), "bullets": len(bullets), "words": s["words"],
                    "longest_bullet_chars": max((len(ln["text"]) for ln in bullets), default=0)})
    return out


def baseline_plan(report: dict, items: list[dict]) -> tuple[dict, list[dict]]:
    """A sound layout chosen by rules alone: standard section order for the career stage, and a size that fills whole pages."""
    from .rules.quality import ORDER
    stage = report["parsed"]["derived"].get("career_stage") or "experienced"
    present = [s for s in dict.fromkeys(it["section"] for it in items) if s != "contact"]
    want = ORDER["campus" if report["inputs"].get("region") == "india_campus" else stage if stage in ORDER else "experienced"]
    order = [s for s in want if s in present]
    order += [s for s in present if s not in order and s not in LAST]
    order += [s for s in LAST if s in present and s not in order]
    reasons = []
    if order != present:
        reasons.append({"setting": "section_order", "reason": f"The usual order for {'a recent graduate' if stage == 'fresher' else 'an experienced candidate'}: what a recruiter looks for first comes first."})
    # Try the roomiest setting first and tighten only as far as needed to avoid a nearly empty last page.
    ladder = [(11.0, 0.9, 1.1), (11.0, 0.75, 1.05), (10.5, 0.75, 1.0), (10.5, 0.6, 1.0), (10.0, 0.6, 1.0), (10.0, 0.5, 1.0)]
    chosen, best = ladder[2], None
    for pt, margin, spacing in ladder:
        est = estimate_pages(items, Style(body_pt=pt, margin_in=margin, line_spacing=spacing))
        orphan = est["pages"] > 1 and est["last_page_fill"] < 0.25        # a few lines alone on a last page
        tight = est["last_page_fill"] > 0.93                              # the estimate is rough: leave room so nothing spills over
        if best is None or (est["pages"], orphan or tight) < best:
            best, chosen = (est["pages"], orphan or tight), (pt, margin, spacing)
        if not orphan and not tight:
            break
    if chosen != ladder[2]:
        roomy = chosen[0] > 10.5 or chosen[1] > 0.75
        reasons.append({"setting": "body_pt", "reason": "There is room on the page, so the text is set larger with wider margins." if roomy
                        else "Slightly smaller text and margins keep the resume from spilling a few lines onto another page."})
    return {"font": "Calibri", "body_pt": chosen[0], "margin_in": chosen[1], "line_spacing": chosen[2], "heading_caps": True,
            "heading_rule": True, "section_order": order}, reasons


def words_of(items: list[dict]) -> list[str]:
    """Every word of the items, sorted: two layouts of the same resume must give the same list."""
    return sorted(w for it in items for w in re.findall(r"[a-z0-9]+", it["text"].lower()))
