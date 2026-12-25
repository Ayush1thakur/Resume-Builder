"""Load data/*.json into lookup structures and hash each file (spec §2.5)."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

from .textutil import TOKEN_RE, Trie, norm_heading, tokenize

SECTION_ALIASES = {"internships": "experience", "positions_of_responsibility": "volunteer",
                   "extracurricular": "volunteer"}
LEVEL_RANK = {"diploma": 1, "associate": 2, "bachelor": 3, "master": 4, "doctorate": 5}

SKILL_GROUP_LABELS = {
    "language": "Languages", "frontend": "Frameworks", "backend": "Frameworks", "mobile": "Frameworks",
    "database": "Databases", "data_engineering": "Data Engineering", "bi_analytics": "Analytics",
    "ml_ai": "Machine Learning", "llm_genai": "Machine Learning", "devops": "Cloud & DevOps",
    "cloud_aws": "Cloud & DevOps", "cloud_azure": "Cloud & DevOps", "cloud_gcp": "Cloud & DevOps",
    "cloud_general": "Cloud & DevOps", "testing": "Testing", "security": "Security",
    "os_tools": "Tools", "methodology": "Methodologies", "cs_fundamentals": "Core Concepts",
    "certification": "Certifications",
}


@dataclass
class Skill:
    canonical: str
    type: str                      # hard | soft | certification
    category: str
    aliases: list[str]
    ambiguous: frozenset[str] = frozenset()
    hints: frozenset[str] = frozenset()


@dataclass
class DataBundle:
    stamps: list[dict] = field(default_factory=list)
    protected: frozenset[str] = frozenset()
    skills: dict[str, Skill] = field(default_factory=dict)
    skill_trie: Trie = field(default_factory=Trie)
    degree_trie: Trie = field(default_factory=Trie)
    weak_trie: Trie = field(default_factory=Trie)
    buzz_trie: Trie = field(default_factory=Trie)
    casing_trie: Trie = field(default_factory=Trie)
    forms: dict[str, tuple[str, str]] = field(default_factory=dict)      # token -> (canonical past, form)
    verb_forms: dict[str, dict] = field(default_factory=dict)            # past -> {base,present,gerund}
    verb_categories: dict[str, list[str]] = field(default_factory=dict)  # past -> categories
    category_verbs: dict[str, list[str]] = field(default_factory=dict)
    british: dict[str, str] = field(default_factory=dict)                # british form -> american past
    headings: dict[str, tuple[str, str, str]] = field(default_factory=dict)  # norm -> (type, list, raw key)
    standard_heading: dict[str, str] = field(default_factory=dict)
    safe_fonts: frozenset[str] = frozenset()
    risky_fonts: frozenset[str] = frozenset()
    soft_names: frozenset[str] = frozenset()

    def toks(self, text: str):
        return tokenize(text, self.protected)


PREFERRED_HEADING = {
    "summary": "Summary", "experience": "Work Experience", "education": "Education", "skills": "Skills",
    "projects": "Projects", "certifications": "Certifications", "awards": "Awards",
    "publications": "Publications", "languages": "Languages", "volunteer": "Volunteer Experience",
    "interests": "Interests", "references": "References", "personal_details": "Personal Details",
    "contact": "Contact",
}


def load_data(data_dir: str | Path) -> DataBundle:
    d = Path(data_dir)
    b = DataBundle()
    raw: dict[str, dict] = {}
    for name in ("action_verbs", "weak_phrases", "buzzwords", "section_headings", "skill_aliases",
                 "soft_skills", "tech_term_casing", "ats_safe_fonts", "degrees"):
        path = d / f"{name}.json"
        if not path.exists():
            raise FileNotFoundError(f"Missing data file: {path}")
        data = path.read_bytes()
        raw[name] = json.loads(data.decode("utf-8"))
        b.stamps.append({"name": path.name, "version": raw[name].get("version"),
                         "sha256": hashlib.sha256(data).hexdigest()})

    # Protected tokens: dotted or apostrophe tokens that appear in a dictionary entry.
    prot: set[str] = set()

    def protect(text: str) -> None:
        for m in TOKEN_RE.finditer(text.lower()):
            if "." in m.group()[1:] or "'" in m.group():
                prot.add(m.group())

    for s in raw["skill_aliases"]["skills"]:
        protect(s["canonical"])
        for a in s["aliases"]:
            protect(a)
    for k, v in raw["tech_term_casing"]["terms"].items():
        protect(k)
        protect(v)
    for g in raw["degrees"]["degrees"]:
        protect(g["canonical"])
        for a in g["aliases"]:
            protect(a)
    b.protected = frozenset(prot)

    # Skills
    for s in sorted(raw["skill_aliases"]["skills"], key=lambda x: x["canonical"].casefold()):
        typ = "certification" if s.get("category") == "certification" else "hard"
        sk = Skill(s["canonical"], typ, s.get("category", ""), sorted(set(s["aliases"])),
                   frozenset(s.get("ambiguous_aliases", []) if s.get("requires_context") else []),
                   frozenset(h.lower() for h in s.get("context_hint", [])))
        b.skills[sk.canonical] = sk
        for surf in {sk.canonical.lower(), *sk.aliases}:
            b.skill_trie.add([t.text for t in b.toks(surf)],
                             {"canonical": sk.canonical, "surface": surf,
                              "kind": "canonical" if surf == sk.canonical.lower() else "alias"})
    soft = set()
    for name in sorted(raw["soft_skills"]["skills"]):
        canon = name[0].upper() + name[1:]
        soft.add(canon)
        if canon not in b.skills:
            b.skills[canon] = Skill(canon, "soft", "soft", [name])
            b.skill_trie.add([t.text for t in b.toks(name)],
                             {"canonical": canon, "surface": name, "kind": "canonical"})
    b.soft_names = frozenset(soft)

    # Degrees
    for g in raw["degrees"]["degrees"]:
        for surf in {g["canonical"].lower(), *g["aliases"]}:
            b.degree_trie.add([t.text for t in b.toks(surf)],
                              {"canonical": g["canonical"], "level": g["level"], "surface": surf})

    # Verbs
    av = raw["action_verbs"]
    for cat, verbs in av["categories"].items():
        b.category_verbs[cat] = sorted(verbs)
        for v in verbs:
            b.verb_categories.setdefault(v, []).append(cat)
    for past, f in av.get("lemmas", {}).items():
        b.verb_forms[past] = f
        b.forms.setdefault(past, (past, "past"))
    for past, f in av.get("lemmas", {}).items():
        b.forms.setdefault(f["base"], (past, "base"))
        b.forms.setdefault(f["present"], (past, "third_person"))
        b.forms.setdefault(f["gerund"], (past, "gerund"))
    for brit, f in av.get("british_variants", {}).items():
        canon = f["canonical"]
        b.british[brit] = canon
        b.forms.setdefault(brit, (canon, "past"))
        b.forms.setdefault(f["base"], (canon, "base"))
        b.forms.setdefault(f["present"], (canon, "third_person"))
        b.forms.setdefault(f["gerund"], (canon, "gerund"))

    # Phrase lists (hyphen and space are equal because the tokenizer splits on hyphens)
    for item in raw["weak_phrases"]["items"]:
        b.weak_trie.add([t.text for t in b.toks(item["phrase"])], item)
    for item in raw["buzzwords"]["items"]:
        if all(c.isalnum() or c in " -'" for c in item["phrase"]):
            b.buzz_trie.add([t.text for t in b.toks(item["phrase"])], item)
    for key, val in raw["tech_term_casing"]["terms"].items():
        b.casing_trie.add([t.text for t in b.toks(key)], {"key": key, "canonical": val})

    # Section headings
    for key, lists in raw["section_headings"]["sections"].items():
        typ = SECTION_ALIASES.get(key, key)
        for which in ("standard", "avoid"):
            for h in lists.get(which, []):
                b.headings.setdefault(norm_heading(h), (typ, which, key))
    b.headings.setdefault("declaration", ("declaration", "standard", "declaration"))
    b.standard_heading = dict(PREFERRED_HEADING)

    b.safe_fonts = frozenset(raw["ats_safe_fonts"]["fonts"])
    b.risky_fonts = frozenset(raw["ats_safe_fonts"].get("risky", []))
    return b
