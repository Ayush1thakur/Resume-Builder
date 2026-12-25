"""Job-description parsing: segments, title, years, degree, weighted skills, keywords, knockout cues (spec §5)."""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from fractions import Fraction

from .config import Config, F
from .datafiles import LEVEL_RANK, DataBundle
from .parse_resume import RX_BULLET, SENIORITY, _degree, has_headword
from .skills import find_skills
from .textutil import STOPWORDS, norm_heading, normalize, stem

JD_HEADINGS = {
    "required": ["requirements", "required qualifications", "minimum qualifications", "basic qualifications",
                 "must have", "must haves", "what you need", "what we are looking for", "what were looking for",
                 "who you are", "skills required", "required skills", "essential", "eligibility",
                 "eligibility criteria", "you have", "qualifications", "key skills", "mandatory skills",
                 "what you bring", "skills and qualifications", "required experience", "technical skills",
                 "skills"],
    "preferred": ["preferred qualifications", "preferred skills", "nice to have", "good to have", "bonus",
                  "bonus points", "plus", "desired", "desired skills", "desirable", "its a plus if",
                  "additional qualifications", "preferred", "nice to haves", "good to haves"],
    "responsibilities": ["responsibilities", "key responsibilities", "roles and responsibilities",
                         "what you will do", "what youll do", "the role", "role overview", "duties", "day to day",
                         "job description", "about the role", "your role", "job responsibilities",
                         "role and responsibilities", "what you ll do"],
    "about": ["about us", "about the company", "who we are", "our company", "company overview", "our story",
              "about the team"],
    "benefits": ["benefits", "perks", "compensation", "what we offer", "why join us", "salary",
                 "perks and benefits"],
    "eeo": ["equal opportunity", "equal employment opportunity", "diversity and inclusion"],
}
_HEAD = sorted(((norm_heading(h), kind) for kind, hs in JD_HEADINGS.items() for h in hs),
               key=lambda x: -len(x[0]))
CUE_REQUIRED = re.compile(r"(?i)\b(must|required|mandatory|essential|minimum|need to|needs to|should have|"
                          r"strong (?:knowledge|experience|proficiency))\b")
CUE_PREFERRED = re.compile(r"(?i)\b(preferred|nice to have|good to have|plus|bonus|desirable|ideally|"
                           r"familiarity with|exposure to|a plus|an advantage|optional)\b")
RX_TITLE_LABEL = re.compile(r"(?i)^\s*(job title|position|role|designation|title)\s*[:\-–]\s*(.+)$")
RX_YEARS = re.compile(r"(?i)(?P<min>\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten)\s*(?:\+|plus)?"
                      r"\s*(?:(?:-|–|to)\s*(?P<max>\d{1,2}))?\s*\+?\s*(?:years?|yrs?)"
                      r"(?:\s+of)?(?:\s+(?:relevant|professional|hands[- ]on|work|working|industry|total|overall))?"
                      r"(?:\s*(?:experience|exp)\b)?")
RX_DECADE = re.compile(r"(?i)\b(a|one|two)\s+decades?(?:\s+of)?(?:\s+(?:relevant|professional|hands[- ]on|work|industry))?(?:\s*experience\b)?")
# A number of years that is not a requirement on the candidate: the candidate's age, the company's history.
RX_YEARS_NOT_EXPERIENCE = re.compile(r"(?i)\s*(?:old\b|(?:of )?age\b|young\b|ago\b|(?:of\s+)?(?:history|existence|operations?|heritage|legacy)\b|in (?:business|operation|the (?:market|industry|business))\b)")
RX_EXPERIENCE_AFTER = re.compile(r"(?i)\s*(?:of\s+)?(?:[a-z-]+\s+){0,2}(?:experience|exp\b)")
RX_EXPERIENCE_BEFORE = re.compile(r"(?i)\bexperience\s*(?:[:\-–(]|of|is|required)?\s*(?:at least|minimum(?: of)?|min\.?)?\s*$")
# "no", "not" and the like, except where they do not negate what follows ("not limited to", "no less than").
RX_NEGATOR = re.compile(r"(?i)\b(?:no|not|never|without|don'?t|doesn'?t|won'?t)\b(?!\s+(?:only|just|limited|less|fewer|later|more|necessarily)\b)")
RX_NEG_GAP = re.compile(r"[\s,/&]*(?:[A-Za-z'-]+[\s,/&:]*){0,3}")
RX_NEG_AFTER = re.compile(r"(?i)(?:[\s,/&]|\b(?:and|or|experience|knowledge|skills?|expertise)\b)*(?:(?:is|are)\s+not|isn'?t|aren'?t|not)\s+"
                          r"(?:strictly |absolutely |really )?(?:required|needed|necessary|mandatory|essential|a must|a requirement|expected|used|important)\b")
RX_LIST_SEP = re.compile(r"(?i)[\s,/&]*(?:(and/or|or|and)\s*)?")
RX_ALT_LEAD = re.compile(r"(?i)(?:\b(?:one|any) of|\beither|\bat least one(?: of)?|\bsuch as|\be\.g\.?|\bfor example|\blike)[\s:,(]*$")
# A place name after a location cue is where the job is, not a keyword to put on the resume.
RX_PLACE = re.compile(r"(?i:\brelocat\w+(?:\s+to)?|\bbased (?:in|out of)|\blocated (?:in|at)|\blocation\s*:|\boffice in)\s+((?:[A-Z][\w-]*(?:,\s*|\s+|/)?){1,5})")
_WORDNUM = {w: i + 1 for i, w in enumerate("one two three four five six seven eight nine ten".split())}
RX_DEGREE_GENERIC = {
    "bachelor": re.compile(r"(?i)\b(bachelor'?s?|undergraduate degree|graduate degree|graduation|graduate)\b"),
    "master": re.compile(r"(?i)\b(master'?s?|post[- ]?graduate|post[- ]?graduation|pg degree)\b"),
    "doctorate": re.compile(r"(?i)\b(ph\.?\s?d|doctorate|doctoral)\b"),
}
KO_CUES = {
    "work_auth": r"(?i)work authori[sz]ation|authori[sz]ed to work|right to work|visa sponsorship|sponsorship|work permit|work visa|citizens?(?:hip)?\b|green card|h-?1b|security clearance",
    "location": r"(?i)\bon-?site\b|\bhybrid\b|\bremote\b|\brelocat\w+|\bbased (?:in|out of)\b|\bmust be located\b|\bwork from office\b|\bWFO\b|\bjob location\b|\blocation\s*:",
    "notice": r"(?i)notice period|immediate joiners?|join(?:ing)? (?:immediately|within \d+\s*(?:days?|weeks?))|serving notice|(?:\d+)\s*days?\s*notice",
    "travel": r"(?i)willing(?:ness)? to travel|travel (?:up to )?\d+\s?%|night shifts?|rotational shifts?|shift timings?",
    "language": r"(?i)\b(?:fluent|fluency|proficien\w+|native)\s+(?:in\s+)?(english|hindi|german|french|japanese|spanish|mandarin|arabic|kannada|tamil|telugu|marathi|bengali)\b",
    "academic": r"(?i)(\d(?:\.\d{1,2})?)\s*(?:cgpa|gpa)\b|\b(?:cgpa|gpa)\s*(?:of|>=|≥|above|minimum|min\.?)?\s*(\d(?:\.\d{1,2})?)|(\d{2})\s?%\s*(?:and above|or above|or more|throughout|aggregate|minimum)|no (?:active |standing )?backlogs?",
    "batch": r"(?i)\b(20\d{2})(?:\s*(?:/|,|and|or|&)\s*(20\d{2}))*\s*(?:batch|pass(?:ed)?[- ]?outs?|graduates?|graduating)",
}
KO_CUES = {k: re.compile(v) for k, v in KO_CUES.items()}


@dataclass
class JD:
    text: str
    sha256: str
    lines: list[str]
    title_raw: str | None = None
    title_normalised: str | None = None
    title_source: str = "none"
    segments: list[dict] = field(default_factory=list)
    min_years: float | None = None
    max_years: float | None = None
    years_source_text: str | None = None
    per_skill_years: dict[str, float] = field(default_factory=dict)
    degree_level: str | None = None
    degree_preferred_level: str | None = None
    degree_fields: list[str] = field(default_factory=list)
    degree_is_softened: bool = False
    skills: list[dict] = field(default_factory=list)
    soft_skills: list[dict] = field(default_factory=list)
    certifications: list[dict] = field(default_factory=list)
    other_keywords: list[dict] = field(default_factory=list)
    knockout_cues: list[dict] = field(default_factory=list)
    has_explicit_requirement_split: bool = False
    excluded_lines: int = 0
    not_needed: list[str] = field(default_factory=list)      # skills the JD names only to say they are not needed
    warnings: list[str] = field(default_factory=list)


def normalise_title(title: str) -> str:
    t = title.casefold()
    t = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", t)
    t = re.split(r"\s-\s|\s\|\s|,", t)[0]
    t = re.sub(r"\b[a-z]{0,3}\d{3,}\b", " ", t)
    t = re.sub(r"\s+(?:i{1,3}|iv|v|l\d|[1-5])\s*$", " ", t)
    ws = [w for w in re.findall(r"[a-z0-9+#./-]+", t) if w.strip(".") not in SENIORITY]
    return " ".join(ws).strip()


def _heading_kind(line: str) -> str | None:
    if RX_BULLET.match(line) or len(line.split()) > 8:
        return None
    norm = norm_heading(line.rstrip(": "))
    for h, kind in _HEAD:
        if norm == h or (norm.startswith(h + " ") and (line.rstrip().endswith(":") or len(norm.split()) <= len(h.split()) + 2)):
            return kind
    return None


def _negated(sent: str, hits: list[dict]) -> set[int]:
    """Indexes of the hits the sentence rules out: "no X required", "X is not needed", "we do not use X", "A (not B)"."""
    blank = list(sent)
    for h in hits:
        blank[h["start"]:h["end"]] = " " * (h["end"] - h["start"])
    blank = "".join(blank)
    negators = [m.end() for m in RX_NEGATOR.finditer(blank)]
    out = set()
    for n, h in enumerate(hits):
        before = [e for e in negators if e <= h["start"]]
        if (before and RX_NEG_GAP.fullmatch(blank, before[-1], h["start"])) or RX_NEG_AFTER.match(blank, h["end"]):
            out.add(n)
    return out


def _alternatives(sent: str, hits: list[dict], skip: set[int]) -> list[list[int]]:
    """Runs of skills of which any one will do: "AWS, Azure or GCP", "one of: Java, Python, C++"."""
    top = []
    for n, h in sorted(enumerate(hits), key=lambda x: (x[1]["start"], -x[1]["end"])):
        if n not in skip and h["type"] != "soft" and not (top and h["start"] < hits[top[-1]]["end"]):
            top.append(n)
    runs, run, words = [], [], set()

    def close():
        if len(run) >= 2 and "and" not in words and (words or RX_ALT_LEAD.search(sent[:hits[run[0]]["start"]])):
            runs.append(list(run))

    for n in top:
        m = RX_LIST_SEP.fullmatch(sent, hits[run[-1]]["end"], hits[n]["start"]) if run else None
        if m:
            if m.group(1):
                words.add("and" if m.group(1).lower() == "and" else "or")
        else:
            close()
            run, words = [], set()
        run.append(n)
    close()
    return runs


def parse_jd(text: str, data: DataBundle, cfg: Config) -> JD:
    norm = normalize(text).strip()
    lines = [l.strip() for l in norm.split("\n")]
    jd = JD(text=norm, sha256=hashlib.sha256(norm.encode("utf-8")).hexdigest(), lines=lines)
    sw = {k: F(v) for k, v in cfg.get("jd_match.section_weights").items()}

    # Segments
    kinds: list[str] = []
    current, seg_start = "body", 0
    for i, ln in enumerate(lines):
        k = _heading_kind(ln) if ln else None
        if k:
            if i > seg_start:
                jd.segments.append({"kind": current, "first_line": seg_start, "last_line": i - 1})
            current, seg_start = k, i
            kinds.append("heading")
        else:
            kinds.append(current)
    jd.segments.append({"kind": current, "first_line": seg_start, "last_line": len(lines) - 1})
    excluded = {"about", "benefits", "eeo"}
    live = [i for i, k in enumerate(kinds) if k not in excluded and k != "heading" and lines[i]]
    jd.excluded_lines = sum(1 for i, k in enumerate(kinds) if k in excluded and lines[i])
    seg_kinds = {k for k in kinds}

    # Title: never from a JD heading
    for i, ln in enumerate(lines):
        m = RX_TITLE_LABEL.match(ln)
        if m and len(m.group(2).split()) <= 10:
            jd.title_raw, jd.title_source = m.group(2).strip(), "label"
            if i in live:
                live.remove(i)
            break
    if not jd.title_raw:
        first = next((i for i, l in enumerate(lines) if l), None)
        if first is not None:
            ln = lines[first]
            if len(ln.split()) <= 10 and kinds[first] != "heading" and not ln.endswith(".") and has_headword(ln):
                jd.title_raw, jd.title_source = ln, "first_line"
                if first in live:
                    live.remove(first)
    if jd.title_raw:
        jd.title_normalised = normalise_title(jd.title_raw) or None
    title_skills = {h["canonical"] for h in find_skills(jd.title_raw or "", data)}

    # Skills
    third = live[max(0, (len(live) + 2) // 3 - 1)] if live else 0
    found: dict[str, dict] = {}
    cue_split = False
    order = {"required": 2, "unspecified": 1, "preferred": 0}
    skill_spans: dict[int, list[tuple[int, int]]] = {}
    alt_sets: list[list[str]] = []
    solo: set[str] = set()              # skills also asked for on their own, outside any "A or B" list
    ruled_out: dict[str, str] = {}
    for i in live:
        ln = lines[i]
        seg = kinds[i]
        is_bullet = bool(RX_BULLET.match(ln))
        pos = 0
        for sent in re.split(r"(?<=[.;])\s+", ln):
            off = ln.find(sent, pos)
            pos = off + len(sent)
            pref, req = bool(CUE_PREFERRED.search(sent)), bool(CUE_REQUIRED.search(sent))
            cue_split = cue_split or pref or req
            trusted = is_bullet and seg in ("required", "preferred") and len(sent.split()) <= 12
            permit = [m.span() for m in KO_CUES["work_auth"].finditer(sent)]      # "work authorization" is not the skill Authorization
            hits = [h for h in find_skills(sent, data, trusted=trusted) if not any(a < h["end"] and h["start"] < b for a, b in permit)]
            negated = _negated(sent, hits)
            if pref:
                negated = set()             # "not required but a plus" is a preferred skill
            for n in negated:
                ruled_out.setdefault(hits[n]["canonical"], hits[n]["surface"])
                skill_spans.setdefault(i, []).append((off + hits[n]["start"], off + hits[n]["end"]))
            grouped = set()
            for run in _alternatives(sent, hits, negated):
                alt_sets.append([hits[n]["canonical"] for n in run])
                grouped.update(run)
            covered = [(hits[n]["start"], hits[n]["end"]) for n in grouped]
            for n, h in enumerate(hits):
                if n in negated:
                    continue
                if not any(a <= h["start"] and h["end"] <= b for a, b in covered):
                    solo.add(h["canonical"])
                requirement = "preferred" if pref else "required" if req else \
                    {"required": "required", "preferred": "preferred"}.get(seg, "unspecified")
                weight = sw["preferred"] if pref else sw["required"] if req else sw.get(seg, sw["body"])
                s = found.setdefault(h["canonical"], {
                    "canonical": h["canonical"], "type": h["type"], "requirement": requirement, "count": 0,
                    "surfaces": [], "first_surface": h["surface"], "section_weight": weight, "lines": [],
                    "first_line": i, "segment": seg, "min_years": None})
                s["count"] += 1
                if h["surface"].lower() not in s["surfaces"]:
                    s["surfaces"].append(h["surface"].lower())
                if order[requirement] > order[s["requirement"]]:
                    s["requirement"] = requirement
                if weight > s["section_weight"]:
                    s["section_weight"], s["segment"] = weight, seg
                if i not in s["lines"]:
                    s["lines"].append(i)
                skill_spans.setdefault(i, []).append((off + h["start"], off + h["end"]))
    jd.not_needed = sorted((v for k, v in ruled_out.items() if k not in found), key=str.casefold)
    for gid, names in enumerate(alt_sets):
        members = [found[c] for c in dict.fromkeys(names) if c in found and c not in solo and "alt_group" not in found[c]]
        if len(members) >= 2:
            for s in members:
                s["alt_group"] = gid
    step = cfg.f("jd_match.repeat_step")
    for s in found.values():
        s["in_title"] = s["canonical"] in title_skills
        s["in_first_third"] = s["first_line"] <= third
        w = s["section_weight"] * (1 + step * min(s["count"] - 1, 3))
        w *= cfg.f("jd_match.title_boost") if s["in_title"] else 1
        w *= cfg.f("jd_match.position_boost") if s["in_first_third"] else 1
        s["weight"] = w
        s["surfaces"].sort()
    ranked = sorted(found.values(), key=lambda s: (-s["weight"], s["canonical"].casefold()))
    jd.skills = [s for s in ranked if s["type"] == "hard"]
    jd.soft_skills = [s for s in ranked if s["type"] == "soft"]
    jd.certifications = [s for s in ranked if s["type"] == "certification"]
    jd.has_explicit_requirement_split = bool({"required", "preferred"} & seg_kinds) or cue_split

    # Years of experience
    overall: list[tuple[float, float | None, str, str]] = []
    for i in live:
        ln = lines[i]
        if re.search(r"(?i)\bfresh(er|ers|\s+graduates?)\b", ln):
            overall.append((0.0, None, ln, kinds[i], True))
        for m in RX_DECADE.finditer(ln):
            overall.append((10.0 * (2 if m.group(1).lower() == "two" else 1), None, m.group().strip(), kinds[i], True))
        for m in RX_YEARS.finditer(ln):
            lo = float(_WORDNUM.get(m.group("min").lower(), 0) or m.group("min"))
            hi = float(m.group("max")) if m.group("max") else None
            tail = ln[m.end():]
            if RX_YEARS_NOT_EXPERIENCE.match(tail) or re.search(r"(?i)\baged?\s*$", ln[:m.start()]):
                continue
            says_experience = bool(re.search(r"(?i)exp", m.group()) or RX_EXPERIENCE_AFTER.match(tail) or RX_EXPERIENCE_BEFORE.search(ln[:m.start()]))
            near = [h for h in find_skills(tail, data) if h["type"] == "hard" and h["ti"] < 6]
            in_with = re.match(r"\s*(?:of\s+)?(?:experience\s+)?(?:in|with|of|using)\s+", tail, re.I)
            if near and (in_with or near[0]["ti"] < 3) and not re.match(r"\s*(?:in|of)\s+(?:backend|frontend|software|web|data|full)", tail, re.I):
                for h in near[:3]:
                    jd.per_skill_years[h["canonical"]] = max(lo, jd.per_skill_years.get(h["canonical"], 0))
                    if h["canonical"] in found:
                        found[h["canonical"]]["min_years"] = lo
            else:
                overall.append((lo, hi, m.group().strip(), kinds[i], says_experience))
    # A figure that says "experience" beats a bare number of years; within each, the Requirements section comes first.
    pick = min(overall, key=lambda o: (not o[4], o[3] != "required"), default=None)
    if pick:
        jd.min_years, jd.max_years, jd.years_source_text = pick[0], pick[1], pick[2]
    elif jd.per_skill_years:
        jd.min_years = max(jd.per_skill_years.values())
        jd.years_source_text = "largest per-skill figure"

    # Degree
    req_levels, pref_levels = [], []
    for i in live:
        ln = lines[i]
        levels = []
        line_pref = bool(CUE_PREFERRED.search(ln)) and not CUE_REQUIRED.search(ln)
        # "Master's preferred; Bachelor's required": each clause carries its own label
        for clause in re.split(r"(?i)[;,]|\.\s|\bbut\b|\bwhile\b|\band\b", ln):
            got = []
            d = _degree(clause, data)
            if d and d["level"] in LEVEL_RANK:
                got.append(d["level"])
            for level, rx in RX_DEGREE_GENERIC.items():
                if rx.search(clause) and not re.search(r"(?i)graduate (?:trainee|program)|recent graduates?", clause):
                    got.append(level)
            if not got:
                continue
            levels += got
            c_pref, c_req = bool(CUE_PREFERRED.search(clause)), bool(CUE_REQUIRED.search(clause))
            preferred = c_pref if (c_pref or c_req) else (line_pref or (kinds[i] == "preferred" and not CUE_REQUIRED.search(ln)))
            (pref_levels if preferred else req_levels).extend(got)
        if not levels:
            continue
        if re.search(r"(?i)or equivalent (practical |work )?experience", ln):
            jd.degree_is_softened = True
        m = re.search(r"(?i)(?:degree|bachelor'?s?|master'?s?|b\.?tech|b\.?e\.?|m\.?tech|graduate)\b[^.]*?\bin\s+([A-Za-z ,/&]+)", ln)
        if m and not jd.degree_fields:
            parts = re.split(r",|/|\bor\b|\band\b", m.group(1))
            jd.degree_fields = [p.strip() for p in parts
                                if p.strip() and not re.search(r"(?i)related|equivalent|similar|field|discipline", p)][:5]
    if req_levels:
        jd.degree_level = min(req_levels, key=lambda l: LEVEL_RANK[l])
    if pref_levels:
        jd.degree_preferred_level = min(pref_levels, key=lambda l: LEVEL_RANK[l])

    degree_lines = {i for i in live if _degree(lines[i], data) or any(rx.search(lines[i]) for rx in RX_DEGREE_GENERIC.values())}
    # Other keywords (§5.8)
    eligible = {"required", "responsibilities"} if ({"required", "responsibilities"} & seg_kinds) else {"body"}
    stem_count: dict[str, int] = {}
    line_chunks: list[tuple[int, list[list[tuple[str, str]]]]] = []
    for i in live:
        ln = lines[i]
        masked = list(ln)
        for a, b in skill_spans.get(i, []) + [m.span(1) for m in RX_PLACE.finditer(ln)]:
            masked[a:b] = "|" * (b - a)
        chunks = []
        for chunk in re.split(r"[|,.;:()!?/\[\]\"]+", "".join(masked)):
            toks = [(m.group(), m.start()) for m in re.finditer(r"[A-Za-z][A-Za-z'-]*", chunk)]
            ws = [(w.lower(), w) for w, _ in toks]
            chunks.append(ws)
            for w, _ in ws:
                stem_count[stem(w)] = stem_count.get(stem(w), 0) + 1
        if kinds[i] in eligible:
            line_chunks.append((i, chunks))
    cands: dict[tuple, dict] = {}
    for i, chunks in line_chunks:
        for ws in chunks:
            for n in (1, 2, 3):
                for k in range(len(ws) - n + 1):
                    gram = ws[k:k + n]
                    lows = [g[0] for g in gram]
                    if lows[0] in STOPWORDS or lows[-1] in STOPWORDS or any(len(w) < 3 for w in lows):
                        continue
                    if n == 1 and (lows[0] in data.forms or lows[0] in SENIORITY or len(lows[0]) < 4):
                        continue
                    key = tuple(stem(w) for w in lows)
                    c = cands.setdefault(key, {"term": " ".join(lows), "count": 0, "segment": kinds[i], "cap": False,
                                               "n": n, "line": i})
                    c["count"] += 1
                    caps = [g[1][0].isupper() and not g[1].isupper() for g in gram]
                    edge = (k + n < len(ws) and ws[k + n][1][0].isupper()) or (k > 0 and ws[k - 1][1][0].isupper() and k - 1 > 0)
                    if all(caps) and k > 0 and not edge and i not in degree_lines:
                        c["cap"] = True
    keep = {k: c for k, c in cands.items()
            if (c["count"] >= 2 if c["n"] > 1 else stem_count.get(k[0], 0) >= 2) or c["cap"]}
    for k in list(keep):
        if any(o != k and len(o) > len(k) and keep[o]["count"] >= keep[k]["count"]
               and any(o[x:x + len(k)] == k for x in range(len(o) - len(k) + 1)) for o in keep):
            del keep[k]
    for k, c in keep.items():
        c["stems"] = list(k)
        c["weight"] = F(c["count"]) * sw.get(c["segment"], sw["body"])
    jd.other_keywords = sorted(keep.values(), key=lambda c: (-c["weight"], c["term"]))[: int(cfg.get("jd_match.max_other_keywords", 20))]

    # Knockout cues scan every line, excluded segments included
    for i, ln in enumerate(lines):
        for kind, rx in KO_CUES.items():
            m = rx.search(ln)
            if m:
                jd.knockout_cues.append({"kind": kind, "text": ln, "line": i, "match": m.group()})

    n_words = len(norm.split())
    if n_words < 80:
        jd.warnings.append(f"The JD is short ({n_words} words); keyword weighting is less reliable.")
    if jd.not_needed:
        jd.warnings.append(f"Not counted, because the JD says they are not needed: {', '.join(jd.not_needed)}.")
    if not jd.skills:
        jd.warnings.append("No hard skill from the skill dictionary was found in the JD.")
    if not jd.has_explicit_requirement_split:
        jd.warnings.append("No required/preferred labels found; all skills are treated as required and the grade is marked as inferred.")
    if not jd.title_raw:
        jd.warnings.append("No job title found in the JD; title alignment is not scored.")
    nonblank = sum(1 for l in lines if l)
    if nonblank and jd.excluded_lines * 2 > nonblank:
        jd.warnings.append("More than half of the JD lines were excluded as company or benefits boilerplate.")
    return jd


def weight_str(w: Fraction) -> str:
    return f"{float(w):.2f}"
