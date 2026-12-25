"""Lines -> sections -> fields -> derived metrics (spec §4.5–§4.14)."""
from __future__ import annotations

import re
from datetime import date

from .datafiles import LEVEL_RANK, DataBundle
from .dates import RX_DATE, RX_RANGE, find_dates, find_range, month_set
from .models import Bullet, Entry, Line, Mention, RawDoc, Resume, SkillEvidence
from .skills import find_skills, mask_urls
from .textutil import norm_heading, syllables, words

TITLE_HEADWORDS = frozenset("""engineer developer programmer analyst scientist manager intern consultant architect lead
designer administrator associate specialist officer executive director head trainee tester researcher fellow founder
co-founder freelancer sde sdet swe sre devops""".split())
SENIORITY = frozenset("senior sr junior jr lead principal staff associate assistant chief vp head".split())
COMPANY_SUFFIXES = frozenset("""pvt private ltd limited llp inc llc corp corporation co technologies technology
solutions systems labs services software group bank consulting university institute""".split())
CONTESTED = frozenset(["core competencies", "about me", "objective", "career objective", "career history"])
PRONOUNS = frozenset("i me my mine myself we our ours ourselves".split())
ADVERB_ALLOW = frozenset("""only early daily weekly monthly quarterly yearly annually family supply apply reply assembly
friendly likely anomaly multiply comply rely ally july italy nearly approximately roughly respectively""".split())
UNIT_NOUNS = """user customer client account lead request transaction order ticket bug issue pr commit feature release
service microservice api endpoint page table record row dataset model test project product team engineer developer
member report intern student stakeholder vendor country city store site repository star download install dau mau qps
rps tps query pipeline dashboard server node cluster device employee hire partner""".split()

RX_BULLET = re.compile(r"^\s*(?:([•●○◦▪■□▸►➤➢✓✔◆★❖*·‣⁃–—\-\uf0b7\uf0a7\uf0d8\uf076]|\(cid:\d+\)|\ufffd)\s+|(o)\s{1,3}(?=[A-Z])|"
                       r"(\(?\d{1,2}[.)])\s+|([a-z][.)])\s+)")
RX_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
RX_PHONE = re.compile(r"(?<![\w.])\+?\(?\d[\d\s().-]{8,16}\d(?!\w)")
RX_PHONE_IN = re.compile(r"^(?:\+?91|0)?[6-9]\d{9}$")
RX_URL = re.compile(r"(?i)(?:https?://)?(?:www\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)+(?:/[^\s)>\]|,]*)?")
RX_LINKEDIN = re.compile(r"(?i)(?:https?://)?(?:[a-z]{2,3}\.)?linkedin\.com/(?:in|pub)/[A-Za-z0-9\-_%]+/?")
RX_GITHUB = re.compile(r"(?i)(?:https?://)?(?:www\.)?github\.com/[A-Za-z0-9-]+(?:/[A-Za-z0-9._-]+)?")
RX_LOCATION = re.compile(r"\b[A-Z][A-Za-z.'-]+(?: [A-Z][A-Za-z.'-]+){0,2},\s*[A-Z][A-Za-z.'-]+(?: [A-Z][A-Za-z.'-]+){0,2}\b")
RX_STREET = re.compile(r"(?i)\b(?:flat|house\s*no|h\.?\s*no|plot\s*no|door\s*no|street|st\.|road|rd\.|lane|nagar|"
                       r"colony|sector|block|apt|apartment|floor|pin\s?code)\b|\b\d{6}\b")
RX_INSTITUTION = re.compile(r"(?i)\b(university|institute|college|school|academy|iit|nit|iiit|bits|iim|vidyalaya|polytechnic)\b")
RX_CGPA = re.compile(r"(?i)\b(cgpa|gpa|cpi|sgpa)\s*[:\-–]?\s*(\d{1,2}(?:\.\d{1,2})?)(?:\s*/\s*(\d{1,2}(?:\.\d)?))?")
RX_CGPA_B = re.compile(r"\b(\d(?:\.\d{1,2})?)\s*/\s*(10|4)(?:\.0)?\b")
RX_PERCENT = re.compile(r"\b(\d{2}(?:\.\d{1,2})?)\s?%")
RX_TECH_LINE = re.compile(r"(?i)^(tech(nologies)?( stack)?|tools|stack|built with)\s*[:\-–]")
RX_SPLIT = re.compile(r"\s+[|@]\s+|\s+-\s+|\s+at\s+|\s*[•·]\s*|\t|\s{3,}")

NUM = r"\d[\d,]*(?:\.\d+)?"
_UN = "(?:" + "|".join(UNIT_NOUNS) + ")s?"
METRICS = [(n, re.compile(p, re.I), w) for n, p, w in [
    ("percent", NUM + r"\s?(?:%|percent\b|percentage\s+points?\b|pp\b|bps\b)", 1.0),
    ("currency", r"(?:[$₹€£¥]|\bRs\.?|\bINR|\bUSD|\bEUR|\bGBP)\s?" + NUM +
     r"\s?(?:k|m|mn|mm|b|bn|l|cr|lakhs?|lacs?|crores?|thousand|million|billion)?\b", 1.0),
    ("indian", NUM + r"\s?(?:lakhs?|lacs?|crores?|cr|lpa)\b", 1.0),
    ("multiple", r"\b" + NUM + r"\s?x\b|\b(?:doubled|tripled|quadrupled|halved)\b|\b(?:\d+|two|three|four|five|ten)-?fold\b", 1.0),
    ("count", r"\b" + NUM + r"\s?(?:k|m|bn)?\+?\s+(?:[a-z-]+\s+){0,2}" + _UN + r"\b", 1.0),
    ("time", r"\b" + NUM + r"\s?(?:ms|s|sec|secs|seconds?|mins?|minutes?|hours?|hrs?|days?|weeks?|months?|sprints?|"
     r"quarters?|years?|yrs?)\b|\bahead of schedule\b|\bper\s+(?:day|week|month|quarter|year)\b", 1.0),
    ("scale", r"\b" + NUM + r"\s?(?:kb|mb|gb|tb|pb|loc)\b|\blines of code\b", 1.0),
    ("rank", r"\btop\s+\d+%?|\brank(?:ed)?\s+#?\d+|\bAIR\s?\d+|#\d+\b|\b\d+(?:st|nd|rd|th)\s+(?:of|among|out of)\s+\d|"
     r"\bamong\s+" + NUM + r"|\b\d(?:\.\d+)?\s?/\s?(?:5|10)\b|\bp9[59]\b", 1.0),
    ("compare", r"\bfrom\s+\S*\d\S*\s+to\s+\S*\d|\d\s?(?:→|->)\s?\d|\b(?:QoQ|YoY|MoM)\b", 1.0),
    ("plain", r"\b" + NUM + r"\s?(?:k|m|bn)?\+", 1.0),
    ("wordnum", r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|dozen|hundred|thousand)\b\s+"
     r"(?:[a-z-]+\s+){0,2}" + _UN + r"\b", 0.5),
]]
EXCLUSIONS = [RX_RANGE, re.compile(r"\b(?:19[5-9]\d|20[0-3]\d)\b"), RX_PHONE,
              re.compile(r"\b[A-Za-z]+\d+[A-Za-z0-9]*\b|\b\d+[A-Za-z]{1,3}\d+\b"),
              re.compile(r"(?<=\s)v?\d+(?:\.\d+)+\b")]
RX_METHOD = re.compile(r"(?i)\b(by|using|through|via|with|leveraging|utili[sz]ing)\b")


def _mask(text: str, rx: re.Pattern) -> str:
    return rx.sub(lambda m: " " * len(m.group()), text)


def has_headword(text: str) -> bool:
    return any(w in TITLE_HEADWORDS for w in re.findall(r"[a-z]+(?:-[a-z]+)?", text.lower()))


# ------------------------------------------------------------------------------------------- sections

def _detect_bullets(lines: list[Line]) -> None:
    for ln in lines:
        m = RX_BULLET.match(ln.text)
        if m and not RX_RANGE.match(ln.text.strip()):
            glyph = next(g for g in m.groups() if g)
            ln.is_bullet, ln.bullet_glyph, ln.body = True, glyph, ln.text[m.end():].strip()
        else:
            ln.body = ln.text


def _sections(raw: RawDoc, data: DataBundle) -> list[dict]:
    lines = raw.lines
    typographic = raw.kind != "txt"
    body = raw.layout.get("body_font_size")
    min_score = 4 if typographic else 3
    marks: list[tuple[int, str, str, str, bool]] = []   # (line, type, status, heading_text, inline)
    current = "contact"
    seen_types: set[str] = set()
    for i, ln in enumerate(lines):
        if i < 2:
            continue
        text = ln.text.strip()
        norm = norm_heading(text.rstrip(":"))
        n_words = len(text.split())
        hit = data.headings.get(norm)
        score = (3 if hit else 0) + (2 if ln.bold else 0) + (2 if ln.all_caps else 0)
        bigger = bool(body and ln.size and ln.size > body)
        score += (1 if bigger else 0) + (1 if (ln.big_gap or ln.style_heading) else 0)
        if text.endswith(".") or n_words > 5:
            score -= 4
        if any(c.isdigit() for c in text):
            score -= 4
        if ln.is_bullet:
            score -= 4
        is_heading = score >= min_score and (hit or bigger or ln.style_heading or not typographic)
        if not typographic and not hit:
            is_heading = ln.all_caps and n_words <= 4 and score >= 2 and not has_headword(text) \
                and not any(w.strip(".,").lower() in COMPANY_SUFFIXES for w in text.split())
        if is_heading and not hit and (has_headword(text) or RX_EMAIL.search(text)):
            is_heading = False
        if is_heading:
            if hit:
                typ = hit[0]
                status = "contested" if norm in CONTESTED else hit[1]
                if hit[2] == "internships":
                    typ = "experience"
            else:
                typ, status = "other", "unknown"
            marks.append((i, typ, status, text, False))
            current = typ
            seen_types.add(typ)
            continue
        m = re.match(r"^([A-Za-z &/]{3,40}?)\s*(?::|\s-\s)\s*\S", text)
        if m and not ln.is_bullet:
            hit = data.headings.get(norm_heading(m.group(1)))
            allowed = {"summary", "skills", "education", "experience", "languages", "certifications",
                       "interests", "projects", "awards"}
            if hit and hit[0] in allowed and hit[0] not in seen_types and current != "skills" \
                    and not (hit[0] == "languages" and current == "contact" and i < 4):
                status = "contested" if norm_heading(m.group(1)) in CONTESTED else hit[1]
                marks.append((i, hit[0], status, m.group(1).strip(), True))
                current = hit[0]
                seen_types.add(hit[0])

    sections = []
    first = marks[0][0] if marks else len(lines)
    if first > 0:
        sections.append({"type": "contact", "heading_text": "", "heading_status": "standard",
                         "heading_inline": False, "first_line": 0, "last_line": first - 1, "heading_line": None})
    for k, (i, typ, status, text, inline) in enumerate(marks):
        last = (marks[k + 1][0] - 1) if k + 1 < len(marks) else len(lines) - 1
        sections.append({"type": typ, "heading_text": text, "heading_status": status, "heading_inline": inline,
                         "first_line": i, "last_line": last, "heading_line": i,
                         "internship": data.headings.get(norm_heading(text), ("", "", ""))[2] == "internships"})
    # An unlabelled or unknown block that holds dated roles is experience a parser must infer (§4.6).
    if not any(s["type"] == "experience" for s in sections):
        for s in sections:
            if s["type"] in ("other", "contact"):
                start = s["first_line"] + (12 if s["type"] == "contact" else 1)
                dated = [i for i in range(start, s["last_line"] + 1) if RX_RANGE.search(lines[i].text)]
                if len(dated) >= 2:
                    if s["type"] == "other":
                        s["type"] = "experience"
                    else:
                        cut = max(dated[0] - 1, 1) if has_headword(lines[max(dated[0] - 1, 0)].text) else dated[0]
                        new = dict(s, type="experience", heading_text="CALCULATED", heading_status="calculated",
                                   first_line=cut, heading_line=None)
                        s["last_line"] = cut - 1
                        sections.insert(sections.index(s) + 1, new)
                    break
    for s in sections:
        content = range(s["first_line"] + (0 if s["heading_inline"] or s["heading_line"] is None else 1),
                        s["last_line"] + 1)
        s["content_lines"] = list(content)
        s["word_count"] = sum(len(lines[i].text.split()) for i in content)
        for i in range(s["first_line"], s["last_line"] + 1):
            lines[i].section = s["type"]
            lines[i].role = "contact" if s["type"] == "contact" else "paragraph"
        if s["heading_line"] is not None and not s["heading_inline"]:
            lines[s["heading_line"]].role = "heading"
    return sections


# -------------------------------------------------------------------------------------------- contact

def parse_phone(raw: str) -> dict | None:
    if RX_RANGE.search(raw):
        return None
    digits = re.sub(r"[^\d+]", "", raw)
    digits = digits[0] + digits[1:].replace("+", "") if digits else digits
    bare = digits.lstrip("+")
    if RX_PHONE_IN.match(digits):
        cc = digits.startswith("+91") or (bare.startswith("91") and len(bare) == 12)
        return {"raw": raw.strip(), "digits": bare, "e164": "+91" + bare[-10:], "country": "IN",
                "has_country_code": cc}
    if 10 <= len(bare) <= 15:
        return {"raw": raw.strip(), "digits": bare, "e164": None, "country": "other",
                "has_country_code": digits.startswith("+")}
    return None


def _contact(res: Resume, data: DataBundle) -> dict:
    lines = res.lines
    sec = next((s for s in res.sections if s["type"] == "contact"), None)
    block = list(range(sec["first_line"], min(sec["last_line"] + 1, 12))) if sec else []
    c = {"name": None, "name_line": None, "headline": None, "headline_line": None, "emails": [], "phones": [],
         "location": None, "location_is_street_address": False, "links": [], "block_last_line": block[-1] if block else -1,
         "first_seen": {}}
    for i, ln in enumerate(lines):
        for m in RX_EMAIL.finditer(ln.text):
            if m.group() not in c["emails"]:
                c["emails"].append(m.group())
                c["first_seen"].setdefault("email", i)
        stripped = RX_EMAIL.sub(" ", ln.text)
        if i in block or re.search(r"(?i)\b(phone|mobile|mob|tel|contact|cell)\b", ln.text) or not c["phones"]:
            for m in RX_PHONE.finditer(RX_URL.sub(lambda mm: " " * len(mm.group()), stripped) if "linkedin" in stripped.lower() else stripped):
                ph = parse_phone(m.group())
                if ph and all(ph["digits"][-10:] != p["digits"][-10:] for p in c["phones"]) and (i in block or i < 20):
                    ph["line"] = i
                    c["phones"].append(ph)
                    c["first_seen"].setdefault("phone", i)
        for m in RX_URL.finditer(stripped):
            url = m.group().rstrip(".,;")
            if not re.search(r"(?i)\.(com|in|io|org|net|dev|me|ai|co|app|edu|xyz|page|site|ly|gl|gd)(/|$)|^https?://|^www\.", url):
                continue
            if url.lower() in ("asp.net", "ado.net", "vb.net", "socket.io", "draw.io") or url.lower().startswith("."):
                continue
            kind = "linkedin" if RX_LINKEDIN.search(url) else "github" if RX_GITHUB.search(url) else \
                ("portfolio" if i in block else "other")
            if all(l["url"].lower() != url.lower() for l in c["links"]):
                c["links"].append({"kind": kind, "url": url, "visible_text": url, "from_annotation_only": False, "line": i})
                c["first_seen"].setdefault(kind, i)
    visible = res.text.lower()
    for ann in res.layout.get("link_annotations", []):
        uri = ann["uri"]
        if uri.lower().startswith("mailto:") or uri.lower().startswith("tel:"):
            continue
        bare = re.sub(r"(?i)^https?://(www\.)?", "", uri).rstrip("/").lower()
        if bare and bare not in visible and all(l["url"].lower() != uri.lower() for l in c["links"]):
            kind = "linkedin" if RX_LINKEDIN.search(uri) else "github" if RX_GITHUB.search(uri) else "other"
            c["links"].append({"kind": kind, "url": uri, "visible_text": ann.get("visible_text") or "",
                               "from_annotation_only": True, "line": None})
    # Name
    non_blank = block[:5]
    max_size = res.layout.get("max_font_size_page1")
    best = (3, None)
    for i in non_blank:
        ln = lines[i]
        t = ln.text.strip()
        s = 0
        if any(ch.isalpha() for ch in t) and all(ch.isalpha() or ch in " .'’-" for ch in t):      # letters of any alphabet: José, Zoë
            s += 3
        if 2 <= len(t.split()) <= 4:
            s += 2
        if max_size and ln.size and ln.size >= max_size:
            s += 2
        if ln.bold:
            s += 1
        if ln.all_caps or all(w[:1].isupper() for w in t.split()):
            s += 1
        s -= 4 * sum(1 for ch in ("@", ",", "/") if ch in t) + (4 if any(ch.isdigit() for ch in t) else 0)
        if norm_heading(t) in data.headings or norm_heading(t) in ("resume", "curriculum vitae", "cv", "bio data", "biodata"):
            s -= 6
        if has_headword(t):
            s -= 3
        if s > best[0]:
            best = (s, i)
    if best[1] is not None:
        c["name"], c["name_line"] = lines[best[1]].text.strip(), best[1]
        for i in block:
            if i > best[1] and has_headword(lines[i].text) and "@" not in lines[i].text \
                    and not any(ch.isdigit() for ch in lines[i].text) and len(lines[i].text.split()) <= 10:
                c["headline"], c["headline_line"] = lines[i].text.strip(), i
                break
    for i in block:
        t = RX_EMAIL.sub(" ", lines[i].text)
        t = RX_URL.sub(" ", RX_PHONE.sub(" ", t))
        m = RX_LOCATION.search(t)
        if m and i != c["name_line"] and not c["location"]:
            c["location"] = m.group()
        elif re.search(r"\bRemote\b", t) and not c["location"]:
            c["location"] = "Remote"
        if RX_STREET.search(lines[i].text) and i != c["name_line"]:
            c["location_is_street_address"] = True
    return c


# -------------------------------------------------------------------------------------------- entries

def _fragments(ln: Line, as_of: date) -> list[dict]:
    """Split a header line into scored fragments (spec §4.10)."""
    text = ln.body or ln.text
    rng = find_range(text, as_of)
    frags, pieces = [], []
    span = rng.span if rng else None
    if not span:
        m = RX_DATE.search(text)
        span = m.span() if m and len(text) - len(m.group()) < 60 and re.search(r"\d{4}", m.group()) else None
    cuts = sorted(set(ln.gap_splits))
    segments, prev = [], 0
    for cpos in cuts + [len(text)]:
        segments.append((prev, text[prev:cpos]))
        prev = cpos
    for off, seg in segments:
        if span and off <= span[0] < off + len(seg):
            a, b = span[0] - off, min(span[1] - off, len(seg))
            pieces += [(off, seg[:a]), ("D", text[span[0]:span[1]]), (off + b, seg[b:])]
        else:
            pieces.append((off, seg))
    for off, seg in pieces:
        if off == "D":
            frags.append({"text": seg, "kind": "D", "pos": span[0]})
            continue
        pos = off
        for part in RX_SPLIT.split(seg):
            idx = text.find(part, pos) if part else pos
            p = part.strip(" ,;:()[]|-\t")
            if p:
                frags.append({"text": p, "kind": "X", "pos": idx if idx >= 0 else pos})
            pos = (idx if idx >= 0 else pos) + len(part)
    out = []
    for f in frags:
        if f["kind"] == "X" and ", " in f["text"] and not _is_location(f["text"]):
            m = re.match(r"^(.*?),\s*(" + RX_LOCATION.pattern + r"|Remote)$", f["text"])
            if m and m.group(1).strip() and _is_location(m.group(2)):
                out += [dict(f, text=m.group(1).strip()), {"text": m.group(2), "kind": "L", "pos": f["pos"] + 1}]
                continue
            head, _, tail = f["text"].partition(", ")
            if has_headword(head) != has_headword(tail) or _company_score(tail, False) >= 3 or _company_score(head, False) >= 3:
                out += [dict(f, text=head.strip()), {"text": tail.strip(), "kind": "X", "pos": f["pos"] + 1}]
                continue
        out.append(f)
    for f in out:
        if f["kind"] == "X" and _is_location(f["text"]):
            f["kind"] = "L"
        f["title_score"] = _title_score(f["text"]) if f["kind"] == "X" else -9
        f["company_score"] = _company_score(f["text"], ln.bold) if f["kind"] == "X" else -9
    return sorted(out, key=lambda f: f["pos"])


def _is_location(text: str) -> bool:
    if text.lower() in ("remote", "hybrid", "on-site", "onsite"):
        return True
    return bool(RX_LOCATION.fullmatch(text)) and not has_headword(text) and \
        not any(w in COMPANY_SUFFIXES for w in re.findall(r"[a-z]+", text.lower()))


def _title_score(text: str) -> int:
    ws = re.findall(r"[a-z]+(?:-[a-z]+)?", text.lower())
    s = 4 if any(w in TITLE_HEADWORDS for w in ws) else 0
    s += 1 if ws and ws[0] in SENIORITY else 0
    s -= 4 if RX_DATE.search(text) else 0
    s -= 2 if len(text.split()) > 8 else 0
    return s


def _company_score(text: str, bold: bool) -> int:
    ws = re.findall(r"[a-z]+", text.lower())
    s = 3 if any(w in COMPANY_SUFFIXES for w in ws) else 0
    s += 2 if bold else 0
    s -= 4 if _title_score(text) >= 4 else 0
    s -= 4 if RX_DATE.search(text) else 0
    return s


def _classify(ln: Line, as_of: date, prev: str, prev_bullet: Line | None, kind: str) -> str:
    if ln.is_bullet:
        return "B"
    text = ln.text
    if prev in ("B", "C") and prev_bullet is not None:
        if kind == "pdf" and ln.x0 is not None and prev_bullet.x0 is not None:
            if ln.x0 > prev_bullet.x0 + 2 and not ln.bold and not RX_RANGE.search(text):
                return "C"
        elif kind == "txt" and text[:1].islower() and not RX_RANGE.search(text):
            return "C"
    core = RX_RANGE.sub(" ", text)
    if len(re.findall(r"[A-Za-z0-9][\w.&'+#-]*", core)) <= 12 and not text.rstrip().endswith("."):
        if RX_RANGE.search(text) or ln.bold:
            return "H"
        fr = _fragments(ln, as_of)
        if any(f["title_score"] >= 4 or f["company_score"] >= 3 or f["kind"] == "D" for f in fr):
            return "H"
    return "P"


def _experience(res: Resume, sec: dict, as_of: date, start_id: int) -> list[Entry]:
    lines, kind = res.lines, res.raw.kind
    entries: list[Entry] = []
    cur: Entry | None = None
    classes: dict[int, str] = {}
    prev, prev_bullet = "", None
    idxs = sec["content_lines"]
    for i in idxs:
        classes[i] = prev = _classify(lines[i], as_of, prev, prev_bullet, kind)
        if prev == "B":
            prev_bullet = lines[i]
        elif prev != "C":
            prev_bullet = None
    k = 0
    while k < len(idxs):
        i = idxs[k]
        cl = classes[i]
        if cl == "H":
            block = [i]
            while k + 1 < len(idxs) and classes[idxs[k + 1]] == "H" and len(block) < 4:
                # a second title or a second date range means a new entry, not a longer header
                nxt = _fragments(lines[idxs[k + 1]], as_of)
                have = [f for b in block for f in _fragments(lines[b], as_of)]
                if (any(f["kind"] == "D" for f in nxt) and any(f["kind"] == "D" for f in have)) or \
                        (any(f["title_score"] >= 4 for f in nxt) and any(f["title_score"] >= 4 for f in have)
                         and any(f["kind"] == "D" for f in have)):
                    break
                k += 1
                block.append(idxs[k])
            frs = [(b, _fragments(lines[b], as_of)) for b in block]
            flat = [(b, f) for b, fs in frs for f in fs]
            opens = any(f["kind"] == "D" or f["title_score"] >= 4 or f["company_score"] >= 3 for _, f in flat)
            if opens:
                cur = Entry(id=f"exp-{start_id + len(entries)}", kind="experience", header_lines=block,
                            header_text=" | ".join(lines[b].text for b in block))
                entries.append(cur)
                _fill_experience(cur, frs, lines, as_of, sec.get("internship", False))
                for b in block:
                    lines[b].role, lines[b].entry_id = "entry_header", cur.id
            elif cur:
                cur.paragraph_lines += block
                for b in block:
                    lines[b].entry_id = cur.id
        elif cur is not None:
            lines[i].entry_id = cur.id
            if cl == "B":
                lines[i].role = "bullet"
            elif cl == "C":
                lines[i].role = "bullet_continuation"
            else:
                cur.paragraph_lines.append(i)
        elif cl == "B":
            lines[i].role = "bullet"
        k += 1
    return entries


def _fill_experience(e: Entry, frs, lines, as_of: date, internship: bool) -> None:
    flat = [(b, f) for b, fs in frs for f in fs]
    used = set()
    titles = [(b, f) for b, f in flat if f["title_score"] >= 4]
    if titles:
        b, f = max(titles, key=lambda x: (x[1]["title_score"], -x[0], -x[1]["pos"]))
        e.title, e.title_line = f["text"], b
        f["kind"] = "T"
        used.add(id(f))
    rest = [(b, f) for b, f in flat if f["kind"] == "X"]
    comp = [(b, f) for b, f in rest if f["company_score"] >= 2]
    if comp:
        b, f = max(comp, key=lambda x: (x[1]["company_score"], -x[0], -x[1]["pos"]))
        e.company, f["kind"] = f["text"], "C"
    elif len(rest) == 1:
        e.company, rest[0][1]["kind"] = rest[0][1]["text"], "C"
    elif rest and not e.title is None:
        b, f = rest[0]
        e.company, f["kind"] = f["text"], "C"
    for b, f in flat:
        if f["kind"] == "L" and not e.location:
            e.location = f["text"]
    for b in e.header_lines:
        rng = find_range(lines[b].body or lines[b].text, as_of)
        if rng:
            e.start, e.end, e.date_raw, e.date_sep, e.date_line = rng.start, rng.end, rng.raw, rng.sep_kind, b
            break
    if e.date_line is None:
        for b in e.header_lines:
            ds = find_dates(lines[b].body or lines[b].text, as_of)
            if ds:
                e.start, e.date_raw, e.date_line = ds[0][0], ds[0][0].raw, b
                if len(ds) > 1:
                    e.end = ds[1][0]
                break
    e.is_current = bool(e.end and e.end.is_present)
    e.months = (e.end.idx - e.start.idx + 1) if e.valid else None
    e.signature = " / ".join("|".join(f["kind"] for f in fs) for _, fs in frs if fs)
    first = next((fs for _, fs in frs if fs), [])
    e.date_first = bool(first) and first[0]["kind"] == "D" and len(first) > 1
    head = e.header_text
    e.employment_type = ("internship" if internship or re.search(r"(?i)\b(intern|internship|trainee|apprentice)\b", head)
                         else "contract" if re.search(r"(?i)\bcontract(or)?\b", head)
                         else "freelance" if re.search(r"(?i)\b(freelance|freelancer|self[- ]employed)\b", head)
                         else "full_time" if re.search(r"(?i)\bfull[- ]time\b", head) else "unspecified")


def _degree(text: str, data: DataBundle) -> dict | None:
    toks = data.toks(text)
    for i, j, p in data.degree_trie.scan(toks):
        orig = text[toks[i].start:toks[j - 1].end]
        if len(orig) <= 3 and "." not in orig and not (orig.isupper() or (orig[0].isupper() and any(c.isupper() for c in orig[1:]))):
            continue
        if orig.lower() in ("in", "be", "me", "ma", "ms", "ba", "bs") and not orig.isupper():
            continue
        return {"raw": orig, "canonical": p["canonical"], "level": p["level"], "end": toks[j - 1].end}
    return None


def _education(res: Resume, sec: dict, data: DataBundle, as_of: date, start_id: int) -> list[Entry]:
    lines = res.lines
    entries: list[Entry] = []
    cur: Entry | None = None
    for i in sec["content_lines"]:
        ln = lines[i]
        text = ln.body or ln.text
        deg = _degree(text, data)
        inst = RX_INSTITUTION.search(text)
        if cur is None or (deg and cur.degree_canonical) or (inst and cur.institution and not deg and i - cur.header_lines[-1] >= 1
                                                           and (cur.degree_canonical or len(cur.header_lines) >= 2)):
            if ln.is_bullet and cur is not None and not deg and not inst:
                ln.entry_id = cur.id
                continue
            cur = Entry(id=f"edu-{start_id + len(entries)}", kind="education")
            entries.append(cur)
        cur.header_lines.append(i)
        cur.header_text = (cur.header_text + " | " + ln.text).strip(" |")
        ln.entry_id = cur.id
        if not ln.is_bullet:
            ln.role = "entry_header"
        if deg and not cur.degree_canonical:
            cur.degree_raw, cur.degree_canonical, cur.level = deg["raw"], deg["canonical"], deg["level"]
            m = re.match(r"\s*(?:\)|\.)?\s*(?:in|of|-|,|\()\s*([A-Za-z &/.]+?)(?=\s*(?:[,|()\-]|\bfrom\b|\bat\b|\d|$))", text[deg["end"]:])
            if m and len(m.group(1).split()) <= 6 and not RX_INSTITUTION.search(m.group(1)):
                cur.field_of_study = m.group(1).strip(" .")
        if inst and not cur.institution:
            frag = next((p.strip(" ,;:()") for p in re.split(r"\s+[|@]\s+|\s+-\s+|\s{3,}|\t|,\s+(?=[A-Z])", text)
                         if RX_INSTITUTION.search(p)), text)
            frag = RX_RANGE.sub("", frag)
            cur.institution = RX_DATE.sub("", frag).strip(" ,;:()-") or None
        rng = find_range(text, as_of)
        if rng and not cur.end:
            cur.start, cur.end, cur.date_raw, cur.date_line, cur.date_sep = rng.start, rng.end, rng.raw, i, rng.sep_kind
        elif not cur.end:
            ds = [d for d in find_dates(text, as_of) if not d[0].is_present]
            if ds:
                cur.end, cur.date_raw, cur.date_line = ds[-1][0], ds[-1][0].raw, i
        if not cur.grade:
            masked = _mask(text, RX_RANGE)
            m = RX_CGPA.search(masked)
            if m:
                scale = m.group(3)
                val = float(m.group(2))
                kind = "gpa" if (scale == "4" or (m.group(1).lower() == "gpa" and val <= 4 and not scale)) else "cgpa"
                cur.grade = {"raw": m.group().strip(), "value": val, "scale": float(scale) if scale else None, "kind": kind}
            else:
                m = RX_CGPA_B.search(masked)
                if m:
                    cur.grade = {"raw": m.group(), "value": float(m.group(1)), "scale": float(m.group(2)),
                                 "kind": "gpa" if m.group(2) == "4" else "cgpa"}
                else:
                    m = RX_PERCENT.search(masked)
                    if m:
                        cur.grade = {"raw": m.group(), "value": float(m.group(1)), "scale": 100.0, "kind": "percentage"}
    return entries


def _projects(res: Resume, sec: dict, as_of: date, start_id: int) -> list[Entry]:
    lines, kind = res.lines, res.raw.kind
    entries: list[Entry] = []
    cur: Entry | None = None
    prev, prev_bullet = "", None
    for i in sec["content_lines"]:
        ln = lines[i]
        text = ln.text
        if ln.is_bullet and cur is not None:
            ln.role, ln.entry_id, prev, prev_bullet = "bullet", cur.id, "B", ln
            continue
        if prev in ("B", "C") and prev_bullet is not None and cur is not None and not ln.is_bullet:
            cont = (kind == "pdf" and ln.x0 is not None and prev_bullet.x0 is not None and ln.x0 > prev_bullet.x0 + 2
                    and not ln.bold) or (kind == "txt" and text[:1].islower())
            if cont:
                ln.role, ln.entry_id, prev = "bullet_continuation", cur.id, "C"
                continue
        prev, prev_bullet = "", None
        if RX_TECH_LINE.match(ln.body) and cur is not None:
            cur.tech_line = ln.body
            cur.paragraph_lines.append(i)
            ln.entry_id = cur.id
            continue
        headerish = len(text.split()) <= 14 and not text.rstrip().endswith(".") and not text[:1].islower()
        if cur is None or (headerish and (ln.bold or ln.is_bullet or RX_DATE.search(text) or cur.bullets or
                                          cur.paragraph_lines or kind == "txt" or ln.big_gap)):
            if ln.is_bullet:      # a project list written as bullets with no titles
                cur = Entry(id=f"proj-{start_id + len(entries)}", kind="project", header_lines=[], header_text="")
                entries.append(cur)
                ln.role, ln.entry_id, prev, prev_bullet = "bullet", cur.id, "B", ln
                cur.bullets.append(None)  # placeholder so later headers open a new entry
                continue
            cur = Entry(id=f"proj-{start_id + len(entries)}", kind="project", header_lines=[i], header_text=text)
            entries.append(cur)
            rng = find_range(text, as_of)
            if rng:
                cur.start, cur.end, cur.date_raw = rng.start, rng.end, rng.raw
            name = RX_RANGE.sub("", text)
            name = re.split(r"\s+[|]\s+|\s+-\s+|\s{3,}|\t", RX_DATE.sub("", name).strip(" ,;:()|-"))[0]
            cur.name = name.strip(" ,;:()|-") or None
            ln.role, ln.entry_id = "entry_header", cur.id
        else:
            cur.paragraph_lines.append(i)
            ln.entry_id = cur.id
    for e in entries:
        e.bullets = [b for b in e.bullets if b is not None]
    return entries


# -------------------------------------------------------------------------------------------- bullets

def classify_opener(text: str, data: DataBundle) -> dict:
    toks = [t.text for t in data.toks(text)]
    out = {"token": toks[0] if toks else "", "klass": "other", "verb": None, "adverb": None, "tense": "none",
           "form": None, "n_tokens": 1}
    if not toks:
        return out
    t1 = toks[0]
    t2 = toks[1] if len(toks) > 1 else ""
    if t1.endswith("ly") and len(t1) >= 5 and t1 not in ADVERB_ALLOW and t2 in data.forms:
        out["adverb"], toks = t1, toks[1:]
        t1, t2 = toks[0], (toks[1] if len(toks) > 1 else "")
        out["token"] = t1
    look = None
    for cand, n in ((f"{t1} {t2}", 2), (f"{t1}-{t2}", 2), (t1, 1)):
        if cand in data.forms:
            look, out["n_tokens"] = data.forms[cand], n
            break
    tense_of = {"past": "past", "base": "present", "third_person": "third_person", "gerund": "gerund"}
    weak = data.weak_trie.match_at(data.toks(text), 1 if out["adverb"] else 0)
    if weak and not (look and weak[0] - (1 if out["adverb"] else 0) == out["n_tokens"]):
        out["klass"] = "weak_phrase"
        out["tense"] = tense_of.get(look[1], "none") if look else "none"
        out["verb"] = None
        return out
    if look:
        out["verb"], out["form"] = look
        out["klass"] = {"past": "verb", "base": "verb", "third_person": "verb_third_person", "gerund": "verb_gerund"}[look[1]]
        out["tense"] = tense_of[look[1]]
    elif t1 in PRONOUNS:
        out["klass"] = "pronoun"
    elif t1 in ("a", "an", "the"):
        out["klass"] = "article"
    elif t1.endswith("ly") and t1 not in ADVERB_ALLOW:
        out["klass"] = "adverb"
    elif t1[0].isdigit():
        out["klass"] = "number"
    elif t1.endswith("ed") and len(t1) >= 5:
        out["klass"], out["tense"] = "unlisted_verb", "past"
    elif t1.endswith("ing") and len(t1) >= 6:
        out["klass"], out["tense"] = "unlisted_gerund", "gerund"
    return out


def find_metrics(text: str, skill_spans: list[tuple[int, int]]) -> list[dict]:
    masked = text
    for rx in EXCLUSIONS:
        masked = _mask(masked, rx)
    for _, end in skill_spans:
        m = re.match(r"\s\d{1,2}\b(?!\s?(?:%|\+|x\b))", masked[end:])
        if m:
            masked = masked[:end] + " " * len(m.group()) + masked[end + len(m.group()):]
    out, seen = [], set()
    for name, rx, weight in METRICS:
        for m in rx.finditer(masked):
            if m.group().strip() and m.span() not in seen:
                seen.add(m.span())
                out.append({"type": name, "text": m.group().strip(), "weight": weight})
    return out


def phrase_hits(text: str, trie, data: DataBundle) -> list[dict]:
    toks = data.toks(text)
    return [{"phrase": p["phrase"], "severity": p.get("severity", "low"), "category": p.get("category"),
             "item": p, "at_start": i == 0, "start": toks[i].start, "end": toks[j - 1].end}
            for i, j, p in trie.scan(toks)]


def make_bullet(bid: str, text: str, line_idxs: list[int], section: str, entry_id: str | None,
                data: DataBundle, docx: bool) -> Bullet:
    b = Bullet(id=bid, text=text, line=line_idxs[0], lines=line_idxs, section=section, entry_id=entry_id)
    b.word_count = len(text.split())
    b.rendered_lines = max(1, -(-len(text) // 95)) if docx else len(line_idxs)
    b.ends_with_period = text.rstrip().endswith(".")
    op = classify_opener(text, data)
    b.opener_token, b.opener_class, b.canonical_verb = op["token"], op["klass"], op["verb"]
    b.leading_adverb, b.tense = op["adverb"], op["tense"]
    b.verb_categories = data.verb_categories.get(op["verb"] or "", [])
    sk = [s for s in find_skills(text, data) if s["type"] != "soft"]
    b.skills = sorted({s["canonical"] for s in sk})
    b.metrics = find_metrics(text, [(s["start"], s["end"]) for s in sk])
    b.metric_weight = max((m["weight"] for m in b.metrics), default=0.0)
    spans = [(s["start"], s["end"]) for s in find_skills(text, data)]
    b.buzzwords = [h for h in phrase_hits(text, data.buzz_trie, data)
                   if not any(a <= h["start"] and h["end"] <= z for a, z in spans)]
    b.weak_phrases = [h for h in phrase_hits(text, data.weak_trie, data)
                      if not (h["item"].get("weak_unless_metric") and b.metric_weight > 0)]
    rest = " ".join(text.split()[2:])
    b.xyz = int(b.opener_class in ("verb", "unlisted_verb")) + int(b.metric_weight > 0) + \
        int(bool(RX_METHOD.search(rest)) or bool(b.skills))
    return b


def _bullets(res: Resume, data: DataBundle) -> None:
    lines = res.lines
    entries = {e.id: e for e in res.experience + res.projects}
    counters: dict[str, int] = {}
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.role == "bullet" and ln.entry_id in entries:
            idxs, parts = [i], [ln.body]
            while i + 1 < len(lines) and lines[i + 1].role == "bullet_continuation":
                i += 1
                idxs.append(i)
                parts.append(lines[i].text)
            e = entries[ln.entry_id]
            n = counters.get(e.id, 0)
            counters[e.id] = n + 1
            text = re.sub(r"([a-z])- ([a-z])", r"\1\2", " ".join(parts)) if False else " ".join(parts)
            b = make_bullet(f"{e.id}-b{n}", text, idxs, ln.section, e.id, data, res.raw.kind == "docx")
            e.bullets.append(b)
            res.bullets.append(b)
        i += 1


# ------------------------------------------------------------------------------------- skills, derived

def _skill_evidence(res: Resume, data: DataBundle) -> None:
    lines = res.lines
    exp = {e.id: e for e in res.experience}
    units: list[tuple[str, int, str, str | None, bool]] = []
    for b in res.bullets:
        units.append((b.text, b.line, b.section, b.entry_id, False))
    for ln in lines:
        if ln.role in ("bullet", "bullet_continuation") and ln.entry_id and (ln.entry_id in exp or ln.entry_id.startswith("proj")):
            continue
        if ln.role == "heading":
            continue
        text = ln.body or ln.text
        if ln.section == "skills":      # a group label ("Cloud & DevOps:") is a label, not a skill
            m = re.match(r"^[^:]{1,40}:", text)
            text = " " * len(m.group()) + text[m.end():] if m else text
        units.append((text, ln.index, ln.section, ln.entry_id, ln.section == "skills"))
    for text, line, section, entry_id, trusted in sorted(units, key=lambda u: u[1]):
        for h in find_skills(text, data, trusted=trusted):
            res.mentions.append(Mention(h["canonical"], h["surface"], h["kind"], line, section, entry_id))
    order = {"dated_role": 3, "project": 2, "summary_or_other": 1, "skills_list_only": 0}
    for m in res.mentions:
        sk = data.skills[m.canonical]
        ev = res.skills.setdefault(m.canonical, SkillEvidence(m.canonical, sk.type, sk.category, first_line=m.line))
        ev.count += 1
        if m.surface not in ev.surfaces:
            ev.surfaces.append(m.surface)
        if m.section not in ev.sections:
            ev.sections.append(m.section)
        if m.entry_id and m.entry_id not in ev.entry_ids:
            ev.entry_ids.append(m.entry_id)
        e = exp.get(m.entry_id or "")
        if e is not None and e.valid:
            level = "dated_role"
        elif m.section == "projects" or e is not None:
            level = "project"
        elif m.section == "skills":
            level = "skills_list_only"
        else:
            level = "summary_or_other"
        if order[level] > order[ev.evidence_level]:
            ev.evidence_level = level
    for ev in res.skills.values():
        ev.sections.sort()
        months: set[int] = set()
        for eid in ev.entry_ids:
            e = exp.get(eid)
            if e is not None and e.valid:
                months |= month_set(e.start, e.end)
                if ev.last_used is None or e.end.idx > ev.last_used.idx:
                    ev.last_used = e.end
        ev.months_experience = len(months) if months else None


def _skills_section(res: Resume, data: DataBundle) -> dict | None:
    secs = [s for s in res.sections if s["type"] == "skills"]
    if not secs:
        return None
    groups, items = [], []
    hard = soft = unknown = 0
    soft_items = []
    for s in secs:
        for i in s["content_lines"]:
            body = res.lines[i].body or res.lines[i].text
            if s["heading_inline"] and i == s["first_line"]:
                body = re.sub(r"^[^:\-]{1,40}(?::|\s-\s)\s*", "", body, count=1)
            m = re.match(r"^([^:]{1,40}):\s*(.+)$", body)
            label, rest = (m.group(1).strip(), m.group(2)) if m else (None, body)
            its = [x.strip().rstrip(".").strip() for x in re.split(r"[,;|•·]|\s/\s", rest)]
            its = [x for x in its if x]
            groups.append({"label": label, "items": its, "line": i})
            items += its
            for it in its:
                found = find_skills(it, data, trusted=True)
                if any(f["type"] != "soft" for f in found):
                    hard += 1
                elif found:
                    soft += 1
                    soft_items.append(found[0]["canonical"])
                else:
                    unknown += 1
    return {"groups": groups, "items": items, "hard_count": hard, "soft_count": soft, "unknown_count": unknown,
            "soft_items": soft_items, "labelled_groups": sum(1 for g in groups if g["label"])}


def _summary(res: Resume) -> dict | None:
    sec = next((s for s in res.sections if s["type"] == "summary"), None)
    if not sec or not sec["content_lines"]:
        return None
    ls = [res.lines[i] for i in sec["content_lines"]]
    text = " ".join((l.body or l.text) for l in ls)
    if sec["heading_inline"]:
        text = re.sub(r"^[^:\-]{1,40}(?::|\s-\s)\s*", "", text, count=1)
    ws = re.findall(r"[A-Za-z][A-Za-z'-]*", text)
    sents = [s for s in re.split(r"(?<=[.!?])\s+(?=[A-Z])", text.strip()) if s.strip()]
    flesch = None
    if ws and sents:
        flesch = round(206.835 - 1.015 * (len(ws) / len(sents)) - 84.6 * (sum(syllables(w) for w in ws) / len(ws)), 1)
    return {"text": text, "word_count": len(text.split()), "sentence_count": len(sents), "line_count": len(ls),
            "has_bullets": any(l.is_bullet for l in ls), "flesch_reading_ease": flesch,
            "longest_sentence_words": max((len(s.split()) for s in sents), default=0),
            "lines": sec["content_lines"]}


def _derived(res: Resume, as_of: date, stage_override: str, fresher_max: int) -> dict:
    work, interns = set(), set()
    as_idx = as_of.year * 12 + as_of.month - 1
    for e in res.experience:
        if e.valid:      # months after the as-of date have not been worked yet
            (interns if e.employment_type == "internship" else work).update(m for m in month_set(e.start, e.end) if m <= as_idx)
    interns -= work
    allm = sorted(work | interns)
    gaps = []
    runs: list[list[int]] = []
    for m in allm:
        if runs and m == runs[-1][1] + 1:
            runs[-1][1] = m
        else:
            runs.append([m, m])
    valid = [e for e in res.experience if e.valid]
    for a, b in zip(runs, runs[1:]):
        before = max((e for e in valid if e.end.idx == a[1]), key=lambda e: e.start.idx, default=None)
        after = min((e for e in valid if e.start.idx == b[0]), key=lambda e: e.end.idx, default=None)
        gaps.append({"months": b[0] - a[1] - 1, "before": before.label if before else "", "after": after.label if after else ""})
    since = None
    if runs and not any(e.is_current for e in res.experience):
        since = as_idx - runs[-1][1]
    total = len(work)
    stage = "fresher" if total < fresher_max else "experienced"
    source = "computed"
    if stage_override in ("fresher", "experienced"):
        stage, source = stage_override, "override"
    exp_b = [b for e in res.experience for b in e.bullets]
    nonblank = [l for l in res.lines if l.text.strip()]
    good = {"standard", "contested", "calculated"}
    status = {}
    for s in res.sections:
        for i in range(s["first_line"], s["last_line"] + 1):
            status[i] = s["heading_status"] if s["type"] != "contact" else "standard"
    assigned = sum(1 for l in nonblank if status.get(l.index) in good)
    c = res.contact
    expected = [("name", c["name"]), ("email", c["emails"]), ("phone", c["phones"]), ("location", c["location"])]
    for e in res.experience:
        expected += [(f"{e.id} title", e.title), (f"{e.id} company", e.company), (f"{e.id} start", e.start), (f"{e.id} end", e.end)]
    for e in res.education:
        expected += [(f"{e.id} degree", e.degree_canonical), (f"{e.id} institution", e.institution), (f"{e.id} end date", e.end)]
    missing = [n for n, v in expected if not v]
    low = res.text.lower()
    ize = bool(re.search(r"\b\w+(?:iz|yz)(?:e|ed|es|ing|ation)\b", low))
    ise = any(w in low for w in ("organis", "optimis", "analys", "utilis", "standardis", "prioritis", "customis",
                                 "modernis", "centralis", "visualis", "realis", "minimis", "maximis", "summaris"))
    return {
        "total_experience_months": total, "total_experience_years": f"{int(total / 12 * 10 + 0.5) / 10:.1f}",
        "internship_months": len(interns), "career_stage": stage, "career_stage_source": source,
        "gaps": gaps, "months_since_last_role": since,
        "word_count": sum(len(l.text.split()) for l in res.lines),
        "bullet_count": len(res.bullets), "experience_bullet_count": len(exp_b),
        "quantified_bullet_weight": sum(b.metric_weight for b in exp_b),
        "field_fill_rate": round((len(expected) - len(missing)) / len(expected), 3) if expected else 1.0,
        "missing_fields": missing,
        "line_assignment_rate": round(assigned / len(nonblank), 3) if nonblank else 0.0,
        "unassigned_lines": [l.index for l in nonblank if status.get(l.index) not in good],
        "spelling_variety": "mixed" if (ize and ise) else "american" if ize else "british" if ise else "none",
        "highest_level": max((e.level for e in res.education if e.level in LEVEL_RANK), key=lambda l: LEVEL_RANK[l], default=None),
    }


def parse_resume(raw: RawDoc, data: DataBundle, as_of: date, stage: str = "auto", fresher_max: int = 36) -> Resume:
    res = Resume(raw=raw, lines=raw.lines)
    _detect_bullets(res.lines)
    res.text = "\n".join(l.text for l in res.lines)
    res.sections = _sections(raw, data)
    res.contact = _contact(res, data)
    n_exp = n_edu = n_proj = 0
    for s in res.sections:
        if s["type"] == "experience":
            got = _experience(res, s, as_of, n_exp)
            res.experience += got
            n_exp += len(got)
        elif s["type"] == "education":
            got = _education(res, s, data, as_of, n_edu)
            res.education += got
            n_edu += len(got)
        elif s["type"] == "projects":
            got = _projects(res, s, as_of, n_proj)
            res.projects += got
            n_proj += len(got)
        else:
            prev = None
            for i in s["content_lines"]:
                ln = res.lines[i]
                if ln.is_bullet:
                    ln.role, prev = "bullet", ln
                elif prev is not None and raw.kind == "pdf" and ln.x0 is not None and prev.x0 is not None \
                        and ln.x0 > prev.x0 + 2 and s["type"] != "contact":
                    ln.role = "bullet_continuation"
                else:
                    prev = None
    _bullets(res, data)
    for e in res.experience + res.education:
        for i in e.header_lines:
            for ym, _ in find_dates(res.lines[i].text, as_of):
                res.all_dates.append((ym, i))
    res.summary = _summary(res)
    _skill_evidence(res, data)
    res.skills_section = _skills_section(res, data)
    res.tokens = data.toks(mask_urls(res.text))
    res.derived = _derived(res, as_of, stage, fresher_max)
    return res


__all__ = ["parse_resume", "classify_opener", "has_headword", "TITLE_HEADWORDS", "SENIORITY", "COMPANY_SUFFIXES",
           "RX_EMAIL", "RX_PHONE", "RX_URL", "RX_LOCATION", "ADVERB_ALLOW", "PRONOUNS", "words"]
